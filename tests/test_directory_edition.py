#!/usr/bin/env python3
"""The directory edition (plugins/cloud-devops-agents) stays in sync and inside the directory's rules
for non-verified publishers: Markdown, JSON and images only; no hooks, scripts or servers."""

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ED = os.path.join(ROOT, "plugins", "cloud-devops-agents")
fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


p = subprocess.run(
    [sys.executable, os.path.join(ROOT, "scripts", "build_directory_edition.py"), "--check"],
    capture_output=True,
    text=True,
    check=False,
)
check("edition is in sync with the full plugin", p.returncode == 0)

files = [os.path.join(d, f) for d, _, fs in os.walk(ED) for f in fs]
rel = [os.path.relpath(f, ED) for f in files]
check(
    "only Markdown, JSON, LICENSE and PNG files",
    all(r.endswith((".md", ".json", ".png")) or r == "LICENSE" for r in rel),
)
check(
    "no hooks, scripts, servers or settings",
    not any(re.search(r"(^|/)(hooks|scripts|bin|\.mcp\.json|settings\.json)", r) for r in rel),
)
check("no CLAUDE.md or AGENTS.md", not any(os.path.basename(r).lower() in ("claude.md", "agents.md") for r in rel))
check("no file starts with #!", not any(open(f, "rb").read(2) == b"#!" for f in files))
text_bytes = sum(os.path.getsize(f) for f in files if not f.endswith(".png"))
check(f"text files under 500 KiB together ({text_bytes // 1024} KiB)", text_bytes < 500 * 1024)

manifest = json.load(open(os.path.join(ED, ".claude-plugin", "plugin.json")))
check(
    "manifest has no component, command or network fields",
    not set(manifest)
    & {
        "hooks",
        "mcpServers",
        "lspServers",
        "commands",
        "experimental",
        "userConfig",
        "network",
    },
)
check(
    "icon present and named in the manifest (the listing reads it)",
    os.path.isfile(os.path.join(ED, ".claude-plugin", "icon.png"))
    and manifest.get("icon") == "./.claude-plugin/icon.png",
)
check(
    "listing links set",
    all(
        manifest.get(k, "").startswith("https://")
        for k in ("supportUrl", "documentationUrl", "privacyPolicyUrl", "termsOfServiceUrl")
    ),
)

for r in rel:
    if r.startswith("agents/"):
        head = open(os.path.join(ED, r)).read().split("\n---\n", 1)[0]
        keys = {ln.split(":", 1)[0] for ln in head.splitlines()[1:] if ":" in ln}
        check(f"{r}: only name/description/tools/model frontmatter", keys <= {"name", "description", "tools", "model"})

risky = re.compile(
    r"\|\s*(ba)?sh\b|base64 -d|\bnpm (ci|i|install)\b|\bpip3? install\b|\bpipx install\b|\bnpx\b|\buvx\b"
)
hits = [
    f"{r}:{i}"
    for r in rel
    if r.endswith(".md")
    for i, ln in enumerate(open(os.path.join(ED, r)), 1)
    if risky.search(ln)
]
check("no install, pipe-to-shell or decode commands in text" + (f" ({', '.join(hits[:5])})" if hits else ""), not hits)

claims = re.compile(r"safety hook|the guard\b|router hook|human-only|never changes anything", re.I)
claim_hits = [
    r for r in rel if r.endswith(".md") and r != "README.md" and claims.search(open(os.path.join(ED, r)).read())
]
check(
    "no hook or guard claims outside the README" + (f" ({', '.join(claim_hits)})" if claim_hits else ""), not claim_hits
)
readme = open(os.path.join(ED, "README.md")).read()
check(
    "listing says the edition enforces nothing",
    "enforces nothing" in manifest["description"] and "enforces nothing" in readme,
)

helper = re.compile(r"devops-(run|checks|learn|lab|dashboard|tokens|mcp)\b|scripts/")
helper_hits = [
    r for r in rel if r.endswith(".md") and r != "README.md" and helper.search(open(os.path.join(ED, r)).read())
]
check(
    "no helper commands the edition doesn't ship" + (f" ({', '.join(helper_hits)})" if helper_hits else ""),
    not helper_hits,
)
examples = re.findall(r"^/cloud-devops-agents:orchestrate (quick|light|full): .{20,}$", readme, re.M)
check(f"README has at least 3 working example prompts ({len(examples)})", len(examples) >= 3)


scanner = re.compile(
    r"\b(hadolint|checkov|trivy|tflint|kubeconform|conftest|actionlint|gitleaks|ansible-lint|cfn-lint|"
    r"cfn-guard|cdk-nag|kube-linter|promtool)\b"
)
no_note = []
for f in files:
    if not f.endswith(".md") or f.endswith("README.md") or "/orchestrate/" in f:
        continue
    with open(f) as fh:
        body = fh.read()
    if scanner.search(body) and "the user runs the scanners" not in body:
        no_note.append(os.path.relpath(f, ED))
check("files naming a scanner tell the agents the user runs it " + str(no_note), not no_note)
with open(os.path.join(ED, "README.md")) as fh:
    readme_text = fh.read()
check(
    "README asks no one to install packages or the full edition",
    "Install the free scanners" not in readme_text and "[full edition](" not in readme_text,
)
with open(os.path.join(ED, "skills", "orchestrate", "SKILL.md")) as fh:
    check("orchestrate leaves scanners to the user", "Don't run or install third-party scanners yourself" in fh.read())

print("directory edition: all passed" if not fails else f"directory edition: {fails} failed")
sys.exit(1 if fails else 0)
