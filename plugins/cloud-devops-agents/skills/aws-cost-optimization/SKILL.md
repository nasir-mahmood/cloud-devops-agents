---
name: aws-cost-optimization
description: Find and cut AWS waste (FinOps) read-only and for free - idle EC2/EBS/EIP/load balancers, old snapshots, gp2 volumes, NAT Gateway and data transfer, log retention, rightsizing and Savings Plans hints - with a ranked savings report. Use for "reduce my AWS bill", "find unused resources", "cost review".
---
# AWS cost optimization (FinOps, read-only)

Start with `aws-readonly` (identity, region). Check **every enabled region**: waste hides in regions nobody looks at.

## 1. Free sources first

| Source | Command (free) |
|---|---|
| Cost Optimization Hub (if enabled) | `aws cost-optimization-hub list-recommendations --max-results 50` |
| Compute Optimizer (if opted in) | `aws compute-optimizer get-ec2-instance-recommendations`, `get-ebs-volume-recommendations`, `get-lambda-function-recommendations` |
| Budgets | `aws budgets describe-budgets --account-id <id>` |

Cost Explorer (`aws ce ...`) costs $0.01 per request, so ask the user before using it. Prefer the Billing console, or ask the user for a cost export.

## 2. Waste checks (describe calls, free)

- **Unattached EBS volumes:** `aws ec2 describe-volumes --filters Name=status,Values=available --query "Volumes[].[VolumeId,Size,VolumeType,CreateTime]"`
- **gp2 → gp3:** `--filters Name=volume-type,Values=gp2`. gp3 is cheaper per GB, with baseline IOPS and throughput included.
- **Old snapshots and AMIs:** `describe-snapshots --owner-ids self` (look for the oldest, and snapshots of deleted volumes); `describe-images --owners self`
- **Public IPv4 and idle Elastic IPs:** `describe-addresses` (no `AssociationId` = idle). Every public IPv4 address is billed hourly.
- **Stopped instances that still pay for EBS:** `describe-instances --filters Name=instance-state-name,Values=stopped`
- **Idle load balancers:** `elbv2 describe-load-balancers` + `describe-target-health` (no healthy targets), or low `RequestCount` in CloudWatch.
- **NAT Gateway:** `describe-nat-gateways`. Data processing is charged per GB, so use **gateway endpoints for S3 and DynamoDB (free)** and check cross-AZ traffic.
- **CloudWatch Logs with no retention:** `logs describe-log-groups --query "logGroups[?!retentionInDays].[logGroupName,storedBytes]"`
- **Old instance generations and x86:** `t2/m4/c4/r4` → current generation; Graviton (`*g` types) often costs less for the same work.
- **RDS:** `rds describe-db-instances`. Check Multi-AZ on non-prod, over-provisioned storage or IOPS, old snapshots, and whether non-prod could be stopped at night.
- **S3:** buckets without lifecycle rules (`s3api get-bucket-lifecycle-configuration`), incomplete multipart uploads, Intelligent-Tiering candidates.

## 3. Report

A table sorted by estimated monthly savings: resource · region · finding · estimate (state the assumptions) · fix · risk · rollback.
Mark each fix T1 (code or IaC change) or T2 (changes the account: needs approval). Never delete or stop anything yourself. Deletions are T3, for the user.

## 4. Prevent it coming back

Tags (`owner`, `env`, `cost-center`) enforced in IaC, AWS Budgets alerts, lifecycle and retention rules in Terraform, and scheduled stop/start for non-prod.
