# Prospective alternatives for GSE240503

**Status: proposed; not frozen or executed.** This document supplies a concrete
choice for independent review. The source-only qualification has run; no new
gene-wise change, model coefficient, significance test or biological result
has been calculated. Existing VenomSeq and VIT benchmark freezes remain intact.

## N0: question, novelty and disposition

The question that can be answered now is whether the deposited data have a
reproducible source and assay identity, and which longitudinal contrasts the
recorded design can support. The new archive joins, read-count discrepancy,
read-length strata and public-history binding answer part of that question.

The original 2024 study already analyzes very early Th2 responses. Its 2024
preprint is the same work. Fresh searches also recover a November 2026 preprint
studying Day7 venom-specific T cells in a different reported design, with data
available on request, and an earlier whole-blood transcriptomic study. Thus a
simple claim that early or Day7 VIT changes T-cell expression is not a defensible
novelty statement for this repository. No independent validation data have been
admitted by this increment. [README S2, S5–S7; searches.json]

The defensible contribution is a source-bound reproducibility and design audit.
Its publication disposition is a supporting provenance/benchmark bundle for
T06. A standalone mechanism paper or clinical-prediction paper is not proposed.
A future biological manuscript must establish its additional contribution and
journal fit before its own N1 freeze; this package makes no journal-ready claim.

N0 searches were actually run on 12 December 2026 in Europe PMC and PubMed.
The later N1-readiness refresh repeated accession/trial discovery and used a
title/abstract query allowing separated venom, immunotherapy and transcriptome
terms. That query returns the original study, the 2024 whole-blood study and
the 2026 preprint, alongside two nonmatching studies. Search coverage and
full-text limitations are explicit in the search receipt. An empty or narrow
search result is never treated as proof of novelty.

## Alternative A: finite deposited-file benchmark

**Feasibility:** technically definable now, subject to independent review and an
explicit N1 freeze of this narrow claim. It does not require claiming that the
export is log CPM, raw counts or another calibrated biological scale.

**Question:** for each of the 18,763 deposited gene-symbol rows, what is the
distribution of Day7-minus-baseline differences among the 12 complete VAP pairs
in this exact deposited file?

The population is this finite set of source cells. It is not the clinical
population, all enrolled VAP, all sequenced material, or an estimate of treatment
efficacy. The analytic unit is a source-labelled person with both visits, joined
solely by explicit deposited person and visit fields. The gene axis and assay
axis must exactly match the received workbook qualification. The workbook SHA256
is `26ed4e564a8530e7dd6de3c7fdd6725f20d8913468693b77eaa5fb3a00605c92`.

For each gene and complete pair, define the difference of the two decimal cell
values as written in the workbook. The prospective aggregate outputs are the
number of pairs, median difference, arithmetic mean difference, and counts of
positive, negative and exactly zero differences. Use every deposited gene once,
in source gene order. Do not select features by their observed change.

The result must be labelled **difference in uninterpreted deposited source
units**. Do not apply a logarithm, interpret a difference as fold change, estimate
sampling uncertainty, compute p-values, rank genes as biological candidates,
perform enrichment, fit a predictive model, or infer a treatment effect.
No train/test split is relevant to this exhaustive finite-file summary; none
would turn it into an independent validation.

There are no outcome-dependent exclusions, imputation, technical reweighting
or corrections to the source. The archive read counts and length strata are
contextual metadata. They are not transformed into post hoc eligibility rules.
All 12 complete pairs remain in this finite-file definition unless a source
identity or malformed-cell failure stops the entire run. No rows from anonymous
QC arrays are assigned to a person.

Before the first run, independently replay source identities and the pair/gene
axes. Synthetic controls must give zero changes for equal visits, reverse signs
when the two visits are swapped, and preserve aggregates after reordering assay
columns with their explicit labels. Duplicate or conflicting keys, missing
gene cells, nonfinite values and an unexpected pair count must stop the run.
Outputs are aggregate gene summaries and exact computation/source receipts;
original matrices and pair-level values stay outside public Git.

This benchmark is useful only as a transparently limited supplement to the
source audit. It does not retire the measurement/QC limits of Alternative B.
If an independent reviewer finds that a table of opaque source-unit differences
adds no useful reproducibility evidence, retain this proposal without calculating
the table. That is an explicit scientific-value decision, not an unavailable
infrastructure claim.

## Alternative B: Day7 biological response analysis

**Feasibility:** not admitted by the evidence currently received.

The candidate estimand is the average within-person change in Th2 expression
between baseline and Day7 among the assay-eligible VAP represented by complete
pairs. It is an observational longitudinal association. There is no randomized
counterfactual, and neither a treatment-caused change nor clinical efficacy is
identified by this design alone.

The primary candidate contrast is Day7 minus baseline. The 8-hour and 24-hour
contrasts are not silently substituted or added: their author-prefix aliases
remain unresolved. The deposited candidate Day7 subset has 24 rows and 12 people.
Person indicators, author-prefix indicators and a Day7 indicator yield rank 16
from 18 columns, with eight residual degrees of freedom. The Day7 linear
functional is estimable; nuisance columns are redundant. A future implementation
must use an equivalent full-rank nuisance basis or an explicitly estimable
contrast, not assume that the 18-column matrix is full rank.

No gene effect has been examined to select this subset. The subset follows
the prospectively named contrast and exact source visit labels. Age and sex
are constant within a person and are absorbed by person fixed effects; they
cannot be added as separately estimable main effects to that model. Any
time-varying covariate or interaction requires source evidence and a new explicit
design check, not an inferred demographic linkage.

The following evidence must be supplied before this candidate becomes a frozen
biological analysis:

1. **Measurement contract.** Bind the complete deposited matrix to an exact
   documented export and transformation, feature mapping and relevant precision
   weights; or prospectively define a new pipeline from the pinned public raw
   reads. A new pipeline needs its reference/build, software versions, alignment
   and feature-count rules, library sizes, normalization, filtering and weights
   specified before effects. It would be a new measurement derivation, not a
   reconstruction certified as identical to the old export.
2. **Eligibility and QC.** Supply assay-linked QC or a source-supported all-assays
   acceptance record adequate for the intended analysis. Resolve or explicitly
   delimit sorting/staining exclusions, RNA quality, mapping/quality metrics and
   the 75/85-base metadata discrepancy. Read counts alone are insufficient.
   Establish exclusions and their reasons before gene effects, without choosing
   thresholds to obtain a preferred result.
3. **Missingness and batch interpretation.** Bind collection/assay eligibility
   and exclusions to source assays, or explicitly restrict the target to the
   verified available-assay population. Obtain the meaning of physical batch
   factors or justify a source-supported technical model. Do not treat the
   filename prefix or the two read-length strata as a verified physical batch
   ledger.
4. **Post-QC design and inference.** Recompute exact contrast estimability on the
   retained rows. Freeze the complete feature family, primary contrast, variance
   model and multiplicity procedure before a fit. For a gene-wise Day7 family,
   the candidate multiplicity rule is Benjamini–Hochberg across all eligible
   tested genes at 0.05; effect sizes and uncertainty accompany every tested
   gene, including null findings. No significance counts are precommitted as a
   success target. The final measurement contract must determine whether a
   weighted expression model is appropriate.
5. **Independent N1 review.** Refresh the searches immediately before a real
   analysis freeze; record the closest competing work, exact sources, question,
   estimand, feature family, model, controls, exclusions, negative-result output
   and publication disposition. An independent reviewer must accept the concrete
   specification. Any change after that freeze is a dated amendment.

These are alternative ways to establish the evidence needed for the claim, not
a requirement to recover private information or seek new author permission.
Public raw-read access alone does not solve phenotype/QC provenance. The current
raw manifest totals about 408.2 GiB compressed, and no raw file has been acquired
or processed in this package.

## N1 status and next decision

The actual readiness searches are complete and retained. They are not an N1
admission or a freeze, and there is no new biological-analysis command to run.
Alternative A can be considered for a narrowly labelled finite-file supplement
after independent review. Alternative B remains conditional on the named source
and measurement evidence. Neither alternative permits filling missing person
links from label similarity, joining anonymous arrays by position, executing
downloaded author scripts, or revising the received benchmark histories.
