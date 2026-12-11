---
name: aws-readonly
description: Inspect an AWS account read-only and for free - identity, resources, config, recent errors. Use before any AWS change or for AWS troubleshooting. For deep service guidance use the aws-core skills.
---
# AWS read-only checks (free)

1. Who am I: `aws sts get-caller-identity` — confirm account and that the role is read-only.
2. Region: `aws configure get region` (or pass `--region`).
3. Use only `describe-*`, `list-*`, `get-*` calls, with `--output table` or `--query` to keep output short. Examples:
   - `aws ec2 describe-instances --query "Reservations[].Instances[].[InstanceId,State.Name,InstanceType]"`
   - `aws ecs describe-services --cluster <c> --services <s>`
   - `aws lambda get-function-configuration --function-name <f>`
   - `aws logs filter-log-events --log-group-name <g> --start-time <ms> --limit 50` (free API; avoid `start-query` = Logs Insights, billed per GB)
   - `aws cloudtrail lookup-events --max-results 20`
4. Do NOT use: Cost Explorer (`aws ce`, $0.01/request), Logs Insights (`aws logs start-query`), AWS DevOps/Security Agent, or any create/modify/delete call. The safety hook will stop these for approval.

Recommended setup: an AWS profile/role with the `ReadOnlyAccess` managed policy for daily use.
