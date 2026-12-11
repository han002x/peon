# Scalar numerical diagnostics

From a terminal, replace `<skill-dir>` with the path of this skill. All numbers must be in common units. The script cannot check units. Tolerances must come from the problem, numerical accuracy goal or a separately justified procedure, not these synthetic examples.

```
python3 <skill-dir>/scripts/numerical_checks.py compare 100.5 100 --atol 0.01 --rtol 0.01
python3 <skill-dir>/scripts/numerical_checks.py balance 20 -15 -4.9 --scale 20 --atol 0.01 --rtol 0.01
python3 <skill-dir>/scripts/numerical_checks.py refinement 1.16 1.04 1.01 --ratio 2
python3 -m unittest discover -s <skill-dir>/scripts -p 'test_numerical_checks.py' -v
```

## `compare`

The check tests |observed − reference| ≤ atol + rtol × |reference|, where rtol is dimensionless and atol has the units of the reference. For zero/near-zero references, choose a defensible absolute tolerance. This is an agreement test, not automatic compliance with a separate threshold.

## `balance`

Sum signed same-unit terms using `math.fsum`. Check |sum| ≤ atol + rtol × scale. Explicit scale must be positive and physically justified, e.g. relevant input magnitude rather than a large arbitrary value. Report the signed residual and absolute scaled residual. Include storage terms for transients as appropriate.

## `refinement`

Supply coarse to fine scalar QoI at constant ratio r = h_coarse/h_medium = h_medium/h_fine > 1 (space or time, not both varying). If changes have same sign and decrease, compute observed p = log(|Qm−Qc|/|Qf−Qm|)/log(r) and extrapolated Q0 = Qf + (Qf−Qm)/(r^p−1). Report absolute estimated fine error. The result is a conditional diagnostic, not a pass.

It assumes a single dominant power-law error in the asymptotic regime. Verify with extra levels, independent references and sensitivity to solver tolerance, and rule out cancellation and floating-point/noise domination. Flat, oscillatory and non-decreasing changes are unresolved, not zero error. Do not infer a confidence interval or safety bound.

## Exit status

Exit code 0 = arithmetic comparison pass or valid conditional refinement diagnostic; 1 = comparison fail or unresolved refinement; 2 = invalid/nonfinite input or arithmetic failure. Read status and evidence before deciding feasibility. Inputs are illustrative dimensionless values only.
