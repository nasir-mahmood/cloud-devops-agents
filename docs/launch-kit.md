# Launch kit: getting Cloud DevOps Agents found

Everything you need to help other DevOps engineers find the repo and star it. Copy and paste.

## 1. GitHub repository settings (biggest SEO effect)

**Repository name:** `cloud-devops-agents` (the plugin name; "cloud", "devops" and "agents" are the words people search)

**About → Description** (GitHub search reads this; keep the keywords):

```text
AWS DevOps & cloud engineer agents for Claude Code and Codex: Tech Lead, Platform, Release, SRE + independent QA reviewer. 24 skills: EKS, ECS, Lambda, IAM, FinOps, CloudFormation/CDK, Terraform, Kubernetes, Helm, CI/CD. Free scanners, human approvals.
```

**About → Website:** the link to your latest release, or a GitHub Pages site later.

**About → Topics** (GitHub allows up to 20; these are the ones people search):

```text
aws devops claude-code claude-code-plugin claude-skills ai-agents terraform kubernetes eks finops devsecops sre cloudformation aws-cdk helm github-actions ci-cd infrastructure-as-code platform-engineering mcp
```

**Settings → General → Social preview:** upload a 1280×640 image. A simple dark card works: "Cloud DevOps Agents: an AWS DevOps team for Claude Code" with the five role names and "EKS · ECS · Lambda · IAM · FinOps · Terraform · Kubernetes".

**Also turn on:** Releases (push a `v*` tag), Discussions (Q&A), Issues, and **Settings → Code security → Dependabot alerts**. Pin the repo on your GitHub profile.

## 2. A demo in the README (people star what they can see)

Record a 30–60 second terminal demo for free with [vhs](https://github.com/charmbracelet/vhs) or [asciinema](https://asciinema.org):
install → `orchestrate full: …` → checks → review PASS → `devops-run show`.
Save it as `docs/demo.gif` (under 5 MB) and add `![demo](docs/demo.gif)` below the badges.

## 3. Where to list it (free)

| Where | How |
|---|---|
| Anthropic plugin directory | claude.ai/directory/manage → Submit new → Plugin bundle (see `docs/publishing.md`) |
| hesreallyhim/awesome-claude-code | follow its CONTRIBUTING (usually an issue form) |
| ComposioHQ/awesome-claude-plugins | pull request adding one line under DevOps |
| jqueryscript/awesome-claude-code | pull request |
| claudemarketplaces.com, claudepluginhub.com | their "Submit" pages; they index GitHub marketplaces |
| awesome-devops / awesome-sre lists | PR under "AI tools", where the list accepts them |

Use one consistent line everywhere:

```text
Cloud DevOps Agents: AWS DevOps & cloud engineer agents for Claude Code: an independent QA reviewer, 24 skills (EKS, ECS, Lambda, IAM, FinOps, Terraform, Kubernetes, CI/CD), free scanners, human-only approvals.
```

## 4. Posts (one per channel, a few days apart)

### LinkedIn / X

```text
I built Cloud DevOps Agents, a free, open-source plugin that turns Claude Code into a small DevOps team:
Tech Lead → Platform/Release/SRE engineers → an independent QA reviewer that re-checks the work.

✅ Free scanners and policy checks on every change (checkov, hadolint, conftest, trivy…)
✅ Destructive commands blocked; real-system changes need MY approval
✅ AWS pack: cost/FinOps, IAM least privilege, EKS upgrades, ECS, Lambda, CloudFormation/CDK, networking, Well-Architected
✅ Terraform, Kubernetes, Helm, GitHub Actions, Ansible
✅ No API keys or paid services, just a Claude subscription

Repo: https://github.com/nasir-mahmood/cloud-devops-agents. Stars and feedback welcome 🙏
#DevOps #AWS #Kubernetes #Terraform #ClaudeCode #AI #DevSecOps
```

**Reddit (r/devops, r/aws, r/kubernetes, r/ClaudeAI).** Read each subreddit's self-promotion rules first, and lead with the problem:

```text
Title: I made AI agents review each other's infra changes before I approve them (open source, Claude Code)

AI tools write Terraform/K8s fast but say "done" when it isn't. I built a Claude Code plugin where a separate
QA agent re-runs free scanners (checkov, conftest, kubeconform, trivy) and checks the engineer agent's claims.
Destructive commands are blocked by hooks, and anything touching a real system waits for my approval.
Free (MIT), no API keys. Looking for feedback from people running real infra: <repo link>
```

**dev.to / Medium / Hashnode article**, titled "How I gave Claude Code a DevOps team with guardrails". Outline: the problem → the five roles → a real run (screenshots) → safety design (hooks, approvals bound to sha256) → what the learning loop does → how to install. Link the repo at the top and the bottom.

## 5. Keep it alive (GitHub ranks active repos)

- A small release every few weeks (`scripts/check_version.py --set X.Y.Z`, CHANGELOG, tag).
- Label easy issues `good first issue` to invite contributors.
- Answer issues within a few days, and thank people who star or contribute.
