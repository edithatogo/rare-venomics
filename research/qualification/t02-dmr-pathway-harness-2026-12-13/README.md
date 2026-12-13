# T02 DMR and pathway calibration harness

Date: 13 December 2026.
Scope: `synthetic_method_calibration_only; does not promote T02.results`.
No clinical data is read or fitted here.

## Brown vs naive Fisher (null alpha=0.05)

| k | AR(1) rho | Scale c | Eff df | Brown type I error | Naive type I error |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 0.0 | 1.0 | 6.0 | 0.0533 | 0.0533 |
| 3 | 0.85 | 2.557423 | 2.346112 | 0.0467 | 0.1053 |
| 10 | 0.0 | 1.0 | 20.0 | 0.058 | 0.058 |
| 10 | 0.85 | 5.915222 | 3.381107 | 0.052 | 0.196 |

## CAMERA vs naive two-sample t-test (m=20, G=200)

| Mean corr | VIF | CAMERA type I error | Naive type I error |
| ---: | ---: | ---: | ---: |
| 0.0 | 1.0 | 0.06 | 0.06 |
| 0.05 | 1.95 | 0.043 | 0.157 |
| 0.15 | 3.85 | 0.051 | 0.307 |
| 0.25 | 5.75 | 0.048 | 0.414 |

## Falsification summary

- Checks passed: 10/10 (all_passed=True).
- Missing/masked probes stay explicit without imputation.
- Full-family BH retains failed regions with explicit status.
