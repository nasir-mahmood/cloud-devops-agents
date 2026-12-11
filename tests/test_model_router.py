#!/usr/bin/env python3
"""Model-router tests. Run: python3 tests/test_model_router.py"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = [
    ("sre", "list pods in ns default", "haiku"),
    ("sre", "find root cause of intermittent 502 errors across the vpc", "sonnet"),
    ("tech-lead", "plan a fix for a typo in readme", "haiku"),
    ("tech-lead", "plan migration to multi-account architecture", "sonnet"),
    ("platform-engineer", "run terraform fmt on module", "haiku"),
    ("platform-engineer", "add an s3 bucket with versioning to main.tf", "sonnet"),
    ("platform-engineer", "design vpc network migration multi-region architecture", "sonnet"),  # opus off by default
    ("platform-engineer", "retry: reviewer findings say validate fails", "sonnet"),
    ("qa-auditor", "verify terraform apply plan for production iam", "sonnet"),
    ("qa-auditor", "check fmt", "sonnet"),
    ("sre", "[model:sonnet] list pods", "sonnet"),
    ("unknown", "hello", "sonnet"),
    ("release-engineer", "create a ci pipeline for this node app", "sonnet"),
    ("release-engineer", "fix typo in workflow comment", "haiku"),
    ("qa-auditor", "Task 2: T2 verify Dockerfile fix", "sonnet"),  # task id must not look like risk
    ("qa-auditor", "verify plan, risk: T2 terraform", "sonnet"),  # opus unavailable -> sonnet
]


def route(agent, prompt, cwd):
    payload = {
        "tool_name": "Agent",
        "cwd": cwd,
        "tool_input": {"subagent_type": f"cloud-devops-agents:{agent}", "description": "t", "prompt": prompt},
    }
    out = subprocess.run(
        [sys.executable, os.path.join(ROOT, "hooks", "model_router.py")],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
        env=dict(os.environ, CLAUDE_PLUGIN_ROOT=ROOT),
    ).stdout
    return json.loads(out)["hookSpecificOutput"]["updatedInput"]["model"]


with tempfile.TemporaryDirectory() as tmp:
    failed = [(a, p, e, g) for a, p, e in CASES if (g := route(a, p, tmp)) != e]
for a, p, e, g in failed:
    print(f"FAIL {a}: {p!r} expected {e}, got {g}")
print(f"router: {len(CASES) - len(failed)}/{len(CASES)} passed")
sys.exit(1 if failed else 0)
