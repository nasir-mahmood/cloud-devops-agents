#!/usr/bin/env python3
"""Build the directory edition of the plugin: plugins/cloud-devops-agents/.

Anthropic's plugin directory accepts plugins from non-verified publishers only when they are made of
Markdown, JSON and images (agents, skills, manifest, icon): no hooks, scripts, installer or tests.
This script derives that edition from the full plugin at the repo root, so there is one source of truth.

  python3 scripts/build_directory_edition.py          # (re)build
  python3 scripts/build_directory_edition.py --check  # exit 1 if the committed edition is out of date (CI)
"""

from __future__ import annotations

import argparse
import filecmp
import json
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_REL = os.path.join("plugins", "cloud-devops-agents")
AGENT_KEYS = ("name", "description", "tools", "model")  # frontmatter keys every publisher may use
MANIFEST_KEYS = (
    "name",
    "displayName",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "icon",
    "documentationUrl",
    "supportUrl",
    "privacyPolicyUrl",
    "termsOfServiceUrl",
)

EDITION_DESCRIPTION = (
    "AWS DevOps and cloud engineer agents for Claude Code: Tech Lead, Platform, Release and SRE agents plus an "
    "independent QA/DevSecOps reviewer, with 24 skills for AWS (EKS, ECS, Lambda, IAM, cost/FinOps, "
    "CloudFormation/CDK, networking, Well-Architected), Terraform, Kubernetes, Helm, Docker and CI/CD. "
    "This edition is instructions only: it enforces nothing. Read-only rules and approval steps are guidance to the "
    "agents, which can run shell commands; Claude Code's permission settings decide what actually runs. "
    "Enforced guards are in the full edition on GitHub."
)

TOOLKIT_NOTE = (
    "**Directory edition:** if the `devops-run` / `devops-checks` commands are not installed (they come with the "
    "full edition on GitHub), keep the same record as Markdown in the run folder `.devops/runs/<id>/`: "
    "`context.md`, and per task `plan.md`, `handoff.md` (files, each command with its exit code, decisions, "
    "assumptions, what is untested), `checks.md` and `review.md`. Run whichever scanners are installed "
    "(hadolint, checkov, actionlint, kubeconform, terraform validate, tflint, cfn-lint, gitleaks) directly; "
    "a scanner that is missing is SKIPPED, never PASS. For a T2 approval, stop and ask the user in chat.\n"
)

ORCHESTRATE_COMMANDS = (
    "Commands: with the full edition installed, `devops-run` keeps the shared run record and `devops-checks` runs "
    "the scanners. Without it (this directory edition), keep the run record as Markdown files in "
    "`.devops/runs/<id>/` and run the installed scanners directly; tell the agents which way you work in "
    "`context.md`.\n"
)

# Wording that the directory's scanner reads as install/download/decode commands, in the edition only,
# and claims that rely on the full edition's hooks (the edition has none, so it must not promise them).
REPLACEMENTS = [
    (
        "are stopped by the safety hook (project/cluster/database deletes and IAM changes are blocked).",
        "are for the user to run or approve: ask first, and never run project, cluster or database deletes or IAM changes yourself.",
    ),
    (
        "is stopped by the safety hook (deletes of groups, clusters, databases and role changes are blocked).",
        "is for the user to run or approve: ask first, and never run deletes of groups, clusters or databases or role changes yourself.",
    ),
    ("need human approval (safety hook).", "need the user's approval: ask before running them."),
    ("so the guard asks first.", "so ask the user before using it."),
    ("need human approval via the safety hook.", "need the user's approval: ask before running them."),
    ("the safety hook asks the human (destroy is blocked).", "ask the user and let them run it; never run `destroy`."),
    ("The safety hook will stop these for approval.", "Ask the user before any of these."),
    ("; the safety hook still asks before the real command.", "; still ask the user before running the real command."),
    ("Accept/reject is human-only.", "Only the user accepts or rejects proposals."),
    (
        "Model choice is automatic (router hook); don't pass `model` unless the user asks.",
        "Each agent's model is set in its file; don't pass `model` unless the user asks.",
    ),
    ("(the safety hook asks the user)", "(ask the user to do it)"),
    ("The guard blocks `aws iam` write calls by agents.", "Never run `aws iam` write calls yourself."),
    ("Read-only diagnosis of", "Diagnosis (instructed to stay read-only) of"),
    (
        "Finds root cause with evidence; never changes anything.",
        "Finds root cause with evidence; instructed never to change anything.",
    ),
    ("Full-size runs only. Read-only.", "Full-size runs only. Instructed not to change anything."),
    ("no `curl | sh`", "never pipe a downloaded script into a shell"),
    (
        "`aws iam generate-credential-report`, then `aws iam get-credential-report --query Content --output text | base64 -d`.",
        "`aws iam generate-credential-report`, then `aws iam get-credential-report` (the report is a base64-encoded CSV; decode it locally to read it).",
    ),
    (
        "`npm ci`, `npm test`, `npm run build` (use pnpm/yarn if lockfile says so)",
        "clean install from the lockfile, then the test and build scripts (pnpm/yarn if the lockfile says so)",
    ),
    ("CI uses `npm ci`", "CI installs strictly from the lockfile"),
    (
        "`pip install -r requirements.txt` or `pip install .`, `pytest`",
        "install the pinned requirements or the project with pip, then `pytest`",
    ),
    ("don't add fallbacks like `npm ci || npm install`", "don't add a fallback that installs without the lockfile"),
]


def frontmatter_split(text: str) -> tuple[list[str], str]:
    if not text.startswith("---\n"):
        return [], text
    end = text.index("\n---\n", 4)
    return text[4:end].splitlines(), text[end + 5 :]


def edition_agent(text: str) -> str:
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    lines, body = frontmatter_split(text)
    kept = [ln for ln in lines if ln.split(":", 1)[0].strip() in AGENT_KEYS]
    return "---\n" + "\n".join(kept) + "\n---\n" + body.rstrip("\n") + "\n\n" + TOOLKIT_NOTE


def edition_skill(name: str, text: str) -> str:
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    if name == "orchestrate":
        text = re.sub(r"^Commands: .*\n", ORCHESTRATE_COMMANDS, text, count=1, flags=re.M)
    return text


def edition_readme(manifest: dict) -> str:
    repo = manifest.get("repository", "")
    return f"""# Cloud DevOps Agents: AWS DevOps & cloud engineer team for Claude Code

{manifest["description"]}

This is the **directory edition**: 5 agents (tech-lead, platform-engineer, release-engineer, sre, qa-auditor) and
24 skills: instructions for Claude, with no code of its own. The skills cover AWS (EKS, ECS/Fargate, Lambda, IAM,
cost/FinOps, CloudFormation/CDK, networking, Well-Architected), Terraform, Kubernetes, Helm, Docker, CI/CD,
GitOps, Ansible, incident response and secrets hygiene.

Start with `/cloud-devops-agents:orchestrate quick|light|full: <your request>`.

## Full edition

The [full edition]({repo}) adds the safety hooks (command guard, file guard, prompt-injection watch, model router),
the `devops-run` run record with human-only approvals, `devops-checks` with free scanners and policy checks, the
learning loop, a local practice cluster and an installer for macOS and Linux. Install one edition, not both.

## Safety in this edition: what is missing

This edition is **instructions only**. It has no hooks, scripts or servers, so it **enforces nothing**:

- "Read-only", "ask the user first" and the T2/T3 approval steps are **instructions** to the agents. Nothing in the
  plugin blocks a command.
- The agents have the **Bash** tool (and the engineers **Write/Edit**), so they can run shell commands, including your
  cloud CLIs (AWS, Azure, Google Cloud), `kubectl`, `terraform` and `git`, with the credentials already on your machine.
- What actually runs is decided by **your Claude Code permission settings**: keep approval prompts on, and give the
  agents a **read-only cloud role** for daily work.
- The command guard, file guard, prompt-injection watch, human-only approvals bound to a plan file and the scanner
  tooling exist only in the full edition.

## What this edition sends

The plugin itself sends nothing anywhere. Commands the agents run, with your permission, talk to the services they
are for (for example your AWS account through the AWS CLI), as they would if you ran them yourself.

License: MIT.
"""


def build(out: str) -> None:
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, ".claude-plugin"))
    src_manifest = json.load(open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8"))
    manifest = {k: src_manifest[k] for k in MANIFEST_KEYS if k in src_manifest}
    manifest["icon"] = "./.claude-plugin/icon.png"
    manifest["description"] = EDITION_DESCRIPTION
    with open(os.path.join(out, ".claude-plugin", "plugin.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    shutil.copyfile(os.path.join(ROOT, ".claude-plugin", "icon.png"), os.path.join(out, ".claude-plugin", "icon.png"))
    os.makedirs(os.path.join(out, "agents"))
    for name in sorted(os.listdir(os.path.join(ROOT, "agents"))):
        if name.endswith(".md"):
            text = open(os.path.join(ROOT, "agents", name), encoding="utf-8").read()
            open(os.path.join(out, "agents", name), "w", encoding="utf-8").write(edition_agent(text))
    for name in sorted(os.listdir(os.path.join(ROOT, "skills"))):
        src = os.path.join(ROOT, "skills", name, "SKILL.md")
        if os.path.isfile(src):
            os.makedirs(os.path.join(out, "skills", name))
            text = open(src, encoding="utf-8").read()
            open(os.path.join(out, "skills", name, "SKILL.md"), "w", encoding="utf-8").write(edition_skill(name, text))
    open(os.path.join(out, "README.md"), "w", encoding="utf-8").write(edition_readme(manifest))
    shutil.copyfile(os.path.join(ROOT, "LICENSE"), os.path.join(out, "LICENSE"))


def same_tree(a: str, b: str) -> bool:
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.funny_files:
        return False
    _, mismatch, errors = filecmp.cmpfiles(a, b, cmp.common_files, shallow=False)
    return (
        not mismatch and not errors and all(same_tree(os.path.join(a, d), os.path.join(b, d)) for d in cmp.common_dirs)
    )


def main() -> int:
    ap = argparse.ArgumentParser(prog="build-directory-edition")
    ap.add_argument("--check", action="store_true", help="fail if plugins/cloud-devops-agents is out of date")
    a = ap.parse_args()
    out = os.path.join(ROOT, OUT_REL)
    if a.check:
        with tempfile.TemporaryDirectory() as tmp:
            build(os.path.join(tmp, "edition"))
            if not os.path.isdir(out) or not same_tree(os.path.join(tmp, "edition"), out):
                print(
                    f"directory edition is out of date: run python3 scripts/build_directory_edition.py and commit {OUT_REL}"
                )
                return 1
        print("directory edition is up to date")
        return 0
    build(out)
    print(f"built {OUT_REL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
