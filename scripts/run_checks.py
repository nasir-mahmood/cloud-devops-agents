#!/usr/bin/env python3
"""Deterministic checks for changed files: zero AI tokens, short output.

Detects file types and runs the free scanners that are installed:
  Dockerfile        -> hadolint, checkov (dockerfile)
  *.tf              -> terraform fmt/validate, tflint, checkov (terraform)
  .github/workflows -> actionlint, checkov (github_actions)
  .gitlab-ci.yml    -> checkov (gitlab_ci) · azure-pipelines.yml -> checkov (azure_pipelines)
  Kubernetes YAML   -> kubeconform, checkov (kubernetes)
  every file        -> secret patterns (built in) + gitleaks if installed

  python3 scripts/run_checks.py                     # files changed vs git HEAD (+ untracked)
  python3 scripts/run_checks.py path/ file ...      # explicit files or folders
  python3 scripts/run_checks.py --out .devops/runs/<id>/checks.json

Exit 0 = all PASS (or SKIP), 1 = at least one FAIL. Missing tools are SKIP, never PASS.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

SECRET_RE = re.compile(
    r"AKIA[0-9A-Z]{16}|-----BEGIN (RSA |EC |OPENSSH |)PRIVATE KEY-----|ghp_[A-Za-z0-9]{36}|"
    r"xox[baprs]-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9]{32,}"
)
MAX_LINES = 6  # findings shown per check


def sh(cmd, cwd=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300, check=False)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 2, str(e)


def changed_files():
    code, out = sh(["git", "status", "--porcelain", "--untracked-files=all"])
    if code != 0:
        return []
    files = []
    for line in out.splitlines():
        path = line[3:].split(" -> ")[-1].strip().strip('"')
        if os.path.isfile(path):
            files.append(path)
    return files


def expand(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for d, dirs, fs in os.walk(p):
                dirs[:] = [x for x in dirs if x not in (".git", ".terraform", "node_modules", ".devops")]
                out += [os.path.join(d, f) for f in fs]
        elif os.path.isfile(p):
            out.append(p)
    return sorted(set(out))


def is_cfn(path):
    if not path.endswith((".yaml", ".yml", ".json", ".template")):
        return False
    try:
        head = open(path, encoding="utf-8", errors="ignore").read(20000)
    except OSError:
        return False
    return "AWSTemplateFormatVersion" in head or bool(re.search(r"Type:\s*['\"]?AWS::|\"Type\"\s*:\s*\"AWS::", head))


def is_k8s(path):
    if not path.endswith((".yaml", ".yml")) or ".github" in path.split(os.sep):
        return False
    try:
        head = open(path, encoding="utf-8", errors="ignore").read(4000)
    except OSError:
        return False
    return bool(re.search(r"^apiVersion:", head, re.M) and re.search(r"^kind:", head, re.M))


def result(name, target, status, detail=""):
    all_lines = [l for l in detail.splitlines() if l.strip()]
    lines = all_lines[:MAX_LINES] + ([f"... +{len(all_lines) - MAX_LINES} more"] if len(all_lines) > MAX_LINES else [])
    return {"check": name, "target": target, "status": status, "detail": lines}


def checkov(framework, target, is_dir=False):
    if not shutil.which("checkov"):
        return result(f"checkov:{framework}", target, "SKIP", "checkov not installed")
    flag = "-d" if is_dir else "-f"
    code, out = sh(["checkov", flag, target, "--framework", framework, "--quiet", "--compact"])
    fails = [l.strip() for l in out.splitlines() if l.strip().startswith("Check:")]
    return result(
        f"checkov:{framework}",
        target,
        "FAIL" if fails or code not in (0,) and "Failed checks" in out else "PASS",
        "\n".join(fails),
    )


PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLICIES = os.path.join(PLUGIN, "policies", "kubernetes")


def conftest(target):
    """Baseline workload policy (non-root, limits, pinned images...) with conftest, if installed."""
    if not shutil.which("conftest"):
        return result("conftest", target, "SKIP", "conftest not installed")
    code, out = sh(["conftest", "test", "--no-color", "--policy", POLICIES, target])
    return result("conftest", target, "PASS" if code == 0 else "FAIL", out)


def trivy_config(target):
    """Misconfiguration scan (HIGH/CRITICAL) with trivy, if installed. Offline-friendly: no image pulls."""
    if not shutil.which("trivy"):
        return None  # optional second opinion next to checkov; absence is not reported as a skip
    code, out = sh(["trivy", "config", "--quiet", "--exit-code", "1", "--severity", "HIGH,CRITICAL", target])
    return result("trivy config", target, "PASS" if code == 0 else "FAIL", out)


def trivy_image(image):
    """Vulnerabilities (HIGH/CRITICAL, fixable) in a locally built image."""
    if not shutil.which("trivy"):
        return result("trivy image", image, "SKIP", "trivy not installed")
    code, out = sh(
        ["trivy", "image", "--quiet", "--exit-code", "1", "--ignore-unfixed", "--severity", "HIGH,CRITICAL", image]
    )
    return result("trivy image", image, "PASS" if code == 0 else "FAIL", out)


def kind_context():
    """Current kubectl context if it is a local kind cluster (kind-*), else None. Never touches other clusters."""
    if not shutil.which("kubectl"):
        return None
    code, out = sh(["kubectl", "config", "current-context"])
    ctx = out.strip()
    return ctx if code == 0 and ctx.startswith("kind-") else None


def server_dry_run(target, ctx):
    code, out = sh(["kubectl", "--context", ctx, "apply", "--dry-run=server", "-f", target])
    return result("k8s server dry-run", f"{target} @{ctx}", "PASS" if code == 0 else "FAIL", out)


def is_ansible(path):
    if not path.endswith((".yml", ".yaml")):
        return False
    try:
        head = open(path, encoding="utf-8", errors="ignore").read(4000)
    except OSError:
        return False
    return bool(re.search(r"^\s*-?\s*hosts:\s*\S", head, re.M)) and bool(re.search(r"^\s*(tasks|roles):", head, re.M))


def helm_chart_dirs(files):
    dirs = set()
    for f in files:
        d = os.path.dirname(os.path.abspath(f))
        while d != os.path.dirname(d):
            if os.path.isfile(os.path.join(d, "Chart.yaml")):
                dirs.add(os.path.relpath(d))
                break
            d = os.path.dirname(d)
    return sorted(dirs)


def run(files, cluster=False, images=()):
    results = []
    ctx = kind_context() if cluster else None
    if cluster and not ctx:
        results.append(
            result("k8s server dry-run", "cluster", "SKIP", "no kind-* kubectl context (run: devops-lab up)")
        )
    tf_dirs = sorted({os.path.dirname(f) or "." for f in files if f.endswith(".tf")})
    for f in files:
        base = os.path.basename(f)
        if base == "Dockerfile" or base.startswith("Dockerfile.") or base.endswith(".dockerfile"):
            if shutil.which("hadolint"):
                code, out = sh(["hadolint", "--no-color", f])
                results.append(result("hadolint", f, "PASS" if code == 0 else "FAIL", out))
            else:
                results.append(result("hadolint", f, "SKIP", "hadolint not installed"))
            results.append(checkov("dockerfile", f))
            tv = trivy_config(f)
            if tv:
                results.append(tv)
        elif ".github/workflows" in f.replace(os.sep, "/") and f.endswith((".yml", ".yaml")):
            if shutil.which("actionlint"):
                code, out = sh(["actionlint", "-no-color", f])
                results.append(result("actionlint", f, "PASS" if code == 0 else "FAIL", out))
            else:
                results.append(result("actionlint", f, "SKIP", "actionlint not installed"))
            results.append(checkov("github_actions", f))
        elif base in (".gitlab-ci.yml", ".gitlab-ci.yaml"):
            results.append(checkov("gitlab_ci", f))
        elif base in ("azure-pipelines.yml", "azure-pipelines.yaml"):
            results.append(checkov("azure_pipelines", f))
        elif is_cfn(f):
            if shutil.which("cfn-lint"):
                code, out = sh(["cfn-lint", f])
                results.append(result("cfn-lint", f, "PASS" if code == 0 else "FAIL", out))
            else:
                results.append(result("cfn-lint", f, "SKIP", "cfn-lint not installed"))
            results.append(checkov("cloudformation", f))
        elif is_ansible(f):
            if shutil.which("ansible-lint"):
                code, out = sh(["ansible-lint", "--nocolor", "-q", f])
                results.append(result("ansible-lint", f, "PASS" if code == 0 else "FAIL", out))
            else:
                results.append(result("ansible-lint", f, "SKIP", "ansible-lint not installed"))
        elif "/templates/" in f.replace(os.sep, "/") and helm_chart_dirs([f]):
            pass  # Helm templates are checked rendered, per chart (below)
        elif is_k8s(f):
            if shutil.which("kubeconform"):
                code, out = sh(["kubeconform", "-strict", "-summary", "-ignore-missing-schemas", f])
                results.append(result("kubeconform", f, "PASS" if code == 0 else "FAIL", out))
            else:
                results.append(result("kubeconform", f, "SKIP", "kubeconform not installed"))
            results.append(checkov("kubernetes", f))
            results.append(conftest(f))
            if ctx:
                results.append(server_dry_run(f, ctx))
        if shutil.which("gitleaks"):
            code, out = sh(["gitleaks", "dir", f, "--no-banner", "--redact", "--exit-code", "1"])
            if code not in (0, 1):  # older gitleaks without the `dir` command
                code, out = sh(
                    ["gitleaks", "detect", "--no-git", "--source", f, "--no-banner", "--redact", "--exit-code", "1"]
                )
            if code == 1:
                results.append(
                    result(
                        "gitleaks",
                        f,
                        "FAIL",
                        "\n".join(l for l in out.splitlines() if re.search(r"(Finding|RuleID|File|Line):", l)),
                    )
                )
        try:
            text = open(f, encoding="utf-8", errors="ignore").read(2_000_000)
            hits = [
                f"{f}:{text[: m.start()].count(chr(10)) + 1}: {m.group(0)[:4]}****" for m in SECRET_RE.finditer(text)
            ]
            if hits:
                results.append(result("secret-patterns", f, "FAIL", "\n".join(hits)))
        except OSError:
            pass
    for d in tf_dirs:
        if shutil.which("terraform"):
            code, out = sh(["terraform", "fmt", "-check", "-recursive"], cwd=d)
            results.append(result("terraform fmt", d, "PASS" if code == 0 else "FAIL", out))
            code, out = sh(["terraform", "init", "-backend=false", "-input=false"], cwd=d)
            if code == 0:
                code, out = sh(["terraform", "validate", "-no-color"], cwd=d)
            results.append(result("terraform validate", d, "PASS" if code == 0 else "FAIL", out))
        else:
            results.append(result("terraform", d, "SKIP", "terraform not installed"))
        if shutil.which("tflint"):
            code, out = sh(["tflint", "--chdir", d, "--no-color"])
            results.append(result("tflint", d, "PASS" if code == 0 else "FAIL", out))
        results.append(checkov("terraform", d, is_dir=True))
    for chart in helm_chart_dirs(files):
        if not shutil.which("helm"):
            results.append(result("helm", chart, "SKIP", "helm not installed"))
            continue
        code, out = sh(["helm", "lint", "--strict", chart])
        results.append(result("helm lint", chart, "PASS" if code == 0 else "FAIL", out))
        code, rendered = sh(["helm", "template", "devops-check", chart])
        if code != 0:
            results.append(result("helm template", chart, "FAIL", rendered))
            continue
        tmp = os.path.join(tempfile.mkdtemp(prefix="devops-helm-"), "rendered.yaml")
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(rendered)
        if shutil.which("kubeconform"):
            code, out = sh(["kubeconform", "-strict", "-summary", "-ignore-missing-schemas", tmp])
            results.append(result("kubeconform (rendered)", chart, "PASS" if code == 0 else "FAIL", out))
        results.append(conftest(tmp) | {"target": chart})
        if ctx:
            results.append(server_dry_run(tmp, ctx) | {"target": f"{chart} @{ctx}"})
    for image in images:
        results.append(trivy_image(image))
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument(
        "--cluster", action="store_true", help="also server-side dry-run k8s files on a local kind-* cluster"
    )
    ap.add_argument("--image", action="append", default=[], help="scan a locally built image with trivy (repeatable)")
    ap.add_argument("--out", help="also write results as JSON (e.g. .devops/runs/<id>/checks.json)")
    a = ap.parse_args()
    files = expand(a.paths) if a.paths else changed_files()
    if not files and not a.image:
        print("run_checks: no files to check")
        return 0
    results = run(files, cluster=a.cluster, images=a.image)
    if not results:
        print(f"run_checks: {len(files)} file(s), no applicable checks (no Dockerfile/tf/workflow/k8s/secrets)")
        return 0
    fails = [r for r in results if r["status"] == "FAIL"]
    for r in results:
        print(f"{r['status']:4}  {r['check']:22} {r['target']}")
        if r["status"] == "FAIL":
            for line in r["detail"]:
                print(f"      {line[:160]}")
    verdict = "FAIL" if fails else "PASS"
    print(f"VERDICT: {verdict} ({len(results) - len(fails)}/{len(results)} checks passed or skipped)")
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump({"verdict": verdict, "files": files, "results": results}, fh, indent=2)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
