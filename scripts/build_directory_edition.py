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

# The edition ships no helper commands, so every `devops-*` instruction becomes a plain Markdown run record,
# the scanners by name, or a question to the user in chat (policy 2B/2D: no undelivered features or outside tools).
EDITION_REGEX = [
    (
        r"Start: `devops-run --as [a-z-]+ status <n> working --stage executing`, then read the run folder's `context\.md` "
        r"\(and on a retry `tasks/<n>/review\.json` \+ `handoff\.json`\)\.",
        "Start: read the run folder's `context.md` (on a retry also `tasks/<n>/review.md` and your `handoff.md`).",
    ),
    (
        r"Run `devops-checks` on ([^.]*?) before finishing\.",
        r"Before finishing, check \1 with `terraform validate`, `helm lint` or `kubectl apply --dry-run` where they "
        r"fit, give the user the scanner commands to run, and write the results to `tasks/<n>/checks.md`; a check "
        r"the user has not run is SKIPPED, never PASS.",
    ),
    (
        r"`devops-run --as [a-z-]+ handoff <n>[^`]*`",
        "write `tasks/<n>/handoff.md`: files changed, each command with its exit code, decisions, assumptions, "
        "what is untested, open questions.",
    ),
    (
        r"`tasks/<n>/review\.json` and your previous `handoff\.json`",
        "`tasks/<n>/review.md` and your previous `handoff.md`",
    ),
    (r"`devops-checks( [^`]*)?` runs (it|what is installed|most of these)[^)]*", "give the user these commands to run"),
]

EDITION_EXACT = [
    (
        "T2 = produce the artifact, `devops-run request-approval <n> --reason … --artifact <file>`, and stop. "
        "Act only after `devops-run approved <n> --artifact <file>` exits 0.",
        "T2 = produce the artifact (for example a saved plan file), stop, and ask the user in chat to review and "
        "approve it. Act only after they say yes, on exactly that artifact.",
    ),
    (
        "**A. Blind** — `devops-run --as qa-auditor review-pack <n> --step a` (criteria, diff, checks; no executor text).",
        "**A. Blind** — read the criteria in `context.md`, the diff and `tasks/<n>/checks.md`; do not open "
        "`handoff.md` yet.",
    ),
    ("trust `checks.json` for what it covers", "trust `checks.md` for what it covers"),
    (
        "**B. Claims** — `devops-run --as qa-auditor review-pack <n> --step b`.",
        "**B. Claims** — now read `tasks/<n>/handoff.md`.",
    ),
    (
        'Record: `devops-run --as qa-auditor review <n> --verdict PASS|FAIL --finding "sev|file:line|issue|fix" '
        '--claim "claim|verified|false"`.',
        "Record: your reply is the review (verdict PASS or FAIL, each finding with severity, file:line, issue and "
        "fix, each claim verified or false); the orchestrator saves it as `tasks/<n>/review.md`.",
    ),
    (
        "If a run folder is given: `devops-run --as sre status <n> working --stage executing`, then read its `context.md`.",
        "If a run folder is given, read its `context.md` first.",
    ),
    (" (from `templates/runbook.md`)", ""),
    (
        'In a run, record facts: `devops-run --as sre handoff <n> --cmd "<command>::<exit>" --decision "cause: … '
        '(confidence)" --untested …`.',
        "In a run, record facts in `tasks/<n>/handoff.md`: each command with its exit code, the cause with its "
        "confidence, what is untested.",
    ),
    (
        "then `devops-learn list` (playbook rules + lessons from past runs:",
        "then `.devops/lessons.md` if it exists (lessons from past runs:",
    ),
    (
        'Add each task with `devops-run --as tech-lead task add <n> "<title>" --owner <agent> --risk T<0-3>` and write '
        "details into `context.md` under `## Plan`:",
        "Write the plan into `context.md` under `## Plan`:",
    ),
    (
        "Prefer verify commands that `devops-checks` already covers.",
        "Prefer verify commands that run the free scanners (hadolint, checkov, actionlint, kubeconform, terraform validate).",
    ),
    (" (it will show `devops-run show`)", ""),
    (
        "Any blocker = FAIL. Read-only; never fix.",
        "Any blocker = FAIL. You have no write tools: never change the work under review.",
    ),
    ("- Read-only only. Confirm context first", "- Stay read-only: diagnose, don't change. Confirm context first"),
    (
        "Run the checks (`devops-checks`, the project's tests); scan images with `trivy image` (`devops-checks --image <name>`).",
        "Run the checks (the installed scanners, the project's tests); scan images with `trivy image <name>` if trivy is installed.",
    ),
    (
        "4. With a local lab cluster (`devops-lab up`): `devops-checks --cluster <chart>`, which adds a server-side "
        "dry-run on the `kind-*` context only.",
        "4. With a local kind cluster: `kubectl --context kind-<name> apply --dry-run=server -f <rendered.yaml>`, "
        "never against any other cluster without the user's go-ahead.",
    ),
    (
        "Practice cluster: `devops-lab up` creates a local kind cluster. `devops-checks --cluster <files>` server-side "
        "dry-runs manifests there (the `kind-*` context only).\n",
        "Practice cluster: a local kind cluster is a safe place for `kubectl apply --dry-run=server`; ask the user "
        "before dry-running against any other cluster.\n",
    ),
    ("- `devops-checks <file>`: actionlint + checkov for", "- Checks: actionlint + checkov for"),
]

HELPER_CMD = re.compile(r"devops-(run|checks|learn|lab|dashboard|tokens|mcp)\b|scripts/|python3 …")

RUN_RECORD_NOTE = (
    "**Run record:** plain Markdown files in `.devops/runs/<id>/`: `context.md`, and per task `handoff.md`, "
    "`checks.md` and `review.md`. This edition has no helper commands; use the tools Claude Code gives you.\n"
)

ORCHESTRATE_SKILL = """---
name: orchestrate
description: Entry point for ANY DevOps request - fix, create, review or investigate Dockerfiles, CI/CD, Terraform, Kubernetes, cloud, Linux, monitoring. Picks the cheapest safe workflow (quick, light or full), keeps a run record in Markdown and verifies with evidence.
---
# Orchestrate a DevOps request

This edition is instructions only: it has no helper commands and enforces nothing. Claude Code's permission settings
decide what runs, so ask the user before anything that changes a real system.

**Chat mode** (claude.ai chat, or no shell to the user's repo, or no subagents): act as the advisor. Write or review
the files with the matching skill, give them back as files, and end with the exact checks the user should run and
what each would prove. Don't claim checks passed that you didn't run.

## 1. Pick the size: always the smallest that fits

| Size | When | Who |
|---|---|---|
| **Quick** | Read-only question (status, logs, "why did X fail") | delegate once to `sre`; no run record |
| **Light** | Local edit of 1–2 files that a free check covers (Dockerfile, workflow, K8s YAML, small .tf), no real-system change | **you do it yourself** with the matching skill; no subagents |
| **Full** | 3+ tasks, any T2 step (apply, deploy, push, paid call), unknown cause, or no automatic check | `tech-lead` → `platform-engineer` / `release-engineer` / `sre` → `qa-auditor` |

Unsure? Choose Light; switch to Full if checks fail twice or scope grows.

## 2. Run record (Light and Full)

Create `.devops/runs/<yyyymmdd-hhmm>-<slug>/context.md` (≤ 40 lines): goal, files in scope, constraints, the user's
answers, acceptance criteria each with a `verify:` command. Per task, the agents write `tasks/<n>/handoff.md`,
`checks.md` and `review.md`. Delegate with a short prompt only: `Run: <folder>. Task <n>. Read context.md. <one line>.`

## 3. Checks

Run the built-in checks that fit the files: `terraform fmt -check` / `terraform validate`, `helm lint`,
`kubectl apply --dry-run=client`. Don't run or install third-party scanners yourself: give the user the exact
commands that fit (for example `hadolint`, `checkov`, `actionlint`, `kubeconform`, `tflint`, `cfn-lint`,
`ansible-lint`, `gitleaks`) to run on their machine, and use the output they paste back. Write each result (PASS,
FAIL or SKIPPED with the reason) to `checks.md`; a check nobody ran is SKIPPED, never PASS.

## 4. Light flow

1. Create the run folder and `context.md`.
2. Edit with the skill, using the Edit/Write tools. If something the task needs is missing (e.g. a lockfile), say so;
   don't add a fallback that installs without the lockfile.
3. Run the built-in checks and give the user the scanner commands; fix what they report. At most 3 rounds; if
   still failing, switch to Full.
4. Report: verdict + 3–6 evidence lines + what was not checked.

## 5. Full flow

1. `tech-lead` writes the numbered plan (risk T0–T3) into `context.md`. Never execute T3: tell the user.
2. Executors work in dependency order (read-only `sre` tasks may run in parallel) and write `handoff.md`.
   **T2 tasks:** the executor produces the artifact (e.g. `terraform plan -out=tfplan`) and stops. Show the user what
   it would change and ask in chat; continue only after they say yes, and still ask before the real command.
3. Only after an executor has written its `handoff.md`: run the checks, then `qa-auditor` reviews in two steps
   (blind, then claims); save its reply as `review.md`.
4. FAIL → the same executor reads `review.md` and its previous handoff and fixes; max 2 retries, then ask the user.
5. Optionally add 1–2 facts the run taught you to `.devops/lessons.md` (facts only, never "skip X"). Report as in Light.

## Rules

- Done only with evidence (checks PASS, or qa-auditor PASS). Missing tool = SKIPPED, never PASS. A false claim = FAIL.
- No paid cloud APIs and no billable resources without the user's explicit yes.
- Recommend a read-only cloud role for daily work, and keep Claude Code's approval prompts on.
- Keep your messages short; don't echo file contents unless asked.
"""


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


SCANNER_RE = re.compile(
    r"\b(hadolint|checkov|trivy|tflint|kubeconform|conftest|actionlint|gitleaks|ansible-lint|cfn-lint|cfn-guard|"
    r"cdk-nag|kube-linter|promtool)\b|kind cluster"
)
SCANNER_NOTE = (
    "> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters "
    "(hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, "
    "cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the "
    "output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, "
    "`docker`, `git` and the cloud CLIs are used as usual, with the user's permission.\n"
)
SCANNER_EXACT = [
    (
        "Run the checks (the installed scanners, the project's tests); scan images with `trivy image <name>` if trivy "
        "is installed.",
        "Run the project's tests; give the user the scanner commands to run (for images, `trivy image <name>`).",
    ),
    (
        "Prefer verify commands that run the free scanners (hadolint, checkov, actionlint, kubeconform, terraform "
        "validate).",
        "Prefer verify commands the agents can run (`terraform validate`, `helm lint`, `kubectl apply --dry-run`); "
        "list scanner commands (hadolint, checkov, actionlint, kubeconform) for the user to run.",
    ),
    (
        '`curl -sS -o /dev/null -w "%{http_code}" <url>`',
        '`curl -sS -o /dev/null -w "%{http_code}" <url>` (the user\'s own service only)',
    ),
]


def with_scanner_note(body: str) -> str:
    """Put SCANNER_NOTE after the first heading of a body that names a third-party scanner."""
    if not SCANNER_RE.search(body):
        return body
    lines = body.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith("# "):
            return "\n".join(lines[: i + 1] + ["", SCANNER_NOTE.rstrip("\n")] + lines[i + 1 :])
    return SCANNER_NOTE + "\n" + body.lstrip("\n")


def frontmatter_split(text: str) -> tuple[list[str], str]:
    if not text.startswith("---\n"):
        return [], text
    end = text.index("\n---\n", 4)
    return text[4:end].splitlines(), text[end + 5 :]


def edition_text(text: str) -> str:
    for old, new in REPLACEMENTS + EDITION_EXACT:
        text = text.replace(old, new)
    for pat, new in EDITION_REGEX:
        text = re.sub(pat, new, text)
    for old, new in SCANNER_EXACT:
        text = text.replace(old, new)
    lines, body = frontmatter_split(text)
    if lines:
        return "---\n" + "\n".join(lines) + "\n---\n" + with_scanner_note(body)
    return with_scanner_note(text)


def edition_agent(text: str) -> str:
    text = edition_text(text)
    lines, body = frontmatter_split(text)
    kept = [ln for ln in lines if ln.split(":", 1)[0].strip() in AGENT_KEYS]
    return "---\n" + "\n".join(kept) + "\n---\n" + body.rstrip("\n") + "\n\n" + RUN_RECORD_NOTE


def edition_skill(name: str, text: str) -> str:
    if name == "orchestrate":
        return ORCHESTRATE_SKILL
    return edition_text(text)


def edition_readme(manifest: dict) -> str:
    return f"""# Cloud DevOps Agents: AWS DevOps & cloud engineer team for Claude Code

{manifest["description"]}

This is the **directory edition**: 5 agents (tech-lead, platform-engineer, release-engineer, sre, qa-auditor) and
24 skills: instructions for Claude, with no code of its own. The skills cover AWS (EKS, ECS/Fargate, Lambda, IAM,
cost/FinOps, CloudFormation/CDK, networking, Well-Architected), Terraform, Kubernetes, Helm, Docker, CI/CD,
GitOps, Ansible, incident response and secrets hygiene.

## Examples

Type these in Claude Code (the prefix picks the workflow: `quick` read-only, `light` small edit, `full` the team):

```text
/cloud-devops-agents:orchestrate quick: why is the api deployment in namespace prod crash-looping?
/cloud-devops-agents:orchestrate light: review the Dockerfile in docker-build/ and fix any problems
/cloud-devops-agents:orchestrate full: add k8s/deployment.yaml with 2 replicas, non-root, limits and probes on port 3000
/cloud-devops-agents:orchestrate full: find AWS cost waste in eu-west-1 and give me a savings table (read-only)
/cloud-devops-agents:orchestrate full: add a GitHub Actions workflow that lints the Dockerfile and builds the image
```

Each run keeps its notes in `.devops/runs/<id>/` (`context.md`, `handoff.md`, `checks.md`, `review.md`), and
in a `full` run the QA agent is asked to review the work before it is reported as done. The agents don't run or install
third-party scanners: they give you the commands (for example hadolint, checkov, actionlint, kubeconform) to run
yourself, and use the output you paste back.

## Full edition

A separate full edition, with enforced guards and helper tools, is described in the project's repository. It is not
part of this plugin, and nothing in this plugin loads or installs it. Use one edition, not both.

## Safety in this edition: what is missing

This edition is **instructions only**. It has no hooks, scripts or servers, so it **enforces nothing**:

- "Read-only", "ask the user first" and the T2/T3 approval steps are **instructions** to the agents. Nothing in the
  plugin blocks a command.
- All five agents have the **Bash** tool, so they can run shell commands, including your cloud CLIs (AWS, Azure,
  Google Cloud), `kubectl`, `terraform` and `git`, with the credentials already on your machine. The engineers can also
  edit and write files; tech-lead and sre can write files; qa-auditor has no write tools.
- What actually runs is decided by **your Claude Code permission settings**: keep approval prompts on, and give the
  agents a **read-only cloud role** for daily work.
- The command guard, file guard, prompt-injection watch and human-only approvals bound to a plan file exist only in
  the full edition.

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
    leftover = [
        os.path.relpath(os.path.join(d, f), out)
        for d, _, fs in os.walk(out)
        for f in fs
        if f.endswith(".md")
        and f != "README.md"
        and HELPER_CMD.search(open(os.path.join(d, f), encoding="utf-8").read())
    ]
    if leftover:
        raise SystemExit(f"build-directory-edition: helper commands left in {', '.join(leftover)}; add a rewrite rule")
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
