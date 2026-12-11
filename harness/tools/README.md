# Harness workflow debugger

Diagnostic-only workflow: generate a diagram only when requested for debugging or visualization. Routine engineering runs retain their normal verification evidence without producing diagrams. Explicit journal instrumentation for debugging future runs is also opt-in.

For a single interactive diagram of the higher-level harness workflow, open the generated standalone HTML locally:

```sh
python3 harness/tools/harness_debugger.py --run v2 \
  --trace-root "$HOME/.hermes/profiles/peon/cache/delegation/live" \
  --log-offset=+08:00 --output output/harness-debugger-v2.html
```

Select a task, zoom or drag the canvas, expand/collapse attempts, and use the arrow or warning icons to navigate. Hover or focus controls for their names; click **?** or **ⓘ Key** for the icon guide and plain-language glossary. Select a step for its explanation, input/output counts, gate evidence, trace references and missing information. The document and folder icons open the original task instructions and available input-file inventory. Use a fresh output filename on each generation; relative source-file links depend on the report location.

The IN/OUT rows summarize information types, including instructions, source files, requirements, solution versions, check results, and revision decisions. The inspector's Information section lists the individual references and related-step navigation. Available context, observed evidence, possible workflow reuse and explicitly recorded references are labeled separately. Exact historical inputs/outputs remain unknown; possible reuse is not a causal dependency. Use the section selector and widen the inspector to browse all retained safe details, including checks, trace references and structured data; source-side omissions and bounded evidence rows are not reconstructed.

Historical v2 steps are reconstructed from retained file observations and optional timestamp-near worker markers. They are **not a recorded causal workflow**: actual input/output relationships are unknown where no journal exists. The selected coverage report is identified independently of other gate outcomes. The diagram separates revision attempts, negative controls and gaps rather than implying a successful run.

For a future authorized run, follow [the explicit journal protocol](HARNESS_TRACE_PROTOCOL.md) at kickoff and during worker/parent execution, then generate a report from the actual per-actor streams:

```sh
python3 harness/tools/harness_debugger.py --run v3 --output output/harness-debugger-v3.html
```

New Hermes traces use [the shared journal protocol](HARNESS_TRACE_PROTOCOL.md) and `harness/tools/trace_journal.py`. The explicit actor dependencies and observed actor order have distinct edge styles. Missing, changed and unassociated evidence remains visible. Neither trace format certifies engineering correctness or represents official grading.

The earlier supporting views below remain available.

# Engineering evidence timeline

From repository root:

```sh
python3 harness/tools/evidence_timeline.py --task data-center-site-model --output output/evidence-timeline-site-v2.html
python3 harness/tools/evidence_timeline.py --run v2 --output output/evidence-timeline-all-v2.html
```

Open the HTML file locally. The agent-loop flowchart shows the schematic basis/freeze → candidate → verify/gates → compare/revise → candidate feedback loop, plus negative controls, publication, parent review and continuations. Its node counts are the actual retained observations in the current task/filter scope, not inferred causal edges or proof of execution. Click a node (or use the **Loop step** filter) to inspect that step's evidence, and click it again to clear the step filter.

Each task has its own time rail, with elapsed time measured from its first retained observation. Use the task, stage, kind and status filters, free-text search, or **Selected reports only** to narrow the visible observations. Click an evidence card (or its **View evidence** button) to inspect structured data in the right panel. Reset clears the filters. At narrow screen widths the panel stacks above the timelines.

Repeat `--task` for a subset, or omit it for all tasks with retained observations. `--tasks-root` overrides `ple/tasks`; `--run` selects a retained `vN_evidence/` directory (default `v2`). Explicitly selected tasks without retained milestone files are errors. Use a fresh `.html` output path outside the task tree; existing reports are never overwritten. No action rewrites the evidence or accesses task apps.

The vertical rail is ordered by saved file mtime (UTC), not execution timestamps. Equal times sort by task and relative path. Copies, restores and reruns can distort action chronology. Matching summary CSV pointers are marked **SELECTED**, even when they are not the latest observation. Coverage means local mandatory harness checks, not an official benchmark grade. Metadata-only rows are labeled `recorded`; empty, malformed or oversized gate reports are `unreadable`. Negative controls intentionally test bad candidates. Generic artifact-gate native-format limitations remain separate from engineering coverage.

The scan excludes private payloads, source files, environments, symlinks and logs. The panel includes bounded, allowlisted structured fields from basis registers, candidates, receipts, comparisons, coverage and artifact reports: requirement identifiers, counts, statuses, numeric observations/limits, units and artifact names/hashes when present. Raw text, method/evidence strings, bindings and application records are not embedded. Other records display metadata only. The HTML uses a self-contained CSP-hashed script; no external assets or runtime dependencies beyond Python 3.10+.

# Observed agent execution flow (second run)

The separate event-driven viewer reconstructs adjacency from retained Hermes worker transcript records, not from the schematic workflow or file timestamps. For the current second run:

```sh
python3 harness/tools/agent_trace_flow.py \
  --trace-root "$HOME/.hermes/profiles/peon/cache/delegation/live" \
  --log-offset=+08:00 \
  --batch deleg_35e39463 --batch deleg_76840c26 --batch deleg_ead1a5ce \
  --batch deleg_f164058d --batch deleg_0525cd1f --batch deleg_e5dec86c \
  --batch deleg_cbdec8e5 --batch deleg_5a973da6 --batch deleg_0f0797d6 \
  --batch deleg_20840a97 --output output/evidence-event-driven-v2.html
```

Use a fresh output name for repeat generation. The CLI binds second-run goal headers to exact task directories; it rejects duplicates or missing transcripts instead of assigning a guessed trace. `--task` can be repeated. `--batch` restricts source batches, and is optional if each requested task has exactly one matching second-run log. Set the explicit offset to the actual log timezone; the source header has no offset. The generated file is offline and contains 29 task traces for this run, with sanitized logger metadata (timestamp, line number, role, tool name, outcome and duration), not raw prompts, reasoning, tool arguments or result bodies. The original schematic viewer remains available.

The dashboard opens with a task overview and a guided evidence walkthrough. **Task instructions** opens the exact original `instruction.md` (or `instructions.md` if that is the provided filename), as plain text. **Input files** opens a searchable inventory with local original-file links and sizes; source bytes are not embedded. The inventory covers the authorized `environment/files` and `environment/filesystem` document/data trees plus selected public fixture seed tables. It excludes generated output, hidden tests, oracle files, symlinks and private/credential names. It describes available files, not proof that the agent opened them all. Keep the report in the generated location (relative links depend on it) and local because the task brief is embedded.

Use **Previous / Next** or click an evidence step to follow the retained mtime order. Each step groups consecutive observations of the same stage and conceptual workflow class, preserves the original observations and reports their statuses. The right inspector displays readable key/value summaries and requirement tables, with structured JSON available on demand. A selected final coverage badge does not imply every other gate passed. The lower sections retain the actual transition graph, expandable worker sequence and complete evidence list.

Choose one task or the aggregate graph. Directed arrows and self-loops count actual adjacent records within each transcript. Clicking an observed edge count shows its original line pairs; clicking a node or searching a tool/role highlights the trace sequence without inventing new adjacency. Consecutive same-class records are grouped but retain every line in the detail view. Evidence file mtimes are separate observations in the same report, including parent review after worker completion; they are not stitched into the execution graph as causal edges. Logger OK does not mean a gate passed, and worker completion does not establish task acceptance. This historical reconstruction does not capture parent actions for which worker transcripts do not exist, or link parallel tool calls and results without correlation IDs.

Full utility tests:

```sh
(cd harness && python3 -m unittest discover -s tests -p 'test_*.py' -v)
```
