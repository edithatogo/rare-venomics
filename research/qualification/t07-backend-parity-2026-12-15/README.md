# T07.04 Blinded Cross-Backend Summary Parity Qualification

Scope: offline synthetic qualification only. This bundle verifies the
fail-closed T07.04 cross-backend summary parity, global empirical-Bayes
moderation, tie-aware Spearman rank, effect sign concordance, and
full-family Benjamini-Hochberg significance concordance audit for
`T07.selected_backend` and `T00.strict_code`.

## Qualification summary

- Work package: `WP-T07-BACKEND-PARITY-01`.
- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes T07 results: False.
- Admits real cohorts: False.

### qualified_cross_backend_parity

| Measure | Result |
| --- | --- |
| Expected | parity_qualified |
| Observed | parity_qualified |
| Candidate admitted | True |
| Fallback permitted | False |
| Max q_bh abs diff | 4.669e-11 |
| Max mod ratio diff | 2.220e-16 |
| Spearman p_value | 0.999953 |
| Sign concordance | 1.000000 |
| BH Jaccard | 1.000000 |
| BH mismatch count | 0 |
| Check passed | True |

### tolerance_exceeded_moderation_drift_blocked

| Measure | Result |
| --- | --- |
| Expected | held_tolerance_exceeded |
| Observed | held_tolerance_exceeded |
| Candidate admitted | False |
| Fallback permitted | False |
| Max q_bh abs diff | 0.000e+00 |
| Max mod ratio diff | 4.348e-02 |
| Spearman p_value | 0.999625 |
| Sign concordance | 1.000000 |
| BH Jaccard | 1.000000 |
| BH mismatch count | 0 |
| Check passed | True |

### fdr_boundary_discordance_blocked

| Measure | Result |
| --- | --- |
| Expected | held_fdr_boundary_discordance |
| Observed | held_fdr_boundary_discordance |
| Candidate admitted | False |
| Fallback permitted | False |
| Max q_bh abs diff | 6.000e-07 |
| Max mod ratio diff | 0.000e+00 |
| Spearman p_value | 1.000000 |
| Sign concordance | 1.000000 |
| BH Jaccard | 0.888889 |
| BH mismatch count | 1 |
| Check passed | True |

### feature_universe_mismatch_blocked

| Measure | Result |
| --- | --- |
| Expected | held_universe_mismatch |
| Observed | held_universe_mismatch |
| Candidate admitted | False |
| Fallback permitted | False |
| Max q_bh abs diff | null |
| Max mod ratio diff | null |
| Spearman p_value | null |
| Sign concordance | null |
| BH Jaccard | null |
| BH mismatch count | null |
| Check passed | True |

## Governance boundary

Synthetic scenarios qualify audit software logic only. This bundle
does not process clinical cohorts, promote T07 milestones, or admit
a candidate backend for real-cohort execution.
