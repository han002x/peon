---
name: engineering-design-optimization
description: "Use for feasible civilian designs and trade studies."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [optimization, tradeoffs, feasibility, design]
    related_skills: [engineering-workflow, engineering-uncertainty, engineering-verification]
---
# Engineering design alternatives and optimization

## When to use

Load `engineering-workflow` and relevant discipline skills.

Only support permitted benign designs. Don't optimize harmful or restricted capabilities. Prioritize accuracy and feasibility over numerical objective gains.

## Define the design problem

- Define decision variables with units, continuous/discrete domains, fixed parameters, required cases, hard constraints, preferred criteria, objective direction and units.
- Track sources and revisions.
- Separate design assumptions from decision variables and constraints.
- Do not treat material grades, equipment catalog options or code limits as interchangeable continuous quantities without justification.

## Build and screen candidates

- Build a complete reference candidate early and independently check constraints.
- Screen alternatives with simple defensible models and domain bounds. Validate promising designs at the required fidelity.
- For systems, keep consistent interface loads, flows, power, geometry and schedules across disciplines.
- Include manufacturability, lifecycle, installation, operation, inspection and maintenance constraints when relevant and sourced.

## Choose and verify the search method

- Choose a method appropriate to objective/constraints (enumeration for small finite sets, local optimization for suitable smooth problems, other justified search for nonconvex problems).
- Scale variables/residuals. Design-independent feasibility checks must not rely on penalties or solver termination alone.
- For nonconvex tasks, compare starts and alternatives. Report local vs global guarantees honestly. Discrete rounding requires full revalidation.
- Check active constraints, perturbations and tolerance/case sensitivity.
- For multiobjective work, report trade-offs/Pareto alternatives; don't invent preference weights.
- Do not change hard limits to improve the score.

## Study conductor costs with shared installation constraints

- For benign building-services conductor cost studies with shared installation constraints, discretize admissible catalogue choices, group coupled thermal choices (such as occupied raceway groups), and constrain their shared states and path budgets explicitly.
- Solve quantity-break regimes separately with their threshold enforced, then compare verified installed totals; never apply a discount solely because it improves the objective.
- Replay the exported schedule from the public source tables with a separate calculation and cost aggregation before declaring feasibility.

## Search coupled discrete catalogue designs

- For coupled discrete catalogue designs with stiffness/load redistribution (e.g. an ordinary building diaphragm), start with several uniform catalogue assignments, then make single-variable substitutions and re-solve the entire coupled system after each change.
- If all initial designs fail, rank each candidate lexicographically by maximum normalized positive hard-constraint violation, then sum of violations, then installed cost; a feasible candidate always outranks an infeasible one.
- Once feasible, reduce cost only while every hard check still passes.
- Use deterministic seeded sweep order or multiple starts; a local catalogue search does not prove global optimality.
- Inspect near-unity utilization and retest at the required reporting/refinement levels before packaging, because redistributing demand can change which member governs.

## Study drawing document-control costs

- For civilian drawing document-control cost studies, derive change propagation on individual drawing views, then project the transitive reverse-reference closure onto unique sheets for charging and bundling.
- Do not propagate through unrelated views just because they share a sheet.
- Enumerate discretionary comment decisions separately from required changes, pack indivisible discipline groups under the source size cap, and independently replay the actual archive using annotation object extents, sheet history, schedule and rate sources.
- An alternate bitmask partition calculation can verify the minimum bundle count for a small number of disciplines.

## Track and rank candidates

- Track every complete candidate and basis in the engineering ledger; preserve scripts, parameter values, results and actual artifacts.
- Reject invalid physics and unresolved mandatory checks from feasible ranking.
- If no feasible solution is found, report the best honest candidate, violated constraints, residual magnitude, uncertainties and decisions needed.
- In audits, do not modify the subject to manufacture a pass.

## Deliverables

Deliver an auditable candidate comparison, independent constraint table, objective calculation, assumptions and evidence, final coherent artifacts and reasons for selection. Use `engineering-uncertainty` for sensitivity/robustness and `engineering-verification` to review actual final deliverables.