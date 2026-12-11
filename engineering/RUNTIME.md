# Peon runtime

Hermes is the sole active agent runtime. Its interactive engineering skills and the independent PLE baseline/candidate entries have distinct roles; the generation-only experiment is not the entire interactive profile.

- Shared trace journal: `tools/trace_journal.py`.
- Debugger: `tools/harness_debugger.py`.
- Evaluation: `tools/ple_eval.py`; reproducible candidate packaging via `tools/build_peon_candidate.py`.
- Engineering validation: active profile's deterministic workflow/verification helpers and evaluator-only `tools/engineering_fixture.py`.

Use the official evaluation runner for new benchmark experiments. Historical results and logs remain in place. Offline archives are not runtime dependencies and must never be shipped with solver entries.

Verification from repository root: `python3 -B -m unittest discover -s tests -q`. See `tools/HARNESS_TRACE_PROTOCOL.md`, `tools/PLE_EVALUATION.md`, and `engineering/EXPERIMENT_RESULT.md`.
