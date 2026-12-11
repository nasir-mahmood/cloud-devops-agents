#!/usr/bin/env python3
"""Codex package builder. Run: python3 tests/test_build_codex.py"""

import glob
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def check(name, ok):
    global fails
    print(("ok  " if ok else "FAIL") + " " + name)
    fails += not ok


with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, "codex")
    subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "build_codex.py"), "--out", out], check=True, capture_output=True
    )
    src = sorted(os.listdir(os.path.join(ROOT, "skills")))
    built = sorted(os.listdir(os.path.join(out, "skills")))
    check("every skill is packaged with the devops- prefix", built == ["devops-" + s for s in src])
    ok = True
    for d in built:
        text = open(os.path.join(out, "skills", d, "SKILL.md")).read()
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        ok &= bool(m) and f"name: {d}" in m.group(1) and "description:" in m.group(1)
    check("SKILL.md frontmatter valid for Codex (name = folder, description)", ok)
    orch = open(os.path.join(out, "skills", "devops-orchestrate", "SKILL.md")).read()
    check(
        "Codex orchestrate uses MCP guard + run-record tools",
        "devops_guard_check" in orch and "devops_submit_review" in orch,
    )
    role = open(os.path.join(out, "skills", "devops-orchestrate", "references", "roles", "release-engineer.md")).read()
    check(
        "skill references renamed inside roles (`devops-cicd-pipelines`)",
        "`devops-cicd-pipelines`" in role and "`cicd-pipelines`" not in role,
    )
    roles = sorted(
        os.path.basename(p)
        for p in glob.glob(os.path.join(out, "skills", "devops-orchestrate", "references", "roles", "*.md"))
    )
    check("5 roles packaged as references", roles == sorted(os.listdir(os.path.join(ROOT, "agents"))))
    check(
        "AGENTS.md rules present and short",
        os.path.isfile(os.path.join(out, "AGENTS.md"))
        and len(open(os.path.join(out, "AGENTS.md")).read().splitlines()) <= 15,
    )

print(f"build codex: {'all passed' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
