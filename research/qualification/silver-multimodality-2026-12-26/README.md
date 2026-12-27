# Silver multimodality qualification (2026-12-26)

This directory documents non-participant Silver layer dispositions across
three modalities for `edithatogo/rare-omics-atlas`. No scientific analyses,
differential expression tests, clinical interpretations, or cross-modal
linkages are performed here. Every disposition retains
`scientific_admission: false` and `participant_measurements: false`.

## 1. Reference pharmacogenomics (`pgx_reference`)

Covers the 32 CC0-1.0 CPIC diplotype-phenotype reference workbooks across 16
pharmacogenes and 2 editions (`2026-10-26`, `2026-12-11`), with
`gene_drug_pairs_status: held_no_gene_drug_table`. See
[cpic-NOTICE.md](cpic-NOTICE.md) and
[cpic-normalization.json](cpic-normalization.json) for pinned checksums, table
counts, and redistribution terms.

## 2. Expression (`GSE126575` VenomSeq)

- Profile: `expression_source_counts_v1` (`count_unit: raw_read_counts`)
- Source: Bronze release `2026-12-08-venomseq-originals` at Hub revision
  `e1ed5656abb5892102b2dc56f1bd9d7a497017cb`
- Material: 192 `IMR-32` cultured neuroblastoma cell-line assays
  (`GSM3607850`–`GSM3608041`, `Homo sapiens`, taxon ID `9606`), 27 treatment
  labels; not independent people or venom animals
- Dimensions: 192 samples (48 `matched_exact`, 144 `matched_zero_padded`),
  25,132 unique features (92 `ercc_spike_in`, 5 `mapped_hgnc_pinned`, 25,035
  `held_no_pinned_entrez_map`), 4,825,344 rows, 2,273,982 nonzero rows,
  raw count sum `235049101`, 0 negative counts
- Parquet tables (zstd, sorted by `(sample_id, entrez_gene_id)`, zero custom
  metadata, 14,266,021 bytes total / 13.61 MiB):
  - `features.parquet`: 14,147,525 bytes
  - `sample_metadata.parquet`: 5,091 bytes
  - `feature_entity_map.parquet`: 113,405 bytes
- Notice and profile:
  - [expression-NOTICE.md](expression-NOTICE.md)
  - [expression-normalization.json](expression-normalization.json)
- Processing boundary: zero normalization, transformation, imputation, DEG
  analysis, or scientific `N1` freeze.

## 3. Proteomics scope on 26 December

Status: `held_requires_dedicated_method_qualification`. No forced or unreviewed
peptide/UniProt Silver tables were created.

- `2026-12-11-venomics-curation` (`PXD043541`): 33 of 164 manifest objects
  (30 `.yada.ctxt` deconvoluted spectral text files totaling 288,572,511 bytes,
  1 `checksum.txt`, and 2 PRIDE projection JSON files; 288,633,810 bytes
  total). Held pending proteomics search/deconvolution method qualification,
  FDR control, and species-specific FASTA provenance.
- `2026-12-11-v02-animal-originals`: 15 of 34 manifest objects (5 `.xls` and
  10 `.xlsx` multi-sheet supplementary spreadsheets totaling 23,630,405 bytes
  across `alatina-supplements`, `bothrops-pairs`, and `chironex-proteome`).
  Held pending per-sheet schema contracts, Excel type-coercion checks, and
  non-model taxon/protein crosswalks.
- Disposition record:
  [proteomics-disposition.json](proteomics-disposition.json)

## 4. Public Silver receipts in the graph

The [first joint record](publication-receiving-2026-12-26.json) identifies
the expression and CPIC releases. The [27 December receipt][fifth]
covers one non-participant projection from the animal originals after
the earlier disposition. Its [source notice](proteomics-NOTICE.md)
applies. All 93 unpinned mappings remain held. The remaining source files
keep their earlier disposition.

With the AIHW aggregate and GSE299394 cell lines, five received records
supply public addresses. The 25 planned descriptors keep their previous
status. The change adds only provenance to Layer 0. It leaves the text
index, scientific holds and study relationships unchanged.

[fifth]: proteomics-publication-receiving-2026-12-27.json

Layer 0 stores one record per publication. The expression record points to
one source manifest. The first two CPIC manifests each select 15 workbooks.
The storage manifest adds one per edition, bringing each to 16 and the
total to 32. The first CPIC release ID in sorted order holds the record.
The other two point to it. The graph checks all three manifest digests
and counts the publication once. This choice gives no source priority.

### How to verify a run

Use the same run and attempt for the Silver plan and graph archives.
Check the producing jobs, checkout and archive digests before opening them.

1. Compare the five publication IDs, object digests, immutable revisions
   and table URIs in `silver-plan.json` with the graph's Layer 0 records.
   Keep the 50-row factual source index separate from the cell-line tables.
2. In the graph archive, check `silver-range-check.json` against the
   metadata snapshot. For a pull request this is `graphrag-snapshot.json`.
   After the main workflow adds historical results, use
   `graphrag-metadata-snapshot.json`. The input graph revision must still
   agree with the final snapshot.
3. Expect 16 distinct address hashes. For each, the [reader](receive_plan.py)
   verifies the four-byte signature, then counts rows with DuckDB 2.0.1
   at the immutable `hf://` address. It disables prefetch, full-download
   fallback and external file caching. HTTP 206 alone can still cover a
   whole small file. Require the two exact GET ranges for the eight-byte
   trailer and the reviewed footer, including the total file size, identity
   encoding and both declared response lengths.
4. Compare the rows sorted by `uri_sha256` with the [review][ranges].
   A pass covers 64 signature bytes and 115,168 declared bytes across
   files totalling 171,416,865 bytes. DuckDB reports response headers.
   After each count the reader sums validated `Content-Length` values
   for logged GETs. This check cannot cap traffic in advance or measure
   unlogged retries, headers or redirects. A missing observation, extra
   logged GET or incorrect count fails the check. Never publish HTTP logs.

[ranges]: bounded-read-review-2026-12-27.json

The reader runs on same-repository pull requests to main and on the main
schedule or manual run. A caught reader exception stops the job before
upload. The reader logs only the exception class and a false verification
flag. Setup failure or cancellation may leave no receipt. A missing or
failed receipt gives no credit. The checks leave row integrity, joins and
biological interpretation to their separate reviews. The [earlier
review](receipt-review.json) covers the original 13 addresses and their
explicit signature probes. It supplies no DuckDB byte total.
