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

| Scenario | Expected | Observed | Macro F1 Delta | Error Delta | Min q_bh | Pass |
| --- | --- | --- | ---: | ---: | ---: | --- |
| qualified_successor_improvement | admitted_successor_qualified | admitted_successor_qualified | 0.0751 | -0.0025 | 0.0006104 | True |
| critical_recall_regression_blocked | held_critical_recall_regression | held_critical_recall_regression | 0.0392 | 0.0000 | 0.0001526 | True |
| error_rate_increase_blocked | held_error_rate_increase | held_error_rate_increase | 0.0452 | 0.0250 | 0.0006104 | True |
| unimproved_or_inconclusive_blocked | held_unimproved_or_inconclusive | held_unimproved_or_inconclusive | 0.0000 | 0.0000 | 1 | True |

## Governance boundary

Synthetic scenarios qualify software logic only. This qualification
does not process patient narratives, promote V01 milestones, or admit
clinical deployment.
