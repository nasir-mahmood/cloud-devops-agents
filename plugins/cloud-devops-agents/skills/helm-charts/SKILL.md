---
name: helm-charts
description: Write, review or fix Helm charts (Chart.yaml, values, templates) and check them for free with helm lint, rendered schema checks, policy checks and an optional local server dry-run. Use for "make a Helm chart", "fix my chart", "review values.yaml".
---
# Helm charts

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## Write / fix

- `Chart.yaml`: `apiVersion: v2`, SemVer `version`, `appVersion` = the image tag; pin dependency versions and commit `Chart.lock`.
- `values.yaml` holds every knob, with safe defaults and a comment on each key. Never put secrets in it: reference an existing Secret (`existingSecret`) or use External Secrets/SOPS.
- Image: `image.repository` + `image.tag` (default `.Chart.AppVersion`), `pullPolicy: IfNotPresent`. No `latest`.
- Templates: use the `_helpers.tpl` name/labels (`app.kubernetes.io/name`, `instance`, `version`, `managed-by`). Quote strings (`{{ .Values.x | quote }}`) and `toYaml | nindent` for blocks.
- Workloads: `securityContext` (runAsNonRoot, readOnlyRootFilesystem, allowPrivilegeEscalation: false, drop ALL), requests/limits, liveness and readiness probes, a `PodDisruptionBudget` when replicas > 1.
- Roll pods when config changes: add a `checksum/config` annotation from the ConfigMap template.
- Add `values.schema.json` for the important values, so wrong types fail at install.
- Keep logic small. If a template needs a lot of `if`/`range`, split it into a separate template file.

## Check (free; give the user these commands to run)

1. `helm lint --strict <chart>`
2. `helm template t <chart> | kubeconform -strict -summary -ignore-missing-schemas`
3. `conftest` baseline policy on the rendered output (non-root, limits, pinned image, no privileged)
4. With a local kind cluster: `kubectl --context kind-<name> apply --dry-run=server -f <rendered.yaml>`, never against any other cluster without the user's go-ahead.

## Never

`helm install/upgrade/uninstall` against a real cluster without the user's approval (T2). Rollback is `helm rollback <release> <rev>`, and it also needs approval.
