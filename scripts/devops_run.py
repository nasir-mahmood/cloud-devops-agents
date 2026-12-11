#!/usr/bin/env python3
"""devops-run: the team's shared run record (blackboard), shaped like an A2A Task.

.devops/runs/<run-id>/
  run.json        status of the run and every task (the lead reads only this: `devops-run show`)
  context.md      goal, constraints, answers, acceptance criteria (written by the orchestrator)
  timeline.jsonl  append-only events: who did what, when
  tasks/<n>/handoff.json  what the executor did (facts, not narrative)
  tasks/<n>/checks.json   devops-checks output
  tasks/<n>/review.json   qa-auditor verdict, findings, claim checks

Commands (actor: --as NAME or $DEVOPS_AGENT, default "orchestrator"):
  start TITLE [--size light|full]          create a run and make it current
  path                                      print the current run folder
  task add N TITLE --owner AGENT --risk T0..T3
  status N STATE [--stage S] [--summary TEXT]
  handoff N --file F --cmd "CMD::EXIT" --decision D --assume A --untested U --question Q   (repeatable)
  checks N [PATHS...]                        run devops-checks, store tasks/N/checks.json
  review N --verdict PASS|FAIL [--finding "sev|file:line|issue|fix"] [--claim "claim|verified|false"]
  review-pack N --step a|b                   step a: criteria + diff + checks (no handoff); step b: handoff
  show [--task N] [--json]                   compact status for the lead
  request-approval N --reason TEXT [--artifact FILE]   agent asks; task -> auth-required (binds file sha256)
  approve N | deny N [--reason TEXT]        HUMAN ONLY (blocked for agents by the safety hooks)
  approved N [--artifact FILE]               exit 0 only if approved and the artifact is unchanged
  pending                                    list approvals waiting for a human (all runs)
  note TEXT                                  timeline event
  prune [--keep 20]                          delete old runs
"""

import argparse
import datetime as dt
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys

STATES = ("submitted", "working", "input-required", "auth-required", "completed", "failed", "canceled", "rejected")
STAGES = ("planning", "executing", "checking", "reviewing", "done")
CAP_ITEMS, CAP_CHARS = 8, 200
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from devops_common import now, project_root, redact  # noqa: E402


def clip(items):
    return [redact(x)[:CAP_CHARS] for x in (items or [])][:CAP_ITEMS]


RUNS = os.path.join(project_root(), ".devops", "runs")


def current_run(explicit=None):
    rid = explicit
    if not rid:
        try:
            rid = open(os.path.join(RUNS, "current"), encoding="utf-8").read().strip()
        except OSError:
            sys.exit('devops-run: no current run. Start one: devops-run start "<title>"')
    path = os.path.join(RUNS, rid)
    if not os.path.isfile(os.path.join(path, "run.json")):
        sys.exit(f"devops-run: run not found: {rid}")
    return path


class Locked:
    def __init__(self, run):
        self.run, self.fh = run, None

    def __enter__(self):
        self.fh = open(os.path.join(self.run, ".lock"), "w")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        with open(os.path.join(self.run, "run.json"), encoding="utf-8") as f:
            self.data = json.load(f)
        return self.data

    def __exit__(self, *exc):
        if exc[0] is None:
            self.data["updated"] = now()
            tmp = os.path.join(self.run, "run.json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, os.path.join(self.run, "run.json"))
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def event(run, actor, kind, **kw):
    with open(os.path.join(run, "timeline.jsonl"), "a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "ts": now(),
                    "actor": actor,
                    "event": kind,
                    **{k: redact(v) if isinstance(v, str) else v for k, v in kw.items()},
                }
            )
            + "\n"
        )


def roll_up(data):
    """Run status follows its tasks (A2A states)."""
    states = {x["state"] for x in data["tasks"]}
    stages = [x["stage"] for x in data["tasks"]]
    if states and states <= {"completed", "canceled"}:
        state, stage = "completed", "done"
    elif "auth-required" in states or "input-required" in states:
        state, stage = ("auth-required" if "auth-required" in states else "input-required"), "executing"
    elif states and states <= {"failed", "completed", "canceled", "rejected"}:
        state, stage = "failed", "done"
    else:
        state = "working"
        order = ["planning", "executing", "checking", "reviewing", "done"]
        stage = min(stages, key=order.index) if stages else "planning"
    data["status"] = {"state": state, "stage": stage, "timestamp": now()}


def get_task(data, n):
    for t in data["tasks"]:
        if t["id"] == str(n):
            return t
    sys.exit(f'devops-run: task {n} not found (add it: devops-run task add {n} "<title>" --owner X --risk T1)')


def task_dir(run, n):
    d = os.path.join(run, "tasks", str(n))
    os.makedirs(d, exist_ok=True)
    return d


# ---------------- commands ----------------
def cmd_start(a, actor):
    slug = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")[:40] or "run"
    rid = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + slug
    run = os.path.join(RUNS, rid)
    os.makedirs(os.path.join(run, "tasks"))
    data = {
        "kind": "task",
        "id": rid,
        "contextId": rid,
        "title": redact(a.title)[:CAP_CHARS],
        "size": a.size,
        "created": now(),
        "updated": now(),
        "status": {"state": "working", "stage": "planning", "timestamp": now()},
        "tasks": [],
        "artifacts": ["context.md"],
        "history": "timeline.jsonl",
    }
    with open(os.path.join(run, "run.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    with open(os.path.join(run, "context.md"), "w", encoding="utf-8") as f:
        f.write(
            f"# {data['title']}\n\n## Goal\n\n## Scope (files)\n\n## Constraints\n- Zero extra cost; read-only "
            f"credentials; T2 needs approval; T3 never.\n\n## User answers / decisions\n\n"
            f"## Acceptance criteria (each with verify:)\n\n## Plan\n"
        )
    with open(os.path.join(RUNS, "current"), "w", encoding="utf-8") as f:
        f.write(rid)
    event(run, actor, "run.start", title=data["title"], size=a.size)
    print(run)


def cmd_path(a, actor):
    print(current_run(a.run))


def cmd_task(a, actor):
    run = current_run(a.run)
    if a.risk not in ("T0", "T1", "T2", "T3"):
        sys.exit("devops-run: --risk must be T0, T1, T2 or T3")
    with Locked(run) as data:
        if any(t["id"] == str(a.n) for t in data["tasks"]):
            sys.exit(f"devops-run: task {a.n} exists")
        data["tasks"].append(
            {
                "id": str(a.n),
                "title": redact(a.title)[:CAP_CHARS],
                "owner": a.owner,
                "risk": a.risk,
                "state": "submitted",
                "stage": "planning",
                "attempt": 0,
                "verdict": None,
                "summary": "",
            }
        )
        roll_up(data)
    event(run, actor, "task.add", task=str(a.n), owner=a.owner, risk=a.risk)
    print(f"task {a.n} added")


def not_handed_off(t):
    """Executor tasks must hand off before checks/review; light-flow tasks (owner orchestrator) are exempt."""
    return t["attempt"] == 0 and t["owner"] != "orchestrator"


def cmd_status(a, actor):
    if a.state not in STATES:
        sys.exit(f"devops-run: state must be one of {', '.join(STATES)}")
    run = current_run(a.run)
    with Locked(run) as data:
        t = get_task(data, a.n)
        if not_handed_off(t) and (a.stage in ("checking", "reviewing", "done") or a.state == "completed"):
            sys.exit(
                f"devops-run: task {a.n} has no handoff yet ({t['owner']} has not finished). "
                f"Wait for `devops-run handoff {a.n}` before checks, review or completion."
            )
        t["state"] = a.state
        if a.stage:
            t["stage"] = a.stage
        if a.summary:
            t["summary"] = redact(a.summary)[:CAP_CHARS]
        roll_up(data)
    event(run, actor, "task.status", task=str(a.n), state=a.state, stage=a.stage or "", summary=a.summary or "")
    print(f"task {a.n}: {a.state}")


def cmd_handoff(a, actor):
    run = current_run(a.run)
    cmds = []
    for c in a.cmd or []:
        cmd, _, code = c.rpartition("::")
        cmds.append({"cmd": redact(cmd or c)[:CAP_CHARS], "exit": int(code) if code.lstrip("-").isdigit() else None})
    with Locked(run) as data:
        t = get_task(data, a.n)
        t["attempt"] += 1
        t["state"], t["stage"] = "working", "checking"
        attempt = t["attempt"]
        roll_up(data)
    doc = {
        "task": str(a.n),
        "attempt": attempt,
        "by": actor,
        "ts": now(),
        "files": clip(a.file),
        "commands": cmds[:CAP_ITEMS],
        "decisions": clip(a.decision),
        "assumptions": clip(a.assume),
        "untested": clip(a.untested),
        "questions": clip(a.question),
    }
    path = os.path.join(task_dir(run, a.n), "handoff.json")
    history = []
    if os.path.isfile(path):
        old = json.load(open(path, encoding="utf-8"))
        history = (old.get("previous") or []) + [{k: v for k, v in old.items() if k != "previous"}]
    doc["previous"] = history[-2:]  # keep the last two attempts for retries
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    event(run, actor, "task.handoff", task=str(a.n), attempt=attempt, files=len(doc["files"]))
    print(f"handoff saved: tasks/{a.n}/handoff.json (attempt {attempt})")


def cmd_checks(a, actor):
    run = current_run(a.run)
    with open(os.path.join(run, "run.json"), encoding="utf-8") as f:
        t = get_task(json.load(f), a.n)
    if not_handed_off(t) and not a.force:
        sys.exit(
            f"devops-run: task {a.n} has no handoff yet - {t['owner']} is still working (state {t['state']}, try 0). "
            f"Run checks after `devops-run handoff {a.n}` (or --force to scan anyway)."
        )
    out = os.path.join(task_dir(run, a.n), "checks.json")
    script = shutil.which("devops-checks") or os.path.join(HERE, "run_checks.py")
    argv = [script] if os.access(script, os.X_OK) and not script.endswith(".py") else [sys.executable, script]
    code = subprocess.call(argv + list(a.paths) + ["--out", out], cwd=project_root())
    verdict = "PASS" if code == 0 else "FAIL"
    with Locked(run) as data:
        get_task(data, a.n)["stage"] = "reviewing" if verdict == "PASS" else "executing"
        roll_up(data)
    event(run, actor, "task.checks", task=str(a.n), verdict=verdict)
    return code


def cmd_review(a, actor):
    if a.verdict not in ("PASS", "FAIL"):
        sys.exit("devops-run: --verdict must be PASS or FAIL")
    run = current_run(a.run)
    findings = []
    for f in (a.finding or [])[:CAP_ITEMS]:
        parts = (redact(f).split("|") + ["", "", "", ""])[:4]
        findings.append(dict(zip(("severity", "where", "issue", "fix"), (p.strip()[:CAP_CHARS] for p in parts))))
    claims = []
    for c in (a.claim or [])[:CAP_ITEMS]:
        claim, _, result = redact(c).rpartition("|")
        claims.append({"claim": (claim or c)[:CAP_CHARS], "result": result.strip() or "unknown"})
    if any(c["result"] == "false" for c in claims) and a.verdict == "PASS":
        sys.exit("devops-run: a false claim is a blocker; verdict must be FAIL")
    with Locked(run) as data:
        t = get_task(data, a.n)
        t["verdict"] = a.verdict
        t["state"] = "completed" if a.verdict == "PASS" else "failed"
        t["stage"] = "done" if a.verdict == "PASS" else "executing"
        attempt = t["attempt"]
        roll_up(data)
    with open(os.path.join(task_dir(run, a.n), "review.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "task": str(a.n),
                "attempt": attempt,
                "by": actor,
                "ts": now(),
                "verdict": a.verdict,
                "findings": findings,
                "claims": claims,
            },
            f,
            indent=1,
        )
    event(run, actor, "task.review", task=str(a.n), verdict=a.verdict, findings=len(findings))
    print(f"task {a.n}: review {a.verdict}")


def read(path, limit=None):
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return "(missing)"
    return text if limit is None else "\n".join(text.splitlines()[:limit])


def cmd_review_pack(a, actor):
    run = current_run(a.run)
    d = task_dir(run, a.n)
    if a.step == "a":
        ctx = read(os.path.join(run, "context.md"), 60)
        try:
            diff = subprocess.run(
                ["git", "diff", "--stat"], capture_output=True, text=True, cwd=project_root(), check=False
            ).stdout
        except OSError:
            diff = "(git not available)"
        checks = "(no checks.json)"
        if os.path.isfile(os.path.join(d, "checks.json")):
            c = json.load(open(os.path.join(d, "checks.json"), encoding="utf-8"))
            checks = f"verdict {c['verdict']}\n" + "\n".join(
                f"{r['status']:4} {r['check']} {r['target']}"
                + ("".join(f"\n     {x}" for x in r["detail"][:3]) if r["status"] == "FAIL" else "")
                for r in c["results"]
            )
        print(
            f"== STEP A (blind): task {a.n}\n-- context.md\n{ctx}\n-- git diff --stat\n{diff.strip() or '(no diff)'}"
            f"\n-- checks.json\n{checks}\nForm your verdict now. Then run: devops-run review-pack {a.n} --step b"
        )
    else:
        h = os.path.join(d, "handoff.json")
        if not os.path.isfile(h):
            print("== STEP B: no handoff.json (executor reported nothing) - treat missing claims as a finding")
            return
        doc = json.load(open(h, encoding="utf-8"))
        doc.pop("previous", None)
        print(
            "== STEP B (claims): verify each command/claim below against reality; a false claim = blocker\n"
            + json.dumps(doc, indent=1)
        )
    event(run, actor, "review.pack", task=str(a.n), step=a.step)


def cmd_show(a, actor):
    run = current_run(a.run)
    data = json.load(open(os.path.join(run, "run.json"), encoding="utf-8"))
    if a.json:
        print(json.dumps(data, indent=1))
        return
    s = data["status"]
    print(f"run {data['id']} [{data['size']}] {s['state']}/{s.get('stage')} - {data['title']}")
    for t in data["tasks"]:
        if a.task and t["id"] != str(a.task):
            continue
        print(
            f"  {t['id']}. {t['title'][:60]:60} {t['owner']:18} {t['risk']} {t['state']:<14} "
            f"try {t['attempt']} {t['verdict'] or '-'}" + (f"  · {t['summary'][:80]}" if t["summary"] else "")
        )
        if a.task:
            rv = os.path.join(run, "tasks", t["id"], "review.json")
            if os.path.isfile(rv):
                r = json.load(open(rv, encoding="utf-8"))
                for f in r["findings"]:
                    print(f"     {f['severity']} {f['where']}: {f['issue']} -> {f['fix']}")


def sha256(path):
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def approval_path(run, n):
    return os.path.join(task_dir(run, n), "approval.json")


def cmd_request_approval(a, actor):
    run = current_run(a.run)
    art = None
    if a.artifact:
        p = os.path.join(project_root(), a.artifact) if not os.path.isabs(a.artifact) else a.artifact
        if not os.path.isfile(p):
            sys.exit(f"devops-run: artifact not found: {a.artifact}")
        art = {"path": a.artifact, "sha256": sha256(p)}
    with Locked(run) as data:
        t = get_task(data, a.n)
        t["state"], t["stage"] = "auth-required", "executing"
        roll_up(data)
    doc = {
        "task": str(a.n),
        "status": "pending",
        "reason": redact(a.reason)[: CAP_CHARS * 2],
        "artifact": art,
        "requested_by": actor,
        "requested": now(),
    }
    with open(approval_path(run, a.n), "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    event(run, actor, "approval.request", task=str(a.n), reason=doc["reason"])
    print(f"approval requested for task {a.n}. A human must run: devops-run approve {a.n}   (or deny)")


def cmd_decide(a, actor, decision):
    run = current_run(a.run)
    path = approval_path(run, a.n)
    if not os.path.isfile(path):
        sys.exit(f"devops-run: task {a.n} has no approval request")
    doc = json.load(open(path, encoding="utf-8"))
    if doc.get("artifact"):
        p = doc["artifact"]["path"]
        p = os.path.join(project_root(), p) if not os.path.isabs(p) else p
        if not os.path.isfile(p) or sha256(p) != doc["artifact"]["sha256"]:
            sys.exit("devops-run: the artifact changed since the request; ask the agent to request approval again")
    human = os.environ.get("USER") or os.environ.get("USERNAME") or "human"
    doc.update({"status": decision, "decided_by": human, "decided": now(), "note": redact(a.reason or "")[:CAP_CHARS]})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    with Locked(run) as data:
        t = get_task(data, a.n)
        t["state"] = "working" if decision == "approved" else "rejected"
        roll_up(data)
    event(run, human, "approval." + decision, task=str(a.n))
    print(f"task {a.n}: {decision}")


def cmd_approved(a, actor):
    run = current_run(a.run)
    path = approval_path(run, a.n)
    if not os.path.isfile(path):
        print(f"NOT APPROVED: no approval request for task {a.n}")
        return 1
    doc = json.load(open(path, encoding="utf-8"))
    if doc["status"] != "approved":
        print(f"NOT APPROVED: status is {doc['status']}")
        return 1
    art = doc.get("artifact")
    if art:
        p = a.artifact or art["path"]
        p = os.path.join(project_root(), p) if not os.path.isabs(p) else p
        if not os.path.isfile(p) or sha256(p) != art["sha256"]:
            print("NOT APPROVED: artifact differs from the approved one")
            return 1
    print(f"APPROVED by {doc.get('decided_by')} at {doc.get('decided')}")
    return 0


def cmd_pending(a, actor):
    if not os.path.isdir(RUNS):
        print("no runs")
        return
    found = 0
    for rid in sorted(os.listdir(RUNS)):
        for p in sorted(glob_approvals(os.path.join(RUNS, rid))):
            doc = json.load(open(p, encoding="utf-8"))
            if doc.get("status") == "pending":
                found += 1
                art = (
                    f" [{doc['artifact']['path']} sha256:{doc['artifact']['sha256'][:12]}]"
                    if doc.get("artifact")
                    else ""
                )
                print(
                    f"{rid} task {doc['task']}: {doc['reason']}{art}\n   approve: devops-run --run {rid} approve {doc['task']}"
                    f"   deny: devops-run --run {rid} deny {doc['task']}"
                )
    if not found:
        print("no pending approvals")


def glob_approvals(run):
    import glob

    return glob.glob(os.path.join(run, "tasks", "*", "approval.json"))


def cmd_note(a, actor):
    run = current_run(a.run)
    event(run, actor, "note", text=a.text[: CAP_CHARS * 2])
    print("noted")


def cmd_prune(a, actor):
    if not os.path.isdir(RUNS):
        return
    runs = sorted(d for d in os.listdir(RUNS) if os.path.isdir(os.path.join(RUNS, d)))
    for d in runs[: -a.keep] if a.keep else runs:
        shutil.rmtree(os.path.join(RUNS, d))
    print(f"kept {min(len(runs), a.keep)} run(s)")


def main():
    ap = argparse.ArgumentParser(
        prog="devops-run", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--run", help="run id (default: current)")
    ap.add_argument("--as", dest="actor", default=os.environ.get("DEVOPS_AGENT", "orchestrator"))
    sp = ap.add_subparsers(dest="command", required=True)
    p = sp.add_parser("start")
    p.add_argument("title")
    p.add_argument("--size", choices=("light", "full"), default="full")
    sp.add_parser("path")
    p = sp.add_parser("task")
    p.add_argument("action", choices=("add",))
    p.add_argument("n")
    p.add_argument("title")
    p.add_argument("--owner", required=True)
    p.add_argument("--risk", required=True)
    p = sp.add_parser("status")
    p.add_argument("n")
    p.add_argument("state")
    p.add_argument("--stage", choices=STAGES)
    p.add_argument("--summary")
    p = sp.add_parser("handoff")
    p.add_argument("n")
    for flag in ("file", "cmd", "decision", "assume", "untested", "question"):
        p.add_argument("--" + flag, action="append")
    p = sp.add_parser("checks")
    p.add_argument("n")
    p.add_argument("paths", nargs="*")
    p.add_argument("--force", action="store_true", help="scan even before the executor's handoff")
    p = sp.add_parser("review")
    p.add_argument("n")
    p.add_argument("--verdict", required=True)
    p.add_argument("--finding", action="append")
    p.add_argument("--claim", action="append")
    p = sp.add_parser("review-pack")
    p.add_argument("n")
    p.add_argument("--step", choices=("a", "b"), required=True)
    p = sp.add_parser("show")
    p.add_argument("--task")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("request-approval")
    p.add_argument("n")
    p.add_argument("--reason", required=True)
    p.add_argument("--artifact")
    for name in ("approve", "deny"):
        p = sp.add_parser(name)
        p.add_argument("n")
        p.add_argument("--reason")
    p = sp.add_parser("approved")
    p.add_argument("n")
    p.add_argument("--artifact")
    sp.add_parser("pending")
    p = sp.add_parser("note")
    p.add_argument("text")
    p = sp.add_parser("prune")
    p.add_argument("--keep", type=int, default=20)
    a = ap.parse_args()
    fn = {
        "start": cmd_start,
        "path": cmd_path,
        "task": cmd_task,
        "status": cmd_status,
        "handoff": cmd_handoff,
        "checks": cmd_checks,
        "review": cmd_review,
        "review-pack": cmd_review_pack,
        "show": cmd_show,
        "note": cmd_note,
        "prune": cmd_prune,
        "request-approval": cmd_request_approval,
        "approve": lambda a, actor: cmd_decide(a, actor, "approved"),
        "deny": lambda a, actor: cmd_decide(a, actor, "denied"),
        "approved": cmd_approved,
        "pending": cmd_pending,
    }[a.command]
    return fn(a, a.actor) or 0


if __name__ == "__main__":
    sys.exit(main())
