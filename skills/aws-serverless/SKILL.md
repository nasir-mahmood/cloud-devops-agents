---
name: aws-serverless
description: Build and debug AWS serverless apps - Lambda (timeouts, memory, cold starts, concurrency, throttling, errors), SQS/SNS/EventBridge triggers, API Gateway, DLQs and retries, Powertools, SAM/CDK/Terraform - read-only investigation first. Use for "Lambda is timing out", "messages stuck in SQS", "API Gateway 5xx", "design a serverless API".
---
# AWS serverless (Lambda, API Gateway, SQS, EventBridge)

## Debug (read-only)

- Config: `aws lambda get-function-configuration --function-name <f> --query "[Runtime,MemorySize,Timeout,Architectures,ReservedConcurrentExecutions,DeadLetterConfig,LastUpdateStatus]"`
- Errors: `aws logs filter-log-events --log-group-name /aws/lambda/<f> --filter-pattern "?ERROR ?Task timed out ?Exception" --limit 50`
- Metrics (Errors, Throttles, Duration, ConcurrentExecutions, IteratorAge): `aws cloudwatch get-metric-statistics --namespace AWS/Lambda --metric-name <m> --dimensions Name=FunctionName,Value=<f> --start-time <t> --end-time <t> --period 300 --statistics Sum Maximum`
- Triggers: `aws lambda list-event-source-mappings --function-name <f>`; queue depth: `aws sqs get-queue-attributes --queue-url <q> --attribute-names All`

| Symptom | Check / fix |
|---|---|
| `Task timed out` | Slow downstream call (add client timeouts), too little memory (memory also sets CPU), cold start; raise the timeout only with a reason |
| Throttles | Account or reserved concurrency limits, bursts; use SQS buffering or more reserved concurrency |
| Messages retried or duplicated | SQS visibility timeout too short (AWS recommends at least 6× the function timeout); use `ReportBatchItemFailures`; make handlers idempotent |
| Messages lost | No DLQ or redrive policy; add a DLQ on the queue, or on-failure destinations for async invokes |
| API Gateway 502/504 | A Lambda error or a bad response format (502); the integration timeout (504) |
| Slow cold starts | Smaller package, lazy imports, arm64, SnapStart (supported runtimes) or provisioned concurrency for latency-critical paths |

## Build well

- IaC (SAM, CDK or Terraform). One function per responsibility, least-privilege role per function.
- Powertools for AWS Lambda: structured logs, metrics, tracing, idempotency, batch processing.
- Config and secrets in SSM/Secrets Manager (cached), not hard-coded. Set log retention on `/aws/lambda/*`.
- Pin the runtime to a supported version; check for deprecated runtimes in `list-functions`.
- Changing functions, aliases or event source mappings is T2 (approval). Rollback = shift the alias back to the previous version.
