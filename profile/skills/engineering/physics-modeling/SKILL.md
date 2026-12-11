---
name: physics-modeling
description: "Use for physical models, laws and dimensional reasoning."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [physics, modeling, dimensions, conservation]
    related_skills: [engineering-workflow, numerical-simulation]
---
# First-principles physical modeling

## When to use

Load `engineering-workflow` for substantial tasks. Apply to benign physics and civilian engineering only. Start with the simplest valid model, not a formula matched by keyword.

## Define the model

- Define target observables, system and surroundings, geometry, spatial/temporal scales, frames, coordinates, unit convention and state variables. Separate given data, observed data, inferred parameters and assumptions.
- Convert units explicitly. Distinguish absolute temperatures from differences, mass from weight, angular from cyclic frequency, per-unit/relative from absolute, and gauge from absolute quantities.
- Form a balance over a chosen control mass or volume: storage = inflow − outflow + sources. Derive relevant mass, energy, charge, linear/angular momentum constraints. Write forces/fluxes and sign conventions before simplifying.
- Identify material/constitutive laws, closure relationships, symmetries and independent equations. Check unknown/equation count and identifiability. A mathematical closure is not automatically a physical one.

### Regime and conditions

Select the regime from representative dimensionless ratios and compare assumptions against the actual cases. Distinguish continuum/discrete, equilibrium/transient, linear/nonlinear, lumped/distributed, deterministic/stochastic, classical/quantum and geometric/wave models.

Verify property dependence on temperature, pressure, frequency or composition where appropriate. Use scope-appropriate theory for benign optics, waves, acoustics, electrodynamics, thermal physics and mechanics. Do not apply approximations outside their regime.

Write boundary/initial conditions with units. Include symmetry and interface continuity/flux conditions justified by physics.

### Check the formulation

Check dimensions term by term, the sign of dissipation, conserved quantities, positive state domains and consistency of frames. Check independent limiting cases, orders of magnitude, and scaling trends. Investigate multiple branches or nonphysical roots.

Derive symbolically when tractable. Use installed CAS if available. Execute numerical calculations with explicit data and units. Use a second formulation or analytic limit to verify.

If the problem is inverse, test whether data constrain parameters before claiming unique values. State sensitivity and uncertainty separately from numerical error.

## Physics-specific verification gate

For each substantive permitted physical modeling task, select the applicable invariants, local/system balances, constitutive laws, physical bounds, boundary conditions and independent limiting cases **before** solution. Follow `references/physics-checks.md` for evidence extraction and discipline-specific recipes.

Run `python3 <skill-dir>/scripts/physics_checks.py --help` (standard library). Execute the relevant checks on independently extracted actual final results: mass balance, energy balance, static force/moment equilibrium, or steady DC network consistency. For other laws, build a small independent calculation or use the scalar diagnostics in `numerical-simulation`.

Verify units, tolerance basis and model applicability separately. A physically balanced model is not necessarily correct.

Save actual check inputs/results outside exact-format deliverables. Link them to the requirements ledger and explicitly mark unresolved checks. Rerun affected checks after revision. For custom verifiers, demonstrate detection of a known incorrect synthetic fixture.

## Deliverables

Deliver a clear equation/model specification, source-linked parameters and assumptions, an executable calculation when needed, physical checks rather than just solver success, and conclusions with validity limits and units.

For simulations, load `numerical-simulation`. For measured data, load `engineering-uncertainty`. Never infer experimental confirmation from a theoretically consistent model.
