# Two dated CPIC reference archives

A change to the live provider cannot tell us whether a code change broke the
December projection. The [workflow][wf] checks the two questions separately.

## Which file identities are fixed?

The [October][old] and [December][new] registers each record 785 catalogue
entries. Each has 769 metadata-only entries, 15 selected workbooks and one
held identity. The two registers are observations at different times. Their
counts cannot be added to estimate unique records.

| Report date | Selected | Separate storage | Archived bytes |
| --- | ---: | ---: | ---: |
| 26 October 2026 | 15 | 1 | 2,214,871 |
| 11 December 2026 | 15 | 1 | 2,215,989 |

Both selections must match the respective Bronze manifests by record, gene,
URL, length and SHA-256. The register digests also bind the catalogue pages
and change dates. The [storage manifest][stored] supplies the two additional
dated objects under record 1405723. Neither enters a 15-workbook selection.
The reviewed [Silver projection][profile] includes all 32 reference files.

## What the checks establish

Same-repository pull requests on the listed paths and main dispatches run the
[archive check][check]. It validates the registers, Silver profile, derivation
inputs and source set before any workbook request. It downloads the public
files at the fixed revision using the existing Silver reader. Each file must
match its length and digest. The reader rebuilds three temporary Parquet
tables and checks the DuckDB join. All three file digests and lengths, counts,
flags and query results must match the reviewed profile exactly. The expected
join has 214,764 rows. Only an aggregate receipt leaves the runner.

A separate main dispatch path measures current catalogue drift, comparisons
with the live reference and native replay under the existing fidelity gate.
An unavailable Hub cannot suppress those jobs. Inspect the actual statuses,
including holds, before using a result. A successful archive comparison says
nothing about current provider agreement. A fresh source edition needs a
separate review. Neither path changes the published objects or accepts a new
edition. The optional export remains off by default.

The [offline evidence](qualification.json) covers descriptor reconciliation
and tests using simulated projection results. Its two overlapping Python
groups are reported separately. The [independent reviews](review.json) cover
the implementation. Hosted and receiving-main results require their own
evidence. All 16 gene mappings, the gene–drug table, new native support,
the factorial tranches and clinical interpretation remain on hold.

[wf]: ../../../.github/workflows/t06-cpic-source.yml
[check]: ../../../scripts/pgx_cpic_snapshot.py
[old]: ../../registries/t06-cpic-corpus-pins-2026-12-06.json
[new]: ../../registries/t06-cpic-corpus-pins-2026-12-19.json
[stored]: ../../releases/2026-12-25-cpic-storage/manifest.json
[profile]: ../silver-multimodality-2026-12-26/cpic-normalization.json
