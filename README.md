# peon

Our entry for [Physical-Engineering's Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam/overview): a Pi-on-Claude-Opus harness (`my-harness/`) plus a vendored copy of the PLE kit (`ple-kit/`) to build, check and evaluate it.

| Path | What it is |
|---|---|
| `my-harness/` | The harness (entry). Details: [`my-harness/README.md`](my-harness/README.md) |
| `ple-kit/` | PLE kit: `kit check`, model proxy, `eval/run.py` |
| `run_direct.py` | Runs the harness on tasks without Harbor or grading |
| `collect_outputs.sh` | Copies deliverables from an eval run into `output/` |
| `ple/`, `output/`, `logs/` | Local only, gitignored |

## Setup

Requirements: Linux or WSL 2 (keep the repo under `~`, not `/mnt/c`), Docker, [uv](https://docs.astral.sh/uv/), `gcloud`, and a Google Cloud project with Vertex AI enabled.

1. **Clone and install tools**
   ```bash
   git clone https://github.com/han002x/peon.git && cd peon
   uv tool install harbor==0.20.0 --with websockets
   ```

2. **Make `my-harness/` its own git repo.** `kit check` refuses an entry that is not the root of a repository, and the clone doesn't include that nested `.git`:
   ```bash
   git -C my-harness init -q && git -C my-harness add -A && git -C my-harness commit -qm "harness"
   ```
   Re-commit inside `my-harness/` after each harness change; the kit builds from that commit.

3. **Get the dev tasks** (gated). Accept the terms on the [dataset page](https://huggingface.co/datasets/google/physical-engineerings-last-exam), create a read token, then:
   ```bash
   export HF_TOKEN=<read token>
   uvx --from huggingface_hub hf download google/physical-engineerings-last-exam \
     --repo-type dataset --local-dir ple
   ```
   `eval/run.py` can also fetch tasks itself into `~/.cache/plebench/`; `run_direct.py` needs `ple/tasks/`.

4. **Start the model proxy** (serves `google-cloud/*` models, billed to your project). Keep it running in its own terminal:
   ```bash
   gcloud auth application-default login
   cd ple-kit
   export VERTEXAI_PROJECT=<gcp-project> MODEL_PROXY_KEY=$(openssl rand -hex 24)
   mkdir -p ../logs && kit/model_proxy/start.sh 2>&1 | tee ../logs/model_proxy.log
   ```

5. **Create `ple-kit/local.env`** (gitignored; never commit it):
   ```bash
   MODEL_PROXY_URL=http://localhost:4000
   MODEL_PROXY_KEY=<same key as step 4>
   # Optional separate judge for rubric tasks:
   # JUDGE_BASE_URL=... JUDGE_API_KEY=... JUDGE_MODEL=...
   ```

## Run

All commands from `ple-kit/`:

```bash
cd ple-kit

# Build the harness, test the model, run the smoke and MCP checks
uv run python -m kit check ../my-harness --env-file local.env

# Evaluate and grade (all 29 dev tasks, or pick some with --tasks)
uv run python eval/run.py ../my-harness --env-file local.env --out runs/full-dev
uv run python eval/run.py ../my-harness --env-file local.env --tasks wind-diaphragm-shear,roof-deck-design

# Or run tasks directly, no Harbor and no grading; results go to ../output/<task>/results/
uv run python ../run_direct.py --env-file local.env wind-diaphragm-shear
```

After an eval run, `../collect_outputs.sh runs/full-dev` (default) copies each task's deliverables and `grade.json` into `output/<task>/`.

Harness unit tests (no model or Docker needed):

```bash
cd my-harness
uv run --no-project --python 3.12 --with-requirements requirements.txt \
  python -m unittest -v test_engineering_workflow test_harness_workflow
```

## Troubleshooting

- **`not a git repository` from `kit check`**: redo step 2.
- **Judge port unreachable**: the proxy must bind `0.0.0.0` (the default); don't set `MODEL_PROXY_HOST=127.0.0.1`.
- **Out of memory or CPU**: each task needs 2–4 CPUs and 4–12 GB RAM plus the serve stack. On Docker Desktop, give it at least 6 CPUs and 16 GB.

More detail: [`ple-kit/README.md`](ple-kit/README.md), [`ple-kit/eval/README.md`](ple-kit/eval/README.md), [`ple-kit/docs/models.md`](ple-kit/docs/models.md).
