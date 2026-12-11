---
name: engineering-workflow
description: "Use for engineering design, simulation and audit workflows."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [engineering, design, physics, simulation, audit]
    related_skills: [physics-modeling, numerical-simulation, engineering-verification]
---
# Engineering workflow (accuracy first)

## When to use

Use for realistic, ordinary civilian engineering and scientific tasks. Apply safety boundaries before selecting any method. Do not develop restricted weapon, offensive cyber, or biological dual-use capabilities; switch to safe high-level or defensive discussion where needed. This is decision support, not professional certification or authorization for hazardous real-world work.

Use this workflow within Hermes. Use the user's authorized inputs and project files. Do not search for hidden grading or reference answers. For a directory of blind engineering tasks, read each task's `instruction.md` first (and any referenced public `task.md`), map its sandbox-relative paths to its own public input tree, and put completed artifacts in that task's `output/` folder unless the user specifies another location. Preserve the source tree and exact required filenames, ZIP members, schemas, and literal stage tokens.

### Batch execution

For a batch, the user prefers independent subagents working **three tasks at a time**, unless a different concurrency is explicitly requested. Keep a tracked queue of distinct task folders, give each child its own absolute input/output and internal evidence paths, acceptance criteria, frozen receipt location, and explicit instructions to execute the task-specific verifier and bounded revision protocol below; dispatch exactly the next three (or the remaining smaller group). For an independent second run, use `<task>/v2/` for deliverables and `<task>/v2_evidence/` for the fresh basis, receipt, verifier, candidate snapshots and reports; preserve first-run `output/`, sources, and any earlier app instances. Follow the same pattern for later explicitly requested run versions. Treat the run number and material candidate revision as separate identifiers. Do not read previous solutions when asked for an independent rerun.

### Parent review

On the consolidated completion notification, independently reopen each returned artifact (check exact members, schema or build as applicable). Review the verifier's code, authorized input scope, source coverage and original receipt, then rerun the task-specific verifier, coverage and artifact gates against actual published files in a separate parent-review evidence directory. Recheck native-parser evidence and verify any claimed app mutations by exact-ID readback in the correct instance. Require each worker to return a compact reproduction record with exact paths, version, commands, dependencies/interpreter, report locations and unresolved IDs; this makes the parent review executable rather than dependent on a summary or ephemeral terminal state.

Have workers retain a reviewed task-root-relative recheck entry point with a consistent argument order (`DELIVERY VERSION FRESH_EVIDENCE_DIR`), a documented offline dependency specification (or pinned local container image), and no reliance on short-lived scratch environments unless a reproducible reconstruction command is supplied. It must not overwrite the delivery, frozen receipt or earlier evidence. Prefer invoking that entry point and reading its JSON reports over building long compound shell commands at each parent recheck; capture individual verifier/gate exits and summarize mandatory totals programmatically, not from an unbounded report dump. A runner's zero exit is not sufficient. Read the coverage and native-format dispositions and check that the requested version and final hashes match. These recheck steps reduce repeated command construction and review overhead. They do not relax any approval or verification gate.

A worker reporting `completed` means the worker exited, not that every task criterion passed. Assess omissions, blocked actions and safety-limited scope separately. Preserve useful partial artifacts, and report partial tasks separately from completed ones. If a child saved the requested artifact only in its mapped sandbox path, copy it byte-for-byte to the task's requested user-facing delivery root (`output/` by default, `v2/` for a second run) and verify the copy rather than moving or overwriting inputs.

### Batch approvals and recovery

Update the queue and dispatch the next group without another prompt while authorization permits. Identify tasks that require interactive approval (including app provisioning/authentication and final mutation) during batch planning; arrange those prerequisites in the parent’s interactive turn before fan-out, or reserve a parent continuation while the worker completes the authorized engineering artifact. Do not let an unavailable approval channel silently turn the requested app action into a proposed payload. Distinguish artifact produced, fully verified, useful partial, and awaiting parent verification; a saved artifact with a blocked recheck is not verified complete.

If an execution approval is denied or times out and the tool directs a pause, retain the current queue and published files, report the exact pending check, and wait for user authorization; do not retry, rephrase, delegate, or switch tools to obtain the blocked outcome.

On resume, check registered child status and the queue first. Do not start duplicates for live children. Retry only interrupted/failed tasks once their prior execution is terminal, inspecting their own existing outputs for a reusable complete candidate; a completed artifact is never overwritten just because another task was interrupted. Count completed task folders, not batch tracker rows. Report concise progress and verified outputs between batches.

### Batch reconciliation and evidence

At final reconciliation, enumerate the actual requested task folders and their selected delivery/evidence paths; distinguish complete, partial (only unresolved rows), incomplete (failed rows or missing required artifacts/actions), and not attempted. For a batch, retain one machine-readable summary CSV beside the task collection, with one row per requested folder, status, passed/total mandatory counts, failed/unresolved/missing IDs, delivery paths and hashes, actual parent-reviewed report path and concise caveats. Derive it programmatically from the final gate reports and on-disk deliveries; assert that requested and reported folder sets match and that each listed artifact exists. Refresh only the affected rows after an approved continuation, preserving historical evidence in the task evidence roots.

Do not create harness diagrams or add diagram-specific instrumentation during routine engineering tasks. Only when the user explicitly requests harness debugging or visualization, load the separate `harness-debugging` skill. Continue retaining the ordinary verification evidence regardless.

Keep run, candidate revision, execution log time, filesystem observation time and selected-report identity distinct; never infer exact execution order or a final pass from filenames or mtimes. Report independent local coverage as passed/total with unresolved IDs or their causes; these denominators reflect each task's own atomic register, not the blind grader's families or an external score. If aggregating counts for harness diagnostics, label them explicitly as local check coverage rather than a benchmark score, feasibility rate, or cross-task quality metric. Preserve the partial artifacts even when the tracker closes their execution. Do not modify unrelated tasks or use hidden test suites, grading services, hidden answers, or an unavailable oracle. Independently authored checks using authorized inputs and synthetic negative controls are required where applicable.

## Route the work

Load matching specialist skills via `skill_view` when available; combine them for coupled problems. Each specialist should use this workflow for substantive work.

| Need | Skill |
|---|---|
| First principles, equations, dimensions, idealizations | `physics-modeling` |
| ODE/PDE, FEM/CFD, solvers, convergence | `numerical-simulation` |
| Mechanics, structures, materials, civil components | `mechanical-structural-engineering` |
| Circuits, ordinary power systems, electronics, EM | `electrical-engineering` |
| Heat transfer, fluid flow, thermodynamics, HVAC | `thermal-fluid-engineering` |
| Feedback, instrumentation, measurement and identification | `controls-instrumentation` |
| Uncertainty, sensitivity, calibration, reliability | `engineering-uncertainty` |
| Alternatives, feasibility, trade-offs | `engineering-design-optimization` |
| Independent review, audit, evidence, technical exports | `engineering-verification` |

For civilian construction temporary works and shared-resource schedules, see `references/temporary-works-scheduling.md` for interval accounting, catalogue enumeration and independent daily replay.

## Mandatory requirements coverage gate

For substantive engineering tasks, use `references/requirements-gate.md`.

Before solving, derive an atomic register in `basis.json` from all authorized instructions and governing sources, independently review it for omissions, and execute `register` to freeze the baseline and retain its receipt.

For every candidate intended for completion, record actual observations, methods and evidence in `candidate.json` and execute `coverage` against that original receipt. Do not declare completion with any failed, missing or unresolved mandatory row, or a baseline mismatch. Independently inspect evidence and rerun after material revisions, copies or restored snapshots. For batch work the parent reviews source coverage, controls the receipt and verifies the final gate result.

The existing ledger `evaluate` command remains a candidate comparison tool, not a substitute for this gate. For trivial one-off calculations, an explicit sourced requirement/check table suffices.

## Mandatory bounded revision loop

For **every substantive engineering subagent**, load `references/bounded-revision.md` and `engineering-verification`. The worker must execute a task-specific verifier on the actual first candidate, produce coverage-compatible `candidate.json`, run full coverage and (for file tasks) the artifact gate, and inspect the real rows, exit statuses and underlying evidence.

Where failed/unresolved findings are actionable and revision is authorized, record IDs/paths, expected and observed values, evidence and cause; make a targeted revision in a new isolated versioned snapshot, rerun the complete verifier and both applicable gates, and compare actual reports for regressions via `scripts/revision_compare.py`. Retain the best independently verified candidate, not automatically the latest.

Default maximum is two material revisions after the initial candidate unless expressly authorized otherwise; stop earlier on verified success, no meaningful progress, missing evidence/authorization, audit-only scope, or safety boundaries. Preserve useful partial results and blockers.

Keep the source-reviewed basis/receipt frozen; re-freeze only for a documented source change with independent review and approval, never to force a pass. The parent independently reruns the verifier and applicable gates on the actual copied/published/restored candidate. No nested delegation is required; follow the batch concurrency policy above.

## Closed-loop workflow

1. **Basis:** Read the entire task, referenced files, drawing revisions, data and constraints. Record requirement IDs, source locations/revisions, units, sign/frame conventions, operating cases, mandatory versus preferences, expected outputs, uncertainties, and assumptions with justification. Treat conflicts and missing data as unresolved, not a pass. Ask only decision-critical questions. Use authorized references and verify applicability, edition and jurisdiction; never invent standards clauses or property data. Record a reproducible basis before selecting a design.
2. **Model:** Define system boundaries, unknowns, objective, loads, interfaces, governing laws, constitutive/closure relations, initial/boundary conditions and applicability. Check dimensions, signs, magnitudes, limiting cases and identifiability before running a detailed solver. Establish a hand/simple numerical reference calculation. Inspect actual available software and data; do not assume a package or licensed solver exists.
3. **Candidate:** Produce a coherent first candidate and required artifacts early. On archive-only tasks, make the complete prescribed archive as soon as the first candidate exists, including every required member and record; rebuild it after each material revision because loose files are not the scored submission and interruptions may leave an older archive on disk. Keep generators, large diagnostics and alternative snapshots in scratch, not in a submission with an exact membership contract.

   In delegated jobs, exercise the artifact generator at the first candidate, especially when it depends on Docker, a special interpreter or a tool requiring interactive approval. Do not leave all packaging until the worker's last call. A valid calculation or saved parameter vector is not a submission. Persist candidate parameters and a reproducible generator together, so the parent can complete a permitted blocked packaging step after obtaining any required approval. Check command exit status and the actual archive contents after regeneration, and verify that the published file corresponds to the selected candidate (e.g. compare its cost, configuration and check results with the candidate ledger).

   If approval is denied or times out, preserve the previous artifact and disclose its limitations; do not retry or use another route to the same action without authorization.

   Record parameters, scripts, solver settings, runs and source identifiers. Use tools for calculations, preserve raw results and machine-readable intermediate values; label provisional or unresolved values rather than inventing evidence or claiming results from unrun scripts. Allocate time for independent checks and final output.

   For a large repeated-item design, track coverage by required item and critical family as well as by file. Make a first coherent design/check pass across every item before deep optimization of any one. Reserve time for end-to-end verification and packaging. A populated workbook with placeholder quantities or absent route/structure/pull records is only a structural first candidate, not a complete design. Prioritize resolving missing hard-family item records over polishing costs or narrative detail.
4. **Verify:** Independently compute each mandatory observed value from source inputs/actual artifacts; compare to the sourced threshold with matching units and explicit tolerances. Check all operating and failure cases in scope, dimensional consistency, balances, convergence, plausibility and cross-interface consistency. For substantive permitted physical models, use `physics-modeling`'s physics-specific verification gate: execute applicable independent local/global balance diagnostics and verify constitutive laws, boundary conditions, assumptions and physical ranges against actual final outputs; document nonapplicability and unresolved findings. Distinguish numerical verification from real-world validation. A second run of the same equations is not independent evidence. For audits, collect evidence and findings rather than modifying the reviewed object unless authorized.
5. **Revise:** Follow the mandatory bounded revision protocol above. Invalid input or assumptions → input/basis; wrong equations or discretization → model/physics; failed constraints → design; export mismatch or missing evidence → deliverable/evidence. Change one meaningful hypothesis at a time where feasible. Recheck all requirements and deliverables with the complete task-specific verifier and gates after each material change, and compare gate evidence for regressions. Keep the best independently verified complete feasible candidate, or an explicitly incomplete/unresolved candidate if none feasible. Optimize only among verified feasible candidates; do not redefine mandatory limits to make a candidate pass.
6. **Finish:** For file-producing tasks, load `engineering-verification` and run its artifact integrity gate on actual final files against a manifest derived from the user’s task instructions. Retain evidence outside the submission; re-run after copying, rebuilding, or restoring a candidate. Do not declare completion or set the ledger candidate's `complete` flag while mandatory artifact checks fail or remain unresolved. For unsupported formats, require the documented independent native-parser evidence. Reopen actual final files, independently recalculate important values, verify units, references, formats, content, and output paths. Restore the chosen consistent snapshot if needed. Disclose limitations, failed/unresolved criteria and whether validation is analytical, simulated, measured, or not done. Avoid overstating readiness or safety; safety-critical designs require qualified review and applicable tests before implementation.

## Evaluate and improve the engineering harness

For requests about Peon's PLE competition performance, harness correctness, or continuous improvement, use `references/harness-evaluation.md`. Treat the external evaluator and solving harness as separate systems. Never supply graders, reference solutions, prior task-specific answers or evaluator artifacts to the solver. Implement harness improvements phase by phase: freeze the experiment contract, validate independent civilian test fixtures, package one isolated intervention, run regressions, then measure matched trials and select the next change from evidence. When live evaluation is blocked, complete and verify authorized offline phases, record the exact remaining prerequisites and resume commands, and leave performance and promotion explicitly unproven. Pin a clean model-matched baseline and compare repeated official scores before claiming improvement; local gate coverage, passing software tests and a validated submission manifest are separate evidence levels, not evidence of benchmark performance. Improve observed failure mechanisms with generic regression fixtures and independently reviewed negative controls, not task-specific patches or more prompts by default. Keep a usable permitted deliverable even when an engineering finding cannot be resolved; do not lower acceptance criteria or misrepresent its status to improve a score.

## Portable evidence ledger

The bundled Python helper uses only the standard library. Resolve its absolute path relative to this skill directory; run it via terminal in your project. Store working files/ledger outside final deliverables, not inside the installed skill. Read `references/ledger.md` for exact schemas and limitations. The helper compares supplied values; it cannot verify physics, evidence correctness, completeness, dimensional equivalence or regulatory compliance. Use it for nontrivial tasks with multiple explicit requirements/candidates; for small calculations an explicit table suffices.

```sh
python3 <skill-dir>/scripts/engineering_workflow.py --help
python3 <skill-dir>/scripts/engineering_workflow.py register basis.json > register-receipt.json
python3 <skill-dir>/scripts/engineering_workflow.py coverage basis.json candidate.json register-receipt.json > coverage-report.json
python3 <skill-dir>/scripts/engineering_workflow.py evaluate basis.json candidate.json ledger.json
python3 <skill-dir>/scripts/engineering_workflow.py package deliverables.zip report.pdf results.csv
```

Record the user-facing result in the requested format, with traceable inputs/evidence and measured/checkable outcomes. If a task also requires a state change in a locally exported project-management application, follow `references/local-task-apps.md` for isolated application provisioning, verified creation, and portable exports. Never expose hidden/unrelated local files. Do not silently install packages or run expensive analyses without scope and resources established.
