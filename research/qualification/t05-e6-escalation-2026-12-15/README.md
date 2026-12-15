# T05.04/T05.05 E6 Escalation-Gate Qualification

Scope: offline synthetic qualification only. This bundle verifies
the paired out-of-fold nested information benchmark comparing
`E4_E5_baseline` against `E6_multiomics` on identical disjoint
grouped folds, exact and Monte Carlo sign-flip permutation testing,
full-family Benjamini-Hochberg adjustment preserving held contrasts,
and the T05.04 escalation gate and T05.05 disposition rules.

## Qualification summary

- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes T05 results: False.
- Admits real cohorts: False.

### qualified_gain_with_perturbation_governance

| Measure | Result |
| --- | --- |
| Expected gate | admitted_escalation_qualified |
| Observed gate | admitted_escalation_qualified |
| Expected T05.05 | combine_with_e4_e5_p2 |
| Observed T05.05 | combine_with_e4_e5_p2 |
| Primary delta RMSE | -0.3291 |
| Primary delta log-score | 0.3881 |
| BH family / held | 4 / 1 |
| Min BH q (gate) | 0.007812 |
| Check passed | True |

### qualified_gain_without_perturbation_plan

| Measure | Result |
| --- | --- |
| Expected gate | held_no_causal_perturbation_plan |
| Observed gate | held_no_causal_perturbation_plan |
| Expected T05.05 | combine_with_e4_e5_p2 |
| Observed T05.05 | combine_with_e4_e5_p2 |
| Primary delta RMSE | -0.2681 |
| Primary delta log-score | 0.3776 |
| BH family / held | 4 / 1 |
| Min BH q (gate) | 0.007812 |
| Check passed | True |

### marginal_gain_bh_held_supporting_only

| Measure | Result |
| --- | --- |
| Expected gate | held_insufficient_incremental_gain |
| Observed gate | held_insufficient_incremental_gain |
| Expected T05.05 | supporting_evidence_only |
| Observed T05.05 | supporting_evidence_only |
| Primary delta RMSE | -0.0545 |
| Primary delta log-score | 0.0525 |
| BH family / held | 4 / 1 |
| Min BH q (gate) | 0.2305 |
| Check passed | True |

### negative_transfer_blocks_and_stops_e6

| Measure | Result |
| --- | --- |
| Expected gate | held_negative_transfer |
| Observed gate | held_negative_transfer |
| Expected T05.05 | stop_e6 |
| Observed T05.05 | stop_e6 |
| Primary delta RMSE | 0.1863 |
| Primary delta log-score | -0.1783 |
| BH family / held | 4 / 1 |
| Min BH q (gate) | 0.08594 |
| Check passed | True |

### null_no_gain_blocks_and_stops_e6

| Measure | Result |
| --- | --- |
| Expected gate | held_insufficient_incremental_gain |
| Observed gate | held_insufficient_incremental_gain |
| Expected T05.05 | stop_e6 |
| Observed T05.05 | stop_e6 |
| Primary delta RMSE | -0.0012 |
| Primary delta log-score | 0.0012 |
| BH family / held | 4 / 1 |
| Min BH q (gate) | 1 |
| Check passed | True |

## Governance boundary

Synthetic scenarios qualify software logic only. This bundle does
not ingest real cohorts, promote `T05.results`, authorise ATAC,
proteomics, or higher-order network escalation on patient data, or
make causal perturbation claims.
