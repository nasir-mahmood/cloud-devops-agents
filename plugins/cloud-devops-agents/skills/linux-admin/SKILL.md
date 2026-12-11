---
name: linux-admin
description: Diagnose and administer Linux servers - CPU, memory, disk, processes, services (systemd), networking, users, logs, basic hardening. Read-only diagnosis first; changes need approval.
---
# Linux admin

## Health check (read-only)

- **Overview:** `uptime`, `uname -a`, `cat /etc/os-release`
- **CPU/load:** `top -bn1 | head -20`,`ps aux --sort=-%cpu | head`
- **Memory:** `free -h`, `ps aux --sort=-%mem | head`,`dmesg -T | grep -i oom`
- **Disk:** `df -h`, `df -i`, `du -xh / --max-depth=1 2>/dev/null | sort -h | tail`
- **Services:** `systemctl --failed`, `systemctl status <svc>`, `journalctl -u <svc> --since "1 hour ago" --no-pager | tail -50`
- **Network:** `ss -tulpn`, `ip a`, `ip r`, `curl -sS -o /dev/null -w "%{http_code}" <url>` (the user's own service only)
- **Logs:** `journalctl -p err --since today --no-pager | tail -50`,`/var/log/syslog` or `/var/log/messages`

## Common causes → fix (propose, don't run without approval)

- Disk full: old logs (`journalctl --vacuum-time=7d`), docker images (`docker image prune`), large files found with `du`.
- OOM: raise memory/limits, find leak, add swap only as a stopgap.
- Service down: read last error lines, check config test (`nginx -t`, `sshd -t`), then restart.

## Hardening checklist

SSH: key-only, no root login · firewall (ufw/firewalld) default deny · unattended security updates · non-root service users · fail2ban for exposed SSH · no world-writable files in app dirs.

Remote access (`ssh`, `scp`), `sudo` writes, restarts and package installs need human approval.
