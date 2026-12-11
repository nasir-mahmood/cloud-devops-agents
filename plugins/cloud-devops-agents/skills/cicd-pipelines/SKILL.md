---
name: cicd-pipelines
description: Create, fix, speed up or harden CI/CD pipelines for any stack (Node, Python, Go, Java, .NET, Docker, static sites) on GitHub Actions, GitLab CI, Jenkins or Azure DevOps. Use for "add CI", "create a deploy pipeline", "my CI is failing", "make CI faster/safer".
---
# CI/CD pipelines

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## 1. Detect the stack (read-only)

| File found | Stack | Build/test commands |
|---|---|---|
| package.json | Node | clean install from the lockfile, then the test and build scripts (pnpm/yarn if the lockfile says so) |
| pyproject.toml / requirements.txt | Python | install the pinned requirements or the project with pip, then `pytest` |
| go.mod | Go | `go build ./...`, `go test ./...` |
| pom.xml / build.gradle | Java | `mvn -B verify` / `./gradlew build` |
| *.csproj /*.sln | .NET | `dotnet restore`, `dotnet test` |
| Dockerfile | Container | `docker build`; push only on main |

Also read existing `.github/workflows/*`, `.gitlab-ci.yml`, README and scripts — reuse what exists.

## 2. Create a pipeline (GitHub Actions default)

- `ci.yml`: on `pull_request` + push to `main`: install (with cache), lint, test, build.
- Matrix only if the project supports several versions.
- `deploy.yml` only if asked: trigger on `main` or tags, `environment: production` with required reviewers, deploy target from the user (AWS via OIDC `aws-actions/configure-aws-credentials` + `role-to-assume`; container registry; GitHub Pages; etc.).
- GitLab: same stages in `.gitlab-ci.yml` (`stages: [lint, test, build, deploy]`, `when: manual` for deploy, `rules:` instead of `only/except`, protected variables, OIDC `id_tokens:` for cloud auth).
- Jenkins (only if the repo already uses it): declarative `Jenkinsfile` with `pipeline { agent … stages { … } post { always { junit … } } }`, `options { timeout(time: 30, unit: 'MINUTES'); disableConcurrentBuilds() }`, credentials via `withCredentials` (never `echo` them), `input` step before deploy, pin the agent image.
- Azure DevOps: `azure-pipelines.yml` with `trigger`/`pr`, `stages → jobs → steps`, `timeoutInMinutes`, service connections with workload identity federation (no secrets), deployment `environment:` with approvals and checks, variable groups linked to Key Vault.

## 3. Fix a failing pipeline

1. `gh run list --limit 5`, then `gh run view <id> --log-failed | tail -100`
2. Classify: code/test · dependency/lockfile · cache · permissions/secrets · runner/image · YAML syntax · flaky.
3. Smallest fix; explain the cause in one line. Reproduce locally if possible (same command as the failing step).

## 4. Always apply (hardening)

- Top-level `permissions: contents: read`; widen per job only as needed.
- No long-lived cloud keys: use OIDC. Secrets only via `${{ secrets.X }}`, never echoed.
- `timeout-minutes` on every job; `concurrency` with `cancel-in-progress: true` for CI.
- Dependency caching (`actions/setup-node` `cache:`, `setup-python` `cache: pip`, etc.).
- Pin third-party actions (major tag at least; commit SHA for strict security) and add `.github/dependabot.yml` for `github-actions`.
- Deploy jobs: only from `main`/tags, behind an environment with approval.

## 4b. Concurrency checks (free race detectors)

Rare thread-safety bugs slip past tests and AI review alike. If the code uses threads, goroutines or async workers, add a **separate** CI job (it's slower, so run it on PRs to `main` or nightly):

| Stack | Job command | Notes |
|---|---|---|
| Go | `go test -race -count=3 ./...` | Several times slower and uses more memory; if it complains about cgo, set `CGO_ENABLED=1` |
| C / C++ | build with `-fsanitize=thread -g -O1`, then run the tests | ThreadSanitizer; can't be combined with AddressSanitizer in the same build |
| Rust | `cargo +nightly miri test` (UB and data races in `unsafe`); `loom` tests for lock-free code | Miri is slow: run it on the crates that use `unsafe` or atomics |
| Java / Kotlin | SpotBugs (multithreaded-correctness detectors); jcstress for lock-free classes | jcstress needs its own small test harness |

Rules: a race report fails the build (never `continue-on-error`). A test that fails "sometimes" may be a race: investigate it, don't just retry. Keep the job's logs as an artifact.

## 5. Validate and hand over

- Checks: actionlint + checkov for GitHub workflows, checkov for `.gitlab-ci.yml` and `azure-pipelines.yml`. For GitLab also use the project's CI Lint page; for Jenkins, the server's `pipeline-model-converter/validate` endpoint (needs the user's Jenkins access).
- Tell the user: secrets/variables to add, environment to create, and how to trigger a test run.
- Cost note: public repos run free; private repos on the free plan get 2,000 minutes/month.
