# T01.01b — structural qualification of public engineered-model workbooks

Stacked on #105. The first 13 pinned source-byte receipts are the fixed input;
see the [combined
receipt](lysosomal-engineered-workbook-byte-receipt-2026-12-05.json). This is
administrative source qualification only, not a scientific analysis or N1
freeze.

The published [nMOST study](https://doi.org/10.1126/sciadv.adu5787) and
[neuronal study](https://doi.org/10.1073/pnas.2609132123) provide experimental
contexts, with engineered cell lines rather than independent patient cohorts.
Independently cultured cells can be biological replicates within a model
experiment, not independent human participants. The neuronal study identifies
ST004217 as its lipidomics deposition; replace the earlier tentative Farber-only
lead description with this explicit study linkage. Cellosaurus identifiers and
the latest Key Resource Table establish model references, not consent to acquire
physical cells (which have their own material transfer terms).

[Zenodo v4 (19193703)](https://zenodo.org/records/19193703) lists the same MD5
as v2 (17296003) for Dataset S1–S6, but a revised Key Resource Table and
additional SourceDataFile workbook. Compare complete source declarations and
version-specific licences. Receive the three previously unchecked XLSX files
listed at [nMOST v0.1](https://zenodo.org/records/13905094) and the two new v4
workbooks against their exact listed MD5; these are explicitly bounded
engineered-model source candidates. No claim of exhaustive intake of the 3.9 GB
archive or of matching newer nMOST revisions.

Reader choice: Python standard-library ZIP and XML readers suffice for one
bounded structural inspection; no new dependencies or competing persistent
runtime. Report worksheet names, dimensions, observed populated row/cell counts,
cell kinds, formula/error counts, controlled header-field signals, and public
model-gene/Cellosaurus row co-location only in resource/genotype workbooks. No
formula evaluation or export of arbitrary cells. Co-location is not confirmation
of genotype, clone identity, perturbation, control pairing, independent
cultures, or assay pairing. Exact hashes, workbook structure, and read-only
source metadata are not scientific QC. No raw publication, clinical sample
transfer, patient counts or inferential analysis.

Test-first RED: hosted run 47520332167, job 145675053658 at
0bf02c9b35bd4855d619bcd3ac0650ffefd74d7f failed with missing module as expected.
Implementation and actual source receipts require current-base Strict CI and
independent review.
