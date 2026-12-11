---
name: thermal-fluid-engineering
description: "Use for civilian thermal, flow and energy modeling."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [thermal, fluid, energy, HVAC]
    related_skills: [engineering-workflow, physics-modeling, numerical-simulation]
---
# Thermodynamics, fluids, heat transfer and energy systems

## When to use

Use `engineering-workflow` and `physics-modeling` for normal civilian energy, HVAC, heat-transfer and fluid applications.

Do not assist harmful dissemination, weaponization or hazardous operational misuse. Safety-critical pressure/thermal systems require sourced design requirements, qualified review and real inspections.

## Define the system and property basis

- Define the fluid/material, control volume, phases, mass/energy streams, geometry, elevation, ambient, operating/transient cases, pressure reference, temperature/enthalpy basis and units.
- State flow/heat/work signs.
- Distinguish absolute from gauge pressure and total/static conditions; trace property sources/ranges and mixture/composition assumptions.
- Verify state consistency and phase validity before interpolation; do not invent properties or extrapolate silently.

## Construct and check balances

- Construct independent mass, energy and momentum balances.
- Run `physics-modeling`'s `mass_balance` and `energy_balance` diagnostics on independent extracted control-volume rates, including storage and energy transfers; check local interfaces and overall boundaries, with a consistent energy reference.
- Choose appropriate steady/unsteady, compressible/incompressible, single/multiphase and lumped/distributed assumptions based on scales.
- Account for storage, heat/work, friction and boundary conditions where relevant.
- Identify dimensionless groups and empirical correlations with valid range/geometry/flow regime; do not mix friction-factor conventions or reference areas.
- Check heat-transfer series/parallel resistances, boundary conditions and driving differences.
- Consider energy/exergy performance only with defined reference states and proper boundaries.

## Evaluate thermal and HVAC networks

- For benign thermal/HVAC networks, consider competing modes of transfer, material/property changes with temperature, load uncertainty, flow distribution and realistic environmental cases.
- Check equipment performance using actual curves/data instead of nominal constants.
- Reconcile net heat and mass flows across coupled models; inspect impossible temperatures, negative absolute pressures, sign errors and efficiency limits.

## Verify CFD and conjugate heat transfer

- For CFD/conjugate heat transfer, establish simple reference values. Justify domain extent, BCs, model closures and near-wall resolution. Compare conserved fluxes and QoIs, residual+field history, mesh/time-step refinement and sensitivity to boundary data.
- Do not equate residual convergence with validated prediction.
- For experimental comparisons, include sensor placement, lag/response, calibration and operating-case matching.

## Check civilian water flushing schedules

- For civilian water flushing schedules, distinguish the isolated flush volume from full system hold-up and replay transfers as explicit paired donor/receiver inventory flows. The last retained rinse is storage, not discharge.
- Check actual concentration in the occupied liquid volume separately from any contractually prescribed system-volume dosing arithmetic. Flag incompatible limits for engineering resolution rather than asserting nominal compliance.
- Where rental and labor are charged by calendar period, test batching post-hold turnover activities within the permissible film exposure time and use a lower final-fill duty only when the source limits flushing velocity to earlier stages; independently verify the restored equipment pressure drops and remaining filter head allowance.

## Deliverables

Keep source properties, balance tables, scripts, model settings, plots and uncertainty. Report operating-domain limits, heat/mass imbalance, numerical convergence and independent checks. Use `numerical-simulation` and `engineering-uncertainty` for detailed verification.