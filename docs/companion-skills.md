# Companion skills (optional, vetted sources)

Our agents already use these when installed (like `aws-core`). Install only what you use: every installed
skill adds its description to each session's context.

| Need | Source | Why |
|---|---|---|
| AWS depth | `aws-core` (Agent Toolkit for AWS) | official; our infra/sre agents reference it |
| Terraform depth | `hashicorp/agent-skills` | official HashiCorp: style guide, `terraform test`, import, module refactor, policy, Packer |
| GCP | Google Cloud Skills (official) | Cloud Run, GKE, BigQuery, Cloud SQL, Well-Architected |
| Azure | `azure-skills` (official) | Azure scenarios + MCP configuration |
| Terraform review ideas | `antonbabenko/terraform-skill` | failure modes (identity churn, blast radius, secrets, drift, state); our `terraform-review` covers these in its own words |

Before installing anything: check the GitHub repo, its license, recent activity, and read the `SKILL.md` and any
scripts or hooks. Try it in `~/devops-lab` first. Avoid large unvetted collections and offensive-security packs.
See also `docs/mcp-security-checklist.md`.
