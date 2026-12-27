# Bothrops atrox proteomics Silver projection notice

## Scope and attribution

These Silver Parquet tables project normalized venom spectral counts from
*Bothrops atrox* Supplementary Tables S1 and S2 of [Moura-da-Silva et al.
2020][article] (DOI `10.1371/journal.pntd.0008299`, `PMC7302866.1`), preserved
in the immutable Bronze release `2026-12-11-v02-animal-originals` at Hub
revision `5d6bc611a16e39b061c670f60611a05a3b187afe`.

Attribute Moura-da-Silva and coauthors,
[DOI `10.1371/journal.pntd.0008299`][article],
and the National Library of Medicine (NLM). Source objects:

- `pntd.0008299.s001.xlsx` (52,383 bytes, SHA-256
  `c9af36cb6cca128e02b548ed29ae256e1ebf98a3b1cf21fb872bc4ff9908afa9`)
- `pntd.0008299.s002.xlsx` (4,506,432 bytes, SHA-256
  `59f3cf57e13a9316b9c346bf28b5cd6b7b334b81754a006cb40c624b45259259`)

## Source policy and rights

The original JATS metadata for `PMC7302866.1` explicitly links the Creative
Commons Attribution 4.0 International licence (CC BY 4.0) with source-author
and NLM attribution required. This projection reads cached cell values only
and never evaluates workbook formulas or embedded scripts. Original release
notice `releases/2026-12-11-v02-animal-originals/NOTICE.md` remains applicable.

## Biological unit and held scope

The 14 included samples (`BATX_3`, `BATX_5`, `BATX_8`, `BATX_9`, `BATX_10`,
`BATX_13`, `BATX_15`, `BATX_18`, `BATX_24`, `BATX_25`, `BATX_27`, `BATX_28`,
`BATX_30`, `BATX_32`) represent individual culprit *Bothrops atrox* snake
venoms (`NCBITaxon:8725`, `venom_gland_flag: false`,
`biological_unit: individual_culprit_snake_venom`).

Only the observed header typo `BBATX_5` (row 4 col 19; row 122 cols 3 and 19)
is normalized to `BATX_5`, while preserving `BBATX_5` as `source_column_label`
in `sample_metadata.parquet`. S2's `Index` caption reports 92 isoforms, whereas
the workbook actually contains 93 isoform peptide sheets matching S1's 93
isoforms across 13 toxin families (89,259 non-empty peptide data rows); that
caption discrepancy is retained as `s2_caption_reported_isoforms: 92`.

The following items remain strictly excluded or held:

- `Control` columns (cols 16 and 32): excluded due to inconsistent
  individual-versus-pool description in the source article.
- All patient Table 1 clinical variables from `PMC7302866.1`.
- UniProt accessions (`uniprot_accession` stays `null` under honest-null policy
  with `mapping_status: held_no_pinned_uniprot_map`).
- `PXD043541`, `Alatina`, `Morbakka`, `Chironex`, and `glycomics` remain held.

## Technical and scientific boundaries

Normalized total spectrum counts (`intensity`, closing to 6,000 per animal) and
normalized exclusive unique spectrum counts (`exclusive_unique_intensity`,
closing to 730 per animal) are closed assay proxies, not mass fractions or
absolute concentrations. Family totals and `SVMP - Total` (row 97) are verified
for closure and not emitted alongside isoforms. Technical duplicate LC-MS runs
have no separate run axis in S1. Zero denotes no assigned spectral signal, not
proven biological absence.

`participant_measurements` is `false`. `scientific_admission` is `false`.

[article]: https://doi.org/10.1371/journal.pntd.0008299
