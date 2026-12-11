---
name: gcp-readonly
description: Inspect a Google Cloud project read-only - identity, compute, GKE, Cloud Run, IAM view, audit logs. Use before any GCP change or for GCP troubleshooting.
---
# GCP read-only checks

1. Who/where: `gcloud config list`, `gcloud auth list` — confirm project; use a Viewer-role identity.
2. Compute: `gcloud compute instances list`, `gcloud container clusters list`, `gcloud run services list`
3. Details: `gcloud container clusters describe <c> --region <r>`, `gcloud run services describe <s> --region <r>`
4. IAM (view only): `gcloud projects get-iam-policy <project> --format="table(bindings.role,bindings.members)"`
5. Networking: `gcloud compute firewall-rules list`, `gcloud compute networks list`
6. What changed: `gcloud logging read 'logName:"cloudaudit.googleapis.com%2Factivity"' --freshness=1d --limit=30` (Cloud Logging reads are free within quotas; keep `--limit` small).

Only `list`, `describe`, `get-*`, `read` commands. `create`, `update`, `deploy`, `set`, `delete`, IAM bindings and `gsutil`/`gcloud storage` writes are for the user to run or approve: ask first, and never run project, cluster or database deletes or IAM changes yourself.
