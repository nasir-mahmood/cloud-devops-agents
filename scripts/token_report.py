#!/usr/bin/env python3
"""Token usage per model and agent, from Claude Code's local transcripts.

Reads ~/.claude/projects/**/*.jsonl (main sessions and subagents), de-duplicates
streamed messages, and sums the usage fields the API reported.

  python3 scripts/token_report.py                         # last 2 hours, all projects
  python3 scripts/token_report.py --hours 24 --project ~/devops-lab/gate2
  python3 scripts/token_report.py --session latest        # only the newest session
  python3 scripts/token_report.py --json                  # machine-readable (for before/after)

Columns: input = new input tokens, cache_w = written to cache (~1.25x input price),
cache_r = read from cache (~0.1x input price), output = generated (incl. thinking).
"weighted" = input + 1.25*cache_w + 0.1*cache_r + 5*output, a rough input-token
equivalent for comparing runs on the same models (prices: check your plan/pricing page).
"""

import argparse
import contextlib
import glob
import json
import os
import sys
import time
from collections import defaultdict

AGENT_KEYS = ("agentType", "subagentType", "subagent_type", "agentName", "agent_type")


def weighted(u):
    return u["input"] + 1.25 * u["cache_w"] + 0.1 * u["cache_r"] + 5 * u["output"]


def agent_label(path, lines):
    for obj in lines[:50]:
        for k in AGENT_KEYS:
            v = obj.get(k) or (obj.get("message") or {}).get(k) if isinstance(obj, dict) else None
            if isinstance(v, str) and v:
                return v.split(":")[-1]
    if "subagents" in path.split(os.sep) or os.path.basename(path).startswith("agent-"):
        return "subagent"
    return "main"


def load(path):
    out = []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            with contextlib.suppress(ValueError):
                out.append(json.loads(line))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hours", type=float, default=2.0, help="look back this many hours (default 2)")
    ap.add_argument("--project", help="only sessions whose working directory is inside this folder")
    ap.add_argument("--session", help="session id, or 'latest'")
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"), help=argparse.SUPPRESS)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    cutoff = time.time() - a.hours * 3600
    files = [
        p for p in glob.glob(os.path.join(a.root, "**", "*.jsonl"), recursive=True) if os.path.getmtime(p) >= cutoff
    ]
    project = os.path.realpath(os.path.expanduser(a.project)) if a.project else None

    parsed = {p: load(p) for p in files}
    session_of = {}
    for p, lines in parsed.items():
        sid = next((o.get("sessionId") for o in lines if isinstance(o, dict) and o.get("sessionId")), None)
        session_of[p] = sid or os.path.basename(os.path.dirname(p))
    if a.session == "latest" and files:
        newest = max((p for p in files if "subagents" not in p.split(os.sep)), key=os.path.getmtime, default=None)
        a.session = session_of.get(newest)

    rows = defaultdict(lambda: {"requests": 0, "input": 0, "cache_w": 0, "cache_r": 0, "output": 0})
    seen = set()
    for p, lines in parsed.items():
        if a.session and session_of[p] != a.session:
            continue
        if project:
            cwd = next((o.get("cwd") for o in lines if isinstance(o, dict) and o.get("cwd")), "")
            if not os.path.realpath(cwd or "/nonexistent").startswith(project):
                continue
        label = agent_label(p, lines)
        for o in lines:
            if not isinstance(o, dict):
                continue
            msg = o.get("message") or {}
            usage, model = msg.get("usage"), msg.get("model")
            if msg.get("role") != "assistant" or not usage or not model or model == "<synthetic>":
                continue
            key = (msg.get("id"), o.get("requestId"))
            if key != (None, None) and key in seen:
                continue
            seen.add(key)
            r = rows[(model, label)]
            r["requests"] += 1
            r["input"] += usage.get("input_tokens", 0) or 0
            r["cache_w"] += usage.get("cache_creation_input_tokens", 0) or 0
            r["cache_r"] += usage.get("cache_read_input_tokens", 0) or 0
            r["output"] += usage.get("output_tokens", 0) or 0

    total = {"requests": 0, "input": 0, "cache_w": 0, "cache_r": 0, "output": 0}
    for r in rows.values():
        for k in total:
            total[k] += r[k]
    if a.json:
        print(
            json.dumps(
                {
                    "rows": [
                        {"model": m, "agent": g, **r, "weighted": round(weighted(r))}
                        for (m, g), r in sorted(rows.items())
                    ],
                    "total": {**total, "weighted": round(weighted(total))},
                },
                indent=2,
            )
        )
        return
    if not rows:
        print("No usage found. Widen --hours or check --project/--session.")
        return
    hdr = f"{'model':24} {'agent':18} {'req':>4} {'input':>9} {'cache_w':>9} {'cache_r':>10} {'output':>8} {'weighted':>10}"
    print(hdr)
    print("-" * len(hdr))
    for (m, g), r in sorted(rows.items(), key=lambda x: -weighted(x[1])):
        print(
            f"{m[:24]:24} {g[:18]:18} {r['requests']:>4} {r['input']:>9,} {r['cache_w']:>9,} {r['cache_r']:>10,} "
            f"{r['output']:>8,} {round(weighted(r)):>10,}"
        )
    print("-" * len(hdr))
    print(
        f"{'TOTAL':43} {total['requests']:>4} {total['input']:>9,} {total['cache_w']:>9,} {total['cache_r']:>10,} "
        f"{total['output']:>8,} {round(weighted(total)):>10,}"
    )


if __name__ == "__main__":
    sys.exit(main())
