#!/usr/bin/env python3
"""devops-lab: a free local Kubernetes practice cluster (kind in Docker) for real verification.

  devops-lab up        create the 'devops-lab' kind cluster (1 node) and switch kubectl to it
  devops-lab status    show the cluster, context and which verification tools are installed
  devops-lab down      delete the cluster (human: agents are asked first)

With the cluster up, `devops-checks --cluster <files>` adds a server-side dry-run
(`kubectl apply --dry-run=server`) on the kind-* context only. Nothing is ever applied for real,
and no other kubectl context is touched.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys

NAME = "devops-lab"
CTX = f"kind-{NAME}"
TOOLS = ("docker", "kind", "kubectl", "helm", "kubeconform", "conftest", "trivy", "ansible-lint", "checkov", "hadolint")


def sh(cmd: list[str], timeout: int = 600) -> tuple[int, str]:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return p.returncode, (p.stdout + p.stderr).strip()


def need(*tools: str) -> None:
    missing = [t for t in tools if not shutil.which(t)]
    if missing:
        sys.exit(
            f"devops-lab: missing {', '.join(missing)} - run ./install.sh --k8s-tools (Docker: install it yourself)"
        )


def exists() -> bool:
    code, out = sh(["kind", "get", "clusters"])
    return code == 0 and NAME in out.split()


def up() -> int:
    need("docker", "kind", "kubectl")
    if exists():
        print(f"{NAME} already running")
    else:
        print(f"creating {NAME} (first time pulls the node image, ~1-2 min)...")
        code, out = sh(["kind", "create", "cluster", "--name", NAME, "--wait", "90s"], timeout=900)
        if code != 0:
            print(out[-2000:])
            return 1
    sh(["kubectl", "config", "use-context", CTX])
    print(f"ok: kubectl context is {CTX}. Verify with: devops-checks --cluster <k8s files>")
    return 0


def down() -> int:
    need("kind")
    if not exists():
        print(f"{NAME} is not running")
        return 0
    code, out = sh(["kind", "delete", "cluster", "--name", NAME])
    print(out or f"{NAME} deleted")
    return code


def status() -> int:
    for t in TOOLS:
        print(f"  {'ok  ' if shutil.which(t) else 'MISSING'} {t}")
    if shutil.which("kind") and shutil.which("docker"):
        print(f"cluster {NAME}: {'running' if exists() else 'not running'}")
    if shutil.which("kubectl"):
        code, ctx = sh(["kubectl", "config", "current-context"])
        print(f"kubectl context: {ctx if code == 0 else 'none'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="devops-lab", description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("up", "down", "status"))
    a = ap.parse_args()
    return {"up": up, "down": down, "status": status}[a.command]()


if __name__ == "__main__":
    sys.exit(main())
