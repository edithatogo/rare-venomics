# T06 Complement and PGx Contract Qualification

Offline synthetic qualification for `WP-T06-COMPLEMENT-PGX-01` covering
`T06.pgx_reference` and `T06.toxicology_sources` (Issue #117 and
`T06.01`/`T06.02`/`T06.04`) using Python 3.11+ standard library only.

## Governance summary

- Work package: `WP-T06-COMPLEMENT-PGX-01`
- Base revision: `c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2`
- Seed: `20261215`
- All checks passed: `True`
- Admits real cohorts: `False`
- Promotes T06: `False`
- Clinical advice blocked: `True`
- Toxin design blocked: `True`
- Personal genotype blocked: `True`
- CYP3A5 scope preserved: `True`

## Synthetic qualification scenarios

| Scenario | Outcome | Passed |
| --- | --- | --- |
| clean_aggregate_pgx_replay | qualified_aggregate_replay | True |
| non_independent_cpic_clinpgx_dedup | qualified_aggregate_replay | True |
| complement_proteomics_valid_hold | held_feasibility_gap | True |
| species_crosswalk_mismatch | rejected_species_crosswalk_mismatch | True |
| safety_guard_personal_genotype | personal_genotype | True |
| safety_guard_clinical_advice | clinical_prescribing_advice | True |
| safety_guard_toxin_design | toxin_activity_binding_design | True |
| cyp3a5_single_call_scope_guard | override_blocked | True |

## Contract boundaries

1. Pinned PGx replay requires explicit `source_identity`,
   `release_version`, and `license_spdx` across `ClinPGx/PharmGKB`,
   `CPIC`, and `PharmVar`, collapsing CPIC rows mirrored inside
   `ClinPGx/PharmGKB` so they are never counted as independent
   replicates while keeping the bounded `CYP3A5` single-call scope
   untouched.
2. `GSE261305` and `PXD003403` preflight checks enforce species
   and taxon alignment, preserve `MSV000079351`/`PXD004160` as
   distinct related deposits, and retain feasibility holds where
   assay-person genotype linkage or absolute CVF kinetics are absent.
3. Issue #117 guards fail closed on personal genotypes, clinical
   prescribing advice, and toxin activity, binding, or
   sequence-function design payloads.
