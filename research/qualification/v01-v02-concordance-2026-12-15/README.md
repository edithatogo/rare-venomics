# V01/V02 Cross-Source Concordance Qualification

Scope: offline synthetic qualification only. This bundle verifies the
V01/V02 deterministic record-key join auditor across PubMed metadata
snapshots, eAtlas event extracts, and CSIRO occurrence extracts, along
with Darwin Core taxonomic completeness checks and fail-closed privacy
and toxin-safety guardrails.

## Qualification summary

- Work package: `WP-V01-V02-CONCORDANCE-01`.
- Base revision: `c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2`.
- Seed: 20261215.
- Scenarios evaluated: 6.
- All synthetic checks passed: True.
- Admits real cohorts: False.
- Promotes V01: False.
- Promotes V02: False.

## Synthetic scenario results

### clean_concordant_fixture

| Measure | Result |
| --- | --- |
| Expected | `concordant_qualified_synthetic` |
| Observed | `concordant_qualified_synthetic` |
| Matched keys | 12 |
| Unmatched keys | 0 |
| Conflicting keys | 0 |
| DwC completeness | 1.0000 |
| PII violations | 0 |
| Safety violations | 0 |
| Check passed | True |

### adversarial_discrepancy_injection

| Measure | Result |
| --- | --- |
| Expected | `held_cross_source_discrepancy` |
| Observed | `held_cross_source_discrepancy` |
| Matched keys | 9 |
| Unmatched keys | 0 |
| Conflicting keys | 3 |
| DwC completeness | 1.0000 |
| PII violations | 0 |
| Safety violations | 0 |
| Check passed | True |

### adversarial_missing_key_injection

| Measure | Result |
| --- | --- |
| Expected | `held_missing_source_keys` |
| Observed | `held_missing_source_keys` |
| Matched keys | 9 |
| Unmatched keys | 3 |
| Conflicting keys | 0 |
| DwC completeness | 1.0000 |
| PII violations | 0 |
| Safety violations | 0 |
| Check passed | True |

### adversarial_pii_leakage_injection

| Measure | Result |
| --- | --- |
| Expected | `held_pii_guardrail_violation` |
| Observed | `held_pii_guardrail_violation` |
| Matched keys | n/a |
| Unmatched keys | n/a |
| Conflicting keys | n/a |
| DwC completeness | n/a |
| PII violations | 6 |
| Safety violations | 0 |
| Check passed | True |

### adversarial_vernacular_only_injection

| Measure | Result |
| --- | --- |
| Expected | `held_darwin_core_incomplete` |
| Observed | `held_darwin_core_incomplete` |
| Matched keys | 12 |
| Unmatched keys | 0 |
| Conflicting keys | 0 |
| DwC completeness | 0.7500 |
| PII violations | 0 |
| Safety violations | 0 |
| Check passed | True |

### adversarial_toxin_safety_claim_injection

| Measure | Result |
| --- | --- |
| Expected | `held_safety_guardrail_violation` |
| Observed | `held_safety_guardrail_violation` |
| Matched keys | n/a |
| Unmatched keys | n/a |
| Conflicting keys | n/a |
| DwC completeness | n/a |
| PII violations | 0 |
| Safety violations | 3 |
| Check passed | True |

## Governance boundary

Synthetic fixtures qualify deterministic join, Darwin Core, and
fail-closed guardrail logic only. No real clinical rows, patient
records, or empirical cohorts are accessed or admitted. Neither
V01 nor V02 milestones are promoted by this qualification bundle.
