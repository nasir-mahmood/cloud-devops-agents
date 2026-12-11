#!/usr/bin/env python3
"""File guard (PreToolUse on Write/Edit/MultiEdit/NotebookEdit).

Protects the shared run record: run.json, handoff/checks/review/approval JSON and the
timeline change only through `devops-run` (validated, redacted, locked, audited).
context.md and other files stay editable. Approvals are human-only.
"""

import json
import re
import sys

PROTECTED = re.compile(
    r"(^|/)\.devops/(runs/[^/]+/(run\.json|timeline\.jsonl|tasks/[^/]+/(handoff|checks|review|approval)\.json)|learning/.+)$"
)


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    ti = data.get("tool_input") or {}
    path = str(ti.get("file_path") or ti.get("notebook_path") or "").replace("\\", "/")
    if not PROTECTED.search(path):
        sys.exit(0)
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": "cloud-devops-agents: run-record files change only through `devops-run` "
                    "(approvals only by a human). Edit context.md freely.",
                }
            }
        )
    )


if __name__ == "__main__":
    main()
