#!/usr/bin/env python3
"""token_report.py on synthetic transcripts. Run: python3 tests/test_token_report.py"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def msg(model, mid, inp, cw, cr, out, cwd):
    return {
        "type": "assistant",
        "sessionId": "s1",
        "cwd": cwd,
        "requestId": "r" + mid,
        "message": {
            "role": "assistant",
            "id": mid,
            "model": model,
            "usage": {
                "input_tokens": inp,
                "cache_creation_input_tokens": cw,
                "cache_read_input_tokens": cr,
                "output_tokens": out,
            },
        },
    }


with tempfile.TemporaryDirectory() as tmp:
    proj = os.path.join(tmp, "projects", "-lab")
    os.makedirs(os.path.join(proj, "s1", "subagents"))
    main_lines = [
        msg("claude-sonnet-x", "m1", 100, 1000, 0, 50, "/lab"),
        msg("claude-sonnet-x", "m1", 100, 1000, 0, 50, "/lab"),  # streamed duplicate
        msg("claude-sonnet-x", "m2", 10, 0, 1000, 20, "/lab"),
    ]
    sub_lines = [
        {"agentType": "cloud-devops-agents:tech-lead", "sessionId": "s1", "cwd": "/lab"},
        msg("claude-haiku-x", "h1", 5, 200, 0, 30, "/lab"),
    ]
    with open(os.path.join(proj, "s1.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in main_lines))
    with open(os.path.join(proj, "s1", "subagents", "agent-1.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(x) for x in sub_lines))
    out = subprocess.run(
        [
            sys.executable,
            os.path.join(ROOT, "scripts", "token_report.py"),
            "--root",
            os.path.join(tmp, "projects"),
            "--json",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    data = json.loads(out)
    rows = {(r["model"], r["agent"]): r for r in data["rows"]}
    checks = [
        ("de-duplicates streamed messages", rows[("claude-sonnet-x", "main")]["requests"] == 2),
        (
            "sums input/cache/output",
            rows[("claude-sonnet-x", "main")]["cache_r"] == 1000 and rows[("claude-sonnet-x", "main")]["output"] == 70,
        ),
        ("labels subagent by agent type", ("claude-haiku-x", "tech-lead") in rows),
        ("total weighted is positive", data["total"]["weighted"] > 0),
    ]
fails = 0
for name, ok in checks:
    print(("ok  " if ok else "FAIL") + " " + name)
    fails += not ok
print(f"token report: {'all passed' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
