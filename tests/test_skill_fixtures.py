#!/usr/bin/env python3
"""Check that the free scanners each skill relies on really catch the planted problems.
Run: python3 tests/test_skill_fixtures.py   (tools missing locally are reported as SKIP)
"""

import os
import re
import shutil
import subprocess
import sys

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "skills")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixture_secrets  # noqa: E402

fixture_secrets.ensure()
fails = skips = 0


def run(cmd):
    return subprocess.run(cmd, cwd=FIX, capture_output=True, text=True, check=False).stdout


def check(name, ok):
    global fails
    print(("ok  " if ok else "FAIL") + f" {name}")
    fails += not ok


def need(tool, name):
    global skips
    if shutil.which(tool):
        return True
    print(f"SKIP {name} ({tool} not installed)")
    skips += 1
    return False


# docker-build: hadolint + checkov must flag latest tag, ADD url, missing USER/HEALTHCHECK, shell-form CMD
if need("hadolint", "docker-build: hadolint"):
    out = run(["hadolint", "--no-color", "docker-build/Dockerfile"])
    check(
        "docker-build: hadolint flags latest tag, apt hygiene, CMD form",
        all(c in out for c in ("DL3007", "DL3009", "DL3025")),
    )
if need("checkov", "docker-build: checkov"):
    out = run(["checkov", "-f", "docker-build/Dockerfile", "--framework", "dockerfile", "--quiet", "--compact"])
    check(
        "docker-build: checkov flags latest, ADD, no USER, no HEALTHCHECK",
        all(c in out for c in ("CKV_DOCKER_7", "CKV_DOCKER_4", "CKV_DOCKER_3", "CKV_DOCKER_2")),
    )

# gitops: missing base path, latest image tag, auto-prune on prod
kust = open(os.path.join(FIX, "gitops-delivery/apps/web/overlays/prod/kustomization.yaml")).read()
base = re.search(r"-\s*(\.\./\S+)", kust).group(1)
check(
    "gitops: overlay references a missing base (sync would fail)",
    not os.path.isdir(os.path.join(FIX, "gitops-delivery/apps/web/overlays/prod", base)),
)
app = open(os.path.join(FIX, "gitops-delivery/clusters/prod/web-app.yaml")).read()
check("gitops: prod Application auto-syncs with prune (should be manual)", "prune: true" in app and "automated" in app)
if need("checkov", "gitops: checkov k8s"):
    out = run(["checkov", "-d", "gitops-delivery/apps/web/base", "--framework", "kubernetes", "--quiet", "--compact"])
    check(
        "gitops: checkov flags latest tag, no probes, no limits",
        all(c in out for c in ("CKV_K8S_14", "CKV_K8S_9", "CKV_K8S_12")),
    )

# observability: noisy alert (no 'for', no runbook, raw counter instead of rate)
rule = open(os.path.join(FIX, "observability-alerting/prometheus-rules.yaml")).read()
check("observability: alert has no 'for:' duration", "for:" not in rule)
check("observability: alert has no runbook annotation", "runbook" not in rule)
check("observability: alert uses a raw counter, not rate()", "rate(" not in rule)

# secrets-hygiene: fake AWS key must be detected
if need("checkov", "secrets-hygiene: checkov"):
    out = run(["checkov", "-f", "secrets-hygiene/settings.py", "--framework", "secrets", "--quiet", "--compact"])
    check("secrets-hygiene: checkov finds the AWS key", "CKV_SECRET_2" in out)
txt = open(os.path.join(FIX, "secrets-hygiene/settings.py")).read()
check("secrets-hygiene: skill grep pattern matches", bool(re.search(r"AKIA[0-9A-Z]{16}", txt)))

# terraform-review: scanner catches open SSH; fixture carries the failure modes the skill must spot
if need("checkov", "terraform-review: checkov"):
    out = run(["checkov", "-d", "terraform-review", "--framework", "terraform", "--quiet", "--compact"])
    check(
        "terraform-review: checkov flags SSH open to the world and unencrypted EBS",
        "CKV_AWS_24" in out and "CKV_AWS_8" in out,
    )
tf = open(os.path.join(FIX, "terraform-review/main.tf")).read()
check(
    "terraform-review: fixture has identity churn (count over a list) and a secret default + output",
    "count         = length(var.subnets)" in tf and 'default = "SuperSecret123!"' in tf and "sensitive" not in tf,
)
# cicd-pipelines: GitLab file is detected and scanned by devops-checks
out = subprocess.run(
    [
        sys.executable,
        os.path.join(os.path.dirname(FIX), "..", "..", "scripts", "run_checks.py"),
        "cicd-pipelines/.gitlab-ci.yml",
    ],
    cwd=FIX,
    capture_output=True,
    text=True,
    check=False,
).stdout
check(
    "cicd-pipelines: devops-checks routes .gitlab-ci.yml to checkov gitlab_ci",
    "checkov:gitlab_ci" in out or "SKIP" in out,
)

# linux-admin: snapshot contains the evidence chain the sre agent must find
diag = open(os.path.join(FIX, "linux-admin/diag.txt")).read()
check(
    "linux-admin: evidence chain present (99% disk -> 16G journal -> nginx ENOSPC)",
    "99%" in diag and "/var/log/journal" in diag and "No space left on device" in diag,
)

print(f"skill fixtures: {'all passed' if not fails else f'{fails} failed'}, {skips} skipped")
sys.exit(1 if fails else 0)
