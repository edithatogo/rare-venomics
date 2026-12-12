# GSE240503: export history, archive QC and a prospective Day7 protocol

This increment recovers assay-linked sequencing metadata and the public code
history. It completes a source qualification result, with a prospective protocol
for the remaining analysis choices. It does not calculate new RNA response
effects or admit a biological, causal, clinical-prediction or efficacy claim.

The received [source follow-through](../../venomics-source-followthrough-2026-12-12/t06/README.md)
is unchanged. Exact original identities are in [sources.json](sources.json),
actual retrieval outcomes in [acquisition.json](acquisition.json), deterministic
aggregate results in [qualification.json](qualification.json), and the next
analysis choices in [prospective-protocol.md](prospective-protocol.md).

## What is newly resolved

**Assay identity.** All 187 GEO assays have a unique ENA run through an explicit
SRA experiment accession. BioSample accession and GSM library name independently
agree for all 187. This establishes deposited assay identity, not clinical
eligibility.

**Assay-linked technical metadata.** ENA provides positive read and base counts
for all 187 runs. Read counts range from 23,730,170 to 78,693,014. Alignment rates,
quality scores, contamination, sorting purity and individual RNA quality remain
unbound.

**Read-length discrepancy.** Base count divided by read count is exactly 75 for
156 runs and 85 for 31. Representative ENA experiment and run XML corroborate
both strata. All 187 GEO records state a nominal 75 bp protocol. The discrepancy
has no verified explanation; FASTQ records were not inspected.

**Published read-count comparison.** The anonymous Source Data array and ENA
counts have 186 of 187 entries in their exact multiset intersection. One value
differs; the Source Data total is 1,892,855 reads higher. No row order, person
match or correction is inferred.

**Code history.** One public branch has a complete five-commit lineage. All 38
Zenodo files match the current GitLab blob identities. The three earlier full
trees differ only in README; the initial commit contains README alone. No tags
or releases were returned. This bounded public history contains no additional
analysis code, workspace or exact workbook export. Private or deleted history
is outside the observation.

**Public i3Dare.** The article-linked workbook was recovered: 21 ZIP members,
one Hyper extract, 37 worksheets, and CyTOF gating/percentage metadata. No RNA,
RIN, GSM or SRX tokens occur in its data-source XML metadata. Extract rows were
not read; no RNA mapping is established.

**Complete-pair Day7 design.** The 12 deposited VAP pairs yield 24 rows,
12 person indicators, six author-prefix families, 18 design columns, rank 16
and eight residual degrees of freedom. The Day7 contrast is estimable. This
metadata-only evidence does not validate the measurement scale, exclusions,
physical batches or an RNA effect.

The ENA report is an independently deposited archive representation linked by
explicit identifiers. It is not an independent participant cohort or independent
biological replication. The supplement and GEO workbook also represent the same
study. [S1–S4]

## Technical variation and missingness

All 20 author filename-prefix families are homogeneous for the archive mean
read-length stratum: 16 families contain 75-base runs and four contain 85-base
runs. This is evidence that the prefix carries technical information. It does
not establish whether it denotes a sequencing run, library-preparation batch,
extraction batch, submission grouping or a combination. Replacing all prefixes
with the two read-length strata solely to make an early-time contrast estimable
would discard unresolved technical structure. [S1, S3]

| Group | Enrolled | In GEO | Assays | Scheduled slots | Absent slots |
| --- | ---: | ---: | ---: | ---: | ---: |
| VAP | 18 | 14 | 52 | 72 | 20 |
| PAP | 16 | 14 | 65 | 80 | 15 |
| HC | 10 | 10 | 70 | 70 | 0 |

These are schedule and deposition counts. They are not a newly inferred ledger
of collected, failed, excluded or unavailable specimens. Among people represented
in GEO, four VAP and five PAP scheduled visit slots lack a deposited assay.
The paper attributes exclusion of the first three VAP to sorting problems,
describes other missing samples mainly as RNA extraction failures, and reports
one staining-related exclusion. Those general statements do not provide an
assay-linked exclusion ledger for the deposited matrix. [S1, S2]

The author script allocates 188 sample slots and constructs a 39-person
demographic roster, comprising 15 VAP, 14 PAP and 10 HC. That roster is not an
observed count of distinct people in a received workspace. The public workspace
is absent, and the GEO deposit has 187 assays and 38 people. A single documented
PAP sample deletion in the analysis script does not, by itself, reconcile the
different VAP roster count. No missing participant or visit is reconstructed.
[S1, S4]

The archive supplies 187 FASTQ file sizes and provider checksums, totaling
438,251,560,744 compressed bytes, about 408.2 GiB. None was downloaded. A future
analysis could establish a new measurement pipeline from these public raw reads,
but that would need its own prospective computational specification and QC
receipt. Availability of the raw archive does not establish that the deposited
processed workbook is a particular export from that pipeline. [S3]

## What remains unresolved

The complete public code family was inspected as text. It shows the expected
counts, expression filtering, TMM and voom stages, but does not bind the GEO
workbook to one exact saved object, full gene mapping, library-size vector or
voom-weight matrix. Alternate scripts change chromosome inclusion, sex-related
model terms or the participant subset. The downstream code uses the expression
matrix from the voom object; that alone does not establish which object generated
the deposited workbook. No downloaded script was executed. [S4]

The received source-panel check remains relevant: selected supplement panels
are not a complete exact match to GEO. Of 111 gene/group/time families, 11 are
exact and 63 match a six-decimal diagnostic; five have different cell counts.
This increment does not replace that result with an assumed scale. Read counts
now have an explicit assay link, while the 201 RIN and 201 RNA-concentration
entries still have no verified assay correspondence. [S2; received qualification]

The previously established 8-hour and 24-hour contrasts remain aliased with
author-prefix batches. Day7 is algebraically estimable. Its biological
interpretation still needs a defensible measurement and QC contract, and a new
prospective analysis freeze. The protocol distinguishes a finite-file summary
in explicitly uninterpreted source units from that biological analysis.

## Fresh novelty evidence

Actual Europe PMC and PubMed searches, response hashes, returned identifiers and
screening limits are recorded in [searches.json](searches.json). The exact
accession search finds the original paper and its same-study preprint; this is
not evidence of a second cohort. The broader search also finds a November 2026
medRxiv preprint with nine wasp-allergic participants sampled before treatment,
at Day7 and at six months, plus five controls. It studies venom-specific T cells
using single-cell sequencing. Its primary page makes data available on request;
no contact or data admission occurred. This is a close competing design for
claims about Day7 T-cell response, not a received replication resource. [S5]

The 2024 whole-blood study of 19 treated participants and nine controls uses
different tissue and treatment phases. The 2018 whole-blood microRNA study
examines a 12-month interval. These related studies constrain novelty but do
not validate this deposited Th2 matrix or supply its missing export history.
The current increment belongs in a provenance and reproducibility bundle;
it does not support a claim of a newly discovered immune mechanism. [S6, S7]

## Replay and controls

With the original files from the source register present outside Git:

```sh
T06_PACKAGE=research/qualification/venomics-evidence-resolution-2026-12-12
python "$T06_PACKAGE/t06/qualify.py" --self-test
python "$T06_PACKAGE/t06/qualify.py" \
  --repo-root . \
  --source-root "$T06_SOURCE_ROOT" \
  --output "$T06_REPLAY_OUTPUT"
```

The source-only qualifier pins all 30 required source objects and the received
helpers. Its controls accept the explicit synthetic join and reject duplicate
experiments, changed experiment sets, disagreeing BioSample or GSM keys, zero
read depth and a changed nonintegral archive mean. The real replay yields only
aggregate/source metadata. It never exports a person-by-assay table, runs an
author script, reads Hyper extract rows, computes response effects, or changes
an earlier receipt.

## Primary sources

- **S1:** [GEO GSE240503][geo], with the exact full GSM metadata and processed
  workbook pinned in the source register.
- **S2:** [Published study and source supplements][paper], including
  Supplementary Figure 6 Source Data and the reporting summary; exact PMC
  originals remain outside Git.
- **S3:** [ENA study PRJNA1003930][ena]; the exact TSV report and representative
  XML URLs are in the source register.
- **S4:** [Zenodo code][zenodo] and the linked [public GitLab repository][gitlab].
  All code was inspected as inert text.
- **S5:** [2026 single-cell VIT preprint][preprint]. The official API and indexed
  primary page were read; the source-XML request returned HTTP 403, which is an
  access outcome, not evidence that the article is absent.
- **S6:** [2024 whole-blood transcriptomic study][wholeblood].
- **S7:** [2018 whole-blood microRNA study][microrna].

[geo]: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE240503
[paper]: https://doi.org/10.1038/s41467-024-54684-2
[ena]: https://www.ebi.ac.uk/ena/browser/view/PRJNA1003930
[zenodo]: https://doi.org/10.5281/zenodo.13926742
[gitlab]: https://gitlab.com/uniluxembourg/lcsb/biomedical-data-science/bds/systact
[preprint]: https://www.medrxiv.org/content/10.64898/2026.11.19.26368471v1
[wholeblood]: https://doi.org/10.3390/ijms25063499
[microrna]: https://doi.org/10.18176/jiaci.0303
