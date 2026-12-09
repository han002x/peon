# Engineering evidence timeline

From repository root:

```sh
python3 tools/evidence_timeline.py --task data-center-site-model --output output/evidence-timeline-site-v2.html
python3 tools/evidence_timeline.py --run v2 --output output/evidence-timeline-all-v2.html
```

Open the HTML file locally. Repeat `--task` for a subset, or omit it for all tasks with retained observations. `--tasks-root` overrides `ple/tasks`; `--run` selects a retained `vN_evidence/` directory (default `v2`). Explicitly selected tasks without retained milestone files are errors. Use a fresh `.html` output path outside the task tree; existing reports are never overwritten. No action rewrites the evidence or accesses task apps.

The vertical rail is ordered by saved file mtime (UTC), not execution timestamps. Equal times sort by task and relative path. Copies, restores and reruns can distort action chronology. Matching summary CSV pointers are marked **SELECTED**, even when they are not the latest observation. Coverage means local mandatory harness checks, not an official benchmark grade. Metadata-only rows are labeled `recorded`; empty, malformed or oversized gate reports are `unreadable`. Negative controls intentionally test bad candidates. Generic artifact-gate native-format limitations remain separate from engineering coverage.

The scan excludes private payloads, source files, environments, symlinks and logs; it renders only allowlisted milestone names and bounded gate-summary fields. There are no external assets or runtime dependencies beyond Python 3.10+.

Tests (synthetic, offline):

```sh
python3 -m unittest discover -s tests -p 'test_evidence_timeline.py' -v
```
