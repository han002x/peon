---
name: controls-instrumentation
description: "Use for benign feedback, sensing and measurement."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [controls, instrumentation, measurement, feedback]
    related_skills: [engineering-workflow, electrical-engineering, engineering-uncertainty]
---
# Controls and instrumentation

## When to use

Use for civilian benign automation and measurement, not weapon guidance, intrusive cyber operations or bypassing safety interlocks.

Load `engineering-workflow` and `physics-modeling`. When needed, load `electrical-engineering` or `numerical-simulation`.

Treat safety functions as independent requirements. Assess real changes only in authorized, safe environments.

## Define the plant and model

- Define the plant, controlled variable, actuation, disturbances, sensor and sample rate, reference, range, limits, delays, feedback sign, frames and units.
- Record operating points, state assumptions and constraints. Use first principles or a justified identified model.
- Check observability/identifiability where relevant and ensure the model is valid across the evaluated range.

## Evaluate closed-loop behavior

- For ordinary closed-loop design, evaluate stability (appropriate continuous/discrete criterion), disturbance response, tracking, saturation/rate/latency effects, noise, sensitivity to model uncertainty and implementation discretization.
- Match model and actual sample/hold behavior; don't mix continuous frequency units with normalized discrete frequency.
- Distinguish local linear predictions from nonlinear system behavior.
- Validate in safe simulation first; no claim of hardware validation without measurement.
- For permitted models follow `physics-modeling`'s discipline-specific checks for plant-law residuals, initial/boundary states, independent steady-state response, actual timebase and limits; use `numerical-simulation` for numerical convergence.
- Do not disable or override protective systems.

## Define and validate measurements

- For measurement, define measurand, location/time, instrument range, resolution, accuracy, calibration traceability, bias, repeatability, dynamic response, sample rate/bandwidth and environmental influences.
- Preserve raw data with timestamps/units; justify filtering, interpolation, synchronization and missing-data handling.
- Watch aliasing, clipping, drift, sensor lag and confounding.
- For fits, separate train/calibration data from validation data where possible; check residual structure and parameter covariance.

## Audit against authorized requirements

- For audits, verify documented setpoints, interfaces, alarm/test evidence and change records against explicitly sourced authorized requirements; classify gaps rather than claiming safety certification.
- Use `engineering-uncertainty` for uncertainty and `engineering-verification` for findings.

## Deliverables

Deliver model/measurement definitions, evidence and data processing, reproducible simulations/calculations, independent checks, uncertainty and limitations. Label which behavior is simulated versus observed.