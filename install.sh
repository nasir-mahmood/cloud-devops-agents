#!/usr/bin/env bash
# cloud-devops-agents installer for macOS (Homebrew), Ubuntu, Debian and WSL.
# Checks and installs everything, then registers the plugin in Claude Code.
#
#   ./install.sh                 install or update everything
#   ./install.sh --lab           also create the practice repos in ~/devops-lab
#   ./install.sh --project DIR   also add CLAUDE.md + .gitignore entries to your project
#   ./install.sh --skip-scanners skip checkov/hadolint/actionlint/gitleaks (faster)
#   ./install.sh --default-model sonnet   set Claude Code's default model (saves plan usage)
#   ./install.sh --k8s-tools     also install kind, kubectl, helm, kubeconform, conftest, trivy, ansible-lint
#                                (pinned versions, sha256-verified, into ~/.local/bin; Docker you install yourself)
#   ./install.sh --codex         also set up OpenAI Codex: skills in ~/.agents/skills + MCP server
#   ./install.sh --check         only report what is installed (changes nothing)
#   ./install.sh --uninstall     remove the plugin and its files
#
# Cost: free. Needs sudo only to install missing apt packages.
set -euo pipefail

PLUGIN="cloud-devops-agents"
MARKET="cloud-devops-agents"
INSTALL_DIR="${CLOUD_DEVOPS_AGENTS_HOME:-${DEVOPS_ORCH_HOME:-$HOME/.local/share/cloud-devops-agents}}"
REPO_URL="${CLOUD_DEVOPS_AGENTS_REPO:-${DEVOPS_ORCH_REPO:-}}"   # e.g. https://github.com/<you>/cloud-devops-agents.git
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || echo "")"

LAB=0; PROJECT=""; SKIP_SCANNERS=0; CHECK_ONLY=0; UNINSTALL=0; DEFAULT_MODEL=""
BIN="$HOME/.local/bin"; WRAPPERS="devops-run:devops_run.py devops-checks:run_checks.py devops-tokens:token_report.py devops-mcp:devops_mcp_server.py devops-dashboard:devops_dashboard.py devops-learn:devops_learn.py devops-lab:devops_lab.py"
K8S_TOOLS=0; CODEX=0; AGENTS_SKILLS="$HOME/.agents/skills"
while [ $# -gt 0 ]; do
  case "$1" in
    --lab) LAB=1 ;;
    --project) PROJECT="${2:?--project needs a folder}"; shift ;;
    --skip-scanners) SKIP_SCANNERS=1 ;;
    --codex) CODEX=1 ;;
    --k8s-tools) K8S_TOOLS=1 ;;
    --default-model) DEFAULT_MODEL="${2:?--default-model needs haiku|sonnet|opus}"; shift ;;
    --check) CHECK_ONLY=1 ;;
    --uninstall) UNINSTALL=1 ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1 (see --help)"; exit 2 ;;
  esac
  shift
done

# ---------- output helpers ----------
if [ -t 1 ]; then G=$'\e[32m'; Y=$'\e[33m'; R=$'\e[31m'; B=$'\e[1m'; N=$'\e[0m'; else G=; Y=; R=; B=; N=; fi
step() { echo; echo "${B}==> $*${N}"; }
ok()   { echo "  ${G}✔${N} $*"; }
warn() { echo "  ${Y}!${N} $*"; }
fail() { echo "  ${R}✘${N} $*"; }
die()  { fail "$*"; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }
SUMMARY=()
note() { SUMMARY+=("$1|$2"); }   # name|status

SUDO=""
if [ "$(id -u)" -ne 0 ]; then SUDO="sudo"; fi
case "${DEVOPS_INSTALL_OS:-$(uname -s)}" in Darwin|mac) OS=mac ;; *) OS=linux ;; esac
# Shell profile that gets ~/.local/bin on PATH (macOS default shell is zsh)
case "${SHELL:-}" in */zsh) RC="$HOME/.zshrc" ;; *) RC="$HOME/.bashrc" ;; esac
brew_install() {  # brew_install <formula>...: quiet, no auto-update
  HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 brew install --quiet "$@" >/dev/null 2>&1
}
sha256() { if have sha256sum; then sha256sum "$1"; else shasum -a 256 "$1"; fi | awk '{print $1}'; }

# ---------- uninstall ----------
if [ "$UNINSTALL" -eq 1 ]; then
  step "Uninstalling $PLUGIN"
  export PATH="$HOME/.local/bin:$PATH"
  if have claude; then
    claude plugin uninstall "$PLUGIN@$MARKET" >/dev/null 2>&1 && ok "plugin removed from Claude Code" || warn "plugin was not installed"
    claude plugin marketplace remove "$MARKET" >/dev/null 2>&1 && ok "marketplace removed" || warn "marketplace was not registered"
  fi
  rm -rf "$INSTALL_DIR" && ok "deleted $INSTALL_DIR"
  for w in $WRAPPERS; do rm -f "$BIN/${w%%:*}"; done && ok "removed devops-* commands"
  if [ -d "$AGENTS_SKILLS" ]; then rm -rf "$AGENTS_SKILLS"/devops-*; ok "removed Codex skills (~/.agents/skills/devops-*)"; fi
  if have codex; then codex mcp remove cloud-devops-agents >/dev/null 2>&1 && ok "removed Codex MCP server" || true; fi
  echo "Done. (Claude Code, Python and scanners were left installed.)"
  exit 0
fi

# ---------- 1. system ----------
step "1/7 Checking system"
if [ "$OS" = mac ]; then
  ok "OS: macOS $(sw_vers -productVersion 2>/dev/null || echo '?') ($(uname -m))"
  have brew || die "Homebrew is needed on macOS. Install it from https://brew.sh, open a new terminal, then re-run ./install.sh"
  ok "Homebrew $(brew --version 2>/dev/null | head -1 | grep -oE '[0-9]+(\.[0-9]+)+')"
else
  if [ -r /etc/os-release ]; then . /etc/os-release; ok "OS: ${PRETTY_NAME:-unknown}"; else warn "unknown OS"; fi
  grep -qi microsoft /proc/version 2>/dev/null && ok "running inside WSL"
  have apt-get || die "This installer supports macOS (Homebrew) and Ubuntu/Debian (apt). Install git, python3, curl manually, then re-run."
fi
[ "$(id -u)" -eq 0 ] && warn "running as root: Claude Code will be installed for root. Prefer your normal user."

# ---------- 2. apt packages ----------
step "2/7 System packages (git, python3, pipx, curl)"
if [ "$OS" = mac ]; then
  NEED=()
  for pair in git:git python3:python curl:curl unzip:unzip pipx:pipx; do
    cmd="${pair%%:*}"; pkg="${pair##*:}"
    # /usr/bin/python3 is only a stub until Xcode Command Line Tools are installed
    if have "$cmd" && { [ "$cmd" != python3 ] || python3 -c 'import sys' >/dev/null 2>&1; }; then ok "$cmd"; note "$cmd" ok
    else NEED+=("$pkg"); fi
  done
  if [ "${#NEED[@]}" -gt 0 ]; then
    if [ "$CHECK_ONLY" -eq 1 ]; then for p in "${NEED[@]}"; do fail "missing: $p"; note "$p" missing; done
    else
      echo "  installing with Homebrew: ${NEED[*]}"
      brew_install "${NEED[@]}" || die "brew install ${NEED[*]} failed"
      for p in "${NEED[@]}"; do ok "installed $p"; note "$p" installed; done
    fi
  fi
else
NEED=()
for pair in git:git python3:python3 curl:curl unzip:unzip pipx:pipx; do
  cmd="${pair%%:*}"; pkg="${pair##*:}"
  if have "$cmd"; then ok "$cmd $({ command "$cmd" --version 2>/dev/null || command "$cmd" -v 2>/dev/null; } | head -1 | grep -oE "[0-9]+(\.[0-9]+)+" | head -1)"; note "$cmd" ok
  else NEED+=("$pkg"); fi
done
have pip3 || python3 -m pip --version >/dev/null 2>&1 || NEED+=("python3-pip")
if [ "${#NEED[@]}" -gt 0 ]; then
  if [ "$CHECK_ONLY" -eq 1 ]; then for p in "${NEED[@]}"; do fail "missing: $p"; note "$p" missing; done
  else
    echo "  installing: ${NEED[*]} (may ask for your password)"
    $SUDO apt-get update -qq
    DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq "${NEED[@]}" ca-certificates >/dev/null
    for p in "${NEED[@]}"; do ok "installed $p"; note "$p" installed; done
  fi
fi
fi
PYV=$(python3 -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null || echo 0)
python3 -c 'import sys;sys.exit(0 if sys.version_info>=(3,9) else 1)' 2>/dev/null \
  && ok "python $PYV (>= 3.9 needed)" || die "python3 >= 3.9 required (found $PYV)"

# ---------- 3. Claude Code ----------
step "3/7 Claude Code"
export PATH="$HOME/.local/bin:$PATH"
if have claude; then
  ok "claude $(claude --version 2>/dev/null | head -1)"; note claude ok
elif [ "$CHECK_ONLY" -eq 1 ]; then
  fail "claude not installed"; note claude missing
else
  echo "  installing Claude Code (official native installer from claude.ai)…"
  curl -fsSL https://claude.ai/install.sh | bash
  have claude || die "claude still not found. Open a new terminal and re-run this script."
  ok "claude $(claude --version 2>/dev/null | head -1)"; note claude installed
fi
if ! grep -qs '.local/bin' "$RC"; then
  [ "$CHECK_ONLY" -eq 1 ] || { echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$RC"; ok "added ~/.local/bin to PATH in ${RC/#$HOME/~}"; }
fi
if [ -n "${CLAUDE_CODE_SUBAGENT_MODEL:-}" ]; then
  warn "CLAUDE_CODE_SUBAGENT_MODEL is set: it overrides the model router. Remove it from your shell profile."
fi
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then
  warn "ANTHROPIC_API_KEY is set: Claude Code may bill the API instead of your Pro plan. Unset it to use your subscription."
fi

# ---------- 4. scanners ----------
step "4/7 Free scanners (checkov, hadolint, actionlint, cfn-lint, gitleaks)"
if [ "$SKIP_SCANNERS" -eq 1 ]; then
  warn "skipped (--skip-scanners)"; note scanners skipped
else
  for tool in checkov hadolint actionlint cfn-lint; do
    pkg="$tool"; [ "$tool" = hadolint ] && pkg="hadolint-py"; [ "$tool" = actionlint ] && pkg="actionlint-py"
    if have "$tool"; then ok "$tool"; note "$tool" ok
    elif [ "$CHECK_ONLY" -eq 1 ]; then fail "$tool not installed"; note "$tool" missing
    elif [ "$OS" = mac ]; then
      echo "  installing $tool with Homebrew…"
      if brew_install "$tool"; then ok "$tool installed"; note "$tool" installed
      else warn "$tool install failed (optional; agents will report it as skipped)"; note "$tool" failed; fi
    else
      if [ "$tool" = checkov ]; then echo "  installing checkov with pipx (1-2 min)…"; else echo "  installing $tool with pipx…"; fi
      if pipx install --quiet "$pkg" >/dev/null 2>&1 || pipx install "$pkg" >/dev/null 2>&1; then
        pipx ensurepath >/dev/null 2>&1 || true; ok "$tool installed"; note "$tool" installed
      else warn "$tool install failed (optional; agents will report it as skipped)"; note "$tool" failed; fi
    fi
  done
  # gitleaks: optional secret scanner (apt on Ubuntu 22.04+/Debian 12+); built-in regex scan is the fallback
  if have gitleaks; then ok gitleaks; note gitleaks ok
  elif [ "$CHECK_ONLY" -eq 1 ]; then warn "gitleaks not installed (optional)"; note gitleaks missing
  elif [ "$OS" = mac ] && brew_install gitleaks; then ok "gitleaks installed"; note gitleaks installed
  elif [ "$OS" = linux ] && DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq gitleaks >/dev/null 2>&1; then ok "gitleaks installed"; note gitleaks installed
  else warn "gitleaks not available from apt (optional; built-in secret regex still runs)"; note gitleaks skipped; fi
fi

# ---------- 4b. Kubernetes verification tools (optional, --k8s-tools) ----------
# Pinned versions; every download is checked against the publisher's sha256 file before it is installed.
KIND_V=v0.25.0; KUBECTL_V=v1.31.4; HELM_V=v3.16.3; KUBECONFORM_V=v0.6.7; CONFTEST_V=0.56.0; TRIVY_V=0.58.0
fetch_verified() {  # url sum_url name_in_sum_file out_file
  local url="$1" sumurl="$2" name="$3" out="$4" expected actual
  curl -fsSL --retry 2 -o "$out" "$url" || return 1
  expected="$(curl -fsSL --retry 2 "$sumurl" | awk -v n="$name" 'NF==1{print $1; exit} ($2==n || $2=="*"n){print $1; exit}')"
  actual="$(sha256 "$out")"
  [ -n "$expected" ] && [ "$expected" = "$actual" ] || { echo "  checksum mismatch for $name"; rm -f "$out"; return 1; }
}
install_k8s_tools() {
  local arch tmp a2 a3; arch="$(uname -m)"
  case "$arch" in x86_64|amd64) arch=amd64; a2=x86_64; a3=64bit ;; aarch64|arm64) arch=arm64; a2=arm64; a3=ARM64 ;;
    *) warn "unsupported CPU $arch for --k8s-tools"; return 0 ;; esac
  tmp="$(mktemp -d)"; mkdir -p "$BIN"
  have kubectl || { fetch_verified "https://dl.k8s.io/release/$KUBECTL_V/bin/linux/$arch/kubectl" \
      "https://dl.k8s.io/release/$KUBECTL_V/bin/linux/$arch/kubectl.sha256" kubectl "$tmp/kubectl" \
      && install -m 0755 "$tmp/kubectl" "$BIN/kubectl" && ok "kubectl $KUBECTL_V" || warn "kubectl install failed"; }
  have kind || { fetch_verified "https://github.com/kubernetes-sigs/kind/releases/download/$KIND_V/kind-linux-$arch" \
      "https://github.com/kubernetes-sigs/kind/releases/download/$KIND_V/kind-linux-$arch.sha256sum" "kind-linux-$arch" "$tmp/kind" \
      && install -m 0755 "$tmp/kind" "$BIN/kind" && ok "kind $KIND_V" || warn "kind install failed"; }
  have helm || { fetch_verified "https://get.helm.sh/helm-$HELM_V-linux-$arch.tar.gz" \
      "https://get.helm.sh/helm-$HELM_V-linux-$arch.tar.gz.sha256sum" "helm-$HELM_V-linux-$arch.tar.gz" "$tmp/helm.tgz" \
      && tar -xzf "$tmp/helm.tgz" -C "$tmp" "linux-$arch/helm" && install -m 0755 "$tmp/linux-$arch/helm" "$BIN/helm" \
      && ok "helm $HELM_V" || warn "helm install failed"; }
  have kubeconform || { fetch_verified "https://github.com/yannh/kubeconform/releases/download/$KUBECONFORM_V/kubeconform-linux-$arch.tar.gz" \
      "https://github.com/yannh/kubeconform/releases/download/$KUBECONFORM_V/CHECKSUMS" "kubeconform-linux-$arch.tar.gz" "$tmp/kc.tgz" \
      && tar -xzf "$tmp/kc.tgz" -C "$tmp" kubeconform && install -m 0755 "$tmp/kubeconform" "$BIN/kubeconform" \
      && ok "kubeconform $KUBECONFORM_V" || warn "kubeconform install failed"; }
  have conftest || { fetch_verified "https://github.com/open-policy-agent/conftest/releases/download/v$CONFTEST_V/conftest_${CONFTEST_V}_Linux_$a2.tar.gz" \
      "https://github.com/open-policy-agent/conftest/releases/download/v$CONFTEST_V/checksums.txt" "conftest_${CONFTEST_V}_Linux_$a2.tar.gz" "$tmp/cf.tgz" \
      && tar -xzf "$tmp/cf.tgz" -C "$tmp" conftest && install -m 0755 "$tmp/conftest" "$BIN/conftest" \
      && ok "conftest $CONFTEST_V" || warn "conftest install failed"; }
  have trivy || { fetch_verified "https://github.com/aquasecurity/trivy/releases/download/v$TRIVY_V/trivy_${TRIVY_V}_Linux-$a3.tar.gz" \
      "https://github.com/aquasecurity/trivy/releases/download/v$TRIVY_V/trivy_${TRIVY_V}_checksums.txt" "trivy_${TRIVY_V}_Linux-$a3.tar.gz" "$tmp/tv.tgz" \
      && tar -xzf "$tmp/tv.tgz" -C "$tmp" trivy && install -m 0755 "$tmp/trivy" "$BIN/trivy" \
      && ok "trivy $TRIVY_V" || warn "trivy install failed"; }
  have ansible-lint || { pipx install --quiet ansible-lint >/dev/null 2>&1 && ok "ansible-lint" || warn "ansible-lint install failed"; }
  rm -rf "$tmp"
  have docker || warn "Docker not found: install it yourself (docs.docker.com/engine/install/ubuntu) to use devops-lab"
}
install_k8s_tools_mac() {
  local pair cmd formula
  for pair in kind:kind kubectl:kubernetes-cli helm:helm kubeconform:kubeconform conftest:conftest trivy:trivy ansible-lint:ansible-lint; do
    cmd="${pair%%:*}"; formula="${pair##*:}"
    if have "$cmd"; then ok "$cmd"; elif brew_install "$formula"; then ok "$cmd installed"; else warn "$cmd install failed"; fi
  done
  have docker || warn "Docker not found: install Docker Desktop or the free Colima (brew install colima docker && colima start) to use devops-lab"
}
if [ "$K8S_TOOLS" -eq 1 ]; then
  step "4b Kubernetes verification tools (--k8s-tools)"
  if [ "$CHECK_ONLY" -eq 1 ]; then
    for t in docker kind kubectl helm kubeconform conftest trivy ansible-lint; do have "$t" && ok "$t" || warn "$t not installed"; done
  elif [ "$OS" = mac ]; then install_k8s_tools_mac
  else install_k8s_tools; fi
fi

# ---------- 5. plugin files ----------
step "5/7 Plugin files → $INSTALL_DIR"
if [ "$CHECK_ONLY" -eq 1 ]; then
  [ -f "$INSTALL_DIR/.claude-plugin/plugin.json" ] && ok "present" && note plugin-files ok || { fail "not installed"; note plugin-files missing; }
else
  if [ -n "$SRC_DIR" ] && [ -f "$SRC_DIR/.claude-plugin/plugin.json" ]; then
    if [ "$SRC_DIR" != "$INSTALL_DIR" ]; then
      rm -rf "$INSTALL_DIR.tmp"; mkdir -p "$(dirname "$INSTALL_DIR")"
      cp -r "$SRC_DIR" "$INSTALL_DIR.tmp"
      rm -rf "$INSTALL_DIR" && mv "$INSTALL_DIR.tmp" "$INSTALL_DIR"
    fi
    ok "copied from $SRC_DIR"
  elif [ -n "$REPO_URL" ]; then
    if [ -d "$INSTALL_DIR/.git" ]; then git -C "$INSTALL_DIR" pull -q --ff-only && ok "updated from git"
    else rm -rf "$INSTALL_DIR"; git clone -q "$REPO_URL" "$INSTALL_DIR" && ok "cloned $REPO_URL"; fi
  else
    die "Run this script from the unzipped plugin folder, or set CLOUD_DEVOPS_AGENTS_REPO=<git url>."
  fi
  chmod +x "$INSTALL_DIR"/hooks/*.py "$INSTALL_DIR"/scripts/*.py "$INSTALL_DIR"/install.sh 2>/dev/null || true
  mkdir -p "$BIN"
  for w in $WRAPPERS; do
    name="${w%%:*}"; script="${w##*:}"
    printf '#!/usr/bin/env bash\nexec python3 "%s/scripts/%s" "$@"\n' "$INSTALL_DIR" "$script" > "$BIN/$name"
    chmod +x "$BIN/$name"
  done
  ok "commands: devops-run, devops-checks, devops-learn, devops-tokens, devops-mcp, devops-dashboard (in $BIN)"
  VER=$(python3 -c "import json;print(json.load(open('$INSTALL_DIR/.claude-plugin/plugin.json'))['version'])")
  ok "version $VER"; note plugin-files "v$VER"
fi

# ---------- 6. self-tests ----------
step "6/7 Self-tests"
if [ -d "$INSTALL_DIR/tests" ]; then
  T_OK=1
  for f in "$INSTALL_DIR"/tests/test_*.py; do
    t="$(basename "$f" .py)"
    if [ "$t" = test_skill_fixtures ] && ! { have checkov && have hadolint; }; then warn "$t skipped (scanners not installed)"; continue; fi
    if out=$(cd "$INSTALL_DIR" && python3 "tests/$t.py" 2>&1); then ok "$(echo "$out" | tail -1)"
    else
      T_OK=0; fail "$t failed:"
      # show FAIL lines, or the end of the output (e.g. a traceback); never abort the installer here
      { echo "$out" | grep -E "FAIL|ERROR|Error" || echo "$out" | tail -8; } | head -8 | sed 's/^/      /' || true
    fi
  done
  [ "$T_OK" -eq 1 ] && note self-tests passed || note self-tests FAILED
else
  warn "no tests found"; note self-tests skipped
fi

# ---------- 7. register in Claude Code ----------
step "7/7 Registering plugin in Claude Code"
# Migration: earlier names (devops-orchestrator, devops-guardcrew); remove the old registration and files once.
for OLD in devops-orchestrator devops-guardcrew; do
  if [ "$CHECK_ONLY" -eq 0 ] && have claude && claude plugin list 2>/dev/null | grep -q "$OLD"; then
    claude plugin uninstall "$OLD@$OLD" >/dev/null 2>&1 || true
    claude plugin marketplace remove "$OLD" >/dev/null 2>&1 || true
    ok "removed the old '$OLD' plugin (renamed to $PLUGIN)"
  fi
  if [ "$CHECK_ONLY" -eq 0 ] && [ -d "$HOME/.local/share/$OLD" ] && [ "$INSTALL_DIR" != "$HOME/.local/share/$OLD" ]; then
    rm -rf "$HOME/.local/share/$OLD" && ok "removed old files ~/.local/share/$OLD"
  fi
  if [ "$CHECK_ONLY" -eq 0 ] && have codex && codex mcp list 2>/dev/null | grep -q "$OLD"; then
    codex mcp remove "$OLD" >/dev/null 2>&1 || true
  fi
done
if [ "$CHECK_ONLY" -eq 1 ]; then
  if have claude && claude plugin list 2>/dev/null | grep -q "$PLUGIN"; then ok "installed in Claude Code"; note registered ok
  else fail "not registered"; note registered missing; fi
elif have claude; then
  if claude plugin marketplace list 2>/dev/null | grep -q "$MARKET"; then
    claude plugin marketplace update "$MARKET" >/dev/null 2>&1 && ok "marketplace updated" || warn "marketplace update failed"
  else
    claude plugin marketplace add "$INSTALL_DIR" >/dev/null 2>&1 && ok "marketplace added" || warn "marketplace add failed"
  fi
  if claude plugin install "$PLUGIN@$MARKET" --scope user --yes >/dev/null 2>&1 \
     || claude plugin install "$PLUGIN@$MARKET" --yes >/dev/null 2>&1 \
     || claude plugin install "$PLUGIN@$MARKET" >/dev/null 2>&1; then
    ok "plugin installed (all your projects)"; note registered ok
  else
    warn "automatic registration failed. Inside Claude Code run:"
    echo "      /plugin marketplace add $INSTALL_DIR"
    echo "      /plugin install $PLUGIN@$MARKET"
    note registered manual
  fi
fi

# ---------- Codex ----------
if [ "$CODEX" -eq 1 ]; then
  step "OpenAI Codex"
  if [ "$CHECK_ONLY" -eq 1 ]; then
    ls -d "$AGENTS_SKILLS"/devops-* >/dev/null 2>&1 && ok "Codex skills present" || fail "Codex skills missing"
    if have codex && codex mcp list 2>/dev/null | grep -q cloud-devops-agents; then ok "Codex MCP server registered"; else fail "Codex MCP not registered"; fi
  else
    python3 "$INSTALL_DIR/scripts/build_codex.py" --out "$INSTALL_DIR/dist/codex" >/dev/null && ok "built Codex package from the same sources"
    mkdir -p "$AGENTS_SKILLS" && rm -rf "$AGENTS_SKILLS"/devops-*
    cp -r "$INSTALL_DIR/dist/codex/skills/." "$AGENTS_SKILLS/" && ok "skills -> $AGENTS_SKILLS (devops-*)"
    if have codex; then
      if codex mcp list 2>/dev/null | grep -q cloud-devops-agents; then ok "Codex MCP server already registered"
      elif codex mcp add cloud-devops-agents -- "$BIN/devops-mcp" >/dev/null 2>&1; then ok "Codex MCP server registered (devops-mcp)"
      else warn "could not register; run: codex mcp add cloud-devops-agents -- $BIN/devops-mcp"; fi
      note codex ok
    else
      warn "codex CLI not found: skills installed; after installing Codex run: codex mcp add cloud-devops-agents -- $BIN/devops-mcp"
      note codex "skills only"
    fi
    if [ -n "$PROJECT" ] && [ -d "$PROJECT" ]; then
      if [ -f "$PROJECT/AGENTS.md" ]; then warn "AGENTS.md exists in project; add the rules from $INSTALL_DIR/dist/codex/AGENTS.md yourself"
      else cp "$INSTALL_DIR/dist/codex/AGENTS.md" "$PROJECT/AGENTS.md" && ok "added AGENTS.md to $PROJECT"; fi
    fi
  fi
fi

# ---------- extras ----------
if [ "$LAB" -eq 1 ] && [ "$CHECK_ONLY" -eq 0 ]; then
  step "Practice lab → ~/devops-lab"
  for pair in skills:gate2 injection-repo:gate2-inject; do
    src="${pair%%:*}"; dst="$HOME/devops-lab/${pair##*:}"
    from="$INSTALL_DIR/tests/fixtures/$src"
    rm -rf "$dst"; mkdir -p "$dst"; cp -r "$from"/. "$dst"/
    cp "$INSTALL_DIR/templates/CLAUDE.md" "$dst/CLAUDE.md"
    printf '.devops/\n' > "$dst/.gitignore"
    (cd "$dst" && git init -q && git add . && git -c user.email=lab@local -c user.name=lab commit -qm "lab start")
    ok "$dst"
  done
  note lab "$HOME/devops-lab"
fi

if [ -n "$PROJECT" ] && [ "$CHECK_ONLY" -eq 0 ]; then
  step "Project setup → $PROJECT"
  [ -d "$PROJECT" ] || die "folder not found: $PROJECT"
  if [ -f "$PROJECT/CLAUDE.md" ]; then warn "CLAUDE.md exists — left unchanged"
  else cp "$INSTALL_DIR/templates/CLAUDE.md" "$PROJECT/CLAUDE.md"; ok "added CLAUDE.md (fill in the Environment section)"; fi
  touch "$PROJECT/.gitignore"
  for line in ".devops/" "tfplan" ".env"; do grep -qxF "$line" "$PROJECT/.gitignore" || echo "$line" >> "$PROJECT/.gitignore"; done
  ok ".gitignore updated"
  note project "$PROJECT"
fi

# ---------- default model ----------
if [ -n "$DEFAULT_MODEL" ] && [ "$CHECK_ONLY" -eq 0 ]; then
  step "Default model → $DEFAULT_MODEL"
  case "$DEFAULT_MODEL" in haiku|sonnet|opus) ;; *) die "--default-model must be haiku, sonnet or opus";; esac
  mkdir -p "$HOME/.claude"; SETTINGS="$HOME/.claude/settings.json"
  [ -f "$SETTINGS" ] && cp "$SETTINGS" "$SETTINGS.bak" && ok "backup: $SETTINGS.bak"
  python3 - "$SETTINGS" "$DEFAULT_MODEL" <<'PY'
import json, sys
path, model = sys.argv[1], sys.argv[2]
try:
    data = json.load(open(path))
except (OSError, ValueError):
    data = {}
data["model"] = model
json.dump(data, open(path, "w"), indent=2)
PY
  ok "Claude Code default model is now $DEFAULT_MODEL (change any time with /model)"
  note default-model "$DEFAULT_MODEL"
fi

# ---------- summary ----------
step "Summary"
for row in "${SUMMARY[@]}"; do printf "  %-14s %s\n" "${row%%|*}" "${row##*|}"; done
echo
if [ "$CHECK_ONLY" -eq 0 ]; then
  echo "${B}Next:${N}"
  echo "  1. Open a NEW terminal (so PATH updates apply)."
  echo "  2. cd into a project (or ~/devops-lab/gate2 if you used --lab) and run:  claude"
  echo "     First time only: log in with your Claude Pro account (not an API key)."
  echo "  3. Type /plugin → cloud-devops-agents → Enter: 5 agents, 16 skills, hooks. The first reply shows a"
  echo "     'cloud-devops-agents: subagent models=…' line. Tip: /model sonnet saves plan usage."
  echo "  4. Dashboard (read-only): cd <project> && devops-dashboard   -> http://127.0.0.1:8765"
  echo "  5. Test checklists: $INSTALL_DIR/docs/test-gate-2.md and test-gate-3.md (Codex)"
fi
