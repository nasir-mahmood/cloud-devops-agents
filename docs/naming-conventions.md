# Naming conventions

Enforced by `tests/test_structure.py` (runs in CI). A PR that breaks a rule fails.

## 1. General rules

- English, lowercase, no spaces, ASCII letters/digits only.
- Say what it is, not how it works: `command_command_guard.py`, not `hook2.py`.
- No abbreviations except industry-standard ones: `aws`, `gcp`, `release-engineer`, `sre`, `qa`, `tf` (in Terraform files only).
- One name per concept everywhere: the agent file name = its `name:` = its router key = how docs refer to it.

## 2. By type

| What | Convention | Examples |
|---|---|---|
| Folders | `kebab-case` | `skills/kubernetes-triage/`, `tests/fixtures/` |
| Agents (`agents/*.md`) | `kebab-case` **role title** | `tech-lead.md`, `platform-engineer.md`, `release-engineer.md`, `sre.md`, `qa-auditor.md` |
| Skills (`skills/<name>/SKILL.md`) | `kebab-case` `<domain>-<activity>`; entry point is a verb | `terraform-review`, `kubernetes-triage`, `observability-alerting`, `orchestrate` |
| Python scripts | `snake_case.py` (PEP 8) `<purpose>_<noun>` | `command_command_guard.py`, `model_router.py` |
| Python tests | `test_<module_or_feature>.py` | `test_command_command_guard.py`, `test_structure.py` |
| Shell scripts | `kebab-case.sh` (entry points: verb) | `install.sh`, `tests/test_install.sh` (test files follow the test rule) |
| Docs (`docs/`) | `kebab-case.md` | `architecture.md`, `test-gate-2.md` |
| Config files | `kebab-case.json/yml/toml` | `config/models.json`, `ci.yml` |
| GitHub workflows | `kebab-case.yml`, named after the job purpose | `ci.yml` |

## 3. Fixed names (required by tools or by convention — never rename)

`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `hooks/hooks.json`, `SKILL.md`, `CLAUDE.md`,
`README.md`, `ROADMAP.md`, `VERSION`, `pyproject.toml`, `.editorconfig`, `.pre-commit-config.yaml`, `.yamllint.yml`, `.markdownlint.json`, `.github/CODEOWNERS`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/`, `tests/conftest.py`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE`, `Dockerfile`,
`.gitignore`, `.gitleaks.toml`, `.github/dependabot.yml`.
Upper-case file names are allowed **only** for this list.

## 4. Frontmatter

- Agents and skills: `name:` must equal the file/folder name.
- `description:` starts with a capital letter, one or two sentences: *what it is* + *when to use it*.

## 5. Project-side names (written into your repos)

`.devops/router.log`, `.devops/security.log`, `.devops/runs/YYYY-MM-DD.md`, `.devops/runbooks/<alert-name>.md` (kebab-case).

## 6. Versions and branches

- Plugin version: SemVer in `plugin.json` (`MAJOR.MINOR.PATCH`); renames of agents/skills = MINOR bump before 1.0, MAJOR after.
- Branches: `feat/<short-topic>`, `fix/<short-topic>`, `docs/<short-topic>`; commits: Conventional Commits (`feat: …`, `fix: …`).
- Tags: `v<version>`, e.g. `v0.5.0`.

- Policies: `policies/<target>/<topic>.rego` (kebab-case, Rego v1, `package main` for conftest).
- Directory listing icon: `.claude-plugin/icon.png` (square PNG, 1024 px).
- CI tool list: `.github/requirements-ci.txt` (pip format, used only by `ci-full.yml`).
