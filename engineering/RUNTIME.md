# Peon runtime

Hermes is the sole active agent runtime. Its interactive engineering skills and the independent PLE baseline/candidate entries have distinct roles; the generation-only experiment is not the entire interactive profile.

- Shared trace journal: `tools/trace_journal.py` (same schema as earlier Pi logs).
- Debugger: `tools/harness_debugger.py`; historical `--direct-log` imports remain supported without Pi.
- Evaluation: `tools/ple_eval.py`; reproducible candidate packaging via `tools/build_peon_candidate.py`.
- Engineering validation: active profile's deterministic workflow/verification helpers and evaluator-only `tools/engineering_fixture.py`.

Pi's standalone execution harness and duplicate workflow helpers are retired. The former direct local runner is retired too; use the existing official evaluation runner for new benchmark experiments. Historical results and logs remain in place. The local archive at `/home/han/projects/peon-retired-pi-20261210` contains the original `my-harness/` tree (including nested Git history and uncommitted changes) and `run_direct.py` as they existed before retirement. Archive contents are not runtime dependencies; do not ship them with solver entries.

Verification from repository root: `python3 -B -m unittest discover -s tests -q`. See `tools/HARNESS_TRACE_PROTOCOL.md`, `tools/PLE_EVALUATION.md`, and `engineering/EXPERIMENT_RESULT.md`.
