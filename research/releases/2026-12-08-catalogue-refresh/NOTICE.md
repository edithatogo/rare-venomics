# December public catalogue snapshot

This release preserves the five exact factual metadata outputs acquired by
[run 47859547649](https://github.com/edithatogo/rare-venomics/actions/runs/47859547649)
at source revision `652f78bdec2781545a9acdba6526ce3ab169d34e`.
Their combined size is 2,191,208 bytes. The original source receipt is included
unchanged as `source-receipt.json`; its `publication: false` describes the
acquisition run, not the outcome of a later preservation attempt. This release
is complete only when its own immutable Hub transfer and read-back succeed.

## Attribution and source-specific basis

The catalogue is a factual, allowlisted transformation of official NCBI
E-utilities/GEO SOFT and EMBL-EBI PRIDE metadata. Credit those repositories,
the source accessions and the linked original studies. Exact request URLs,
retrieval timestamps, response sizes and SHA-256 values remain in
`silver/catalogue/2026-12-08/requests.jsonl`.

This uses the source-specific metadata basis of the
[reviewed original catalogue release](https://github.com/edithatogo/rare-venomics/blob/652f78bdec2781545a9acdba6526ce3ab169d34e/research/releases/2026-11-22/LICENSES.md),
including the recorded [NCBI source policy](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html)
and [GEO FAQ](https://www.ncbi.nlm.nih.gov/geo/info/faq.html).
The existing source review, not a new blanket licence, supplies this basis.
Source-owner rights and each accession's rights record remain separate.
Only PXD003403's factual catalogue metadata is included; its legacy project
licence is unresolved, and this release neither mirrors its proteomics files
nor applies a later PRIDE CC0 policy retrospectively. Controlled EGA companion
files are excluded. Original project documentation and transformations retain
attribution to Rare Omics Atlas / Rare-Venomics and their cited sources.

## Preserved scope

The five outputs are `datasets.jsonl`, `assays.jsonl`, `files.jsonl`,
`requests.jsonl` and `summary.json`. They report 29 catalogue accessions,
2,532 series-assay memberships, 2,465 distinct GEO assay accessions,
4,514 source-file metadata rows and 114 successful source requests.
These are the original recorded denominators; none counts independent
participants or proves acquisition of the listed source files.

The full raw API/SOFT cache, contact details, personal traits, diagnoses,
variant values and unrestricted clinical text are outside this projection
and are not selected. Request cache-object references are provenance fields,
not retained response bodies. The unchanged 22 November snapshot remains
available at its own immutable revision; the December snapshot uses a new
path and does not overwrite it.

The existing catalogue metadata adapter may verify the four JSONL tables
and report their row counts. The fifth output, `summary.json`, and the source
receipt remain hash-bound context. This receiving check does not claim a
new API acquisition, source-file download, cohort admission, biological
independence or frozen scientific protocol. Scientific admission remains
false and the independent-cohort count remains unknown.
