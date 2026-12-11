# Baseline policy for Kubernetes workloads, run by `devops-checks` via conftest (free).
# Rego v1 syntax (OPA 1.x / conftest >= 0.56). Each rule explains the fix in its message.
package main

import rego.v1

workload_kinds := {"Deployment", "StatefulSet", "DaemonSet", "Job", "ReplicaSet"}

pod_spec := input.spec.template.spec if workload_kinds[input.kind]

pod_spec := input.spec.jobTemplate.spec.template.spec if input.kind == "CronJob"

pod_spec := input.spec if input.kind == "Pod"

containers contains c if some c in pod_spec.containers

containers contains c if some c in pod_spec.initContainers

name := sprintf("%s/%s", [input.kind, input.metadata.name])

run_as_non_root(c) if c.securityContext.runAsNonRoot == true

run_as_non_root(c) if {
	not c.securityContext.runAsNonRoot == false
	pod_spec.securityContext.runAsNonRoot == true
}

deny contains msg if {
	some c in containers
	not run_as_non_root(c)
	msg := sprintf("%s: container '%s' must run as non-root (securityContext.runAsNonRoot: true)", [name, c.name])
}

deny contains msg if {
	some c in containers
	c.securityContext.privileged == true
	msg := sprintf("%s: container '%s' must not be privileged", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.securityContext.allowPrivilegeEscalation == false
	msg := sprintf("%s: container '%s' needs securityContext.allowPrivilegeEscalation: false", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.resources.limits.memory
	msg := sprintf("%s: container '%s' needs resources.limits.memory", [name, c.name])
}

deny contains msg if {
	some c in containers
	not c.resources.requests.cpu
	msg := sprintf("%s: container '%s' needs resources.requests.cpu", [name, c.name])
}

deny contains msg if {
	some c in containers
	image_unpinned(c.image)
	msg := sprintf("%s: container '%s' image '%s' must use a fixed tag or digest (not latest)", [name, c.name, c.image])
}

image_unpinned(img) if endswith(img, ":latest")

image_unpinned(img) if {
	not contains(img, "@sha256:")
	parts := split(img, "/")
	not contains(parts[count(parts) - 1], ":")
}

deny contains msg if {
	pod_spec.hostNetwork == true
	msg := sprintf("%s: hostNetwork must be false", [name])
}

warn contains msg if {
	input.kind in {"Deployment", "StatefulSet"}
	some c in containers
	not c.readinessProbe
	msg := sprintf("%s: container '%s' has no readinessProbe", [name, c.name])
}
