#!/usr/bin/env bash
# Installer smoke test with a stub `claude` (no real install, no network). Run: bash tests/test_install.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/bin" "$TMP/home" "$TMP/proj"
cat > "$TMP/bin/claude" <<'EOF'
#!/bin/bash
echo "$*" >> "$HOME/calls.log"
case "$1 $2" in
  "--version ") echo "0.0.0 (stub)";;
  "plugin list") grep -q "plugin install" "$HOME/calls.log" && echo cloud-devops-agents@cloud-devops-agents;;
  "plugin marketplace") [ "$3" = list ] && grep -q "marketplace add" "$HOME/calls.log" && echo cloud-devops-agents;;
esac
exit 0
EOF
chmod +x "$TMP/bin/claude"
export HOME="$TMP/home" PATH="$TMP/bin:$PATH"
check() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; FAILS=$((FAILS+1)); fi; }
FAILS=0
run() { "$ROOT/install.sh" "$@" > "$TMP/out.txt" 2>&1 || { cat "$TMP/out.txt"; echo "FAIL install.sh $*"; exit 1; }; }

run --skip-scanners --lab --project "$TMP/proj"
check 'registers plugin' 'grep -q "plugin installed" "$TMP/out.txt"'
check 'copies plugin files' '[ -f "$HOME/.local/share/cloud-devops-agents/.claude-plugin/plugin.json" ]'
check 'creates practice lab with CLAUDE.md' '[ -d "$HOME/devops-lab/gate2/.git" ] && [ -f "$HOME/devops-lab/gate2/CLAUDE.md" ]'
check 'installs devops-run command' '[ -x "$HOME/.local/bin/devops-run" ] && "$HOME/.local/bin/devops-run" --help >/dev/null'
check 'sets up project' '[ -f "$TMP/proj/CLAUDE.md" ] && grep -qx ".devops/" "$TMP/proj/.gitignore"'
cat > "$TMP/bin/codex" <<'STUB'
#!/bin/bash
echo "codex $*" >> "$HOME/calls.log"
[ "$1 $2" = "mcp list" ] && grep -q "codex mcp add cloud-devops-agents" "$HOME/calls.log" && echo cloud-devops-agents
exit 0
STUB
chmod +x "$TMP/bin/codex"
run --skip-scanners --default-model sonnet --codex --project "$TMP/proj"
check 'codex: skills installed in ~/.agents/skills' '[ -f "$HOME/.agents/skills/devops-orchestrate/SKILL.md" ]'
check 'codex: MCP server registered' 'grep -q "codex mcp add cloud-devops-agents -- $HOME/.local/bin/devops-mcp" "$HOME/calls.log"'
check 'codex: AGENTS.md added to project' '[ -f "$TMP/proj/AGENTS.md" ]'
check 'commands: devops-mcp and devops-dashboard' '[ -x "$HOME/.local/bin/devops-mcp" ] && [ -x "$HOME/.local/bin/devops-dashboard" ]'
check 're-run updates instead of duplicating' 'grep -q "marketplace updated" "$TMP/out.txt"'
check '--default-model writes settings' 'grep -q '\''"model": "sonnet"'\'' "$HOME/.claude/settings.json"'
run --check
check '--check reports status' 'grep -q "registered     ok" "$TMP/out.txt"'
run --uninstall
check 'uninstall removes Codex skills' '[ ! -e "$HOME/.agents/skills/devops-orchestrate" ]'
check '--uninstall removes files and commands' '[ ! -d "$HOME/.local/share/cloud-devops-agents" ] && [ ! -e "$HOME/.local/bin/devops-run" ]'
# macOS path (simulated): Homebrew instead of apt, zsh profile, brew for scanners and k8s tools
cat > "$TMP/bin/brew" <<'STUB'
#!/bin/bash
echo "brew $*" >> "$HOME/calls.log"
[ "$1" = "--version" ] && echo "Homebrew 4.4.0"
exit 0
STUB
cat > "$TMP/bin/sw_vers" <<'STUB'
#!/bin/bash
echo "15.1"
STUB
chmod +x "$TMP/bin/brew" "$TMP/bin/sw_vers"
: > "$HOME/calls.log"
DEVOPS_INSTALL_OS=Darwin SHELL=/bin/zsh run --k8s-tools
check 'macOS: detected and uses Homebrew' 'grep -q "OS: macOS 15.1" "$TMP/out.txt" && grep -q "Homebrew 4.4.0" "$TMP/out.txt"'
check 'macOS: missing scanners via brew, never pipx/apt' '! grep -q "with pipx" "$TMP/out.txt" && ! grep -q "apt-get" "$TMP/out.txt" && { have_all=1; for s in checkov hadolint actionlint cfn-lint; do command -v $s >/dev/null || grep -q "brew install --quiet $s" "$HOME/calls.log" || have_all=0; done; [ $have_all -eq 1 ]; }'
# CI runners already have kubectl/helm/kind: a tool counts if it was found OR installed with brew
check 'macOS: k8s tools via brew' 'ok_all=1; for pair in kind:kind kubectl:kubernetes-cli helm:helm kubeconform:kubeconform conftest:conftest trivy:trivy; do c=${pair%%:*}; f=${pair##*:}; command -v "$c" >/dev/null || grep -q "brew install --quiet $f" "$HOME/calls.log" || ok_all=0; done; [ "$ok_all" -eq 1 ] && ! grep -q "dl.k8s.io\|github.com/.*/releases" "$HOME/calls.log"'
check 'macOS: PATH added to ~/.zshrc' 'grep -q ".local/bin" "$HOME/.zshrc"'
check 'macOS: plugin registered' 'grep -q "plugin installed" "$TMP/out.txt"'
rm -f "$TMP/bin/brew"
# shellcheck disable=SC2034  # used inside check's eval
if DEVOPS_INSTALL_OS=Darwin "$ROOT/install.sh" --skip-scanners > "$TMP/out.txt" 2>&1; then nobrew=0; else nobrew=1; fi
check 'macOS without Homebrew: clear message' '[ "$nobrew" -eq 1 ] && grep -q "brew.sh" "$TMP/out.txt"'
[ "$FAILS" -eq 0 ] && echo "install: all passed" || { echo "install: $FAILS failed"; exit 1; }
