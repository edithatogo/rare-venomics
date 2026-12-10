# T01b — executable batches

- [x] Retrieve original GEO metadata and reconcile all 341 assay accessions and
  byte hashes to the existing source/catalogue receipts.
- [x] Read available original publications; record exact joins, unresolved
  crosswalks and failed supplement retrievals without filling their gaps.
- [x] Reconcile red/green URL keys, original control groups, technical chips,
  covariate availability and explicitly described study-data reuse.
- [x] Reconstruct the source-bound local manifest with explicit review-scope
  exclusions; execute the existing sample-contract CLI and retain its held
  result.
- [x] Freeze and independently review the two aggregate receipts and their
  reconstruction recipe. All 257 retained declarations remain held.
- [x] Pass the combined strict candidate checks and archive only this bounded
  source-curation increment. Parent T01 molecular/identity/QC admission stays
  open.
- Final integration requirement: commit through the installed native hook and
  receive hosted checks.

The [receipt](../../../research/qualification/t01-cohort-curation-2026-11-23.md)
records the actual commands, hashes, source limitations and next executable
work.
Source crosswalks, identity/overlap and missing covariates can proceed in
parallel;
freeze eligibility, controls and analysis partitions together after those
inputs.
