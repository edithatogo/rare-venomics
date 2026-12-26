# CPIC diplotype reference Silver projection

This release normalizes 32 pinned Clinical Pharmacogenetics Implementation
Consortium (CPIC) diplotype-phenotype reference workbooks into three zstd
Parquet tables (`features.parquet`, `sample_metadata.parquet`, and
`feature_entity_map.parquet`) from the immutable Bronze dataset
`edithatogo/rare-omics-atlas` at revision
`e1ed5656abb5892102b2dc56f1bd9d7a497017cb`.

It covers 16 pharmacogenes across two dated report editions (`2026-10-26` and
`2026-12-11`), including `MT-RNR1` (provider record `1405723`). All source
cell literals, including `n/a`, inequality markers, and spacing variants, are
preserved verbatim without clinical recoding, coercion, or imputation.

## Attribution and licensing

Source: Clinical Pharmacogenetics Implementation Consortium (CPIC), ClinPGx.
Primary resources are available at [ClinPGx CPIC][cpic] and the
[pharmacogene reference page][gene-ref]. Under the official
[CPIC licensing page][cpic-licence] and the [CPIC data repository terms][lic],
CPIC-curated content is dedicated under [CC0 1.0 Universal][cc0].

This notice covers only the 32 CPIC reference workbooks and their literal
tabular projection. It does not relicense other ClinPGx/PharmGKB content,
PharmVar, third-party assets, logos, or branding.

## Upstream Bronze notices

Each source workbook remains bound to its original Bronze release manifest and
notice:

* [2026-12-08-cpic-diplotypes NOTICE][n-dec08] (15 workbooks, `2026-10-26`)
* [2026-12-19-cpic-diplotypes NOTICE][n-dec19] (15 workbooks, `2026-12-11`)
* [2026-12-25-cpic-storage NOTICE][n-dec25] (2 `MT-RNR1` workbooks, record
  `1405723`, editions `2026-10-26` and `2026-12-11`)

## Scope and holds

* `gene_drug_pairs_status: held_no_gene_drug_table` — no gene-drug pair table
  is pinned or joined here; `guideline_url` carries the manifest's
  `upstream_reference_url` (`pgxGeneRef`).
* `feature_entity_map.parquet` matches only the five-gene pinned HGNC subset
  (`research/registries/hgnc-gene-references.json`); all 16 pharmacogenes
  remain `held_unpinned_hgnc_gene` with null `entity_id`.
* `scientific_admission: false` and `participant_measurements: false`.

These tables contain public reference entries only. They do not provide
clinical calls, prescribing advice, treatment guidance, or cohort admission.
Guidance can change; consult [current CPIC guidelines][cpic-home] and
[relevant publications][cpic-pubs] before relying on any content in clinical
practice.

[cpic]: https://www.clinpgx.org/cpic
[gene-ref]: https://www.clinpgx.org/page/pgxGeneRef
[cpic-licence]: https://www.clinpgx.org/page/cpicLicensing
[lic]: https://github.com/cpicpgx/cpic-data/blob/5ee5faf059211ff4636573aedda0eafc94deb1fc/LICENSE.md
[cc0]: https://creativecommons.org/publicdomain/zero/1.0/
[cpic-home]: https://cpicpgx.org/
[cpic-pubs]: https://www.clinpgx.org/publications?cat=CPIC&cat=guideline
[n-dec08]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/resolve/e1ed5656abb5892102b2dc56f1bd9d7a497017cb/releases/2026-12-08-cpic-diplotypes/NOTICE.md
[n-dec19]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/resolve/e1ed5656abb5892102b2dc56f1bd9d7a497017cb/releases/2026-12-19-cpic-diplotypes/NOTICE.md
[n-dec25]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/resolve/e1ed5656abb5892102b2dc56f1bd9d7a497017cb/releases/2026-12-25-cpic-storage/NOTICE.md
