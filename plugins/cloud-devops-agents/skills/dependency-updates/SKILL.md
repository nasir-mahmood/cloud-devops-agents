---
name: dependency-updates
description: Update and pin dependencies safely - base images, GitHub Actions, Terraform providers/modules, Helm charts, language packages - with Renovate/Dependabot config and one reviewable change at a time. Use for "update dependencies", "pin versions", "set up Dependabot/Renovate", "fix a vulnerable package".
---
# Dependency updates

> **In this edition the user runs the scanners.** Don't run or install third-party scanners or local clusters (hadolint, checkov, trivy, tflint, kubeconform, conftest, actionlint, gitleaks, ansible-lint, cfn-lint, cfn-guard, cdk-nag, promtool, kind) yourself. Give the user the exact commands below to run on their machine and use the output they paste back; until then those checks are SKIPPED, never PASS. `terraform`, `helm`, `kubectl`, `docker`, `git` and the cloud CLIs are used as usual, with the user's permission.

## Pin first

| Kind | Pin as |
|---|---|
| Container base image | `image:tag@sha256:<digest>` for prod; at least an exact tag |
| GitHub Actions | full commit SHA + `# vX.Y.Z` comment |
| Terraform | `required_version`; providers `~> X.Y`; commit `.terraform.lock.hcl`; modules `?ref=vX.Y.Z` or a registry `version` |
| Helm chart deps | exact `version` in `Chart.yaml` + `Chart.lock` |
| npm / pip / go | lockfile committed (`package-lock.json`, `poetry.lock`/`requirements.txt` with hashes, `go.sum`); CI installs strictly from the lockfile |

## Update safely

1. One dependency, or one group of related ones, per change. Read the release notes and changelog for breaking changes.
2. Patch and minor versions in a group; majors on their own, with the migration steps written down.
3. Check the digest or SHA really belongs to the tag (`git ls-remote <repo> refs/tags/<tag>`, `docker buildx imagetools inspect <image:tag>`).
4. Run the project's tests; give the user the scanner commands to run (for images, `trivy image <name>`).
5. Rollback is reverting the change. Say so in the handoff.

## Automate (free)

- Dependabot: `.github/dependabot.yml` with `package-ecosystem` entries (github-actions, docker, npm, pip, terraform), a `schedule.interval: weekly` and `groups` for minor/patch.
- Or Renovate: `renovate.json` with `extends: ["config:recommended"]`, `pinDigests: true` for docker and actions, and `minimumReleaseAge: "3 days"`.

## Never

Float to `latest`, `main` or `*`. Never update without a lockfile, or mix a dependency update with feature changes.
