# Contributing

1. Branch: `feat/<topic>`, `fix/<topic>` or `docs/<topic>`. Commits: Conventional Commits (`feat: add helm skill`).
2. Follow `docs/naming-conventions.md`.
3. New skill: `skills/<domain>-<activity>/SKILL.md` with `name:` = folder name; add a fixture in `tests/fixtures/skills/<name>/` and a check in `tests/test_skill_fixtures.py`.
4. New agent: `agents/<role-title>.md`, add it to `config/models.json` (default/min/max model).
5. New or changed agent, skill or hook: update `docs/architecture.md` (diagrams + tables) and `CHANGELOG.md` in the same PR.
6. Any change to `hooks/command_guard.py`: add cases to `tests/test_command_guard.py` (both "must block" and "must not block").
7. Run everything before pushing:

   ```bash
   pytest -q && ruff check . && ruff format --check . && python3 scripts/check_version.py
   ```

8. Codex package is generated: `python3 scripts/build_codex.py` (never edit `dist/`).
9. Release: `python3 scripts/check_version.py --set X.Y.Z` (SemVer; updates VERSION, plugin.json, marketplace.json), add the CHANGELOG entry, tag `vX.Y.Z`.
10. First push of a fork: `python3 scripts/set_owner.py <github-user>`.
11. After changing agents, skills or `plugin.json`: `python3 scripts/build_directory_edition.py` (CI checks the directory edition is in sync).
12. CI: `ci` (about 1 minute: lint, both editions, fast tests, gitleaks) runs on every push; `ci-full` (all tests with scanners, installer simulation) runs on pull requests, on changes to code it covers, on release tags, weekly and on demand (`gh workflow run ci-full`).
13. Code style: `docs/coding-standards.md`.
