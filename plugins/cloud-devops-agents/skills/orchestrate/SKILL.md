---
name: orchestrate
description: Entry point for ANY DevOps request - fix, create, review or investigate Dockerfiles, CI/CD, Terraform, Kubernetes, cloud, Linux, monitoring. Picks the cheapest safe workflow (quick, light or full), keeps a run record in Markdown and verifies with evidence.
---
# Orchestrate a DevOps request

This edition is instructions only: it has no helper commands and enforces nothing. Claude Code's permission settings
decide what runs, so ask the user before anything that changes a real system.

**Chat mode** (claude.ai chat, or no shell to the user's repo, or no subagents): act as the advisor. Write or review
the files with the matching skill, give them back as files, and end with the exact checks the user should run and
what each would prove. Don't claim checks passed that you didn't run.

## 1. Pick the size: always the smallest that fits

| Size | When | Who |
|---|---|---|
| **Quick** | Read-only question (status, logs, "why did X fail") | delegate once to `sre`; no run record |
| **Light** | Local edit of 1–2 files that a free check covers (Dockerfile, workflow, K8s YAML, small .tf), no real-system change | **you do it yourself** with the matching skill; no subagents |
| **Full** | 3+ tasks, any T2 step (apply, deploy, push, paid call), unknown cause, or no automatic check | `tech-lead` → `platform-engineer` / `release-engineer` / `sre` → `qa-auditor` |

Unsure? Choose Light; switch to Full if checks fail twice or scope grows.

## 2. Run record (Light and Full)

Create `.devops/runs/<yyyymmdd-hhmm>-<slug>/context.md` (≤ 40 lines): goal, files in scope, constraints, the user's
answers, acceptance criteria each with a `verify:` command. Per task, the agents write `tasks/<n>/handoff.md`,
`checks.md` and `review.md`. Delegate with a short prompt only: `Run: <folder>. Task <n>. Read context.md. <one line>.`

## 3. Checks

Run the built-in checks that fit the files: `terraform fmt -check` / `terraform validate`, `helm lint`,
`kubectl apply --dry-run=client`. Don't run or install third-party scanners yourself: give the user the exact
commands that fit (for example `hadolint`, `checkov`, `actionlint`, `kubeconform`, `tflint`, `cfn-lint`,
`ansible-lint`, `gitleaks`) to run on their machine, and use the output they paste back. Write each result (PASS,
FAIL or SKIPPED with the reason) to `checks.md`; a check nobody ran is SKIPPED, never PASS.

## 4. Light flow

1. Create the run folder and `context.md`.
2. Edit with the skill, using the Edit/Write tools. If something the task needs is missing (e.g. a lockfile), say so;
   don't add a fallback that installs without the lockfile.
3. Run the built-in checks and give the user the scanner commands; fix what they report. At most 3 rounds; if
   still failing, switch to Full.
4. Report: verdict + 3–6 evidence lines + what was not checked.

## 5. Full flow

1. `tech-lead` writes the numbered plan (risk T0–T3) into `context.md`. Never execute T3: tell the user.
2. Executors work in dependency order (read-only `sre` tasks may run in parallel) and write `handoff.md`.
   **T2 tasks:** the executor produces the artifact (e.g. `terraform plan -out=tfplan`) and stops. Show the user what
   it would change and ask in chat; continue only after they say yes, and still ask before the real command.
3. Only after an executor has written its `handoff.md`: run the checks, then `qa-auditor` reviews in two steps
   (blind, then claims); save its reply as `review.md`.
4. FAIL → the same executor reads `review.md` and its previous handoff and fixes; max 2 retries, then ask the user.
5. Optionally add 1–2 facts the run taught you to `.devops/lessons.md` (facts only, never "skip X"). Report as in Light.

## Rules

- Done only with evidence (checks PASS, or qa-auditor PASS). Missing tool = SKIPPED, never PASS. A false claim = FAIL.
- No paid cloud APIs and no billable resources without the user's explicit yes.
- Recommend a read-only cloud role for daily work, and keep Claude Code's approval prompts on.
- Keep your messages short; don't echo file contents unless asked.
