# T02 Multi-Cohort Heterogeneity and Sensitivity Audit Qualification

Scope: offline synthetic qualification only. This bundle verifies the
T02.04-T02.06 meta-analytic heterogeneity, leave-one-cohort-out
stability, dual-family Benjamini-Hochberg FDR, and covariate-balance
harness. It does not admit real cohorts or promote `T02.results`.

## Qualification summary

- Seed: 20261215.
- All synthetic checks passed: True.
- Admits real cohorts: False.
- Promotes T02.results: False.

| Scenario | Passed | Cohorts | Regions | Robust |
| --- | --- | ---: | ---: | ---: |
| concordant_balanced_replication | True | 3 | 5 | 2 |
| heterogeneous_fe_only_fragility | True | 3 | 3 | 1 |
| loco_outlier_sign_flip | True | 3 | 3 | 1 |
| covariate_imbalance_audit | True | 3 | 2 | 1 |

| Scenario | Fragile | Unstable | Unresolved | Held | Imbalanced Cohorts |
| --- | ---: | ---: | ---: | ---: | ---: |
| concordant_balanced_replication | 0 | 0 | 2 | 1 | 0 |
| heterogeneous_fe_only_fragility | 1 | 0 | 1 | 0 | 0 |
| loco_outlier_sign_flip | 0 | 2 | 0 | 0 | 0 |
| covariate_imbalance_audit | 0 | 0 | 1 | 0 | 2 |

## Governance boundary

Synthetic scenarios qualify offline arithmetic and classification
contracts only. Real cohort admission and T02.results promotion
remain separately governed.

