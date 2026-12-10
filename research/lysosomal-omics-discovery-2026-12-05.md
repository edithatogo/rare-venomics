# Human lysosomal disorder omics: bounded discovery inventory (2026-12-05)

Owner: T01.01b (rare disease stream), with T08 metadata catalogue and conditional T03/T05 consumers. This is a source-screening addendum, not an N1 freeze, scientific admission, download receipt, new standalone scientific track, or change to Kabuki priority. Source review date: 2026-12-05 Australia/Brisbane. No raw human data fetched, committed, or uploaded.

## Access and rights

Record independently: metadata visibility; raw and processed file availability; research-use basis; exact licence/third-party notices; redistribution and hosted-execution decision; institutional classification; biological eligibility. Public deposition provides affirmative evidence for ordinary secondary use under [NCBI policy](https://www.ncbi.nlm.nih.gov/home/about/policies/) and [GEO disclaimer](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html); do not require private consent records routinely. Third-party restrictions and institutional decisions remain separate. CC BY 4.0 permits reuse/adaptation/distribution subject to attribution, licence link and change indication; it does not settle privacy, ethical review or a third party's rights. No human-level file is cleared for public mirroring by this note. Use the existing [rights register](dataset-rights.md), [hosting rules](resources-hosting-reuse.md) and [T01 specification](../conductor/tracks/t01-sources/spec.md) before intake.

Evidence codes: R = repository record or file listing inspected this turn; P = publication/access statement inspected; I = secondary index inspected; L = lead from initial discussion, requires primary re-verification. "Public" is declared access, not observed transfer; "open CC BY" is explicit dataset-level licence. Unknown is not prohibition. Each identifier is a record, not an independent cohort. No exact molecular file hashes have been calculated here.

## Patient specimens and patient-derived models

| Disease / gene | Modality and material | Source | Availability / evidence / limitations |
| --- | --- | --- | --- |
| Gaucher I/III (GBA1) | Expression arrays, fibroblasts | [GSE21899](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE21899) | L; reported 5+5 cases, 4 controls; recheck file inventory, diagnosis and independence |
| Gaucher and NPC (GBA1, NPC1/2) | Expression arrays, fibroblasts | [GSE124283](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE124283); [paper](https://doi.org/10.1038/s41598-019-42584-1) | R/P; 5 GD, 20 NPC, 20 controls, raw IDAT TAR 229.7 MB and processed sample tables listed; authors state unrestricted data availability. Expression IDATs are NOT methylation IDATs. |
| NPC | RNA-seq / natural history | [phs002392.v1.p1](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002392.v1.p1) | L; controlled access; no acquisition |
| NPC1 | RNA-seq, untreated/fingolimod fibroblasts | [GSE351603](https://www.omicsdi.org/dataset/geo/GSE351603) | I; one affected and one control donor, treatment/replication not independent patients; recheck GEO/SRA files |
| ASMD A (SMPD1) | Fibroblast RNA-seq / sphingomyelin loading | [GSE199194](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE199194) | L; recheck raw/processed files and experimental arms |
| ASMD B (SMPD1) | Hepatic organoid transcriptomics | [GSE236213](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE236213) | L; recheck patient-derived vs engineered lines |
| Fabry (GLA) | Renal compartment RNA-seq / ERT | [GSE178947](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE178947) | L; reported partially open, raw controlled; check exact files, pairing and ERT |
| Fabry (GLA) | Serum miRNA | [GSE275830](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE275830) | L; reported 19 patients/20 controls; RNA, not DNA methylation |
| Fabry (GLA) | Urinary-cell proteomics | [PXD007081](https://www.ebi.ac.uk/pride/archive/projects/PXD007081) | L; qualify PRIDE metadata/files |
| MPS I (IDUA) | iPSC-derived neural stem-cell expression | [GSE111906](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE111906) | L; verify severity and donor links |
| MPS I, II, IIIA, IIIB, IIIC, IIID, IVA, IVB, VI, VII, IX (IDUA, IDS, SGSH, NAGLU, HGSNAT, GNS, GALNS, GLB1, ARSB, GUSB, HYAL1) | Fibroblast RNA-seq | [PRJNA562649](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA562649); [study](https://doi.org/10.1007/s11011-020-00614-2) | P; raw RNA-seq in SRA per paper; Coriell lines; do not infer n from replicates. Several publications reuse same source. |
| Tay–Sachs (HEXA) | Fibroblast expression / mTOR | [GSE184906](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE184906) | L; verify study design, raw/processed data |
| Cystinosis (CTNS) | Renal proximal tubular cells and fibroblast expression | [GSE190500](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE190500) | L; verify cell identity and platform |
| CLN3 | Lysosome-specific PBMC metabolomics, associated protein/cell-model assays | [Zenodo 14827155 v3](https://doi.org/10.5281/zenodo.14827155), [PXD052082](https://www.ebi.ac.uk/pride/archive/projects/PXD052082) | R (Zenodo)/L (PXD); explicit CC BY 4.0 on Zenodo, 3.3 GB, Metabolomic_Fig4.zip 2.0 GB and quantification workbook listed. Separate PBMC and cell model assays; verify sample pairing/overlap with PXD. |
| CLN3 | Patient-derived cortical-neuron proteomics, isogenic correction | [PXD032191](https://www.ebi.ac.uk/pride/archive/projects/PXD032191) | L; verify lines, correction and files |
| Mucolipidosis II (GNPTAB) | Clinical proteomics | [PXD060270](https://www.ebi.ac.uk/pride/archive/projects/PXD060270) | L; reported 3 cases; verify control design |
| Pompe (GAA) | Urine metabolomics | [ST005246](https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID=ST005246) | I, GNPS dataset index confirms untreated human urine study; primary files/terms pending |
| Pompe (GAA) | Plasma lipidomics | [ST005247](https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID=ST005247) | I, GNPS dataset index confirms untreated human plasma study; verify overlap with urine |
| Pompe (GAA) | Muscle snRNA-seq/spatial GeoMx (2024), muscle bulk RNA-seq/proteomics (2026) | Publication leads: Decoding the muscle transcriptome of patients with late-onset Pompe disease; Identifying regulatory muscle processes in infantile and adult Pompe patients | L; reported author request, not open data; locate DOI and exact access statements |
| Alpha-mannosidosis (MAN2B1) | Urinary oligosaccharides, genotypes, residual enzyme | [Figshare 29514059](https://doi.org/10.6084/m9.figshare.29514059) | L; targeted biochemistry/glycomics, confirm file availability/licence |
| CLN2 (TPP1) | CSF metabolomics | [PMID 30323181](https://pubmed.ncbi.nlm.nih.gov/30323181/) | L; availability of full data unconfirmed |
| Gaucher II (GBA1) | iPSC macrophage expression arrays, C5a perturbation | [GSE183484](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE183484) | R; raw CEL/CHP 10.5 MB TAR + processed tables listed; single patient line and replicates, not cohort |
| GBA1-associated neurodegeneration | scRNA-seq, iPSC midbrain organoids, L444P and E326K with corrected controls | [GSE198033](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE198033) | R; public study; verify file inventory, donor origin and whether actual GD or PD; separate comparator/model stratum |

## Engineered human models (not patient observations)

| Source | Scope | Availability |
| --- | --- | --- |
| [PXD049336](https://proteomecentral.proteomexchange.org/cgi/GetDataset?ID=PXD049336), MSV000094201, MSV000095985, [Zenodo 13905094 v0.1](https://doi.org/10.5281/zenodo.13905094) | nMOST proteome/lipidome of >24 HeLa lysosomal disease mutants; primary and secondary storage | R for Zenodo; 64.1 MB record with processed XLSX matrices; newer version exists, pin reviewed revision and explicit licence; PXD/MSV links L until verified. Do not count repository aliases as independent experiments. |
| [Zenodo 17296003 v2](https://doi.org/10.5281/zenodo.17296003), [explorer](https://wren.hms.harvard.edu/ProteomeLSDNeuron/) | 23 LSD-gene hESC knockout toolkit, induced cortical-like and dopaminergic-like neurons; proteomics, lipidomics and imaging | R, public 3.8 GB; XLSX, RData, lipidomics README listed. Explicit licence not visible in inspected text; confirm via record API. Original preprint [10.1101/2025.10.08.681047](https://doi.org/10.1101/2025.10.08.681047). Retrieve verified gene list from key resource table, do not treat engineered knockouts as patients. |
| [PXD029618](https://www.ebi.ac.uk/pride/archive/projects/PXD029618) | GLA-deficient podocyte proteomics | L; verify files and perturbation |
| [ST004217](https://www.metabolomicsworkbench.org/data/DRCCMetadata.php?Mode=Study&StudyID=ST004217) | ASAH1-deficient human cellular lipidomics (Farber lead) | L; verify species, design and accession |

## Methylation-specific screening

| Disease | Evidence | Decision |
| --- | --- | --- |
| Fabry (clinical) | [Di Risi et al., Methylome Profiling in Fabry Disease in Clinical Practice: A Proof of Concept](https://doi.org/10.3390/ijms232012110), 11 October 2022, PMID 36292965. Whole blood EPIC array: five male cases with GLA c.901C>G (p.Arg301Gly) and four unaffected male relatives, RnBeads on IDATs; global profile did not separate cases from unaffected. | P; [full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC9602470/), data available from corresponding author Lorenzo Chiariotti (published correspondence address in article; affiliation University of Naples Federico II / CEINGE; [ORCID](https://orcid.org/0000-0001-6097-4171)). Not open IDATs or beta matrix; no contact made. |
| Fabry (mechanistic cell model) | [Shen et al., Dysregulated DNA methylation in the pathogenesis of Fabry disease](https://doi.org/10.1016/j.ymgmr.2022.100919), 26 September 2022, PMID 36186841. Isogenic patient-derived endothelial models, EPIC 865,859 probes (793,793 after study QC), RNA-seq, targeted bisulfite pyrosequencing, targeted Gb3/methionine-cycle metabolite measurements, genetic rescue and chemical perturbations. | P; [full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC9519376/), article's data availability is on request. Not an independent patient cohort; distinguish cultured-cell replicate, perturbation, line and donor. No open raw accession established. No contact made. |
| MPS IIIB/IVA | [Evidence of epigenetic landscape shifts](https://doi.org/10.1038/s41598-024-54626-4), 2024. Global 5mC and histone marks measured by immunofluorescence in patient fibroblasts. | P; not a genome-wide CpG-resolution methylome; not a limma/SeSAMe intake. |
| Cystinosis | [GSE293586](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE293586), 2025 kidney methylation array | R; Mus musculus, exclude from primary human analysis; comparative hypothesis only. |
| NPC, Gaucher, Pompe and other LSDs | [2025 review](https://doi.org/10.3389/fgene.2025.1679497), targeted methylation/miRNA/chromatin findings | P; no open primary human CpG-level cohort established in this bounded search. Absence not proven. |
| Acquired lysosomal dysfunction | [GSE135751](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE135751) superseries, including [GSE135742](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE135742), PD appendix/brain targeted methylation of 521 autophagy-lysosomal pathway genes, RNA-seq and chromatin assays | R; comparator only; distinguish human and animal subseries, targeted vs genome-wide, and count subseries overlap. |
| Non-lysosomal metabolic stress | [GSE179847](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE179847), longitudinal human EPIC fibroblasts (479 assays, 6 healthy and 3 SURF1 donors), paired RNA-seq GSE179848 | R; comparator only, repeated measurements; verify treatment/culture time and pairing. |
| GBA1/PD | [FOUNDIN-PD](https://www.foundinpd.org/) / [PPMI](https://www.ppmi-info.org/access-dataspecimens/download-data), iPSC multiomics including methylation | P; public summary portal registration, individual data governed; not primary GD. |
| GBA1/PD | [GSE273511](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE273511); [study](https://pmc.ncbi.nlm.nih.gov/articles/PMC12825421/) | P; chromatin accessibility, NOT methylation. Public study data stated, validate actual file list. |

## Fabry data-access feasibility (follow-up 5 December 2026)

The two 2022 studies are complementary, not independent replications of the same tissue or population. Di Risi and Chiariotti also published a [2021 review](https://doi.org/10.1186/s13148-021-01019-3). [Singh, Santosh and Ramaswami (2025)](https://doi.org/10.3390/cimb47100855) synthesise Fabry epigenetic/genetic modifier studies, including X inactivation, and should be mapped at N0. No claim of novelty or an exhaustive search. The Shen study's 21 methylation/expression-overlap genes and COL4A1/COL4A2 findings are prior art, not atlas results.

Potential request to clinical-study corresponding author (no correspondence sent): de-identified paired red/green IDATs, platform manifest/revision and array sample sheet, age/sex, relatedness blocks without identities, tissue and processing batch, blood-cell counts/composition where available, variant, ERT/chaperone exposure, clinical phenotype at sampling, RnBeads code/QC and any later cohorts. Request only what existing permissions permit; establish access, consent/secondary-use and redistribution conditions separately. Small all-male related-control cohort is a pilot only; no clinical classifier or validation claim.

Potential request to Shen study investigators: IDATs, RNA-seq counts/raw access as permitted, sample-level intervention and line/replicate/pairing map, treatment and control design, targeted metabolite tables and preprocessing/QC scripts. Test whether correction-related methylation changes map to expression changes and prioritised mechanisms with explicitly separate model and blood analyses, not pooled samples. Record rights and institutional route before use. Neither data-request route blocks Kabuki work. No author contact, data transfer, clinical analysis or raw-file receipt.

## Additional discovery sources

- Aggregate discovery: [OmicsDI](https://www.omicsdi.org/help/api) and [DataCite](https://support.datacite.org/docs/rest-api).
- Primary functional genomics: GEO, SRA, BioProject, ENA, BioStudies/ArrayExpress, Expression Atlas, DDBJ.
- Proteomics: PRIDE/ProteomeXchange, MassIVE/GNPS, jPOST, PeptideAtlas.
- Metabolomics/lipidomics: MetaboLights, Metabolomics Workbench, GNPS, LIPID MAPS (reference, not necessarily cohort), GlycoPOST for glycomics.
- Single-cell/spatial: CELLxGENE Discover/Census, Human Cell Atlas, Single Cell Portal, scMethBank as an additional epigenomics lead.
- General research data: Zenodo, Figshare, Dryad, Dataverse, OSF, institutional repositories.
- Genomics/controlled sources: ClinVar, gnomAD, MaveDB (reference/functional evidence, not clinical cohorts); dbGaP, EGA, GREGoR, RD-Connect (metadata discovery only without authorization). Search phenotype-specific controlled records; do not claim any cohort is open.
- Literature edges: PubMed, Europe PMC, Crossref, OpenAlex; search article supplements and data-availability statements. The 65-IEM plasma/fibroblast metabolomics resource is a lead requiring study identity and LSD subset verification.

Use the existing shared [Searchright](https://github.com/edithatogo/searchright) evidence-search kernel for systematic discovery once qualified. The proposed companion provider and downstream contract is staged in [Searchright PR #852](https://github.com/edithatogo/searchright/pull/852); no consumer pin or runtime support is yet claimed. Retain local Rust catalogue as source verification and ingestion owner, not a competing search runtime. Phase 1: metadata-only OmicsDI, GEO/SRA/BioProject, PRIDE and DataCite, then Zenodo and Workbench; extend one provider only when its incremental recall warrants it. Record native queries, synonyms (MONDO/ORPHA/OMIM, gene/enzyme, obsolete eponyms, variants where justified), human taxonomy, modalities (including DNA methylation, methylome, 5mC, 5hmC, bisulfite, EPIC, HM450, IDAT, ATAC, ChIP, spatial), dates, pagination, coverage, exact response hashes and failures. Screen broad hits before filtering: human models, nonhuman comparators and primary disease remain separate; miRNA and histone modifications are not DNA methylation. Do not count aggregator aliases, superseries, articles, assay replicates or shared donors as new datasets/patients.

## Existing metadata catalogue first run input

The [scoped 22-accession input](registries/lysosomal-discovery-seeds-2026-12-05.json) is separate from the canonical reviewed rights register. It uses the existing `--registry` contract: `datasets[].accession` only; additional hints are screening context, not accepted rights or assay metadata. In-chat structural check verified 22 unique GSE/PXD-format IDs, 17 primary leads and 5 comparators; all held. Unsupported BioProject, Zenodo, Workbench and Figshare IDs are separated from the current CLI input. The actual metadata receipt remains pending.

Use the existing Rust tool, no new adapter or raw downloads:

```sh
cargo +1.95.0 run --locked --manifest-path tools/catalogue/Cargo.toml -- \
  --registry research/registries/lysosomal-discovery-seeds-2026-12-05.json \
  --out data/bronze/lysosomal-catalogue-2026-12-05 \
  --cache data/bronze/catalogue-responses
```

This is a proposed invocation checked against current source, not an execution claim. Preserve the existing cache and inspect safe output allowlists before any public metadata projection. The input includes public leads only and no original samples; exact source records and terms remain unqualified.

## Next bounded increments (T01.01b / T08; not yet executed)

1. Preserve a versioned query manifest and run source discovery under existing native-query/translation-loss and provenance contracts. Benchmark recall against known seeds, report unknown coverage and failed sources rather than declaring a negative result; include methylation-focused and non-LSD comparator searches.
2. Resolve primary accessions, file inventory, licences and restrictions via official APIs; deduplicate dataset/report/assay/line/donor relationships, never infer private participant identity.
3. Prioritise GSE124283, PRJNA562649, CLN3 LysoIP, nMOST and neuronal toolkit for bounded source qualification; add patient tissue cohorts after evidence. Reuse existing metadata-only catalogue and medallion contracts; no clinical inference or public raw mirror.
4. Only after admission, N0/N1 and modality-specific numerical qualification, evaluate shared lysosomal-response signatures, negative non-LSD metabolic controls, genotype/tissue effects and independent patient validation. Separate engineered cell effects from clinical cohorts; cross-modal fusion requires actual matching or defensible study-level estimands, not assumed sample pairing.
5. If no eligible open primary human methylome is found, report the evidence gap, keep Fabry author-request record and consider a separately authorised data-access collaboration. Do not disrupt the existing Kabuki critical path or activate a new wet-lab programme.

## Limitations

This is a bounded search and documentation increment. Some primary NCBI pages returned browser challenges on recheck; Zenodo licence metadata for two model records was not visible in retrieved text. Retain L and I states until resolved. No exhaustive systematic queries, API search receipt, file download, privacy clearance, independent participant counts, institutional decision, or scientific inference claimed. No strict native hook/CI receipt in this chat; PR staging must receive existing checks before merge.
