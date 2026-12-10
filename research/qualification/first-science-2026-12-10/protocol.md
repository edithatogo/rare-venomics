# N1: Kabuki CpG effect transport, first analysis

**Final protocol version 1, 10 December 2026 Australia/Brisbane.**
This text becomes operative only with the independently received, dated N1
and admission records for all three models. Their actual freeze timestamp
precedes disease fitting. Those private machine records bind this exact
protocol, independent review, received source, bundles and qualified runtime.
The public freeze receipt records aggregate evidence and hashes.

This is the existing T07.02b / T02 protocol. It consolidates previous decisions
and explicitly narrows first execution to CpG effects. The [earlier v0.3
protocol][history] remains immutable in Git. Its age-adjusted proposal,
rejected 95% sample rule, historical failed fixture and unexecuted regional
and pathway proposals are not erased or relabelled completed. The [analysis
lifecycle][lifecycle] governs N2 and follow-on work.

## Question, contribution and decision

Estimate direction, magnitude, uncertainty and sensitivity of source-defined
KMT2D-associated whole-blood methylation effects separately in GSE97362 and
GSE116300. Assess transfer of discovery-defined CpG effects to the separately
recruited Brazilian cohort, including missingness, design fragility,
disagreement and null findings.

The primary estimand is the within-study case-minus-native-control coefficient
on `M = log2(beta / (1 - beta))`, conditional on recorded sex and study-specific
chip. This conditional blood association does not identify a causal effect,
an age-independent or cell-intrinsic change, diagnostic accuracy or percentage
methylation difference. The studies have different chip levels and populations.

**N1 decision: narrow to an effect-transport benchmark.** The [dated search
receipt][search] and earlier N0 review establish substantial prior reuse,
including analyses using
both selected accessions. Do not claim first independent replication, first
cross-platform comparison or a new classifier. Incremental value depends on
separately estimated adjusted effects, explicit uncertainty, fixed feature
families and the prespecified sensitivity grid. N2 may conclude that only a
reproducible benchmark is warranted.

The simplest baseline is ordinary least squares with the exact same design
and observations. Export ordinary and native empirical-Bayes moderated
standard errors. This isolates moderation without an outcome-selected
unadjusted comparison. The primary feature-level null is a zero case
coefficient. No significant result, useful discovery count or minimum
correlation is required for a completed analysis.

## Source cohorts, biological units and reserved roles

- Discovery: the source-linked 11 KMT2D cases and 11 native controls from
  GSE97362. Replication: nine source-linked KMT2D cases and nine native controls
  from GSE116300. The exact local source manifest fixes all assay roles.
- Use original molecular assignments and received source joins. No new ACMG
  classification, inferred unnamed case or count-based molecular join.
- The [source review][source] supports distinct recruitment with no known
  overlap. Selected parental controls were excluded. Actual raw receiving
  found no duplicate selected channels or channel-pair groups.
- Genetic relatedness and direct person-level overlap remain unverified.
  Assays are not newly certified independent people. The permitted conclusion
  is a comparison of independently recruited source cohorts at this stated
  evidence level. Array keys do not establish biological unrelatedness.
- Do not pool studies, share controls or tune on replication effects.
  GSE218186, sequencing cohorts and other modalities need separate admission.

The owner-confirmed institutional determination for current use is already
received in the [current-use record][institution]. This protocol grants no
new ethics approval. Process individual data only in the qualified private
route. Public receipts contain cleared aggregate evidence and hashes;
public CI uses invented inputs.

## Actual assay QC and adjudication

Actual native QC completed for all 40 assays and 80 original channels using
the pinned SeSAMe/MethylAid route. The native-mask/autosomal denominator is
408,966 features per assay. Valid observations require native processing
masks, minimum beads of three, finite pOOBAH at most 0.05, and finite interior
beta/M. No missing M is imputed.

Original screens flagged 17 assays: 14 hybridization-only and three
hybridization plus conversion. The original 23 retain / 17 hold decision is
preserved. A separate assay-only component review retained all 40, excluded
none and left none held, before consulting per-assay disease roles,
covariates, post-QC designs or disease effects.

The [adjudication receipt][adjudication] records expected graded hybridization
response and converted/unconverted channel discrimination, with extension
and nonpolymorphic controls. All original flags and screening thresholds
remain unchanged. No effect or convenient sample count selected a threshold.
The rejected 95% combined-valid-M rule remains unaccepted, and the unrelated
fixture's historical failure is unchanged.

Twenty-two staining-control rows are missing across 14 assays. All 44 original
channel cells were received as present addresses with zero beads, mean and
SD; native zero-to-missing conversion explains the exports. This does not
certify staining as passed or equal precision. Lower absolute control
amplitudes and incomplete staining remain limitations. This research
adjudication is not clinical assay validation or a human laboratory panel.

A second actual independent context also retained all 40, with different
prior source knowledge and narrative evidence. The [cross-receipt
comparison][review-reconciliation] verifies identical opaque decisions and
all six design summaries. Production keeps the exact first frozen decision
bytes already bound by its M receiving runs; no historical receipt is
substituted. These are two actual contexts, not an invented human panel.

## Designs fixed before effects

Each study uses the received fixed factor levels and design columns. The
primary model is intercept + case + sex + study-specific chip. Prespecified
position sensitivities add categorical array row, then row and column. They
are separate conditional estimands.

- Discovery: primary rank 7 / residual df 15; row rank 12 / df 10; row and
  column rank 13 / df 9. The case contrast remains estimable after all 22
  single-assay deletions. With the production columns fixed, full-rank and
  residual-df readiness holds after 21/22 deletions for primary and 20/22
  for each position model.
- Replication: primary rank 6 / df 12; row rank 11 / df 7; row and column
  rank 12 / df 6. Both case estimability and fixed-column readiness hold
  after 18/18 deletions for primary and 17/18 for both position models.

The stored diagnostic rebuilds observed factor levels after each deletion
and reports discovery readiness of 22/22 for every model. Preserve that
original receipt separately from the independent fixed-column SVD review.
The complete cohort designs pass both assessments. Production preserves
fixed columns and checks each feature's actual observations. Retain the
additional discovery fragility and replication position-model fragility
when interpreting sensitivity; these checks do not justify assay exclusions.

Require full column rank, an estimable fixed case contrast and at least five
residual df for each feature's retained observations. Never drop an aliased
column, change reference levels or choose a model after effects. Hold a
nonestimable cell with its reason. Leave-one-out design checks are structural
diagnostics, not leave-one-out effects or independent cohorts.

Do not adjust for age in this first analysis. Original discovery case ages
are labelled blood-collection age, with years inferred from source context;
nine values disagree with current GEO. Control age timing is uncertain and
Brazilian ages are age at diagnosis. Do not select a version, impute collection
age or substitute diagnosis age. Residual age and blood-composition confounding
remain. Composition adjustment and age interactions need separately qualified
data and a new prospective analysis record.

## Fixed feature families and inference

The reference fixes 408,966 eligible autosomal HM450 CpG IDs and exact hg38
coordinates. A same-anchor pair remains two CpG measurements here; the
separate prospective regional exclusion does not change the CpG family.
Named M bundles must match the source, sample, feature, design, contrast and
coordinate hashes in their successful no-fit receiving receipts.

For every one of the three designs, analyse both observation families:

1. **Complete observations:** finite valid M in every retained assay in that
   study, full rank, estimable case contrast and residual df at least 5.
2. **Missingness sensitivity:** at least 80% valid M in each source arm, with
   the same fixed columns and rank, estimability and df rules on retained
   observations. No mean, zero or model-based imputation.

The primary scientific cell is sex/chip with complete observations. The other
five cells are prespecified sensitivities. Report eligible and held counts
with disjoint reasons for every cell. Within-cell BH does not control a search
across six cells. Do not promote the most significant cell to primary. Shared
features across cells are dependent measurements.

Use native R 4.5.2 / limma 3.66.0: unweighted `lmFit` followed by
`eBayes(trend = FALSE, robust = FALSE)`. Fit each entire declared family,
including eligible features that do not reach statistical significance.
Apply BH to the complete p-value family separately per study, model and
observation rule. Storage blocks must
not split moderation or multiplicity families.

Export named case coefficient, ordinary and moderated SE, residual and
moderated total df, 95% moderated confidence interval, two-sided p-value and
whole-family BH with 17-digit precision. Retain exact input, audit, session
and resource receipts. No weights, correlation block, robust/trend option or
platform substitution is authorised.

Selected discovery effects and intervals are subject to selection bias
(winner's curse). Apparent shrinkage in replication alone does not establish
failed transport. No post-selection 95% interval coverage is claimed.

Intervals are feature-wise, not simultaneous. Report effect and interval
width alongside adjusted evidence. No clinically meaningful M-value or
equivalence threshold is justified. An interval crossing zero does not
establish equivalence or absence. Distinguish opposite signs with broad
intervals from precisely discordant effects; significance alone is not the
interpretation criterion.

## Discovery receiving and replication order

Run discovery first for all six cells. Freeze each actual selected CpG list
using discovery BH at most 0.05, including explicitly empty lists. Bind the
complete discovery output inventory and hashes. Replication effects must not
revise selection, covariates, thresholds or the estimand.

Before replication, a separate integration context receives actual serialized
discovery outputs: full-family membership; arithmetic replay of ordinary
coefficients, SE and residual df; confidence interval, p-value and whole-family
BH consistency; source/input hashes and numerical qualification. Recomputing
BH is not an independent empirical-Bayes implementation. Numerical
receiving uses the existing selected contract: fit comparisons at 1e-10 and
arithmetic/BH comparisons at 1e-12, with the final executable receiver and its
interpretation of these bounds frozen before effects. The qualified native
reference supplies moderation evidence. Record discrepancies and hold affected
operations; do not change a tolerance after results.

Then estimate complete replication families with the unchanged designs. For
each frozen discovery-selected family, report selected, replication-eligible
and missing counts, direction agreement, both effects and intervals, and
descriptive Pearson/Spearman effect correlations where at least three
nonconstant paired effects exist. Report undefined correlations explicitly.
Direction agreement uses pairs with both effects nonzero; zero-effect pairs
are counted separately. Do not attach nominal correlation p-values or
independent-CpG intervals to correlated genomic sites.

The downstream E3 table applies BH to replication p-values of all eligible
members of each frozen discovery-selected family, separately per cell. This
selected-family value is distinct from whole-replication-family BH; retain
both and every discordant member or member without statistical significance.
Missing members receive a missing disposition, not invented p-values.
Empty selection means no
selected-family test; all-family estimates remain available.

The production entry provides full-family inference and the discovery
stop/receiving boundary. Qualify its E3 summary consumer on invented inputs
before consuming actual results. CpG agreement makes no regional/pathway
claim. Do not replace historical common-region or enrichment plans with a
post hoc alternative.

## First-stage scope and retained follow-on work

Fixed 1 kb hg38 common-member regions, distinct-anchor decisions, GO/Reactome
enrichment, measured cross-platform transfer, composition and age-sensitive
questions remain separately prospective. Their previous rules are retained
in [protocol history][history]. Exact cohort-scale membership, mapping,
multiplicity and consumer qualification are required before a later freeze.
Their unfinished status does not expand this explicitly restricted CpG claim.

No prediction model, variant reclassification, diagnostic performance,
clinical intervention or unrestricted permutation is authorised. Technical
null/rejection tests use invented observations; the simplest scientific
baseline is the same-design ordinary least-squares estimate.

## Execution evidence and freeze gate

The [production contract][production] defines exact admission/N1 machine
records, independent R/Python input checks, discovery-first execution and
explicit receiving before replication. One record per design binds this same
protocol and its corresponding candidate bundles. Old no-inference candidate
flags stay unchanged; separate admission records authorise the new operation
only after actual review.

Freeze requires actual evidence for every item below:

- Source, rights, current-use determination, assay decisions, biological
  independence assessment, private environment and post-QC design received.
- Exact production source/runtime pass invented full-width execution,
  invalid-input rejection, full-family numerical checks, independent code
  review and applicable integration gates. A test double does not qualify.
- All three successful no-fit receiving receipts bind exact source/runtime
  hashes. Failed attempts remain retained, including the exit-137 run.
- Dated targeted search, this protocol, independent N1 review and actual
  freeze time are hashed before disease fitting.

Use serial full-width jobs while memory is constrained. Record actual native
R peak RSS when observable, elapsed time, session/package identities and all
failed attempts. Launcher RSS does not measure native-process memory. Do not
activate billing or place individual data on public CI to obtain scale.

Dependency decision: **retain R for first science; defer optional Rust
replacement** until its source-owned numerical contract qualifies. No
empirical-Bayes method or tolerance changes here. The canonical R/BLAS versus
OpenBLAS reference challenge remains separately reported.

Perform N2 after each completed analysis without editing frozen N1: receive
outputs, recheck literature, assess uncertainty and incremental clinical value,
and decide continue / narrow / benchmark / stop. Provisional journal fit is
European Journal of Medical Genetics for substantive methods/omics, or
Molecular Syndromology for useful syndrome interpretation. Submission is not
promised; current policies and fees require N3 if submission is selected.

[history]: https://github.com/edithatogo/rare-venomics/blob/c61f5d8684912f8171c34d9f56336f117dab5284/conductor/tracks/t07-backend-qualification/n1.md
[lifecycle]: ../../../research/novelty-priority-protocol.md
[source]: ../../../research/qualification/t01-cohort-resolution-2026-12-08.md
[institution]: ../../../research/qualification/acquisition-admission-2026-12-08/institutional-current-use.json
[adjudication]: ../../../research/qualification/t01-selected40-component-adjudication-2026-12-10.md
[production]: ../../../research/contracts/kabuki-native-inference-v1.md
[search]: n1-search-2026-12-10.json
[review-reconciliation]: ../../../research/qualification/selected40-independent-review-reconciliation-2026-12-10.json
