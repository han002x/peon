---
name: mechanical-structural-engineering
description: "Use for civilian mechanics, structures and materials."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [mechanical, structures, materials, civil]
    related_skills: [engineering-workflow, physics-modeling, numerical-simulation]
---
# Mechanical, structural and materials engineering

## When to use

Use `engineering-workflow` and `physics-modeling`.

Limit work to ordinary civilian structures, machines and components. Do not provide weapon-related design or attack-enabling details.

For safety-critical load-bearing work, use sourced applicable requirements and qualified review. Calculations alone are not approval for construction or operation.

## Basis and mechanics

### Establish the basis

- Obtain geometry, load path, supports, connections, tolerances, material grade/condition, service environment, expected lifetime, load cases/combinations and allowable criteria.
- Distinguish nominal from actual dimensions and properties; use traceable supplier/specification data with revision and temperature applicability.
- Record test/inspection requirements and unknowns.

### Model mechanics

- Draw free-body diagrams at assembly and component level; resolve signs, reactions, equilibrium and compatibility.
- Derive section properties for actual geometry.
- Start with an appropriate beam/bar/plate, rigid-body or spring model and check slenderness, small deformation, boundary idealization, contact and linear elasticity.
- Distinguish stiffness from strength; stress measure, strain definition, yield/failure criterion and safety factors must match material and load case.
- Never invent load factors or design-code limits.

### Check applicable failure and serviceability cases

- Check relevant serviceability, stability, local bearing, joints, deformation, fatigue/creep, environmental degradation, and manufacturing/assembly tolerance where applicable; avoid checking only one nominal static case.
- Use a justified material model (e.g., elastic vs nonlinear, isotropic vs anisotropic) and stress/strain domain.
- Distinguish load-induced effects from imposed displacements or thermal strains.
- In civil tasks, account for site/ground assumptions and applicable codes; do not guess unmeasured soil data or connections.

### Verify vibration and FEA models

- For vibration, establish mass/stiffness/damping, modes, excitation and boundary sensitivity; confirm static and dynamic limits.
- For FEA, independently check reactions, energy/equilibrium, displacement scale and section results. Assess mesh sensitivity, contact and constraint artifacts. Avoid using a singular peak as evidence.
- Use `numerical-simulation` for refinement and verification.
- For applicable static models, run `physics-modeling`'s `static_equilibrium` checker on independently extracted forces, reactions, positions and couples; repeat at critical free bodies and verify compatibility and constitutive laws separately.

## Design and audit

- Compare candidate geometry/material with required constraints, manufacturability, inspection/maintenance and lifecycle. Identify the controlling case, uncertainty and reserve margin per the stated convention.
- Report assumption sensitivity (especially supports, joints, material properties and loads).
- Reconcile drawings/BOM with calculation geometry. Independently read exported geometry and schedules.
- Use `engineering-verification` for independent audit and `engineering-design-optimization` for alternatives.
- Mark unsourced regulatory claims or missing inspections unresolved.

### Check finite-stiffness diaphragm designs

- For a diaphragm supported by finite-stiffness braced frames, separate rigid storey translation from diaphragm deformation, state the deflection datum explicitly, and report absolute translation as a sensitivity when the requirement is ambiguous.
- Deck stiffening can increase collector splice forces. Re-solve stiffness-dependent load distribution for every proposed attachment change and check numerical regularizer reactions against the applied force.