# Publishing

Two routes, both free, and both work on a Pro plan. Do route 1 first, then route 2.

## 1. Your own GitHub marketplace (recommended)

The repo already is a marketplace: `.claude-plugin/marketplace.json` lists the plugin with `"source": "./"`.
Once it is pushed, it is published. There is no submission form.

```bash
# once: create an empty repo on github.com (public = anyone can install; private = only people with access)
cd cloud-devops-agents
python3 scripts/set_owner.py <your-github-username>   # fills in every nasir-mahmood link
claude plugin validate .                      # must say: Validation passed
git init -b main && git add -A && git commit -m "feat: cloud-devops-agents v$(cat VERSION)"
git remote add origin https://github.com/<you>/cloud-devops-agents.git
git push -u origin main
git tag "v$(cat VERSION)" && git push origin "v$(cat VERSION)"   # release workflow attaches a zip
```

Then edit `.github/CODEOWNERS` (your username) and turn on **Settings → Code security → Dependabot alerts**.
Optionally set `homepage` and `repository` in `.claude-plugin/plugin.json` to the repo URL.

Users install it with:

```bash
claude plugin marketplace add <you>/cloud-devops-agents
claude plugin install cloud-devops-agents@cloud-devops-agents
# helper commands, hooks' scanners, optional k8s tools:
git clone https://github.com/<you>/cloud-devops-agents && cd cloud-devops-agents && ./install.sh [--k8s-tools] [--codex]   # macOS (Homebrew) or Ubuntu/Debian/WSL
```

Updates: bump with `python3 scripts/check_version.py --set X.Y.Z`, add a CHANGELOG entry, push and tag.
Users get them with `claude plugin marketplace update cloud-devops-agents` (or `./install.sh` again).

## 2. Anthropic's plugin directory (public listing, reviewed)

The directory takes plugins from publishers that are not a Verified organization only when they are made of
Markdown, JSON and images. So the repo ships two editions:

| Edition | Where | Contents |
|---|---|---|
| Full | repo root, installed from GitHub (`/plugin marketplace add nasir-mahmood/cloud-devops-agents`) | agents, skills, safety hooks, `devops-*` tools, scanners, installer |
| Directory | `plugins/cloud-devops-agents/`, submitted to Anthropic | agents and skills only; built by `scripts/build_directory_edition.py` |

After changing any agent, skill or `plugin.json`, run `python3 scripts/build_directory_edition.py` and commit the result (CI fails if you forget).

Pro, Max, Team and Enterprise accounts can submit (not Free). The repo can be private while it's reviewed, but must be public before the listing goes live.

1. On claude.ai, connect your GitHub account.
2. Open **claude.ai/directory/manage** → **Submit new** → **Plugin bundle**.
3. **Source:** the repository `nasir-mahmood/cloud-devops-agents`, **plugin path `plugins/cloud-devops-agents`** (the directory edition), and track `main`.
4. Select **Validate**. Fix anything marked **Blocking**, push, and **Re-validate**. A "Policy hold" is not a rejection; it means a person reads it.
5. **Listing details** come from `plugin.json` and the README.
6. **Data handling:** no personal data is read or stored; nothing is sent to other services; local files only (`.devops/`); not intended for under-18s.
7. **Compliance:** check the contact email and tick the four acknowledgements.
8. **Submit for review** (keep the GitHub push webhook). When it passes, select **Publish**.
9. Updates: raise `version` (`scripts/check_version.py --set X.Y.Z`) and push. The directory scans each new commit.

What the review scan cares about, and how this repo meets it: a README of 40+ words and a LICENSE (both present); no credentials in files (test keys are generated at test time); readable source only (no binaries); hooks that use `${CLAUDE_PLUGIN_ROOT}` paths; a README section "What this plugin runs and sends".

## Release checklist

- [ ] `pytest -q`, `ruff check .`, `python3 scripts/check_version.py` all pass
- [ ] `claude plugin validate .` passes
- [ ] CHANGELOG entry for the version, and `docs/architecture.md` updated
- [ ] No secrets: CI gitleaks is green
- [ ] Tag `vX.Y.Z` equals `VERSION` (the release workflow refuses a mismatch)
