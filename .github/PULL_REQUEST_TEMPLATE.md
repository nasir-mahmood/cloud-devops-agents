## What and why

<!-- One or two lines. Title uses Conventional Commits: feat:, fix:, docs:, refactor:, test:, chore: -->

## Checklist

- [ ] `pytest -q` passes
- [ ] `ruff check . && ruff format --check .` passes
- [ ] Version bumped with `python3 scripts/check_version.py --set X.Y.Z` and a CHANGELOG entry (if behaviour changed)
- [ ] No weakening of guards, approvals or scans (or explained below)
- [ ] Docs/diagrams updated (`docs/architecture.md`) if structure changed
