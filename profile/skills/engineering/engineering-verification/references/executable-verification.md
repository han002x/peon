# Task-specific executable verification

For substantive, permitted civilian engineering work, generate and run an independent verifier for **this task** before claiming completion. This adds to, but never replaces, `engineering-workflow/references/requirements-gate.md` and `artifact-validation.md`. Use only the authorized task instructions, governing sources and actual inputs/outputs. Do not use a hidden grader, expected-answer service, or external oracle.

Do not use this workflow for restricted engineering, cyber or biological applications.

## Protocol

### 1. Plan from sources

Independently review source obligations, cases, tolerances and units. Agree on the verification methods and freeze the requirement register with a reviewer-held receipt before solving. Derive independent checks for critical numeric results and cross-artifact consistency, and define separately which requirements need native inspection, professional review, physical tests or other evidence.

Verify what the task actually asks (e.g., an audit's findings, not necessarily compliance of its audited object).

### 2. Write task-specific verifier code

Generate or adapt a read-only program in an internal evidence/work directory. Use explicit inputs and actual final deliveries (or actual archive member bytes/results), not a solver-generated check ledger, self-reported pass flags, staging files, or just the generator's formulas. Recompute using independently derived equations, balance laws, reference calculations or alternate algorithms where possible.

Match each observation to a frozen ID, exact unit, case and evidence. Test a known-good fixture and a deliberately corrupted copy that violates a real criterion, where practical. Preserve negative-control results separately. Never corrupt authorized originals or delivered files.

### 3. Review before running

A reviewer independently inspects the entire source/dependencies, formulas, paths, data provenance/scope and command before any generated code is executed. For long generated verifiers, first inventory imports, file/process operations and entry points with static parsing, then review the relevant complete code in bounded pages. A truncated tool preview or static inventory alone is not a review.

Include orchestration wrappers and any generated builder that the check executes. Limit reads to explicit authorized, quiescent inputs and deliverables and writes to internal evidence. Use available trusted parsers, bounded reads and least privilege as appropriate.

No shell/eval of artifact strings, active documents, arbitrary artifact-provided code/commands, secret collection, network access or unapproved dependency installation. If code/data scope is unsafe, unknown, or cannot be reviewed, do not run it. Leave the affected check unresolved.

### 4. Run and record

Use a unique candidate version for each material revision and a fresh run ID/evidence location for every invocation. A publication recheck of unchanged bytes retains the candidate identity. Keep its separate run record out of material-revision comparisons.

Retain reviewed verifier source (and dependencies/config/version or equivalent reproducer), command/arguments, tool/runtime versions where relevant, actual stdout/stderr and exit status, and raw check evidence (values, units, row/page/case locators, calculations and discrepancies).

Document an executable task-root-relative recheck command plus the tested environment resolution command or pinned dependency/container specification, not just an absolute path to a temporary virtual environment. Use a fresh evidence directory supplied as an argument. The recheck must not overwrite the published artifact or previous evidence.

For composite shell runners retain individual command exit codes and inspect all gate reports, since the wrapper's final zero status can come from saving a report after an earlier failed check. Design the runner to accept explicit delivery/version/evidence arguments and emit a short summary while saving full raw reports. Validate that any expected output exists in the fresh evidence directory before consuming it.

In a large batch, read compact JSON summaries (mandatory total, checked, passed, failed, unresolved, missing, native parser disposition) alongside targeted raw evidence rather than streaming complete large reports for every worker. Bind the record to each exact authorized source input and actual delivered artifact by SHA-256 or equivalent immutable revision binding. Record paths and verifier source binding.

Keep all internal code/records outside the submissions. Retain only authorized data. Missing/invalid data or crashed/incomplete code must fail or be unresolved, not produce a default pass or use a stale record. Re-run after material revisions, copies or restored snapshots, from the new actual artifacts. If inputs or code changed mid-run, invalidate the evidence.

### 5. Gate and review

Emit/check coverage-compatible observations, execute `coverage` with the original frozen basis and receipt, and run the separate artifact integrity gate on file deliveries. Retain both reports and exit statuses. A verifier pass alone, a coverage pass alone or readable files alone do not justify completion. Report every failed/unresolved mandatory ID and repair/re-run rather than changing acceptance criteria.

The parent/reviewer reopens the actual evidence (not a summary), rechecks source mapping, formulas and input/artifact/source bindings against the final snapshot, reruns the frozen coverage and artifact gates, and independently reproduces critical checks where feasible. A hash binds bytes, not their validity. The coverage CLI does not enforce extra binding fields or authenticate evidence.

### Candidate record

Use the existing coverage schema (one entry per frozen ID; numeric observations, not precomputed dispositions). Additional provenance fields such as `bindings` are allowed. The parent checks them independently. For example:

```json
{
  "version": "run-007",
  "checks": [
    {"requirement_id":"INV-BAL","observed":0,"unit":"count","method":"Sum absolute per-item closing-count errors","evidence":"See retained per-item recomputation and observed closing rows"},
    {"requirement_id":"INV-SET","status":"pass","method":"Compare item sets","evidence":"Source and delivered item keys compared; see retained lists"}
  ]
}
```

A programmatically determined discrete criterion may use `status` on a manual-kind row when its evidence directly establishes the criterion. For genuinely manual criteria retain an independent review finding and exact evidence. Heuristic checks (e.g., keyword scans, plausibility bounds) may help identify defects but are not proof of a requirement they cannot establish.

Mark missing or inconclusive checks `unresolved` without a fabricated numeric observation. A failed/missing verifier execution blocks completion even if some unrelated checks pass. A successful computation verifies only its stated model/data and criteria. It is not physical validation, commissioning, real measurement or certification.

## Runnable example: civilian office inventory balance

`scripts/verify_inventory.py` uses only Python's standard library. It parses the original stock movements and actual delivered closing-count CSV, checks exact unique item membership, and independently computes expected closing = opening + received − issued. The sum of absolute per-item errors must equal zero, so offsetting errors cannot cancel.

It refuses malformed/missing CSV, duplicate/blank/padded item IDs, noninteger or negative counts, empty files and inconsistent source issuance. This is a small read-only example, not a general solver or an inventory inspection. Use it only on reviewed small CSVs at explicit authorized paths. Replace IDs, schemas, case coverage, acceptance criteria and methods for other permitted tasks.

Example contract (for demonstration only): §1 list exactly the original unique items; §2 each closing count equals opening + received − issued, in whole counts, without tolerance. Prepare the following in a scratch work directory, with no submitted evidence. The test fixtures are illustrative, not fabricated evidence for a real task.

In an actual task the reviewer keeps the register receipt separately from solver-writable outputs.

```sh
V="${HERMES_HOME:-$HOME/.hermes/profiles/peon}/skills/engineering/engineering-verification"
W="${HERMES_HOME:-$HOME/.hermes/profiles/peon}/skills/engineering/engineering-workflow"
WORK=$(mktemp -d "${TMPDIR:?}/inventory-demo.XXXXXX")
mkdir -p "$WORK/evidence/good" "$WORK/evidence/bad" "$WORK/good" "$WORK/bad"
cat > "$WORK/stock.csv" <<'CSV'
item,opening,received,issued
paper,12,5,4
pens,8,3,2
CSV
cat > "$WORK/basis.json" <<'JSON'
{"requirements":[
  {"id":"INV-SET","mandatory":true,"source":"Example contract §1","criterion":"Exactly all source items, uniquely listed","method":"Compare item sets","kind":"manual"},
  {"id":"INV-BAL","mandatory":true,"source":"Example contract §2","criterion":"Each closing count equals opening + received - issued","method":"Sum absolute per-item errors","kind":"numeric","operator":"==","limit":0,"unit":"count"}
]}
JSON
printf '%s\n' '{"files":[{"path":"closing.csv","columns":["item","closing"],"rows":2,"numeric_columns":["closing"]}]}' > "$WORK/manifest.json"
# Inspect the verifier source and data scope independently BEFORE the following execution.
cp "$V/scripts/verify_inventory.py" "$WORK/evidence/verifier.py"
# Retain exact commands, output and return codes; call in an if/|| context for expected failures.
capture() {
    label=$1; shift
    printf '%s\n' "$@" > "$E/$label.args"
    if "$@" > "$E/$label.json" 2> "$E/$label.stderr"; then rc=0; else rc=$?; fi
    printf '%s\n' "$rc" > "$E/$label.exit"
    return "$rc"
}
E="$WORK/evidence"
# Freeze before creating deliveries.
capture register python3 "$W/scripts/engineering_workflow.py" register "$WORK/basis.json" || exit 1
printf 'item,closing\npens,9\npaper,13\n' > "$WORK/good/closing.csv"
# Negative control: wrong per-item counts, same total; distinct snapshot, never modify final delivery.
printf 'item,closing\npens,13\npaper,9\n' > "$WORK/bad/closing.csv"
for case in good bad; do
    E="$WORK/evidence/$case"
    capture verify python3 "$WORK/evidence/verifier.py" --version "example-$case" "$WORK/stock.csv" "$WORK/$case/closing.csv" || :
    capture coverage python3 "$W/scripts/engineering_workflow.py" coverage "$WORK/basis.json" "$E/verify.json" "$WORK/evidence/register.json" || :
    capture artifacts python3 "$V/scripts/verify_artifacts.py" "$WORK/$case" "$WORK/manifest.json" || :
    sha256sum "$WORK/stock.csv" "$WORK/$case/closing.csv" "$WORK/evidence/verifier.py" > "$E/bindings.sha256"
    printf '%s\n' "$case (verifier, coverage, artifact exit codes):"
    cat "$E/verify.exit" "$E/coverage.exit" "$E/artifacts.exit"
done
printf 'Evidence: %s\n' "$WORK/evidence"
```

Expected exits for the three commands: good `0,0,0`, bad `1,1,0`. Inspect `verify.json` (actual per-item evidence and SHA-256 bindings), `coverage.json` (bad `INV-BAL` observed 8, failed), and `artifacts.json` (both structurally valid). The example verifier exits 0 when its scoped criteria pass, 1 on semantic mismatch (candidate JSON still emitted), 2 on invalid/unreadable data or arguments (stderr, no candidate).

On 2, preserve the diagnostic and exit. Do not use a stale candidate or claim coverage. The script requires a nonblank `--version` identifying the candidate. Choose distinct versions for material revisions, and retain separate evidence directories for repeated checks of the same candidate. Compare the candidate bindings with the separately computed hashes and reopen actual evidence before release.

Set paths appropriately for profiles other than peon.

Run the CLI integration/regression tests without installing anything:

```sh
python3 -B -m unittest discover -s "$V/scripts" -v
```
