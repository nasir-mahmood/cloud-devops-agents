---
name: observability-alerting
description: Monitoring, logging and alerting as code - CloudWatch alarms/dashboards, Prometheus rules, Grafana dashboards, SLOs. Use to add alerts, find gaps, or read metrics during an incident.
---
# Observability

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## What good looks like

- **Golden signals** per service: latency, traffic, errors, saturation (RED for services, USE for resources).
- **SLO first:** e.g. 99.9% of requests < 500 ms over 30 days; alert on error-budget burn rate, not on every spike.
- Alerts must be actionable: every alert links to a runbook (`.devops/runbooks/<alert>.md`).
- Everything as code (Terraform `aws_cloudwatch_metric_alarm`, Prometheus `PrometheusRule`, Grafana JSON in git).

## Templates

- CloudWatch: ALB 5xx rate > 1% for 5 min; Lambda `Errors` > 0 and `Throttles` > 0; RDS `CPUUtilization` > 80% 15 min, `FreeStorageSpace` < 10%; SQS `ApproximateAgeOfOldestMessage` above threshold.
- Prometheus: `rate(http_requests_total{code=~"5.."}[5m]) / rate(http_requests_total[5m]) > 0.01`; pod restarts `increase(kube_pod_container_status_restarts_total[15m]) > 3`; node disk `node_filesystem_avail_bytes / node_filesystem_size_bytes < 0.1`.

## Read metrics (free, read-only)

- `aws cloudwatch get-metric-statistics` / `get-metric-data` (first 1M API requests/month free; keep windows small).
- `aws cloudwatch describe-alarms --state-value ALARM`
- Avoid `aws logs start-query` (Logs Insights is billed per GB) — use `filter-log-events`.

## Cost notes

CloudWatch: custom metrics, extra alarms and dashboards beyond the free tier are billed — list them for the user before adding.
Validate Prometheus rules with `promtool check rules <file>` if installed.
