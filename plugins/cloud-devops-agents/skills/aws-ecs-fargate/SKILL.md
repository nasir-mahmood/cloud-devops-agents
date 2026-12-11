---
name: aws-ecs-fargate
description: Build, deploy and debug Amazon ECS on Fargate or EC2 - task definitions, task vs execution roles, stopped-task reasons, CannotPullContainerError, health checks, deployment circuit breaker, Service Connect, ECS Exec, Fargate sizing and Spot. Use for "ECS task keeps stopping", "deploy to ECS", "review my task definition".
---
# Amazon ECS / Fargate

## Debug a failing service (read-only)

1. `aws ecs describe-services --cluster <c> --services <s> --query "services[0].[status,runningCount,desiredCount,deployments,events[:10]]"`
2. Stopped tasks: `aws ecs list-tasks --cluster <c> --service-name <s> --desired-status STOPPED`, then `aws ecs describe-tasks --cluster <c> --tasks <arns> --query "tasks[].[stoppedReason,containers[].[name,exitCode,reason]]"`
3. Logs: `aws logs filter-log-events --log-group-name <group> --start-time <ms> --limit 50`

| stoppedReason / error | Usual cause → fix |
|---|---|
| `CannotPullContainerError` | No route to ECR (private subnet without NAT or VPC endpoints ecr.api, ecr.dkr, s3), or the **execution role** lacks ECR permissions, or wrong tag |
| `ResourceInitializationError` (secrets) | The execution role can't read Secrets Manager/SSM/KMS, or no network route to them |
| `Essential container exited` | App crash: read the logs; check env, secrets, and the command |
| ELB health checks failed | Wrong port or path, the app starts slowly (raise `healthCheckGracePeriodSeconds`), the SG doesn't allow the ALB |
| OutOfMemory (exit 137) | Raise the task/container memory, or fix the leak |

## Task definition checklist

- **Execution role** (pulls images, reads secrets, writes logs) vs **task role** (what the app calls). Keep them separate, least privilege.
- Pin the image by tag+digest; `readonlyRootFilesystem: true`; non-root `user`; container `healthCheck`.
- Secrets via `secrets` (Secrets Manager/SSM), never plain `environment`.
- Logs: `awslogs` with a log group that has retention.
- Fargate: a valid CPU/memory pair; `runtimePlatform` ARM64 (Graviton) when the image supports it; Fargate Spot for interruptible work.

## Deploy safely

- `deploymentCircuitBreaker: {enable: true, rollback: true}`, `minimumHealthyPercent` 100 / `maximumPercent` 200 for zero downtime.
- Changing a service (`aws ecs update-service`) is T2 (approval). Rollback = the previous task definition revision.
- ECS Exec (`aws ecs execute-command`) for live debugging: it's interactive, so ask first.
