# pi-opus: Pi Coding Agent on Claude Opus 5.5

Wraps the open-source [Pi](https://github.com/badlogic/pi-mono) coding agent
(`@earendil-works/pi-coding-agent`, pinned to `1.1.0`) on the Google-sponsored
`google-cloud/claude-opus-5-5` model. `harness.py` and the TypeScript extension
`task-tools.ts` bridge Pi to the serve protocol.

## How it works

`serve.py` starts the WebSocket server (`taskbridge.run(harness.solve)`). For
each task connection, `harness.py`:

1. Starts a local `taskbridge.Relay` so Pi can reach the task container over HTTP.
2. Writes per-task Pi configuration files into a scratch directory: `models.json`, `settings.json`, and `mcp.json` (pointing to the relay URLs of the task's MCP servers).
3. Runs `pi --print --mode json` with the task instruction piped to stdin. Pi handles the agent loop, tool execution, retries, and context compaction.
4. Streams Pi's JSON events into `log` and `usage` messages and returns Pi's final answer as `final_message`.

The harness also copies `engineering_workflow.py` to an isolated temporary
directory in the task container and supplies Pi with an engineering workflow:
source the basis, make a complete candidate early, independently check it,
revise failed assumptions, models, designs or exports, and preserve snapshots.
The helper records versioned requirements, candidate checks and evidence,
compares explicitly supplied numeric limits, snapshots supplied deliverables,
and checks ZIP members. Run `python3 engineering_workflow.py --help` for its
CLI. The agent must build the basis and perform the actual trade calculations;
the helper does not provide a physics solver or verify that claimed evidence
is correct. Missing evidence or units remains unresolved. Snapshot selection
prefers a complete feasible candidate and then a declared numeric objective;
changing the basis requires candidates to be rechecked. These capabilities are
task-agnostic and do not inspect verifier data.

Run the local synthetic workflow tests with `python3 -m unittest -v
test_engineering_workflow`. These tests do not measure benchmark performance.

### Opt-in local step trace

For an authorized local diagnostic run only, set `PLE_HARNESS_TRACE=1` **in
the serve process environment**. For `run_direct.py`, which forwards only
model configuration and the submission's `env` mapping, use a private local
copy of the harness with `env: {PLE_HARNESS_TRACE: "1"}` added to (or merged
with) its existing submission environment and select that copy via `--harness`.
Setting the host shell variable alone does not pass it to the container. Do
not enable this for benchmark submissions. The default is unchanged.

The harness installs `trace_journal.py` beside the ledger helper in the task
container, and the local-only system note tells Pi where to use it. It is an
explicit metadata journal, not an automatic trace of arbitrary commands.
For example, in a **synthetic** authorized task workdir with an existing
`basis.json` and a report to be produced:

```bash
# $HELPER_DIR is the actual private /tmp/ple-engineering-* directory from the prompt.
J="$HELPER_DIR/trace_journal.py"
step=(python3 "$J" --root "$PWD" --journal "$HELPER_DIR/worker.jsonl" \
  --run local --task task --actor worker --step check1 --attempt initial --action verify)
"${step[@]}" begin --files basis.json
# Synthetic fixture only: in real work run the actual independent check instead.
printf '%s\n' '{"status":"fail"}' > synthetic-report.json
rc=$?
"${step[@]}" finish --status exited --exit-code "$rc" \
  --files synthetic-report.json --gate-report synthetic-report.json
```

Use actual authorized roots (not `/filesystem` unless that is your authorized
task root), actor/step dependencies, and real report paths. Never record
secrets, hidden data, raw commands, or file contents. Omit `--files` for unknown
I/O; supply `--files` without paths for known empty I/O. An absent report is
not a pass. The journal is outside graded output. On a noncancelled run, the
runner makes a bounded, best-effort export of the validated `local/task/worker`
stream as `HARNESS_STEP_V1` messages via `Session.log`. The existing local
relay prefixes these messages `harness: ` in `harness.log`; retention or
scrubbing can cause gaps, so the viewer must validate sequence and scope. No
raw journal files or additional artifact contents are exported. See
[`HARNESS_TRACE_PROTOCOL.md`](../tools/HARNESS_TRACE_PROTOCOL.md) for the
Hermes worker/parent protocol. Test the synthetic adapter with
`python3 -m unittest -v test_harness_workflow test_engineering_workflow`.

Because Pi runs inside the serve container while the project files live in the
task container, the TypeScript extension `task-tools.ts` overrides Pi's `read`,
`write`, `edit`, and `bash` tools to execute inside the task container via the
relay (resolving relative paths and running commands in the task's `workdir`).

| File | Purpose |
|---|---|
| `submission.yaml` | Installs Pi via `npm ci` and a Python venv for the wrapper, then runs `serve.py` |
| `package.json`, `package-lock.json` | Pinned Pi package and dependency lockfile |
| `serve.py` | WebSocket entrypoint (`taskbridge.run(harness.solve)`) |
| `harness.py` | Per-task Pi configuration, subprocess management, and event streaming |
| `task-tools.ts` | Pi extension redirecting `read`, `write`, `edit`, and `bash` to the task container |
| `taskbridge.py` | Serve protocol and local HTTP relay (shared across Python samples) |

## Customizing

In `harness.py`, you can edit `NOTE` (and `TIME_NOTE`) to append instructions to Pi's system
prompt, or adjust `THINKING` (`off` through `max`, default `max`, the highest) to change
the reasoning budget. To customize tools, modify `task-tools.ts` or pass
additional extensions via `-e` in `harness.py`. To upgrade Pi itself, update
the version in `package.json`, run `npm install --package-lock-only` to refresh
`package-lock.json`, and commit both files.

To change the model, set `model_api` in `submission.yaml` to any model in
[`docs/models.md`](../../docs/models.md). Claude models
(`google-cloud/claude-*`, or `anthropic/*` in a local run on your own key) use
Pi's native `anthropic` provider, and Gemini models (`google-cloud/gemini-*`, or
`gemini/*` in a local run) use Pi's native `google` provider, inheriting context
limits, thinking support, and vision support from Pi's built-in catalog. Any
model not in Pi 1.1.0's catalog, including OpenAI-compatible models and
`google-cloud/gemini-4-argon`, falls back to `UNKNOWN_MODEL` in `harness.py`
(128k context, 16k max output tokens, text-only). Update those limits to match
your model (for Gemini 4 Argon: 1,048,576 context and 65,536 max output
tokens). For Argon, also leave `reasoning` unset: Pi's `reasoning: true` sends a
token budget that Argon rejects with `400`.

## Notes

- Only `read`, `bash`, `edit`, and `write` are enabled. Pi's built-in `grep`, `find`, and `ls` tools are disabled because they would run against the
  serve container's filesystem rather than the task container (`bash` handles
  those inside the task container).
- Individual `bash` calls can run for up to 600 seconds (the protocol maximum).
- `harness.py` appends the task's remaining minutes to Pi's system prompt, stops Pi 90 seconds before the task deadline, and sends Pi's latest response as `final_message`.
- Pi is configured (`SETTINGS` in `harness.py`) to retry failed model requests up to 8 times over ~4 minutes, allow up to an hour for silent reasoning streams, and keep Claude's prompt cache warm during long commands.
- Task MCP servers are passed to Pi via `mcp.json`.
- `npm ci` installs exact versions from `package-lock.json`, so every build gets the same packages.
