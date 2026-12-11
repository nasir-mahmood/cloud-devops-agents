# Cloud DevOps Agents: AWS DevOps & cloud engineer team for Claude Code

AWS DevOps and cloud engineer agents for Claude Code: Tech Lead, Platform, Release and SRE agents plus an independent QA/DevSecOps reviewer, with 24 skills for AWS (EKS, ECS, Lambda, IAM, cost/FinOps, CloudFormation/CDK, networking, Well-Architected), Terraform, Kubernetes, Helm, Docker and CI/CD. Work is checked with the scanners you have installed and reviewed before it is called done; changes to real systems wait for your approval. No extra services or sign-ups needed.

This is the **directory edition**: 5 agents (tech-lead, platform-engineer, release-engineer, sre, qa-auditor) and
24 skills, with nothing that runs on your machine by itself. The skills cover AWS (EKS, ECS/Fargate, Lambda, IAM,
cost/FinOps, CloudFormation/CDK, networking, Well-Architected), Terraform, Kubernetes, Helm, Docker, CI/CD,
GitOps, Ansible, incident response and secrets hygiene.

Start with `/cloud-devops-agents:orchestrate quick|light|full: <your request>`.

## Full edition

The [full edition](https://github.com/nasir-mahmood/cloud-devops-agents) adds the safety hooks (command guard, file guard, prompt-injection watch, model router),
the `devops-run` run record with human-only approvals, `devops-checks` with free scanners and policy checks, the
learning loop, a local practice cluster and an installer for macOS and Linux. Install one edition, not both.

## What this edition runs and sends

Nothing by itself: it has no hooks, scripts or servers. Agents use the tools Claude Code gives them, with your
permission settings, and may call your own cloud CLIs (AWS, Azure, GCP) with your credentials when a task needs it.
No data is sent anywhere by the plugin.

License: MIT.
