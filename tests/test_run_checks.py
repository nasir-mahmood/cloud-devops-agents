#!/usr/bin/env python3
"""run_checks.py: catches planted problems, passes clean files. Run: python3 tests/test_run_checks.py"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures", "skills")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixture_secrets  # noqa: E402

fixture_secrets.ensure()
SCRIPT = os.path.join(ROOT, "scripts", "run_checks.py")
fails = 0


def run(args, cwd):
    p = subprocess.run([sys.executable, SCRIPT] + args, cwd=cwd, capture_output=True, text=True, check=False)
    return p.returncode, p.stdout


def check(name, ok):
    global fails
    print(("ok  " if ok else "FAIL") + " " + name)
    fails += not ok


with tempfile.TemporaryDirectory() as tmp:
    out_json = os.path.join(tmp, "checks.json")
    code, out = run(["secrets-hygiene", "--out", out_json], FIX)
    check(
        "secret pattern found and redacted (no tools needed)",
        code == 1 and "AKIA****" in out and "AKIAIOSFODNN7" not in out,
    )
    check("writes checks.json for the run folder", json.load(open(out_json))["verdict"] == "FAIL")
    code, out = run([os.path.join(FIX, "linux-admin")], tmp)
    check("no applicable checks -> exit 0", code == 0)
    if shutil.which("hadolint") and shutil.which("checkov"):
        code, out = run(["docker-build"], FIX)
        check(
            "bad Dockerfile -> FAIL (hadolint + checkov)",
            code == 1 and "FAIL  hadolint" in out and "FAIL  checkov:dockerfile" in out,
        )
        good = os.path.join(tmp, "good")
        os.makedirs(good)
        with open(os.path.join(good, "Dockerfile"), "w") as f:
            f.write(
                "FROM node:24-bookworm-slim\nWORKDIR /app\nCOPY --chown=node:node . .\nUSER 1000\n"
                'HEALTHCHECK CMD ["node", "-e", "process.exit(0)"]\nCMD ["node", "index.js"]\n'
            )
        code, out = run([good], tmp)
        check("clean Dockerfile -> PASS", code == 0 and "VERDICT: PASS" in out)
        code, out = run(["gitops-delivery/apps/web/base"], FIX)
        check("bad k8s manifest -> FAIL (checkov)", code == 1 and "FAIL  checkov:kubernetes" in out)
    else:
        print("SKIP scanner cases (install checkov + hadolint)")
    check(
        "output stays short (< 40 lines for 3 fixtures)",
        len(run(["docker-build", "secrets-hygiene", "gitops-delivery/apps/web/base"], FIX)[1].splitlines()) < 40,
    )

print(f"run checks: {'all passed' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
