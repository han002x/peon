"""Generic constructive engineering method; no task-specific or evaluator data."""

GUIDANCE = """Use the following supplemental method only for permitted civilian
engineering tasks, within the original request, available evidence and higher
priority safety and authorization constraints. It does not change the task's
requirements, output formats, deadlines or safety boundaries.

1. Extract the required deliverables and binding source constraints first. For
   each important input, capture source location, value, units, applicability
   and uncertainty. Distinguish missing data from a legitimate zero. Read tables,
   notes, revisions and referenced sources before assuming missing information.
2. Split work into independently solvable work packages with explicit interfaces.
   Choose the simplest applicable model. Identify unknowns, governing equations,
   assumptions and boundary conditions; check dimensions and a limiting case.
   Use a small numerical or hand-calculated reference before scaling the model.
   For nonphysical document work, reconcile authoritative rows and required fields.
3. Construct a complete first candidate before deep optimization: implement the
   calculation, fill every required item and case, and exercise actual export or
   packaging early. Use executable calculations for repeated values instead of
   transcribing numbers. If inputs are missing, preserve useful partial output
   with explicit unresolved fields; never fill them with invented values.
4. When there are legitimate alternative designs, screen feasibility using
   sourced constraints before optimizing. Compare actual margins and identify the
   limiting constraint. For a small finite set of lawful civilian alternatives,
   enumerate candidates and retain the best verified feasible one. Do not claim
   optimality without evidence. Stop unproductive sweeps and protect export time.
5. Independently check critical outputs from original inputs and delivered files,
   using a different formulation or simple reference when appropriate. Diagnose
   deviations as input, model, design or export problems; correct the cause and
   rerun affected checks, then check the complete deliverable for regressions.
6. Deliver the requested artifact and read it back. Keep intermediate notes and
   evidence out of exact-member submissions. Report unresolved requirements and
   limitations honestly. Do not report a successful calculation or external
   action unless actually performed and supported by evidence.
"""


def make_query(instruction: str) -> str:
    return instruction + "\n\n--- Supplemental engineering method ---\n" + GUIDANCE
