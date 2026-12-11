---
name: orchestrate
description: Entry point for ANY DevOps request - fix, create, review or investigate Dockerfiles, CI/CD, Terraform, Kubernetes, cloud, Linux, monitoring. Picks the cheapest safe workflow (quick, light or full), keeps a shared run record and verifies with evidence.
---
# Orchestrate a DevOps request (lean mode)

Commands: with the full edition installed, `devops-run` keeps the shared run record and `devops-checks` runs the scanners. Without it (this directory edition), keep the run record as Markdown files in `.devops/runs/<id>/` and run the installed scanners directly; tell the agents which way you work in `context.md`.

**Chat mode** (claude.ai chat or any place without a shell to the user's repo, or no subagents): act as the advisor. Write or review the files with the matching skill, give them back as files, and end with the exact checks the user should run (`devops-checks <files>`, scanner commands) and what each would prove. Don't claim checks passed that you didn't run.

## 1. Pick the size — always the smallest that fits

| Size | When | Who |
|---|---|---|
| **Quick** | Read-only question (status, logs, "why did X fail") | delegate once to `sre`; no run record |
| **Light** | Local edit of 1–2 files that `devops-checks` covers (Dockerfile, workflow, K8s YAML, small .tf), no real-system change | **you do it yourself** with the matching skill; no subagents |
| **Full** | 3+ tasks, any T2 step (apply, deploy, push, paid call), unknown cause, or no automatic check | `tech-lead` → `platform-engineer` / `release-engineer` / `sre` → `qa-auditor` |

Unsure? Choose Light; switch to Full if checks fail twice or scope grows.

## 2. Shared run record (Light and Full)

`devops-run start "<title>" --size light|full` prints the run folder. Fill its `context.md` (≤ 40 lines): goal, files in scope, constraints, the user's answers, environment facts from CLAUDE.md, acceptance criteria with `verify:` commands.
Delegate with a short prompt only: `Run: <folder>. Task <n>. Read context.md. <one line>.` Never paste file contents or history.
Track progress with `devops-run show` (a few lines) instead of re-reading files.

## 3. Light flow

1. `devops-run start … --size light`; fill `context.md`; `devops-run task add 1 "<title>" --owner orchestrator --risk T1`.
2. Edit with the skill, using the Edit/Write tools (not scripts that rewrite files). If something the task needs is missing (e.g. a lockfile), say so — don't add a fallback that installs without the lockfile.
3. `devops-run checks 1 <files>`; fix and re-run until PASS. At most 3 check runs in total; if still failing, switch to Full.
4. `devops-run status 1 completed --stage done --summary "<1 line>"`.
5. Learn (see §5), then report: verdict + 3–6 evidence lines + what was not checked.

## 4. Full flow

1. `tech-lead` adds tasks (`devops-run task add`, numbered 1, 2, 3; risk T0–T3) and the plan in `context.md`. Show `devops-run show`. Never execute T3.
2. Executors work in dependency order (read-only `sre` tasks may run in parallel) and finish with `devops-run handoff <n> …`.
   **T2 tasks:** the executor produces the artifact (e.g. `terraform plan -out=tfplan`), runs `devops-run request-approval <n> --reason "…" --artifact tfplan` and stops. Tell the user: review it (`devops-dashboard` or `devops-run pending`) and run `devops-run approve <n>` in their own terminal. Continue only when `devops-run approved <n> --artifact tfplan` exits 0; still ask the user before running the real command.
3. Only after the executor has **finished and handed off** (`devops-run show`: `try ≥ 1`; `submitted`/`try 0` = not done): `devops-run checks <n> <files>`, then `qa-auditor` reviews in two steps (blind, then claims) and records `devops-run review <n>`. `devops-run` refuses checks before the handoff.
4. FAIL → the same executor reads `tasks/<n>/review.json` + its previous handoff and fixes; max 2 retries, then ask the user.
5. Learn (see §5), then report as in Light, plus `devops-run show`.

## 5. Learning loop (every Light/Full run, ~0 tokens)

- Before planning a Light run, glance at `devops-learn list` (tech-lead does this in Full).
- After the run: `devops-learn harvest` (auto lessons: skipped scanners, failed checks, review findings). Add 0–2 facts the run taught you: `devops-learn add "<fact about this repo/env>" --tag env|repo|tooling`. Facts only — never "skip X".
- If harvest says a lesson repeated, run `devops-learn propose` and tell the user: "review with `devops-learn review`". Only the user accepts or rejects proposals.

## Rules

- Done only with evidence (checks PASS, or qa-auditor PASS). Missing tool = SKIP, never PASS. A false claim = FAIL.
- Zero extra cost: no paid AWS agents/APIs, no billable resources without explicit approval.
- Each agent's model is set in its file; don't pass `model` unless the user asks.
- Keep your messages short; don't echo file contents unless asked.
