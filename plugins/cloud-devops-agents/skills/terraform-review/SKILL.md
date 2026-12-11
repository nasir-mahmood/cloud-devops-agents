---
name: terraform-review
description: Review, fix, test, refactor or import Terraform/OpenTofu safely - format, validate, lint, security scan, failure-mode review, terraform test, moved/import blocks, plan without applying. Use for any Terraform change or review.
---
# Terraform review

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## 1. Checks (give the user these commands to run)

1. `terraform fmt -check -recursive`
2. `terraform init -backend=false -input=false` then `terraform validate`
3. `tflint --recursive` · `checkov -d . --quiet --compact`
4. Tests if present: `terraform test` (`*.tftest.hcl`, use `command = plan` runs and mocks so no real resources are created)
5. Plan only with read-only credentials: `terraform plan -input=false -lock=false -detailed-exitcode -out=tfplan` (0 = no changes, 2 = changes, 1 = error); summarise with `terraform show -no-color tfplan | grep -E "will be (created|destroyed|updated|replaced)"`.

## 2. Failure-mode review (what scanners miss)

| Risk | Look for | Fix |
|---|---|---|
| Identity churn | `count` on lists that can reorder; renamed resources/modules; changed `for_each` keys | `for_each` with stable keys; `moved {}` blocks for renames |
| Blast radius | one state for many environments/teams; prod and dev in one root module | split state per env/component; `prevent_destroy` on stateful resources |
| Secrets in state | `default` values for secrets, secrets in outputs, plain `random_password` outputs | `sensitive = true`, ephemeral values / write-only args where the provider supports them, secrets from a secret manager |
| Drift / CI mismatch | CI and laptops on different Terraform/provider versions, no lock file | `required_version`, pinned providers, commit `.terraform.lock.hcl`, same version in CI |
| State corruption | local state, no locking, manual `state` edits | remote backend with locking; `state` commands only with approval |
| Replace on apply | plan shows `-/+` on databases, clusters, volumes | stop and tell the user before anything else |
| Cost | NAT gateways, RDS, EKS, EC2, load balancers, provisioned IOPS | list them with a rough monthly note |

Also: hardcoded credentials, `0.0.0.0/0` ingress (except public 80/443), public buckets, `"*"` IAM, missing encryption, unpinned module sources.

## 3. Refactor and import (no state surgery)

- Rename/move resources or split into modules with `moved { from = … to = … }` blocks, then confirm `terraform plan` shows **no** destroy/create for them.
- Bring existing resources under code with `import { to = … id = … }` blocks (Terraform ≥ 1.5); generate a starting config with `terraform plan -generate-config-out=generated.tf`, then clean it up. The plan must show "import", not "create".
- Prefer these blocks over `terraform import` / `state mv` commands: they are reviewable in a PR.

## 4. Never

Run `apply`, `destroy`, `import` (CLI), `state rm/mv/push` yourself: ask the user and let them run it; never run `destroy`. Real changes go through an approved plan file.
