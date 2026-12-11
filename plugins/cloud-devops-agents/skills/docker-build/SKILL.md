---
name: docker-build
description: Write, review or fix Dockerfiles and container images - small, secure, reproducible builds; lint and scan for free. Use for "containerize this app", "fix my Dockerfile", "make the image smaller/safer".
---
# Docker build

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## Write / fix

- Pin base image tag (and digest for prod); prefer `-slim`, `-alpine` or distroless.
- Multi-stage: build tools in stage 1, only runtime artifacts in the final stage.
- Order layers for cache: copy lockfiles → install deps → copy source.
- `RUN apt-get update && apt-get install -y --no-install-recommends ... && rm -rf /var/lib/apt/lists/*` in one layer.
- Run as non-root (`USER 10001`), `WORKDIR`, explicit `EXPOSE`, exec-form `CMD`/`ENTRYPOINT`, `HEALTHCHECK` where useful.
- Never `COPY` secrets or `.env`; add `.dockerignore` (.git, node_modules, .env, *.pem, tests).
- No `ADD` for remote URLs; no `latest` tags; never pipe a downloaded script into a shell.

## Check (free)

1. `hadolint Dockerfile`
2. `checkov -f Dockerfile --framework dockerfile --quiet --compact`
3. `docker build -t app:test .` then `docker image ls app:test` (size) and, if installed, `trivy image --severity HIGH,CRITICAL app:test`.

`docker push`, `docker system prune` need the user's approval: ask before running them.
