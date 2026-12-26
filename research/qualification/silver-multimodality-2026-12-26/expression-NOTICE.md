# VenomSeq expression Silver projection notice

## Scope and attribution

These Silver Parquet tables project raw read counts and assay metadata from
NCBI GEO series [GSE126575][geo] (`GSM3607850`–`GSM3608041`), preserved at the
immutable Bronze release `2026-12-08-venomseq-originals` (Hub revision
`e1ed5656abb5892102b2dc56f1bd9d7a497017cb`).

Credit Joseph D. Romano and colleagues,
[Discovering Venom-Derived Drug Candidates Using Differential Gene
Expression][article] (DOI `10.3390/toxins15070451`), and the
[GSE126575 deposit][geo]. Source objects:

- `GSE126575_venomseq_25venoms-vs-imr32_counts.csv.gz` (3,039,015 bytes,
  SHA-256 `1877765d38ca56f6e1fc1c18965647222f6e026eb6821ec7b9a3dcaaceb003d4`)
- `GSE126575_gsm_brief_2026-12-01.txt` (588,248 bytes,
  SHA-256 `5d7c6c616b85e765c545affeca1a2cf0dbd5ade5fb20c945e94843d4cf741bd2`)

The pinned gene-reference crosswalk uses the repo-pinned HGNC 2026-10-06
snapshot (`research/registries/hgnc-gene-references.json`, CC0-1.0) covering
five approved genes only (`KMT2D`, `KDM6A`, `NSD1`, `DNMT3A`, `EZH2`).

## Source policy and rights

The [GEO disclaimer][disclaimer] and [NCBI molecular-data policy][policy],
reviewed 8 December 2026, support public use and distribution while retaining
contributor rights and source attribution. This Silver projection does not
assign the article's CC BY licence or a public-domain dedication to every
deposited object. No NCBI or contributor endorsement is claimed. Original
release notice `releases/2026-12-08-venomseq-originals/NOTICE.md` remains
applicable.

## Technical and scientific boundaries

These 192 assays are cultured human neuroblastoma `IMR-32` cells (`Homo
sapiens`, taxon ID `9606`), not 192 independent people or venom animals.
Replicate structure and biological independence remain separate scientific
questions.

Values in `features.parquet` preserve unmodified integer `raw_read_counts`.
This projection performs zero count normalization, transformation,
imputation, filtering, differential gene expression (DEG) analysis, or
scientific `N1` freeze. All 92 `ERCC-` spike-ins are classified as
`ercc_spike_in`. Non-pinned Entrez gene IDs remain
`held_no_pinned_entrez_map` without inferred symbols.

`participant_measurements` is `false`. `scientific_admission` is `false`.

[geo]: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575
[article]: https://doi.org/10.3390/toxins15070451
[disclaimer]: https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html
[policy]: https://www.ncbi.nlm.nih.gov/home/about/policies/
