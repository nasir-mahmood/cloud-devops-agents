# Runbook: <alert or incident name>

Copy to `.devops/runbooks/<name>.md`. The `sre` agent writes or updates one after each incident.

- **Symptom / alert:** what fires and where
- **Impact:** who/what is affected
- **Check (read-only):**
  1. `<command>` — what to look for
  2. `<command>`
- **Likely causes:** cause → how to confirm
- **Fix (needs approval):** steps, owner agent (platform-engineer / release-engineer)
- **Rollback:** how to undo
- **Prevent:** alert/test/automation to add
- **Last updated:** YYYY-MM-DD, incident link
