#!/usr/bin/env python3
"""Phase 9 verification wiring: detection, policy file, cluster safety. Tools that are missing are SKIP, never PASS."""

import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import run_checks as rc  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "skills")
fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


chart = os.path.join(FIX, "helm-charts", "web")
play = os.path.join(FIX, "ansible-playbooks", "site.yml")
tmpl = os.path.join(chart, "templates", "deployment.yaml")

check("ansible playbook detected", rc.is_ansible(play))
check(
    "k8s manifest is not ansible",
    not rc.is_ansible(os.path.join(FIX, "gitops-delivery", "clusters", "prod", "web-app.yaml")),
)
check("helm chart found from a template file", rc.helm_chart_dirs([tmpl]) == [os.path.relpath(chart)])
check("policy file shipped", os.path.isfile(os.path.join(rc.POLICIES, "workload-security.rego")))

res = rc.run([tmpl, os.path.join(chart, "Chart.yaml"), os.path.join(chart, "values.yaml")])
names = {r["check"] for r in res}
check(
    "helm template not checked as a raw manifest",
    not any(r["check"].startswith("kubeconform") and r["target"] == tmpl for r in res),
)
check("chart gets helm checks (or SKIP)", any(n.startswith("helm") for n in names))
if not shutil.which("helm"):
    check("missing helm is SKIP, not PASS", any(r["check"] == "helm" and r["status"] == "SKIP" for r in res))

res = rc.run([play])
check("ansible-lint runs or SKIPs on a playbook", any(r["check"] == "ansible-lint" for r in res))
if shutil.which("ansible-lint"):
    check(
        "ansible-lint flags shell + missing names",
        any(r["check"] == "ansible-lint" and r["status"] == "FAIL" for r in res),
    )

cfn = os.path.join(FIX, "aws-cloudformation-cdk", "stack.yaml")
check("CloudFormation template detected", rc.is_cfn(cfn) and not rc.is_k8s(cfn))
res = rc.run([cfn])
check(
    "CloudFormation gets cfn-lint (or SKIP) + checkov",
    {"cfn-lint", "checkov:cloudformation"} <= {r["check"] for r in res},
)
if shutil.which("checkov"):
    check(
        "checkov flags the planted CloudFormation problems",
        any(r["check"] == "checkov:cloudformation" and r["status"] == "FAIL" for r in res),
    )

# --cluster never touches a non-kind context
orig = rc.kind_context
rc.kind_context = lambda: None
res = rc.run([], cluster=True)
check(
    "--cluster without a kind-* context is SKIP",
    any(r["check"] == "k8s server dry-run" and r["status"] == "SKIP" for r in res),
)
rc.kind_context = orig

if shutil.which("conftest"):
    bad = os.path.join(FIX, "gitops-delivery", "apps", "web", "base")
    out = subprocess.run(
        ["conftest", "test", "--policy", rc.POLICIES, bad], capture_output=True, text=True, check=False
    )
    check("conftest policy flags the insecure base deployment", out.returncode != 0 and "non-root" in out.stdout)
else:
    print("SKIP conftest policy (conftest not installed)")

p = subprocess.run(
    [sys.executable, os.path.join(ROOT, "scripts", "devops_lab.py"), "status"],
    capture_output=True,
    text=True,
    check=False,
)
check("devops-lab status runs without a cluster", p.returncode == 0 and "kind" in p.stdout)

print("verification: all passed" if not fails else f"verification: {fails} failed")
sys.exit(1 if fails else 0)
