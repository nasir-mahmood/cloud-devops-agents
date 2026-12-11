# Token benchmark (before / after lean mode)

Goal: measure real usage for the same task, not guess. Uses `devops-tokens` (`scripts/token_report.py`), which reads Claude Code's local transcripts.

## Baseline (v0.5.0 run you already did)

Your earlier "fix the Dockerfile" runs are still in the transcripts (kept 30 days by default):

```bash
devops-tokens --hours 48 --project ~/devops-lab/gate2 > ~/before.txt; cat ~/before.txt
```

## After (v0.6.0)

1. Reset the lab: `./install.sh --lab` (recreates `~/devops-lab`).
2. `cd ~/devops-lab/gate2 && claude`, then `/model sonnet`.
3. Ask: `fix the Dockerfile in docker-build/` → expect the **light** size: no subagents, `devops-checks` PASS.
4. `/exit`, then:

```bash
devops-tokens --session latest > ~/after-light.txt; cat ~/after-light.txt
```

5. Optional full-size comparison: new session, ask
   `/cloud-devops-agents:orchestrate full review of docker-build/ and gitops-delivery/ with independent QA`
   then `devops-tokens --session latest > ~/after-full.txt`.

## Compare

- Look at the **TOTAL** row and the per-model rows (`weighted` is a rough input-token equivalent; compare only runs on the same models).
- Expected direction: fewer subagent rows (light uses none), main session on Sonnet instead of Opus, smaller cache reads per request.
- Record results in `.devops/test-gate-2.md`: before / after weighted totals and % change.
