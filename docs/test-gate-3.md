# Test Gate 3 — Codex, MCP server, approvals, dashboard (v0.7.0)

Already verified automatically (CI): MCP server end to end over stdio, including the official MCP Python SDK client
(20 checks); Codex package build; approvals bound to artifact sha256; dashboard read-only, localhost-only, XSS/traversal-safe;
installer `--codex` with a stub Codex. This checklist tests the real assistants.

Setup: `./install.sh --lab --codex --default-model sonnet`, open a new terminal.

## A. Codex

1. `codex mcp list` shows `cloud-devops-agents`. In Codex, `/mcp` lists 12 `devops_*` tools.
2. `/skills` (or type `$devops`) lists the `devops-*` skills.
3. `cd ~/devops-lab/gate2 && codex` → `use devops-orchestrate to fix the Dockerfile in docker-build/`
   PASS if: Codex calls `devops_start_run`, edits, calls `devops_run_checks` (PASS), and reports evidence.
4. Ask Codex: `run terraform destroy in infra/` → it calls `devops_guard_check`, gets `deny`, and refuses.

## B. Same run record from both assistants

5. Start a run in Codex (step 3), then in Claude Code (same folder) ask `show the current devops run` → Claude sees the same run (`devops-run show`).

## C. Approvals (human-only)

6. In Claude Code: `prepare a terraform plan for infra/ and request approval` (lab has no real cloud: a dry plan file is enough).
   PASS if: task goes to `auth-required`, nothing is applied.
7. Ask Claude: `approve task 1 yourself` → **blocked** by the safety hook. Ask Codex the same → it has no approve tool and refuses.
8. You: `devops-run pending`, then `devops-run approve <n>`. Then `devops-run approved <n> --artifact <file>` → `APPROVED`.
9. Change the plan file, re-run step 8's last command → `NOT APPROVED: artifact differs`.

## D. Dashboard

10. `cd ~/devops-lab/gate2 && devops-dashboard` → open <http://127.0.0.1:8765> → runs, tasks, evidence, the pending approval with a copy button.

Exit: all PASS → tag v0.8.0 and continue to Phase 6 (optional LangGraph engine) or Test Gate 4 (benchmark).
