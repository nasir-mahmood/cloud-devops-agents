---
name: aws-eks-operations
description: Operate Amazon EKS clusters - version upgrades, add-ons, managed node groups and Karpenter, IRSA vs EKS Pod Identity, access entries, IP exhaustion, node and pod troubleshooting - read-only first, changes with approval. Use for "upgrade EKS", "EKS nodes not ready", "set up Pod Identity", "EKS best practices".
---
# Amazon EKS operations

Use `kubernetes-triage` for pod-level issues. This skill covers the cluster and the AWS side.

## Inspect (read-only)

- `aws eks describe-cluster --name <c> --query "cluster.[version,status,platformVersion,accessConfig]"`
- `aws eks list-addons --cluster-name <c>` + `describe-addon --addon-name vpc-cni|coredns|kube-proxy|eks-pod-identity-agent`
- `aws eks list-nodegroups` / `describe-nodegroup`; `kubectl get nodes -o wide`
- **Upgrade readiness:** `aws eks list-insights --cluster-name <c>` (deprecated APIs, add-on compatibility; free)
- **Support window:** a version past standard support moves to extended support, which costs much more per cluster-hour. Flag it.

## Upgrade plan (one minor version at a time)

1. Fix every UPGRADE_READINESS insight; replace deprecated APIs (in Helm charts and manifests too).
2. Upgrade the control plane (`aws eks update-cluster-version`): T2, with approval.
3. Upgrade the add-ons to versions compatible with the new release (`describe-addon-versions --kubernetes-version <v>`).
4. Roll the nodes (a managed node group update, or a Karpenter drift/AMI update), with PodDisruptionBudgets in place.
5. Verify: nodes Ready, add-ons ACTIVE, workloads healthy. Rollback = new nodes on the old AMI; **the control plane can't be downgraded**, so say so up front.

## Good defaults

- **Access:** EKS access entries (`authenticationMode: API`) instead of the `aws-auth` ConfigMap.
- **Pod permissions:** EKS Pod Identity (agent add-on + `create-pod-identity-association`), or IRSA. Never node-role permissions for apps.
- **Nodes:** Karpenter, or managed node groups across 3 AZs. Bottlerocket or AL2023 AMIs; Graviton where images support arm64.
- **Networking:** watch subnet free IPs (`ec2 describe-subnets --query "Subnets[].[SubnetId,AvailableIpAddressCount]"`). Use VPC CNI prefix delegation or larger subnets when IPs run out.
- **Security:** private endpoint or restricted `publicAccessCidrs`; control-plane logging (audit, authenticator); secrets encryption with KMS.

## Common problems → check

| Symptom | Check |
|---|---|
| Nodes NotReady / not joining | node role policies, access entry for the node role, security groups, subnet tags, AMI vs version |
| Pods Pending with "insufficient pods/IPs" | max pods per node, subnet IPs, prefix delegation |
| ImagePull from ECR fails | node or Pod Identity role ECR permissions, VPC endpoints (ecr.api, ecr.dkr, s3) in private subnets |
| AccessDenied from a pod | Pod Identity association or IRSA annotation, trust policy, service account name and namespace |
