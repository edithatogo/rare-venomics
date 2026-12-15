# T03 Shared-Control Joint Contrast Qualification

Work package: `WP-T03-SHARED-CONTROL-01` (T03.03 and T03.04 prep).
Base commit on `main`: `2043a51896f6999103bee2c1982a0547680291d9`.

## Scope and Governance Boundary

This bundle records offline synthetic qualification for covariance-aware
shared-control joint contrasts in multi-arm disease designs (such as
reciprocal deletion and duplication arms sharing one control pool).

- `admits_real_cohorts`: `false`
- `promotes_t03`: `false`
- Deterministic seed: `20261215` (`2000` replicates per regime)
- All qualification checks passed: `true`

## Shared-Control Covariance Formulation

For arm-versus-control estimates `delta_i = mean_i - mean_0`, sharing
control pool `0` induces positive off-diagonal covariance:

- Diagonal variance: `Sigma_ii = sigma_i^2 / n_i + sigma_0^2 / n_0`
- Off-diagonal covariance: `Sigma_ij = sigma_0^2 / n_0` for `i != j`
- Sum contrast `delta_1 + delta_2`: exact variance includes `+4 v_0`
  whereas naive independence uses `+2 v_0` (underestimated SE).
- Difference contrast `delta_1 - delta_2`: control cancels (`+0 v_0`)
  whereas naive independence retains `+2 v_0` (overestimated SE).

## Synthetic Type-I Error Calibration (alpha = 0.05)

Design: `n_0 = 8`, `n_1 = 20`, `n_2 = 20`, `sd = 1.0`, `R = 2000`.
Theoretical variance ratios (exact / naive): sum = `1.7143`,
difference = `0.2857`.

| Regime and Contrast | Exact-t / F | Naive Wald |
| --- | ---: | ---: |
| Global null Welch: sum | 0.0485 | 0.1600 |
| Global null Welch: diff | 0.0455 | 0.0020 |
| Global null Pooled: sum | 0.0495 | 0.1390 |
| Global null Pooled: diff | 0.0440 | 0.0010 |
| Global null Pooled: omnibus | 0.0505 | 0.0745 |
| Mirror null Welch: sum | 0.0500 | 0.1545 |

Naive independence inflates Type-I error roughly three-fold on sum
(mirror-symmetry) contrasts and collapses Type-I error near zero on
difference (divergence) contrasts, while exact covariance-adjusted
Student-t and Hotelling-style F tests remain calibrated near `0.05`.

## Reciprocal and Multi-Arm Panel Denominators

Full-family Benjamini-Hochberg adjustment runs across all tested loci
without pre-filtering while preserving missing-locus denominators.

| Panel | Family | Tested | Missing |
| --- | ---: | ---: | ---: |
| Reciprocal 2-arm (Welch) | 60 | 55 | 5 |
| Multi-arm 3-arm (Welch) | 12 | 10 | 2 |
| Multi-arm 3-arm (Pooled) | 12 | 10 | 2 |

Reciprocal 2-arm classifications (`symmetry_margin = 0.25`):

- `mirror_dosage_symmetric`: `12`
- `mirror_dosage_asymmetric`: `10`
- `same_direction_concordant`: `8`
- `same_direction_divergent`: `2`
- `unidirectional_or_unresolved`: `3`
- `null_not_rejected`: `20`
- `missing_untested`: `5`

## Artifacts

- [Qualification receipt](receipt.json)
- [Qualification review](review.json)
