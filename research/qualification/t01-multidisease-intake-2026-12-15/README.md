# T01 Multi-Disease Intake Qualification

Offline synthetic qualification for `WP-T01-MULTIDISEASE-INTAKE-01`,
covering `T01.01b`, `T01.02b`, and `T01.08b` preparation.

## Provenance and Governance

- Work package: `WP-T01-MULTIDISEASE-INTAKE-01`
- Milestone: `T01.analysis_admission`
- Base main SHA: `c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2`
- Deterministic seed: `20261215`
- Scenarios passed: `5/5` (`all_checks_passed=True`)
- Admits real cohorts: `false`
- Promotes T01: `false`

## Qualification Scenarios

| Scenario | Expected | Observed | Pass |
| --- | --- | --- | --- |
| `clean_multidisease` | `eligible_syn` | `eligible_syn` | `True` |
| `dup_participant_leak` | `held_defects` | `held_defects` | `True` |
| `tissue_platform_mix` | `held_defects` | `held_defects` | `True` |
| `unversioned_orpha` | `held_defects` | `held_defects` | `True` |
| `missing_rights` | `held_defects` | `held_defects` | `True` |

## Checked Invariants

- Cohort registry validation (`T01.01b`): ontology IDs (`ORPHA:*`,
  `MONDO:*`, `CUI:*`), platforms (`HM450`, `EPIC`, `EPICv2`), tissue
  compartment, genome build (`GRCh37`, `GRCh38`), arm counts, and
  data rights and redistribution status.
- Participant-to-assay mapping (`T01.02b`): unique assay and GEO IDs,
  participant deduplication, cross-study and shared-control overlap
  detection, and rejection of silent tissue or platform mixing.
- Ontology crosswalk qualification (`T01.08b`): pinned release tags,
  SHA-256 digests, independent Orphadata provenance, explicit `1:N`
  disambiguation rules, and zero unversioned mappings.

## Boundary Statement

This bundle exercises deterministic synthetic fixtures only. It does
not ingest or admit real cohorts, retrieve external ontology files,
or promote any milestone in `conductor/dependencies.json`.
