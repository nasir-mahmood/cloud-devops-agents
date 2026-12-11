#!/usr/bin/env python3
"""devops-run (shared run record). Run: python3 tests/test_devops_run.py"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "devops_run.py")
fails = 0


def check(name, ok):
    global fails
    print(("ok  " if ok else "FAIL") + " " + name)
    fails += not ok


with tempfile.TemporaryDirectory() as proj:
    env = dict(os.environ, CLAUDE_PROJECT_DIR=proj)

    def dr(*args, actor="orchestrator", ok=True):
        p = subprocess.run(
            [sys.executable, SCRIPT, "--as", actor] + list(args), capture_output=True, text=True, env=env, check=False
        )
        if ok and p.returncode != 0:
            print(p.stdout, p.stderr)
        return p

    run = dr("start", "Fix Dockerfile", "--size", "full").stdout.strip()
    check(
        "start creates run folder at project root",
        run.startswith(os.path.join(proj, ".devops", "runs")) and os.path.isfile(os.path.join(run, "context.md")),
    )
    data = json.load(open(os.path.join(run, "run.json")))
    check(
        "run.json is A2A-shaped (id, contextId, status, artifacts, history)",
        {"id", "contextId", "status", "artifacts", "history"} <= set(data),
    )
    dr("task", "add", "1", "Harden Dockerfile", "--owner", "platform-engineer", "--risk", "T1", actor="tech-lead")
    check("bad risk rejected", dr("task", "add", "2", "x", "--owner", "sre", "--risk", "T9", ok=False).returncode != 0)
    early = dr("checks", "1", ok=False)
    check(
        "checks refused before the executor's handoff (race fix)",
        early.returncode != 0 and "no handoff yet" in early.stderr,
    )
    early2 = dr("status", "1", "submitted", "--stage", "reviewing", ok=False)
    check("stage 'reviewing' refused before handoff", early2.returncode != 0)
    dr(
        "handoff",
        "1",
        "--file",
        "Dockerfile",
        "--cmd",
        "hadolint Dockerfile::0",
        "--untested",
        "real build",
        "--decision",
        "password=hunter2 is not used",
        actor="platform-engineer",
    )
    h = json.load(open(os.path.join(run, "tasks", "1", "handoff.json")))
    check(
        "handoff stores facts (files, commands with exit, untested)",
        h["files"] == ["Dockerfile"] and h["commands"][0]["exit"] == 0 and h["untested"] == ["real build"],
    )
    check("handoff redacts secrets", "hunter2" not in json.dumps(h))
    pa = dr("review-pack", "1", "--step", "a", actor="qa-auditor").stdout
    check(
        "review step A is blind (no handoff content)",
        "STEP A" in pa and "real build" not in pa and '"exit"' not in pa and "hunter2" not in pa,
    )
    pb = dr("review-pack", "1", "--step", "b", actor="qa-auditor").stdout
    check("review step B shows the claims", "real build" in pb and '"exit": 0' in pb)
    bad = dr("review", "1", "--verdict", "PASS", "--claim", "hadolint passes|false", actor="qa-auditor", ok=False)
    check("false claim cannot PASS", bad.returncode != 0)
    dr(
        "review",
        "1",
        "--verdict",
        "FAIL",
        "--finding",
        "blocker|Dockerfile:1|latest tag|pin version",
        "--claim",
        "hadolint passes|false",
        actor="qa-auditor",
    )
    t = json.load(open(os.path.join(run, "run.json")))["tasks"][0]
    check("FAIL review sets task failed, back to executing", t["state"] == "failed" and t["stage"] == "executing")
    dr("handoff", "1", "--file", "Dockerfile", "--cmd", "hadolint Dockerfile::0", actor="platform-engineer")
    h2 = json.load(open(os.path.join(run, "tasks", "1", "handoff.json")))
    check("retry keeps previous attempt for the executor", h2["attempt"] == 2 and h2["previous"][-1]["attempt"] == 1)
    dr("review", "1", "--verdict", "PASS", "--claim", "hadolint passes|verified", actor="qa-auditor")
    rs = json.load(open(os.path.join(run, "run.json")))["status"]
    check("run status rolls up from tasks (completed/done)", rs["state"] == "completed" and rs["stage"] == "done")
    show = dr("show").stdout
    check("show is compact and reports completion", "completed" in show and len(show.splitlines()) <= 3)
    tl = [json.loads(l) for l in open(os.path.join(run, "timeline.jsonl"))]
    check(
        "timeline records actors and events",
        {"tech-lead", "platform-engineer", "qa-auditor"} <= {e["actor"] for e in tl},
    )
    check("timeline redacts secrets", "hunter2" not in open(os.path.join(run, "timeline.jsonl")).read())
    dr("handoff", "1", *sum([["--question", f"q{i}"] for i in range(20)], []), "--file", "a" * 500)
    h3 = json.load(open(os.path.join(run, "tasks", "1", "handoff.json")))
    check("caps list length and item size", len(h3["questions"]) == 8 and len(h3["files"][0]) == 200)
    # parallel writers don't corrupt run.json
    procs = [
        subprocess.Popen(
            [sys.executable, SCRIPT, "task", "add", str(10 + i), f"t{i}", "--owner", "sre", "--risk", "T0"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for i in range(8)
    ]
    for p in procs:
        p.wait()
    ids = {t["id"] for t in json.load(open(os.path.join(run, "run.json")))["tasks"]}
    check("file lock: 8 parallel writers, no lost updates", all(str(10 + i) in ids for i in range(8)))

print(f"devops-run: {'all passed' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
