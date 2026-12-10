# T02 — selected-cohort-first replication and reference reuse

5 December 2026. Owner direction: stop rebuilding established platform
harmonisation, undertake the smallest informative version discrepancy
check, use established native packages, and prioritise the Kabuki
replication. This is an evidence-based routing and pre-N1 decision,
not cohort admission, a new statistical method or a frozen N1.

## Historical platform census: bounded technical receipt

[PR #98](https://github.com/edithatogo/rare-venomics/pull/98) received at
`0e68d158af1f8fc424fb774d7990ac2cbbdedeea`, exact tested tree
`e917c676ad76563e9c460c9417f9e39efe994e1a`.
See the [three-run source receipt](t01-hosted-reference-census-2026-12-05.md).
Treat the census as supplementary provenance, not a scientific
endpoint or separate paper.

[Pidsley et al., Genome Biology 2016](https://doi.org/10.1186/s13059-016-1066-1)
used manufacturer HM450 v1.2 and EPIC v1.0 B2, and reported 450161 shared
CpGs, 32260 HM450-only and 863904 total EPIC CpGs. The current exact
pinned InfiniumAnnotation tables declare HM450 v1.2 and EPIC v1 B5.
Reconcile the counts, not the published rounded percentages:

1. Canonical CpG inventory: HM450 total

   Published B2 comparison: 482421

   Actual B5 census: 482421

   B5 minus B2: 0

2. Canonical CpG inventory: EPIC total

   Published B2 comparison: 863904

   Actual B5 census: 862927

   B5 minus B2: -977

3. Canonical CpG inventory: Shared

   Published B2 comparison: 450161

   Actual B5 census: 449521

   B5 minus B2: -640

4. Canonical CpG inventory: HM450 only

   Published B2 comparison: 32260

   Actual B5 census: 32900

   B5 minus B2: +640

5. Canonical CpG inventory: EPIC only

   Published B2 comparison: 413743

   Actual B5 census: 413406

   B5 minus B2: -337

HM450 and B2 EPIC-only totals are derived by addition/subtraction
from the published counts. The [Illumina B5 release notes dated 13
March
2020](https://emea.illumina.com/content/dam/illumina-support/documents/downloads/productfiles/methylationepic/infinium-methylationepic-v1-0-b5-customer-release-notes.pdf)
document B3's removal of 977 loci following manufacturing changes,
B4's formatting correction and B5's added 998-probe variability flag
and hg38 coordinates. The extracted official PDF text was accessible;
page screenshot retrieval failed. The arithmetic is exactly
consistent with 640 formerly shared and 337 formerly EPIC-only sites
being removed. That is a strong aggregate explanation, not an
independent exact-ID reconciliation of the manufacturer's removed
list; no historical manifest files were acquired. Reopen only if a
selected feature or manufacturing-era flag needs individual
resolution. Do not replace the accepted native HM450 denominator
408966 with 449521 or 438061, or assume coordinate agreement is
measurement equivalence.

## Selected method: reuse before extension

- [Fortin et al. 2017](https://doi.org/10.1093/bioinformatics/btw691)
  established virtual-array harmonisation in minfi. The existing
  native SeSAMe route stays the first candidate. Inspected pinned
  [SeSAMe 1.28.1 release
  source](https://github.com/bioc/sesame/blob/3fa12279a56279c9edf3a82fa9b646fb0e3abaef/DESCRIPTION)
  and [mLiftOver/convertProbeID
  implementation](https://github.com/bioc/sesame/blob/3fa12279a56279c9edf3a82fa9b646fb0e3abaef/R/mLiftOver.R):
  use explicit source and target platforms, measured sites only,
  no imputation, and independently check exact mapping identities,
  no duplicates and common measured feature conservation. Numerical
  mLiftOver creates target entries, including absent sites, so do
  not treat its full output length as a measured common denominator.
  Keep unavailable/masked entries out of the primary complete-case
  family. No joint training/test normalization or new mapping engine.
- Existing [sesameData 1.28.0 manifest
  accessor](https://github.com/bioc/sesameData/blob/851657bc328e6c640fde671b4f7446586ef882c5/R/sesameData_getManifestGRanges.R)
  and [SeSAMe recommended
  masks](https://github.com/bioc/sesame/blob/3fa12279a56279c9edf3a82fa9b646fb0e3abaef/R/mask.R)
  provide the native EPIC reference route when the selected EPIC
  consumer is ready. Qualify actual versioned native asset bytes,
  mask names and memberships, exact observed axes, distinct
  exclusions and manufacturing-era considerations. Do not require
  every EPIC object before an HM450-only contrast. No new transcript
  mapping engine: use an established pinned annotation resource only
  when the actual hypothesis requires transcripts. The already
  qualified CpG-ID-to-Entrez relationship is separate from hg38
  coordinate mapping. Preserve full-family limma moderation and BH,
  bias-aware selected enrichment and the native receiver's limitations.
  These source inspections are not new R execution receipts.

## Same-platform-first candidate order

Series-level GEO metadata rechecked 5 December, no subject-level
data or methylation values downloaded. Counts are source-reported
design/assay counts, not admitted independent participants.

1. Source:
   [GSE97362](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362)

   Platform and source scope: GPL13534 HM450; 235 series records; prior
   source-qualified proposed discovery 11+11

   Decision and unresolved gate: Preserve existing selected design and held
   source-age/control/independence issues. First E2 only after actual QC and all
   admission.

2. Source:
   [GSE116300](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300)

   Platform and source scope: GPL13534 HM450; 44 deposited records; series
   design describes 48 including four synthetic methylation standards, six
   parental controls and nine age-matched controls

   Decision and unresolved gate: Prioritise qualification as same-platform
   biological E3 candidate. Exclude standards, parental controls and unsupported
   diagnoses from the primary unrelated case/native-control contrast unless a
   distinct prespecified design admits them. Do not infer the selected subject
   set or independence from counts.

3. Source:
   [GSE218186](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE218186)

   Platform and source scope: GPL21145 EPIC v1; 62 records; published testing
   cohort 7 affected, 55 controls

   Decision and unresolved gate: Conditional cross-platform E3, not a mandatory
   prerequisite of HM450 E2 or same-platform E3. Require separately established
   biological independence, source/platform/manifest/mask/measurement, own
   controls, actual covariate/QC eligibility and prespecified transfer
   evaluation.

The source paper [Sobreira et al.
2017](https://doi.org/10.1038/s41431-017-0023-0)
reports a minfi HM450 workflow, 36 samples in its 27-case/nine-control
array comparison, synthetic standards, intensity checks, and exclusion
of probes with detection p-values above 0.01 in any sample. Its case
definition is broader than molecularly established KMT2D disease.
Retain the existing nine-case source-description bridge as limited
evidence; exact source/assay and independence decisions are still
required. A 44/48 reconciliation is a plausible counting
explanation, not a verified inventory of the four missing records.
The [previous age receipt](t01-discovery-age-reconciliation-2026-11-29.json)
has 11/11 source case-label joins but only 2/11 current and 10/11
historical numerical collection-age matches, with control-age
semantics unresolved. No age replacement or inferred participant
matching in this batch. Prior same-centre control evidence and
reported Danish reuse do not clear biological overlap.

## Prospective QC and prior-art decision (not N1)

The selected native fixture passed the corrected technical
negative-control route but retained only 366397/408966
(89.59%) of the fixed eligible denominator. The candidate 95% rule
therefore still rejects it. The Sobreira paper's minfi probe-level
rule and [established Bioconductor minfi
workflow](https://bioconductor.posit.co/packages/3.20/workflows/vignettes/methylationArrayAnalysis/inst/doc/methylationArrayAnalysis.html)
do not validate an identical sample-level threshold for native
pOOBAH, beads, masks and finite M values. Do not tune the threshold
against the failed fixture or clinical effects. Before actual cohort
QC, specify and justify the separate assay-level and probe-level
rules using the selected method, intended blood samples, independent
technical evidence and pre-outcome decision. If minfi is selected
instead, record a new prospective method decision and qualify its
actual ingestion, QC and output rather than mix detection semantics
or relax existing controls. Native R/limma is a valid fallback;
no Rust replacement, classifier or new foundation model is a
condition of the first replication.

[Hildonen et al. 2023](https://doi.org/10.1111/cge.14304) already
trained a classifier using 19 affected/57 controls from GSE97362,
tested seven affected/55 controls on EPIC, and used existing
153-CpG signature features with merged normalization.
[Wang et al. 2026](https://doi.org/10.1016/j.ajhg.2026.04.010)
already reports a substantially larger next-generation signature
study (110 individuals with KMT2D variants, 854 controls;
97% sensitivity and 100% specificity in validation cohorts).
Consequently generic cross-platform signature classification and
novel harmonisation are not sufficient publication contributions.
Keep P1's existing target: fixed within-study adjusted effects
with uncertainty, independent transfer of frozen regional/pathway
definitions, coverage and reproducibility-failure boundaries.
If only known findings replicate, retain a reproducibility benchmark
or combine into a genuinely distinct later study. Optional
foundation-model and paired technical arms must demonstrate an
increment beyond those baselines; no separate paper promised.

Executed bounded web queries on 5 December: Pidsley B2/shared
probes; Fortin minfi combineArrays; SeSAMe mLiftOver; GSE97362,
GSE116300 and GSE218186 platform/replication; Illumina B2/B5 977
removed markers; Hildonen and Wang KMT2D validation; Sobreira
methylation QC and minfi sample QC. Inspected the named primary
sources and versioned package source. This is a targeted pre-N1
review, not a systematic search or proof that no newer studies
exist. Refresh the full analysis-specific searches and journal
decision immediately before N1. Preserve Molecular Syndromology
and European Journal of Medical Genetics as conditional targets.
No scientific estimation, cohort processing or individual-level
source data acquired in this review.

## Next actionable receiving sequence

1. Receive the published evidence and completed #98 workload
   receipts; no additional platform census infrastructure.
2. T01: resolve the already documented source collection-age,
   control provenance, case/assay mapping and dependence/overlap
   issues for the selected HM450 arms. The written institutional
   determination packet remains draft/not submitted. No new
   third-party communication or inferred approval.
3. T07: qualify the exact existing native HM450 production
   ingestion/output and justified QC policy with eligible
   technical inputs, full named axes, masks and resource receipts;
   do not repeat accepted independent numerical reference work.
   Use free hosted for eligible inputs, approved fallback only
   where privacy/resources/access require it.
4. T01/T07: receive actual cohort QC, supported post-QC design,
   admission and freeze N1. If GSE116300 fails, retain the hold or
   select and qualify EPIC separately without selecting on
   replication effects. If neither qualifies, report a benchmark,
   not an independent replication.
5. T02: E2 then independently admitted E3 with frozen features,
   own study controls, complete effects/uncertainty, nulls and
   N2 review. No actual inference until these gates pass.

The global held/excluded counts (257/84/zero admitted) and
selected 22 held/zero admitted are unchanged. No new dependencies,
workflow, statistical implementation, scientific milestone status,
graph edge, model run or patient-data transfer is introduced.
T06 stays deferred. General hosted-first policy applies.
