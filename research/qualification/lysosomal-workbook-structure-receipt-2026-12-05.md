# T01.01b — observed workbook structure and model-reference evidence

[PR #108](https://github.com/edithatogo/rare-venomics/pull/108); source [run
47520543506](https://github.com/edithatogo/rare-venomics/actions/runs/47520543506),
job 145675702726, artifact 15933440498. Observed revision
`0daab0cb3845b2d27b5d28543ac9b3ebc4bbf37f`. Independent artifact inspection:
archive SHA-256
`bb993bfae80d39423de4d3471911795d71088a09271e969cf64c523356cf0e7f`; receipt JSON
SHA-256 `84b10a23164988c97cf254481d9232b3ae3c3d8494ea1de9b4c88f282ca473e9`.
Prior combined byte receipt SHA-256
`d7aff89dfcfe9e3bbb8da0ce64e7624d0092993c2839d524e321fe33a1cfc6cb`.

Observed 18/18 exact file-byte checks and 18/18 structural checks (101,429,092
bytes), 123 worksheets, 181,220 populated rows, 11,904,892 populated cells,
7,843,858 numeric-typed, 3,362,840 text-typed, 698,190 other-typed, including
three formula-bearing and four explicit error cells. Formula-bearing cells were
not evaluated. These are workbook counts, not biological sample or feature
counts; headers, indices, derived tables and overlaps are included. All three
synthetic tests passed. The source job succeeded with network blocking; separate
Strict CI originally failed on a generic secret-pattern match to a public source
MD5 next to a resource-table filename. Keep the failure historical; exact source
checksums moved to typed allowlist and current-head gates still required.

| Source record | File | Sheets | Bytes |
| --- | --- | ---: | ---: |
| 13905094 | Table S2_nMOST-LSD_proteome-lipidome.xlsx | 4 | 17159382 |
| 13905094 | Table S1 - KO_MiSeq.xlsx | 2 | 16580 |
| 13905094 | Table S3_CrossOme_Cluster_Signatures.xlsx | 2 | 69325 |
| 13905094 | Table S4_nMOST-4KO.xlsx | 4 | 5883857 |
| 13905094 | Table S5_TMTproteomics_Ctrl-NPC2_GluGalFAC.xlsx | 4 | 14957641 |
| 13905094 | Table S6 - iN_neurogenesis_nDIA_LFQ.xlsx | 2 | 8083483 |
| 17296003 | Dataset S1.xlsx | 3 | 419706 |
| 17296003 | Dataset S2.xlsx | 2 | 6969319 |
| 17296003 | Dataset S3.xlsx | 2 | 4907902 |
| 17296003 | Dataset S4.xlsx | 5 | 17781798 |
| 17296003 | Dataset S5.xlsx | 3 | 709873 |
| 17296003 | Dataset S6.xlsx | 3 | 223843 |
| 17296003 | Key Resource Table.xlsx | 2 | 30074 |
| 13905094 | Table S5_nMOST-LSD_proteome-lipidome.xlsx | 4 | 17159297 |
| 13905094 | Table S7_Source Data File.xlsx | 18 | 66413 |
| 13905094 | Key Resource Table.xlsx | 2 | 31091 |
| 19193703 | Key Resource Table_20260409.xlsx | 1 | 30198 |
| 19193703 | SourceDataFile_20260503.xlsx | 60 | 6929310 |

## Avoid false replication

- The nMOST S2 and S5 proteo-lipidomic workbooks have different SHA-256 values
  but the same four sheet names, dimensions and 1,829,638 populated cells each.
  They may be alternative versions/projections of the same experiment. Hold both
  as one unresolved source family until exact content/contrast reconciliation;
  do not treat either as independent replication.
- nMOST PhenoData declares a 193-row range with sample and genotype headers;
  this is not a count of independent cultures. Proteome and lipidome matrices
  declare ranges A1:GN7025 and A1:GO2295, respectively. Confirm column/sample
  key matching, units, missingness and technical vs biological replication
  before contrasts.
- Neuronal Dataset S2 and S3 contain day 50 and day 30 nDIA tables,
  respectively; S4 contains PPI/complex results rather than independent raw
  observations; S5 contains HeLa LysoIP control/ASAH1 TMT data; S6 contains HeLa
  whole-cell and LysoIP lipidomics. Preserve experiment strata.
- Formula/error cells occur in nMOST TMT workbook
  all_stats_results_MSstats_Plex1 (three formulas and three errors) and neuronal
  Dataset S6 HeLa_wholecell_lipidomics (one error). Determine source semantics
  before accepting numerical exports; do not replace errors with zero.

## Model-reference crosswalk

[Controlled row
observations](../registries/lysosomal-cellosaurus-source-signals-2026-12-05.json)
retain 38 Cellosaurus identifiers in nMOST, 26 in neuronal v2 and the same 26 in
v4. Across the two resources there are 59 distinct public model IDs and five
shared IDs: CVCL_D1KR, CVCL_D1KT, CVCL_D5EK, CVCL_E3BP, CVCL_E3BQ. This is
explicit evidence of overlapping model references, not independent cultures or
donor independence. 29/38 nMOST and 23/26 neuronal resource rows contain exactly
one recognised gene-label signal and one identifier; missing label signals are
unknown, not evidence of wild type. The genotype-validation workbook contains 30
recognised gene labels, but neither that nor row co-location proves the
molecular genotype of a specific line. Resolve via source annotations,
Cellosaurus and original genotype tables; distinguish cell line, clone, culture,
assay and perturbation. No scientific admission.

## Version-specific declaration reconciliation

Both original records and the published v4 (19193703) returned CC BY 4.0. v2 to
v4: 13 same declared name/size/MD5, 5 changed under same name, 7 added, 6
removed; these are declaration comparisons, not byte-identity proof for all
same-name objects. Six S1–S6 declarations unchanged. The revised Key Resource
Table and SourceDataFile_20260503 were actually acquired and hashed. The
original 13 workbooks reverified; five additional workbooks inspected. Do not
silently replace the original v2 receipt. No bulk molecular-file mirror or
acquisition of patient specimens.

Next: qualify worksheet header and feature semantics, declared sample-key
linkage, genotype/Cellosaurus identities, biological and technical replicate
relationships, exact S2/S5 content differences, and missing/error handling. Pin
the original source analysis and freeze N0/N1 for each scientifically justified
contrast before inference. Preserve actual file checks and analytic eligibility
separately.

## Receiving-candidate CI repair

Exact prior PR head `9224b20d3b6a463dd6bac6b72c6e6e59fea9813d` is retained as
immutable provenance; the failed
Strict CI runs
[47521281534](https://github.com/edithatogo/rare-venomics/actions/runs/47521281534)
and
[47521765727](https://github.com/edithatogo/rare-venomics/actions/runs/47521765727)
remain historical evidence. The original workflow commit
[7ee38a96](https://github.com/edithatogo/rare-venomics/commit/7ee38a965e46237f111d692444be4e42b0621251)
line 60 contained the published MD5 declaration for the 31,091-byte nMOST
Key Resource Table workbook; its identity was verified by the retained source
receipt. The current workflow already reads checksums from the typed source
allowlist. The scanner finding in the obsolete commit is not a credential.
Reconstruct the unmerged receiving candidate from current main
`edf7331728071902aff6d0e7f76033473d3cc424` with an exact prior-head lease,
retaining the seven scoped
paths and all source/receipt evidence, plus formatting and boundary regression
tests. Do not rewrite main, other PRs, or weaken any scanner or required check.
Native full-history and Strict CI must pass on the new reachable candidate;
the historical failure is not converted into a pass. The new tests cover
missing and malformed workbook members, relationship integrity, sparse rows,
cached text, boolean cells, invalid row/string references and resource budgets.
No scientific computation or admission changes.
