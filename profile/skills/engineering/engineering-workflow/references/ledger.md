# Ledger usage and contract

Run from the working directory where candidate artifact paths resolve. The bundled helper uses only the Python standard library. Run the bundled smoke/regression suite with `python3 -m unittest discover -s <skill-dir>/scripts -p 'test_engineering_workflow.py' -v`.

For substantive tasks, execute the strict register and coverage gate in `references/requirements-gate.md` and the bounded revision protocol in `references/bounded-revision.md`. These use the same basis/candidate format with source, criterion, planned and actual method, and a frozen baseline receipt. Review actual verifier, coverage and artifact evidence for every candidate, then compare reports using `scripts/revision_compare.py` after a material revision. The legacy examples below describe the original candidate ledger interface only; ledger feasibility alone does not authorize completion or promotion over a previously verified snapshot.

## Basis example (illustrative, not a real requirement)
```json
{"requirements":[{"id":"R1","mandatory":true,"source":"specification rev A, section 2","operator":"<=","limit":10,"unit":"mm"},{"id":"R2","mandatory":true,"source":"request section 3","kind":"manual"}],"objective_direction":"minimize"}
```
Include revision, scenarios and assumptions in additional basis fields so changes affect basis equality. Source strings refer to actual evidence. Do not use example strings as evidence.

For numeric comparisons use `<=`, `>=`, `<`, `>`, `==`; convert to a common explicitly named unit outside the helper and use `1` for dimensionless values. Encode cases and upper/lower bounds as distinct IDs. Equality is exact. Express justified tolerances as separate bounds. Use independent unrounded values and check uncertainty separately. For manual checks, the helper recognizes only explicit supported pass/fail with evidence. Keep unknowns unresolved.

## Candidate example
```json
{"version":"v1","checks":[{"requirement_id":"R1","observed":8.2,"unit":"mm","evidence":"checks/recompute.csv, row 4","failure_type":"design"},{"requirement_id":"R2","status":"pass","evidence":"checks/audit.md, item 2"}],"complete":true,"artifacts":["report.pdf","results.csv"],"objective":42.0}
```
`failure_type`: input, assumption, model, physics, design, deliverable. Each candidate version and check ID must be unique. Set `complete` only after independently confirming every required deliverable is present; list files (not directories) with distinct basenames. Include the artifacts used for later verification and record mapping back to required paths. Ledger copies files beside itself under `snapshots/<sequence>`; it does not restore them automatically. Do not delete evidence referenced by a candidate. Keep ledger outside final output unless requested. Avoid concurrent updates to a single ledger.

Exit codes: 0 pass, 1 fail/unresolved, 2 CLI input/file error (other uncaught errors may occur). `best_version` prefers a complete snapshot with all mandatory requirements passing under the current basis, then a finite numeric objective when all feasible candidates provide one. If none passes, it picks the snapshot with fewest nonpassing mandatory checks. This fallback is not safe or acceptable by default. Read every result. Changing basis invalidates old candidate promotion; re-evaluate with a new version. Manually inspect evidence quality, sign, units, scenarios, objective units, and validity of candidate completeness.

`package` checks required member names (including `output/` prefix alternatives) and CRC integrity only, not content, duplicates, path safety or semantic compliance. Inspect archive members and payloads independently; never extract untrusted archives blindly.

Before setting `complete: true`, apply the artifact integrity gate documented in `engineering-verification/references/artifact-validation.md`. The legacy `package` command remains a limited membership/CRC helper (including its `output/` alias behavior), not a strict artifact acceptance gate. The ledger does not automatically consume the independent report. Keep the report with the candidate's working evidence and rerun on restored/final artifacts. A ledger pass is not proof of deliverable integrity.
