# T06.03 Complement Kinetic Conservation and Identifiability

Scope: offline synthetic qualification only. This bundle verifies the
bounded 2-stage complement cleavage ODE fixture (`C3 -> C3a + C3b`,
`C3b -> iC3b`), exact moiety conservation (`C3 + C3b + iC3b == C3_0`
and `C3 + C3a == C3_0`), analytical versus fixed-step RK4 agreement
within `1e-10`, pure-stdlib Jacobi Fisher Information Matrix (`J^T W J`)
identifiability auditing, and Issue #117 safety guards.

## Qualification summary

- Work package: `WP-T06-KINETIC-IDENTIFIABILITY-01` (`T06.03`).
- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes `T06.results`: False.
- Admits real cohorts: False.
- Safety boundaries preserved: True.
- Issue #117 safety guards verified: 8.

### identifiable_dense_human_fixture

| Measure | Result |
| --- | --- |
| Expected | identifiable_synthetic_fixture |
| Observed | identifiable_synthetic_fixture |
| Max ODE error | 2.576e-14 |
| Max mass error | 2.132e-14 |
| FIM rank | 3 / 3 |
| FIM cond | 1.608e+01 |
| Species verified | True |
| Check passed | True |

### unidentifiable_sparse_collinear_grid

| Measure | Result |
| --- | --- |
| Expected | held_unidentifiable_sparse_grid |
| Observed | held_unidentifiable_sparse_grid |
| Max ODE error | 8.882e-16 |
| Max mass error | 8.882e-16 |
| FIM rank | 3 / 3 |
| FIM cond | 8.199e+07 |
| Species verified | True |
| Check passed | True |

### unidentifiable_c3_only_rank_deficient

| Measure | Result |
| --- | --- |
| Expected | held_unidentifiable_sparse_grid |
| Observed | held_unidentifiable_sparse_grid |
| Max ODE error | 2.576e-14 |
| Max mass error | 2.132e-14 |
| FIM rank | 2 / 3 |
| FIM cond | infinite |
| Species verified | True |
| Check passed | True |

### unverified_cross_species_extrapolation

| Measure | Result |
| --- | --- |
| Expected | held_unverified_species_transfer |
| Observed | held_unverified_species_transfer |
| Max ODE error | 2.576e-14 |
| Max mass error | 2.132e-14 |
| FIM rank | 3 / 3 |
| FIM cond | 1.608e+01 |
| Species verified | False |
| Check passed | True |

## Governance boundary

Synthetic ODE and Fisher-information scenarios qualify software logic
and identifiability gating only. Cross-species extrapolation remains
held unless verified, and Issue #117 guards reject personal genotypes,
clinical treatment advice, and toxin activity, binding, or design
prediction payloads. This fixture does not admit real cohorts or
promote `T06.results`.
