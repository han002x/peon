# Requirements register and coverage gate

Use for substantive civilian engineering tasks before solving and before declaring completion. The register is an internal working artifact, not a replacement for the user's requested deliverable or schema. Keep it and all check records outside exact-member submissions. No grading oracle is required.

## 1. Derive and review the register

Read all authorized task instructions and referenced governing documents. Review each source, including tables, drawings, cases, required file formats, paths, requested calculations and report contents. For every binding obligation, record one atomic requirement with a stable ID, exact source location/revision, criterion, verification method, and mandatory flag. Split conjunctions, lower/upper limits, and distinct operating cases. Track preferences as optional; do not downgrade obligations. Record disputed or missing mandatory criteria as `kind: unresolved` rather than silently excluding them.

Only mark an obligation inapplicable after an evidence-backed applicability review; retain its rationale in the working basis or an optional row. A mandatory row cannot pass via `not_applicable`.

Independently compare the original sources against the register. Use a second reviewer for complex tasks. Check obligations omitted from the register as well as incorrectly transcribed constraints. Reconcile omissions and conflicts before freezing. Record the source review and revisions in the basis. The CLI cannot discover requirements from prose or establish that a source citation is genuine.

Use the existing ledger's `basis.json` and `candidate.json` formats, with the additional required fields below. Example (illustrative only):

```json
{
  "requirements": [
    {"id":"R1","mandatory":true,"source":"spec rev A §2","criterion":"Maximum displacement in service load case","method":"Independent calculation","kind":"numeric","operator":"<=","limit":10,"unit":"mm"},
    {"id":"R2","mandatory":true,"source":"request §3","criterion":"Final report includes drawing revision","method":"Inspect delivered report","kind":"manual"},
    {"id":"R3","mandatory":false,"source":"request §4","criterion":"Prefer a compact summary","method":"Inspect summary","kind":"manual"}
  ]
}
```

`id` must be a unique nonblank string with no leading/trailing whitespace. `mandatory` is a JSON boolean; at least one mandatory requirement is required. `source`, `criterion`, `method` are nonblank strings. `kind` is `numeric`, `manual`, or `unresolved`. A numeric row requires `operator` (`<=`, `>=`, `<`, `>`, `==`), finite numeric `limit` (not a boolean), and a nonblank `unit`. Use `1` for dimensionless and convert units explicitly outside the gate. Numeric equality is exact; encode sourced tolerances as explicit bounds. Manual/unresolved rows do not take numeric threshold fields. Preserve cases, uncertainty, assumptions, and review notes as additional basis fields, all subject to the freeze.

Freeze before design/calculation:

```sh
python3 <skill-dir>/scripts/engineering_workflow.py register basis.json > register-receipt.json
```

Check exit code 0. Keep the original basis and receipt under reviewer/parent control, separate from solver-writable outputs. The receipt records SHA-256 of canonical JSON for the whole basis and mandatory/optional IDs. Key reordering or whitespace does not change the fingerprint; changed values, requirement ordering, deletion, addition, and mandatory flag changes do. The receipt detects accidental drift, not malicious replacement of both files.

Re-freeze only after a documented substantive source/basis correction and independent re-review; retain previous versions and invalidate old verification evidence. Never regenerate the receipt merely because a design fails.

For a purely clerical source locator error (for example, the wrong paragraph number for a correctly identified requirement), keep the original frozen basis and receipt for historical comparison. Independently reopen the governing source at the corrected locator, confirm applicability and that the criterion, numerical limit, units, cases, and verification method are unchanged, and read back the actual delivered register's corrected citation. Record the old and new locators, source evidence, affected IDs and reviewer disposition in a separate parent-review note. If the source meaning or acceptance criterion differs, this is not a locator-only correction; follow the substantive re-freeze rule or leave the ID unresolved.

## 2. Record observations and execute coverage

The check record is compatible with the candidate ledger. Capture actual observations from authorized inputs and delivered artifacts; recompute critical values independently. `method` names the method actually used, `evidence` locates the real calculation, measurement, artifact section, parser output or review finding. Do not substitute fabricated evidence or a generic assertion. Include candidate version and artifact names when available. Example:

```json
{
  "version":"v1",
  "checks":[
    {"requirement_id":"R1","observed":8.2,"unit":"mm","method":"Recompute from raw loads","evidence":"checks/recompute.csv row 4"},
    {"requirement_id":"R2","status":"pass","method":"Read delivered report","evidence":"report.pdf page 2"}
  ]
}
```

Record exactly one check per requirement ID. The gate rejects duplicate, unknown or malformed IDs. Numeric checks are recalculated instead of trusting a claimed status; a conflicting explicit non-pass status cannot be accepted as pass. Manual rows require explicit `pass` or `fail` plus method and evidence; absent or unknown dispositions are unresolved. Missing checks, blank method/evidence, mismatched units, nonnumeric observations, and unresolved requirement kinds never pass. Duplicate JSON keys and non-finite numeric JSON input are rejected.

Optional missing/failed checks are reported but not release blockers.

```sh
python3 <skill-dir>/scripts/engineering_workflow.py coverage basis.json candidate.json register-receipt.json > coverage-report.json
```

Exit 0 = every mandatory row passes; 1 = a mandatory row fails or is unresolved; 2 = invalid input or frozen baseline mismatch (diagnostic on stderr, no valid report). `status` is `fail` if any mandatory row fails, `unresolved` if no mandatory failure but unresolved rows exist, otherwise `pass`. `mandatory` and `optional` each report total, checked (a check record exists, not necessarily adequate), passed, and failed/unresolved/missing ID lists. Missing IDs are a subset of unresolved. `results` contains the complete matrix with expected criterion, source, method, observation, evidence, disposition and reason for every registered row. A coverage pass does not assert evidence authenticity, source completeness, physical accuracy or real-world validation. Independently inspect those. Never average results to compensate for a mandatory failure.

## 3. Release and revise

Follow `references/bounded-revision.md`: execute the task-specific verifier for every substantive candidate and review actual gate rows and evidence. If coverage fails and a revision is authorized and feasible, record the failed/unresolved IDs, evidence and cause; revise in a new isolated candidate version and rerun the complete verifier and full coverage command against the same frozen receipt.

Run the separate artifact integrity gate where applicable and compare reports with prior candidates for regressions. Repeat within the bounded revision budget; preserve the best verified snapshot. On each restored snapshot or final copied artifact, rerun the verifier and applicable gates on the actual files. Both gates (with independently reviewed native-parser disposition where applicable) must be satisfied before declaring task completion. Preserve useful incomplete candidates and state remaining unresolved/failed IDs. For an audit, report substantiated findings rather than altering the audited object; adapt pass criteria to the required audit work rather than conformance of the audited design itself.

In batch work, the parent/reviewer independently checks the register against authorized sources, holds the frozen receipt, and reruns coverage on the final check record and verifies underlying evidence before counting a task complete. The existing `evaluate` command remains backward compatible for candidate comparison; a ledger feasibility pass, or a `complete` artifact flag, is not a coverage pass. No gate output is a professional certification.

Run regression tests with `python3 -B -m unittest discover -s <skill-dir>/scripts -v`.
