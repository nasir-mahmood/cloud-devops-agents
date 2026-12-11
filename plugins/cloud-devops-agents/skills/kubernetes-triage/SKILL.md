---
name: kubernetes-triage
description: Diagnose Kubernetes problems (CrashLoopBackOff, Pending, ImagePullBackOff, OOMKilled, failed rollouts) and validate manifests, read-only.
---
# Kubernetes triage (read-only)

Practice cluster: `devops-lab up` creates a local kind cluster. `devops-checks --cluster <files>` server-side dry-runs manifests there (the `kind-*` context only).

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
