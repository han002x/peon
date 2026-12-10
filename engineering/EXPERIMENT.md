# Generation-only experiment v1

Hypothesis: source-driven decomposition and early complete candidate construction
improve independently assessed engineering correctness under the same budget.
A: official Hermes Neon starter. B: A + generic solution-generation guidance.
No changes to model, effort, tools, wrappers, resource limits or judge across arms.
Local development fixture: civilian estimate. Local held-out fixture: same public
contract with new values and an unavailable rate; references never enter the solver.
Official pilot: engineers-estimate-check, if its authorized inputs and scope are
permitted. Pilot is diagnostic, not confirmatory.
Before additional paid runs, record the exact permitted public task IDs for a
small development subset and disjoint holdout subset, at least three tasks each
if budget permits. Freeze before inspecting scores. Repeat each arm three times
at concurrency one where affordable. Alternate A/B ordering by repeat when feasible.
Same kit commit, dataset revision, model and effort, judge endpoint/model and
resource/dependency settings. Record public provenance without secret values.
Primary measure: independently assessed task score and complete delivery.
Guardrails: no new false acceptances on known-bad fixtures; no unsupported
completion; no increased missing-deliverable or infrastructure-failure rate.
Report per-task deltas, replicate variability, runtime and token coverage.
Suggested exploratory promotion threshold: +0.05 absolute mean score on the
predeclared holdout, with no guardrail regression and all runs measured.
This threshold is a proposed decision rule, not statistical significance.
A single pilot or partial/unmatched comparison cannot establish improvement.
If evidence is insufficient, retain baseline and extend evaluation only with
approval. Do not tune on holdout; a revised method requires a fresh holdout.

## Frozen offline preflight (2026-12-10)

- Kit: `5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2`.
- Baseline: `5217567fec65c522ffd74ec78b3a8625ab16b2bc`; clean.
- Four prior evaluation attempts have no final result. No scored baseline.
- Docker daemon reachable, Harbor 0.20.0, Windows host has only 6.8 GB free, proxy port 4000 not reachable. Paid/build-heavy work blocked pending free space, working proxy, model/judge access and budget approval.
- Pinned kit lists Neon. Confirm current live eligibility and rule compliance before any actual official run; current web guide and pinned kit model lists may differ.
- No paid runs authorized or started. Judge, exact holdout split, dataset revision and budget to be frozen before scoring.
