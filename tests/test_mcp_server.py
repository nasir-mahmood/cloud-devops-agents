#!/usr/bin/env python3
"""MCP server end to end over real stdio. Run: python3 tests/test_mcp_server.py
Also runs against the official MCP Python SDK client if it is installed (pip install mcp)."""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(ROOT, "scripts", "devops_mcp_server.py")
fails = 0


def check(name, ok):
    global fails
    print(("ok  " if ok else "FAIL") + " " + name)
    fails += not ok


class Client:
    def __init__(self, project):
        self.p = subprocess.Popen(
            [sys.executable, SERVER],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=dict(os.environ, DEVOPS_PROJECT_DIR=project),
        )
        self.n = 0

    def send(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            self.n += 1
            msg["id"] = self.n
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        return None if notify else json.loads(self.p.stdout.readline())

    def tool(self, name, **args):
        r = self.send("tools/call", {"name": name, "arguments": args})["result"]
        return r["isError"], r["content"][0]["text"]

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)


with tempfile.TemporaryDirectory() as proj:
    subprocess.run(["git", "init", "-q", proj], check=False)
    os.makedirs(os.path.join(proj, "app"))
    with open(os.path.join(proj, "app", "Dockerfile"), "w") as f:
        f.write('FROM node:24-bookworm-slim\nUSER 1000\nCMD ["node", "i.js"]\n')
    c = Client(proj)
    r = c.send("server/discover", {})
    check(
        "unknown probe -> method not found (newer clients fall back to initialize)",
        r.get("error", {}).get("code") == -32601,
    )
    r = c.send(
        "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}
    )
    check(
        "initialize negotiates 2025-11-25",
        r["result"]["protocolVersion"] == "2025-11-25" and "tools" in r["result"]["capabilities"],
    )
    r2 = c.send(
        "initialize", {"protocolVersion": "2099-01-01", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}
    )
    check("unknown version -> server's latest", r2["result"]["protocolVersion"] == "2025-11-25")
    c.send("notifications/initialized", notify=True)
    tools = c.send("tools/list")["result"]["tools"]
    names = [t["name"] for t in tools]
    check(
        "12 tools, fixed order, schemas present",
        len(tools) == 14
        and names[0] == "devops_start_run"
        and all(t["inputSchema"]["type"] == "object" for t in tools),
    )
    check(
        "no approve tool over MCP (human-only)",
        not any("approve" in n and "request" not in n and "check" not in n for n in names),
    )
    check(
        "read-only tools are annotated",
        {t["name"] for t in tools if t["annotations"]["readOnlyHint"]}
        >= {"devops_status", "devops_guard_check", "devops_review_pack", "devops_report"},
    )
    err, out = c.tool("devops_start_run", title="Harden app image", size="full")
    check("start run creates folder in the project", not err and out.startswith(os.path.join(proj, ".devops", "runs")))
    c.tool(
        "devops_add_task", task="1", title="Harden Dockerfile", owner="platform-engineer", risk="T1", agent="tech-lead"
    )
    err, out = c.tool(
        "devops_submit_handoff",
        task="1",
        files=["app/Dockerfile"],
        commands=[{"cmd": "hadolint app/Dockerfile", "exit": 0}],
        untested=["real build"],
        agent="platform-engineer",
    )
    check("handoff recorded", not err and "attempt 1" in out)
    err, out = c.tool("devops_run_checks", task="1", paths=["app/Dockerfile"])
    check("checks run and stored", "VERDICT" in out or "no applicable" in out)
    err, a = c.tool("devops_review_pack", task="1", step="a", agent="qa-auditor")
    err, b = c.tool("devops_review_pack", task="1", step="b", agent="qa-auditor")
    check("review pack: step a blind, step b has claims", "real build" not in a and "real build" in b)
    err, out = c.tool(
        "devops_submit_review", task="1", verdict="PASS", claims=["hadolint passes|verified"], agent="qa-auditor"
    )
    check("review recorded", not err and "PASS" in out)
    err, out = c.tool("devops_guard_check", command="terraform destroy -auto-approve")
    check("guard check: destroy -> deny", out.startswith("deny"))
    err, out = c.tool("devops_guard_check", command="kubectl get pods -A")
    check("guard check: read-only -> allow", out == "allow")
    with open(os.path.join(proj, "tfplan"), "w") as f:
        f.write("plan-v1")
    c.tool("devops_add_task", task="2", title="Apply plan", owner="platform-engineer", risk="T2")
    err, out = c.tool("devops_request_approval", task="2", reason="apply reviewed plan", artifact="tfplan")
    check("approval requested", not err and "approve 2" in out)
    err, out = c.tool("devops_check_approval", task="2", artifact="tfplan")
    check("not approved until a human approves", "NOT APPROVED" in out)
    subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "devops_run.py"), "approve", "2"],
        env=dict(os.environ, CLAUDE_PROJECT_DIR=proj),
        capture_output=True,
        check=False,
    )
    err, out = c.tool("devops_check_approval", task="2", artifact="tfplan")
    check("human approval -> APPROVED", out.startswith("APPROVED"))
    with open(os.path.join(proj, "tfplan"), "w") as f:
        f.write("plan-v2 (changed after approval)")
    err, out = c.tool("devops_check_approval", task="2", artifact="tfplan")
    check("artifact changed after approval -> NOT APPROVED", "artifact differs" in out)
    err, out = c.tool("devops_report")
    check("report lists tasks and pending approvals section", "Harden Dockerfile" in out and "Pending approvals" in out)
    r = c.send("tools/call", {"name": "devops_add_task", "arguments": {"task": "3"}})["result"]
    check("missing arguments -> isError, server keeps running", r["isError"] and c.send("ping")["result"] == {})
    c.close()

    # Optional: official SDK client
    try:
        import asyncio

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def sdk():
            params = StdioServerParameters(
                command=sys.executable, args=[SERVER], env=dict(os.environ, DEVOPS_PROJECT_DIR=proj)
            )
            async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
                await s.initialize()
                tl = await s.list_tools()
                res = await s.call_tool("devops_status", {})
                return len(tl.tools), res.content[0].text

        n, text = asyncio.run(sdk())
        check(f"official MCP SDK client: initialize, list ({n} tools), call", n == 14 and "Harden" in text)
    except ImportError:
        print("SKIP official MCP SDK client (pip install mcp)")

print(f"mcp server: {'all passed' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
