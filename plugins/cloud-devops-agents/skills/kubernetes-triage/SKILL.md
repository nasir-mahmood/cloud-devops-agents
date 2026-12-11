---
name: kubernetes-triage
description: Diagnose Kubernetes problems (CrashLoopBackOff, Pending, ImagePullBackOff, OOMKilled, failed rollouts) and validate manifests, read-only.
---
# Kubernetes triage (read-only)

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

Practice cluster: a local kind cluster is a safe place for `kubectl apply --dry-run=server`; ask the user before dry-running against any other cluster.

1. Context first: `kubectl config current-context` — confirm it is the intended cluster.
2. Overview: `kubectl get pods -n <ns> -o wide`, `kubectl get events -n <ns> --sort-by=.lastTimestamp | tail -30`
3. Per failing pod: `kubectl describe pod <p> -n <ns>`, `kubectl logs <p> -n <ns> --tail=100` (add `--previous` for crash loops).
4. Map symptom to cause:
   - CrashLoopBackOff → app error in logs, bad env/config, failing probe
   - Pending → insufficient CPU/memory, node selector/taints, unbound PVC
   - ImagePullBackOff → wrong tag, private registry auth
   - OOMKilled → memory limit too low or leak
5. Rollouts: `kubectl rollout status deploy/<d> -n <ns> --timeout=60s`, `kubectl rollout history deploy/<d> -n <ns>`.
6. Validate manifests without a cluster: `kubeconform -strict -summary <files>`; with a cluster: `kubectl apply --dry-run=server -f <file>`.

Report cause + evidence lines + proposed manifest fix. `apply`, `delete`, `scale`, `rollout restart` need the user's approval: ask before running them.
