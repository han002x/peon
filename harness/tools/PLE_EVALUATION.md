# Peon P0: official PLE evaluation

This is **external development tooling**, not part of a submitted solving harness. It prepares a clean official Hermes baseline, launches repeated public dev-set evaluations via the official kit, and compares the official normalized results. It never reads reference solutions, grader source, task prompts or previous deliverables. It does not use Peon's local coverage reports as competition scores.

## Set up on another machine

Use the committed project snapshot (clone the project repository at the release commit, or extract its release archive). Install Git, Python 3.12 or newer, `uv`, Docker Engine or Docker Desktop, and Google Cloud CLI. On Windows use WSL 2, enable Docker integration, and store the checkout under the Linux home directory. Prefer a machine with at least 16.25 GB RAM allocated to Docker and 100 GB of actual host disk free; a dynamically growing VHDX can exhaust the Windows drive even when WSL reports hundreds of GB free. Check `df -h / /mnt/c` on WSL and `docker system df`; do not prune unrelated application volumes. Keep sufficient headroom before starting paid runs.

The upstream kit is an external dependency, not tracked in the unified source repository. The evaluator requires a **separate clean Git repository** at `ple-kit/`. From a fresh repository root, clone and pin the official revision:

```bash
cd /path/to/peon-project
git clone https://github.com/google-research/ple.git ple-kit
git -C ple-kit checkout --detach 5cf736f8b6e6f28eea71cae52de0c3bedaa88fa2
uv tool install harbor==0.20.0 --with websockets
cp ple-kit-uv.lock ple-kit/uv.lock
(cd ple-kit && uv sync --locked)
docker info
harbor --version
```

If the directory already contains a clean separate kit repository at the pinned revision, skip cloning. Preserve existing local settings; check the provided dependency lock before replacing an existing local lock. On the new machine, request access to the official [Hugging Face dataset](https://huggingface.co/datasets/google/physical-engineerings-last-exam), then authenticate with `(cd ple-kit && uv run hf auth login)`. Configure a GCP project with eligible paid billing, Vertex AI and the required model access. In a dedicated terminal (keep it open during evaluation):

```bash
cd /path/to/peon-project/ple-kit
gcloud auth application-default login
gcloud config set project YOUR_GCP_PROJECT
export VERTEXAI_PROJECT=YOUR_GCP_PROJECT
umask 077
# Generate local settings once; never overwrite an existing private env file.
if [ ! -e local.env ]; then
  printf 'MODEL_PROXY_URL=http://localhost:4000\nMODEL_PROXY_KEY=%s\nJUDGE_MODEL=gemini-4-neon-judge\n' "$(openssl rand -hex 24)" > local.env
fi
# Read the existing proxy key without printing it or evaluating the env file.
export MODEL_PROXY_KEY="$(uv run --no-sync python -c 'from dotenv import dotenv_values; print(dotenv_values("local.env")["MODEL_PROXY_KEY"])')"
kit/model_proxy/start.sh
```

For WSL/Docker Desktop, if the Linux bridge address is unreachable, configure the judge in the private `local.env` using `JUDGE_BASE_URL=http://host.docker.internal:4000/v1`, `JUDGE_API_KEY` equal to this proxy's own key, and `JUDGE_MODEL=gemini-4-neon-judge`. On native Linux the default proxy-based judge route usually works. Neon judging is suitable for consistent local experiments; it is not the official Opus-judged leaderboard score. Verify the proxy liveness with `curl http://localhost:4000/health/liveliness` and check Docker connectivity. Never copy keys or previous task files to the solver.

In a second terminal at the project root, create the Neon entry and run the regression suite, then preview and execute a single task using the instructions below. A fresh output directory is required for every run. The project archive deliberately excludes generated entries, model credentials, gated task data and outputs; the commands regenerate the baseline on the target machine.

## Prerequisites and current status

- Run from the unified checkout root (e.g. `~/projects/peon` in WSL).
- The existing `ple-kit` checkout must be clean and its `uv` environment ready. `harbor --version` should report `0.20.0` for this kit revision.
- Enable a local Docker daemon and Docker CLI in WSL; `docker info` must succeed. See `ple-kit/eval/README.md` for CPU, RAM and disk requirements.
- Configure the official Google-sponsored model proxy and dataset access as described in `ple-kit/docs/models.md` and `ple-kit/eval/README.md`. Keep keys in `ple-kit/local.env` or the environment, never in an entry. For comparisons, use the same judge endpoint and model (prefer Claude Opus 5.5).
- Baselines are generated under ignored `output/ple-eval/entries/`; no personal profile, memory, credentials or private project data are included. A baseline is its own committed Git repository. The original Hermes adapter is pinned by the kit.

The exact unmodified `hermes-opus` starter and an optional `hermes-neon` model variant (only the entry name and declared model change) can be staged as follows. Do not recreate an existing destination; use a new one if the kit revision changes.

```bash
python3 -m harness.tools.ple_eval init-baseline \
  --destination output/ple-eval/entries/hermes-opus
python3 -m harness.tools.ple_eval init-baseline \
  --destination output/ple-eval/entries/hermes-neon \
  --model google-cloud/gemini-4-neon
```

Check build, model connectivity, smoke, MCP and cancellation with the real kit:

```bash
cd ple-kit
uv run --no-sync python -m kit check ../output/ple-eval/entries/hermes-opus \
  --env-file local.env --cancel-test
cd ..
```

A pre-development baseline without submitted dev artifacts will not say `ready to submit`; look at the individual stages. As of this implementation both manifests passed validation, and the Opus file check passed, but its build failed because the Docker CLI was absent in WSL. The Windows Docker Desktop CLI exists, but its Linux engine named pipe is not available; start Docker Desktop and enable WSL integration for this distribution, then verify `docker info` inside WSL. No scored baseline has been obtained.

## WSL / Docker Desktop judge connectivity

With Docker Desktop, the engine's Linux bridge gateway may not be reachable from WSL even when Docker itself works and the proxy listens on `0.0.0.0`. The evaluator's default Linux rewrite of a localhost judge URL can therefore fail preflight. Verify that `http://host.docker.internal:4000/health/liveliness` actually responds from a temporary Docker container, then set `JUDGE_BASE_URL=http://host.docker.internal:4000/v1` explicitly for the **external evaluator only**. Use the local model proxy's own key as `JUDGE_API_KEY` (read it from the private env file; never print it) and `JUDGE_MODEL=claude-opus-5-5-judge` to preserve the documented judge-effort route. Leave `MODEL_PROXY_URL=http://localhost:4000` unchanged for the official harness proxy. This does not modify the entry or its egress policy. If the previous judge endpoint is unavailable, use this configuration instead; do not direct its key to the new endpoint. A failed preflight before model execution may be retried in a fresh run directory; preserve the original failure record.

## Run a controlled experiment

Start with one short development trial. Without `--execute`, the command prints a JSON plan only (no model calls or output directory creation). Add `--execute` to authorize actual model usage and evaluation. Every repeated run uses a fresh output folder; `--trials` controls concurrent tasks, **not** the number of independent replicates. `--repeat` controls replicates. Missing infrastructure or evaluator failure stops the sweep; existing results remain intact. For full runs use `--all` instead of `--tasks`.

```bash
python3 -m harness.tools.ple_eval run output/ple-eval/entries/hermes-neon \
  --out output/ple-eval/runs/neon-smoke \
  --tasks engineers-estimate-check --repeat 1 --trials 1 \
  --env-file ple-kit/local.env
# Inspect the plan; add --execute to the same command once ready.
```

For a full baseline use `--all --repeat 3 --trials 1` (potentially many paid runs; first check resources and cost). For a cheaper initial comparison select the same predeclared public task subset for both arms. Reserve disjoint dev tasks for later holdout evaluation; do not feed their grader or reference files to the solver.

Repeat the same command with the separately committed Hermes candidate entry (`output/ple-eval/entries/peon-neon-generation-v1`, created by `python3 -m harness.tools.build_peon_candidate` with that destination) and a new output path. Use the **same** declared model, public tasks, kit commit, judge, task dataset revision and resource settings in both arms. Do not compare an Opus baseline against a Neon candidate to attribute changes to the harness. The interactive Hermes profile is not itself a PLE entry, and the generation-only candidate is not the entire interactive profile. See `harness/engineering/EXPERIMENT.md` and `harness/engineering/EXPERIMENT_RESULT.md` for the current experiment and blockers.

Each executed plan records kit and entry commits, task IDs and commands in `plan.json`; the official kit writes raw `repeat-XX/results.json` and run artifacts. The runner passes `--no-export` so it never changes submission artifacts. A final competition run and export must follow the official procedure using the exact submitted entry. The runner deliberately uses the official dataset download rather than the previously modified local task trees; `results.json` records the actual dataset revision. If the upstream dataset changes between runs, comparisons refuse the mismatch.

## Compare paired repetitions

```bash
python3 -m harness.tools.ple_eval compare \
  --baseline output/ple-eval/runs/opus-baseline/repeat-*/results.json \
  --candidate output/ple-eval/runs/peon-v1/repeat-*/results.json \
  > output/ple-eval/peon-v1-vs-baseline.json
```

The comparator requires equal numbers of distinct runs with equal task sets, model, judge model, and dataset repo/revision. When the runner's `plan.json` exists, it checks experiment provenance and rejects mixed entry commits within an arm or mixed kit commits across arms. Official results without plan metadata may be compared but the entry/kit commits remain unverified (`null`). It rejects artifact-only regrades and unpinned local dataset runs, duplicate tasks and inconsistent aggregates. The report includes mean scores, run-to-run sample deviation, per-task and discipline deltas, measured/expected counts, outcome categories, runtime and reported token counts with coverage. Token totals are the official raw counters (input, cache, output separately); missing usage is not interpreted as free execution. Unmeasured tasks count as zero in the official lower-bound mean; an incomplete comparison is not evidence of improvement. The report is descriptive, not a significance test. Preserve full-run results and inspect real per-task failures before making changes.

Keep the evaluator, `plan.json`, score reports, public dev data and all past solutions outside the solving entry. Never copy the outer project tree or live Hermes home into a submission. Do not hard-code task-specific behavior. Only clean generic capabilities belong in a candidate.

## Regression tests

```bash
(cd harness && python3 -B -m unittest discover -s tests -p test_ple_eval.py -v)
```

Tests use temporary Git entries and synthetic evaluator-shaped score records; they do not call a paid model or claim a measured PLE score. Official live checks are separate.
