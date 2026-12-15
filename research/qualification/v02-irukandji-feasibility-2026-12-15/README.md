# V02 Irukandji Taxonomic, Linkage, and Power Qualification

Scope: offline synthetic qualification only. This bundle verifies the
V02.animal_evidence Irukandji fail-closed record validator, historical
synonym canonicalization (Alatina moseri and Alatina mordens to
Alatina alata), Darwin Core materialEntityID versus occurrenceID and
eventID separation, independent biological/exposure unit clustering,
and exact two-proportion power and MDE gates.

## Qualification summary

- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes V02 milestones: False.
- Admits clinical linkage: False.

### synonym_inflation_and_genus_only_blocked

| Measure | Result |
| --- | --- |
| Mode | identified_species |
| Expected | held_insufficient_comparator_evidence |
| Observed | held_insufficient_comparator_evidence |
| DwC completeness | 1.0000 |
| Independent units | 42 |
| Arm sizes | 30 vs 0 |
| Exact power | 0.0000 |
| Exact MDE | unattainable |
| Check passed | True |

### unlinked_specimen_event_and_dwc_conflation_blocked

| Measure | Result |
| --- | --- |
| Mode | identified_species |
| Expected | held_unlinked_specimen_event |
| Observed | held_unlinked_specimen_event |
| DwC completeness | 0.0000 |
| Independent units | 0 |
| Arm sizes | 0 vs 0 |
| Exact power | 0.0000 |
| Exact MDE | unattainable |
| Check passed | True |

### sparse_verified_species_underpowered_blocked

| Measure | Result |
| --- | --- |
| Mode | identified_species |
| Expected | held_insufficient_comparator_evidence |
| Observed | held_insufficient_comparator_evidence |
| DwC completeness | 1.0000 |
| Independent units | 11 |
| Arm sizes | 6 vs 5 |
| Exact power | 0.0417 |
| Exact MDE | unattainable |
| Check passed | True |

### life_stage_adult_vs_medusa_larval_sparse_blocked

| Measure | Result |
| --- | --- |
| Mode | life_stage |
| Expected | held_insufficient_comparator_evidence |
| Observed | held_insufficient_comparator_evidence |
| DwC completeness | 1.0000 |
| Independent units | 16 |
| Arm sizes | 12 vs 4 |
| Exact power | 0.1130 |
| Exact MDE | unattainable |
| Check passed | True |

### qualified_species_comparator_feasible

| Measure | Result |
| --- | --- |
| Mode | identified_species |
| Expected | admitted_comparator_feasible |
| Observed | admitted_comparator_feasible |
| DwC completeness | 1.0000 |
| Independent units | 136 |
| Arm sizes | 68 vs 68 |
| Exact power | 0.8524 |
| Exact MDE | 0.2330 |
| Check passed | True |

### qualified_life_stage_comparator_feasible

| Measure | Result |
| --- | --- |
| Mode | life_stage |
| Expected | admitted_comparator_feasible |
| Observed | admitted_comparator_feasible |
| DwC completeness | 1.0000 |
| Independent units | 136 |
| Arm sizes | 68 vs 68 |
| Exact power | 0.8524 |
| Exact MDE | 0.2330 |
| Check passed | True |

### shared_occurrence_event_pseudoreplication_blocked

| Measure | Result |
| --- | --- |
| Mode | identified_species |
| Expected | held_insufficient_comparator_evidence |
| Observed | held_insufficient_comparator_evidence |
| DwC completeness | 1.0000 |
| Independent units | 2 |
| Arm sizes | 1 vs 1 |
| Exact power | 0.0000 |
| Exact MDE | unattainable |
| Check passed | True |

## Governance boundary

Synthetic scenarios qualify software and hold-gate logic only. Raw
reported_taxon literals remain preserved, genus-only assignments
(Morbakka sp.) stay separated from voucher-verified species arms,
and this run neither promotes V02 milestones nor admits clinical
linkage.
