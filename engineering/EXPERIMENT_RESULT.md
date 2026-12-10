# Generation-only experiment v1 — implementation checkpoint

Status: **offline validation passed; live comparison blocked; no promotion decision**.

## Provenance

| Item | Actual value |
|---|---|
| Kit commit | `5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2` |
| Baseline entry | `output/ple-eval/entries/hermes-neon` |
| Baseline commit | `5217567fec65c522ffd74ec78b3a8625ab16b2bc` |
| Baseline tree | `10cd9fd09d47da06569bbf0b56d9a29653f67b36` |
| Candidate entry | `output/ple-eval/entries/peon-neon-generation-v1` |
| Candidate commit | `5b33c4113d6b62799f0b12bcbb43cafc20b2d693` |
| Candidate parent tree | `10cd9fd09d47da06569bbf0b56d9a29653f67b36` (matches baseline) |
| Declared model | `google-cloud/gemini-4-neon` |
| Resource settings | Unchanged pinned starter |
| Judge and actual dataset revision | Not established for a live comparable run |

The candidate changes exactly `serve.py`, `submission.yaml` and `solution_guidance.py`. Guidance applies only to permitted civilian engineering; tools, model, time budget, relay and task isolation are unchanged. No evaluator or reference answers were shipped. Both entries are clean and the pinned kit validates their manifests (`egress none`). This is not a live build, model access, MCP, cancellation or scored check.

## Offline evidence

- Phase A: experiment protocol recorded in `engineering/EXPERIMENT.md`; preflight established the baseline and infrastructure status.
- Phase B: eight fixture tests pass, including actual CLI subprocess checks of good, erroneous and duplicate-key JSON artifacts. Cases exercise compensated line errors, missing inputs, currency, missing rows, nonfinite observations and malformed answers. These are designed controls, not AI-generated outputs.
- Phase C: guidance and candidate builder tests pass. Actual independent candidate was generated and verified against the baseline parent tree.
- Phase D (offline): project regression suite 78/78 passed (includes the 10 new fixture/guidance/builder tests and existing PLE evaluation tests); workflow helper suite 30/30, verification suite 19/19, unchanged Pi suite 13/13 passed. All new production behavior was tested RED before GREEN. No benchmark points are implied by these counts.
- Both proposed pilot commands returned valid plans with identical model, task ID, repetition and concurrency plus `--no-export`; `--execute` not supplied.

## Live-evaluation blockers

- WSL Docker daemon reachable, Harbor 0.20.0 installed, but Windows C: physical free space only 6.8 GB (99% used); logical WSL free space is not adequate evidence of host storage capacity.
- `http://localhost:4000/health/liveliness` failed to connect (HTTP code 000).
- Neither paid model/judge access, budget nor official current eligibility has been verified. Pinned kit accepts Neon; confirm current rules and eligible models before spending.
- Four earlier attempted Neon run directories contain no final results. Neither new pilot was executed. No independent matched local solver trial was run. No score, runtime or token delta, failure rate, false acceptance rate on live model answers or promotion conclusion can be computed.

## Resume sequence

1. Preserve existing attempts. Free sufficient Windows host space without deleting unrelated data, then use `tools/PLE_EVALUATION.md` for authorized proxy and model/judge checks. Confirm budget and current rules before starting. Do not run expensive builds with current host disk headroom.
2. Freeze actual judge, dataset revision, resource settings and eligible task scope. Run the official `kit check` for each matched entry after authorization.
3. Re-preview the paired pilot (below); append `--execute` only after prerequisites and spending are authorized. If a run becomes interrupted, use a fresh directory for an authorized retry.

```sh
python3 -m tools.ple_eval run output/ple-eval/entries/hermes-neon --out output/ple-eval/runs/generation-v1-pilot-a --tasks engineers-estimate-check --repeat 1 --trials 1 --env-file ple-kit/local.env
python3 -m tools.ple_eval run output/ple-eval/entries/peon-neon-generation-v1 --out output/ple-eval/runs/generation-v1-pilot-b --tasks engineers-estimate-check --repeat 1 --trials 1 --env-file ple-kit/local.env
```

4. Compare only actual compatible final official `results.json` files. A pilot is diagnostic, not evidence of general improvement. Run predeclared independent repetitions and disjoint holdout only within approved budget, using the frozen protocol.
5. Phase E: retain baseline; create the failure review and choose the next generic solution-generation intervention only after authorized measured evidence. No failure diagnosis or promotion is inferred from a blocked or unmeasured run.
