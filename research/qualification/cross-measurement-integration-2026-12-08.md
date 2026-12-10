# Maximalist Bronze and cross-measurement plan — 8 December 2026

Maximize eligible original source preservation, not software complexity.
[Acquisition queue](bronze-methylation-acquisition-2026-12-08.json) lists 20
additional source series (six directly reviewed new GEO records and fourteen
existing catalogue comparators). Three original Kabuki archives already
preserved. GSE199836 GEO lists 49 assays, 3.5 GB COV archive and separate
significant-only summaries; SRA reads linked separately. GSE27097 study reports
398 boys but GEO lists 494 assays. Five developmental sources have public series
listings. Existing rights registry and historical 29-accession metadata snapshot
remain intact. E-MTAB-7069, EpiDelta and other restricted/source-specific leads
remain visible. Never treat listing as actual download, sharing permission or
admission.

## Shared medallion contract

1. Layer: Bronze

   Array: Original IDATs, manifest, source provided matrices and notices

   Bisulphite / enzymatic: Original coverage/count files, source
   reference/capture design; eligible FASTQ when needed

   Direct long-read: Eligible modBAM/bedMethyl, basecaller and modification
   model/thresholds; no raw genome redistribution by default

2. Layer: Silver

   Array: Named assay/probe, methylated/unmethylated signals, beta/M, detection,
   masks and QC

   Bisulphite / enzymatic: Named assay/CpG, methylated/unmethylated qualified
   reads, coverage, conversion/mapping/duplicates and validity

   Direct long-read: Named assay/CpG, modification class, probabilities/counts,
   valid/no-call coverage, threshold

3. Layer: Gold

   Array: Within-study adjusted effects and uncertainty, frozen common region
   estimates

   Bisulphite / enzymatic: Biological-unit count-aware inference and compatible
   measured effects

   Direct long-read: Verified paired measurement bias/agreement or independent
   cohort effects

Source snapshot -> study -> documented participant -> specimen/time/tissue ->
assay -> original feature -> normalized measured CpG or frozen region. Unknown
links remain null; no identity inference from signals. Keep source genome
build/version, coordinate convention (BED 0-based versus coverage 1-based),
strand/dyad, unique mapping, platform probe multiplicity and modification
chemistry. Conventional bisulphite and many array assays do not distinguish 5mC
from 5hmC. Direct chemistry may; compare only compatible measured modification
classes. Record no measurement, failed QC, low coverage, mapping ambiguity and
observed zero separately. No imputing unmeasured probes or arbitrary liftover.

Array M = log2(beta/(1-beta)) for finite interior beta. Sequencing k methylated
of n qualified reads: retain k,n, not only k/n. Fit a justified count-aware
(e.g. beta-binomial) model with biological-unit overdispersion and logit(pi)=Xb,
not treating reads as people. No universal pseudocount converting sequence
zero/one to finite M. For cross-study transfer estimate within-study effects on
compatible prespecified beta-scale or other explicitly defined scale with
covariate distribution and uncertainty; M coefficients not percentage
methylation. No blind pooling or ComBat over confounded disease/platform/study.
For independent recruited cohorts, assess direction, magnitude and uncertainty,
coverage attrition and selection on frozen common measured loci and regions.
Meta-analysis only if comparable estimands and independence. Two cohorts cannot
identify causal heterogeneity drivers. For verified paired specimens assess
measurement bias and limits of agreement, group technical replicates; unpaired
comparisons conflate platform/recruitment. Region score on fixed common measured
members, at least three distinct anchors, fixed weights; no replacement by
replication-only features. Healthy age reference fitted independently, verified
collection-time semantics and common support, no extrapolation or individual
progression from cross-sectional data.

```mermaid
flowchart TD
 A[Original source bytes and notices] --> B[Array signal and QC]
 A --> C[Bisulphite counts]
 A --> D[Long-read modification calls]
 B --> E[Named assay and measured CpG identity]
 C --> E
 D --> E
 E --> F[Source-specific QC and scientific admission]
 F --> G[Study-specific effect estimates and uncertainty]
 G --> H[Frozen common feature and region transfer]
 H --> I[Adversarial review and qualified claim]
```

Primary two HM450 cohorts remain critical; conditional age, other disorders,
signature, network and platform questions require their own scientific
contracts. [Non-R-first decision](non-r-methylation-backends-2026-12-08.md).

## Execution and postmerge failure

Prefer GitHub-hosted Actions for eligible public
metadata/source/reference/technical work; no Desktop Commander requirement. Use
an official isolated self-hosted GitHub runner only when workload-specific
governance/access/resources require. Current-use determination received; no new
blanket ethics request. Actual human-level analytical processing on public
hosted runners only where applicable handling conditions allow, no private
cohort ledger in public logs/artifacts.

PR156 receiving-main Strict CI 48023364371 passed. Subsequent publication
48024042955 failed: artifact 16150658193 (62,398 bytes, SHA256
105d8efdd61d3f9cd1ad7e3fcb7de50b26642ac9bb208851695075fd9c1b5ac4, 23 unique
CRC-valid members rechecked) records 16/16 input release publication/inventory
verified, CatalogueAudit arrival succeeded, T07 arrival and output publication
failed HfHubHTTPError. HTTP status not retained; cause is unconfirmed, not
necessarily rate limiting. Preserve failure; reduce redundant metadata calls
only after verified immutable manifest and preserve exact downloaded
bytes/size/hash. Do not claim repair before actual receiving run.

## 9 December — five-stage implementation architecture

The [assay-aware system](../methylation-system-architecture.md) expands this
plan through raw inputs, extraction/alignment, QC, modelling and interpretation.
SeSAMe.rs is the CPU array engine; Bismark/Modkit and eligible source
counts/calls remain specialist routes. Legacy arrays need assay-specific
semantics. A separately necessary Dorado/PacBio caller remains external, not a
GPU dependency of array QCDPB. Preserve native counts and class/no-call/deletion
categories, common measured loci, compatible chemistry and independent
within-study effects; no universal beta matrix or automatic
smoothing/imputation. [Workspace design](../contracts/sesame-rs-workspace.md)
reconciles faer borrowed views, meth-* feature boundaries and shared medallion.
No new source, runtime, admission, dependency or automatic consumer added.
