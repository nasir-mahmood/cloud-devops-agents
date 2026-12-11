# Coding standards

These rules keep the plugin consistent with other Claude Code plugins and normal Python and Bash projects.
CI enforces every rule marked **(CI)**.

## Plugin layout (Claude Code standard)

| Path | Holds |
|---|---|
| `.claude-plugin/plugin.json`, `marketplace.json` | Manifest and marketplace entry, checked by `claude plugin validate` **(CI)** |
| `agents/<role-title>.md` | One subagent each: frontmatter + at most 300 words **(CI)** |
| `skills/<domain>-<activity>/SKILL.md` | Instructions loaded on demand; `name:` equals the folder name **(CI)** |
| `hooks/hooks.json` + `hooks/*.py` | Safety and routing hooks; paths use `${CLAUDE_PLUGIN_ROOT}` |
| `scripts/*.py` | The `devops-*` commands (installed as wrappers in `~/.local/bin`) |
| `config/` | Data the hooks read (no code) |
| `tests/` | One script per area, run by pytest through `tests/conftest.py` **(CI)** |

## Python

- Python 3.9+ (the macOS system Python works) and the **standard library only** at runtime. Dev tools (pytest, ruff) are free.
- `ruff check` and `ruff format` with the settings in `pyproject.toml`, line length 120 **(CI)**.
- Shared helpers live in `scripts/devops_common.py` (`project_root`, `now`, `redact`, `read_json`, `write_json`, `die`). Don't copy them.
- New public functions get type hints and a one-line docstring.
- Subprocesses: argv lists only, never `shell=True`; always pass `check=` and a `timeout=`.
- Files: UTF-8, atomic writes for state (`write_json`), file locks for the run record.
- Secrets: pass every text that reaches a log or record through `redact()`.

## Commands (`devops-*`)

- `argparse` with subcommands; `--help` on every command.
- Exit codes: `0` ok · `1` failed (a check failed, the action was refused) · `2` usage error (argparse).
- Errors go to stderr as `<command>: <message>`. Output is short and plain text, made to be read by a model.
- Commands that only a human may run (`devops-run approve|deny`, `devops-learn accept|reject|forget`) are blocked for agents by `hooks/command_guard.py`. Add a guard test with every new command of this kind.

## Hooks

- Read JSON on stdin and write JSON on stdout. Exit 0 unless the hook itself crashed.
- Fail safe: if a hook can't decide, it answers `ask`, never `allow`.
- Keep them fast (< 100 ms): no network, lazy imports.

## Bash

- `#!/usr/bin/env bash` with `set -euo pipefail`; `shellcheck -S warning` clean **(CI)**.

## Markdown and YAML

- markdownlint (`.markdownlint.json`) and yamllint (`.yamllint.yml`) **(CI)**.
- Agent and skill text is read by models: short sentences, tables for rules, no filler.
- Leave a blank line after every table. Text that follows straight on joins the table.

## Versions and commits

- SemVer. `VERSION` is the source of truth. Run `scripts/check_version.py` **(CI)**, and use `--set X.Y.Z` to bump.
- Every release gets a `CHANGELOG.md` entry ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)).
- Conventional Commits: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`.

## Safety rules that code may never weaken

Guards, approvals bound to the artifact hash, the two-step review, and the rule that a SKIP never counts as a PASS.
Any change to them needs new tests in `tests/test_command_guard.py`, and the PR template asks the author to confirm it.
