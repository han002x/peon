# claude-code-opus: Claude Code on Claude Opus 5.5

Runs [Claude Code](https://code.claude.com/docs/en/headless)
(`@anthropic-ai/claude-code`, pinned to `2.1.332`) headless as a PLE harness on
the Google-sponsored `google-cloud/claude-opus-5-5` model. It is an alternative
to the Pi-based [`my-harness`](../my-harness/README.md) and is built the same
way as the kit's `agy-gemini` sample.

## How it works

`serve.py` starts the WebSocket server (`taskbridge.run(harness.solve)`). For
each task, `harness.py`:

1. Copies `engineering_workflow.py` into a fresh `/tmp/ple-engineering-*`
   directory in the task container (the same helper `my-harness` uses).
2. Starts a local `taskbridge.Relay` so subprocesses can reach the task
   container and its MCP servers.
3. Writes an MCP config with:
   - `task` → `task_mcp.py`, a stdio MCP server with `shell`, `read_file`,
     `write_file` and `edit_file` that run in the task container through the
     relay (copied from `agy-gemini`; `read_file` returns images as image
     blocks so the model can look at drawings);
   - one HTTP entry per task MCP server (documents, email, CAD, ...), pointing at
     the relay's proxy URL for it.
4. Runs, in an empty scratch directory with its own `HOME` and
   `CLAUDE_CONFIG_DIR`:

   ```
   claude -p --bare --output-format stream-json --verbose --tools "" \
     --strict-mcp-config --mcp-config mcp.json --model $MODEL_NAME --effort max \
     --permission-mode bypassPermissions --disable-slash-commands \
     --system-prompt <prompt>
   ```

   The task instruction goes in on stdin.
5. Turns the stream-json events into protocol messages: each tool call and API
   retry becomes a `log` line, each run's token totals become a `usage`
   message, and the last assistant answer becomes `final_message`.

### Isolation

- `--tools ""` turns off every built-in tool (Bash, Read, Edit, WebFetch,
  WebSearch, Task, ...), because they would act on the serve container or reach
  the internet. Only MCP tools are left (`mcp__task__shell` and so on); this was
  checked with Claude Code's `init` event, which lists the tools it offers.
- `--bare` and `--strict-mcp-config` skip CLAUDE.md files, hooks, plugins,
  skills, memory and any MCP server other than the ones in `mcp.json`.
- The harness never reads `ple/tasks/*/tests/`. The prompt tells the model not
  to consult grader or reference files.

### Model access and network

- Claude Code reads `ANTHROPIC_BASE_URL` and `ANTHROPIC_API_KEY`, which the
  evaluator sets for Claude models. Every model slot (main, small/fast,
  subagent) is set to `MODEL_NAME`, so the CLI never asks the gateway for a
  model the entry did not declare.
- `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` and `DISABLE_AUTOUPDATER=1` turn
  off telemetry, error reporting and update checks. In `kit check` the egress
  log shows requests to the model server only.
- `API_FORCE_IDLE_TIMEOUT=0` keeps the CLI from dropping a stream that is silent
  for 5–6 minutes during long thinking (`ple-kit/docs/models.md`).
- `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1` leaves out beta request features
  the Google Cloud route may refuse.

### Timing and recovery

- The prompt tells the model how many minutes it has. Claude Code is stopped 90
  seconds before the deadline (less on short tasks), like `my-harness`, and the
  latest answer is sent.
- If a run crashes or ends on an API error before answering, the harness resumes
  the same conversation with `--resume <session id>` (up to 3 runs) when at
  least 3 minutes remain. Claude Code also retries failed API calls itself.
- If the model never replied, the harness raises an error, so the evaluator
  counts the task as not started and runs it again.

| File | Purpose |
|---|---|
| `submission.yaml` | Model, build (`npm ci` + Python venv) and serve command |
| `package.json`, `package-lock.json` | Pinned Claude Code and its lockfile |
| `serve.py` | WebSocket entrypoint |
| `harness.py` | Per-task config, the `claude` subprocess, event handling, resume |
| `task_mcp.py` | Stdio MCP server for the task container (from `agy-gemini`) |
| `taskbridge.py` | Serve protocol and relay (the kit's shared copy) |
| `engineering_workflow.py` | Requirement/candidate ledger helper (from `my-harness`) |
| `test_harness.py`, `test_engineering_workflow.py` | Unit tests |

## Running it

Set up the repo, tasks, model proxy and `ple-kit/local.env` as in the root
`README.md`. `kit check` needs the harness folder to be the root of its own git
repository:

```bash
git -C claude-harness init -q && git -C claude-harness add -A \
  && git -C claude-harness commit -qm harness
```

Re-commit inside `claude-harness/` after each change. Then, from `ple-kit/`:

```bash
# build, model test, smoke and MCP checks
uv run python -m kit check ../claude-harness --env-file local.env

# one dev task, graded
uv run python eval/run.py ../claude-harness --env-file local.env --tasks wind-diaphragm-shear

# all dev tasks
uv run python eval/run.py ../claude-harness --env-file local.env --out runs/claude-full-dev
```

Without Harbor (no grading), deliverables land in `<out>/<task>/results/`:

```bash
uv run python ../run_direct.py --env-file local.env --harness ../claude-harness \
  --out ../output/claude wind-diaphragm-shear
```

On WSL 2, `eval/run.py` can fail every task in 2 s with `evaluator:
RuntimeError`: Harbor's egress sidecar applies an nftables `fib` rule
(`Could not process rule: No such file or directory`) that the WSL kernel does
not support. That is the local machine, not the harness; use `run_direct.py`
there, or run `eval/run.py` on a Linux host.

Unit tests (no model, Docker or Claude Code needed):

```bash
cd claude-harness
uv run --no-project --python 3.12 --with-requirements requirements.txt \
  python -m unittest -v test_harness test_engineering_workflow
```

### Testing the plumbing on another model

Claude Code only speaks the Anthropic Messages API. `kit/model_proxy` (LiteLLM)
serves that API for every model it lists, so for a local test you can point a
copy of the harness at a Gemini model. When `ANTHROPIC_BASE_URL` is not set
(non-Claude models), `harness.py` uses `MODEL_BASE_URL` without `/v1` and
`MODEL_API_KEY` instead. Change `model_api` in the copy's `submission.yaml`
(for example to `google-cloud/gemini-3.8-flash`), but never commit that change
or its artifacts: the entry must call the model it declares, and the
competition gateway may not serve Anthropic Messages for non-Claude models.

## Configuration

- `CLAUDE_EFFORT` under `env:` in `submission.yaml`: `low`, `medium`, `high`,
  `xhigh` or `max` (default). Set it to `""` to let the CLI choose.
- To upgrade Claude Code, change the version in `package.json`, run
  `npm install --package-lock-only`, and commit both files.
- The prompt is `SYSTEM_PROMPT` and `WORKFLOW_NOTE` in `harness.py`. It replaces
  Claude Code's default system prompt, which describes built-in tools and a
  local working directory that this harness does not use.
