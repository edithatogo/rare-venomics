# T03 Provenance Adapter, Overlap Graph, and N2 Gate Qualification

Scope: offline synthetic qualification only. This bundle verifies
fail-closed cohort provenance validation, deterministic bipartite
control and participant overlap detection, and the T03.05 N2 decision
rubric for `T03.01`, `T03.02`, and `T03.05`.

## Qualification summary

- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes T03 results: False.
- Admits real cohorts: False.

### clean_independent_concordant

| Measure | Result |
| --- | --- |
| Expected N2 | p1_extension |
| Observed N2 | p1_extension |
| Reason | independent_shared_concordance_supports_p1_extension |
| Independent cohorts | 2 |
| Blocked cohorts | 0 |
| Shared controls | 0 |
| Ref coverage | 0.85 |
| Check passed | True |

### shared_control_overlap

| Measure | Result |
| --- | --- |
| Expected N2 | supporting_context_only |
| Observed N2 | supporting_context_only |
| Reason | shared_control_joint_contrast_lacks_independent_replication |
| Independent cohorts | 0 |
| Blocked cohorts | 2 |
| Shared controls | 20 |
| Ref coverage | 0.86 |
| Check passed | True |

### small_arm_and_assay_defects

| Measure | Result |
| --- | --- |
| Expected N2 | hold_or_stop |
| Observed N2 | hold_or_stop |
| Reason | insufficient_region_coverage_or_tested_family |
| Independent cohorts | 0 |
| Blocked cohorts | 3 |
| Shared controls | 0 |
| Ref coverage | 0.28 |
| Check passed | True |

### divergent_distinct_transfer

| Measure | Result |
| --- | --- |
| Expected N2 | p2_combined_e5_e6 |
| Observed N2 | p2_combined_e5_e6 |
| Reason | distinct_cross_disease_transfer_and_divergence_verified |
| Independent cohorts | 2 |
| Blocked cohorts | 0 |
| Shared controls | 0 |
| Ref coverage | 0.88 |
| Check passed | True |

## Governance boundary

Synthetic scenarios qualify provenance and N2 decision logic only.
This bundle does not ingest private or public clinical cohorts,
freeze an N1 protocol, admit real cohorts, or promote `T03.results`.
