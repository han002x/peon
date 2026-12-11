# External engineering harness evaluation

Use when the user is developing or comparing engineering harnesses, not when solving the engineering tasks. Apply the safety boundaries to any evaluation scope. Use authorized benign engineering fixtures. Do not create offensive, violent or biological dual-use workflows. Keep benchmark-specific development and grading resources outside the solver.

## 1. Establish ground truth and comparison design

Read the official benchmark rules, leaderboard, submission and grading docs. Distinguish published benchmark averages, the user's local gate coverage and actual official dev scores. Test the generic harness against independently known-good and known-bad cases: missing requirements, wrong units, stale artifacts, incomplete delivery, failed verification and unsupported completion.

Measure false acceptance, false rejection and recovery as well as correctness. Software tests alone cannot establish engineering validity. For a benchmark where feasible designs also earn an objective score, distinguish repair of invalid solutions from legitimate quality improvements. Never weaken constraints to obtain a better score.

Use a clean upstream starter as the control, change one capability at a time, and compare the same model (including reasoning settings), evaluator, dataset revision, exact task IDs, judge endpoint/model, limits and trial concurrency. Separate development and held-out groups. Run a representative small subset first and use repeated paired runs before spending on full-set sweeps.

Report score differences and variability descriptively unless a justified inference is computed. Do not equate unmeasured results with proof of poor engineering or let a partial experiment claim a win. Record wall time, token usage and missing-usage counts rather than treating missing counters as zero cost.

Read the latest leaderboard per-task list-price estimates for budgeting; multiply by tasks, arms and repeats, reserve for judges and retries, and distinguish actual charges from estimates. The user prefers low-cost single-task testing before expensive full runs.

## 2. Peon public PLE development workflow

From the unified Peon source checkout root, read `harness/tools/PLE_EVALUATION.md`. Use the official `ple-kit` docs (`eval/README.md`, `docs/rules.md`, `docs/models.md`, `kit/README.md`) and the current public competition rules at https://ple-bench.com/. The existing `harness/tools/ple_eval.py` is external tooling, not a solver dependency. Keep the original upstream baseline untouched.

Never package the live Hermes home, user memory, personal logs, prior artifacts or the surrounding project tree into an entry. Package a separate clean committed candidate with generic capabilities only.

Check skills that use local absolute paths or scripts against the submission adapter's remote terminal/file backend before claiming portability.

```sh
python3 -m harness.tools.ple_eval init-baseline --destination output/ple-eval/entries/hermes-opus
python3 -m harness.tools.ple_eval init-baseline --destination output/ple-eval/entries/hermes-neon --model google-cloud/gemini-4-neon
(cd harness && python3 -B -m unittest discover -s tests -p test_ple_eval.py -v)
```

The baseline initializer uses the official starter from the committed kit tree, in its own clean Git repo. Existing destinations are not overwritten. Opus is the byte-identical starter and Neon changes only the entry name and declared model. Reuse existing valid baselines rather than recreate them. Recheck eligibility against `uv run --no-sync python -m kit models` inside `ple-kit`.

A local Codex subscription or local-only model designation is not an eligible competition model. Keep a separate entry and external evaluation results for each experiment. Never allow the solver to read grader/reference files, scores, or past solutions or branch on specific task IDs. Only use official grader output externally. Export official submission artifacts via the official evaluator, never hand-edit them.

## 3. Preflight and official adapter checks

Use `docker info` inside WSL (not just the Windows Docker Desktop executable), `harbor --version`, and the official kit environment with `uv run --no-sync`. Check available CPU/RAM/disk against the selected task's requirements before concurrency.

For Vertex AI use the user's authorized GCP project; `gcloud config get-value project` and `gcloud auth application-default print-access-token --quiet >/dev/null` check project/ADC without leaking the access token. Keep model proxy and judge credentials in the existing external env file or environment, never in the entry or logs.

Start the official `kit/model_proxy/start.sh` with the authorized `VERTEXAI_PROJECT`, `MODEL_PROXY_KEY` and configured port from the local env, loading values programmatically without echoing them. Server startup may install its locked proxy dependencies. Do not replace user credentials or change billing/region on their behalf. Probe `http://localhost:4000/health/liveliness` (adjust configured port) before evaluation.

HTTP 200 proves local proxy health, not model authorization. For an external judge, test connectivity without showing its key. If using the official proxy for judging, omit unrelated `JUDGE_BASE_URL`/`JUDGE_API_KEY` and use the kit's default judge routing (same configured proxy, Claude Opus 5.5 where available). Record the actual resolved judge in results and confirm charge authorization.

Do not overwrite the user's env file to switch judges.

```sh
cd ple-kit
uv run --no-sync python -m kit validate ../output/ple-eval/entries/hermes-neon
uv run --no-sync python -m kit check ../output/ple-eval/entries/hermes-neon --env-file local.env --cancel-test
cd ..
```

Inspect the redacted `check.json` in the kit-reported work directory. Manifest validation, build, model gateway, listen, smoke, MCP, cancellation and artifact checks are separate. A starter that builds and answers smoke is not necessarily ready to submit.

An MCP warning can arise after a working WebSocket or successful earlier model check; inspect the official synthetic MCP test's final message and request types before blaming the plugin. A provider 403 with a billing/region eligibility message is not proof of an incorrect API key or MCP bug. Report its actual cause and stop paid retries until the user resolves provider access.

A cancellation case that finishes before cancellation is untested, not a pass. Use stage-specific smoke logs rather than dumping raw credential-bearing logs. The official kit can run long builds; start bounded checks with background completion notification and read the actual exit/output when finished.

## 4. Run a single official dev task before scaling

```sh
python3 -m harness.tools.ple_eval run output/ple-eval/entries/hermes-neon \
  --out output/ple-eval/runs/neon-test-01 \
  --tasks engineers-estimate-check --repeat 1 --trials 1 \
  --env-file ple-kit/local.env
```

Without `--execute` this previews a reproducible plan; with `--execute` it runs the official evaluator, incurs model charges and preserves results in a fresh output directory. Use actual selected public task IDs; no task-specific solver rules. Use the same external configuration for both arms, precheck the selected judge endpoint, and do not hard-code secrets or print them.

`--repeat` means independent runs; `--trials` means concurrent tasks, not replicates. Never scale from one requested task to all tasks without explicit user authorization. Prefer pinned dataset revision recorded by the official evaluator over a previously modified local task tree. It may need to download many world files even for a single task. Background evaluation with a completion notification is appropriate.

The first successful build/model/smoke and dataset download initiation establish infrastructure progress only, not a scored run. Use actual final `results.json` and its measured status for the result. When a provider or judge is unavailable, disclose that rather than invent or estimate a score. Do not log or share hidden test prompts/files. Keep experimental outputs outside solving entries with `--no-export`.

Official export is a separate intentional action.

## 5. Compare and revise

```sh
python3 -m harness.tools.ple_eval compare \
  --baseline output/ple-eval/runs/neon-baseline/repeat-*/results.json \
  --candidate output/ple-eval/runs/peon-v1/repeat-*/results.json
```

This tested comparator rejects unequal task sets/dataset revisions/models/judges, duplicate task IDs, inconsistent aggregates, differing recorded evaluator commits, mixed candidate commits in one arm, and artifact-only regrades. Unmeasured rows count zero in the official lower-bound mean and are explicitly incomplete.

The compared result includes per-task/discipline score differences, repeated-run variance, runtime and token-counter coverage. Require provenance for a controlled experiment. External result files lacking the runner's plan cannot establish the pinned entry/evaluator commits. Test using temporary Git repos and synthetic evaluator-shaped score records, not live user artifacts.

For each observed weakness, diagnose its stage, add a reproducible benign regression fixture, make a targeted change and rerun the same comparison. A passing test suite or baseline manifest is not an official score. Keep old versions and results, never mutate previous evidence. Follow the documented official rules for the final submission.
