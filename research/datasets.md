# Dataset inventory and qualification status

Updated 22 November 2026. Three initial Kabuki archives have now been
**downloaded and header checked**; see the [exact source
receipt](qualification/initial-source-receipt.md). That is a completed
access/format check, not admission to disease inference. The [rights
register](dataset-rights.md) distinguishes research reuse, distribution, hosting
and institutional status for each reviewed source. Sample/assay counts remain
distinct from independent affected participants.

1. Disease / material: Kabuki and CHARGE

   Public identifier: GSE97362

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE97362>

   Planned analysis: Kabuki DMP/DMR/pathway discovery

   Critical gate: Identify KMT2D molecular subset, source controls, overlap

2. Disease / material: Kabuki phenotypic cohort

   Public identifier: GSE116300

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE116300>

   Planned analysis: Kabuki replication

   Critical gate: KMT2D status, case eligibility, sample reuse

3. Disease / material: Kabuki EPIC

   Public identifier: GSE218186

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE218186>

   Planned analysis: Candidate independent platform replication

   Critical gate: 62 IDAT pairs transferred; seven source-labelled cases and 55
   controls, with independence/covariates still required

4. Disease / material: Sotos / Weaver

   Public identifier: GSE74432

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE74432>

   Planned analysis: NSD1/EZH2 cross-disease regions

   Critical gate: Verify variant/phenotype labels and controls

5. Disease / material: Sotos EPIC

   Public identifier: GSE191276

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191276>

   Planned analysis: Sotos external effect estimates

   Critical gate: Three cases, three individual controls, pooled DNA sample not
   individual

6. Disease / material: Sotos RNA

   Public identifier: GSE191274

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191274>

   Planned analysis: Expression validation

   Critical gate: Sample pairing to GSE191276 not assumed

7. Disease / material: TBRS/SETD2/ICF targeted

   Public identifier: GSE167230

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE167230>

   Planned analysis: Prior-art cross-disorder comparator

   Critical gate: Only seven newly deposited records; locate reused external
   cohorts

8. Disease / material: 7q11.23 deletion/duplication

   Public identifier: GSE66552

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE66552>

   Planned analysis: Dosage asymmetry comparison

   Critical gate: Molecular diagnoses and matching

9. Disease / material: SMARCA2-related Nicolaides–Baraitser

   Public identifier: GSE125367

   Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE125367>

   Planned analysis: Out-of-family validation

   Critical gate: Access and independent controls

10. Disease / material: ADNP methylation

    Public identifier: GSE152427

    Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152427>

    Planned analysis: Mutation-class epigenomics

    Critical gate: Qualified affected sample IDs

11. Disease / material: ADNP RNA

    Public identifier: GSE152421

    Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE152421>

    Planned analysis: Cross-modal test

    Critical gate: Reconcile participant pairing with GSE152427

12. Disease / material: AGS methylation

    Public identifier: GSE221644

    Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE221644>

    Planned analysis: Negative transfer test

    Critical gate: Interferon, tissue and cell composition

13. Disease / material: CHD2 / epilepsy

    Public identifier: GSE269416

    Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE269416>

    Planned analysis: Generalisation test

    Critical gate: Mixed diagnoses; stratification mandatory

14. Disease / material: C3 glomerulopathy RNA panel

    Public identifier: GSE261305

    Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE261305>

    Planned analysis: Complement disease mapping

    Critical gate: Not all individuals genetically confirmed

15. Disease / material: King cobra venom proteomics

    Public identifier: PXD003403

    Source:
    <https://proteomecentral.proteomexchange.org/cgi/GetDataset?ID=PXD003403>

    Planned analysis: Toxin-side complement model

    Critical gate: Venom source, not host response or quantitative exposure

16. Disease / material: Same-specimen technical array reference

    Public identifier: GSE86829 / GSE86831, SuperSeries GSE86833

    Source: <https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE86833>

    Planned analysis: Optional E1 450K–EPIC paired stress test

    Critical gate: Official RnBeads tutorial identifies same specimens; qualify
    five Guthrie-card pairs, individual GSM/file mapping and rights; not disease
    controls

The machine-readable rights/intake registers now record bounded source evidence.
The eventual admitted assay manifest must additionally include `open_raw`,
`open_processed`, `controlled`, `request_only`, `unknown` access classes;
third-party reuse permissions; each sample's `role` and provenance; exact
archive checksums; and flags for train/test contamination.

The optional technical reference lists a 677.4 MB SuperSeries raw archive. The
five paired labels and exact GSM candidates are in the [experiment
plan](experiment-publication-plan.md); the supporting primary source is the
[official RnBeads cross-platform
tutorial](https://www.rnbeads.org/materials/data/tutorial/cross_platform/tutorial.html).
This is repository/tutorial evidence, not a completed download or technical
validation. Public SeSAMe platform fixtures are separately recorded in the
[backend audit](methylation-backend-audit.md); a software fixture is not a
clinically independent replication cohort.

Wheeler DOI
[10.1186/s13072-025-00650-1](https://doi.org/10.1186/s13072-025-00650-1)
explicitly reuses Sotos GSE191276, TBRS GSE128801 and HESJAS GSE120428, and
introduces GSE299394 arrays and GSE301386 CUT&RUN. These relationships
materially constrain a generic NSD1/DNMT3A novelty claim. They are future source
leads, not admitted independent validation cohorts. Wheeler identifies GSE309381
as RNA-seq; its direct file inventory remains unverified. Do not add a modality
merely to increase a dataset count.

## Later Kabuki neural-model layer: RNA and histone ChIP, not DNA arrays

[Cuvertino et al., PLOS Genetics
2025](https://doi.org/10.1371/journal.pgen.1011608) provides a useful E6
discovery lead. The official indexed
[GSE289159](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE289159) record
identifies 23 RNA-seq assay records across iPSC, neuronal-progenitor and
cortical-neuron stages, a 5.5 MB processed gene-count file and raw SRA reads.
These are not 23 independent participants. The article also lists
[GSE289158](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE289158) for
its data; its companion epigenomic work is H3K4me1 ChIP-seq, but this
accession's direct GEO modality/file inventory was not retrieved successfully.
Do not mark it download-verified or count it as an additional methylation array
study.

The paper already tests histone–expression/enhancer relationships and
differentiation effects. Its main ChIP comparison has one affected line and one
control line in triplicate. A possible later use is testing frozen blood-derived
modules against an independently qualified cell-model layer, with explicit
donor, tissue and assay limitations. It is neither matched blood
methylation–expression validation nor a perturbation-rescue dataset. No files
from these two neural-model leads were downloaded, and neither is a P1
prerequisite.

## Current data/ethics decision

Use the [source-access and ethics register](source-access-ethics.md) as the
source of truth for public landing status, concrete archive types, original
sizes, no-login rules, separate downstream rights, and institutional
ethics/exemption decision gates. **GSE97362, GSE116300 and GSE218186 have passed
the explicitly bounded transfer/header checks.** No source has yet been accepted
for statistical disease inference. The ProteomeXchange record is released but
legacy FTP retrieval remains untested. Avoid unqualified republication of
rare-disease participant-level molecular data.

## Additional paired array reference and prior use

[GSE92580](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92580), with
450K subseries GSE92577 and EPIC subseries GSE92579, supplies nine fresh-frozen
and three FFPE cross-platform specimen pairs. Additional FFPE records paired
with the first nine tumours address a different preservation comparison. The
independent participant count has not been established here. It is technical
evidence, not a whole-blood control cohort. The listed SuperSeries raw size is
789.5 MB; no transfer is claimed.

Cheung already jointly reanalysed GSE86833 and GSE92580. The [platform
review](platform-comparison-review.md) documents this and the approval-required
Drakenstein three-platform study. Prior work also reused GSE97362 in the
Multi-State Epigenetic Pacemaker; inclusion of its affected Kabuki subset is
unresolved. See the [explicit literature edges](literature/README.md), not an
assumption that an accession has never been modelled.

## Initial ontology crosswalk

The [five-condition crosswalk](registries/initial-disease-crosswalk.tsv) and
[reference receipt](qualification/ontology-source-receipt.md) now bind active
MONDO/OMIM/gene assertions to actual verified reference bytes. Sotos uses active
MONDO:0019349; MONDO:0007299 is obsolete. Kabuki KMT2D and KDM6A are distinct
subtypes, and the broad ORPHA:2322 identifier is not an exact subtype mapping.
Disease annotation coverage does not create observed HPO phenotypes for a
sample.

## Newly checked DNMT3A and chromatin leads

1. Source: GSE128801

   Public material checked: 12 blood 450K records; listed IDAT 282.1 MB, beta
   27.3 MB and intensities 29.7 MB

   Eligibility limit: Related TBRS pedigree, including four affected children
   and a mosaic father; not 12 independent affected people. The paper's 15
   unrelated EPIC cases are not in this 12-record series

2. Source: GSE120428

   Public material checked: 13 EPIC assays; listed IDAT 342.5 MB

   Eligibility limit: Mixed blood/fibroblasts, repeats,
   HESJAS/DNMT3A-overgrowth/PCNT comparators and controls. The same paper's
   human exome/RNA/RRBS/ChIP data are controlled EGA sources, excluded from
   no-application intake

3. Source: GSE301386

   Public material checked: 15 WT H1/WA01 CUT&RUN assays; archive listed 1.0G,
   sample bigWig tracks and SRA links

   Eligibility limit: Three labelled replicates per
   IgG/H3K4me1/H3K4me3/H3K27me3/H2AK119ub condition. Wild-type chromatin
   reference, not mutant rescue or patient methylation

No raw archives/sequences from these three additional leads were transferred.
Exact sources and per-artifact rights are recorded in the [29-accession
register](dataset-rights.md). GEO archive names alone do not establish that a
RAW.tar contains sequencing reads.

## Additional measurements and cohort reuse — 24 November review

Use the [analytical gap and contribution
review](experiment-publication-plan.md#24-november-2026--analytical-gap-and-contribution-review-pre-n1)
to route new assays on old people as paired/repeated or complementary evidence
rather than independent participants. These are bounded source leads; do not
silently add them to the historical 29-accession rights register or 341-assay
admitted-candidate inventory. T01.01b receives them into the machine-readable
rights/edge registers when their actual file/use and population roles are
verified.

1. Source:
   [GSE199836](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE199836),
   [Lee/Ochoa 2022](https://doi.org/10.2217/epi-2021-0521)

   Additional material / actual source evidence: 49 reported targeted bisulfite
   sequencing assays: 10 KMT2D, 10 KMT2B, 29 controls. Study states FASTQ,
   coverage and selected DMR results are public

   Potential use and hold: Not the Infinium EPIC array. Some KMT2D participants
   described previously; resolve source joins/overlap, native controls, full
   coverage/build and rights. Preserve molecularly eligible cases unless
   outcome-blind exclusion justified. Conditional E3/E4

2. Source: [2023 Kabuki PBMC study](https://doi.org/10.1093/hmg/ddad059)

   Additional material / actual source evidence: 33 affected and 36 controls
   reported, new RNA-seq and H3K4 ChIP, reused GSE116300; data availability says
   request-only

   Potential use and hold: Already integrates molecular layers; controls include
   siblings/parents. No open new-data accession verified and no request;
   published aggregate mechanistic comparator only

3. Source:
   [GSE183627](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE183627)

   Additional material / actual source evidence: Official GEO metadata lists
   organoid RNA, CUT&Tag, single-cell RNA/ATAC; explicitly says raw data not
   submitted for privacy

   Potential use and hold: Public processed source lead only, no raw access
   assumption or request. Verify exact publication link, allowed files, cell
   line/clone and tissue/condition before model corroboration

4. Source:
   [GSE302350](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE302350),
   [Golden](https://doi.org/10.1080/28361512.2025.2599802)

   Additional material / actual source evidence: Article explicitly deposits
   organoid multiome data and supplies [analysis
   code](https://github.com/CReM-BU/KMT2D_Organoids); direct official listing
   inaccessible on this review

   Potential use and hold: Article-declared source lead, not independently
   verified file access. Engineered cell models, not new patient methylation
   controls; verify donor/clone/time/assay. Use only for a specified frozen
   mechanistic question

5. Source: [Wang et al. 2026](https://doi.org/10.1016/j.ajhg.2026.04.010)

   Additional material / actual source evidence: Reported array and long-read
   data from 110 KMT2D-variant individuals and 854 controls; exact open
   accession and raw/access terms not recovered

   Potential use and hold: Major prior art and potential additional-data source.
   No implied open access or new independent participant count; monitor exact
   data availability and cohort crosswalk before use

GSE218186 IC2 is not in the open raw deposit; [source sample processing
metadata](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSM6736255)
explicitly attributes nonrelease to ethical constraints, refining the earlier
article-only uncertainty. Use only eligible IC1 raw assays separately from
reused GSE97362 and IC2. No new human assay matrix or sequence download in this
review.

The Sotos exact-title 6-link and ADNP naming-mismatch audit is recorded once in
the [gap
review](experiment-publication-plan.md#executed-public-metadata-pairing-audit-aggregate-only).
These are source-record observations, not participant admission.
