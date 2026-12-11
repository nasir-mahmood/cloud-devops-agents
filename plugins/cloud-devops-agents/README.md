# Cloud DevOps Agents: AWS DevOps & cloud engineer team for Claude Code

AWS DevOps and cloud engineer agents for Claude Code: Tech Lead, Platform, Release and SRE agents plus an independent QA/DevSecOps reviewer, with 24 skills for AWS (EKS, ECS, Lambda, IAM, cost/FinOps, CloudFormation/CDK, networking, Well-Architected), Terraform, Kubernetes, Helm, Docker and CI/CD. This edition is instructions only: it enforces nothing. Read-only rules and approval steps are guidance to the agents, which can run shell commands; Claude Code's permission settings decide what actually runs. Enforced guards are in the full edition on GitHub.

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
