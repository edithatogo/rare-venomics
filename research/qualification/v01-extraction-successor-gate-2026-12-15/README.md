# V01 Paired Extraction and Successor Promotion-Gate Qualification

Scope: offline synthetic qualification only. This bundle verifies the
paired clinical extraction benchmark validator, exact McNemar discordance
test, full-family Benjamini-Hochberg adjustment, and promotion-gate
rules for `V01.extraction_method`, `V01.model_reference`, and
`V01.model_successor`.

## Qualification summary

- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes V01 milestones: False.
- Admits clinical deployment: False.

### qualified_successor_improvement

| Measure | Result |
| --- | --- |
| Expected | admitted_successor_qualified |
| Observed | admitted_successor_qualified |
| Macro F1 delta | 0.0751 |
| Error delta | -0.0025 |
| Minimum BH q | 0.0006104 |
| Check passed | True |

### critical_recall_regression_blocked

| Measure | Result |
| --- | --- |
| Expected | held_critical_recall_regression |
| Observed | held_critical_recall_regression |
| Macro F1 delta | 0.0392 |
| Error delta | 0.0000 |
| Minimum BH q | 0.0001526 |
| Check passed | True |

### error_rate_increase_blocked

| Measure | Result |
| --- | --- |
| Expected | held_error_rate_increase |
| Observed | held_error_rate_increase |
| Macro F1 delta | 0.0452 |
| Error delta | 0.0250 |
| Minimum BH q | 0.0006104 |
| Check passed | True |

### unimproved_or_inconclusive_blocked

| Measure | Result |
| --- | --- |
| Expected | held_unimproved_or_inconclusive |
| Observed | held_unimproved_or_inconclusive |
| Macro F1 delta | 0.0000 |
| Error delta | 0.0000 |
| Minimum BH q | 1 |
| Check passed | True |

## Governance boundary

Synthetic scenarios qualify software logic only. This qualification
does not process patient narratives, promote V01 milestones, or admit
clinical deployment.
