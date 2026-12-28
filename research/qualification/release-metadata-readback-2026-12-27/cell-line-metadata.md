# BioCroissant metadata for one public cell-line series

[The inventory](cell-line-metadata.json) lists three immutable Parquet
objects from GSE299394. It contains only table names, SHA-256 digests
and byte counts. The [Silver notice][notice] defines the disclosure and
attribution boundary. The wider file index is excluded because it describes
other sources. No participant values are included.

## What the record describes

The [source catalogue][catalogue] records one organism, one methylation
assay type and platform GPL21145. The [normalization record][protocol]
describes how the existing source was represented in Silver. Its 17
technical keys cannot establish a participant count or independent
replication. The metadata protocol reference identifies the transformation
of existing data. It provides no new experimental or clinical authority.

The [publication receipt][receipt] records three Parquet identities checked
by LFS SHA-256 and two metadata files checked by download. These are five
members of the original eight-object publication. The independent metadata
readback did not retrieve the Parquet payloads. The new test verifies
historical evidence offline. It contacts no provider.

## Reproduce the checks

Run the following from the repository root using the locked environment.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python -B -W error \
  -m unittest scripts.tests.test_methylation_release_metadata \
  scripts.tests.test_a08_biocroissant_validator scripts.tests.test_assurance_metadata
```

The test requires both the repository's strict BioCroissant checks and the
exact reviewed file. A schema-valid change can still describe the wrong
source. It also compares the Bronze manifest and its notice with the pinned
normalization, verifies the selected source object and matches all five
file identities to the published revision. The [review](cell-line-review.json)
records the rejected changes, initial misses and corrections.

This is a local qualification of one metadata record. The release inventory
mixes materials, assays and purposes. It cannot inherit this record's organism,
method or rights. No external validation, new Hub publication, scientific
use, automatic cohort admission or A08 promotion is claimed.

[notice]: ../methylation-silver-2026-12-26/NOTICE.md
[protocol]: ../methylation-silver-2026-12-26/normalization.json
[receipt]: ../methylation-silver-2026-12-26/publication-receiving.json
[catalogue]: ../../releases/2026-12-08-catalogue-refresh/tables/datasets.jsonl
