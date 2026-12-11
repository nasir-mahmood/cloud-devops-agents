#!/usr/bin/env python3
"""Build the Codex package from the same sources as the Claude Code plugin (single source of truth).

  python3 scripts/build_codex.py [--out dist/codex]

Output:
  skills/devops-<name>/SKILL.md                 every skill, renamed with a devops- prefix (no clashes in ~/.agents/skills)
  skills/devops-orchestrate/references/roles/   the 5 agent roles, loaded only when Codex plays that role
  AGENTS.md                                     short project rules to add to a repo used with Codex
Codex has no plugin hooks or subagents, so the Codex orchestrate skill uses the MCP tools
(devops_guard_check before infrastructure commands, devops_* for the run record) and plays roles in turn.
"""

import argparse
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFIX = "devops-"

CODEX_PREAMBLE = """> **Codex mode.** You have no plugin hooks and no subagents. Use the `cloud-devops-agents` MCP tools instead:
> - Before ANY infrastructure or remote command, call `devops_guard_check`. `deny` → never run it; `ask` → ask the user first.
> - Run record: `devops_start_run`, `devops_add_task`, `devops_submit_handoff`, `devops_run_checks`, `devops_review_pack`,
>   `devops_submit_review`, `devops_request_approval`, `devops_check_approval`, `devops_status`, `devops_report`.
> - Play each role in turn by reading `references/roles/<role>.md` only when you take that role.
> - Reviewer independence: do step A (`devops_review_pack` step a) and decide before opening step b. For high-risk work,
>   run the review in a fresh session: `codex exec "Act as qa-auditor (see references/roles/qa-auditor.md) for task <n>"`.
> - Approvals are human-only: after `devops_request_approval`, stop and ask the user to run `devops-run approve <n>`.

"""

AGENTS_MD = """# DevOps rules for AI agents (cloud-devops-agents)

- For DevOps work use the `devops-orchestrate` skill (quick / light / full).
- Before any infrastructure or remote command, call the MCP tool `devops_guard_check`; never run `deny`, ask me for `ask`.
- Done only with evidence: `devops_run_checks` PASS or an independent review PASS. Missing tool = skipped, never PASS.
- Zero extra cost: no paid cloud agents/APIs or billable resources without my approval. Read-only cloud credentials.
- T2 (real change / paid) needs my approval (`devops_request_approval`, then I run `devops-run approve N`). T3 (destructive) I run myself.
- Run-record files in `.devops/runs/` change only through the devops_* tools or `devops-run`.
"""


def rename_refs(text, names):
    for n in sorted(names, key=len, reverse=True):
        text = re.sub(rf"`{re.escape(n)}`", f"`{PREFIX}{n}`", text)
    return text


def build(out):
    if os.path.isdir(out):
        shutil.rmtree(out)
    skills_src = os.path.join(ROOT, "skills")
    names = sorted(d for d in os.listdir(skills_src) if os.path.isfile(os.path.join(skills_src, d, "SKILL.md")))
    for n in names:
        src = open(os.path.join(skills_src, n, "SKILL.md"), encoding="utf-8").read()
        fm = re.match(r"---\n(.*?)\n---\n(.*)", src, re.S)
        if not fm:
            sys.exit(f"bad frontmatter: skills/{n}")
        head = re.sub(r"^name:\s*\S+", f"name: {PREFIX}{n}", fm.group(1), flags=re.M)
        body = rename_refs(fm.group(2), names)
        if n == "orchestrate":
            body = re.sub(r"(^# .*\n)", lambda m: m.group(1) + "\n" + CODEX_PREAMBLE, body, count=1, flags=re.M)
        d = os.path.join(out, "skills", PREFIX + n)
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write(f"---\n{head}\n---\n{body}")
    roles = os.path.join(out, "skills", PREFIX + "orchestrate", "references", "roles")
    os.makedirs(roles)
    for p in sorted(os.listdir(os.path.join(ROOT, "agents"))):
        text = open(os.path.join(ROOT, "agents", p), encoding="utf-8").read()
        fm = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        desc = re.search(r"^description:\s*(.+)$", fm.group(1), re.M).group(1)
        with open(os.path.join(roles, p), "w", encoding="utf-8") as f:
            f.write(f"# Role: {p[:-3]}\n\n_{desc}_\n\n" + rename_refs(fm.group(2), names))
    with open(os.path.join(out, "AGENTS.md"), "w", encoding="utf-8") as f:
        f.write(AGENTS_MD)
    return names


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "dist", "codex"))
    a = ap.parse_args()
    names = build(a.out)
    print(f"built Codex package: {len(names)} skills + 5 roles + AGENTS.md -> {a.out}")


if __name__ == "__main__":
    main()
