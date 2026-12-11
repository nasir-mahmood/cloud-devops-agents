# Architecture

> Keep this file in sync with the code. `tests/test_structure.py` (run in CI) fails if an agent, skill or hook
> exists in the plugin but is missing here, or if the skill count below is wrong.
> Diagrams are Mermaid: GitHub renders them; edit the text to update them.

## 1. Layers

```mermaid
flowchart TB
    U["You in Claude Code<br/><small>Pro subscription only</small>"]
    CX["You in OpenAI Codex<br/><small>skills in ~/.agents/skills</small>"]
    MCP["MCP server (stdio)<br/><small>devops-mcp: 14 tools, no approve tool</small>"]
    DB["Dashboard (read-only)<br/><small>devops-dashboard, 127.0.0.1</small>"]
    O["Orchestrate skill<br/><small>main session, quick path</small>"]

    subgraph H["Hooks: run on every action, zero tokens"]
        direction LR
        H1["Session start<br/><small>session_start.py: loads models</small>"]
        H2["Model router<br/><small>model_router.py: haiku / sonnet / opus</small>"]
        H3["Safety guard<br/><small>command_guard.py: ask or block</small>"]
        H4["Injection watch<br/><small>injection_watch.py: flags bad input</small>"]
        H5["File guard<br/><small>file_guard.py: run record via CLI only</small>"]
    end

    subgraph A["Agents"]
        direction LR
        A1["Tech lead<br/><small>tech-lead</small>"]
        A2["Platform<br/><small>platform-engineer</small>"]
        A3["CI/CD<br/><small>release-engineer</small>"]
        A4["SRE<br/><small>sre</small>"]
        A5["QA auditor<br/><small>qa-auditor</small>"]
    end

    S["Skills library (24)<br/><small>loaded only when needed</small>"]
    R[("Run record<br/><small>.devops/runs: run.json, context.md,<br/>handoff, checks, review, timeline</small>")]
    C["Zero-token tools<br/><small>devops-run · devops-checks · devops-tokens</small>"]

    subgraph X["Your systems"]
        direction LR
        X1["Git and GitHub"]
        X2["Cloud CLIs<br/><small>AWS, Azure, GCP</small>"]
        X3["Kubernetes<br/><small>kubectl, Helm, Argo</small>"]
        X4["Linux servers"]
    end

    U --> O --> H --> A
    A --> S
    O <--> R
    A <--> R
    A --> C
    CX --> MCP --> R
    MCP --> C
    DB -.->|reads| R
    A -->|"every command passes the guard"| X

    classDef purple fill:#EEEDFE,stroke:#534AB7,color:#3C3489
    classDef teal fill:#E1F5EE,stroke:#0F6E56,color:#085041
    classDef gray fill:#F1EFE8,stroke:#5F5E5A,color:#444441
    class O,S,R,C purple
    class A1,A2,A3,A4,A5 teal
    class U,CX,X1,X2,X3,X4,H1,H2,H3,H4,H5 gray
    class MCP,DB purple
```

## 2. Request flow (lean mode: quick / light / full)

```mermaid
flowchart LR
    R["Request"] --> Q{"Size?"}
    Q -->|"quick: read-only"| OPS["sre on Haiku"] --> RP
    Q -->|"light: 1-2 files, checkable"| L["Main session edits<br/><small>with the skill</small>"] --> LC["devops-checks"]
    LC -->|"FAIL, max 2"| L
    LC -->|PASS| RP
    Q -->|"full: 3+ tasks, T2, unknown"| P["Plan<br/><small>tech-lead</small>"] --> E["Execute<br/><small>platform-engineer / release-engineer / sre</small>"]
    E <-->|"T2: real change, paid"| AP["Your approval"]
    E -->|handoff| CK["devops-checks"] --> VA["Review step A<br/><small>blind: criteria, diff, checks</small>"]
    VA --> VB["Review step B<br/><small>verify executor claims</small>"]
    VB -->|"FAIL: review.json + previous handoff, max 2"| E
    VB -->|PASS| RP["Report<br/><small>with evidence</small>"]

    classDef teal fill:#E1F5EE,stroke:#0F6E56,color:#085041
    classDef coral fill:#FAECE7,stroke:#993C1D,color:#712B13
    classDef amber fill:#FAEEDA,stroke:#854F0B,color:#633806
    classDef purple fill:#EEEDFE,stroke:#534AB7,color:#3C3489
    class P,E,OPS,L teal
    class VA,VB coral
    class AP amber
    class LC,CK purple
```

## 2b. Run record (shared memory, A2A-shaped)

```mermaid
flowchart TB
    subgraph RUN[".devops/runs/run-id/"]
        RJ["run.json<br/><small>id, status, tasks[state, stage, attempt, verdict]</small>"]
        CTX["context.md<br/><small>goal, scope, answers, criteria</small>"]
        TL["timeline.jsonl<br/><small>who did what, when</small>"]
        subgraph T["tasks/n/"]
            HO["handoff.json<br/><small>files, commands+exit, decisions,<br/>assumptions, untested</small>"]
            CJ["checks.json"]
            RV["review.json<br/><small>verdict, findings, claim checks</small>"]
        end
    end
    LEAD["Orchestrator / tech-lead"] -->|"devops-run show"| RJ
    EX["Executors"] -->|"read"| CTX
    EX -->|"devops-run handoff"| HO
    QA["qa-auditor"] -->|"step A"| CTX
    QA -->|"step A"| CJ
    QA -->|"step B"| HO
    QA -->|"devops-run review"| RV
    EX -->|"on retry"| RV
```

`run.json` follows the A2A Task shape (id, contextId, status, artifacts, history). Phase 5 MCP tools and the Phase 6 LangGraph state reuse it unchanged.

## 3. Components

### Agents (`agents/`)

| Agent | Role | Model (router default → range) | effort | maxTurns | Writes |
|---|---|---|---|---|---|
| `tech-lead` | DevOps Tech Lead | haiku → haiku..sonnet | low | 6 | run plan only |
| `platform-engineer` | Senior Cloud & Platform Engineer | sonnet → haiku..opus | medium | 15 | repo files |
| `release-engineer` | Release & CI/CD Engineer | sonnet → haiku..opus | medium | 15 | repo files |
| `sre` | Site Reliability Engineer | haiku → haiku..sonnet | low | 12 | runbooks only |
| `qa-auditor` | QA & DevSecOps Auditor | sonnet → sonnet..opus | medium | 10 | no |

All agents set `omitClaudeMd: true`: they get what they need from the run's `context.md`.

### Skills (`skills/`) — 24

| Skill | Used by |
|---|---|
| `orchestrate` | main session (entry point) |
| `terraform-review` | platform-engineer, qa-auditor |
| `kubernetes-triage` | platform-engineer, sre |
| `cicd-pipelines` | release-engineer |
| `docker-build` | platform-engineer, release-engineer |
| `linux-admin` | sre, platform-engineer |
| `observability-alerting` | sre, platform-engineer |
| `gitops-delivery` | platform-engineer, sre, release-engineer |
| `secrets-hygiene` | qa-auditor, release-engineer |
| `aws-readonly` | sre, platform-engineer |
| `azure-readonly` | sre, platform-engineer |
| `gcp-readonly` | sre, platform-engineer |
| `helm-charts` | platform-engineer, release-engineer |
| `ansible-playbooks` | platform-engineer |
| `incident-response` | sre |
| `dependency-updates` | platform-engineer, release-engineer |
| `aws-cost-optimization` | platform-engineer |
| `aws-iam-review` | platform-engineer, qa-auditor |
| `aws-eks-operations` | platform-engineer, sre |
| `aws-ecs-fargate` | platform-engineer, sre |
| `aws-serverless` | platform-engineer, sre |
| `aws-cloudformation-cdk` | platform-engineer |
| `aws-well-architected` | platform-engineer, qa-auditor |
| `aws-networking` | platform-engineer, sre |

### Hooks (`hooks/`)

| Hook | Event | Script | Purpose |
|---|---|---|---|
| Session start | SessionStart | `session_start.py` | load `config/models.json`, warn about overriding env vars |
| Model router | PreToolUse (Agent) | `model_router.py` | set each subagent call's model by rules |
| Safety guard | PreToolUse (Bash) | `command_guard.py` | shell-aware parse (quotes, new lines, heredocs, `$(...)`, wrappers); ask for changes/paid calls, block destructive and credential exfiltration |
| File guard | PreToolUse (Write, Edit, MultiEdit, NotebookEdit) | `file_guard.py` | run.json, handoff/checks/review/approval JSON and the timeline change only through `devops-run`; context.md stays editable |
| Injection watch | PostToolUse (Read, Bash, Grep, Web, MCP) | `injection_watch.py` | warn when tool output tries to instruct the AI (strong signals; code patterns alone don't trigger) |

### Scripts (`scripts/`, installed as commands)

| Command | Script | Purpose |
|---|---|---|
| `devops-run` | `devops_run.py` | shared run record: start, task, status, handoff, checks, review, review-pack, show |
| `devops-checks` | `run_checks.py` | zero-token scanners on changed files (hadolint, checkov, tflint, actionlint, kubeconform, secrets) |
| `devops-tokens` | `token_report.py` | tokens per model and agent from local transcripts |
| `devops-mcp` | `devops_mcp_server.py` | MCP server (stdio, zero dependencies) for Codex or any MCP client; wraps devops-run, devops-checks and the guard |
| `devops-dashboard` | `devops_dashboard.py` | read-only local dashboard (127.0.0.1): runs, tasks, evidence, approvals to copy, logs |
| `devops-learn` | `devops_learn.py` | learning loop: harvest lessons from runs, stats, proposals; accept/reject human-only |
| `devops-lab` | `devops_lab.py` | local kind practice cluster (up/status/down) for server-side dry-runs |
| — | `build_codex.py` | builds the Codex package (skills with `devops-` prefix, roles, AGENTS.md) from the same sources |
| — | `check_models.py` | which models really answered |

### Local state (in each project, git-ignored)

| Path | Written by |
|---|---|
| `.devops/router.log` | model router |
| `.devops/security.log` | injection watch |
| `.devops/runs/<run-id>/` | `devops-run` (run record, see 2b) |
| `.devops/runbooks/*.md` | sre agent |

### Risk tiers (enforced by `command_guard.py`, not by prompts)

| Tier | Examples | Behaviour |
|---|---|---|
| T0 read-only | `kubectl get`, `aws … describe`, `terraform plan` | allowed |
| T1 local edit | edit files, run tests/linters | allowed |
| T2 real change / paid | `terraform apply`, `kubectl apply`, `git push`, Cost Explorer | you approve |
| T3 destructive | `terraform destroy`, force-push, IAM changes, deleting clusters/DBs, credential uploads | blocked |

## 3b. Approvals (human-only)

| Step | Who | How |
|---|---|---|
| Request | agent | `devops-run request-approval N --reason … --artifact tfplan` (MCP: `devops_request_approval`); stores the artifact's sha256 |
| Review | you | `devops-dashboard` or `devops-run pending` |
| Approve / deny | **you, in your own terminal** | `devops-run approve N` / `deny N` (blocked for agents by `command_guard.py`; JSON edits blocked by `file_guard.py`; no MCP tool) |
| Use | agent | `devops-run approved N --artifact tfplan` exits 0 only if approved **and** the file is unchanged; the safety hook still asks before the real command |

Limit: Codex has no plugin hooks; there the protection is that MCP offers no approve tool and the Codex rules (AGENTS.md) forbid it. Use Codex's own sandbox/approval mode too.

## 4. Planned (see ROADMAP.md)

Phase 5 (MCP server + Codex) and Phase 7 (dashboard) are done. Phase 6: an optional LangGraph engine for unattended runs, using `run.json` as its state. When it lands, add it to the diagrams above.

## Learning loop (Phase 11)

```mermaid
flowchart LR
  R[run record .devops/runs] -->|devops-learn harvest| L[lessons.json<br/>data, deduped, expires 90d]
  O[orchestrator facts] -->|devops-learn add| L
  L -->|seen 3+ times| P[proposals]
  P -->|human: devops-learn accept| B[playbook.md]
  B --> T[tech-lead reads devops-learn list before planning]
  L --> T
```

Lessons never weaken safety: injection patterns and "skip scan / bypass review / lower risk" text are rejected; accept/reject/forget are human-only.

## Verification layers (Phase 9)

| Layer | Tool (free) | Runs when |
|---|---|---|
| Lint / schema | hadolint, actionlint, kubeconform, terraform validate, tflint, ansible-lint, helm lint, cfn-lint | always (if installed) |
| Misconfiguration | checkov, trivy config | always (if installed) |
| Policy | conftest + `policies/kubernetes/*.rego` (non-root, limits, pinned images, no privileged) | k8s manifests, rendered Helm charts |
| Secrets | gitleaks + built-in patterns | every file |
| Server dry-run | `kubectl apply --dry-run=server` | `devops-checks --cluster` and the current context is `kind-*` (local lab only) |
| Image vulnerabilities | trivy image | `devops-checks --image <name>` |
