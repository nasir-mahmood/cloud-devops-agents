---
name: aws-iam-review
description: Review AWS IAM for least privilege, read-only - wildcard policies, risky actions (PassRole, iam:*, sts:AssumeRole *), trust policies, old access keys, missing MFA, root use, unused roles - in an account or in Terraform/CloudFormation. Use for "IAM audit", "least privilege", "is this policy safe".
---
# AWS IAM review (read-only)

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## In code (Terraform, CloudFormation, JSON policies)

- `checkov -d <dir>` (CKV_AWS IAM rules); validate a policy with `aws accessanalyzer validate-policy --policy-type IDENTITY_POLICY --policy-document file://p.json` (free).
- Flag these:
  - `"Action": "*"` or `"<svc>:*"` on `"Resource": "*"`
  - `iam:PassRole` on `*`
  - `iam:*`, `sts:AssumeRole` on `*`
  - `kms:*` and `s3:*` on all resources
  - `NotAction` with `Allow`
  - inline admin policies
- Trust policies: `Principal: "*"` or another account without conditions. Third parties need `sts:ExternalId`; GitHub OIDC roles must pin `token.actions.githubusercontent.com:sub` to `repo:<org>/<repo>:ref:refs/heads/<branch>` (or an environment).

## In the account

1. **Credential report:** `aws iam generate-credential-report`, then `aws iam get-credential-report` (the report is a base64-encoded CSV; decode it locally to read it). Check:
   - root: access keys or recent use
   - users without MFA
   - keys older than 90 days, or unused
2. **Keys:** `iam list-access-keys --user-name <u>` + `iam get-access-key-last-used --access-key-id <k>`
3. **Unused permissions:** `iam generate-service-last-accessed-details --arn <role-arn>` → `get-service-last-accessed-details --job-id <id>`
4. **Admins:** `iam list-entities-for-policy --policy-arn arn:aws:iam::aws:policy/AdministratorAccess`
5. **External access:** `accessanalyzer list-analyzers` and `list-findings` (external-access analyzers are free).
6. **Test a change before suggesting it:** `iam simulate-principal-policy --policy-source-arn <arn> --action-names <a>`

## Report

Findings ranked Critical/High/Medium, each with: principal · permission · why it's risky · least-privilege fix (a policy snippet) · how to verify.
IAM changes are always for the user to apply. Never run `aws iam` write calls yourself.
