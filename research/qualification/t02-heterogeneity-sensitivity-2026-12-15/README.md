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

### Scenario results

**concordant_balanced_replication**:
Pass=True, Coh=3, Reg=5, Rob=2, Fra=0, Uns=0, Unr=2, Held=1, Imb=0

**heterogeneous_fe_only_fragility**:
Pass=True, Coh=3, Reg=3, Rob=1, Fra=1, Uns=0, Unr=1, Held=0, Imb=0

**loco_outlier_sign_flip**:
Pass=True, Coh=3, Reg=3, Rob=1, Fra=0, Uns=2, Unr=0, Held=0, Imb=0

**covariate_imbalance_audit**:
Pass=True, Coh=3, Reg=2, Rob=1, Fra=0, Uns=0, Unr=1, Held=0, Imb=2

## Governance boundary

Synthetic scenarios qualify offline arithmetic and classification
contracts only. Real cohort admission and T02.results promotion
remain separately governed.
