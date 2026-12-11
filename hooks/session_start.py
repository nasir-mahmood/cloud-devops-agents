#!/usr/bin/env python3
"""SessionStart: short status line (kept tiny: it is added to every session's context).

- available models for the subagent router (config/models.json or DEVOPS_ROUTER_MODELS)
- where the zero-token check script lives
- warns if the main session runs on Opus or if env vars override routing / billing
"""

import json
import os
import shutil
import sys

ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main_model(data):
    m = data.get("model")
    if isinstance(m, dict):
        m = m.get("id") or m.get("display_name")
    if m:
        return str(m)
    for path in (
        os.path.join(os.environ.get("CLAUDE_PROJECT_DIR", "."), ".claude", "settings.local.json"),
        os.path.join(os.environ.get("CLAUDE_PROJECT_DIR", "."), ".claude", "settings.json"),
        os.path.expanduser("~/.claude/settings.json"),
    ):
        try:
            with open(path, encoding="utf-8") as f:
                v = json.load(f).get("model")
            if v:
                return str(v)
        except (OSError, ValueError):
            continue
    return os.environ.get("ANTHROPIC_MODEL", "")


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    try:
        with open(os.path.join(ROOT, "config", "models.json"), encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception as e:
        print(f"cloud-devops-agents: router config not loaded ({e}).")
        return
    env = os.environ.get("DEVOPS_ROUTER_MODELS")
    if env:
        names = {m.strip().lower() for m in env.split(",")}
        cfg["available"] = {m: m in names for m in cfg["tier_order"]}
    avail = ",".join(m for m in cfg["tier_order"] if cfg["available"].get(m)) or "none"
    lines = [
        f"cloud-devops-agents: subagent models={avail}; use the orchestrate skill (quick/light/full) for DevOps work."
    ]
    if not shutil.which("devops-run"):
        # Installed from a marketplace without ./install.sh: give the plugin's own script paths (same tools, same guards).
        s = f"{ROOT}/scripts"
        lines.append(
            "Helper commands are not on PATH; wherever skills or agents say `devops-run`, `devops-checks`, `devops-learn` "
            f"or `devops-lab`, run `python3 {s}/devops_run.py`, `python3 {s}/run_checks.py`, `python3 {s}/devops_learn.py` "
            f"or `python3 {s}/devops_lab.py` instead. Optional scanners: see the plugin README (install.sh)."
        )
    model = main_model(data).lower()
    if "opus" in model:
        lines.append("Token tip: main session is on Opus; `/model sonnet` uses far less of your plan for coordination.")
    if os.environ.get("CLAUDE_CODE_SUBAGENT_MODEL"):
        lines.append("Warning: CLAUDE_CODE_SUBAGENT_MODEL is set and overrides the router.")
    if os.environ.get("ANTHROPIC_API_KEY"):
        lines.append("Warning: ANTHROPIC_API_KEY is set; usage may bill the API instead of your subscription.")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
    sys.exit(0)
