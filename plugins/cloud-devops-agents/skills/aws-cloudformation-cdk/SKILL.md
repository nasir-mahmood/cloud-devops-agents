---
name: aws-cloudformation-cdk
description: Write, review and check AWS CloudFormation templates and AWS CDK apps for free - cfn-lint, cfn-guard, checkov, cdk synth/diff, cdk-nag, change sets, drift, DeletionPolicy on stateful resources. Use for "review my CloudFormation", "CDK best practices", "why did my stack update fail", "detect drift".
---
# AWS CloudFormation and CDK

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## Check (free; give the user these commands to run)

1. `cfn-lint <template>`: schema, property and best-practice errors.
2. `checkov -f <template> --framework cloudformation`: security misconfigurations.
3. Optional: `cfn-guard validate -d <template> -r <rules>` for org rules.
4. `aws cloudformation validate-template --template-body file://<t>` (free API).

## Review checklist

- **Stateful resources** (RDS, DynamoDB, S3, EFS, KMS keys): `DeletionPolicy: Retain` or `Snapshot` and `UpdateReplacePolicy`. A rename can **replace**, and so destroy, them.
- Parameters with `AllowedValues` and `NoEcho` for secrets. Prefer `{{resolve:secretsmanager:...}}` dynamic references.
- Least-privilege IAM (see `aws-iam-review`), encryption on (KMS), no public S3 or open security groups.
- Termination protection on prod stacks; stack policies to protect critical resources.
- Outputs and exports: don't export what other stacks will need to change often.

## Change safely

- **Always a change set first:** `aws cloudformation create-change-set` (needs approval, T2) → `describe-change-set` and read every `Replacement: True`. Executing it is T2 too.
- Drift: `detect-stack-drift` (asks first) → `describe-stack-resource-drifts`.
- Failed update: `describe-stack-events --stack-name <s> --max-items 30` and find the first `*_FAILED`. `UPDATE_ROLLBACK_FAILED` needs `continue-update-rollback`, which is for the user.

## CDK

- Pin `aws-cdk-lib` and the CLI version; commit `cdk.context.json`.
- `cdk synth` (then lint the synthesized template) and `cdk diff` before any deploy. `cdk deploy` is T2, `cdk destroy` is T3.
- Add cdk-nag (`AwsSolutionsChecks`) in the app; suppress only with a written reason.
- Use L2/L3 constructs, `RemovalPolicy.RETAIN` on stateful resources, and `grant*()` methods instead of hand-written policies.
