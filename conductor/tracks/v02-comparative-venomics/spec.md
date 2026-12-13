# V02 specification

## Four-endpoint increment — 13 December 2026

The [executed extension](../../../research/analyses/venomics-clinical-completion-2026-12-13/bothrops-extension.md)
uses the same 14 source-linked Bothrops pairs for 52 complete additional
comparisons, with a separate prospective freeze and independent numerical
reconstruction. It introduces no new cohort, biological pair or demonstrated
new mechanism. All52 Holm-adjusted probabilities are 1.0; case and spectral
representation sensitivity are reported in full. Larger sources have explicit
[feasibility dispositions](../../../research/analyses/venomics-clinical-completion-2026-12-13/novelty-and-expansion.md).
Earlier planning language remains historical where this received bounded
increment supersedes it; other animal questions retain their own conditions.


## Research question and ownership

Which documented differences in venomous-animal identity, phenotype, genotype
and measured venom can be studied independently, and, where linkage is proven,
which are associated with differences in human envenomation?

### Independent and linked routes — 11 December 2026

The owner explicitly authorises independent streams plus work across streams.
`V02.animal_n1_admission` and `V02.animal_results` therefore provide an
animal-only route with question-specific source identity, biological units,
measurement QC, method and N0/N1 requirements. A missing patient cohort does not
block this route. Public assemblies and transcriptomes are original molecular
inputs, not individual venom measurements or independent clinical exposures.

The existing `V02.results` retains the jointly specified clinical comparison
described below. It requires qualified animal evidence and the relevant V01
clinical result. Linkage, human outcomes and clinical-use conditions apply to
that joint question; a shared taxon or accession cannot substitute for them.
The original source-feasibility increment remains accepted at its stated scope.

Comparative Venomics is Stream C. It owns animal identification, phenotype,
genotype, specimen provenance and measured venom composition or activity.
[V01](../v01-toxinology/spec.md) owns human events, clinical observations and
source reconciliation. [T06](../t06-toxin/index.md) owns the conditional
host-susceptibility question. Each source has one responsible track; other
tracks reference its evidence. Rare Disease retains its existing priorities
and acceptance criteria.

The first application is Irukandji, using the existing
[V01 source register](../v01-toxinology/sources.md). The initial task is to
establish which comparisons the available evidence supports. Species selection
and the analysis unit depend on actual provenance, access and outcome coverage.
This develops V01's existing clinical source question 4. V01 retains clinical
analysis ownership; V02 contributes animal, venom and linkage evidence. Use one
joint N1 contract and one results receipt for the comparison, referenced by both
tracks. Neither a second study nor a transfer of analysis ownership is implied.
The implemented source increment includes bibliographic and animal BioSample
metadata, an offline replay and a cited provenance review. The
[follow-up
reconciliation](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
corrects specimen relationships and qualifies the identification and denominator
limits of two existing clinical reports. Patient records, model fitting, animal
sampling, new experiments and clinical deployment remain outside this increment.

## Biological model

Animal genotype is one possible explanation for venom variation. Measured
venom composition and activity connect that hypothesis to exposure. Record
animal morphology, size, sex, life stage, locality and environment separately
from the venom phenotype. Genetic evidence may include gene content,
copy-number or structural variation as well as sequence variants.

```mermaid
flowchart TD
    G["Animal genotype"] --> V["Venom composition and activity"]
    L["Life stage and environment"] --> V
    V --> E["Delivered and absorbed exposure"]
    C["Bite or sting circumstances"] --> E
    E --> O["Human phenotype and recovery"]
    H["Human biology and susceptibility"] --> O
    T["Treatment and access to care"] --> O
```

These arrows organise hypotheses; they do not assert that every connection has
been observed. A species reference genome does not identify the venom delivered
in a particular exposure. Venom concentration also depends on sampling time,
assay properties and treatment, so it is not a direct measure of injected dose.
Keep antivenom recognition, functional neutralisation and clinical effectiveness
as separate outcomes.

## Evidence and linkage

Use the existing source and specimen conventions. A small table is sufficient
for the first consumer; define a machine-readable extension only when actual
records require it.

1. Dimension: Biological unit

   Required distinctions: Taxon, individual animal, specimen, venom collection
   or pool, assay, person, exposure episode, study and report have separate
   identifiers. Repeated collections and technical replicates do not create
   independent animals.

2. Dimension: Linkage

   Required distinctions: Record direct individual, defined population,
   species-only or unlinked evidence for each connection. Preserve the basis,
   uncertainty, time and geographical resolution. A common accession, species
   name or locality is insufficient for individual linkage.

3. Dimension: Measurement

   Required distinctions: Distinguish genome, transcriptome, measured venom
   composition, functional assay, nonhuman model, human-cell response, clinical
   observation and computational prediction. This is independent of linkage
   level.

4. Dimension: Identification

   Required distinctions: Preserve the original taxon, accepted name and
   versioned mapping, voucher or observation, method and confidence. Separate
   expert/specimen or molecular evidence from clinical inference and uncertain
   reports.

5. Dimension: Provenance and access

   Required distinctions: Retain the source identifier, version, exact
   supporting location, available artifact/hash receipts, research-use and
   redistribution terms, and applicable institutional/device determination.
   Unknowns remain explicit.

6. Dimension: Timing and missingness

   Required distinctions: Keep collection, exposure, sampling and treatment
   times and assay conditions. Distinguish absent, unmeasured, unreported and
   uncertain observations. A later venom sample may differ from the material
   delivered at exposure.

Record pool members and proportions when available. Preserve unknown membership
and the pool as the unit when it cannot be resolved. Different reports of one
patient or specimen remain potentially overlapping until reconciled by the
source owner. High-quality assays do not upgrade a population link to an
individual link. Predicted activity remains a prediction even when specimen
identity is certain.

## Initial source assessment

The [executed feasibility assessment](feasibility.md) and its source register
now provide the current decision and corrections, including the UQ thesis
identity and the limits of the original species-severity comparison. The
initial planning sources below remain context; they are not dataset admission.

Targeted assessment dated 29 November 2026. The cited publications and official
resource descriptions were checked for the planning decision. This is not a
systematic review, a completed N0 search or an artifact-acquisition receipt.
No underlying molecular files or individual clinical rows were downloaded in
this increment. Existing V01 source identities and rights records remain
authoritative.

1. Source: [Huynh et al. 2003, PMID
   12492390](https://pubmed.ncbi.nlm.nih.gov/12492390/)

   What it supports: Cairns clinical observations and skin-scraping
   identification: 39 of 50 sampled patients had nematocysts consistent with
   *Carukia barnesi*.

   Missing connection or access decision: Identification and clinical
   observations are linked in the study; animal genomes and individual venom
   composition are not. V01 owns access, event overlap and clinical QC.

2. Source: [Moura-da-Silva et al. 2020, DOI
   10.1371/journal.pntd.0008299](https://doi.org/10.1371/journal.pntd.0008299)

   What it supports: Fourteen paired culprit *Bothrops atrox* venom proteomes
   and patient presentations provide a possible reproducibility benchmark.

   Missing connection or access decision: Exploratory, small and selected
   series; no paired animal genomes or usable delivered-dose measure. Article
   and supporting data are listed under CC BY, but actual files, clinical-data
   reuse and applicable institutional/device conditions still need review before
   reanalysis.

3. Source: [O'Hara et al. 2026, DOI
   10.1016/j.toxicon.2026.109305](https://doi.org/10.1016/j.toxicon.2026.109305)

   What it supports: *C. barnesi* venom composition was compared in polyps and
   newly detached medusae across sampled temperatures. Published online 12
   September 2026.

   Missing connection or access decision: Human severity and adult sting
   outcomes were not measured. Data are available on request; no underlying
   files or reuse permission have been obtained here.

4. Source: [Dowell et al. 2016, PMID
   27641771](https://pubmed.ncbi.nlm.nih.gov/27641771/)

   What it supports: Comparative rattlesnake gene content and expression support
   the relevance of toxin gene loss to venom differences.

   Missing connection or access decision: Comparative animal evidence, without
   paired human outcomes. This is mechanistic context, not an initial clinical
   dataset.

5. Source: [VenomSeq,
   GSE126575](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575),
   [publication PMID 37505720](https://pubmed.ncbi.nlm.nih.gov/37505720/)

   What it supports: Measured human IMR-32 cell responses to venoms from 25
   species; raw and processed data are reported as available.

   Missing connection or access decision: Cell-line response does not establish
   patient effects or paired animal genomes. Reuse the V01/T06 source record; a
   separate benchmark needs an actual consumer and admission.

Use [ALA](https://www.ala.org.au/how-to-use-ala/) for Australian taxonomy and
occurrence context, [NCBI
BioProject/BioSample](https://www.ncbi.nlm.nih.gov/sra/docs/submitbio/)
for sequence/specimen provenance, and
[Tox-Prot](https://www.uniprot.org/help/Toxins)
or [VenomZone](https://venomzone.expasy.org/) for curated protein evidence when
a
selected comparison needs them. Occurrence records do not identify a culprit
animal, and a curated protein entry is not a measured individual venom profile.
Extend the existing catalogue only for a demonstrated source gap.

## Analysis criteria

The first clinical candidate asks whether independently documented animal
identification or life stage is associated with a prespecified Irukandji
phenotype. Select the outcome and eligible analysis unit after feasibility
review, then freeze them at N1. Published molecular evidence can provide
context;
it enters an individual association only where provenance supports that link.

Start with species, location and documented clinical context. Add measured
venom characteristics, then genetic information only where the inputs and
sample size justify the comparison. Quantify incremental information against
the simpler model. Keep human-host interactions conditional under T06.

Before inference, resolve the following for the selected question:

- Identification must be sufficiently independent of the outcome. A species
  inferred from a syndrome cannot validate that same species-syndrome relation.
- Match the estimand to the linkage level. Specify the roles of delivered
  exposure, host factors, treatment timing, referral and reporting before
  choosing covariates; do not treat treatment as an ordinary baseline variable.
- Account for population/study clustering, repeated specimens and, for
  interspecies comparisons, shared ancestry. Relative venom abundances require
  an appropriate compositional treatment or justified absolute measurements.
- Plan missingness and identification-error sensitivity, multiplicity and
  complete reporting of null results. Case-only counts cannot establish
  incidence or risk per exposure.
- Separate development and evaluation by the biological units and sources
  relevant to the claim. Predictive work needs an adequate independent
  validation design; small exploratory series support narrower conclusions.

Use the existing [workflow](../../workflow.md),
[source-access policy](../../../research/source-access-ethics.md) and
[N0/N1 protocol](../../../research/novelty-priority-protocol.md). The chosen
clinical inputs must pass V01's applicable source, method and institutional
criteria, with actual-device acceptance where required. The animal evidence
needs its own source and method qualification. No methylation-specific gate or
optional model becomes a prerequisite for metadata feasibility work.

The [current model assessment](../../../research/model-selection-2026-11-28.md)
remains applicable: human regulatory models and predicted protein structures
do not establish animal venom activity or clinical effects. Qualify a model
only after a named consumer and independent reference justify it.
