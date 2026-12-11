---
name: aws-well-architected
description: Run an AWS Well-Architected review of a repo, design or account across the six pillars (operational excellence, security, reliability, performance efficiency, cost optimization, sustainability), read-only, and produce a scored report with high-risk issues and fixes. Use for "Well-Architected review", "is this architecture production-ready", "architecture review".
---
# AWS Well-Architected review

Gather evidence first (IaC in the repo, diagrams, and read-only `describe-*`/`list-*` calls); don't judge from names alone.
For deep checks, call on the other skills: `aws-iam-review`, `aws-cost-optimization`, `aws-networking`, `aws-eks-operations`, `terraform-review`.

## Questions per pillar (look for evidence)

| Pillar | Look for |
|---|---|
| Operational excellence | IaC for everything; CI/CD with review; runbooks; alarms that page; dashboards; postmortems |
| Security | Least-privilege IAM, no long-lived keys, MFA; encryption at rest and in transit (KMS, TLS); private subnets; CloudTrail on all regions; GuardDuty / Security Hub; secrets in Secrets Manager |
| Reliability | Multi-AZ for stateful services; health checks and auto scaling; backups **with tested restores**; timeouts, retries with backoff, idempotency; quotas checked; DR targets (RTO/RPO) written down |
| Performance efficiency | Right instance and storage types; caching (CloudFront, ElastiCache); load tests; Graviton where possible |
| Cost optimization | Tags and budgets; rightsizing; Savings Plans/RIs for steady load; lifecycle policies; no idle resources |
| Sustainability | Managed and serverless services; scale to zero in non-prod; efficient regions and instance types; data lifecycle |

## Report format

1. A summary: overall risk and the top 5 actions.
2. For each pillar: score 1–5, **High-risk issues (HRI)** and **Medium-risk issues (MRI)**, each with evidence (file:line or a command and its output), the fix, effort (S/M/L) and owner role.
3. A roadmap: quick wins (this week), next 30 days, next quarter.

Optionally, the user can record it in the AWS Well-Architected Tool (free). Creating a workload there is a change, so ask first.
