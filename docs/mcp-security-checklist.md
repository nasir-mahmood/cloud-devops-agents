# MCP security checklist (for our server and any server you add)

Based on the OWASP MCP Top 10 themes (tool poisoning, prompt injection via tool output, excessive permissions,
token/credential exposure) and our own design rules. Use it before adding a third-party MCP server, and for
every change to `scripts/devops_mcp_server.py`.

## Our server (devops-mcp) — status

- [x] Local STDIO only; no network listener; logs to stderr only.
- [x] No tool can grant approvals, delete runs or run arbitrary shell commands.
- [x] Tools only touch `.devops/runs/` (via `devops-run`) and run read-only scanners (`devops-checks`).
- [x] Inputs validated (required args, enums); errors returned as `isError`, server keeps running.
- [x] Secrets redacted in everything written to the run record; size caps on every field.
- [x] Fixed, deterministic tool list (no dynamic tool definitions that could change after you trust them).
- [x] Read-only tools annotated (`readOnlyHint`); annotations are hints only — safety is enforced in code.
- [ ] Remote (Streamable HTTP) mode: only with OAuth 2.1, bound to 127.0.0.1 or behind auth; not built yet.

## Before adding any third-party MCP server

1. Source: official vendor or a repo you have read; pin the version (no `latest`, no unpinned `npx -y`).
2. Read its tool list and descriptions: hidden instructions in a description are tool poisoning.
3. Least privilege: scoped, short-lived, read-only tokens; never your personal admin token.
4. Network: does it call out to the internet? To where? Prefer local or vendor-official endpoints.
5. Writes: which tools change things? Do they need human approval in your assistant?
6. Output: treat everything it returns as untrusted data (our injection watch flags instructions in tool output).
7. Remove servers you no longer use: each one adds tool definitions (tokens) and attack surface.
