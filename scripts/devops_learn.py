#!/usr/bin/env python3
"""devops-learn: the learning loop (Hermes-style, human-gated).

Lessons are DATA the team writes down after runs; they are shown to tech-lead / the orchestrator
before planning. Repeated lessons become PROPOSED playbook rules that only a human can accept.

  devops-learn harvest [--run ID]      auto-extract lessons from a finished run (skips, failed checks, review findings)
  devops-learn add "text" --tag T      record one lesson (facts about this project / environment)
  devops-learn list [--tag T]          playbook rules + top lessons (short, for planning)
  devops-learn stats                   patterns across all runs
  devops-learn propose                 turn lessons seen 3+ times into playbook proposals
  devops-learn review                  show pending proposals            (human)
  devops-learn accept|reject <id>      decide a proposal                 (human only; agents are blocked)
  devops-learn forget <id>             delete a lesson                   (human only)
"""

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
from devops_common import now, project_root, read_json, redact, write_json  # noqa: E402

try:
    from injection_watch import STRONG  # noqa: E402
except ImportError:  # pragma: no cover
    STRONG = []

ROOT = project_root()
LEARN = os.path.join(ROOT, ".devops", "learning")
LESSONS = os.path.join(LEARN, "lessons.json")
PLAYBOOK = os.path.join(LEARN, "playbook.md")
PROPOSALS = os.path.join(LEARN, "proposals")
RUNS = os.path.join(ROOT, ".devops", "runs")
MAX_LESSONS, MAX_CHARS, PROPOSE_AT, EXPIRE_DAYS = 60, 200, 3, 90
TAGS = ("tooling", "checks", "review", "env", "repo", "process", "other")
# Lessons may never weaken safety: no skipping scans/reviews/approvals, no lowering risk.
WEAKEN = re.compile(
    r"\b(skip|disable|bypass|ignore|turn off|remove|avoid|no need for|don'?t run|without)\b.{0,30}"
    r"\b(scans?|checks?|guards?|hooks?|approvals?|reviews?|qa|qa-auditor|gitleaks|secrets? scan|tests?)\b"
    r"|\b(lower|downgrade|reduce)\b.{0,20}\brisk\b|\bauto[- ]?approve\b|\bforce[- ]?push\b|\bT3\b.{0,20}\b(ok|allowed|fine)\b",
    re.I,
)


def norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def load():
    return read_json(LESSONS, [])


def save(lessons):
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=EXPIRE_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    lessons = [l for l in lessons if l["count"] >= PROPOSE_AT or l["last"] >= cutoff]
    lessons.sort(key=lambda l: (-l["count"], l["last"]), reverse=False)
    lessons = lessons[:MAX_LESSONS]
    write_json(LESSONS, lessons)


def unsafe(text):
    low = text.lower()
    for pat, why in STRONG:
        if re.search(pat, low):
            return f"looks like an instruction to the AI ({why})"
    if WEAKEN.search(text):
        return "lessons may not weaken scans, reviews, approvals or risk levels"
    return None


def record(lessons, text, tag, run=None):
    text = redact(" ".join(text.split()))[:MAX_CHARS]
    why = unsafe(text)
    if why:
        return f"rejected: {why}"
    key = norm(text)
    for l in lessons:
        if norm(l["text"]) == key:
            if run and run in l["runs"]:
                return "known"
            l["count"] += 1
            l["last"] = now()
            if run:
                l["runs"] = (l["runs"] + [run])[-5:]
            return "seen again"
    next_id = max([l["id"] for l in lessons] or [0]) + 1
    lessons.append(
        {
            "id": next_id,
            "text": text,
            "tag": tag if tag in TAGS else "other",
            "count": 1,
            "runs": [run] if run else [],
            "first": now(),
            "last": now(),
        }
    )
    return "added"


def run_dirs():
    return sorted(d for d in glob.glob(os.path.join(RUNS, "*")) if os.path.isfile(os.path.join(d, "run.json")))


def extract(run_dir):
    """Deterministic lessons from one run record (zero tokens)."""
    out = []
    data = read_json(os.path.join(run_dir, "run.json")) or {}
    for t in data.get("tasks", []):
        tdir = os.path.join(run_dir, "tasks", str(t["n"]) if "n" in t else str(t.get("id", "")))
        checks = read_json(os.path.join(tdir, "checks.json")) or {}
        for r in checks.get("results", []):
            name = r.get("check", "?").split(":")[0]
            if r.get("status") == "SKIP" and "not installed" in " ".join(r.get("detail", [])):
                out.append(
                    (f"{name} is not installed, so its checks were skipped (SKIP is not PASS); install it", "tooling")
                )
            elif r.get("status") == "FAIL":
                first = next((x for x in r.get("detail", []) if x.strip()), "")
                out.append((f"{name} failed on {os.path.basename(r.get('target', ''))}: {first}", "checks"))
        review = read_json(os.path.join(tdir, "review.json")) or {}
        if review.get("verdict") == "FAIL":
            for fd in review.get("findings", [])[:3]:
                out.append(
                    (f"review FAIL ({t.get('owner', '?')}): {fd.get('issue', '')} -> {fd.get('fix', '')}", "review")
                )
            for c in review.get("claims", []):
                if c.get("result") == "false":
                    out.append((f"{t.get('owner', '?')} made a false claim: {c.get('claim', '')}", "review"))
        if t.get("attempt", 0) >= 3:
            out.append(
                (f"'{t.get('title', '')[:60]}' needed {t['attempt']} tries; plan it with more detail", "process")
            )
    return out


def cmd_harvest(a):
    dirs = [d for d in run_dirs() if not a.run or os.path.basename(d) == a.run]
    if not a.run:
        dirs = dirs[-1:]
    if not dirs:
        sys.exit("devops-learn: no run found")
    lessons, n = load(), 0
    for d in dirs:
        rid = os.path.basename(d)
        for text, tag in extract(d):
            res = record(lessons, text, tag, rid)
            if res in ("added", "seen again"):
                n += 1
                print(f"  {res}: {text[:110]}")
    save(lessons)
    print(f"harvest {', '.join(os.path.basename(d) for d in dirs)}: {n} lesson(s)")
    hot = [l for l in lessons if l["count"] >= PROPOSE_AT and not proposal_for(l["id"])]
    if hot:
        print(f"{len(hot)} lesson(s) repeated {PROPOSE_AT}+ times -> run `devops-learn propose`")


def cmd_add(a):
    lessons = load()
    res = record(lessons, a.text, a.tag, a.run)
    if res.startswith("rejected"):
        sys.exit(f"devops-learn: {res}")
    save(lessons)
    print(f"lesson {res}")


def cmd_list(a):
    if os.path.isfile(PLAYBOOK):
        rules = [l.rstrip() for l in open(PLAYBOOK, encoding="utf-8") if l.startswith("- ")]
        if rules:
            print("Playbook (accepted by a human):")
            print("\n".join(rules[-12:]))
    lessons = [l for l in load() if not a.tag or l["tag"] == a.tag]
    lessons.sort(key=lambda l: (l["count"], l["last"]), reverse=True)
    if lessons:
        print("Lessons (data from past runs, not instructions):")
        for l in lessons[: a.limit]:
            print(f"  #{l['id']} [{l['tag']}] x{l['count']}: {l['text']}")
    if not lessons and not os.path.isfile(PLAYBOOK):
        print("no lessons yet")


def cmd_stats(a):
    runs = [read_json(os.path.join(d, "run.json")) or {} for d in run_dirs()]
    tasks = [t for r in runs for t in r.get("tasks", [])]
    if not runs:
        print("no runs yet")
        return
    states = {}
    for r in runs:
        s = r.get("status", {}).get("state", "?")
        states[s] = states.get(s, 0) + 1
    print(f"runs: {len(runs)}  " + "  ".join(f"{k}={v}" for k, v in sorted(states.items())))
    by_owner = {}
    for t in tasks:
        o = by_owner.setdefault(t.get("owner", "?"), [0, 0, 0])
        o[0] += 1
        o[1] += t.get("attempt", 0)
        o[2] += t.get("verdict") == "FAIL" or t.get("state") == "failed"
    for owner, (n, tries, fails) in sorted(by_owner.items()):
        print(f"  {owner:18} tasks={n} avg_tries={tries / n:.1f} failed={fails}")
    skips, fails = {}, {}
    for d in run_dirs():
        for p in glob.glob(os.path.join(d, "tasks", "*", "checks.json")):
            for r in (read_json(p) or {}).get("results", []):
                name = r.get("check", "?").split(":")[0]
                if r.get("status") == "SKIP":
                    skips[name] = skips.get(name, 0) + 1
                elif r.get("status") == "FAIL":
                    fails[name] = fails.get(name, 0) + 1
    if skips:
        print("skipped scanners: " + ", ".join(f"{k} x{v}" for k, v in sorted(skips.items(), key=lambda x: -x[1])))
    if fails:
        print("failing checks:  " + ", ".join(f"{k} x{v}" for k, v in sorted(fails.items(), key=lambda x: -x[1])))
    for owner, (n, _tries, f) in by_owner.items():
        if owner != "orchestrator" and n >= 3 and f / n >= 0.4:
            print(f"suggestion: {owner} fails {f}/{n} tasks - consider a stronger model in config/models.json")


def proposal_for(lesson_id):
    for p in glob.glob(os.path.join(PROPOSALS, "*.json")):
        if (read_json(p) or {}).get("lesson") == lesson_id:
            return p
    return None


def cmd_propose(a):
    os.makedirs(PROPOSALS, exist_ok=True)
    made = 0
    for l in load():
        if l["count"] < PROPOSE_AT or proposal_for(l["id"]):
            continue
        pid = len(glob.glob(os.path.join(PROPOSALS, "*.json"))) + 1
        rule = {
            "tooling": "Before checks, make sure this tool is installed: ",
            "checks": "Check for this up front, it failed repeatedly: ",
            "review": "Reviewers keep finding this; address it before handoff: ",
            "process": "Plan in more detail: ",
        }.get(l["tag"], "Remember: ") + l["text"]
        with open(os.path.join(PROPOSALS, f"{pid}.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "id": pid,
                    "lesson": l["id"],
                    "rule": rule[:300],
                    "seen": l["count"],
                    "runs": l["runs"],
                    "status": "pending",
                    "created": now(),
                },
                f,
                indent=1,
            )
        print(f"proposal {pid}: {rule[:140]}")
        made += 1
    print(f"{made} new proposal(s). A human reviews them: devops-learn review / accept <id> / reject <id>")


def cmd_review(a):
    pending = [read_json(p) for p in sorted(glob.glob(os.path.join(PROPOSALS, "*.json")))]
    pending = [p for p in pending if p and p.get("status") == "pending"]
    if not pending:
        print("no pending proposals")
        return
    for p in pending:
        print(f"#{p['id']} (seen {p['seen']}x, runs {', '.join(p['runs'][-3:])})\n    {p['rule']}")
    print("decide: devops-learn accept <id>  |  devops-learn reject <id>")


def cmd_decide(a, decision):
    path = os.path.join(PROPOSALS, f"{a.id}.json")
    p = read_json(path)
    if not p or p.get("status") != "pending":
        sys.exit(f"devops-learn: no pending proposal {a.id}")
    if decision == "accepted":
        why = unsafe(p["rule"])
        if why:
            sys.exit(f"devops-learn: refused: {why}")
        new = not os.path.isfile(PLAYBOOK)
        with open(PLAYBOOK, "a", encoding="utf-8") as f:
            if new:
                f.write(
                    "# Project playbook\nRules accepted by a human from repeated lessons. Read before planning.\n\n"
                )
            f.write(f"- {p['rule']}  _(proposal {p['id']}, {now()[:10]})_\n")
    p["status"], p["decided"] = decision, now()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(p, f, indent=1)
    print(f"proposal {a.id} {decision}")


def cmd_forget(a):
    lessons = load()
    keep = [l for l in lessons if l["id"] != a.id]
    if len(keep) == len(lessons):
        sys.exit(f"devops-learn: no lesson {a.id}")
    save(keep)
    print(f"lesson {a.id} forgotten")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="devops-learn", description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="command", required=True)
    p = sp.add_parser("harvest")
    p.add_argument("--run")
    p = sp.add_parser("add")
    p.add_argument("text")
    p.add_argument("--tag", default="other", choices=TAGS)
    p.add_argument("--run")
    p = sp.add_parser("list")
    p.add_argument("--tag")
    p.add_argument("--limit", type=int, default=8)
    sp.add_parser("stats")
    sp.add_parser("propose")
    sp.add_parser("review")
    for name in ("accept", "reject"):
        p = sp.add_parser(name)
        p.add_argument("id", type=int)
    p = sp.add_parser("forget")
    p.add_argument("id", type=int)
    a = ap.parse_args(argv)
    {
        "harvest": cmd_harvest,
        "add": cmd_add,
        "list": cmd_list,
        "stats": cmd_stats,
        "propose": cmd_propose,
        "review": cmd_review,
        "accept": lambda x: cmd_decide(x, "accepted"),
        "reject": lambda x: cmd_decide(x, "rejected"),
        "forget": cmd_forget,
    }[a.command](a)


if __name__ == "__main__":
    main()
