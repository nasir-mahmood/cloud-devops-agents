#!/usr/bin/env python3
"""devops-dashboard: local, read-only web view of the run record (zero dependencies, works offline).

  devops-dashboard                     # current project, http://127.0.0.1:8765
  devops-dashboard --project ~/app --project ~/infra --port 8800

Shows runs, tasks (owner, risk, state, attempt, verdict), handoffs, checks, reviews, the timeline,
router/security logs and pending approvals. It never changes anything: approvals stay in your
terminal (`devops-run approve N`), so no agent can approve its own work through this page.
Binds to 127.0.0.1 only.
"""

import argparse
import glob
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

PROJECTS = []


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contextlib

from devops_common import read_json as jload  # noqa: E402


def tail(path, n):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read().splitlines()[-n:]
    except OSError:
        return []


def runs():
    out = []
    for proj in PROJECTS:
        for p in glob.glob(os.path.join(proj, ".devops", "runs", "*", "run.json")):
            r = jload(p)
            if not r:
                continue
            tasks = r.get("tasks", [])
            pending = [
                os.path.basename(os.path.dirname(a))
                for a in glob.glob(os.path.join(os.path.dirname(p), "tasks", "*", "approval.json"))
                if (jload(a) or {}).get("status") == "pending"
            ]
            out.append(
                {
                    "project": proj,
                    "id": r["id"],
                    "title": r.get("title"),
                    "size": r.get("size"),
                    "state": r.get("status", {}).get("state"),
                    "stage": r.get("status", {}).get("stage"),
                    "updated": r.get("updated"),
                    "tasks": len(tasks),
                    "done": sum(t["state"] == "completed" for t in tasks),
                    "pending": pending,
                }
            )
    return sorted(out, key=lambda x: x.get("updated") or "", reverse=True)


def run_detail(project, rid):
    # realpath: on macOS /var/... is a symlink to /private/var/..., so compare resolved paths
    project = os.path.realpath(project) if project else ""
    if project not in PROJECTS or "/" in rid or ".." in rid:
        return None
    base = os.path.join(project, ".devops", "runs", rid)
    r = jload(os.path.join(base, "run.json"))
    if not r:
        return None
    for t in r.get("tasks", []):
        d = os.path.join(base, "tasks", t["id"])
        t["handoff"] = jload(os.path.join(d, "handoff.json"))
        if t["handoff"]:
            t["handoff"].pop("previous", None)
        c = jload(os.path.join(d, "checks.json"))
        t["checks"] = {"verdict": c["verdict"], "results": c["results"]} if c else None
        t["review"] = jload(os.path.join(d, "review.json"))
        t["approval"] = jload(os.path.join(d, "approval.json"))
    r["timeline"] = [json.loads(x) for x in tail(os.path.join(base, "timeline.jsonl"), 60) if x.strip()]
    try:
        r["context"] = open(os.path.join(base, "context.md"), encoding="utf-8").read()[:6000]
    except OSError:
        r["context"] = ""
    r["router_log"] = tail(os.path.join(project, ".devops", "router.log"), 15)
    r["security_log"] = tail(os.path.join(project, ".devops", "security.log"), 15)
    r["project"] = project
    return r


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>cloud-devops-agents</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#f7f7f5;--card:#fff;--tx:#1f1f1d;--mut:#6b6a66;--bd:#e3e1da;--ok:#0f6e56;--bad:#a32d2d;--warn:#854f0b;--acc:#534ab7}
@media (prefers-color-scheme:dark){:root{--bg:#1c1c1b;--card:#262624;--tx:#ecebe6;--mut:#a3a29c;--bd:#3a3936;--ok:#5dcaa5;--bad:#f09595;--warn:#ef9f27;--acc:#afa9ec}}
body{margin:0;font:14px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--tx)}
header{padding:14px 20px;border-bottom:1px solid var(--bd);display:flex;gap:12px;align-items:baseline}
h1{font-size:18px;margin:0;font-weight:600}.mut{color:var(--mut)}main{display:grid;grid-template-columns:340px 1fr;gap:16px;padding:16px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:12px;margin-bottom:12px}
.run{cursor:pointer}.run:hover,.run.sel{border-color:var(--acc)}
.pill{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;border:1px solid var(--bd)}
.completed,.PASS,.approved{color:var(--ok)}.failed,.FAIL,.rejected,.denied{color:var(--bad)}.auth-required,.pending,.input-required{color:var(--warn)}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:4px 6px;border-bottom:1px solid var(--bd);vertical-align:top}
pre{white-space:pre-wrap;background:var(--bg);padding:8px;border-radius:6px;margin:6px 0;font-size:12px}
code{font-size:12px}button{font:inherit;border:1px solid var(--bd);background:var(--card);color:var(--tx);border-radius:6px;padding:2px 8px;cursor:pointer}
.appr{border-color:var(--warn)}
</style></head><body>
<header><h1>cloud-devops-agents</h1><span class="mut">read-only · refreshes every 5 s · approvals stay in your terminal</span></header>
<main><section id="runs"></section><section id="detail"><div class="card mut">Select a run.</div></section></main>
<script>
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let sel=null;
async function j(u){const r=await fetch(u);return r.json()}
function copy(t){navigator.clipboard&&navigator.clipboard.writeText(t)}
async function loadRuns(){
  const rs=await j('/api/runs');const el=document.getElementById('runs');
  el.innerHTML=rs.length?'':'<div class="card mut">No runs yet in this project.</div>';
  for(const r of rs){const d=document.createElement('div');d.className='card run'+(sel&&sel.id===r.id?' sel':'');
    d.innerHTML=`<b>${esc(r.title)}</b><div class="mut">${esc(r.id)} · ${esc(r.size)}</div>
      <span class="pill ${esc(r.state)}">${esc(r.state)}</span> <span class="mut">${r.done}/${r.tasks} done</span>
      ${r.pending.length?`<span class="pill pending">approval needed: task ${r.pending.map(esc).join(', ')}</span>`:''}`;
    d.onclick=()=>{sel=r;loadRuns();loadRun()};el.appendChild(d)}
}
async function loadRun(){
  if(!sel)return;const r=await j('/api/run?project='+encodeURIComponent(sel.project)+'&id='+encodeURIComponent(sel.id));
  if(!r||r.error){return}
  let h=`<div class="card"><b>${esc(r.title)}</b> <span class="pill ${esc(r.status.state)}">${esc(r.status.state)} / ${esc(r.status.stage)}</span>
    <div class="mut">${esc(r.project)} · ${esc(r.id)}</div>
    <table><tr><th>#</th><th>Task</th><th>Owner</th><th>Risk</th><th>State</th><th>Try</th><th>Verdict</th></tr>`;
  for(const t of r.tasks){h+=`<tr><td>${esc(t.id)}</td><td>${esc(t.title)}<div class="mut">${esc(t.summary)}</div></td><td>${esc(t.owner)}</td>
    <td>${esc(t.risk)}</td><td class="${esc(t.state)}">${esc(t.state)}</td><td>${esc(t.attempt)}</td><td class="${esc(t.verdict)}">${esc(t.verdict||'-')}</td></tr>`}
  h+='</table></div>';
  for(const t of r.tasks){
    if(t.approval&&t.approval.status==='pending'){const cmd=`devops-run --run ${r.id} approve ${t.id}`;
      h+=`<div class="card appr"><b>Approval needed · task ${esc(t.id)}</b><div>${esc(t.approval.reason)}</div>
      ${t.approval.artifact?`<div class="mut">artifact ${esc(t.approval.artifact.path)} · sha256 ${esc(t.approval.artifact.sha256.slice(0,16))}…</div>`:''}
      <pre>${esc(cmd)}</pre><button onclick="copy('${esc(cmd)}')">Copy approve command</button>
      <button onclick="copy('devops-run --run ${esc(r.id)} deny ${esc(t.id)}')">Copy deny command</button>
      <div class="mut">Run it in your own terminal after reading the plan.</div></div>`}
    if(t.handoff||t.checks||t.review){h+=`<div class="card"><b>Task ${esc(t.id)}</b>`;
      if(t.handoff){const H=t.handoff;h+=`<div><b>Handoff</b> <span class="mut">by ${esc(H.by)}, attempt ${esc(H.attempt)}</span></div>
        <pre>files: ${esc((H.files||[]).join(', '))}
commands: ${(H.commands||[]).map(c=>esc(c.cmd)+' → exit '+esc(c.exit)).join('\\n          ')}
decisions: ${esc((H.decisions||[]).join('; '))}
assumptions: ${esc((H.assumptions||[]).join('; '))}
untested: ${esc((H.untested||[]).join('; '))}</pre>`}
      if(t.checks){h+=`<div><b>Checks</b> <span class="${esc(t.checks.verdict)}">${esc(t.checks.verdict)}</span></div><pre>${t.checks.results.map(x=>esc(x.status.padEnd(5))+esc(x.check)+'  '+esc(x.target)).join('\\n')}</pre>`}
      if(t.review){h+=`<div><b>Review</b> <span class="${esc(t.review.verdict)}">${esc(t.review.verdict)}</span> <span class="mut">by ${esc(t.review.by)}</span></div>
        <pre>${(t.review.findings||[]).map(f=>esc(f.severity)+' '+esc(f.where)+': '+esc(f.issue)+' → '+esc(f.fix)).join('\\n')||'no findings'}
${(t.review.claims||[]).map(c=>'claim: '+esc(c.claim)+' → '+esc(c.result)).join('\\n')}</pre>`}
      h+='</div>'}}
  h+=`<div class="card"><b>Context</b><pre>${esc(r.context)}</pre></div>
    <div class="card"><b>Timeline</b><pre>${r.timeline.map(e=>esc(e.ts)+'  '+esc(e.actor).padEnd(18)+esc(e.event)+' '+esc(e.task||'')+' '+esc(e.verdict||e.state||e.text||'')).join('\\n')}</pre></div>
    <div class="card"><b>Router log</b><pre>${r.router_log.map(esc).join('\\n')||'—'}</pre><b>Security log</b><pre>${r.security_log.map(esc).join('\\n')||'—'}</pre></div>`;
  document.getElementById('detail').innerHTML=h}
loadRuns();setInterval(()=>{loadRuns();loadRun()},5000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'",
        )
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self.send(200, PAGE, "text/html; charset=utf-8")
        if u.path == "/api/runs":
            return self.send(200, json.dumps(runs()), "application/json")
        if u.path == "/api/run":
            q = dict(p.split("=", 1) for p in u.query.split("&") if "=" in p)
            d = run_detail(unquote(q.get("project", "")), unquote(q.get("id", "")))
            return self.send(200 if d else 404, json.dumps(d or {"error": "not found"}), "application/json")
        return self.send(404, json.dumps({"error": "not found"}), "application/json")

    def do_POST(self):
        return self.send(
            405, json.dumps({"error": "read-only dashboard; approve in your terminal"}), "application/json"
        )

    do_PUT = do_DELETE = do_PATCH = do_POST


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", action="append", help="project folder (repeatable; default: current folder)")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    PROJECTS.extend(os.path.realpath(os.path.expanduser(p)) for p in (a.project or [os.getcwd()]))
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"devops-dashboard: http://127.0.0.1:{srv.server_address[1]}  (read-only; Ctrl+C to stop)", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        srv.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
