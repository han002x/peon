---
name: numerical-simulation
description: "Use for simulation, solver choice and convergence checks."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [numerical, simulation, convergence, FEM, CFD]
    related_skills: [engineering-workflow, physics-modeling, engineering-verification]
---
# Numerical simulation and verification

## When to use

Load `engineering-workflow` and `physics-modeling`. Use only for permitted benign applications. Prioritize accuracy over complexity. Use a simplified model/reference before expensive simulation.

Inspect installed interpreters, numerical libraries and domain tools. Work with confirmed tools rather than imaginary solver outputs. Use Python stdlib for small problems. Use NumPy/SciPy/SymPy or domain solvers only if available or authorized to install.

## Model and solver selection

Specify equations, unknowns, geometry, material law, initial/boundary/interface conditions and quantity of interest (QoI). Classify algebraic/nonlinear/stiff/ODE/DAE/PDE/eigen/inverse problems.

Nondimensionalize or scale variables, residuals and tolerances. Avoid ill-conditioned units and poorly scaled stopping criteria.

- For linear systems, solve the system rather than forming an inverse. Evaluate the residual and conditioning.
- For nonlinear roots, bracket when continuous and possible. Check multiple roots/physical domain, Jacobian quality and actual residual.
- For ODE problems, consider stiffness, events, and absolute/relative tolerances per state.
- For PDE problems, choose conservative discretization where appropriate. Check well-posedness, boundary handling and discretization/solver coupling.

Geometry/model fidelity must match the QoI. Higher mesh resolution cannot recover absent physics.

### Verification tests

Write minimal verification tests around exact/analytic solutions, simple manufactured cases, limits, symmetry and conservation. Prefer independent algorithms or hand/reference results.

Protect against NaN, Inf, failed iteration, missing input and silent defaults. A success flag is not a physical pass.

Apply `physics-modeling`'s physical verification gate to actual exported fields and boundary quantities. Check local and global conservation independently of the solver's iteration residual. Evaluate governing-law and interface residuals with physical units.

## Separate sources of error

1. Check code and units on simplified cases. Inspect iteration residuals and QoI history. Set tolerance so iterative error is small relative to desired accuracy. Report scaled and dimensional residuals, not merely a solver's claimed tolerance.
2. Refine spatial resolution and time step separately. Vary solver tolerance independently. Use at least three systematically refined resolutions when estimating observed convergence order. Compare the same physical QoI, geometry, load/BCs and extraction definition. For stochastic solvers, assess sampling error and seeds separately.

   Seek asymptotic behavior before extrapolation. Nonmonotone/singular/noisy sequences are not evidence of convergence. Record QoI per run, actual spacing ratio, changes and runtime. For unequal refinement ratios, use a justified method rather than equal-ratio formulas.
3. For sampling and duration requirements, derive bounds from unrounded periods or scales. Round a maximum interval downward and a minimum duration upward at the requested reporting precision. Check that the rounded settings satisfy the original inequalities, not merely the displayed approximations.

   Exclude startup from required stationary averaging windows. Treat startup inferred from a different model as provisional.
4. Validate model assumptions and results against independent measured/reference data if available, with uncertainty and domain of validity. Without data, label analytical/code verification only. Inspect local extrema/fields as well as global balances and quantities. Do not treat mesh-dependent singular point stress as converged.

## Reproducibility and tools

Keep input configuration, scripts, solver and library versions, mesh/time step/tolerances, seed, logs, tables and plots in a working folder. Independently reopen files.

Report numerical error, model-form uncertainty and measurement uncertainty separately. Record final metrics and requirement checks in the engineering ledger.

Run `python3 <skill-dir>/scripts/numerical_checks.py --help` (standard library). Supply consistent units and justified scales/tolerances. See `references/numerical-checks.md` for examples, assumptions and the test command.

These are arithmetic aids, not a solver or proof of physical validity. Do not apply extrapolation outside its assumptions.
