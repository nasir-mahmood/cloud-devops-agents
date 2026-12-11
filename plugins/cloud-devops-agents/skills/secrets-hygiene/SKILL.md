---
name: secrets-hygiene
description: Find and prevent leaked secrets - scan repos and history, safe secret storage (OIDC, AWS Secrets Manager/SSM, SOPS), and the response steps when a secret leaks. Use for "scan for secrets", "we leaked a key", "where should this secret live".
---
# Secrets hygiene

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## Scan (free)

- `gitleaks detect --no-banner --redact` (working tree + history) or `gitleaks protect --staged` before commit.
- `checkov -d . --framework secrets --quiet --compact`
- Quick grep: `git grep -nE "AKIA[0-9A-Z]{16}|-----BEGIN (RSA|EC|OPENSSH) PRIVATE KEY-----|xox[baprs]-|ghp_[A-Za-z0-9]{36}"`
Always redact values in reports — never print a full secret.

## Where secrets belong

CI → OIDC to cloud (no keys) + `secrets.*` · apps → AWS Secrets Manager / SSM Parameter Store (SecureString) or K8s External Secrets · files in git → SOPS/age encrypted only · local → `.env` in `.gitignore`.

### HashiCorp Vault (if the team uses it)

- Auth per workload, never a shared root/long-lived token: Kubernetes auth (service account), AWS IAM auth, JWT/OIDC auth for CI (GitHub/GitLab tokens).
- Prefer **dynamic secrets** (database, AWS) with short TTLs over static KV secrets; leases are revoked automatically.
- Least-privilege policies per path (`path "secret/data/app/*" { capabilities = ["read"] }`), no `sudo`/`*` capabilities for apps.
- Kubernetes: Vault Agent injector or Vault Secrets Operator; never bake secrets into images.
- Turn on audit devices; rotate the root token away after setup.
- Read-only checks: `vault status`, `vault token lookup`, `vault policy read <p>`. Writes (`vault kv put`, policy changes) need the user's approval.

## If a secret leaked (tell the user, in order)

1. **Rotate/revoke it first** at the provider (deleting the commit is not enough).
2. Check usage/audit logs (CloudTrail for AWS keys) for misuse.
3. Remove from code; purge history only if required (`git filter-repo`) — coordinate with the team.
4. Add a pre-commit hook and CI scan to prevent repeats.
The agent never rotates or revokes keys itself.
