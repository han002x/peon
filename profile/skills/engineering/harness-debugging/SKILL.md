---
name: harness-debugging
description: "Use for harness evaluation, debugging and trace review."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [engineering, debugging, visualization]
    related_skills: [engineering-workflow, engineering-verification]
---
# Harness evaluation and debugging (on request only)

## When to use

Load this skill **only when the user explicitly requests harness evaluation or improvement, debugging, a workflow diagram, or evidence/trace visualization**. Do not build diagrams, run visualization tools, or add diagram-specific instrumentation to routine engineering work. Normal engineering verification and evidence retention remain governed by `engineering-workflow` and `engineering-verification`.

If the user requests debug instrumentation for a future run, use the explicit journal protocol before work begins. Do not backfill fabricated execution.

## Benchmark and harness improvement

Use `references/benchmark-evaluation.md` for independent baseline creation, controlled comparisons, cost estimation and external benchmark execution. Work on the developer side, never inside the solving agent's task context. Keep known-good and deliberately invalid benign fixtures, software regression results, self-reported engineering gate coverage and official benchmark scores distinct.

Freeze the evaluator, model, task set, judge and budget before comparing versions. Start with a single explicitly selected task for a new integration, then repeat a predeclared representative subset before paying for full-set comparisons. Prefer a measured change in deliverable quality, completeness or reliability over adding more prompts and agents. Use actual completed score records and recorded resource usage.

An unmeasured task is not evidence that an engineering solution failed or succeeded.

Keep Hermes as the sole active Peon runtime. When retiring an adapter, first inventory its callers, tests, documentation, installed skills and nested Git worktree changes. Preserve the complete original tree and any dirty work in an offline archive outside the active checkout; migrate genuinely runtime-independent helpers unchanged before removal. Remove adapter-specific CLI options, provenance enums, UI labels, import branches, tests and guidance rather than retaining an unsolicited compatibility layer. Reuse the shared journal; leave historical outputs, archived source, upstream dependencies and Git history intact. Verify both the active working tree and staged/committed snapshot for residual references, exercise the current journal/CLI and rendered glossary, and run the full regression suite. Report the archive location and active runtime separately.

## Preferred interface

Use one compact, zoomable, expandable higher-level workflow diagram per selected task, with actual attempt instances, requirements/basis, candidate (a proposed solution version), verification, decision, revision, negative controls, selected publication, independent parent review and continuations where observed.

### Controls and glossary

Use compact icon-based toolbars and context buttons, grouped by purpose, and smaller cards with short labels and counts. Give every icon an accessible name and hover title. Provide a prominent `?` / key button that opens a scrollable, keyboard-accessible icon guide and glossary so touch users do not depend on hover.

Explain the selected step in plain language at the top of its inspector, including what its attempt, status and evidence source mean.

Define technical terms at first use:

- The basis is the agreed requirements and assumptions.
- A candidate is one proposed solution version.
- A gate is a check that must be satisfied before proceeding.
- An artifact is a produced file or deliverable.
- Provenance is where the information came from.
- A negative control is a deliberately bad example used to test whether checking detects failure.

Prefer human-readable labels over internal enum names, while preserving exact raw values in optional detail. Never rely on color or icons alone. Explain abbreviations and unknown/empty symbols in the key.

### Context and related steps

Replace bare IN/OUT counts with compact typed information categories (instructions, available source files, requirements, proposed solutions, observations, check results, revision decisions and delivery files).

Display available-context, observed-evidence, expected-workflow and recorded-reference separately. Historical exact I/O remains unknown. Expose related-step navigation on both ends of possible reuse and exact earlier-output/later-input path/hash/size matches. Neither alone proves consumption or causality.

### Inspector and navigation

Keep the inspector scrollable, widenable and section-navigable. Render all retained safe references, structured fields, check rows and trace observations with explicit source-side limits rather than silently cutting off details. Keep exact recorded references and statuses, hashes and blockers accessible. Raw structured data remains optional drill-down.

Original instructions and searchable available input links belong in popups. Preserve edge endpoint and count integrity when folding. Next/Previous and jump-to-blocker navigate the same diagram. Intentionally failing controls are not production blockers.

## Existing project tools

From the unified Peon source checkout root (e.g. `$HOME/projects/peon`), use tested utilities rather than rebuilding. Read `harness/tools/README.md` and `harness/tools/HARNESS_TRACE_PROTOCOL.md`. Use a fresh local report outside task/trace roots. Example from repo root (use actual run and source timezone):

```sh
python3 harness/tools/harness_debugger.py --run v2 --trace-root <active-profile-delegation-live-dir> --log-offset=+08:00 --output output/harness-debugger-v2.html
python3 harness/tools/harness_debugger.py --run v3 --output output/harness-debugger-v3.html
(cd harness && python3 -m unittest discover -s tests -p 'test_*.py' -v)
(cd harness && python3 -m unittest discover -s tests -p test_harness_journal.py -v)
```

Repeat `--task` to select a subset. Historical replay can omit `--trace-root`. A journal-only run is supported.

For explicitly requested alternative diagnostics use `harness/tools/evidence_timeline.py` (filesystem chronology) or `harness/tools/agent_trace_flow.py` (observed worker adjacency); inspect their CLI and documentation. Keep output local. Embedded original briefs and file links are not for publication. Do not overwrite previous reports or mutate source evidence.

## Provenance and instrumentation

Separate explicit dependency, observed same-stream order, approximate time association and missing link with styles and explanations. Historical file mtime is not action time. Disclose the actual association window (e.g. ±60 s). Never infer read access, exact I/O, call/result pairing, parent actions or causality from available files, nearby logs, or adjacency. Preserve exact task/run scope and selected report pointer.

Count unique log identities separately from overlapping node references. Logger OK, worker completion, engineering gate and official acceptance are distinct. Keep negative controls separate.

### Future-run instrumentation

Only if debug tracing is requested for a future run, identify the actual runner first. Hermes is Peon's sole active runtime. Use `harness/tools/trace_journal.py` and `harness/tools/HARNESS_TRACE_PROTOCOL.md`. Each actor gets its own append-only stream in `<run>_evidence/events/`. Parent and worker share task/run identity but separate actor streams.

Record begin/finish at actual boundaries, unique attempt/step IDs, known dependencies, timestamp, actual file references and hashes, exit/status and independently parsed gate report. `null` means unknown. `[]` means explicitly empty. Missing finish or dependency remains a gap. Compare current byte hashes before binding saved evidence. Mark changed/unlinked.

Use explicit scoped JSONL journals for new traces and the retained Hermes worker logs for historical observations. Never claim a complete trace without readback. Do not expose raw tool args/results, credentials, unrelated inputs, hidden tests or oracle material. Use bounded, safe relative file references, no symlinks, and escaped JSON/CSP-hashed scripts with no external assets.

## Verification

Exercise synthetic lifecycle, nonzero exits, malformed records, dependency gaps/cycles, hash mismatches, distinct actor streams, safe scope and non-overwrite. For actual data compare task set and selected coverage pointers against summary, account for all retained evidence, check I/O unknown and approximate edges for legacy runs.

Use the existing Chrome tests for task switch, compact icons/glossary, keyboard selection, expansion/collapse, zoom/pan, Fit, blocker navigation, inspector, brief/input popups and narrow/desktop geometry.

Check actual rendered screenshots at desktop and narrow widths (e.g. 1440, 600 and 390 px). Assert useful accessible names/title attributes, no page overflow or clipped node text, glossary open/close and clear definitions. Check that compact labels preserve status and link meanings.

### Regenerate and inspect the report

After editing templates or JavaScript, regenerate the requested report at a fresh path using the CLI (the HTML embeds its own script and data; old reports do not update automatically). Open that actual generated HTML in local Chrome, select a real task, expand and inspect it, verify the selected coverage badge and navigation, and open the glossary to confirm definitions. Return the verified new report path.

Keep the earlier report intact. Use a scratch Python script with `try/finally` and the existing `BrowserTests` fixture for reliable cleanup rather than fragile nested shell quoting. Distinguish recorded facts from interpretations. Local coverage is not official grading or certification.
