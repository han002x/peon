# Engineering evidence timeline

From repository root:

```sh
python3 tools/evidence_timeline.py --task data-center-site-model --output output/evidence-timeline-site-v2.html
python3 tools/evidence_timeline.py --run v2 --output output/evidence-timeline-all-v2.html
```

Open the HTML file locally. The agent-loop flowchart shows the schematic basis/freeze → candidate → verify/gates → compare/revise → candidate feedback loop, plus negative controls, publication, parent review and continuations. Its node counts are the actual retained observations in the current task/filter scope, not inferred causal edges or proof of execution. Click a node (or use the **Loop step** filter) to inspect that step's evidence, and click it again to clear the step filter.

Each task has its own time rail, with elapsed time measured from its first retained observation. Use the task, stage, kind and status filters, free-text search, or **Selected reports only** to narrow the visible observations. Click an evidence card (or its **View evidence** button) to inspect structured data in the right panel. Reset clears the filters. At narrow screen widths the panel stacks above the timelines.

Repeat `--task` for a subset, or omit it for all tasks with retained observations. `--tasks-root` overrides `ple/tasks`; `--run` selects a retained `vN_evidence/` directory (default `v2`). Explicitly selected tasks without retained milestone files are errors. Use a fresh `.html` output path outside the task tree; existing reports are never overwritten. No action rewrites the evidence or accesses task apps.

The vertical rail is ordered by saved file mtime (UTC), not execution timestamps. Equal times sort by task and relative path. Copies, restores and reruns can distort action chronology. Matching summary CSV pointers are marked **SELECTED**, even when they are not the latest observation. Coverage means local mandatory harness checks, not an official benchmark grade. Metadata-only rows are labeled `recorded`; empty, malformed or oversized gate reports are `unreadable`. Negative controls intentionally test bad candidates. Generic artifact-gate native-format limitations remain separate from engineering coverage.

The scan excludes private payloads, source files, environments, symlinks and logs. The panel includes bounded, allowlisted structured fields from basis registers, candidates, receipts, comparisons, coverage and artifact reports: requirement identifiers, counts, statuses, numeric observations/limits, units and artifact names/hashes when present. Raw text, method/evidence strings, bindings and application records are not embedded. Other records display metadata only. The HTML uses a self-contained CSP-hashed script; no external assets or runtime dependencies beyond Python 3.10+.

Tests (synthetic, offline):

```sh
python3 -m unittest discover -s tests -p 'test_evidence_timeline.py' -v
```
