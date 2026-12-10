# Experiments and publication bundles

**Revised 22 November 2026. No statistical disease experiments executed.** A
targeted literature/API baseline has been completed and is recorded in
[literature/](literature/README.md); see the [paired-array and prior-use
review](platform-comparison-review.md). Use the existing T01–T07 tracks; these
experiment identifiers describe scientific work within them, not new projects.
The [analysis scores](analyses.md), [journal routing](journals.md) and [N0–N3
review protocol](novelty-priority-protocol.md) apply.

## Default recommendation

Start with **one clinically focused study of the reproducibility and limits of
biological interpretation in Kabuki blood methylation data**. Combine cohort
qualification, differential effects and pathway/region transfer in one coherent
paper, with any necessary platform/backend qualification in its supporting
material. Published Kabuki network analyses already reuse relevant cohorts, so
the central claim must be an independently useful transfer result or a
clinically interpretable limit. A separate paper is not owed to each capability.

Use source-established independently obtained molecular diagnoses for E0; do not
reclassify variants or undertake a genotype–phenotype study. Prioritise the
native GSE97362 11+11 reference comparison and the shortest qualified method,
then conditional independent replication. See [24 November aggregate
source/design receipt](qualification/t01-first-science-2026-11-24.md). This
first study is a decision point: publish only if it establishes a worthwhile new
or independently valuable conclusion. If it is merely a repeat of known
findings, retain the qualified reference workflow and benchmark artefacts and
move on. A distinct cross-disease comparison can be added to the same paper if
it sharpens the same clinical question.

The more ambitious later opportunity is **calibrated transfer of molecular
effects across rare diseases**, possibly strengthened by independently
informative expression data. It requires enough qualified disease/study
contrasts and real held-out validation. Neither adding ontology labels nor
drawing a multilayer graph establishes a novel biological result.

## Concrete experiment sequence

1. ID / track: **E0 — T01**

   Question and proposed data: Are comparisons possible? Begin GSE97362,
   GSE116300 and GSE218186; then GSE74432/GSE191276 and qualified additional
   diseases

   Analysis and output: Resolve participant–specimen–assay identities, molecular
   diagnosis, native controls, age/sex/tissue, platform, batch, cell covariates,
   reuse, files/checksums and rights. Produce an eligibility and exclusion table

   Decision gate: Count people separately from arrays, pooled DNA and synthetic
   samples. Hold unresolvable diagnosis, dependence or complete case/batch
   confounding. No raw download is implied by this plan

2. ID / track: **E1 — optional T07/T02**

   Question and proposed data: Does the selected processing route preserve the
   required measurements across 450K and EPIC? Start with GSE86829/GSE86831,
   SuperSeries GSE86833; consider GSE92577/GSE92579, SuperSeries GSE92580, only
   for a justified tumour/FFPE stress test

   Analysis and output: Freeze a small matched subset and exact
   preprocessing/export comparison. Measure bias, absolute beta differences,
   locus/region agreement and uncertainty; compare same-platform repeats if
   available

   Decision gate: Supporting qualification. Cheung et al. already reanalysed
   GSE86833 and GSE92580 together. Do not count repeated specimens as new
   people, add an experiment without a remaining question, or treat these
   samples as rare-disease controls

3. ID / track: **E2 — T02**

   Question and proposed data: What is the disease-minus-control effect within
   each Kabuki study? 450K GSE97362/GSE116300; EPIC GSE218186

   Analysis and output: Qualified raw processing/QC, estimable within-study
   covariates, consistent masks/builds and labelled beta/M matrices. Estimate
   CpG and prespecified regional effects with uncertainty. Compare Rust and
   reference implementations on the same fixed processed input

   Decision gate: Keep reference method usable if a candidate backend fails.
   Mixed historical diagnosis subsets and seven EPIC cases limit inference.
   Separate preprocessing-method changes from differential-backend changes

4. ID / track: **E3 — T02**

   Question and proposed data: Which discovery findings transfer to an
   independent cohort? Same admitted Kabuki cohorts

   Analysis and output: Select the discovery cohort/development set in advance,
   reserve EPIC replication, freeze regions/pathways, signs and primary metrics
   before inspecting test effects. Test against the held-out cohort's own
   controls. Report effect direction/magnitude, interval uncertainty, actual
   gene/region drivers and bias-aware enrichment

   Decision gate: Useful reproducibility or failure-boundary finding required
   for P1. Nonsignificance in a small cohort is not absence. EPIC-only features
   remain exploratory without an independent EPIC test

5. ID / track: **E4 — T03**

   Question and proposed data: Which prespecified Kabuki-derived blood
   methylation effects are shared, divergent or unresolved in molecularly
   defined Sotos/Weaver? Candidate GSE74432; GSE191276 for limited Sotos
   corroboration

   Analysis and output: Freeze signed common-probe region effects and
   equivalence/difference margins at N1; compare independent within-study
   effects and a direct same-study Sotos–Weaver contrast with shared-control
   covariance. Test clinically useful effect portability beyond published
   signatures, DMRs and context-matched nulls

   Decision gate: No generic region/pathway novelty, no independent Weaver
   validation identified in these sources. Hold unsupported claims; add other
   diseases only for a distinct admitted contrast. See [T03
   design](../conductor/tracks/t03-comparison/spec.md)

6. ID / track: **E5 — T04**

   Question and proposed data: Does sharing information improve held-out
   effects? Use admitted disease effect/SE tables from E2/E4

   Analysis and output: Compare independent models, full pooling and simple
   partial pooling before a network prior. Train-only feature selection,
   normalization parameters and modules. Whole-study and whole-disease holdouts;
   evaluate predictive loss, uncertainty coverage, negative transfer and
   abstention; test ontology ablations

   Decision gate: An unseen disease prediction may use only predictors available
   without its masked molecular outcomes. Otherwise describe the task as
   denoising or within-disease prediction. If simple models match, retain them

7. ID / track: **E6 — T05**

   Question and proposed data: Does expression add independent information?
   Sotos GSE191276 + GSE191274; ADNP GSE152427 + GSE152421 after
   eligibility/pairing checks. Later Kabuki neural-model RNA/ChIP lead
   GSE289159/GSE289158, with source-specific verification limits below

   Analysis and output: Verified paired participants: methylation-only,
   expression-only and combined models with participant/family holdouts.
   Unpaired cohorts: disease-level directional confirmation, not patient
   correlation. Neural-model overlays are cross-tissue/cross-assay
   interpretation. Preserve mapping and missing-view assumptions

   Decision gate: Tiny paired sets do not support unconstrained network
   learning. Existing Sotos/ADNP/Kabuki integrations must be exceeded by a
   distinct question, replication or predictive result. Do not make this
   extension a prerequisite for P1

8. ID / track: **E7 — later T05/T06**

   Question and proposed data: Can one molecular prediction be falsified?
   Assay/model chosen from E3–E6

   Analysis and output: Specify perturbation direction, relevant cell model,
   controls, blinded analysis, outcome and adequate replication before the
   experiment. An independent public perturbation dataset may supply supportive
   evidence where truly independent

   Decision gate: New experimental scope and applicable governance required.
   Association does not identify causal direction, drug benefit or reaction
   rates. Toxin work remains separately gated

**Order:** E0 → E2 → E3. E1 is an optional supporting experiment. E4 follows
only if its contrast remains worthwhile; E5 and E6 are ordered by data readiness
and scientific value. E7 is not a prerequisite for a modest clinically useful
replication paper.

At every step, N0 selects the claim, N1 refreshes the evidence and freezes
analysis/evaluation before execution, N2 checks intervening publications after
results, and N3 refreshes before submission/transfer. The [dated
baseline](literature/README.md) is a completed targeted API/source review, not a
completed systematic review or an executed N1 scientific protocol. An enabled
weekly literature watch is scheduled for approximately Monday 08:00
Australia/Brisbane, first run 23 November 2026. It supplements these
per-analysis gates; future searches and conclusions are not claimed to have
occurred.

## Integrating raw 450K and EPIC arrays

### Same person, same specimen, or different people?

1. Situation: Same DNA/specimen on both platforms

   Correct use: Paired technical comparison; quantify bias and unreliable
   loci/regions; choose one biological observation or model repeated assays
   explicitly

   What it cannot establish: Two independent patients or biological replication

2. Situation: Same person, different collection time/tissue

   Correct use: Repeated-measures or longitudinal design, with time/tissue
   effects and participant grouping

   What it cannot establish: Pure technical equivalence; independent train/test
   observations

3. Situation: Different patients with cases and native controls in each
   cohort/platform

   Correct use: Estimate disease effects separately, then compare or
   meta-analyse common-feature effects with uncertainty and heterogeneity

   What it cannot establish: A uniquely isolated platform effect, because
   laboratory, recruitment and other study factors also differ

4. Situation: Disease only on one platform and controls only on another

   Correct use: Seek a genuinely informative design/reference; otherwise hold or
   restrict the claim

   What it cannot establish: Batch correction cannot identify an absent
   disease-versus-platform contrast

Normalize raw intensities using a specified, qualified method and matched
annotation/mask versions. A single-sample method such as minfi ssNoob or the
qualified SeSAMe workflow is a sensible candidate for incremental intake. It
does not make every platform artefact disappear. Minfi supports common-probe
virtual arrays, but its original EPIC integration evaluation was small and
described as preliminary: [Fortin et al.
2017](https://doi.org/10.1093/bioinformatics/btw691), [minfi
guide](https://bioconductor.org/packages/release/bioc/vignettes/minfi/inst/doc/minfi.html).

For the main cross-platform comparison, intersect **valid, consistently
identified probes after QC**, using the same genome build and annotation
semantics. A nominal shared CpG ID does not prove identical assay behavior.
Retain platform-specific features for separately labelled within-platform
analyses. Do not fill unmeasured 450K sites with zeros or treat an imputed value
as measured. Preserve the CpGs and coverage contributing to each region;
matching a region name alone does not equalize measurement.

Keep empirical-Bayes moderation and FDR families global to their prespecified
contrast, even if data are stored in chunks. A cohort/meta-analysis approach is
usually easier to interpret than pooling all beta values and trying to remove
study effects afterwards. Shared controls induce covariance and cannot be reused
as independent evidence. Residualization, batch estimates, feature selection and
module construction learned from held-out data can invalidate a claimed
prospective transfer test; explicitly distinguish transductive analysis from
new-cohort prediction.

Whole-methylome sample correlation is insufficient: high correlation can coexist
with poor agreement at individual low-variance loci. Include per-feature
bias/absolute differences and region-level agreement with uncertainty; use ICC
only with an appropriate formulation and enough replication. Sources: [Logue et
al. 2017](https://pubmed.ncbi.nlm.nih.gov/28809127/), [Solomon et al.
2018](https://pubmed.ncbi.nlm.nih.gov/30044683/).

### Concrete optional technical subset

The [official RnBeads
vignette](https://www.rnbeads.org/materials/data/tutorial/cross_platform/tutorial.html)
describes GSE86831 EPIC profiles as the same samples represented by GSE86829
450K, including infant blood from archival Guthrie cards. The [GSE86833
record](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE86833) lists a
677.4 MB IDAT archive and the following candidate pairs:

| Label | 450K assay | EPIC assay |
| --- | --- | --- |
| Guthrie T-73 | GSM2309164 | GSM2309180 |
| Guthrie T-75 | GSM2309165 | GSM2309181 |
| Guthrie T-76 | GSM2309166 | GSM2309182 |
| Guthrie T-80 | GSM2309167 | GSM2309183 |
| Guthrie T-82 | GSM2309168 | GSM2309184 |

Before use, inspect each GSM, actual files and original study to confirm pair
identity, raw chemistry, repeats and source rights. These five archived
dried-blood specimens supply a small technical stress test, with storage/tissue
limitations and imprecise locus reliability estimates. They are **not controls
for the rare-disease contrasts**. No archive was downloaded here.

An optional second matrix is
[GSE92580](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92580),
generated by [Kling et al. 2017](https://doi.org/10.1186/s13148-017-0333-7).
Nine fresh-frozen paediatric tumour specimens T01–T09 and three FFPE specimens
T10–T12 were each measured on both platforms, giving twelve cross-platform
specimen pairs; the independent participant count remains to be established. A
further nine FFPE records matched to the fresh-frozen specimens form a separate
preservation comparison. Indexed official GEO records list GSE92577 (450K, 279.9
MB raw) and GSE92579 (EPIC, 509.6 MB raw), with a 789.5 MB SuperSeries archive.
Tumour, preservation and platform contrasts require separate labels and a
participant/specimen map. These sizes are archive listings, not
successful-transfer or memory measurements.

[Cheung et al., online 2019/issue
2020](https://doi.org/10.1080/15592294.2019.1700003) already reused both
GSE92580 and GSE86833 for cross-platform comparison. [Lussier et al.
2024](https://doi.org/10.1186/s13148-024-01761-4) measured 30 children on
450K/EPICv1/EPICv2, but its raw dataset requires Drakenstein approval and is
excluded from the no-application intake path. Its public CACTI annotation is a
separate source to qualify. See the [full paired-cohort
review](platform-comparison-review.md) for other published cohorts and
unverified raw-access statuses.

Useful outputs from E1–E3 are a feature-coverage table, agreement/instability
estimates, a reproducible shared-feature reference, independent disease-effect
transfer results, and clearly labelled EPIC-only hypotheses. More measured sites
do not automatically create more independent evidence or a better disease
classifier.

## Paper decisions and alternatives

1. Bundle: **P1: default clinical bundle**

   Content: E0 + E2 + E3; E1/backend qualification as supporting material

   Required central contribution: Reproducibility and clinically meaningful
   limits of interpretation in Kabuki blood methylation. No new episignature or
   diagnostic-utility claim without appropriate validation

   Initial journal route: Molecular Syndromology; backup European Journal of
   Medical Genetics. BMC Pediatrics if a substantive paediatric clinical
   question drives the paper; AJMG Part A if genotype/phenotype interpretation
   warrants it

2. Bundle: **P1 extended**

   Content: P1 + one focused E4 contrast

   Required central contribution: One coherent comparative clinical question
   with stronger evidence than separate small analyses

   Initial journal route: EJMG or Molecular Syndromology; OJRD if relevance
   extends substantially beyond the initial disease

3. Bundle: **P2: conditional combined transfer study**

   Content: E4 + E5, plus E6 when expression provides independent information

   Required central contribution: Reliable borrowing of information,
   uncertainty/negative-transfer boundaries and independently tested predictions
   beyond existing convergence studies

   Initial journal route: OJRD for a clinically interpretable result; BMC
   Medical Genomics as an alternative. BMC Bioinformatics or Bioinformatics
   Advances when the principal contribution is methodological

4. Bundle: **Focused metabolic/functional study, only if justified**

   Content: Adequate E6/E7 and a real inherited-metabolic or diagnostic question

   Required central contribution: Mechanism or diagnostic interpretation
   supported by appropriate data; not merely an enriched metabolic term

   Initial journal route: JIMD Reports for focused sound work; JIMD for stronger
   evidence likely to influence metabolic practice/research

5. Bundle: **Optional software/methods paper**

   Content: Broad, reusable validation or a genuinely new method from T07/E5

   Required central contribution: Demonstrated research value, independent
   comparisons and maintainable software; more than a port, wrapper or compiler
   feature

   Initial journal route: BMC Bioinformatics or Bioinformatics Advances; JOSS
   only if its actual substantial-software/research-use criteria are met

There is **no target number of papers**. If E4–E6 are too small to support a
distinct contribution, combine them with the initial study where scientifically
coherent or retain them as exploratory supporting work. Do not delay a sound
completed study indefinitely for speculative additions. Do not publish
overlapping primary claims twice.

**Keep as supporting artefacts by default:** metadata catalogue, ontology
crosswalk, Arrow round trip, IDAT backend comparison, Rust-versus-R parity,
library fixes, compiler/GPU benchmarks and failure cases. Such work can be
valuable without a standalone manuscript.

Scores in [analyses.md](analyses.md) rate the study/bundle, not the libraries.
Feasibility depends on participant-level eligibility and independence, not
simply the number of GEO records. Manuscript scope, article type, fees and
current editorial policies are rechecked at N3; no acceptance probability is
inferred from journal impact factor.

## Prior art already narrowing the opportunity

A targeted update reconfirmed the following overlaps; it does not establish that
a proposed precise analysis is the first:

- [Velasco et al. 2021](https://doi.org/10.3390/ijms22073735) already compared
  methylation across chromatin disorders including relevant NSD1/DNMT3A
  mechanisms.
- [Levy et al. 2022](https://doi.org/10.1002/humu.24446) compared functional
  methylation patterns across 65 syndromes.
- [Giuili et al. 2023](https://doi.org/10.1007/s00439-023-02609-2) assessed
  Kabuki/Sotos normalization, classifiers and missing-feature effects.
- [Cuvertino et al., electronic publication 19 December 2024 / 2025
  issue](https://doi.org/10.1093/bib/bbae667) already analysed Kabuki
  higher-order/hypergraph structure, explicitly reusing GSE97362 and GSE116300
  and examining GSE126167/GSE126166 cell-model expression. The EPIC study is
  identified by bibliographic reference in the retrieved body; its GSE218186
  edge remains unresolved in the dated register pending original metadata
  confirmation. The API date of 22 November 2024 is retained as a provider
  discrepancy, not substituted for the publisher date.
- [The Multi-State Epigenetic Pacemaker, PMID
  39549198](https://doi.org/10.1007/s11357-024-01414-7) explicitly lists
  GSE97362 among series used in pooled blood methylation modelling. Which Kabuki
  cases or controls were retained remains unverified; this does not establish
  that Kabuki disease effects were modelled. Reconcile the paper's 17-dataset
  Methods description with its 18 listed accessions using the authors'
  sample/study map.
- [Cheung et al.](https://doi.org/10.1080/15592294.2019.1700003) already jointly
  reused GSE86833 and GSE92580. Together with the earlier and later studies in
  the [platform review](platform-comparison-review.md), this makes generic
  paired-array concordance a supporting qualification task.
- [Cuvertino et al., PLOS Genetics, September
  2025](https://doi.org/10.1371/journal.pgen.1011608) integrated H3K4me1
  ChIP-seq and RNA-seq across Kabuki iPSC, neuronal-progenitor and
  cortical-neuron stages. These are **histone-mark data, not DNA methylation
  arrays**. The article lists GSE289158/GSE289159; the official indexed
  GSE289159 record identifies 23 RNA assay records and a 5.5 MB gene-count file,
  whereas GSE289158's specific file inventory could not be directly verified.
  The principal ChIP comparison uses one affected line and one control line in
  triplicate, limiting donor-level generalisation. This is a later E6
  model-layer lead and substantial prior art, not paired blood multiomics or
  evidence of rescue.
- [Brennan et al. 2022](https://doi.org/10.1093/hmg/ddac026) already integrated
  Sotos/NSD1 methylation and expression.
- [Wheeler et al., online 27 December 2025 / 2026
  volume](https://link.springer.com/article/10.1186/s13072-025-00650-1) studied
  NSD1–DNMT3A enhancer/bivalent-promoter convergence in engineered models and
  patient data. Merely adding DNMT3A does not restore novelty. GSE299394 arrays
  and GSE309381 RNA-seq are later cell-model candidates, subject to direct file,
  design and prior-use qualification. GSE301386 is a verified wild-type H1
  CUT&RUN reference, not mutant-rescue evidence. Public array access in the
  HESJAS study does not make its controlled EGA human sequencing modalities
  open.
- [Wang et al. 2026](https://doi.org/10.1016/j.ajhg.2026.04.010) reported
  expanded Kabuki episignature/variant mapping with 110 KMT2D carriers and 854
  controls. A new small classifier is a weak default.
- [Hansknecht et al.
  2026](https://link.springer.com/article/10.1186/s13148-026-02162-5), with Puri
  as co-senior author, studied NSD1-KO iPSC methylation/RNA/differentiation and
  compared Sotos GSE191276. Blood-to-cell-model comparison is also not an
  untouched idea.

Order-invariant batch fitting, ordinary platform integration and generic pathway
overlap are established approaches. The prospective contribution must be a
particular, falsifiable clinical or methodological claim with an honest
independent test and useful uncertainty. Public cohorts can already have
appeared in the literature; a holdout within this analysis is not evidence that
the data have never previously been analysed. The [study–dataset
map](literature/2026-11-22-study-dataset-edges.json) separates explicit reuse,
unresolved linkage and unknown participant inclusion. Absence from a PubMed
accession search does not establish non-use.

### 23 November 2026 literature-watch interpretation (not a new experiment)

For **E0/T01**, the [dated reuse receipt](literature/2026-11-23-watch.json)
verifies that historical GSE97362 case assays appear in a 2019 cross-study
array-QC analysis and a 2023 epimutacionsData demonstration (three Kabuki
cases). A 2024 published twin-clonality analysis also names **both GSE154566 and
GSE105018** as reused inputs, but this does **not** prove the two accessions
overlap in participants or are independent; retain person/specimen/family
reconciliation before any pooled calibration or holdout claim. These are
verified reuse contexts, not newly generated or independently recruited
rare-disease cases.

For **optional E1/T07**, [Rangani et al. (online 29 October
2026)](https://doi.org/10.1080/15592294.2026.2753261) found locus- and
methylation-level-dependent absolute differences among EPIC, targeted bisulfite
sequencing and pyrosequencing, especially at low methylation. The source is an
engineered-cell BACH2 comparison (33 EPIC specimens from 90 sampled for the
other assays; two loci shared across all three), not a 450K/EPIC rare-disease
cohort. Where E1 is justified, predeclare low-beta/site-context diagnostics and
absolute-error interpretation **within its existing small matched-subset
scope**; do not introduce a new assay, framework, numerical target or
independent cohort from this publication. E2/E3 remain the core clinical
question. Background Kabuki and general episignature reviews in the receipt add
no new dataset edge and do not change paper bundling or provisional journal.

## 24 November 2026 — analytical gap and contribution review (pre-N1)

This dated targeted review is not a systematic novelty search, disease analysis
or N1 freeze. It incorporates the actual aggregate T01 source and rank results
from
[issue
\#15](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7132595416),
and retains the [molecular decision
receipt](qualification/t01-molecular-decision.md) as the source qualification
record. No new participant-level molecular outcomes were downloaded or analysed
for this review.

**Do not equate a new publication, accession, assay or derived result with a new
independent cohort.** New measurements on existing participants are actively
sought, not discarded. Record, within the existing source/analysis receipts,
original measured or deposited inputs (including their processing level),
source-computed covariates/results, Atlas secondary analyses, and additional
externally sourced measurements/annotations. Separately record the
participant/family/specimen/time/tissue/assay relation, verified or unknown
pairing, native control origin and prior analytical role. Distinguish generated,
reused, benchmark-used and cited-only study–data edges; do not change the
historical literature baseline. A reused participant adds information, not
another independent person.

1. Evidence relation: Identical observations in a later publication

   Permitted scientific role after applicable qualification: Reproduction,
   methodological comparison or distinct secondary question

   Prohibited inference: Independent replication or new measured data

2. Evidence relation: Same specimen, new technology

   Permitted scientific role after applicable qualification: Paired technical
   agreement, bias/precision and transferable-region assessment

   Prohibited inference: Independent biological replication

3. Evidence relation: Same person, new RNA/chromatin/protein/phenotype
   measurement

   Permitted scientific role after applicable qualification: Paired cross-modal
   increment, hypothesis testing; retain timing/tissue/measurement context

   Prohibited inference: Independent sample count or causality merely from
   correlation

4. Evidence relation: Same person, new visit or tissue

   Permitted scientific role after applicable qualification: Repeated-measure or
   tissue-specific analysis; group resampling by person/family

   Prohibited inference: Pure technical equivalence or independent validation

5. Evidence relation: Relatives

   Permitted scientific role after applicable qualification: Family-stratified
   or dependence-aware contrast where estimable

   Prohibited inference: Unrelated controls or independent folds

6. Evidence relation: Expanded mixed cohort

   Permitted scientific role after applicable qualification: Separate confirmed
   new, reused and unresolved participants; retain shared-control covariance

   Prohibited inference: Counting all as new; tuning on test subjects through
   another modality

7. Evidence relation: Confirmed distinct participants with native controls

   Permitted scientific role after applicable qualification: Independent
   biological transfer

   Prohibited inference: Assuming independence from study/site/accession names

8. Evidence relation: Unlinked observations or cell models

   Permitted scientific role after applicable qualification: Frozen
   disease-level or cross-tissue mechanistic corroboration, with limitations

   Prohibited inference: Invented participant pairing, patient sample-size
   inflation or clinical validation

### Prior analyses versus incremental contribution

1. Gap or candidate claim: Molecular and cohort ascertainment

   Closest prior work / evidence:
   [Butcher](https://pmc.ncbi.nlm.nih.gov/articles/PMC5420353/),
   [Sobreira](https://pmc.ncbi.nlm.nih.gov/articles/PMC5865196/),
   [Hildonen](https://doi.org/10.1111/cge.14304)

   Atlas contribution to date: Actual hash-bound source replay: 11 case
   molecular and 11 control-label joins; sex/age concordance; no new ACMG
   reclassification

   Decision and required incremental result: Partial E0 improvement, not new
   clinical findings; explicit origin, biological independence, overlap and
   post-QC admission held

2. Gap or candidate claim: Covariate/batch estimability

   Closest prior work / evidence: Butcher age/sex M-value regression; Sobreira
   ancestry and estimated blood cell fractions; Hildonen batch/normalisation

   Atlas contribution to date: Actual pre-QC chip-adjusted rank 8/8, residual
   df14; 22/22 leave-one-assay-out full rank

   Decision and required incremental result: Original metadata-level robustness
   check, not disease effects. Compare fixed estimands with and without chip
   and, where feasible, estimated cell composition. Composition may mediate
   disease effects; no automatic causal/direct interpretation. Missing age/sex
   not imputed

3. Gap or candidate claim: Raw preprocessing and numerical reliability

   Closest prior work / evidence: Historical GenomeStudio/minfi pipelines and
   existing SeSAMe/limma/missMethyl

   Atlas contribution to date: Technical full-universe raw/Q/detection/QC and
   synthetic limma passes; numerical boundary diagnosed for native GO; corrected
   receiver awaiting exact hosted acceptance at review

   Decision and required incremental result: Reproducibility infrastructure; not
   an independent clinical cohort or a novel statistical method. Preserve native
   failure and exact current checks

4. Gap or candidate claim: Diagnostic signatures and variant classification

   Closest prior work / evidence: [Wang et al.
   2026](https://doi.org/10.1016/j.ajhg.2026.04.010) reports 110 KMT2D-variant
   individuals and 854 controls, arrays and long reads, classifier and
   variant-domain/mosaicism assessment; Hildonen also tested an existing
   classifier

   Atlas contribution to date: No classifier or disease analysis executed

   Decision and required incremental result: Generic signature, accuracy or
   array/long-read consistency claims are crowded. Wang exact released data,
   overlap and usable file access not verified; do not add counts or circumvent
   access. N1 must address it directly

5. Gap or candidate claim: Differential regions and pathways

   Closest prior work / evidence: Original Butcher/Sobreira DMP/DMR analyses;
   [Cuvertino](https://doi.org/10.1093/bib/bbae667) already uses higher-order
   networks, 2002 DMPs and 17 DMRs

   Atlas contribution to date: No disease effects calculated

   Decision and required incremental result: P1: frozen discovery-region and
   pathway transfer on admitted distinct participants, compare known published
   sets and simple within-study baselines, include coverage, effect uncertainty,
   heterogeneity and nontransfer; avoid selection on replication outcomes

6. Gap or candidate claim: Additional measurements on existing people

   Closest prior work / evidence: [Brennan](https://doi.org/10.1093/hmg/ddac026)
   Sotos RNA/methylation;
   [Breen](https://pmc.ncbi.nlm.nih.gov/articles/PMC7477006/) ADNP
   molecular/phenotype study; [2023 Kabuki PBMC
   study](https://doi.org/10.1093/hmg/ddad059) already integrates RNA, histone
   marks and reused GSE116300

   Atlas contribution to date: Actual source-list label audit, below; no paired
   molecular correlations or models

   Decision and required incremental result: E6 may be selected before T04 if a
   specific incremental question is feasible. Test methylation-only vs
   additional modality against a prespecified baseline with family/person
   holdouts and uncertainty, or a small directional module test where sample
   size is insufficient. Do not claim generic multiomics integration as novel

7. Gap or candidate claim: Cross-technology biological corroboration

   Closest prior work / evidence: [Lee et al.
   2022](https://doi.org/10.2217/epi-2021-0521) already compares KMT2B and KMT2D
   targeted bisulfite methylation; Wang cross-platform classification

   Atlas contribution to date: GSE199836 candidate source identified

   Decision and required incremental result: E3/E4 optional: use independently
   defined frozen region effects and coverage-aware comparison of CpG
   methylation counts with same-person technical or distinct-person replication
   roles. Do not infer independence or use significance-filtered result tables
   as tested universe

8. Gap or candidate claim: Mechanistic validation

   Closest prior work / evidence: Cuvertino 2025 neural-model study
   ([GSE289158/GSE289159](https://doi.org/10.1371/journal.pgen.1011608)); [Shan
   et al. 2024](https://doi.org/10.1016/j.scib.2024.09.004), [Golden et
   al.](https://doi.org/10.1080/28361512.2025.2599802) already examine KMT2D
   neural regulatory states

   Atlas contribution to date: Candidate source leads only

   Decision and required incremental result: Test a specifically frozen
   blood-derived regulatory prediction across model systems. Cell lineage,
   donor/clone/differentiation and tissue differences matter; no patient-level
   validation or causal treatment claim from model overlay. No new wet-lab work

9. Gap or candidate claim: Generalisation across rare diseases

   Closest prior work / evidence: Existing descriptive cross-disorder
   comparisons and broad EpiSign panels

   Atlas contribution to date: No disease contrasts yet

   Decision and required incremental result: Later E4/E5: calibrated
   cross-disease effects, compare independent versus partial pooling, held-out
   disease/study/person predictions, uncertainty coverage, negative transfer and
   abstention. Not a guarantee of novelty; require gain over simple baselines

P1 remains E0+E2+E3. An original contribution is a prespecified distinct
estimand or independently useful replication/failure boundary supported by
actual estimates; not more pipeline stages or a count of additional datasets.
Prefer a coherent modest study, and retain a benchmark rather than overclaim if
nothing new is found. Additional modalities can strengthen P1 only when
answering its question; otherwise E6 remains conditional. All scientific
inferences remain unexecuted and held. At N1 and N2 record the exact prior
result, what Atlas newly computes or adds, the relationship of source cohorts,
an incremental comparator, outcome/uncertainty criterion and whether the
contribution is replication, robustness, additional data integration, genuinely
new result, or redundant. Recheck new literature and public availability
immediately before N1, rather than treat this focused review as exhaustive.

### Executed public metadata pairing audit (aggregate only)

- Sotos:
  [GSE191276](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191276) and
  [GSE191274](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191274) are
  subseries of GSE191277. Inspected the complete listed 7 array titles and 25
  RNA titles. All three case titles and three individual matched-control titles
  occur exactly once in both series (6 exact title joins); one pooled parental
  array does not have a corresponding individual RNA title. These are
  **candidate cross-modal record links**, not an assertion of 6 verified
  independent people or same specimen/date. The RNA study includes
  family/technical controls and 10 cases; do not pool parents or assume all RNA
  cases have arrays. The three paired candidate cases constrain analysis to a
  small predefined corroboration question, not unconstrained prediction. Brennan
  already reported expression discovery/validation across two phases (41 of 77
  discovery DEGs significant with consistent direction) and a combined analysis,
  reused earlier fibroblast methylation and related regulatory findings; do not
  claim generic cross-tissue or expression replication as new. The authors
  explicitly proposed validation of accelerated transcriptional ageing. Only
  consider that separate question with an appropriate independent expression
  cohort, suitable tissue/age clock, covariates and outcome-blind protocol; do
  not fit a new clock to three cases. No source-level participant/specimen
  hashes or molecular values were accessed. T01/T05 must confirm sample source,
  pairing, time, family, roles and actual files/rights before individual-level
  inference.
- ADNP: [GSE152428
  SuperSeries](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152428)
  lists 93 assay records across its two platforms; 36 RNA titles and 57
  genomic-DNA titles have distinct naming conventions. Study explicitly provides
  both modalities and examines mutation-dependent signatures, phenotypes and
  expression; Breen et al. reported limited phenotype differences and no
  profound blood transcriptome alteration despite methylation changes. This is a
  useful published negative comparator, not an unexplored correlation; any
  incremental-information analysis must retain the possibility of no benefit and
  assess precision. No exact participant crosswalk established here. Retrieve
  author-provided cohort/sample mapping and preserve relatives and repeats; do
  not infer linkage from order or identifier resemblance. If pairing cannot be
  justified, restrict to independently defined disease-level findings. Parent
  accession does not add 93 participants.
- Additional accessible or request-only resources and remaining verification
  requirements are in [dataset inventory](datasets.md). The 2023 PBMC article
  explicitly requires a request for the new measurements; prior integration of
  GSE116300 is already performed. No request made. Source rights and
  institutional/device requirements remain analysis-specific.

**Acceptance:** source/protocol review only; no new clinical measurements,
cohort QC, post-QC rank, institutional determination, actual-device acceptance,
N1 or E2/E3 execution. Preserve global 257 held/84 scope exclusions/0 admitted
and selected 22 held; these counts are for the existing review universe and do
not include unqualified candidate sources.

## 30 November literature disposition (planning addendum only)

See the [dated watch receipt](literature/2026-11-30-watch.json). E0/T01: the new
epilepsy GSE191276 historical control use and DMRscaler's shared GSE74432
control source add overlap caveats, not admissions. E1/T07: historical SeSAMe
and Heiss preprocessing/QC uses constrain method novelty, without changing
qualification. E2–E3/T02: Goel et al. (2026) reinforce distinguishing a negative
signature from evidence of benignity and absence of disease; retain independent
molecular diagnosis, uncertainty and transfer limits, not variant
classification. E4/T03: DMRscaler already contrasts Sotos and Weaver at multiple
region scales; a generic region comparison is not a novel aim. Efremova's small
internally split Sotos classifier is prior art for targeted features; the
original diagnosis-group imputation rule is unsuitable for label-blind
inference. Haghshenas POGZ is comparator literature, not an eligible cohort.
E5/T04: preserve label-blind preprocessing, whole-study/disease holdout and
abstention, compare simple methods first. E6/T05 and E7/T06: no material new
actionable finding. E0→E2→E3 and optional E1 remain the order; P1 bundling and
provisional journal unchanged. No frozen estimand, threshold, inclusion rule,
rights or numerical qualification changed.

### 30 November E4 refinement — proposed N0 decision, not N1

**Narrow** to disease-specific versus shared regional effects and the limits of
cross-disorder interpretation, using the qualified T02 Kabuki result as a locked
reference. Sotos/Weaver is the first candidate comparison, not a new signature
or generic DMR survey. The [T03
specification](../conductor/tracks/t03-comparison/spec.md) and
[plan](../conductor/tracks/t03-comparison/plan.md) define the proposed estimand,
dependence treatment, baseline and stopping rules. E0 → E2 → E3 remains the
critical path; independent N1, cohort admission, selected-method and
device/institutional gates remain open. Prefer a P1 extension only if it
strengthens the same clinical claim; P2 requires independently useful held-out
transfer and adequate uncertainty. Otherwise retain a benchmark or stop. No
change to frozen scientific protocol, prior watch snapshot, rights, dependency
selection or provisional journals.

The [30 November E4 source-specific
reconciliation](literature/2026-11-30-e4-prior-use.json) verifies additional
historical reuse and prior regional classifier work; a 2026 CHD/NDD multiomic
pilot uses both reference-control series and does not release its newly
generated human data. The proposed E4 transfer/divergence estimand remains
distinct from descriptive region or classifier work, but only an admitted cohort
and useful independent result can justify the P1 extension/P2. Keep
source-specific dependence holds; do not import external pooled controls or
treat separate papers as independent people. E6 incremental information and
independent pairing remain conditional. No new scientific, dependency or journal
decision.
