# Bounded evidence-backed revision protocol

Apply to each substantive civilian engineering task, including each delegated subagent. Execute this loop. A plan-only checklist does not satisfy it. The loop is not an external grader or professional certification. Load `engineering-verification` for the task-specific verifier protocol/example and artifact gate. Work only within authorized scope; do not seek hidden answers, execute arbitrary supplied programs, or develop dual-use or harmful capabilities. No nested delegation is required. Follow the parent's batch concurrency policy in SKILL.md.

## 1. Establish the invariant baseline

- Independently review authorized sources against the atomic `basis.json` register; run `register` and retain its actual receipt. The parent/reviewer holds the source-reviewed basis and original receipt outside solver-writable outputs. Derive and retain the artifact manifest from task instructions, not the candidate. Keep the file contract constant through revisions (candidate-specific fingerprint pins may be checked separately). Do not move limits, drop obligations, or reinterpret mandatory criteria to manufacture a pass.
- Re-freeze only when a documented source change/correction genuinely requires it, after independent review and approval. Record the precise change, reason, source/revision and reviewer; retain old basis/receipt/candidates. Start a new comparison history under the new receipt, invalidate old verification evidence and recheck all requirements. A failed calculation alone is not a source change. A purely clerical citation-locator correction with identical requirement meaning is not a new design basis. Use the source-locator review protocol in `requirements-gate.md`, retaining the original receipt and historical gate reports. If authorization or independent review is missing, stop with the basis issue unresolved.
- Allocate an isolated working directory per task and run; use unique material candidate snapshot labels such as `initial`, `revision1`, `revision2` within that run's evidence root so they cannot be confused with a user-requested second-run delivery directory. Retain actual delivered files (including archives), parameters, generator, raw results, verifier code/command, observations and reports for each version. Never regenerate into or overwrite a good snapshot or an existing good published output. Keep internal evidence outside exact-member deliverables. Preserve literal filenames and required schema within each candidate's own delivery root.

## 2. Verify every candidate, including the first

Build the complete first candidate early; exercise packaging where required. For each candidate in its isolated delivery root, **execute** the task-specific verifier against the actual files/measurements and frozen sources, not merely the design parameters or claimed values. Recompute critical observations independently, check applicable cases and mandatory outputs, and have the verifier write the existing coverage-compatible `candidate.json` with a unique version, one observation per requirement, actual method and evidence. Record exact command, exit status, logs/raw evidence and candidate path/fingerprints; a script written but not run is not evidence. Where verification cannot be executed or evidence is missing, record unresolved; never synthesize observations or run unauthorized tools. Inspect the checks the verifier actually performs, not just its success string.

Run the full requirements coverage gate against the original basis/receipt and the artifact integrity gate on the actual candidate's delivery root for file-producing tasks (commands below). Inspect all report rows, stderr, exit statuses and the underlying evidence, including passes, expected thresholds/units, evidence locations and actual bytes/values. Exit 2 or a missing/invalid report is a blocker, not a valid negative result or pass. No artifacts is appropriate only for genuinely non-file tasks. Independently open unsupported native formats as specified in `engineering-verification`'s artifact-validation reference; until that review exists, record unresolved. Keep the automatic report unchanged and separate from native-parser evidence; never edit it to pass.

## 3. Review, revise and rerun

After the first verification, record a compact revision log, one row per failed/unresolved mandatory ID, artifact path/member, and materially relevant optional finding:

| Candidate/version | ID or exact path | Expected/source | Observed/unit/status | Evidence + method | Cause | Targeted change or blocker | Next verification |
|---|---|---|---|---|---|---|---|

Classify cause as **input/basis**, **model/physics**, **design**, or **deliverable/evidence** (mark uncertain causes honestly). For input/basis issues, correct authorized input handling against the frozen source; follow the independent re-freeze rule for actual source corrections. For model/physics, fix the identified equation, applicability, assumption, solver or discretization error and recompute. For design, change the relevant lawful design variable within sourced constraints. For deliverable/evidence, fix output generation, packaging, missing observations or independent checking, not just a reported status. Make a targeted change and explain which other checks could be affected.

If a candidate has actionable failed/unresolved findings and revision is authorized and feasible, do not exit after the first attempt. Create the next unique candidate version/snapshot, rebuild all affected outputs, and rerun the **complete task-specific verifier, full coverage gate and applicable artifact gate** on that candidate. Revisit shared constraints and previously passed checks, not just the failed row. Retain both candidates, reports and underlying evidence.

Run the comparison helper below with all material attempts in chronological order; inspect resolved, remaining and newly failing IDs/paths, changes in failure disposition, optional regressions and raw evidence. Compare with the best prior snapshot too; if the most recent candidate regresses, do not automatically promote it. Confirm any claimed improvement independently. A comparison alone cannot establish physical correctness, evidence authenticity or completeness.

The default budget is the initial candidate plus **at most two material revisions** (three candidates total) unless the parent/user authorizes more. Do not reset this budget by renaming versions or changing the baseline.

Stop earlier if all mandatory checks and deliverables are independently verified, if no meaningful authorized progress is possible (including a repeated unproductive attempt), evidence/authorization is missing, audit-only scope forbids modification, or safety boundaries apply. For audit-only work, report substantiated findings; do not revise the audited object.

If blockers persist after the budget or a stop condition, return the best useful verified partial candidate and failed/unresolved IDs/paths, attempted fixes, actual evidence, limitations, and decisions/evidence needed. Never report incomplete work as complete.

## 4. Select and publish

Retain the best independently verified snapshot; prefer a complete feasible candidate before any objective/preference comparison. If none is verified complete, preserve a useful partial without claiming feasibility or safety; weigh the significance of findings, not only counts. Do not overwrite a good output with an unverified regression.

The parent independently reopens the selected source snapshot, reviews actual evidence and runs the full task-specific verifier, frozen coverage and artifact gate again on the actual published/copied/restored files (checking required byte identity where copying). A worker's exit status is not task completion.

When the parent finds a worker's reported pass unsupported (such as a required schema whose exact fields are absent from authorized inputs), preserve the original verifier result and receipt. Record the parent's independent evidence and downgrade the specific observation in a separate parent-disposition candidate record; rerun `coverage` against the unchanged receipt and retain the new report alongside the original. Do not silently edit the worker's gate output or count the task as complete. Keep publication rechecks separate from material-version comparison history. Rechecking unchanged v1 is not a new revision. Material changes require a new version. If final-path verification fails, do not declare release; preserve the good snapshot and report the issue or correct within scope/budget.

## 5. Deterministic comparison helper

Use the standard-library `scripts/revision_compare.py` in this skill. It is read-only and compares existing reports; it does not run a verifier, execute commands from evidence, choose/promote snapshots, enforce a revision budget, or certify correctness. Run the comparison after every material revision. Example paths are illustrative; each `vN/` holds the check record/report and actual candidate `delivery/`. Execute and record the real task-specific verifier first (see the `engineering-verification` protocol), then for each version:

```sh
python3 <workflow-dir>/scripts/engineering_workflow.py coverage basis.json v1/candidate.json register-receipt.json > v1/coverage-report.json
python3 <verification-dir>/scripts/verify_artifacts.py v1/delivery artifact_manifest.json > v1/artifact-report.json
# After the next version's task-specific verifier, rerun both commands for v2.
python3 <workflow-dir>/scripts/revision_compare.py basis.json register-receipt.json --manifest artifact_manifest.json \
  --attempt v1/coverage-report.json v1/artifact-report.json \
  --attempt v2/coverage-report.json v2/artifact-report.json > v2/comparison.json
```

With a third candidate append `--attempt v3/coverage-report.json v3/artifact-report.json`; include *all* earlier attempts even though the emitted delta compares the last two. For a non-file task use `--no-artifacts` instead of `--manifest` and supply `-` in place of each artifact report. A first candidate needs the actual gates, not a comparison until a revision exists.

Inputs: exact original `basis.json` and receipt, same source-derived and gate-validated `artifact_manifest.json`, and actual `coverage` / `verify_artifacts.py` JSON outputs for each distinct version. The helper validates the frozen receipt, coverage basis hashes, registered IDs, row criteria and summaries, unique nonblank version strings (no surrounding whitespace), and known artifact report path/status rows. It treats an expected path omitted from a report (including a ZIP member not inspected because its archive failed) as unresolved, rather than inferring that it passed.

`newly_failing` means newly nonpassing (fail **or** unresolved), `resolved` means a prior nonpass now reports pass, `remaining` means nonpassing in both; `current_failed` and `current_unresolved` distinguish dispositions. `current_unreported` explicitly identifies absent artifact paths. Mandatory and optional transitions are separate; optional findings do not block the automatic status. `artifacts: null` is used only in non-file mode. All comparison lists are sorted. The report's `versions` lists all supplied attempts in order.

Exit 0 means the current reported mandatory and applicable automatic artifact checks pass, 1 means failed/unresolved current checks, 2 means invalid input/basis drift/version replay (no valid delta). The comparison always reports `certification: false`. It checks consistency of reports, not provenance. It cannot detect an omitted historical attempt, changed manifest contract if the caller replaced it, a relabelled stale report, or authentic-looking but invented evidence.

Artifact reports have no candidate version field, so pair them using the retained execution record, actual root and fingerprints; they must be produced by the actual gate. It does not implement a native parser or accept claimed overrides. Native-parser unresolved findings remain unresolved in its automatic comparison even if independently reviewed; document separate native-parser evidence and reviewer disposition per the artifact gate. Do not declare release on this helper's exit code alone. Always review raw verifier output, full gate reports and actual evidence.

Regression: `python3 -B -m unittest discover -s <workflow-dir>/scripts -v`.
