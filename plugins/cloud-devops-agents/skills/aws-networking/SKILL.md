---
name: aws-networking
description: Design and troubleshoot AWS networking read-only - VPC, subnets, route tables, Internet/NAT gateways, security groups vs NACLs, VPC endpoints, peering/Transit Gateway, DNS - and answer "why can't A reach B" step by step. Use for "connection timeout to RDS", "private subnet has no internet", "design a VPC", "VPC endpoints".
---
# AWS networking

## "Why can't A reach B?" (walk the path, read-only)

1. **Name resolution:** does the name resolve to the expected IP from A? (private hosted zones need the VPC associated; check `enableDnsSupport`/`enableDnsHostnames`)
2. **Route from A's subnet:** `aws ec2 describe-route-tables --filters Name=association.subnet-id,Values=<subnet>`. Is there a route to B (local, igw-, nat-, tgw-, pcx-, vpce-)?
3. **Security groups:** A's outbound and B's **inbound** (port, protocol, source SG or CIDR): `describe-security-groups --group-ids <sg>`. SGs are stateful.
4. **NACLs** on both subnets: `describe-network-acls`. They are **stateless**, so the return traffic needs the ephemeral ports (1024–65535) allowed.
5. **The other side:** B is listening, its OS firewall, its health. For peering or TGW, the routes **on both sides** and no overlapping CIDRs.
6. **Evidence:** VPC Flow Logs, if enabled (REJECT records show the SG or NACL drop).

Reachability Analyzer answers this automatically but is billed per analysis, so ask first.

## Common problems

| Symptom | Usual cause |
|---|---|
| Private instance has no internet | No `0.0.0.0/0 → nat-` route, or the NAT itself sits in a private subnet without an IGW route |
| Timeout to RDS | RDS SG doesn't allow the app SG on 5432/3306; different VPC with no peering or route; DB not publicly accessible (good) |
| Lambda in a VPC can't reach AWS APIs | No NAT and no VPC endpoints for those services |
| ECR/S3 pulls costly or failing in private subnets | Add a **gateway endpoint for S3** (free) and interface endpoints for ecr.api/ecr.dkr |

## Design defaults

- At least 3 AZs; public subnets only for load balancers and NAT; apps and data in private subnets; leave CIDR room for growth (EKS uses many IPs).
- Gateway endpoints for S3 and DynamoDB (free); interface endpoints for heavily used services (they cost per hour, so weigh that against NAT data charges).
- Security groups reference other security groups, not wide CIDRs; no `0.0.0.0/0` on admin ports. Use SSM Session Manager instead of SSH bastions.
- IaC for all of it (`terraform-review`). Any network change is T2 (approval), because a wrong route can cut off production.
