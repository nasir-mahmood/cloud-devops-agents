# Cloud DevOps Agents: AWS DevOps & cloud engineer team for Claude Code, with guardrails

[![CI](https://github.com/nasir-mahmood/cloud-devops-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/nasir-mahmood/cloud-devops-agents/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/nasir-mahmood/cloud-devops-agents)](https://github.com/nasir-mahmood/cloud-devops-agents/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-orange)](https://code.claude.com/docs/en/plugins)
[![Stars](https://img.shields.io/github/stars/nasir-mahmood/cloud-devops-agents?style=social)](https://github.com/nasir-mahmood/cloud-devops-agents/stargazers)

**Cloud DevOps Agents** gives you an **AWS DevOps and cloud engineering team** inside Claude Code (and OpenAI Codex): a Tech Lead, a Platform Engineer, a Release Engineer, an SRE, and an **independent QA/DevSecOps reviewer** that re-checks the work before it reaches you.
It covers **AWS** (EKS, ECS/Fargate, Lambda, IAM, cost/FinOps, CloudFormation/CDK, VPC networking, Well-Architected reviews), **Terraform, Kubernetes, Helm, Docker, GitHub Actions, GitLab CI, Ansible and GitOps**. Free scanners and policy checks verify every change, and nothing touches a real system without **your** approval.

**Cost: only your Claude subscription.** No API keys, no paid services, no cloud agents.

> If this saves you time, please ⭐ the repo. It helps other DevOps engineers find it.

## Built for what cloud engineers do every day

| You ask | What happens |
|---|---|
| "Cut our AWS bill" | Finds idle EBS, EIPs, load balancers, gp2 volumes, NAT data costs and missing log retention, and gives a savings table with fixes |
| "Is our IAM least-privilege?" | Credential report, old keys, missing MFA, wildcard and PassRole policies, OIDC trust checks, with policy fixes |
| "Upgrade EKS to the next version" | Upgrade insights, deprecated APIs, add-on versions, node rollout plan, rollback notes. Changes wait for your approval |
| "Why does my ECS task keep stopping?" | Reads stopped-task reasons, events and logs, then maps them to the fix (ECR route, execution role, health checks) |
| "Lambda is timing out" / "messages stuck in SQS" | Config, logs, metrics, visibility timeout, DLQ and concurrency checks |
| "Why can't my app reach RDS?" | Walks DNS → routes → security groups → NACLs → endpoints, step by step |
| "Review our architecture" | A six-pillar Well-Architected report with high-risk issues, evidence and a roadmap |
| "Write a pipeline / Terraform module / Helm chart" | Built, scanned and independently reviewed before you see "done" |

## Why Cloud DevOps Agents

AI assistants write infrastructure code fast, and they also say "done" when it isn't, run commands you didn't expect, and forget what failed last time. Cloud DevOps Agents adds the habits a good DevOps team has:

| Problem | What Cloud DevOps Agents does |
|---|---|
| "Looks fine" but untested | Free scanners run on every change (hadolint, checkov, actionlint, kubeconform, terraform validate, tflint, conftest, trivy, gitleaks, ansible-lint, helm lint) |
| The same AI grades its own work | A separate **qa-auditor** reviews in two steps: blind first, then it checks the engineer's claims. A false claim is a FAIL |
| Risky commands | Safety hooks block destructive actions (`terraform destroy`, `kubectl delete ns`, force-push, IAM changes) and **ask** before changes to real systems or paid calls |
| Approvals you can't trust | Agents can only *request*. **You** approve in your own terminal, bound to the exact plan file (sha256) |
| Burned tokens | Lean mode picks the smallest workflow, and a zero-token router sends easy tasks to Haiku and hard ones to Sonnet or Opus |
| Same mistakes again | A learning loop records lessons from each run. Repeated lessons become rules **you** accept |

## Quick start (2 minutes)

### Option A: Claude Code, any OS

```text
/plugin marketplace add nasir-mahmood/cloud-devops-agents
/plugin install cloud-devops-agents@cloud-devops-agents
```

### Option B: full install on macOS, Ubuntu, Debian or WSL

Adds the helper commands, free scanners and optional Kubernetes tools. On macOS it uses Homebrew (install it from [brew.sh](https://brew.sh) first); on Linux, apt and pipx. Windows: use WSL.

```bash
git clone https://github.com/nasir-mahmood/cloud-devops-agents.git
cd cloud-devops-agents && ./install.sh            # add --k8s-tools for kind/helm/conftest/trivy, --codex for Codex
```

Then open a project and run `claude`:

```text
/cloud-devops-agents:orchestrate full: Add a GitHub Actions workflow that lints the Dockerfile and builds the image on push to main. Risk: T1.
```

### Option C: claude.ai chat

Upload the release zip under **Customize → Plugins → Add → Upload plugin**. In chat, the skills work as an expert advisor. Agents and hooks run only in Claude Code and Cowork.

## How it works

```mermaid
flowchart LR
  U[You] --> O[orchestrate skill<br/>quick / light / full]
  O --> TL[tech-lead<br/>plan + risk]
  TL --> PE[platform-engineer]
  TL --> RE[release-engineer]
  TL --> SRE[sre]
  PE & RE & SRE --> C[devops-checks<br/>free scanners + policies]
  C --> QA[qa-auditor<br/>independent review]
  QA --> U
  H[safety hooks] -. guard every command .-> PE & RE & SRE
```

| Size | When | Who works |
|---|---|---|
| **quick** | Read-only questions ("why are pods crashing?") | one SRE agent |
| **light** | A small edit to 1–2 files | the main session + scanners (no extra agents, fewest tokens) |
| **full** | Bigger changes, or anything risky | plan → build → checks → independent review |

## Two editions

- **Full edition** (this repo, installed from GitHub): agents, skills, safety hooks, the `devops-*` tools, free scanners and the installer.
- **Directory edition** (`plugins/cloud-devops-agents`, for Anthropic's plugin directory): the same agents and skills, with nothing that runs on its own. Install one edition, not both.

## What's inside

- **5 agents:** tech-lead · platform-engineer · release-engineer · sre · qa-auditor
- **24 skills**
  - **AWS pack:** aws-cost-optimization · aws-iam-review · aws-eks-operations · aws-ecs-fargate · aws-serverless · aws-cloudformation-cdk · aws-networking · aws-well-architected · aws-readonly
  - **DevOps:** orchestrate · terraform-review · kubernetes-triage · helm-charts · cicd-pipelines · docker-build · gitops-delivery · ansible-playbooks · linux-admin · observability-alerting · incident-response · dependency-updates · secrets-hygiene
  - **Multi-cloud:** azure-readonly · gcp-readonly
- **Commands** (installed by `install.sh`): `devops-run` (shared run record and approvals) · `devops-checks` (scanners and policies) · `devops-learn` (learning loop) · `devops-lab` (local kind cluster) · `devops-dashboard` (read-only, localhost) · `devops-tokens` (usage report) · `devops-mcp` (MCP server for Codex)
- **Risk levels:** T1 = local file changes · T2 = changes to real systems or paid calls (you approve) · T3 = destructive (agents never run these)

### Example prompts

- `orchestrate full: find AWS cost waste in us-east-1 and eu-west-1 and give me a savings table`
- `orchestrate full: review IAM in this account for least privilege`
- `orchestrate full: plan an EKS upgrade for cluster prod to the next version`
- `orchestrate quick: why is the api deployment in namespace prod crash-looping?`
- `orchestrate light: pin every GitHub Action in .github/workflows to a commit SHA`
- `orchestrate full: write k8s/deployment.yaml with 2 replicas, non-root, limits and probes on port 3000`
- `orchestrate full: review ./infra Terraform for security and cost problems`
- `orchestrate full: write a blameless postmortem for yesterday's outage from these notes`

## What this plugin runs and sends

This section is here so you, and Anthropic's directory review, can see exactly what runs.

- **Hooks** (Python standard library, local only, no network): `command_guard.py` reads each shell command and answers allow, ask or deny. `file_guard.py` protects the run-record files. `model_router.py` picks a model for each agent. `injection_watch.py` warns about prompt-injection text. `session_start.py` prints a one-line status.
- **Data stays on your machine.** Run records, lessons and logs go to `.devops/` in your project. The plugin sends nothing to any server. `devops-tokens` reads your local Claude Code session logs to count tokens. The dashboard listens on `127.0.0.1` only.
- **Network:** only when **you** run `install.sh`. It installs packages with Homebrew (macOS) or apt and pipx (Linux), and Claude Code with its official installer. With `--k8s-tools` it downloads pinned releases from GitHub, dl.k8s.io and get.helm.sh, and checks each one against the publisher's sha256 file. Agents may run read-only cloud CLI commands (e.g. `aws ... describe`) with **your** credentials. Anything that changes a system asks first.
- **No credentials** are stored or read by the plugin. Give agents a read-only cloud profile for daily use.

## FAQ

**Will it run up my AWS bill?** No. Skills use free read-only calls (`describe`, `list`, `get`). Paid APIs such as Cost Explorer, Logs Insights and Reachability Analyzer ask you first.

**Is it free?** Yes. It uses only your Claude Pro or Max plan, or Codex. All the scanners are open source.

**Can the agents delete my infrastructure?** No. Destructive commands are blocked, and changes to real systems need your approval. The hooks are a safety net, not a sandbox, so use read-only cloud credentials for daily work.

**Does it work with AWS only?** No. AWS has the deepest pack (9 skills), with read-only investigation for Azure and GCP, plus Terraform, Kubernetes, Helm, Docker, CI/CD (GitHub Actions, GitLab CI, Jenkins, Azure DevOps), Ansible and GitOps (Argo CD, Flux).

**Does it work on a Mac?** Yes, on Intel and Apple Silicon. `./install.sh` uses Homebrew for everything, and `--k8s-tools` installs kind, kubectl, helm, conftest and trivy with brew. For `devops-lab` you need Docker Desktop or the free Colima.

**Does it work with OpenAI Codex?** Yes. `./install.sh --codex` installs the same skills and an MCP server, so both tools share one run record.

**How do I test Kubernetes manifests safely?** `./install.sh --k8s-tools`, then `devops-lab up` creates a local kind cluster. `devops-checks --cluster k8s/` server-side dry-runs your manifests on it, and never on any other cluster.

## Configure

- `config/models.json`: which models your plan has, and the model range for each agent. Force one with `[model:opus]` in a request.
- Share with your team: copy `templates/claude-settings.json` to `<repo>/.claude/settings.json`, and teammates are offered the plugin.
- Keep `CLAUDE_CODE_SUBAGENT_MODEL` unset, because it overrides the router.

## Contributing

Issues and PRs are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/coding-standards.md](docs/coding-standards.md). Run `pytest -q && ruff check .` before you push. Architecture and diagrams: [docs/architecture.md](docs/architecture.md). Release steps: [docs/publishing.md](docs/publishing.md).

## Author

Made by **Nasir Mahmood** for the AWS and DevOps community. MIT licensed.
If Cloud DevOps Agents helps you, star the repo, share it with your team, or open an issue with what you'd like next.
