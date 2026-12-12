# Prioritisation: analyses rather than library ratings

**Reassessed 22 November 2026.** All scores are **provisional subjective design
judgements** on scales of 1–5: N novelty potential, I scientific/clinical impact
potential, F feasibility with currently identified public evidence. Ranges
express unresolved question-specific novelty and data readiness; they are not
confidence intervals, publication odds or performed power calculations. Impact
is conditional on establishing the result, not demonstrated clinical benefit.
Hard gates may reverse the order. Score analyses and coherent study bundles, not
libraries.

1. ID: A

   Scientific analysis: Kabuki cross-study pathway replication

   Input data: GSE97362, GSE116300, GSE218186

   Methods / outcome: independent adjusted DMP/DMR and pathway transfer; effect
   concordance

   N: 2–3

   I: 3

   F: 3

   Target track: T02 / E2–E3

2. ID: B

   Scientific analysis: Sotos–Weaver regulatory contrast

   Input data: GSE74432, GSE191276

   Methods / outcome: regional methylation, gene mapping, pathway specificity

   N: 1–2

   I: 3

   F: 2–3

   Target track: T03 / E4

3. ID: C

   Scientific analysis: Kabuki–Sotos–Weaver regulatory convergence

   Input data: GSE97362, GSE74432 (+ qualified replication)

   Methods / outcome: shared/unique modules and genomic-context nulls

   N: 1–2

   I: 3

   F: 2–3

   Target track: T03 / E4

4. ID: D

   Scientific analysis: Reciprocal dosage

   Input data: GSE66552

   Methods / outcome: deletion/duplication effect direction and module symmetry

   N: 2

   I: 3

   F: 3

   Target track: T03 / E4

5. ID: E

   Scientific analysis: Sotos methylation vs expression

   Input data: GSE191276, GSE191274

   Methods / outcome: pairing audit; narrow external confirmation rather than
   unconstrained individual network learning

   N: 1–2

   I: 3

   F: 2

   Target track: T05 / E6

6. ID: F

   Scientific analysis: ADNP mutation-stratified cross-modal modelling

   Input data: GSE152427, GSE152421

   Methods / outcome: qualified paired or disease-level effects; independent
   validation

   N: 2–3

   I: 3–4

   F: 2

   Target track: T05 / E6

7. ID: G

   Scientific analysis: Regional hierarchical model

   Input data: qualified Kabuki/Sotos/Weaver/TBRS/SMARCA2 cohorts

   Methods / outcome: compare per-disease, pooling, selective pooling,
   calibrated uncertainty

   N: 3–4

   I: 4

   F: 2

   Target track: T04 / E5

8. ID: H

   Scientific analysis: Genotype-aware clinical convergence

   Input data: G+MONDO/OMIM/HPO

   Methods / outcome: disease-level molecular vs phenotype similarity, leakage
   guards

   N: 2–3

   I: 3–4

   F: 2

   Target track: T04 / E5

9. ID: I

   Scientific analysis: Leave-one-disease-out transfer

   Input data: G, independently qualified test cohorts

   Methods / outcome: masked predictions from externally available predictors;
   negative transfer/abstention

   N: 3–4

   I: 4

   F: 2

   Target track: T04 / E5

10. ID: J

    Scientific analysis: Out-of-family generalisation

    Input data: GSE221644, GSE269416

    Methods / outcome: out-of-distribution diagnostics with tissue/cell and
    mixed-diagnosis qualifications

    N: 2–3

    I: 3

    F: 2

    Target track: T04 / E5

11. ID: K

    Scientific analysis: Complement × cobra venom factor

    Input data: GSE261305, PXD003403, curated kinetic model

    Methods / outcome: quantitative scenario / identifiability; no
    genotype-interaction claim from unpaired inputs

    N: 2–3

    I: 3

    F: 1–2

    Target track: T06

12. ID: L

    Scientific analysis: Genotype×toxin interaction framework

    Input data: qualified experimental variant-toxin pairs TBD

    Methods / outcome: held-out functional perturbation predictions

    N: 3–4

    I: 4–5

    F: 1

    Target track: T06

13. ID: M

    Scientific analysis: Paired-array implementation/measurement qualification

    Input data: GSE154566: 233 age-18 blood pairs; GSE86833: five infant blood
    pairs; optional GSE92580 tumour/FFPE specimens

    Methods / outcome: exact processing/export agreement; optional frozen
    calibration versus common-probe/published-reliability baselines;
    family/specimen-aware held-out evaluation

    N: 1

    I: 2

    F: 3

    Target track: Optional T07/T02 / E1

A's feasibility remains 3 because participant independence, molecular subsets,
usable metadata and file/rights qualification remain material gates. Three Sotos
cases and a pooled parental array do not supply an adequately sized independent
network-learning cohort. B/C/E novelty is lower because comparative pathways and
Sotos methylation–expression mechanisms already have substantial prior art. G–J
remain conditional opportunities: meaningful holdouts, clinical interpretation
and calibrated improvement have not been demonstrated.

The [22 November literature baseline](literature/README.md) further narrows the
claims: Cuvertino already reuses the principal Kabuki 450K cohorts for
higher-order network analysis and cell-model expression overlays; the
Multi-State Epigenetic Pacemaker explicitly uses GSE97362, although
affected-case inclusion is unresolved. A and P1 therefore depend on a
prespecified, clinically useful transfer/replication question. G/I require
evidence beyond descriptive pooling or a generic methylation model. M has low
novelty because [Cheung et al.](https://doi.org/10.1080/15592294.2019.1700003)
already reanalysed GSE86833 and GSE92580 together. M is supporting qualification
and should be omitted when it answers no remaining question.

The [paired-cohort
review](qualification/paired-calibration-review-2026-11-22.md) adds a
substantial public technical resource, GSE154566, but does not raise generic
platform-comparison novelty: that study already compared joint and separate
normalization, and Sugden studied downstream reliability using a potentially
overlapping E-Risk subset. The [API/full-text
addendum](qualification/paired-literature-addendum-2026-11-22.md) records the
exact relationships. Do not add the 233- and 350-specimen counts. The 233 pairs
comprise 117 families, and their full-series raw TAR is 16,026,480,640 bytes;
only pairing metadata and a small range transfer have been verified here. Any
stronger contribution belongs to P1's prespecified held-out rare-disease
effect/uncertainty question and must beat the simpler published baselines.

## Coherent publication opportunities

Follow the [experiment/publication plan](experiment-publication-plan.md). These
bundles share prerequisite work and are not additive publication counts.

1. Bundle: **P1: default clinical study**

   Experiments and contribution: E0 + E2 + E3: cohort qualification, platform
   robustness and independently useful KMT2D biological replication; E1/backend
   parity as supporting material

   N: 2–3

   I: 3

   F: 3

   Disposition: First decision point; one coherent manuscript only if clinically
   interpretable findings or useful limits justify it

2. Bundle: **P1 extended**

   Experiments and contribution: P1 plus one focused E4 comparison that
   strengthens the same clinical question

   N: 2–3

   I: 3–4

   F: 2–3

   Disposition: Prefer combining a small useful comparison over creating a
   separate paper

3. Bundle: **P2: conditional combined transfer study**

   Experiments and contribution: E4 + E5, with E6 only when expression adds
   independent information; calibrated transfer and negative-transfer limits

   N: 3–4

   I: 4

   F: 2

   Disposition: Later opportunity after adequate qualified contrasts and
   holdouts; cross-disease and multiomics work can form one study

4. Bundle: Focused metabolic/functional study

   Experiments and contribution: Adequate E6/E7 evidence for a distinct
   inherited-metabolic or diagnostic question

   N: 3–4

   I: 4–5

   F: 1

   Disposition: Separate only if the actual evidence supports a distinct
   question; no new metabolic cohort or wet-lab study authorised

5. Bundle: Implementation parity/port alone

   Experiments and contribution: A reproducible backend comparison without a new
   method or clinical finding

   N: 1–2

   I: 2

   F: 3

   Disposition: Supporting artefact by default; a software-methods paper
   requires a further generalisable contribution

Generic Kabuki pathway lists or broad NSD1–DNMT3A overlap have novelty potential
around 1–2, even when easy to compute. A higher bundle score depends on its
distinct, falsifiable question and independent evidence, not the number of
languages, ontologies, assays or diseases. If a bundle fails its scientific
gate, keep the benchmark, combine coherent findings or stop; do not force a
paper per track.

**Sequencing policy:** these N/I/F scores do not rank acceptance likelihood. At
N0 and N2, apply [novelty/priority gates](novelty-priority-protocol.md):
rights/ethics, independence, case/control quality, sample/power, clinical
interpretability, external replication, study cost, publication recency, journal
audience/APCs and negative transfer. A hard hold overrides an attractive score.
T02 is a low-cost reference exercise, not guaranteed publication; T03 and T05
can swap based on matched data and clinical findings. T04 is contingent on
validated disease-level estimates and meaningful improvement over simpler
models. T06 is independently gated. Do not force a single fixed disease order.

**Main publication priorities:** A/E2–E3 supports the single default P1 clinical
reproducibility study. B/C/E4 is an optional focused extension or part of later
P2. G+I/E5 and E/F/E6 can be combined when expression supplies independent
evidence for transfer; they do not imply separate manuscripts. K/L remain
separately gated. [Journal routing](journals.md) follows the contribution
actually established.

**No novelty claim without prior art:** the [dated overlap
review](experiment-publication-plan.md#prior-art-already-narrowing-the-opportunity)
includes Velasco 2021, Levy 2022, Giuili 2023, Cuvertino's higher-order and
neural-model studies, Brennan 2022, Wheeler 2026, Wang 2026, Hansknecht 2026,
Cheung's paired-array reuse and the Multi-State Epigenetic Pacemaker. Their
comparisons, networks/classifiers, NSD1–DNMT3A convergence and
expression/cell-model work narrow generic novelty. [Exact queries, warnings and
explicit reuse edges](literature/README.md) preserve the evidence; absent
accession search hits cannot prove unused data.

An enabled weekly literature watch is scheduled around Monday 08:00
Australia/Brisbane, first run 23 November 2026. It supplements N0/N1 before each
analysis, N2 after results and N3 before submission/transfer. Record the actual
future search outcomes and any change in priority, bundle or journal; do not
revise frozen outcomes to accommodate new publications. This score revision does
not establish that a proposed claim is first or that a scheduled future search
has occurred.

**30 November E4 refinement:**
[PR #70](https://github.com/edithatogo/rare-venomics/pull/70) and the [targeted
source reconciliation](literature/2026-11-30-e4-prior-use.json) replace a
generic B/C regional convergence survey with one prespecified signed
effect-transfer and divergence question, anchored to qualified T02 results.
Existing B/C novelty ranges remain provisional; no independent Weaver
replication or sufficient precision is established. Treat the work as
supporting/benchmark-only unless useful incremental evidence is obtained. E0–E3
priority and the conditional P2 bundle remain unchanged.
