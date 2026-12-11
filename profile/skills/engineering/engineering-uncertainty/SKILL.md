---
name: engineering-uncertainty
description: "Use for engineering uncertainty, calibration and risk."
version: 1.0.0
author: Hermes Agent
license: UNLICENSED
metadata:
  hermes:
    tags: [uncertainty, sensitivity, reliability, calibration]
    related_skills: [engineering-workflow, engineering-verification, numerical-simulation]
---
# Uncertainty, sensitivity and reliability

## When to use

Use for permitted benign engineering work. Load `engineering-workflow`.

Do not hide missing data behind precision or invented distributions.

## Define uncertain inputs

- Define the measurand/QoI and the measurement or prediction model.
- List uncertain inputs with source, unit, nominal value, bounds or distribution, and dependencies.
- Distinguish measurement noise, calibration bias, variability, missing knowledge, model discrepancy, numerical error and sampling error.
- A tolerance is not automatically a standard deviation; choose a justified treatment.
- Avoid assuming independence, Gaussian tails or a confidence level without evidence.

## Calculate and check sensitivity

- Calculate sensitivity using analytic derivatives or independently checked finite differences at meaningful scales.
- For a smooth local model and known covariance, first-order variance is `J Σ Jᵀ`; account for correlated inputs and unit scaling.
- Verify perturbation-size independence and linearity over the uncertainty range.
- For nonlinear/nonmonotonic models use bounded scenarios or justified sampling, track domain/invalid runs, and check sample/convergence error.
- Separate parametric uncertainty from model-form error.
- Use tools for arithmetic and record seed/distributions/covariance and provenance.

## Calibrate and validate

- For calibration, separate observed measurements and simulated predictions, fit against a stated likelihood/error metric with units and weights, inspect residual patterns and parameter identifiability, and test on independent data.
- Provide uncertainty/interval semantics and validity range; distinguish confidence, prediction and coverage intervals.
- Do not imply causation or extrapolated reliability from fit quality.

## Assess requirements and reliability

- For requirements, distinguish nominal pass, worst-supported-case pass, and unresolved/uncertain pass.
- Use explicit conservative bounds or risk criteria only as sourced; show margin and dominant inputs.
- A nominal pass near a limit is not robust evidence.
- For civilian reliability/audits, derive failure modes from scope. Distinguish evidence from assumptions. Do not invent failure rates, independence of barriers or certification claims.
- Avoid prescriptive advice for harmful or restricted systems.

## Deliverables

Record the uncertainty budget, sensitivity/uncertainty output, method assumptions, numerical checks and decision impact. Report meaningful significant figures; retain full precision for machine checks. Use `engineering-verification` for independent evidence and `numerical-simulation` for error/refinement studies.