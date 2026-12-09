# Explicit harness trace protocol (schema 1)

This is for **new, authorized local engineering runs**, not reconstruction of v2. The Hermes worker/parent route is distinct from the Pi route. The journal records caller-declared metadata, not proof a file was accessed, that calculations are correct, or that a grader/application accepted anything. No instrumentation is implied if the caller omits events.

## Run kickoff and retention

The parent passes each worker the absolute journal script path, task root, run ID, task slug, actor ID and its private journal location. Worker and parent share the actual task root but use separate one-writer streams, e.g. `ple/tasks/<task>/v3_evidence/events/worker.jsonl` and `parent.jsonl`. Use a fresh explicit `vN_evidence/` for every new run. Never rewrite a prior journal, v2 evidence, or first-run `output/`; preserve prior evidence and delivery `vN/` versions. All journal files remain outside delivery. Require journal readback as part of delivery review before the next batch.

- One record per event, schema 1 JSONL, monotonically assigned `seq` starting at 1 in each `(run, task, actor)` stream; locked append and fsync. Unique `actor:step` per task/run. Start and finish use exactly matching action, attempt and dependency declarations. An unfinished start is an explicit gap.
- At start declare known inputs; at finish declare actual outputs. File references are task-root-relative paths to ordinary, non-symlink files with SHA256 and byte size computed at recording time. Do not include credentials, hidden files, private evaluator/test data, raw commands, command results or arbitrary content. Use non-sensitive identifiers and filenames. No automatic semantic inference from shell commands.
- Omit `--files` for unknown (`null`), use `--files` without arguments for explicitly none (`[]`). `start` outputs and `finish` inputs are always `null`. Record only real steps, not hypothetical work. An explicitly blocked milestone (e.g. authorization denied) can have paired start and finish with `--status blocked`, no claimed command exit or output. No application operation after authorization denied.
- Actual `--exit-code` is not a gate result. `--gate-report` must be a declared output with a real JSON object and `status` of `pass`, `fail` or `unresolved`. If absent, invalid or missing, record no gate status; use actual `--status error` / `unknown` as appropriate and any available outputs. A nonzero code may coexist with a report; exit zero alone never means pass. The gate report, not the journal, is authoritative. Do not invent duration; `--duration-ms` is optional.
- `--depends-on actor:step` is repeatable and explicit; only name known real prior step IDs, never infer from chronological adjacency. Same task/run only. Parent may refer to actual `worker:publish` from the worker stream. Cross-stream dependency existence is the caller's responsibility and checked when graph streams are read together. Record negative control under `negative1` separate from production attempts.

## Worker example

For a new approved run whose frozen basis and reviewed engineering verifier really exist. Adapt paths, commands, and IDs to the actual authorized workflow; do not execute these examples against past runs. The register/coverage commands are the Hermes workflow helper, **not** the Pi ledger.

```bash
cd "$TASK_ROOT"
J=/home/han/projects/peon/my-harness/trace_journal.py
E=v3_evidence
GATE=/home/han/.hermes/profiles/peon/skills/engineering/engineering-workflow/scripts/engineering_workflow.py
base=(python3 "$J" --root "$PWD" --journal "$E/events/worker.jsonl" --run v3 --task "$TASK_SLUG" --actor worker)
"${base[@]}" --step freeze --attempt basis --action basis begin --files "$E/basis.json"
python3 "$GATE" register "$E/basis.json" > "$E/register-receipt.json"
rc=$?
"${base[@]}" --step freeze --attempt basis --action basis finish --status exited --exit-code "$rc" --files "$E/register-receipt.json" --gate-report "$E/register-receipt.json"
# With a real candidate and independent verifier explicitly journaled separately:
step=("${base[@]}" --step coverage1 --attempt initial --action coverage --depends-on worker:freeze --depends-on worker:verify1)
"${step[@]}" begin --files "$E/basis.json" "$E/register-receipt.json" "$E/initial/candidate.json"
python3 "$GATE" coverage "$E/basis.json" "$E/initial/candidate.json" "$E/register-receipt.json" > "$E/initial/coverage-report.json"
rc=$?
"${step[@]}" finish --status exited --exit-code "$rc" --files "$E/initial/coverage-report.json" --gate-report "$E/initial/coverage-report.json"
```

In an actual shell with `errexit`, capture the verifier status with `if ...; then rc=0; else rc=$?; fi` so a failing report is still journaled. If finish rejects the report, retain it and retry finish with actual error/unknown status and available paths, without `--gate-report`. Do not rerun engineering commands merely for the trace. Record candidate builder, independent verifier, coverage, artifact gate, comparison, negative control, publish, and actual parent recheck/continuations separately. Record the selected candidate's actual dependency for publication (not necessarily the newest attempt).

## Pi local diagnostics

See `my-harness/README.md`. Pi's free-form solver exposes the same explicit journal only with opt-in `PLE_HARNESS_TRACE=1` in its serve process environment. It uses run `local`, task `task`, actor `worker`, a journal next to the installed helper outside delivery, and exports validated messages via the existing `Session.log` channel. Local log retention may truncate messages; the reader must surface gaps or reject malformed records. No automatic phase capture. No benchmark identity or additional access is granted.
