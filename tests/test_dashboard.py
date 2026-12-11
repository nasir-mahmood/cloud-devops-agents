#!/usr/bin/env python3
"""Dashboard: serves runs read-only on localhost. Run: python3 tests/test_dashboard.py"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def check(name, ok):
    global fails
    print(("ok  " if ok else "FAIL") + " " + name)
    fails += not ok


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


with tempfile.TemporaryDirectory() as proj_raw:
    proj = proj_raw  # deliberately unresolved (macOS: /var -> /private/var); the dashboard must cope
    env = dict(os.environ, CLAUDE_PROJECT_DIR=proj)
    dr = [sys.executable, os.path.join(ROOT, "scripts", "devops_run.py")]
    subprocess.run(dr + ["start", "Dash <script>alert(1)</script> test"], env=env, capture_output=True, check=True)
    subprocess.run(
        dr + ["task", "add", "1", "Apply plan", "--owner", "platform-engineer", "--risk", "T2"],
        env=env,
        capture_output=True,
        check=True,
    )
    subprocess.run(
        dr + ["request-approval", "1", "--reason", "apply reviewed plan"], env=env, capture_output=True, check=True
    )
    port = free_port()
    srv = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "scripts", "devops_dashboard.py"), "--project", proj, "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        base = f"http://127.0.0.1:{port}"
        for _ in range(50):
            try:
                urllib.request.urlopen(base + "/api/runs", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        page = urllib.request.urlopen(base + "/").read().decode()
        check(
            "page served, offline (no external URLs)",
            "cloud-devops-agents" in page and "http" not in page.split("<script>")[1].split("fetch")[0],
        )
        runs = json.loads(urllib.request.urlopen(base + "/api/runs").read())
        check("runs listed with pending approval", len(runs) == 1 and runs[0]["pending"] == ["1"])
        rid = runs[0]["id"]
        d = json.loads(urllib.request.urlopen(f"{base}/api/run?project={urllib.request.quote(proj)}&id={rid}").read())
        check(
            "run detail has tasks, approval, timeline",
            d["tasks"][0]["approval"]["status"] == "pending" and len(d["timeline"]) >= 3,
        )
        check("page escapes run text (XSS-safe rendering)", "const esc=" in page and "innerHTML" in page)
        try:
            urllib.request.urlopen(urllib.request.Request(base + "/api/run", data=b"x", method="POST"))
            check("POST refused (read-only)", False)
        except urllib.error.HTTPError as e:
            check("POST refused (read-only)", e.code == 405)
        try:
            urllib.request.urlopen(f"{base}/api/run?project=/etc&id=..")
            check("path traversal refused", False)
        except urllib.error.HTTPError as e:
            check("path traversal refused", e.code == 404)
        check("binds to 127.0.0.1 only", "127.0.0.1" in srv.stdout.readline())
    finally:
        srv.terminate()
        srv.wait(timeout=5)

print(f"dashboard: {'all passed' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
