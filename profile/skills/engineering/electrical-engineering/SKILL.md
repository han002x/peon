---
name: electrical-engineering
description: "Use for civilian circuits, electronics and power analysis."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [electrical, electronics, circuits, power]
    related_skills: [engineering-workflow, thermal-fluid-engineering, controls-instrumentation]
---
# Electrical and electronics engineering

## When to use

Load `engineering-workflow` and `physics-modeling`.

Limit work to benign civilian circuits and power systems. Avoid weapon/attack enabling applications or instructions to bypass electrical protections.

Real installations, hazardous energy and compliance require qualified review and appropriate testing. Don't authorize live work.

## Establish the circuit basis

- Obtain topology/single-line/schematic, supply and frequency, grounding/reference, load cases and duty cycle, nominal/tolerance ranges, component ratings, environment, required interfaces, sourced requirements and governing editions.
- State DC/AC, RMS/peak, phase/line, complex/polar sign convention and reference directions.
- Distinguish apparent/real/reactive power and efficiency; do not silently assume balanced systems or unity power factor.

## Model and check the circuit

- Derive Kirchhoff equations or nodal/mesh models with an explicit reference node. Check charge/current continuity and power balance.
- Choose DC steady state, small-signal, phasor, transient or distributed model by scope/frequency and component behavior.
- Include nonideal and temperature effects where warranted.
- Validate against analytic simple cases, actual datasheet ranges and tolerance corners.
- For complete steady DC lumped networks, run `physics-modeling`'s `dc_network` checker against extracted signed branch currents, voltages and node potentials.
- Independently check component laws and topology; do not use this checker for AC phasors.
- For benign EMC/signal-integrity work, state measurement bandwidth, reference plane, impedance and applicable approximations; numerical EM results need mesh and boundary verification.

## Review power and electronics designs

- In ordinary power design reviews, distinguish operating loads from rating/withstand, normal vs abnormal cases, and load/interface constraints; check power/voltage-drop consistency, thermal assumptions, protective coordination evidence and compliance using applicable sourced standards.
- Do not invent conductor ratings, derating, protection settings or regulatory clauses.
- For electronics, consider input range, output load, power dissipation, tolerance, bandwidth/stability, startup and interface reference.
- For heat issues, load `thermal-fluid-engineering`; real high-energy protective designs need competent review.

## Review interconnection and commissioning

- For interconnection/commissioning reviews, separate non-generating construction-power backfeed from permission for parallel operation.
- Read the executed agreement, authority permit, construction schedules, equipment listings as of the decision date, and commissioning checklist; don't reopen accepted or explicitly out-of-scope utility protection/telemetry/study/switching items.
- Distinguish a confirmed deficiency from missing proof, an inspection booking from written approval, and a model appearing in the current equipment list from a signed witness-test waiver.
- Tie each true energization hold to the specific drawing tag/revision, adopted code/basis, correction or evidence, responsible contractor/engineer/AHJ, and date.
- Review even customer circuits energized with inverters disabled (wiring method, exposed cables, grounding/bonding, hazard labels, assembly ratings).
- Give a clear hold/conditional reconsideration rather than authorizing live work.
- Confirm the applicable edition rather than relying on older code text, especially where thresholds or marking requirements changed.
- If a tracking work package is also requested, its checklist should match the letter's actual backfeed gates, not add separate later PTO obligations as current holds.

## Review municipal witness-waiver batches

- For municipal witness-waiver batch reviews, reconcile active scope against case withdrawals and check the commissioning wiki's comments as well as page bodies. A late as-installed substitution can invalidate an otherwise-listed cover-sheet model.
- Search the exact model across current CEL body tabs and distinguish historical-only listing from complete absence.
- Record row references and explicitly separate model carriage from full device/firmware verification, signed Standards Engineering waiver, live telemetry, and actual SOC release.
- Scope witness tests against controlling procedure and approved settings; flag incorrect cross-references in supplied standards rather than inventing criteria.
- Close only the administrative batch case once its related open scheduling items exactly match the required-witness list, and preserve actual test/waiver/PTO gates.

## Review PTO records

- For PTO record reviews, trace the customer station-service and telemetry-source control power through each permitted pre-PTO and normal operating state.
- A witness-day telemetry pass and a compliant short-outage UPS rating do not establish live telemetry at PTO if the normal supply is downstream of an open interconnection device; check that the sensors/inverter data sources can report valid offline states as well as the RTU remaining powered.
- Require an approved independent supply/data solution and actual valid points at issuance, not forced values or early operation.
- Check the adopted NEC edition's arc-flash and power-source directory marking requirements separately from generic warning labels and AHJ final approval; distinguish a documented obsolete label from incomplete evidence of its actual contents.

## Review solar minimum-load supplements

- In solar minimum-load supplemental reviews, recompute on the prescribed AMI calendar/cadence and local interval-start window, not an overnight or planning minimum.
- Verify timestamp coverage, duplicates, missing/non-numeric values, event exclusions, and endpoint convention independently (if ambiguous, report both counts and decision sensitivity).
- Distinguish passing the corrected minimum-load screen from clearing the overall ordered screening procedure. An inconclusive companion screen may still mandate study.
- A stale hosting-capacity headroom figure is not an aggregate DER penetration threshold.
- Supersede and cross-reference countersigned records without modifying the original or inventing an authorized signature or application ID.

## Simulate and capture data

- Simulate only after validating model and component parameters; check SPICE/model warnings, timestep/tolerance sensitivity and conservation; compare operating points and transfer functions with independent estimates.
- For data capture, separate instrument bandwidth and model bandwidth, verify unit scaling/calibration, and preserve raw traces.

## Deliverables

Deliver the source-revision-linked circuit/basis, operating-case table and component data, independent calculation and uncertainty checks, actual consistent schematic/BOM/report exports, limitations and unresolved findings. Use `engineering-verification` for audits and `controls-instrumentation` for feedback/measurement.