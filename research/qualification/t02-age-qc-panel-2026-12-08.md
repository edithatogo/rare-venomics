# Kabuki age, reference controls and scientific admission review

8 December 2026, prospective before disease effects. Receiving base
`78bad17bde1cb241803e0a2775dd9a433ee576ff`. The owner authorises the selected
transportability study, prospective QC and planning of conditional secondary
questions. **Simulated multidisciplinary review**, not actual independent human
or multi-agent peer-review acceptance. No real-cohort signal processing or
inference executed.

## Trace challenge: engineering result versus scientific result

1. Review perspective: Reproducibility auditor

   Observed evidence and challenge: Independently reopen retained execution
   bundle SHA256
   c324bb02c59f38f3b94a70a420d62e4945d1b89cbcbec3db7ec65f7fcf2a5043 (26
   CRC-valid members); embedded postmerge artifact 16146965450 SHA256
   086db9ee29a9adc17d8426a8c0e45ef2d519e31bd2b725f411b9b999dd04c65f (25 unique
   CRC-valid members). Exact 166 planned and result cell IDs agree. All 19
   manifest payloads match retained bytes; prior 20-object remote read-back
   receipt matches those bytes plus manifest.

   Disposition: Engineering evidence passes; previous live read-back not
   misrepresented as a new remote download.

2. Review perspective: Bioinformatician

   Observed evidence and challenge: Actual two executed engineering cells:
   catalogue audit (29 accessions, 2532 membership rows, 4514 file rows) and
   synthetic T07 (26 verified files; five regions, two tested, two insufficient
   common members, one coordinate conflict). All 164 scientific cells held.

   Disposition: No CpG, region or pathway biological result or tested family
   yet. Keep held and null outcomes.

3. Review perspective: Clinical geneticist

   Observed evidence and challenge: Reopen exact private source bundle (18
   CRC-valid members); five source inputs match recorded hashes and lengths,
   candidate manifest SHA256
   c620c6da1ababa074154a38e7a7bef02400aab2e82a9155830d44624f4aca826. 279 HM450
   assays have dispositions, 40 held selected, 239 not selected for this
   contrast. 40 unique selected assay/array keys, 80 distinct source channel
   references with exact expected accession and channel names. No verified
   participant/specimen/family fields. Separate recruitment supported at
   source-study level.

   Disposition: No inferred person identity, genetic unrelatedness, longitudinal
   pair or scientific admission. Original source diagnoses, not new ACMG
   classifications.

4. Review perspective: Longitudinal epidemiologist

   Observed evidence and challenge: Canadian 11+11 source labels and age fields;
   published case collection ages differ from current GEO in nine cases.
   Published case year units inferred; control timing unverified. Only 7/11
   cases lie within observed control recorded-age range and 7/11 within one year
   of nearest control; 9/11 within two years. These are numerical support
   diagnostics, not verified matched pairs. Brazil nine case diagnosis ages, no
   verified collection ages and no control ages. No verified repeat
   participant/timepoint in either selected cohort.

   Disposition: No within-person trajectory, age substitution, or
   age-independent claim.

5. Review perspective: Biostatistician

   Observed evidence and challenge: Source-only sex/chip design ranks 7/7 (df15)
   and 6/6 (df12); 40/40 leave-one-assay-out estimable. Found machine E2 primary
   age inconsistent with N1 v0.3.

   Disposition: Correct machine plan; repeat rank/estimability after QC. Final
   N1 is not frozen.

6. Review perspective: Assay QC/governance reviewer

   Observed evidence and challenge: Original source archive receipts identify
   341 channel pairs but only first 16 decompressed bytes checked; immutable Hub
   paths/sizes re-observed at d3d692f197d87d6c598fdfa5aa20b00a67f601b2. Exact
   archive source hashes are recorded. Local network cannot retrieve the
   archives and R is absent. Current-use institutional determination received;
   actual approved scientific execution environment not demonstrated.

   Disposition: Full private raw CRC/duplicate review and native assay QC remain
   unexecuted. No public CI with private cohort ledger or scientific arrays.

Engineering code/environment trace:
[#155](https://github.com/edithatogo/rare-venomics/pull/155), [main
Strict](https://github.com/edithatogo/rare-venomics/actions/runs/48012123415),
[actual
publication](https://github.com/edithatogo/rare-venomics/actions/runs/48012715016),
[immutable engineering
output](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/d3d692f197d87d6c598fdfa5aa20b00a67f601b2).
Main 34/34 checks, 309 harness tests and 85 publisher tests. Observed CPython
3.15.2 Linux x86_64 with six environment/contract bindings; this does not
establish the native R production environment. Trace stops at planned scientific
family, unfrozen N1, held cohort and absent production execution. Do not use a
schema pass as evidence of biological validity.

## Prospective QC/admission route

1. Private, approved processing route: obtain the two exact preserved HM450 TARs
   at the immutable [Hub
   revision](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/d3d692f197d87d6c598fdfa5aa20b00a67f601b2)
   or retained original source, match the existing [source
   receipt](initial-source-receipt.json). Use existing private manifest, never
   upload its rows. The new bounded `scripts/cohort_archive_preflight.py` checks
   complete selected gzip streams/CRC, expected names, IDAT version, TAR pins
   and exact decompressed channel/pair duplicates without extracting or
   identifying people. Duplicate flags require adjudication; successful command
   exit is not admission. Nonidentical hashes cannot establish independence.
   Receipt under ignored data/silver with restricted modes. Four synthetic unit
   tests pass locally; no actual raw archive run, full strict, Ruff or Pyright
   claimed in this environment.
2. **Prospective research sample-screen choice**: reuse [MethylAid HM450
   comparator](t07-methylaid-comparator-2026-12-05.md), using native MU >10.50,
   OP >11.75, BS >12.75, HC >13.25, DP >0.95 (native negative-control detection
   p<0.01 over its own denominator; equality flags). Preserve every flag and
   hold affected sample pending independent assay-only adjudication. No
   unprespecified exceptions, group-specific tuning or retrospective threshold
   relaxation. These are published research screening defaults, not clinically
   validated admission thresholds. Review label-blind where feasible; record
   denominators and reference controls. The historical failed 95% composite
   usable-M rule is retained as failed/unaccepted, not silently replaced with a
   passing result. See [van Iterson
   2014](https://doi.org/10.1093/bioinformatics/btu566).
3. Separate measurement-level native SeSAMe rules: min beads 3, fixed native
   autosomal static mask denominator 408966, pOOBAH finite within [0,0.05],
   valid finite interior beta -> M. Report all rejection reasons and coverage.
   MethylAid native detection is not pOOBAH. No new arbitrary combined coverage
   cutoff or outcome-tuned mask. Primary finite complete-case features;
   prespecified sensitivity >=80% valid in each arm, estimable case contrast,
   full rank and >=5 residual df. Assess overlap/coverage and adequacy before
   admission; if inadequate hold affected family, do not shrink denominator to
   pass.
4. Capture actual pinned Bioconductor 3.22 image digest, native
   R/SeSAMe/sesameData/limma/missMethyl/MethylAid/minfi manifest/package
   versions and dependency inventory, reference and input hashes, commands, R
   sessionInfo, OS/architecture, BLAS/threads/RNG settings, resource/exit
   evidence and retained logs. Reuse existing selected method contracts; no new
   runtime dependency or orchestrator. Historical technical and synthetic checks
   do not qualify production. Actual private execution route must be qualified;
   no new blanket institutional permission requested.
5. Verify sample-level exclusion and missingness reasons, residual df/rank and
   common measured coverage after QC. Freeze final N1 including primary and
   sensitivity families, practical effect bounds, uncertainty, discovery
   selection, replication and disclosure boundaries. Only then execute disease
   effects and frozen transfer. All 40 remain held; no science milestone changes
   here.

## Age-aware research and reference plan

Primary remains within-study sex/chip conditional association, not
age-independent. An age-sensitive analysis requires verified collection age,
support/overlap, age and tissue/cell-context reference calibration. First assess
overlap and selected few prespecified signatures/regions; use simple linear age
and case-by-age terms only if estimable with independent units. With small
cohorts, avoid fitting flexible genome-wide age interactions. Age-dependent
cross-sectional differences are not developmental progression; birth cohort,
cell composition, lab, recruitment, ancestry and survival may confound. Normal
developmental reference may improve interpretation via frozen age-expected
methylation/deviation with reference uncertainty, separately validated
common-platform measurements; never use predicted methylation age as an observed
collection-age covariate. No extrapolation outside common support. If actual
repeat collections can be source-linked through approved coded
participant/timepoints, distinguish technical replicates from separate
collections and use subject-grouped estimates (random intercept, slopes only if
adequate repeated units); no reidentification or inferred linkage from
methylation fingerprints.

Reference comparison is evidence of a contrast, not causality. Native matched
healthy controls are the first negative comparator, but matching is
source-reported and timing unclear. Independent molecularly established KMT2D
cases outside signature training are biological positive controls.
Age-/sex-/tissue-/platform-comparable non-Kabuki disorder groups are specificity
controls with separate source admission. Unaffected relatives are not
automatically unrelated controls; VUS cannot become ground truth from the
signature under evaluation. Use assay-internal positive/negative controls and
separately identified methylated/unmethylated standards where available; four
synthetic standards in the Brazilian design are not verified in its deposited
44-assay series. External healthy developmental reference is not a substitute
for within-study controls; avoid pooled cross-study controls confounded with
disease. Matched statistical null probes/regions and permutation only with
justified exchangeability; report complete families, effect uncertainty, nulls
and multiplicity.

### Data-source priorities

Bounded literature review; availability/admission not implied.

- Existing GSE218186 7+55 EPIC is a conditional cross-platform candidate;
  Hildonen et al. 2023 DOI 10.1111/cge.14304, additional institutional
  comparison not publicly available according to source description. Check
  verified collection ages/overlap, no automatic addition of reused subjects.
- Aref-Eshghi et al. 2017 Kabuki signature: independent study reports 24
  pathogenic/likely pathogenic cases and 216 controls, evaluates original data;
  obtain exact frozen marker/region definition and training overlap before
  benchmarking; raw availability unverified.
- Wang et al. 2026 DOI 10.1016/j.ajhg.2026.04.010: 110 KMT2D variant
  participants and 854 controls, expanded original cohort, variant
  position/mosaicism and technology evaluation. Prioritise source-access/overlap
  and collection-time field assessment if a larger independent cohort is needed;
  no new accession or availability claim.
- Husson et al. 2024 DOI 10.1038/s41431-023-01474-x: independent
  multiple-episignature evaluation, age-/sex-matched controls, effect-size
  reproducibility; public summary supplements and raw-data-on-request boundary.
  Obtain exact source-specific allowed outputs, not presume full raw access.
- Mulder et al. 2021 longitudinal healthy-development blood methylation
  (Generation R/ALSPAC, 5019 samples from 2348 children, HM450; EpiDelta
  aggregate resource): useful external age-reference candidate, not Kabuki cases
  and not raw data admission. Cord/peripheral blood and age effects need
  separate treatment.
- E-MTAB-7069 (Pérez et al.): 33 EPIC samples from 11 children at birth, 5 and
  10 years; healthy longitudinal reference candidate, not matched Kabuki
  controls or automatically transportable calibration.
- Existing paired HM450/EPIC GSE86829/GSE86831 and EpiSignaLR 2026 preprint may
  support separate technical comparison when exact paired specimen and
  platform/measurement contracts are received; repeated technology measurements
  not independent longitudinal observations.
- Prior 2019 epigenetic ageing reanalyses already include Kabuki;
  cross-sectional clock slopes do not establish within-person progression. Do
  not claim a first Kabuki ageing study.

## Conditional secondary questions — no new automatic experiment fan-out

1. Question: Published signature failure boundaries

   Design and primary evidence: Freeze published feature
   list/weights/directions/cutoff, verify overlap; assess coverage, effect
   concordance, score distribution, error and abstention versus independently
   diagnosed cases and healthy/disease controls.

   Admission/stopping condition: No retraining or tuning on held-out data; if
   full score unavailable limit to feature concordance, no invented clinical
   cutoff.

2. Question: Variant class, mosaicism, phenotype

   Design and primary evidence: Source-reported variant classification/domain,
   measured tissue-specific mosaic fraction and observed phenotypes, age-matched
   contrasts/uncertainty.

   Admission/stopping condition: Missing phenotypes/VAF, tiny groups or
   methylation-derived labels hold; larger eligible cohort and prior-art novelty
   required.

3. Question: Shared versus disease-specific effects

   Design and primary evidence: Candidate CHARGE comparison and existing E4
   Sotos/Weaver: own controls, common measured families; directly compare
   shared-control contrasts with covariance.

   Admission/stopping condition: Same tissue and compatible age/technical
   strata; separate admission and N1, no pseudo-replication.

4. Question: Platform/measurement transport

   Design and primary evidence: Same-specimen paired measurements: bias and
   agreement by feature, coverage and uncertainty. Separate independent EPIC
   study assesses biological transfer.

   Admission/stopping condition: Verify pairing and measured overlap; no claim
   to isolate platform from recruitment/lab in unpaired data.

5. Question: Published regions/networks

   Design and primary evidence: Freeze Aref-Eshghi/Butcher or Cuvertino
   region/network membership and weights; measure complete mapped family,
   independent effect agreement and uncertainty.

   Admission/stopping condition: Do not rebuild structures from replication
   effects or interpret a shared pathway as a mechanism.

6. Question: Age-dependent versus stable disease signature

   Design and primary evidence: Assess age-conditional deviation from healthy
   reference or case-by-age interaction using limited prespecified scores;
   actual repeat data if available separately.

   Admission/stopping condition: Verified collection-time semantics, common
   support, technical compatibility, power, independent validation. No
   longitudinal or causal inference from cross-sectional curves.

Freeze finite, nonredundant candidate grids only at actual consumer readiness;
note held/inapplicable combinations. N0/N1/N2/N3 and existing tracks govern. The
first scientific deliverable remains E0/QC then frozen E2/E3, not completion of
every conditional secondary question.

Ponytail full: existing native methods, evidence envelope and GitHub Actions
remain sufficient. Do not introduce a temporal model, matching library,
classifier, workflow engine or broad acquisition before actual qualified inputs
and named scientific consumer.

## Preserved formulae and conceptual figures (owner follow-up)

The following are explanatory figures reconstructed from the previously shown
vector paths, not measured data, not a model fit, and not evidence of disease
progression. SVG sources are kept for exact inspectability; captions identify
the hypothetical nature.

![Four conceptual developmental patterns](figures/kabuki-developmental-hypotheses.svg)

![Conceptual normal developmental trajectory and uncertainty](figures/kabuki-normative-reference.svg)

Let `M` denote the M-value for subject i, feature j and age at collection A,
observed covariates X and disease indicator D. The proposed developmental
question is represented by the following formula (not a frozen fitted model):

```latex
M_{ij} = f_j(A_i,X_i) + D_i g_j(A_i) + \epsilon_{ij}
M_{ij}=\log_2\{\beta_{ij}/(1-\beta_{ij})\}
M_{ij}=\alpha_j+\beta_j D_i+\gamma_j S_i+\boldsymbol\theta_j^\top B_i+\epsilon_{ij}
\Delta_{ij}=M_{ij}-\hat f_j(A_i,X_i)
\hat\delta_j(a)=\hat g_j(a)
```

The first equation separates a healthy age-dependent reference from a potential
disease-associated departure; the last two illustrate deviations and
age-conditional contrast. The third is the proposed primary sex/chip conditional
association with no age adjustment. Reference uncertainty must be propagated; a
methylation-predicted age cannot become observed collection age, no
extrapolation beyond common support. Normal developmental patterns are not
necessarily linear. Genuine repeated collections, if verified, justify
subject-grouped intercept/slope models with enough independent subjects;
cross-sectional variation cannot estimate individual progression. Distinguish
birth cohort, cell mixture, technical batch and survival/ascertainment.
Distinguish stable offset, divergence, convergence and altered timing; the
images show illustrative patterns only.

Illustrative factor grid: disease 4 (Kabuki/CHARGE/Sotos/Weaver) × feature level
4 (CpG/region/pathway/signature) × reference 3 (native
healthy/developmental/other disease) × age model 4
(none/linear/interaction/normative deviation) × measurement 3
(HM450/EPIC/sequencing) = 576 unconstrained configurations. This is a conceptual
Cartesian count, not an approved experiment count. Every cell needs valid units,
relevant measurements, common support, estimability, defensible estimand and
predeclared error-control/validation. Repeated specifications are dependent, not
new replications. Preserve all outcomes and no cherry-picking. Do not treat
within-cell BH as correction for choosing a favourable specification.

The [additional-source
review](t02-kabuki-additional-methylation-sources-2026-12-08.md) retains
sequencing, array, published-reference and developmental leads. The reusable
[agentic panel workflow](../agentic-panel-review.md) and [granular
machine-readable review](agentic-panel-2026-12-08.json) retain the evaluation
method and each challenge. No mandatory human routine review is added;
clinical/institutional and responsible investigator obligations remain.

### Actual integration failure and execution route check

PR156 first Strict run
[48018804833](https://github.com/edithatogo/rare-venomics/actions/runs/48018804833)
failed strict Pyright (two errors at untyped URL input) and patch-coverage (87%,
minimum 90%). The downloaded artifact 16148907516 SHA256
b8133c9705f0a9da9de4e568953f5157da1b78ce6460ba2acd4125af19fe63a2 contains 50
CRC-valid members. Privacy and dependency checks passed, but that is not strict
acceptance. The successor corrects the typed pinned-manifest URL boundary and
adds negative/entrypoint tests for the uncovered cases; fresh actual hosted
verification required. No new gate waiver.

Reverified the private source archive
f395fad78b887d568a8baadb1a3883c4d23694106af9eb8573730111bafe4f41 (18 CRC-valid
members) and execution archive
c324bb02c59f38f3b94a70a420d62e4945d1b89cbcbec3db7ec65f7fcf2a5043 (26 CRC-valid
members). Local DNS to Hugging Face, GEO, and GitHub fails; Rscript and Docker
unavailable; no Desktop Commander devices connected; GitHub runner inventory
endpoint not available through connector. Actual raw cohort QC/admission cannot
be claimed. Do not switch governed cohort processing into public PR runners. Use
the existing official trusted main/approved environment path when reachable,
with private output receipt only. Current use determination received; no new
blanket ethics request.

## Granular role feedback (follow-up)

1. ID: F01

   Role: R06

   Severity: observation

   Observation: Engineering trace exists; only 2 engineering cells passed, 164
   scientific held

   Interpretation: Bounded engineering trace, not scientific reproducibility.

   Corrective action: Do not infer biological evidence from engineering pass

   Disposition: resolved

2. ID: F02

   Role: R01

   Severity: blocking

   Observation: 40 source-selected assays, no verified
   participant/specimen/family/time-point linkage

   Interpretation: Source-reported study constitution is not verified
   person-level independence.

   Corrective action: Source-reported distinct recruitment sufficient for
   proposed restricted contrast, not proven genetic independence; retain QC and
   dependence checks

   Disposition: held

3. ID: F03

   Role: R02

   Severity: major

   Observation: No verified longitudinal linkage; control timing uncertain

   Interpretation: Cross-sectional age association is not within-person
   developmental change; the primary association remains potentially age
   confounded.

   Corrective action: Do not substitute diagnosis age or infer trajectory;
   qualify common support, independent healthy age reference and source-linked
   repeated collections

   Disposition: held

4. ID: F04

   Role: R04

   Severity: blocking

   Observation: E2 configuration corrected in #156 to intercept/case/sex/chip;
   N1 remains draft

   Interpretation: Protocol drift could silently fit a different estimand.

   Corrective action: Receive corrected candidate and freeze only after actual
   QC and complete families

   Disposition: open

5. ID: F05

   Role: R03

   Severity: blocking

   Observation: No full raw integrity or native cohort QC executed in approved
   route

   Interpretation: Source identity and array integrity are separate from assay
   performance and scientific admission.

   Corrective action: Run private archive checker, native MethylAid
   sample-screen and SeSAMe probe checks, record flags/exclusions and post-QC
   estimability

   Disposition: held

6. ID: F06

   Role: R05

   Severity: major

   Observation: 2 Pyright errors, 87% branch-aware patch coverage;
   privacy/dependency pass

   Interpretation: The failed integration must be repaired and independently
   retested; do not lower the threshold.

   Corrective action: Fix type boundary and add targeted negative/CLI tests;
   require new exact-head full strict/provider checks

   Disposition: open

7. ID: F07

   Role: R03

   Severity: major

   Observation: Sequence-based candidate and fixed regional reference; no new
   biological independence or whole-genome coverage inferred

   Interpretation: Evidence supports source feasibility but not admitted or
   independent validation samples.

   Corrective action: Prioritize processed-coverage receiving, source notices,
   unit/age links and build/coverage contract; no automatic release

   Disposition: open

8. ID: F08

   Role: R04

   Severity: major

   Observation: Age matching not independently established; controls have
   distinct estimands

   Interpretation: Biological, technical and statistical controls support
   distinct comparisons, not interchangeability.

   Corrective action: Require independent molecular positive controls, native
   healthy negatives, non-Kabuki disease specificity controls, technical
   standards and matched statistical nulls where applicable

   Disposition: open
