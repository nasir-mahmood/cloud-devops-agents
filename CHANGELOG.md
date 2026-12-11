# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · versions: [SemVer](https://semver.org/).

## [1.3.3] — 2026-12-11

- Directory edition: the agents no longer run or install third-party scanners or local clusters. They give the user
  the exact scanner commands and use the output pasted back; built-in checks (`terraform validate`, `helm lint`,
  `kubectl --dry-run`) still run. The README no longer links to or asks anyone to install the full edition.
- Test: every edition file that names a scanner carries the user-runs-it note.

## [1.3.2] — 2026-12-11

### Fixed

- Directory edition is self-contained (policy 2B/2D: no undelivered features or outside tools): no `devops-*` helper commands remain. The run record is plain Markdown (`context.md`, `handoff.md`, `checks.md`, `review.md`), checks call the free scanners by name, T2 approvals are asked in chat, and the edition has its own `orchestrate` skill. The build fails if a helper command is left.
- Edition README has five working example prompts (policy 3E) and says which scanners to install.
- Edition instructions match each agent's tools: qa-auditor (no write tools) replies with its review and the orchestrator saves `review.md`; the README lists exactly which agents can write files.

## [1.3.1] — 2026-12-11

### Fixed

- Directory edition, after the directory's policy check ("a safety or privacy claim that the tools contradict"): the listing and README now state that the edition is instructions only and enforces nothing (agents have Bash; Claude Code's permission settings decide what runs), and every claim of a safety hook, guard or router was reworded in its skills and agents. `PRIVACY.md` says the same.

## [1.3.0] — 2026-12-11

### Added

- **Directory edition** in `plugins/cloud-devops-agents/` for Anthropic's plugin directory, which accepts only Markdown, JSON and images from publishers that are not a Verified organization: the 5 agents (frontmatter limited to name, description, tools, model) and 24 skills, the icon and manifest; no hooks, scripts or installer. A Markdown run record and direct scanner use replace `devops-run`/`devops-checks` when they are not installed.
- The edition's manifest leaves out `network`, `icon` (the directory finds `.claude-plugin/icon.png` itself), `documentationUrl` and `supportUrl`, so it validates without warnings; its description no longer says "API keys", which the scanner read as credential use. It also leaves out `network` (not accepted from non-verified publishers) and has its own description, since it has no hooks or scanner tooling.
- `scripts/build_directory_edition.py` builds it from the full plugin (one source of truth); `--check` and `tests/test_directory_edition.py` keep it in sync and inside the rules; CI validates both editions.

### Changed

- Listing: the edition names its icon again (the listing reads the field) and sets support, documentation, privacy policy (`PRIVACY.md`: no data collected or sent) and terms (MIT license) links.
- CI split: `ci` (about 1 minute) on every push runs lint, both editions, gitleaks and the fast tests; `ci-full` runs every test with the scanners on pull requests, on changes to code it covers, on release tags, weekly and on demand. pip downloads are cached.

### Fixed

- `gitleaks` false positive in `tests/fixture_secrets.py` (example key pieces, allowlisted).
- CI actions: `actions/checkout` v7, `actions/setup-python` v7.

## [1.2.1] — 2026-12-11

### Added

- Directory listing icon (`.claude-plugin/icon.png`), `documentationUrl`, `supportUrl`, and `network.hosts` declaring the hosts the skills reach through the user's own CLIs (AWS, GCP, Azure, GitHub). The plugin itself sends nothing.

### Fixed

- Repo links and the team settings template point to `nasir-mahmood/cloud-devops-agents`.

## [1.2.0] — 2026-12-08

### Changed

- **Renamed to Cloud DevOps Agents (`cloud-devops-agents`)** for search: "cloud", "devops" and "agents" are the words people type. AWS, EKS, Terraform and Kubernetes are in the display name, description and keywords. The installer removes the earlier `devops-orchestrator` and `devops-guardcrew` registrations. Slash command: `/cloud-devops-agents:orchestrate`.
- README: a "Built for what cloud engineers do every day" table, AWS example prompts, cost FAQ; launch kit with an AWS-first description and topics.

### Added: AWS pack (24 skills total)

- `aws-cost-optimization` (FinOps waste checks, free sources first), `aws-iam-review` (least privilege, credential report, OIDC trust), `aws-eks-operations` (upgrades, insights, Pod Identity, IP exhaustion), `aws-ecs-fargate` (stopped-task reasons, roles, safe deploys), `aws-serverless` (Lambda, SQS, API Gateway), `aws-cloudformation-cdk` (cfn-lint, change sets, drift, cdk-nag), `aws-well-architected` (six-pillar scored report), `aws-networking` ("why can't A reach B").
- `devops-checks` detects CloudFormation templates and runs cfn-lint + checkov; the installer adds cfn-lint.

### Added: concurrency checks in CI

- `cicd-pipelines` adds a separate job with free race detectors when code is concurrent: Go `-race`, ThreadSanitizer (C/C++), Miri and loom (Rust), SpotBugs and jcstress (Java). A race report fails the build.
- Roadmap: watching AWS Project C2 for an optional integration once it is generally available; GCP and Azure packs planned.

### Added: macOS support

- `install.sh` runs on macOS (Intel and Apple Silicon): Homebrew for git/python/pipx, the scanners, gitleaks and `--k8s-tools` (kind, kubernetes-cli, helm, kubeconform, conftest, trivy, ansible-lint); PATH goes into `~/.zshrc`; a clear message if Homebrew is missing; `shasum` fallback for checksums.
- Python baseline lowered to 3.9, so the macOS system Python works; tested under 3.9.
- Installer test simulates macOS (stub `brew`/`sw_vers`).
- Fixed on a real Mac: the dashboard refused runs whose project path went through a symlink (macOS `/var` → `/private/var`), and the installer stopped silently when a self-test failed without a FAIL line. It now shows the end of the output and carries on.

## [1.1.0] — 2026-12-08

### Changed

- **Renamed to DevOps GuardCrew (`devops-guardcrew`).** The installer removes the old `devops-orchestrator` registration and files automatically. The slash command is now `/devops-guardcrew:orchestrate`.
- Author Nasir Mahmood; homepage, repository, displayName and keywords in `plugin.json`; MIT license holder.
- README rewritten for GitHub search and the directory review: badges, a "Why" table, a 2-minute quick start (marketplace, installer, claude.ai upload), a diagram, example prompts, "What this plugin runs and sends", and a FAQ.

### Added

- Works without `install.sh`: when the helper commands are not on PATH, the session note gives the plugin's own script paths, and the orchestrator writes them into the run's `context.md` for the agents.
- Chat mode in the `orchestrate` skill (claude.ai chat: an advisor that hands over files and the checks to run).
- `scripts/set_owner.py <github-user>` fills in every repo link; `docs/launch-kit.md` (GitHub topics, description, where to list it, posts); directory submission steps in `docs/publishing.md`.

### Fixed

- No credential-shaped strings are committed: the secrets-hygiene test fixture is generated at test time (`tests/fixture_secrets.py`).

## [1.0.0] — 2026-12-08

First complete release: all planned phases done except Phase 6 (LangGraph fallback, on hold).

### Added — Phase 9: real verification (free, optional tools)

- `devops-checks` adds **conftest** policy checks (`policies/kubernetes/workload-security.rego`: non-root, no privilege escalation, limits/requests, pinned images, no privileged/hostNetwork; readiness probe warning), **trivy config** next to checkov, **helm lint** + rendered `kubeconform`/conftest per chart, **ansible-lint** for playbooks.
- `devops-checks --image <name>`: trivy image scan (HIGH/CRITICAL, fixable).
- `devops-checks --cluster`: `kubectl apply --dry-run=server` only on a local `kind-*` context; never on other clusters.
- `devops-lab up|status|down`: local kind practice cluster. `kind delete` / `devops-lab down` ask first (guard).
- `./install.sh --k8s-tools`: kind, kubectl, helm, kubeconform, conftest, trivy (pinned, sha256-verified) and ansible-lint.

### Added — Phase 10: skills (16 total)

- `helm-charts`, `ansible-playbooks`, `incident-response` (triage → mitigation → blameless postmortem → runbook), `dependency-updates` (pinning, safe updates, Dependabot/Renovate).

### Added — Phase 12: publishing

- `docs/publishing.md` (own GitHub marketplace, Anthropic directory, release checklist) and a tag-driven `release` workflow (tag must equal `VERSION`).
- `plugin.json` license corrected to MIT (matches `LICENSE`); descriptions updated.

### Phase 13: Codex

- Codex package now carries all 16 skills (`./install.sh --codex`); see `docs/test-gate-3.md`.

## [0.8.0] — 2026-12-04

### Changed — Phase 8.5: standardize

- Shared helpers in `scripts/devops_common.py` (project root, time, redaction, JSON I/O); duplicated copies removed from scripts and hooks.
- Python linted and formatted with ruff (`pyproject.toml`); every subprocess has an explicit `check=`; the hidden-character regex uses escapes.
- pytest runs every test script (`tests/conftest.py`); scripts still run on their own.
- One version source: `VERSION` + `scripts/check_version.py` (`--set X.Y.Z`).
- CI split into lint (ruff, yamllint, markdownlint, shellcheck, actionlint), validate (`claude plugin validate`) and test (pytest, gitleaks).
- Repo standards: `.editorconfig`, `.pre-commit-config.yaml`, MIT `LICENSE`, `CODEOWNERS`, PR/issue templates, `docs/coding-standards.md`.
- Markdown fixes: blank lines after tables (text was rendering inside them), linux-admin commands as a list (pipes broke the table).

### Added — Phase 11: learning loop (Hermes-style, human-gated)

- `devops-learn`: `harvest` turns each run record into lessons (skipped scanners, failed checks, review findings, false claims, many retries) with zero tokens; `add` records facts about the repo/env; `list` shows playbook rules + top lessons; `stats` finds patterns across runs (avg tries per role, skipped scanners, failing checks, model upgrade hints).
- Lessons repeated 3+ times become playbook **proposals**; only a human can `accept`/`reject` (command guard denies agents; file guard blocks direct edits of `.devops/learning/`).
- Safety filter: lessons that address the AI or would weaken scans, reviews, approvals or risk tiers are rejected (also enforced on accept).
- tech-lead reads `devops-learn list` before planning; orchestrate skill runs harvest after every Light/Full run.
- MCP: `devops_lessons`, `devops_learn` (14 tools); accept/reject intentionally not exposed.

## [0.7.2] — 2026-12-04

### Fixed

- Full flow race: the orchestrator ran checks while platform-engineer was still working. `devops-run checks` and stages `checking`/`reviewing`/`done` are now refused until the executor's handoff exists (`--force` to scan anyway).
- Executors (platform-engineer, release-engineer, sre) mark their task `working / executing` when they start, so `devops-run show` and the dashboard reflect real progress.
- Orchestrate skill: `submitted` / `try 0` means not done; Light flow edits with Edit/Write (no rewrite scripts), no `|| npm install` style fallbacks, at most 3 check runs before switching to Full.

### Added

- Installer installs actionlint (pipx `actionlint-py`) so GitHub Actions workflows are linted, not skipped.
- gitleaks in `devops-checks` when installed (redacted output); installer installs it from apt when available (optional).

## [0.7.1] — 2026-12-04

### Fixed

- `test_run_checks` depended on checkov's finding order (failed with other checkov versions); tests now assert the FAIL result.
- `devops-checks` shows `... +N more` when it shortens a scanner's findings.

## [0.7.0] — 2026-12-04 (Codex, MCP, approvals, dashboard)

### Added

- **MCP server** `devops-mcp` (STDIO, zero dependencies, 12 tools): run record, checks, two-step review, approvals request/check, guard check, report. Verified with the official MCP Python SDK client.
- **OpenAI Codex support**: `install.sh --codex` builds a Codex package from the same sources (`devops-*` skills in `~/.agents/skills`, 5 roles as references, AGENTS.md) and registers the MCP server.
- **Human-only approvals** bound to the artifact's sha256: `devops-run request-approval / approve / deny / approved / pending`. Agents are blocked from approving (guard + new `file_guard.py` hook; no MCP approve tool).
- **Dashboard** `devops-dashboard`: read-only, offline, 127.0.0.1; runs, tasks, evidence, approvals to copy, logs.
- Skills (from vetted sources, own wording): terraform-review failure modes, `terraform test`, `moved`/`import` blocks; cicd-pipelines Jenkins + Azure DevOps; secrets-hygiene Vault.
- `devops-checks` scans `.gitlab-ci.yml` and `azure-pipelines.yml`.
- Docs: test-gate-3, MCP security checklist, companion skills.

## [0.6.0] — 2026-12-03 (lean mode)

### Added

- Three workflow sizes in `orchestrate`: quick / light (no subagents) / full.
- Shared run record `devops-run` (`.devops/runs/<id>/`: run.json in A2A Task shape, context.md, timeline.jsonl, per-task handoff/checks/review) with redaction, size caps and file locking.
- Two-step independent review: blind (criteria, diff, checks) then claim verification of the executor's handoff; a false claim is a blocker.
- `devops-checks` (zero-token scanners), `devops-tokens` (usage per model/agent), installer `--default-model`.
- Agents: `effort`, `maxTurns`, `omitClaudeMd`; prompts trimmed to ~150–200 words (enforced ≤ 300).
- Startup tip when the main session runs on Opus.

### Fixed

- Injection watch flagged ordinary code (`curl … | sh` in a Dockerfile): code patterns now count only with AI-directed text.
- Logs were written in subfolders after `cd`: router/security logs now go to the project root.
- Guard blocked a heredoc that only mentioned `curl`/`.env`: heredoc text is data unless fed to a shell/interpreter.
- Guard missed commands on a new line (`echo x` ⏎ `terraform destroy`): new lines now separate commands.
- Router read task id "T2" as risk tier T2: only `risk: T2` counts.
- `--lab` repos had no CLAUDE.md; docs used the removed `/agents` command; installer message said "checkov" for hadolint.

## [0.5.0] — 2026-12-03

### Changed (breaking: agent and skill names)

- Naming conventions applied everywhere (`docs/naming-conventions.md`), enforced in CI.
- Agents renamed to role titles: `planner`→`tech-lead`, `infra`→`platform-engineer`, `cicd`→`release-engineer`, `ops`→`sre`, `reviewer`→`qa-auditor`.
- Skills renamed: `k8s-triage`→`kubernetes-triage`, `observability`→`observability-alerting`, `gitops`→`gitops-delivery`.
- Files moved: `router/models.json`→`config/models.json`, `router/check_models.py`→`scripts/check_models.py`, `hooks/guard.py`→`hooks/command_guard.py`, `hooks/route.py`→`hooks/model_router.py`, docs to lowercase kebab-case.

### Added

- `docs/architecture.md` with Mermaid diagrams, kept in sync by CI; `CONTRIBUTING.md`, `SECURITY.md`, this changelog.

## [0.4.1] — 2026-12-03

### Added

- One-command installer for Ubuntu/Debian/WSL (`install.sh`) with `--lab`, `--project`, `--check`, `--uninstall`.

## [0.4.0] — 2026-12-03

### Added

- Skills: docker-build, linux-admin, observability, gitops, secrets-hygiene, azure-readonly, gcp-readonly.
- Shell-aware safety guard (blocks evasions, credential exfiltration); prompt-injection watcher.

## [0.3.0] — 2026-12-03

### Added

- Release/CI-CD agent and cicd-pipelines skill; agent personas; plugin CI; standard marketplace layout.

## [0.2.0] — 2026-12-03

### Added

- Zero-token subagent model router.

## [0.1.0] — 2026-12-03

### Added

- First version: 4 agents, 5 skills, safety hook.
