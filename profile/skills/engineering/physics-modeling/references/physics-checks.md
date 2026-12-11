# Physical verification: independent checks and executable diagnostics

Use only for ordinary civilian engineering. Select checks after safety and model applicability review. The helper checks consistency of supplied numbers, not design suitability, safety, compliance, completeness or correct physics. Do not use it to develop restricted applications.

## Verification protocol

1. Before calculation, inventory the system boundary, frames, units, cases, governing balances, constitutive laws, assumptions and physical acceptance criteria. Decide which checks apply. Record why others do not. Set a justified absolute tolerance in the check's units and relative tolerance (dimensionless), separately from any design margin or regulatory limit. Do not tune tolerances to make a candidate pass.
2. From original authorized data and the actual final model/export, independently extract geometry, loads, reactions, flows, states, branch values, material properties and observed quantities. Reconstruct missing derived terms using independent equations or a small separate script. Do not use the solver's reported residual or pass flag as a substitute for actual terms.

   Record case, source file/revision, row/tag/field, units, conversions and extraction method. Reconcile item counts and boundaries to avoid omitted terms or double counting.
3. Apply each relevant balance to **local** subdomains/interfaces/nodes and the full system where applicable. Check constitutive laws, boundary/initial conditions, physical domains, signs, and assumptions separately. A zero global residual can hide compensating local errors. A physically consistent but wrong model can conserve exactly.
4. Compare a critical quantity with an independently derived simplified/reference solution or measurements at matched conditions. Check at least one applicable limiting or metamorphic case if the model is executable; distinguish a proven relation from a trend that holds only under specific assumptions. For simulations use `numerical-simulation` for convergence; for decisions near limits use `engineering-uncertainty`.

   A successful arithmetic check is not model validation.
5. Save the evidence inputs, executable check output, signed residual, tolerance, unit, applicability, and disposition. If input or scope cannot be established, mark UNRESOLVED. Keep check evidence in the working directory outside exact-format deliverables. Link each relevant check to the requirements ledger; a physical check's PASS is not a PASS for every engineering requirement.

   Revise and rerun affected checks against the final exported artifact.

## Discipline-specific selection

| Civilian model | Required checks where relevant | Independent reference or metamorphic check | Common false pass |
|---|---|---|---|
| Statics and structures | All force and moment components at whole-body and component boundaries; reactions, load path, supports, strain compatibility and material law | Simple shelf/beam/bar reference; translation of moment origin when forces balance; proportional response under scaling loads only with linear material, geometry and fixed constraints | Vertical reactions sum correctly but moment, stiffness, stress, or support condition is wrong |
| Mechanics and vibration | Mass positivity, energy balance including dissipation/work, initial states, boundary conditions; evaluate actual displacement/velocity history | Static limit of a benign spring model; undamped energy conservation or nonincreasing free-response energy for passive damping | Work or damping omitted; singular stress peak reported as converged |
| DC circuits | Current balance at each node, branch voltage versus node potentials, total power; independently evaluate device constitutive laws and ratings | Ohmic resistor `V=I R` at applicable temperature; simple series/parallel circuit | KCL/KVL/power hold by construction even with wrong resistance or topology |
| AC/transient electrical | Consistent RMS/peak and phasor conventions, real/reactive/complex power, charge/energy storage, phase and frequency | Simple linear RC circuit limits and independent waveform integration | Mixing RMS and peak; using DC checker on complex phasors |
| Thermal/energy | Energy rates and storage, consistent temperature reference, absolute Kelvin domain, interface heat continuity, positive passive resistance where assumed | Steady conduction through a benign uniform layer `Q=ΔT/R` under its assumptions; zero temperature difference in passive conduction | Missing heat transfer or work, conflicting enthalpy datums, wrong sign |
| Water and ordinary fluid systems | Mass rate and storage per control volume, momentum/energy where required, absolute pressure and material property domains, flow continuity | Simple incompressible continuity `m_dot=rho*A*v` for a uniform section; zero net flow in a closed steady tank | Equal volume flows with different densities, missed leakage or accumulation |
| Benign feedback/measurement | Timebase and units, initial/final states, plant equations, stability for actual continuous/discrete model, limits and sampling, raw sensor consistency | Independent steady-state gain of an applicable linear model; compare sample interval and explicit reference time | A visually smooth trace hides clipping, aliasing or instability outside sampled conditions |
| Optics/waves/other benign physical models | Applicable field/energy balances, boundary and interface conditions, dimensional and dispersion relationships, domain and regime | Known analytical limit for the chosen equations, symmetry only if supported by geometry and excitation | Correct-looking field plot but wrong units or regime |

### Dimensions and physical bounds

For each equation, independently write dimensions from the physical variables. Additive terms and both sides of an equality must match. Arguments to exp/log/trigonometric functions must be dimensionless, with angular conventions explicit. Unit equality alone does not guarantee equal quantities.

For temperature, distinguish absolute temperature from temperature difference. For pressure, distinguish absolute pressure from gauge pressure. For rotation, distinguish angular frequency from cyclic frequency. Check physical bounds only when they follow from the model. For example, passive dissipation is nonnegative under the stated sign definition. An efficiency fraction for a correctly defined conventional conversion is limited to [0,1], whereas a heat pump COP is not an efficiency fraction.

Evaluate law residuals using independently extracted parameters, measurements and states, not from values generated by rearranging that same law. `numerical-simulation`'s `compare` and `balance` tools can check custom scalar residuals after units and applicability have been established.

## Executable checks

The standard-library-only `scripts/physics_checks.py` reads a single JSON object from stdin. Resolve `<skill-dir>` to the installed `physics-modeling` directory. No external service or solver is necessary.

```sh
python3 <skill-dir>/scripts/physics_checks.py --help
python3 <skill-dir>/scripts/physics_checks.py < case.json > check.json
python3 -B -m unittest discover -s <skill-dir>/scripts -p 'test_physics_checks.py' -v
```

Exit code 0: all arithmetic checks PASS; 1: one or more FAIL; 2: UNRESOLVED (invalid or missing input). Each result includes the case and evidence label unless input is invalid, and residual(s), scale(s), limit(s), units and status for completed checks. For each signed balance, residual = sum(terms), scale = max(sum of positive terms, magnitude of sum of negative terms), limit = atol + rtol * scale.

PASS iff absolute residual <= limit. The relative tolerance must be in [0,1). Tolerances must be defensible, especially for near-zero quantities, large cancellations or energy balances with large reference-state offsets. No conversion of units or inference of omitted terms takes place. The unit fields are declarations, not validation of the underlying numbers.

Duplicate JSON object keys, undeclared fields, missing fields, nonfinite values, and invalid inputs are rejected. An explicitly empty stream or force list means no such terms, not unknown data. Never encode unknown as zero or empty.

All examples below are synthetic fixtures, not design specifications or default tolerances. Each case needs its own independently sourced terms and meaningful tolerances.

### `mass_balance`

Rates in kg/s. Inflows/outflows are nonnegative magnitudes. Signed storage rate is positive for accumulation and negative for depletion. Check total mass, not individual species in a reacting model. Explicitly state zero storage only for an established steady case. Example:

```json
{"kind":"mass_balance","case":"tank","evidence":"synthetic tank fixture","unit":"kg/s","inflows":[3],"outflows":[2],"storage_rate":1,"atol":1e-9,"rtol":0}
```

### `energy_balance`

Rates in W. Supply stream energy rates (including relevant enthalpy, kinetic and potential terms) using a consistent datum. In/out lists designate flow direction. Individual energy values may be signed relative to the datum. Heat and work are signed positive into the control volume. Storage is signed positive for increased total energy. Do not double-count pressure/flow work included in enthalpy.

Explicitly account for sources as applicable in the defined energy convention. Check mass balance separately. Example:

```json
{"kind":"energy_balance","case":"water loop","evidence":"synthetic loop fixture","unit":"W","stream_in":[100],"stream_out":[140],"heat_in":-10,"work_in":50,"storage_rate":0,"atol":1e-9,"rtol":0}
```

### `static_equilibrium`

Use a common right-handed Cartesian frame and a stated moment origin. Forces in N, positions relative to that origin in m, free couples in N*m. Verify all six components, with independent force and moment absolute tolerances. Forces include reactions as well as externally applied loads. Distributed loads must be reduced to correct resultants and couples for the chosen body.

This is a static equilibrium check, not a strength, stability or dynamics check. Repeat at separate free bodies as needed. Example:

```json
{"kind":"static_equilibrium","case":"supported shelf","evidence":"synthetic shelf fixture","origin":"left support","force_unit":"N","position_unit":"m","moment_unit":"N*m","forces":[{"position":[0,0,0],"force":[0,5,0]},{"position":[2,0,0],"force":[0,5,0]},{"position":[1,0,0],"force":[0,-10,0]}],"couples":[],"force_atol":1e-9,"moment_atol":1e-9,"rtol":0}
```

### `dc_network`

For a complete closed lumped DC network at steady state, use common reference node potentials in V, reported branch voltages in V (from minus to), signed currents in A (positive from to), power in W. Branch IDs must be unique. Each endpoint must exist and every node must participate. Include sources, loads and all applicable branches.

Check current at every node, independently reported branch voltage versus node potential difference, and sum of signed absorbed branch powers. This power check is algebraically dependent on KCL and voltage consistency for ideal networks. It is not independent evidence of correct component laws, topology, or required load/rating performance. Do not apply to phasors or use for live electrical work. Example:

```json
{"kind":"dc_network","case":"lamp circuit","evidence":"synthetic circuit fixture","nodes":{"gnd":0,"supply":5},"voltage_unit":"V","current_unit":"A","power_unit":"W","branches":[{"id":"source","from":"gnd","to":"supply","current":1,"voltage":-5},{"id":"lamp","from":"supply","to":"gnd","current":1,"voltage":5}],"voltage_atol":1e-9,"current_atol":1e-9,"power_atol":1e-9,"rtol":0}
```

## Check the checker

For a custom task-specific verification script, test a simple known-good fixture and a deliberately corrupted synthetic or copied fixture. Change one physical term (e.g. remove accumulation, alter a reaction location, or change one branch current while keeping voltage fixed) and confirm failure is attributed to the affected check. Never corrupt original inputs or the chosen deliverable.

The bundled tests cover analytical balances, translation of the statics origin, omitted terms, incorrect units and invalid/missing evidence inputs. They verify tool behavior, not the validity of a real engineering model.
