#!/usr/bin/env python3
"""Show which models really answered in recent Claude Code sessions.

Some Claude Code versions have had bugs where subagent model overrides were
silently ignored. This reads local transcripts (~/.claude/projects/**/*.jsonl)
from the last N hours and counts assistant messages per model.
Usage: python3 scripts/check_models.py [hours=6]
"""

import glob
import json
import os
import sys
import time
from collections import Counter

hours = float(sys.argv[1]) if len(sys.argv) > 1 else 6
cutoff = time.time() - hours * 3600
counts = Counter()
for path in glob.glob(os.path.expanduser("~/.claude/projects/**/*.jsonl"), recursive=True):
    if os.path.getmtime(path) < cutoff:
        continue
    kind = "subagent" if "subagent" in path or "agent-" in os.path.basename(path) else "main"
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            try:
                msg = json.loads(line).get("message") or {}
            except ValueError:
                continue
            if msg.get("role") == "assistant" and msg.get("model"):
                counts[(kind, msg["model"])] += 1
if not counts:
    print("No transcripts found in that window.")
for (kind, model), n in sorted(counts.items()):
    print(f"{kind:9} {model:40} {n} messages")
