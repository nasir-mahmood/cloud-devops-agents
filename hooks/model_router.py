#!/usr/bin/env python3
"""Subagent model router (PreToolUse on the Agent/Task tool).

Picks haiku / sonnet / opus for each subagent call with deterministic rules
(no LLM call, zero tokens), clamps to the agent's min/max and to the models
marked available in config/models.json, then rewrites the call's `model`.

Overrides: put [model:haiku|sonnet|opus] in the delegation prompt.
Log: .devops/router.log (in the project) — one line per decision.
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import time

from devops_common import project_root  # noqa: E402

ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(ROOT, "config", "models.json")


def load_config():
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)


def has_any(text, words):
    return [w for w in words if re.search(r"(?<!\w)" + re.escape(w.strip()) + r"(?!\w)", text)]


def decide(agent, prompt, cfg):
    order = cfg["tier_order"]
    avail = [m for m in order if cfg["available"].get(m)]
    if not avail:
        return None, "no models marked available"
    a = cfg["agents"].get(agent, {})
    text = " ".join(prompt.lower().split())
    reasons = []

    forced = re.search(r"\[model:(haiku|sonnet|opus)\]", text)
    if forced:
        tier = order.index(forced.group(1))
        reasons.append(f"forced {forced.group(1)}")
    else:
        tier = order.index(a.get("default", cfg["unknown_agent_default"]))
        reasons.append(f"default {order[tier]}")
        r = cfg["rules"]
        up = has_any(text, r["upgrade_keywords"])
        risk = has_any(text, r["high_risk_keywords"])
        retry = has_any(text, r["retry_keywords"])
        down = has_any(text, r["downgrade_keywords"])
        if retry:
            tier += 1
            reasons.append("retry +1")
        if up and len(up) >= 2 or (up and len(text) > r["long_prompt_chars"]):
            tier += 1
            reasons.append(f"complex +1 ({', '.join(up[:2])})")
        elif up:
            reasons.append(f"hint: {up[0]}")
        if risk and agent == "qa-auditor":
            tier += 1
            reasons.append("high-risk review +1")
        if down and not up and not risk and not retry and len(text) < r["short_prompt_chars"]:
            tier -= 1
            reasons.append("simple -1")
        lo = order.index(a.get("min", order[0]))
        hi = order.index(a.get("max", order[-1]))
        tier = max(lo, min(hi, tier))

    tier = max(0, min(len(order) - 1, tier))
    # fall back to nearest available model (prefer the next stronger one)
    want = order[tier]
    if want not in avail:
        stronger = [m for m in order[tier:] if m in avail]
        want = stronger[0] if stronger else avail[-1]
        reasons.append(f"{order[tier]} unavailable")
    return want, "; ".join(reasons)


def log(cwd, line):
    try:
        d = os.path.join(project_root(cwd), ".devops")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "router.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")
    except OSError:
        pass


def main():
    try:
        data = json.load(sys.stdin)
        cfg = load_config()
    except Exception:
        sys.exit(0)  # never block work because of the router
    if data.get("tool_name") not in ("Agent", "Task"):
        sys.exit(0)
    tool_input = dict(data.get("tool_input") or {})
    agent = str(tool_input.get("subagent_type", "")).split(":")[-1]
    prompt = f"{tool_input.get('description', '')} {tool_input.get('prompt', '')}"
    model, why = decide(agent, prompt, cfg)
    if not model:
        sys.exit(0)
    before = tool_input.get("model")
    tool_input["model"] = model
    log(data.get("cwd"), f"agent={agent or '?'} model={model} was={before or '-'} | {why}")
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "allow",
                    "permissionDecisionReason": f"router: {agent} -> {model} ({why})",
                    "updatedInput": tool_input,
                }
            }
        )
    )


if __name__ == "__main__":
    main()
