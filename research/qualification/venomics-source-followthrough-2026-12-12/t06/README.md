# GSE240503 supplement and design follow-through

Date: 12 December 2026 (Australia/Brisbane). Scope: source qualification and
metadata-only design audit. **No new biological response effects were computed,
and no scientific analysis was admitted.** All earlier source receipts,
protocols and results remain unchanged.

The original supplements have now been received and checked. They improve the
source record and reveal a concrete design limitation: within the deposited
venom-allergy group, the 8-hour and 24-hour indicators are exactly aliased with
the authors' sequencing-filename batch labels. The Source Data workbook's
RNA-expression panels do not uniformly match the GEO export. Their numerical
and selection differences remain unresolved; the workbook cannot establish
complete export equivalence.

## Exact source recovery

The official [PMC open-access object manifest](https://pmc-oa-opendata.s3.amazonaws.com/PMC11599746.1/PMC11599746.1.json)
identifies the article version and each original supplemental object. All four
supplements were acquired with HTTP 200 and match the manifest's provider MD5;
SHA256 and byte length are independently retained in
[source-objects.json](source-objects.json).

| Original | Bytes | Role |
| --- | ---: | --- |
| MOESM1 | 21,376,372 | Supplementary figures and methods |
| MOESM2 | 1,612,963 | Reporting summary |
| MOESM3 | 370,831 | Transparent peer review; source-linked |
| MOESM4 | 213,611 | Figure values, sex labels and anonymous QC arrays |

The reporting summary describes sampling, exclusions, technical replication
and analysis. The other files preserve supplementary methods/figures, published
review context and the original Source Data workbook respectively.

The original [GEO workbook](https://ftp.ncbi.nlm.nih.gov/geo/series/GSE240nnn/GSE240503/suppl/GSE240503_SYSTACT_Th2_RNAseq_processed_data_20230801_for_geo_sorted.xlsx),
[full GEO sample metadata](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503&targ=gsm&form=text&view=full)
and [Zenodo code archive](https://zenodo.org/api/records/13926742/files/systact-code.zip/content)
were independently re-received and match their existing accepted SHA256s. The
code was inspected as inert text; it was not sourced, imported or executed.
The newly received PMC XML is a distinct provider representation from the
historical Europe PMC XML, and its separate digest is preserved.

The article and supplementary material retain the article's CC BY 4.0 notice
and third-party credit-line exceptions. The peer-review PDF contains its own
CC BY 4.0 notice. The existing NCBI reuse basis and the two preserved code-licence
notices remain unchanged. Direct publisher-CDN HEAD requests returned HTTP 503;
these failures are not treated as evidence that the public supplements were
unavailable through the official PMC route.

## What the supplements resolve, and what they do not

The Source Data workbook has 12 worksheets, 37 ZIP members, a valid CRC and
18,130 populated cells, with no formula cells. Its anonymous QC columns contain
201 RIN values, 201 RNA-concentration values and 187 read counts. These are
source QC arrays with **no verified assay-ID mapping**. Their row positions
cannot be joined to GEO samples, sex labels or the expression matrix by
assumption. The 201 QC samples are not 201 people or 201 accepted RNA-seq assays.

The reporting summary describes repeated sampling of source-reported independent
people and no technical replicates for the large-scale assays. It reiterates
sorting and extraction failures, but supplies no complete participant/visit
failure ledger or extraction/library batch map. Published aggregate sex
information does not qualify a participant-level sex join. No such join was
created.

The authors' earlier code qualification identifies the leading raw-filename
token as their batch convention. That convention is now applied exactly to the
187 source-labelled assays. It does not establish extraction, preparation or
library batch assignments, nor that an actual batch effect was removed.

## Complete published-panel source fidelity

The source-only checker enumerates **all 25 gene/group panels covering 20 genes**
in the workbook's RNA-expression sections: Figure 4k–l, Figure 5f–h and
Supplementary Figure 7. It retains all **111 panel/time families and 1,311
source measurement cells**. These published panels are used only to assess
source fidelity; they are not an outcome-selected analysis family.

Within each gene, group and declared time, sorted decimal value multisets are
compared with the matching GEO values. This deliberately creates **no person
correspondence**. Exact decimal equality is retained separately from an
additional six-decimal rounding diagnostic; originals are never rounded or
changed.

- Eleven families, all BCL3 panels, match exactly.
- Sixty-three families match at six decimal places, including the eleven exact
  families. This is a fidelity observation, not an acceptance tolerance.
- Five baseline panels contain 13 source values where the corresponding GEO
  group has 14: SOCS3, S1PR1, JAK1, STAT3 and SLC29A1.
- Other same-size families for those genes differ by more than the rounding
  seen in the Figure 4 panels. IER3 and FGF18 also have lower numerical precision.
  Every mismatch and count difference remains in
  [qualification.json](qualification.json).

The observed agreement supports partial published-panel correspondence. It
does **not** identify the exported workspace, prove that all 18,763 GEO features
share one processing stage, recover raw counts/library sizes/voom weights, or
license a second log transformation. No mismatch is silently repaired and no
missing cell is inferred.

## Exact categorical-design audit

The audit uses the existing rational-rank implementation with one indicator
per source-labelled person, categorical time and the authors' filename-prefix
batch indicators. It reads metadata only. Each named time-versus-baseline
coefficient is checked for membership in the full design's row space by exact
rational rank; there is no numerical tolerance or fitted outcome.

For the venom-allergy subset there are 52 assays, 14 source-labelled people and
11 author batches. Person plus time has rank **17/17**, with 35 residual degrees
of freedom. Person plus batch plus time has rank **25/27**, with 27 residual
degrees of freedom. The nuisance design has rank 24, so adding all three time
indicators adds only one independent dimension.

| Contrast | Complete pairs | Same author batch | Estimable coefficient? |
| --- | ---: | ---: | --- |
| 8 h minus baseline | 14 | 0 | No |
| 24 h minus baseline | 12 | 0 | No |
| Day 7 minus baseline | 12 | 3 | Yes, algebraically |

There is a direct integer identity behind the two failures. All three batches
containing venom-group 8-hour assays contain only that group's 8-hour assays;
all two batches containing its 24-hour assays contain only 24-hour assays.
Each time indicator therefore equals the sum of those exclusive batch
indicators. Adding an arbitrary time coefficient and subtracting it from those
batch coefficients leaves the fitted values unchanged. The source group/time
batch-pattern cross-tabs are retained as **counts only**, with no donor, assay
or batch-token identifiers.

The healthy and pollen groups' own person/batch/time designs are full rank,
29/29 in each case, with 41 and 36 residual degrees of freedom respectively.
They are different study groups. Borrowing them to estimate a common batch
effect requires an additional biological/model assumption and a separately
reviewed protocol; it is not an automatic repair for the venom-only contrast.

**Day 7 is algebraically estimable, not scientifically admitted.** Exact
measurement/export correspondence, source-stage missingness, relevant technical
QC and batch interpretation remain unresolved. Any later finite-source
benchmark requires fresh N0/N1, a precise source-unit estimand, complete-family
reporting, an independently reviewed consumer and its own immutable freeze.
The three contrasts above are design candidates recorded before any new
response effect; this document is not an N1 freeze.

## Verification, preservation and next decision

`qualify.py` reuses the received bounded OOXML parser, source metadata parser
and exact-rational rank helper, verifying their existing identities and all
nine source-object hashes before auditing. Its output contains source shapes,
fidelity diagnostics and aggregate design information only. Two invented
estimability controls and three source-fidelity controls exercise independent,
confounded, permuted, missing and rounded cases. Independent review must replay
the actual source before receiving this candidate.

```sh
cd research/qualification/venomics-source-followthrough-2026-12-12/t06
python qualify.py --repo-root ../../../.. --self-test
python qualify.py --repo-root ../../../.. --source-root /path/to/originals \
  --output /path/to/qualification.json
```

Preserve the original supplementary information, reporting summary and Source
Data through the existing trusted source publisher if their exact notices and
source-specific disclosure review pass. The workbook remains a person-level
published source, despite lacking explicit assay IDs; it is not a newly
anonymised aggregate. None of the originals or any person-labelled derivative
is selected for public Git. Source-linked Bronze is sufficient for the
transparent review file. Actual publication needs its own immutable read-back
receipt and does not admit an analysis.

The next scientific decision should keep the early venom contrasts held under
an author-batch-adjusted interpretation and first resolve the exact deposited
measurement/export history. A deliberately descriptive source-unit benchmark
may later be proposed with its technical and temporal mixture explicit; this
follow-through does not run or pre-approve it.
