#!/usr/bin/env python3
"""Safety hook for Claude Code (PreToolUse on Bash).

Parses the command like a shell (quotes, ;, &&, ||, |, $(...), backticks),
unwraps sudo/env/xargs/timeout/bash -c/eval/python -c, then applies per-tool rules.

  deny  = destructive (T3): blocked, the user must run it themselves
  ask   = changes real systems or may cost money (T2): Claude Code asks the human
  allow = everything else (normal Claude Code permission rules still apply)
"""

import json
import os
import re
import shlex
import sys

RANK = {"allow": 0, "ask": 1, "deny": 2}
PUNCT = set("();<>|&")
WRAPPERS = {"sudo", "doas", "env", "nohup", "time", "command", "exec", "nice", "xargs", "timeout", "stdbuf", "watch"}
WRAPPER_VALUE_FLAGS = {"-u", "-g", "-C", "-I", "-n", "-P", "-L", "-s", "-k", "-d", "-E"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
INTERPRETERS = {"python", "python3", "node", "perl", "ruby", "php"}
INFRA_TOOLS = ("terraform", "tofu", "kubectl", "helm", "aws ", "az ", "gcloud", "gsutil", "git push", "rm -", "ssh ")


# ---------- parsing helpers ----------
def tokenize(cmd):
    cmd = cmd.replace("`", " ; ").replace("\n", " ; ")  # backticks and new lines separate commands
    lx = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lx.whitespace_split = True
    try:
        return list(lx)
    except ValueError:
        return cmd.split()


def segments(tokens):
    """Split tokens into simple commands; remember which ones receive a pipe."""
    segs, cur, piped = [], [], False
    for t in tokens:
        if t and set(t) <= PUNCT:
            if cur:
                segs.append((cur, piped))
            cur, piped = [], t in ("|", "|&")
        elif t != "$":
            cur.append(t)
    if cur:
        segs.append((cur, piped))
    return segs


def unwrap(toks):
    """Drop leading VAR=val and wrapper commands (sudo, env, xargs, timeout...)."""
    i = 0
    while i < len(toks):
        t = toks[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            i += 1
        elif os.path.basename(t) in WRAPPERS:
            name = os.path.basename(t)
            i += 1
            while i < len(toks) and toks[i].startswith("-"):
                i += 2 if toks[i] in WRAPPER_VALUE_FLAGS else 1
            if name == "timeout" and i < len(toks) and re.match(r"^\d", toks[i]):
                i += 1
        else:
            break
    return toks[i:]


def positional(args, value_flags=(), bool_flags=(), generic_values=False):
    """Return non-flag words. Skip the value after flags that take one."""
    words, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if a.startswith("-") and len(a) > 1:
            if "=" in a or a in bool_flags:
                continue
            if a in value_flags or (generic_values and a.startswith("--")):
                skip = True
            continue
        words.append(a.lower())
    return words


def flags_of(args):
    return [a for a in args if a.startswith("-")]


def short_letters(args):
    return "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))


# ---------- per-tool rules: return (decision, reason) or None ----------
def r_terraform(tool, args):
    w = positional(args, value_flags={"-var", "-var-file", "-target", "-out", "-state", "-chdir"})
    sub = w[0] if w else ""
    f = flags_of(args)
    if sub == "destroy":
        return "deny", f"{tool} destroy"
    if sub == "apply" and any(x in ("-destroy", "--destroy") for x in f):
        return "deny", f"{tool} apply -destroy"
    if sub in ("apply", "import", "taint", "untaint", "force-unlock"):
        return "ask", f"{tool} {sub}"
    if sub == "state" and len(w) > 1 and w[1] in ("rm", "mv", "push", "replace-provider"):
        return "ask", f"{tool} state {w[1]}"
    if sub == "workspace" and "delete" in w:
        return "ask", f"{tool} workspace delete"
    return None


K8S_VALUE_FLAGS = {
    "-n",
    "--namespace",
    "--context",
    "--kubeconfig",
    "-l",
    "--selector",
    "-o",
    "--output",
    "-f",
    "--filename",
    "--cluster",
    "--user",
    "-c",
    "--container",
    "--as",
    "--field-selector",
    "-k",
}
K8S_CLUSTER_OBJECTS = {
    "ns",
    "namespace",
    "namespaces",
    "node",
    "nodes",
    "no",
    "pv",
    "persistentvolume",
    "persistentvolumes",
    "crd",
    "crds",
    "customresourcedefinition",
    "customresourcedefinitions",
    "clusterrole",
    "clusterrolebinding",
    "storageclass",
    "sc",
}
K8S_ASK = {
    "apply",
    "create",
    "patch",
    "replace",
    "scale",
    "edit",
    "drain",
    "cordon",
    "uncordon",
    "taint",
    "label",
    "annotate",
    "set",
    "autoscale",
    "expose",
    "run",
    "exec",
    "cp",
    "debug",
}


def r_kubectl(tool, args):
    w = positional(args, value_flags=K8S_VALUE_FLAGS)
    verb = w[0] if w else ""
    f = flags_of(args)
    if verb == "delete":
        objs = {x.split("/")[0] for x in w[1:]} | {y for x in w[1:] for y in x.split(",")}
        if objs & K8S_CLUSTER_OBJECTS or "--all" in f or "-A" in f or "--all-namespaces" in f:
            return "deny", f"{tool} delete of cluster-level objects or --all"
        return "ask", f"{tool} delete"
    if verb in K8S_ASK:
        return "ask", f"{tool} {verb}"
    if verb == "rollout" and len(w) > 1 and w[1] in ("restart", "undo", "pause", "resume"):
        return "ask", f"{tool} rollout {w[1]}"
    return None


def r_helm(tool, args):
    w = positional(args, value_flags={"-n", "--namespace", "--kube-context", "-f", "--values", "--set"})
    if w and w[0] in ("install", "upgrade", "uninstall", "delete", "rollback"):
        return "ask", f"helm {w[0]}"
    return None


AWS_GLOBAL_VALUE = {
    "--profile",
    "--region",
    "--output",
    "--query",
    "--endpoint-url",
    "--cli-read-timeout",
    "--cli-connect-timeout",
    "--color",
    "--ca-bundle",
}
AWS_READ = (
    "describe-",
    "list-",
    "get-",
    "lookup-",
    "filter-log-events",
    "tail",
    "wait",
    "help",
    "search-",
    "batch-get-",
    "validate-",
    "test-",
    "simulate-",
    "decode-",
    "generate-",
)
AWS_DESTROY_WORDS = (
    "db",
    "bucket",
    "cluster",
    "stack",
    "table",
    "vpc",
    "repository",
    "function",
    "file-system",
    "volume",
    "snapshot",
    "secret",
    "key",
    "user-pool",
    "distribution",
    "hosted-zone",
    "log-group",
    "service",
    "nat-gateway",
    "load-balancer",
    "domain",
    "queue",
    "topic",
)


def r_aws(tool, args):
    w = positional(
        args,
        value_flags=AWS_GLOBAL_VALUE,
        bool_flags={"--no-cli-pager", "--debug", "--no-verify-ssl", "--no-paginate", "--no-sign-request"},
    )
    if len(w) < 2:
        return None
    svc, op = w[0], w[1]
    f = flags_of(args)
    if svc in ("configure", "sts", "sso", "help"):
        return None
    if svc == "iam" and not op.startswith(AWS_READ):
        return "deny", f"IAM change (aws iam {op})"
    if svc == "s3":
        if op == "rb" or (op == "rm" and "--recursive" in f):
            return "deny", f"S3 destructive (aws s3 {op})"
        if op in ("rm", "cp", "mv", "sync", "mb"):
            return "ask", f"S3 write (aws s3 {op})"
        return None
    if svc == "ce":
        return "ask", "Cost Explorer API (paid, $0.01/request)"
    if svc == "logs" and op == "start-query":
        return "ask", "CloudWatch Logs Insights (paid per GB scanned)"
    if (
        op.startswith("terminate-")
        or op == "schedule-key-deletion"
        or (op.startswith("delete-") and any(x in op for x in AWS_DESTROY_WORDS))
    ):
        return "deny", f"destructive AWS call (aws {svc} {op})"
    if not op.startswith(AWS_READ):
        return "ask", f"AWS change (aws {svc} {op})"
    return None


AZ_DESTROY = {
    "group",
    "aks",
    "sql",
    "server",
    "vm",
    "vmss",
    "cosmosdb",
    "keyvault",
    "storage",
    "account",
    "mysql",
    "postgres",
    "redis",
    "webapp",
    "functionapp",
    "acr",
    "network",
    "vnet",
}


def r_az(tool, args):
    # az syntax: az <group> [<subgroup>...] <verb> --flags  -> command words end at the first flag
    w = []
    for a in args:
        if a.startswith("-"):
            break
        w.append(a.lower())
    if not w or w[0] in ("login", "logout", "version", "configure", "help"):
        return None
    if (
        "role" in w
        and any(x in w for x in ("create", "delete", "update"))
        or (w[0] == "ad" and any(x in w for x in ("create", "delete", "update", "add", "remove", "reset")))
    ):
        return "deny", "Azure identity/role change"
    if "delete" in w or "purge" in w:
        if set(w) & AZ_DESTROY:
            return "deny", f"destructive Azure delete (az {' '.join(w[:3])})"
        return "ask", f"Azure delete (az {' '.join(w[:3])})"
    if "get-credentials" in w:
        return "ask", "az aks get-credentials (changes local kubeconfig)"
    verb = w[-1]
    if verb.startswith(("list", "show", "get")) or verb in ("query", "wait", "version") or w[:2] == ["account", "show"]:
        return None
    return "ask", f"Azure change (az {' '.join(w[:3])})"


GC_BOOL = {"--quiet", "-q", "--async", "--verbosity", "--format", "--project", "--zone", "--region"}
GC_DESTROY = {
    "projects",
    "clusters",
    "instances",
    "sql",
    "buckets",
    "databases",
    "services",
    "networks",
    "disks",
    "repositories",
    "topics",
    "subscriptions",
    "functions",
}
GC_READ = {
    "list",
    "describe",
    "get-iam-policy",
    "read",
    "get-value",
    "info",
    "version",
    "list-tags",
    "get-server-config",
    "print-access-token",
}


def r_gcloud(tool, args):
    w = positional(
        args,
        value_flags={
            "--format",
            "--project",
            "--zone",
            "--region",
            "--limit",
            "--filter",
            "--freshness",
            "--verbosity",
            "--location",
        },
        bool_flags={"--quiet", "-q", "--async"},
    )
    if not w or w[0] in ("auth", "config", "version", "help", "info"):
        return None
    if any(x in w for x in ("add-iam-policy-binding", "remove-iam-policy-binding", "set-iam-policy")) or (
        "iam" in w and any(x in w for x in ("create", "delete", "update", "disable", "undelete"))
    ):
        return "deny", "GCP IAM change"
    if w[0] == "storage" and "rm" in w and ({"-r", "--recursive"} & set(flags_of(args))):
        return "deny", "gcloud storage recursive delete"
    if "delete" in w:
        if set(w) & GC_DESTROY:
            return "deny", f"destructive GCP delete (gcloud {' '.join(w[:3])})"
        return "ask", f"GCP delete (gcloud {' '.join(w[:3])})"
    if "get-credentials" in w:
        return "ask", "gcloud get-credentials (changes local kubeconfig)"
    if set(w) & GC_READ:
        return None
    return "ask", f"GCP change (gcloud {' '.join(w[:3])})"


def r_gsutil(tool, args):
    w = positional(args)
    if not w:
        return None
    if w[0] == "rb" or (w[0] == "rm" and ("r" in short_letters(args) or "--recursive" in args)):
        return "deny", f"gsutil {w[0]} destructive"
    if w[0] in ("rm", "cp", "mv", "rsync", "mb", "acl", "iam", "setmeta"):
        return "ask", f"gsutil {w[0]}"
    return None


def r_git(tool, args):
    w = positional(args, value_flags={"-C", "-c"})
    if not w:
        return None
    f = flags_of(args)
    if w[0] == "push":
        if any(
            x in ("--force", "-f", "--force-with-lease", "--mirror", "--delete", "-d") or x.startswith("--force")
            for x in f
        ) or any(x.startswith("+") or x.startswith(":") for x in w[1:]):
            return "deny", "git force-push / remote delete"
        return "ask", "git push"
    if w[0] == "reset" and "--hard" in f:
        return "ask", "git reset --hard"
    if w[0] == "clean" and "f" in short_letters(args):
        return "ask", "git clean -f"
    if w[0] in ("filter-repo", "filter-branch"):
        return "ask", f"git {w[0]} (rewrites history)"
    return None


def r_gh(tool, args):
    w = positional(args, value_flags={"-R", "--repo", "-X", "--method", "-f", "-F", "--field"})
    if len(w) < 1:
        return None
    if w[:2] == ["repo", "delete"]:
        return "deny", "gh repo delete"
    pair = " ".join(w[:2])
    if pair in (
        "workflow run",
        "pr merge",
        "release create",
        "release delete",
        "secret set",
        "secret delete",
        "variable set",
        "variable delete",
        "run rerun",
        "repo edit",
        "repo archive",
    ):
        return "ask", f"gh {pair}"
    if w[0] == "api":
        m = [args[i + 1].upper() for i, a in enumerate(args[:-1]) if a in ("-X", "--method")]
        if m and m[0] != "GET":
            return "ask", f"gh api {m[0]}"
    return None


def r_docker(tool, args):
    w = positional(args)
    pair = " ".join(w[:2])
    if (
        w
        and w[0] == "push"
        or pair
        in (
            "system prune",
            "volume rm",
            "volume prune",
            "image prune",
            "builder prune",
            "network prune",
            "container prune",
        )
    ):
        return "ask", f"docker {pair or w[0]}"
    return None


ROOTISH = {
    "/",
    "/*",
    "~",
    "~/",
    "~/*",
    "$home",
    "${home}",
    "*",
    ".",
    "..",
    "/etc",
    "/usr",
    "/var",
    "/home",
    "/boot",
    "/root",
    "/bin",
    "/lib",
    "/opt",
    "/srv",
}


def r_rm(tool, args):
    letters = short_letters(args).lower()
    recursive = "r" in letters or "--recursive" in args
    force = "f" in letters or "--force" in args
    if "--no-preserve-root" in args:
        return "deny", "rm --no-preserve-root"
    targets = {a.lower().rstrip("/") or "/" for a in args if not a.startswith("-")}
    if recursive and force and targets & ROOTISH:
        return "deny", "recursive delete of root/home/system path"
    return None


def r_misc(tool, args):
    if tool == "dd" and any(a.startswith("of=/dev/") for a in args):
        return "deny", "dd to a device"
    if tool.startswith("mkfs") or tool in ("fdisk", "parted", "wipefs"):
        return "deny", f"{tool} (disk format/partition)"
    if tool == "find" and "/" in args and ("-delete" in args or "rm" in args):
        return "deny", "find / with delete"
    if tool in ("chmod", "chown") and "/" in args and ("-R" in args or "--recursive" in args):
        return "deny", f"recursive {tool} on /"
    if tool in ("shutdown", "reboot", "halt", "poweroff", "init"):
        return "ask", tool
    if tool in ("ssh", "scp", "sftp") or (tool == "rsync" and any(":" in a for a in args if not a.startswith("-"))):
        return "ask", f"remote access ({tool})"
    if tool in ("curl", "wget") and any(a.upper() in ("-XDELETE", "DELETE") for a in args):
        return "ask", f"{tool} DELETE request"
    deploy = {
        "cdk": ("deploy", "destroy"),
        "pulumi": ("up", "destroy"),
        "serverless": ("deploy", "remove"),
        "sls": ("deploy", "remove"),
        "sam": ("deploy", "delete"),
        "amplify": ("publish", "delete"),
        "argocd": ("sync", "delete"),
        "flux": ("reconcile", "uninstall"),
    }
    if tool in deploy:
        w = positional(args)
        ask_verb, deny_verb = deploy[tool]
        if deny_verb in w:
            return "deny", f"{tool} {deny_verb}"
        if ask_verb in w or (tool == "amplify" and "push" in w):
            return "ask", f"{tool} {ask_verb}"
    return None


def r_kind(tool, args):
    w = positional(args)
    if w[:1] == ["delete"]:
        return "ask", "kind delete (removes a local cluster)"
    return None


RULES = {
    "kind": r_kind,
    "terraform": r_terraform,
    "tofu": r_terraform,
    "terragrunt": r_terraform,
    "kubectl": r_kubectl,
    "oc": r_kubectl,
    "helm": r_helm,
    "aws": r_aws,
    "az": r_az,
    "gcloud": r_gcloud,
    "gsutil": r_gsutil,
    "git": r_git,
    "gh": r_gh,
    "docker": r_docker,
    "podman": r_docker,
    "rm": r_rm,
}


# ---------- inline code (python -c, node -e ...) ----------
RAW_DENY = [
    r"\b(terraform|tofu)\b[^\n'\"]*\bdestroy\b",
    r"\bkubectl\b[^\n'\"]*\bdelete\b[^\n'\"]*\b(ns|namespace|node)s?\b",
    r"\brm\s+-[a-z]*r[a-z]*f[a-z]*\s+(/|~)",
    r"\bgit\s+push\b[^\n'\"]*(--force|\s-f\b)",
    r"\baws\s+iam\s+(create|delete|attach|put|update)-",
    r"\bshutil\.rmtree\(\s*['\"](/|~)",
]


def raw_scan(code):
    for pat in RAW_DENY:
        if re.search(pat, code):
            return "deny", "inline script runs a destructive command"
    if any(t in code for t in INFRA_TOOLS):
        return "ask", "inline script runs an infrastructure tool"
    return None


# ---------- main classification ----------
def worst(a, b):
    return a if RANK[a[0]] >= RANK[b[0]] else b


SECRET_PATHS = re.compile(
    r"(\.aws/(credentials|config)|\.ssh/id_|\.ssh/.*\.pem|\.kube/config|\.claude/\.credentials|"
    r"\.config/gcloud|\.azure/|(^|[\s/@'\"])\.env\b|/etc/shadow|\.netrc|\.docker/config\.json|"
    r"\.git-credentials|id_rsa|id_ed25519)"
)
NET_TOOL_NAMES = {
    "curl",
    "wget",
    "nc",
    "ncat",
    "netcat",
    "scp",
    "sftp",
    "rsync",
    "ftp",
    "telnet",
    "socat",
    "http",
    "https",
}
UPLOAD = re.compile(
    r"(\s-d\s*@|--data(-binary|-raw|-urlencode)?\s*[=\s]?@|\s-F\s*\S*=@|\s-T\s|--upload-file|--post-file)"
)


HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1([^\n]*)\n(.*?)\n[ \t]*\2[ \t]*(?=\n|$)", re.S)


def split_heredocs(cmd):
    """Return (command without heredoc bodies, bodies fed to a shell/interpreter as code, other bodies).
    Text written by `cat <<EOF > file` is data; text fed to `bash <<EOF` or `python3 - <<EOF` is code."""
    code_bodies = []

    def repl(m):
        line_start = cmd.rfind("\n", 0, m.start()) + 1
        head = cmd[line_start : m.start()]
        words = [os.path.basename(w) for w in re.findall(r"[^\s|;&]+", head)]
        last_cmd = next((w for w in reversed(words) if not w.startswith("-") and w not in ("<", ">")), "")
        if last_cmd in SHELLS or last_cmd in INTERPRETERS or (words and words[0] in SHELLS | INTERPRETERS):
            code_bodies.append((last_cmd, m.group(4)))
        return "<<" + m.group(2) + m.group(3)

    return HEREDOC.sub(repl, cmd), code_bodies


APPROVAL_WRITE = re.compile(
    r"(>|\btee\b|\bsed\s+-i|\bcp\b|\bmv\b|\brm\b|\btruncate\b|\bdd\b|\bpython|\bperl\b|\bjq\b.*>)"
)


def run_record_rule(tool, args):
    """Approvals are human-only; run-record files change only through devops-run."""
    script = os.path.basename(args[0]) if tool in INTERPRETERS and args else ""
    if tool == "devops-run" or script == "devops_run.py":
        words = [a for a in (args if tool == "devops-run" else args[1:]) if not a.startswith("-")]
        if words and words[0] in ("approve", "deny") or any(w in ("approve", "deny") for w in words[:3]):
            return "deny", "approvals must be given by a human in their own terminal or the dashboard"
    if tool == "devops-learn" or script == "devops_learn.py":
        words = [a for a in (args if tool == "devops-learn" else args[1:]) if not a.startswith("-")]
        if words and words[0] in ("accept", "reject", "forget"):
            return "deny", "playbook decisions are human-only (run devops-learn in your own terminal)"
    if (tool == "devops-lab" or script == "devops_lab.py") and "down" in args:
        return "ask", "devops-lab down deletes the local practice cluster"
    return None


def classify(cmd, depth=0):
    result = ("allow", "")
    if depth > 4:
        return "ask", "deeply nested command"
    cmd, code_bodies = split_heredocs(cmd)
    if (
        re.search(r"\.devops/runs/.*(approval|review|handoff|checks)\.json|\brun\.json\b|\.devops/learning/", cmd)
        and APPROVAL_WRITE.search(cmd)
        and not re.search(r"devops[-_](run|learn)", cmd)
    ):
        return "deny", "run-record files change only through devops-run (no direct edits)"
    for tool, body in code_bodies:
        verdict = classify(body, depth + 1) if tool in SHELLS or tool == "" else (raw_scan(body) or ("allow", ""))
        result = worst(result, verdict)
    if result[0] == "deny":
        return result
    # credential exfiltration: judged per pipeline, only when a network tool actually runs in it
    if re.search(r">\s*/dev/(tcp|udp)/", cmd) and SECRET_PATHS.search(cmd):
        return "deny", "possible credential exfiltration (secret file to /dev/tcp)"
    pipelines, cur = [], []
    for toks, piped in segments(tokenize(cmd)):
        if not piped and cur:
            pipelines.append(cur)
            cur = []
        cur.append(unwrap(toks))
    if cur:
        pipelines.append(cur)
    for pipe in pipelines:
        tools = {os.path.basename(s[0]).lower() for s in pipe if s}
        text = " " + " ".join(" ".join(s) for s in pipe)
        if tools & NET_TOOL_NAMES or "/dev/tcp/" in text:
            if SECRET_PATHS.search(text):
                return "deny", "possible credential exfiltration (secret file + network tool)"
            if UPLOAD.search(text):
                result = worst(result, ("ask", "uploads a local file to the network"))
    for inner in re.findall(r"\$\(([^()]*)\)", cmd):  # $(...) inside quotes
        result = worst(result, classify(inner, depth + 1))
    for toks, piped in segments(tokenize(cmd)):
        toks = unwrap(toks)
        if not toks:
            continue
        tool, args = os.path.basename(toks[0]).lower(), toks[1:]
        rr = run_record_rule(tool, args)
        if rr:
            return rr
        if tool in SHELLS:
            code = next(
                (
                    args[i + 1]
                    for i, a in enumerate(args[:-1])
                    if a.startswith("-") and not a.startswith("--") and "c" in a
                ),
                None,
            )
            if code is not None:
                result = worst(result, classify(code, depth + 1))
            elif piped:
                result = worst(result, ("ask", f"piping data into {tool} (runs unseen commands)"))
            continue
        if tool == "eval":
            result = worst(result, classify(" ".join(args), depth + 1))
            continue
        if tool in INTERPRETERS:
            code = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-c", "-e", "-r")), None)
            if code:
                result = worst(result, raw_scan(code) or ("allow", ""))
            elif piped:
                result = worst(result, ("ask", f"piping data into {tool}"))
            continue
        rule = RULES.get(tool, r_misc)
        verdict = rule(tool, args) or (r_misc(tool, args) if rule is not r_misc else None)
        if verdict:
            result = worst(result, verdict)
        if result[0] == "deny":
            break
    return result


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if data.get("tool_name") != "Bash":
        sys.exit(0)
    cmd = (data.get("tool_input") or {}).get("command", "")
    decision, why = classify(cmd)
    if decision == "allow":
        sys.exit(0)
    reason = (
        f"cloud-devops-agents blocked: {why}. Destructive actions must be run by the user."
        if decision == "deny"
        else f"cloud-devops-agents: approval needed - {why} (changes real systems or may cost money)."
    )
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
