# T06.04 Genotype-by-Toxin Contract Qualification

Offline synthetic qualification and read-only repository audit for
`WP-T06-GENOTYPE-TOXIN-CONTRACT-01` (`T06.04` and Issue `#117`) using
Python 3.11+ standard library only.

## Governance summary

- Work package: `WP-T06-GENOTYPE-TOXIN-CONTRACT-01`
- Base revision: `acff81187f583a468b25f25f383148b44ec2cdd0`
- Aggregation level: `population_aggregate`
- Individual genotypes blocked: `True`
- Clinical treatment advice blocked: `True`
- Toxin molecular integration and design blocked: `True`
- Promotes T06 results: `False`
- Promotes T06 susceptibility: `False`
- Admits real cohorts: `False`

## Repository and 18-resource portfolio audit

| Metric | Value |
| --- | --- |
| Audit passed | True |
| Reference planned rows (A+B) | 23 |
| Canonical Issue #117 resources | 18 |
| Qualified metadata-only sources | 2 |
| Held or excluded sources | 16 |
| Unrelated holds isolated | True |

## Deterministic verification controls

| Control | Kind | Passed |
| --- | --- | --- |
| positive_preregistered_aggregate_hold | positive | True |
| positive_cross_consumer_hold_isolation | positive | True |
| negative_required_held_source_blocks_consumer | negative | True |
| negative_prohibition_1_personal_genotype_flag | negative | True |
| negative_prohibition_1_individual_vcf_payload | negative | True |
| negative_prohibition_2_clinical_advice_flag | negative | True |
| negative_prohibition_2_dosing_verb_narrative | negative | True |
| negative_prohibition_3_toxin_molecular_flags | negative | True |
| negative_prohibition_3_toxin_molecular_text | negative | True |
| negative_missing_or_mutable_version_pin | negative | True |
| negative_malformed_sha256_digest | negative | True |
| negative_duplicate_json_keys | negative | True |
| negative_unauthorized_promotion | negative | True |
| negative_unlinked_execution_attempt | negative | True |
| negative_closed_schema_per_person_payload | negative | True |
| negative_unresolved_n0_gate_blocks_exec | negative | True |
| negative_unpinned_referenced_resource | negative | True |
| negative_unverified_artifact_rights_hold | negative | True |

## Contract boundaries

1. Issue #117 fail-closed gates block personal genotype uploads,
   clinical treatment or dosing advice, and toxin molecular
   integration, binding, activity, or design payloads.
2. All 18 planned toxicology and pharmacogenomics resources retain
   explicit dispositions; held sources never block unrelated
   qualified metadata consumers.
3. Pre-registered aggregate pathway contrasts enforce a closed
   schema, require pinned artifacts for every referenced resource,
   and stay held while linked data, N0/N1 gates, or artifact
   rights remain unresolved without promoting T06 or cohorts.
