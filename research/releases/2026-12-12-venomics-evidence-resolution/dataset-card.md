# Venomics evidence resolution: metadata release

Release: `2026-12-12-venomics-evidence-resolution`.
Prepared 12 December 2026, Australia/Brisbane.

This release preserves the four-stream source qualification received through
[GitHub PR220](https://github.com/edithatogo/rare-venomics/pull/220), at commit
`85c2ffd6813320e1e331358db0dfab1ea88cf8bb`. It contains 45 unchanged metadata
files, this overview, a source notice and a packaging record. The existing
publisher adds the exact manifest and publication provenance separately.

Read [NOTICE.md](NOTICE.md), [packaging.json](packaging.json), the exact
manifest and
[the package overview](https://github.com/edithatogo/rare-venomics/blob/85c2ffd6813320e1e331358db0dfab1ea88cf8bb/research/qualification/venomics-evidence-resolution-2026-12-12/README.md)
before reuse.
The metadata preserves source acquisition, attribution, QC, failed attempts,
protocol proposals, actual independent reviews and explicit remaining holds.

## Bothrops quantitative source

The three original publisher tables were recovered and independently
qualified. Table2 contains 152 features, 16 source groups, five labelled
individual-animal columns and four measurement blocks: 3,040 numeric cells.
The complete numeric cells are finite and nonnegative. Ten technical labels
and 30 runs do not add independent animals.

The source-labelled unit crosswalk and source QC are accepted. Table3
pooling/caption, coverage and threshold inconsistencies remain explicit, as
do unknown processing and aggregation rules. A finite published-column
benchmark is prospectively suitable; its N1 remains unfrozen and no new
composition, population, habitat, genotype, potency or clinical effect was
computed. Original publisher tables and complete extracted profiles are
source-linked rather than mirrored here.

## Historical clinical sting sources

The official 2017 CSV with 265 source records was recovered. Its source keys
match the historical service keys and occur in the expanded 1,081-record
extract. Selected category/year/month values agree for shared keys; this is
not whole-row equivalence. Three CSIRO occurrence versions preserve the same
1,081 keys.

These identifiers do not establish patient or independent-event counts.
Native XLSX, adjudicated record-to-event mapping, a permitted repeat-person
key and the crosswalk to the report's 1,268 records remain missing. Original
clinical rows and narratives are not selected for this release.

## Early venom immunotherapy

Explicit GEO/BioSample/library identifiers link all 187 assays to ENA runs.
Assay-linked read totals identify 156 runs in a 75-base stratum and 31 in an
85-base stratum. The published anonymous read array matches 186/187 values
as a multiset; no row-order or person mapping is inferred.

Day7 complete pairs comprise 12 people and 24 rows. The declared full design
has 18 columns, rank 16 and eight residual degrees of freedom; the Day7
coefficient is estimable. The 8-hour and 24-hour coefficients remain aliased.
Export history, measurement scale, assay QC/eligibility, precision weights
and physical batch meaning remain unresolved. The proposed finite summary
was not admitted for execution, and no new response effects were computed.

## Morbakka reference evidence

All three accession-version pairs are exact full reverse complements. This
resolves their orientation change, while chromosome7 annotation differences
remain. The chromosome8 published 702-bp/61.3%-AT description does not match
the 2,083-bp/64.3303%-AT deposited sequence or its 663-bp CDS; none of the 40
eligible 702-bp windows containing that CDS match the reported AT percentage.

The exact published reference, GenBank voucher alias and one-day collection
date difference remain unresolved. The explicit SRA-to-BioSample chain does
not prove same-animal identity or an undocumented timezone correction.
No new biological comparison or sequence-function claim is admitted.

## Preservation and replay

The selected metadata is unchanged from the received source package.
Five replay/test code files and the unsent clarification draft remain linked
to their exact Git blobs in [packaging.json](packaging.json). Original source
payloads and person-labelled derived tables are excluded. The historical
protocols and results retain their original identities and claim boundaries.

The pipeline registration uses `mode: publish`, owner milestone
`T09.hf_publication` and no consumer stages. It changes no publisher,
workflow, global dataset card, scientific admission or analysis result.
Upload and immutable remote read-back remain separate observed outcomes.
