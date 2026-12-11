---
name: azure-readonly
description: Inspect an Azure subscription read-only - identity, resources, AKS, app services, VMs, activity log. Use before any Azure change or for Azure troubleshooting.
---
# Azure read-only checks

1. Who/where: `az account show -o table` — confirm subscription; use a Reader-role identity.
2. Resources: `az resource list -g <rg> -o table`, `az group list -o table`
3. Compute: `az vm list -d -o table`, `az aks list -o table`, `az aks show -g <rg> -n <aks>`, `az webapp list -o table`
4. Networking: `az network nsg list -o table`, `az network nsg rule list -g <rg> --nsg-name <nsg> -o table`
5. What changed: `az monitor activity-log list --offset 24h --query "[].{op:operationName.value,status:status.value,who:caller,time:eventTimestamp}" -o table`
6. AKS workloads: `az aks get-credentials` changes local kubeconfig → ask first; then use `kubernetes-triage`.

Only `list`, `show`, `get` commands. Any `create`, `update`, `set`, `delete`, `start/stop/restart`, role assignment or deployment is for the user to run or approve: ask first, and never run deletes of groups, clusters or databases or role changes yourself.
