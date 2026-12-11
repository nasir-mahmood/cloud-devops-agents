#!/usr/bin/env python3
"""Validate plugin structure: manifests, hooks, agents and skills. Run: python3 tests/test_structure.py"""

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def load(path):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        errors.append(f"{path}: {e}")
        return {}


plugin = load(".claude-plugin/plugin.json")
market = load(".claude-plugin/marketplace.json")
hooks = load("hooks/hooks.json")
load("config/models.json")

if not re.fullmatch(r"\d+\.\d+\.\d+", plugin.get("version", "")):
    errors.append("plugin.json: version must be semver")
if plugin.get("name") not in [p.get("name") for p in market.get("plugins", [])]:
    errors.append("marketplace.json: must list the plugin by the same name")
for event in hooks.get("hooks", {}).values():
    for group in event:
        for h in group.get("hooks", []):
            for script in re.findall(r"hooks/[\w.]+\.py", h.get("command", "")):
                if not os.path.isfile(os.path.join(ROOT, script)):
                    errors.append(f"hooks.json: missing {script}")

files = glob.glob(os.path.join(ROOT, "agents", "*.md")) + glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))
for path in files:
    text = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    rel = os.path.relpath(path, ROOT)
    if not m:
        errors.append(f"{rel}: missing frontmatter")
        continue
    fm = m.group(1)
    for key in ("name", "description"):
        if not re.search(rf"^{key}:\s*\S", fm, re.M):
            errors.append(f"{rel}: missing {key}")
    model = re.search(r"^model:\s*(\S+)", fm, re.M)
    if model and model.group(1) not in ("haiku", "sonnet", "opus", "inherit"):
        errors.append(f"{rel}: unknown model {model.group(1)}")

# Architecture doc must stay in sync with the code (diagrams + tables in docs/architecture.md).
arch_path = os.path.join(ROOT, "docs", "architecture.md")
if not os.path.isfile(arch_path):
    errors.append("docs/architecture.md missing")
else:
    arch = open(arch_path, encoding="utf-8").read()
    agents = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "agents", "*.md")))
    skills = sorted(
        os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))
    )
    scripts = sorted(set(re.findall(r"hooks/([\w]+\.py)", json.dumps(hooks))))
    for kind, names in (("agent", agents), ("skill", skills), ("hook", scripts)):
        for n in names:
            if f"`{n}`" not in arch and n not in arch:
                errors.append(f"docs/architecture.md: {kind} '{n}' is not documented (update diagrams/tables)")
    m = re.search(r"Skills library \((\d+)\)", arch)
    if not m or int(m.group(1)) != len(skills):
        errors.append(f"docs/architecture.md: diagram says {m.group(1) if m else '?'} skills, plugin has {len(skills)}")
    if arch.count("```mermaid") < 2:
        errors.append("docs/architecture.md: expected 2 mermaid diagrams")

# Naming conventions (docs/naming-conventions.md)
FIXED = {
    "plugin.json",
    "marketplace.json",
    "hooks.json",
    "SKILL.md",
    "CLAUDE.md",
    "README.md",
    "ROADMAP.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "PRIVACY.md",
    "LICENSE",
    "Dockerfile",
    ".gitignore",
    ".gitleaks.toml",
    "dependabot.yml",
    # tool-mandated names (GitHub, pre-commit, linters, packaging)
    "VERSION",
    "CODEOWNERS",
    "PULL_REQUEST_TEMPLATE.md",
    "pyproject.toml",
    "conftest.py",
    "icon.png",
    "requirements-ci.txt",
    "fixture_secrets.py",
    ".editorconfig",
    ".pre-commit-config.yaml",
    ".yamllint.yml",
    ".markdownlint.json",
}
FIXED_DIRS = {"ISSUE_TEMPLATE"}
KEBAB = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SNAKE = re.compile(r"^[a-z0-9]+(_[a-z0-9]+)*$")
for dirpath, dirnames, filenames in os.walk(ROOT):
    rel = os.path.relpath(dirpath, ROOT)
    dirnames[:] = [
        d
        for d in dirnames
        if d not in (".git", "__pycache__", ".devops", "dist", ".pytest_cache", ".ruff_cache", ".venv")
    ]
    if rel.startswith(os.path.join("tests", "fixtures")):
        continue  # fixtures imitate real-world repos
    for d in dirnames:
        if not d.startswith(".") and d not in FIXED_DIRS and not KEBAB.match(d):
            errors.append(f"naming: folder '{os.path.join(rel, d)}' must be kebab-case")
    for f in filenames:
        path = os.path.join(rel, f)
        stem, ext = os.path.splitext(f)
        if f in FIXED:
            continue
        if ext == ".py":
            ok = SNAKE.match(stem) and (not rel.startswith("tests") or stem.startswith("test_") or stem == "conftest")
            if not ok:
                errors.append(f"naming: '{path}' must be snake_case (tests: test_<name>.py)")
        elif ext == ".sh":
            ok = (SNAKE.match(stem) and stem.startswith("test_")) if rel.startswith("tests") else KEBAB.match(stem)
            if not ok:
                errors.append(f"naming: '{path}' must be kebab-case (tests: test_<name>.sh)")
        elif ext in (".md", ".json", ".yml", ".yaml", ".toml", ".rego"):
            if not KEBAB.match(stem):
                errors.append(f"naming: '{path}' must be lowercase kebab-case (or a fixed name)")
        elif not f.startswith("."):
            errors.append(f"naming: '{path}' has an unexpected type; add a rule to docs/naming-conventions.md")
# frontmatter name must equal file/folder name
for path in files:
    text = open(path, encoding="utf-8").read()
    m = re.search(r"^name:\s*(\S+)", text, re.M)
    expected = os.path.basename(os.path.dirname(path)) if path.endswith("SKILL.md") else os.path.basename(path)[:-3]
    if m and m.group(1) != expected:
        errors.append(f"naming: {os.path.relpath(path, ROOT)} has name '{m.group(1)}', expected '{expected}'")
# lean-mode policy: every agent declares effort, maxTurns and omitClaudeMd, and stays short
for path in glob.glob(os.path.join(ROOT, "agents", "*.md")):
    text = open(path, encoding="utf-8").read()
    fm = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not fm:
        continue
    for key in ("effort", "maxTurns", "omitClaudeMd"):
        if not re.search(rf"^{key}:\s*\S", fm.group(1), re.M):
            errors.append(f"lean: {os.path.relpath(path, ROOT)} must set {key}")
    words = len(fm.group(2).split())
    if words > 300:
        errors.append(f"lean: {os.path.relpath(path, ROOT)} prompt has {words} words (max 300: persona tax)")
# router config keys must be real agents
cfg_agents = set(load("config/models.json").get("agents", {}))
real_agents = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "agents", "*.md"))}
if cfg_agents != real_agents:
    errors.append(f"config/models.json agents {sorted(cfg_agents)} != agents/ {sorted(real_agents)}")

for e in errors:
    print("ERROR", e)
print(f"validate: {len(files)} agent/skill files, {len(errors)} errors")
sys.exit(1 if errors else 0)
