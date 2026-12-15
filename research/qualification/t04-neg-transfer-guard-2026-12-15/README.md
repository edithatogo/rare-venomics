# T04 Outcome-Edge Exclusion and Negative-Transfer Guard

Scope: offline synthetic qualification for T04.05 and T04.06 only.
This bundle verifies version-bound ontology and regulatory prior
graphs, fail-closed direct and transitive outcome-edge exclusion,
leave-one-source-out prior ablations, and negative-transfer detection
against unpooled and simple pooling baselines.

## Governance and Provenance

- Work package: `WP-T04-NEG-TRANSFER-GUARD-01`
- Base revision: `2043a51896f6999103bee2c1982a0547680291d9`
- Deterministic seed: `20261215`
- All synthetic checks passed: `True`
- Admits real cohorts: `False`
- Promotes T04: `False`
- Input SHA-256:
  `3fc3e44ced4eff002442af3b7eb17b48d98e2d4dfdbd1fc971aae4b81500aa4e`

## Outcome-Edge Exclusion Controls

| Control | Passed | Fail Closed | Direct | Transitive | Cycle |
| --- | --- | --- | ---: | ---: | --- |
| clean_version_bound_graph | True | False | 0 | 0 | False |
| direct_outcome_leak_control | False | True | 1 | 0 | False |
| transitive_aggregator_leak_control | False | True | 0 | 1 | False |
| provenance_cycle_control | False | True | 0 | 0 | True |
| unfrozen_source_control | False | True | 0 | 0 | False |

## Synthetic Ablation and Negative-Transfer Regimes

### well_specified_multi_source

- Expected negative transfer: `False`
- Observed negative transfer: `False`
- Guard check passed: `True`

| Arm | RMSE | Mean LPS | Cov95 | Neg Transfer |
| --- | ---: | ---: | ---: | --- |
| unpooled_baseline | 1.2423 | -1.6846 | 1.000 | False |
| complete_pooling_baseline | 1.4134 | -38.5415 | 0.000 | True |
| data_only_hierarchical_baseline | 1.4151 | -1.7694 | 1.000 | True |
| no_prior_baseline | 1.2423 | -1.6846 | 1.000 | False |
| full_prior | 0.1514 | 0.4144 | 1.000 | False |
| drop_go | 0.1286 | 0.3635 | 1.000 | False |
| drop_reactome | 0.1434 | 0.2595 | 1.000 | False |
| drop_regulatory | 0.1861 | 0.2349 | 1.000 | False |

### poisoned_regulatory_source

- Expected negative transfer: `True`
- Observed negative transfer: `True`
- Guard check passed: `True`

| Arm | RMSE | Mean LPS | Cov95 | Neg Transfer |
| --- | ---: | ---: | ---: | --- |
| unpooled_baseline | 1.2423 | -1.6846 | 1.000 | False |
| complete_pooling_baseline | 1.4134 | -38.5415 | 0.000 | True |
| data_only_hierarchical_baseline | 1.4151 | -1.7694 | 1.000 | True |
| no_prior_baseline | 1.2423 | -1.6846 | 1.000 | False |
| full_prior | 1.6360 | -1.9253 | 1.000 | True |
| drop_go | 1.8726 | -8.1608 | 0.750 | True |
| drop_reactome | 1.8641 | -7.5349 | 0.750 | True |
| drop_regulatory | 0.1861 | 0.2349 | 1.000 | False |

### adversarial_misspecified_prior

- Expected negative transfer: `True`
- Observed negative transfer: `True`
- Guard check passed: `True`

| Arm | RMSE | Mean LPS | Cov95 | Neg Transfer |
| --- | ---: | ---: | ---: | --- |
| unpooled_baseline | 1.2423 | -1.6846 | 1.000 | False |
| complete_pooling_baseline | 1.4134 | -38.5415 | 0.000 | True |
| data_only_hierarchical_baseline | 1.4151 | -1.7694 | 1.000 | True |
| no_prior_baseline | 1.2423 | -1.6846 | 1.000 | False |
| full_prior | 2.3967 | -23.6368 | 0.000 | True |
| drop_go | 2.3967 | -23.6368 | 0.000 | True |
| drop_reactome | 2.3967 | -23.6368 | 0.000 | True |
| drop_regulatory | 2.3967 | -23.6368 | 0.000 | True |

## Governance Boundary

Synthetic scenarios qualify offline prior-leakage guards, source
ablations, and negative-transfer detectors only. This bundle does
not ingest real cohorts, activate E5 on clinical data, or promote
T04.results.
