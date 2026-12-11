---
name: incident-response
description: Run an incident from first alert to postmortem - triage, timeline, mitigation options, status updates and a blameless postmortem - read-only by default. Use for "prod is down", "we have an incident", "write the postmortem", "make a runbook".
---
# Incident response

## 1. Triage (first 5 minutes, read-only)

- **Impact:** who and what is affected, since when, and how many users. Set a severity: SEV1 = outage or data risk · SEV2 = major degradation · SEV3 = minor.
- **What changed?** Recent deploys, config, feature flags, infra, traffic and dependencies (`git log --since`, `kubectl rollout history`, CI runs, cloud events).
- **Signals:** golden signals (latency, traffic, errors, saturation) for the affected service and the services it calls.

## 2. Mitigate first, fix later

Propose options with risk and rollback. **Every option needs the user's approval (T2).**

| Option | When |
|---|---|
| Roll back the last deploy | A change lines up with the start time |
| Turn off a feature flag | A new feature is the trigger |
| Scale out / add capacity | Saturation |
| Fail over / drain a bad node or zone | Infra fault |
| Rate-limit or shed load | A traffic spike |

## 3. Communicate

A status update every 30 min (SEV1) or 60 min (SEV2): what is affected · what we know · what we're doing · next update at HH:MM. Keep facts and guesses apart.

## 4. Timeline

UTC timestamps: detection, every action and its result, mitigation, resolution. Keep it in the run's `context.md` or `incident.md`.

## 5. Postmortem (blameless)

Write `postmortems/YYYY-MM-DD-<slug>.md` with: summary, impact (duration, users, SLO burn), timeline, root cause and contributing factors (5 whys), what went well and what didn't, and action items (owner, due date, type: prevent/detect/mitigate). No names in the cause: systems and processes, not people.

## 6. Runbook

Turn the steps that worked into `runbooks/<service>-<symptom>.md`: symptoms → checks (commands) → safe actions → escalation.
