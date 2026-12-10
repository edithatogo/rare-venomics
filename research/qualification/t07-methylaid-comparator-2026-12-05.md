# T07 — independent HM450 sample QC comparator (technical execution received)

5 December 2026. Base `f2c91d3fee7a6f4227f5ae883bf2e19f4927b7a3`. Following the
owner's
direction to resolve the actual remaining scientific gates,
assess an established independent QC method rather than invent
new assay limits or tune the failed fixture. No patient/cohort
data or new clinical analysis. See [QC and admission
handoff](t02-qc-admission-handoff-2026-12-05.md).

## Evidence and method

[van Iterson et al. 2014](https://doi.org/10.1093/bioinformatics/btu566)
developed MethylAid for HM450 sample-level QC using sample-dependent
and sample-independent assay controls. Its
[reference-data
package](https://bioconductor.org/packages/3.22/data/experiment/html/MethylAidData.html)
provides summarised QC backgrounds from 2800 HM450 and 2620 EPIC arrays.
The reference package is metadata-reviewed only; no participant
summaries downloaded or processed. [Illumina's control
guidance](https://support-docs.illumina.com/ARR/Inf_HTS_Methylation/Content/ARR/Methylation/SampleDependentControlsIntro_fINF_mMeth.htm)
supports separate control assessment. It does not validate a universal
pOOBAH or combined M-value fraction threshold.

Inspect exact [MethylAid Bioconductor 3.22
source](https://github.com/bioc/MethylAid/tree/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2):
version 1.44.0, GPL >=2. Existing pinned minfi 1.56.0 and
450k manifest 0.4.0; use the existing digest-pinned Bioconductor
3.22 container and capture actual installed/session versions.
Source review: [visualization
defaults](https://github.com/bioc/MethylAid/blob/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/R/visualization.R),
[summarization](https://github.com/bioc/MethylAid/blob/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/R/summarization.R),
[detection
estimator](https://github.com/bioc/MethylAid/blob/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/R/util.R),
[flag
boundaries](https://github.com/bioc/MethylAid/blob/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/R/filterControlPlots.R)
and [native background-coordinate
method](https://github.com/bioc/MethylAid/blob/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/R/summarizedData.R).

1. Diagnostic: MU

   Default threshold: 10.50

   Exact metric interpretation: Mean log2 of median methylated and unmethylated
   raw intensities

2. Diagnostic: OP

   Default threshold: 11.75

   Exact metric interpretation: Rotated log2 channel means for selected
   non-polymorphic controls

3. Diagnostic: BS

   Default threshold: 12.75

   Exact metric interpretation: Rotated log2 channel means of designated
   converted controls I-C1–C6

4. Diagnostic: HC

   Default threshold: 13.25

   Exact metric interpretation: Mean log2 green intensity of high/low
   hybridisation controls

5. Diagnostic: DP

   Default threshold: 0.95

   Exact metric interpretation: Fraction of all loci with native
   negative-control detection P <0.01; missing does not count as pass

Native routines flag values <= their corresponding thresholds, including
exact equality. This is MethylAid's detection estimator (a modified
minfi negative-control normal model using median/MAD), not pOOBAH,
and the denominator is not our 408966 fixed masked autosomal sites.
Do not apply these numeric limits to unrelated SeSAMe summary
fields or interpret a pass as scientific admission. The prospective
combined >=95% usable-M criterion remains historically rejected,
unvalidated and unchanged; no new cutoff selected after seeing outcomes.

## Small executable qualification

[Existing native fixture contract](../contracts/sesame-hm450-raw-q-v1.json)
authorises the already used unrelated HM450 technical pair only.
The new [native test](../../scripts/tests/test_native_methylaid_qc.R)
uses the pinned MethylAid native summary/background-coordinate routines
without starting Shiny, and compares the actual five scalar diagnostics
against the fixed HM450 source defaults. The upstream singleton control
subsetting can discard column names; only a missing single-column
name may be restored after verifying exact control-address and sample
axes. Do not alter source intensities, detection estimates or native
control definitions. Verify expected required control categories,
finite domains and the exact threshold comparison with synthetic
boundary and misuse cases. No new raw parser, general normalization
framework or production dependency. MethylAidData, disease datasets,
and other human samples are not retrieved.

The [dedicated workflow](../../.github/workflows/native-methylaid-qc.yml)
reuses the exact existing two technical IDAT pins, reads only that
allowlisted pair, verifies byte lengths/hashes and runs on free Ubuntu.
Only aggregate diagnostics, fixture pins, version/session, source and
container receipt are retained. No original IDATs, participant rows,
QC arrays or plot files uploaded. Triggers only the comparator's
test/workflow changes; ordinary CI and accepted native scale jobs
unchanged. No installation into production environment.

Exact candidate Git blobs: test `eceb5941cdc3904b199efe0239daaaea5086d1f2`,
workflow `a505866d2e12383a718d84e58dcb7dbd55aaa015`. R and Docker unavailable in
this
development container; no local R parse/execution or hosted pass
claimed at preparation. Native package single-sample behaviour,
required control schema, actual installation, five metrics, flags
and resource availability must be observed on the hosted run.
Preserve any failed run and diagnose actual defects. Require full
current-base strict/native-hook/privacy/dependency/provider/review
plus actual comparator and receiving-main results before closure.
This is a comparator test, not a validated clinical sample policy.
No scientific milestone, N1 or actual cohort admission changed.

## 8 December — receive previously completed execution

The preparation-time pending status above is superseded by actual
[PR #107](https://github.com/edithatogo/rare-venomics/pull/107) results.
Candidate
`901bb6161dcf14b05554d731f60c67740cf4ae14` passed
[native
47521590742](https://github.com/edithatogo/rare-venomics/actions/runs/47521590742)
and [Strict CI
47521590712](https://github.com/edithatogo/rare-venomics/actions/runs/47521590712).
Receiving main `c6ec7e1fdc84516726e743ab4bcd0c428a3bedd0` passed
[native
47523134598](https://github.com/edithatogo/rare-venomics/actions/runs/47523134598)
and [Strict CI
47523134590](https://github.com/edithatogo/rare-venomics/actions/runs/47523134590).
Receiving job `145683651760` records successful exact technical-pair reception,
native comparator execution and aggregate diagnostic preservation. The current
test is byte-identical (Git blob `eceb5941cdc3904b199efe0239daaaea5086d1f2`);
only the workflow harden-runner pin subsequently advanced. This is receipt of
already executed work, not a fresh comparator run.

The bounded technical comparator is received. The failed 95% combined criterion,
prospective scientific sample-policy selection, actual cohort QC, institutional
decision and unfrozen N1 remain unchanged. No human cohort is admitted.
