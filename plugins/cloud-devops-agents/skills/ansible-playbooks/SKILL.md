---
name: ansible-playbooks
description: Write, review or fix Ansible playbooks and roles - idempotent, check-mode safe, secrets in Vault - and lint them for free with ansible-lint. Use for "automate server setup", "write a playbook/role", "fix my Ansible".
---
# Ansible playbooks

## Write / fix

- Use modules, not `shell`/`command`. If you must use them, add `creates:`/`removes:` or `changed_when:` so the task stays idempotent.
- Use fully qualified module names (`ansible.builtin.apt`, `ansible.builtin.template`), and give every task a `name:`.
- Layout: `roles/<role>/{tasks,handlers,templates,defaults,vars,meta}`, `inventories/<env>/`, `group_vars/`. Put defaults in `defaults/main.yml`.
- Restart services through handlers (`notify:`), not inline.
- Use `become: true` only on tasks that need it. Never hard-code passwords.
- Secrets: encrypt them with `ansible-vault` and never commit the vault password. Mark tasks that print secrets with `no_log: true`.
- Pin collections in `requirements.yml` (with versions) and pin the Python packages ansible uses.
- Templates: `{{ var | default('x') }}` for optional values. `validate:` on config files (e.g. `validate: 'nginx -t -c %s'`).

## Check (free)

1. `ansible-lint <playbook>` (`devops-checks` runs it when installed)
2. `ansible-playbook --syntax-check -i <inventory> <playbook>`
3. Dry run, read-only: `ansible-playbook --check --diff -i <inventory> <playbook> --limit <one host>`. It connects over SSH, so ask the user first.

## Never

Run a playbook without `--check` against real hosts unless the user approves (T2). Never use `ignore_errors: true` to hide a failure.
