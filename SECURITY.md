# Security policy

## Reporting a vulnerability

Please do **not** open a public issue. Use GitHub's private "Report a vulnerability" (Security tab) on this repository. We aim to reply within 7 days.

Especially welcome: commands that slip past `hooks/command_guard.py`, prompt-injection that is not flagged by `hooks/injection_watch.py`, and anything that could leak credentials.

## Design limits

- The guard inspects command text before execution. It is a safety net, not a sandbox: give agents read-only cloud credentials and keep human approval for real changes.
- The plugin never stores secrets and sends nothing to third parties; all logs stay in your project's `.devops/` folder.
