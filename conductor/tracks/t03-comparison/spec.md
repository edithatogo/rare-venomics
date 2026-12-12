# T03 — specification

## Objective

Test whether prespecified, independently supported Kabuki blood methylation
region effects are shared, disease-divergent, or too uncertain to classify in
molecularly defined NSD1-related Sotos and EZH2-related Weaver syndrome. The
clinical question is when molecular interpretation transfers across overlapping
phenotypes, not diagnosis or variant classification. Generic pathway overlap or
adding DNMT3A does not establish novelty.

## Proposed design — 30 November 2026 (pre-N1)

**Prior-art receipt:** targeted exact PMIDs 26690673, 36064314, 35094088
returned 3/3 in connected PubMed (metadata lookup, truncated abstract/author
fields, not an exhaustive search). The [30 November
watch](../../../research/literature/2026-11-30-watch.json) retains the broader
query/coverage receipt. [Choufani](https://doi.org/10.1038/ncomms10207), Results
(Weaver specificity), already separates Sotos from eight Weaver cases. [Bondhus
et al.](https://doi.org/10.1186/s12859-022-04899-1), Methods/Data sources,
explicitly reanalyses GSE74432 at multiple scales; the dated watch identifies
shared controls. [Brennan](https://doi.org/10.1093/hmg/ddac026),
Methods/Processing Choufani et al. SS DNAm array data, explicitly reanalyses
GSE74432 (38 Sotos and 53 blood controls plus separate fibroblasts) and examines
regulatory/EPIC data; [GEO
GSE191276](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191276)
identifies three cases, three individual controls and one pooled parental assay.
The original [GSE74432
record](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE74432) lists 122
mixed assays, not 122 independent participants. [Aref-Eshghi et
al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC5777983/), Material and
Methods/Source of Data, explicitly reanalyses GSE74432 and supplements cohorts
with GSE97362; do not count this as independent validation. These are
source-linked prior-use assertions, not new cohort admissions. The [targeted
follow-up receipt](../../../research/literature/2026-11-30-e4-prior-use.json)
now reconciles the missing identities/edges, also recording Giuili's
training/testing and region-feature reuse and Thompson's historical
reference-control pool. No inferred participant overlap or claim of exhaustive
novelty.

**Primary estimand:** on a fixed, outcome-blind common-probe region map, use the
within-study adjusted case-minus-native-control M-value effects and their
uncertainty, with clearly separate beta-scale summaries. Lock the T02 reference
regions/weights, primary transfer metric, relevant clinically/scientifically
justified margins, testing family and eligible universes before examining E4
effects. The first comparison estimates disease-specific effect differences and
agreement with the locked Kabuki reference; within GSE74432 fit one joint model
and prespecified Sotos-minus-Weaver contrast (shared controls are not
independent estimates). Cross-study contrasts require admissible independent
controls and comparable estimands; unresolved dependence precludes inferential
difference/replication claims. Do not use correlation or two significance
decisions as evidence of equivalence/difference.

**Decision rule:** distinguish concordant direction with supported magnitude
agreement, supported divergence, and unresolved/imprecise effects. Require a
prespecified justified equivalence/difference margin and interval or
multiplicity-controlled test; overlapping intervals or nonsignificance are not
equivalence. Use a simple no-transfer/disease-specific baseline, and a
prespecified direction/context/probe-density-matched null; resampling must
respect participant/family and shared-control structure and region correlation.
Reuse the existing named limma effects/uncertainty contract and qualified region
mapping; do not add an E4 classifier, new DMR framework, new model or port. E5
owns optional predictive borrowing/calibration against independent and pooled
baselines.

**Evidence boundary:** GSE74432 blood-only source-defined discovery/comparator;
exclude fibroblasts and ambiguous diagnosis for the primary contrast. GSE191276
is a small, previously analysed Sotos-only corroboration candidate, not a fresh
independent test unless participant/control independence is verified; no Weaver
external validation is identified in these two sources. Do not train on or tune
using reserved effects. No claim of diagnostic performance, variant benignity,
causal mechanism or clinical generalisation. If eligible independent evidence or
useful precision is lacking, retain descriptive/benchmark findings or stop; do
not force P2. Optional reciprocal dosage/DNMT3A and ontology/model layers
require a separate incremental question and actual admitted data.

## Scientific / governance boundary

This scientific experiment has not started. Initial public-source intake
elsewhere is authorised and separately recorded; this track does not authorise
disease inference or a new scientific implementation. Any source-dependent
assertion requires independently verifiable evidence. Follow
`conductor/workflow.md` and Ponytail decisions.

## Inputs and dependencies

See [candidate dataset register](../../../research/datasets.md), [analysis
matrix](../../../research/analyses.md), and [journal
routing](../../../research/journals.md). This track's relevant studies and exact
eligibility must be qualified before use.

## Publication target

This is **E4**, a conditional extension to the default P1 study or part of a
later combined P2 transfer/multiomics study. Follow the [experiment/publication
plan](../../../research/experiment-publication-plan.md); there is no automatic
paper for T03. Combine a small comparison when it supports the same central
claim, or retain it as exploratory supporting work.

For a clinically substantive focused comparison, European Journal of Medical
Genetics is a candidate, with AJMG Part A as backup. The actual P1/P2 bundle and
evidence determine the target under the [journal
strategy](../../../research/journals.md).

## Exit criteria

- Distinct conclusions or justified independent replication beyond the published
  cross-syndrome comparisons, assessed against the dated prior-art review.
- Control matching, shared reused samples, assay platform and tissue factors
  documented.
- Compare within-study effects, preserve covariance from shared controls, and
  account for unequal probe/region coverage; do not pool incompatible
  case-control batches.
- Treat GSE191276's three Sotos cases and three individual controls as
  corroborative; its pooled parental array is one assay. Admit DNMT3A only with
  an adequate qualified contrast, not from the two new GSE167230 TBRS records
  alone.
- Either falsifiable cross-disease hypotheses or a reason to stop at descriptive
  analysis.

## Stop conditions

Reassess overlapping publications through N0/N2; continue only with a documented
distinct contribution or justified replication. Stop if no worthwhile
contribution remains, source rights are unclear, validation samples are not
independent, the proposed inference is not identifiable, or simpler methods make
the extra complexity unnecessary. Record an honest hold rather than invent
evidence.

## Execution prerequisites

Use the task-level [dependency registry](../../dependencies.json) and [tracks
order](../../tracks.md). Admit this experiment's specific datasets and selected
method before execution, with actual local-runner acceptance and a current N1
freeze. Optional ports do not block a qualified reference route. The molecular,
pairing and identifiability requirements in this specification remain
independent gates.
