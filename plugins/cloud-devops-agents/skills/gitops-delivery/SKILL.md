---
name: gitops-delivery
description: GitOps with Argo CD or Flux - repo layout, Application/Kustomization manifests, environment promotion, drift and sync troubleshooting. Use for "set up GitOps", "why is Argo out of sync", "promote to prod".
---
# GitOps

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## Principles

Git is the source of truth · changes only via PR · the cluster pulls (no CI `kubectl apply` to prod) · every environment declared · drift is a bug.

## Repo layout (Kustomize)

```text
apps/<app>/base/            # deployment, service, configmap
apps/<app>/overlays/{dev,staging,prod}/kustomization.yaml
clusters/<cluster>/         # Argo Applications or Flux Kustomizations
```

Promotion = PR that changes the image tag in the next overlay.

## Argo CD

- `Application` with `syncPolicy.automated` (`prune: true`, `selfHeal: true`) for dev; manual sync for prod.
- Debug (read-only): `argocd app get <app>`, `argocd app diff <app>`, `kubectl get applications -n argocd`, `kubectl describe application <app> -n argocd`.

## Flux

- `GitRepository` + `Kustomization` (`prune: true`, `interval: 5m`).
- Debug (read-only): `flux get kustomizations`, `flux get sources git`, `flux logs --level=error`.

## Common issues

Out of sync → manual change in cluster (revert or commit it) · sync failed → invalid manifest (`kustomize build overlays/<env> | kubeconform -strict`) · image not updating → tag not changed or image automation misconfigured.

`argocd app sync`, `flux reconcile`, `kubectl apply` need human approval.
