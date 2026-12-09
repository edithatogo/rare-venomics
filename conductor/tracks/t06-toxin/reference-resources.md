# T06 cross-condition clinical reference resources — planning assessment

Reviewed 6 December 2026 for
[issue #117](https://github.com/edithatogo/rare-venomics/issues/117). Owner
requests inclusion of **every previously proposed resource** in the assessment,
including taxon-specific sources and the full ClinPGx ecosystem, not
implementation of the resources now. This is a literature/landing-page and
documentation review, not a systematic source census, actual data acquisition,
clinical admission, software installation or verified licensing of data files.
Use existing T08 source receipts, T01 human annotation conventions, V01 clinical
records/outcomes and V02 taxonomy/reference ownership. Do not fork, mirror or
create a second source catalogue. Assess each source independently; retain
unavailable/rights-held/overlapping sources in the inventory with an explicit
disposition. Only implement a receiver for a named admitted consumer after
separate approval to proceed with implementation. This document is the source
plan for `T06.toxicology_sources`; the existing milestone graph remains the
scheduler.

## A. ClinPGx/PharmGKB ecosystem

The [ClinPGx overview](https://www.clinpgx.org/page/overview) and [29 July 2025
launch announcement](https://blog.clinpgx.org/pharmgkb-is-now-clinpgx/) identify
PharmGKB, CPIC and PharmCAT as the founding projects. ClinPGx replaced the
PharmGKB website; retain legacy PharmGKB IDs as provenance, not a second
independent data source. PharmVar, ClinGen, ClinVar, CIViC, DPWG and regulatory
agencies are related/interoperable sources, not all the same organisation.
[PharmCAT documentation](https://pharmcat.clinpgx.org/) confirms legacy
code/distribution names remain. The [4 March 2026 CPIC API
notice](https://blog.clinpgx.org/updates-to-the-cpic-database-and-api/) says
CPIC's database releases and API remain distinct technical surfaces despite the
portal integration; schema naming changes may affect consumers.

| Resource / primary documentation | Actual contribution | Planned use and insight | Key boundary |
| --- | --- | --- | --- |
| [ClinPGx curated evidence](https://www.clinpgx.org/page/pgkbOverview) | Individual study variant annotations; summary annotations (formerly clinical annotations); clinical guidelines; regulatory labels; VIP gene summaries; drug-centred pathways. | Separate individual study evidence from aggregated assertions; compare reported human adverse reactions and evidence strength across clinical conditions. | Preserve study, phenotype, allele, evidence level and uncertainty. Summary and its underlying papers are dependent, not replicate observations. |
| [ClinPGx pharmacogene tables](https://www.clinpgx.org/page/pgxGeneRef) | Allele definitions, functional assignments, phenotype and diplotype–phenotype tables, frequency tables, identifiers, example CDS tables and workflow diagrams. | Human reference nomenclature, genotype–phenotype reproducibility, population coverage and reporting conventions; compare with rare-disease functional classifications. | Predicted function differs from observed phenotype. CDS examples are not approved local clinical rules. Population grouping is not personal ancestry or a disease risk estimate. |
| [ClinPGx API](https://api-beta.clinpgx.org/), [downloads](https://www.clinpgx.org/downloads), [data usage policy](https://www.clinpgx.org/page/dataUsagePolicy) | REST JSON for annotations and reference entities; bulk release archives reported by [KG-Registry](https://kghub.org/kg-registry/resource/clinpgx/clinpgx.html). The beta API documents changing contracts and rate limits. | Prefer a versioned, rights-cleared small release or existing source metadata references to a live integration. Use a dated source manifest and reconcile legacy IDs; later test actual schema/coverage for named human PGx consumer. | Direct downloads/terms pages were JavaScript-only in this review; registry reports CC BY-SA 4.0 for certain archives, not verified here for exact bytes. Verify data usage and share-alike obligations before retrieval/redistribution; no calls, notification to provider or automated collection now. |
| [PharmCAT](https://pharmcat.clinpgx.org/), [v3.4.0 release](https://github.com/PharmGKB/PharmCAT/releases/tag/v3.4.0) | VCF preprocessing, named allele/diplotype matching, phenotype interpretation, HTML and structured JSON reports, upstream research frequency tooling. | Pinned upstream executable as an independently checked human PGx reference; supported extension via documented external allele definitions and outside calls. | Software MPL-2.0 is not the licence of each bundled data source. No fork, port, wrapper until actual need, or treating custom definitions as clinically validated. Complex structural alleles, phasing, missingness and outside-call provenance remain separate. |
| [CPIC](https://cpicpgx.org/), [CPIC API](https://api.cpicpgx.org/) | Peer-reviewed guidelines and structured gene–drug actionability/function/phenotype tables. | Compare validated adverse-drug-response evidence with underlying annotations and guideline version; benchmark clinical interpretation without reproducing prescribing rules. | CPIC source and ClinPGx reuse are not independent clinical outcomes. Guideline actionability differs from association strength. Confirm release, schema and terms. |
| [PharmDOG and GSI](https://www.clinpgx.org/explore/tools) | PharmDOG (formerly DDRx) focuses on actionable guidance, accepts entered results and supports prioritisation of sources; GSI compares genotype-based guidance. Launch notes describe CYP2D6 phenoconversion and user-supplied phenotypes in PharmDOG. | Manual reference for presentation, source disagreement and the distinction between inherited and observed functional phenotype, using invented cases if later qualified. | Not a second caller, not an automation target, not a hosted personal genotype upload or clinical deployment. |
| [PharmVar](https://www.pharmvar.org/), [downloads](https://www.pharmvar.org/download), [API documentation](https://www.pharmvar.org/documentation) | Versioned pharmacogene haplotype and allele definitions, provenance and reference mappings; downloads and key-requiring beta API. | Independently verify human allele definitions/names and reference-build mappings; distinguish caller representation from a clinically asserted functional interpretation. | Structural/rearrangement definitions can be absent from downloads. Do not assume all definitions or frequency estimates are interchangeable. No key requested. |
| [DPWG and FDA guidance sources](https://www.clinpgx.org/page/prescribingSources) | Distinct guideline and regulatory-label sources curated by ClinPGx; FDA includes its table of pharmacogenetic associations. | Study differences in evidence requirements, label language, and interpretation of established safety associations. | Distinct authorities, not independent experimental replication; no rule execution or prescribing recommendations. |
| [ClinGen](https://clinicalgenome.org/), [ClinVar](https://www.ncbi.nlm.nih.gov/clinvar/docs/help/) | Gene/variant validity and classification frameworks; public submitted variant–condition assertions with review status and conflicts. ClinPGx is a ClinGen affiliate. | Reconcile evidence classes, condition-specific assertions and rare disease/PGx overlap; retain submitter, assertion date, review status, identifiers and conflicts. | Pathogenicity for a Mendelian condition is not an exposure-specific effect. A drug-response assertion is not a susceptibility estimate. Reuse T01 human reference ownership. |
| [CIViC](https://civicdb.org/), [ClinPGx overview](https://www.clinpgx.org/page/overview) | Related clinical cancer variant evidence resource and planned interoperability partner. | Compare evidence representation for human therapeutic safety and variant interpretation when a relevant clinical overlap is documented. | Somatic tumour and germline patient context must remain separate; no oncology-specific implementation in this track. |
| [ClinPGx education and focus views](https://www.clinpgx.org/explore/tools), [portal](https://www.clinpgx.org/) | Educational materials, exercises, and focused clinical views (including paediatrics reported by [Rutgers](https://www.libraries.rutgers.edu/databases/clinpgx)). | Reference for transparent reporting and identifying age-specific limitations of established human evidence. | Not an independent data source; do not assume paediatric generalisability or complete age-specific evidence. |

## B. All previously proposed toxicology, venom and cross-condition references

The [CTD 2027 update](https://doi.org/10.1093/nar/gkag1041) was published 23
October 2026. The [VenomZone resource
survey](https://venomzone.expasy.org/10897) and [2025 VenomsBase vision
paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259279/) document multiple
complementary and overlapping reference sources with differing curation
standards. Include each source, but restrict contemplated use to
clinical/public-health evidence review, source citations, taxonomic
identification, observed clinical outcomes and human medical genetics. No toxin
sequence/structure acquisition, target linkage dataset, toxic potency ranking,
mechanistic prediction, design/optimisation, or novel exposure experiments. A
documented resource can remain in the plan even when its available content is
outside this use boundary.

| Resource / evidence | What it provides | Planned incorporation and question | Limit or disposition |
| --- | --- | --- | --- |
| [Comparative Toxicogenomics Database (CTD)](https://doi.org/10.1093/nar/gkag1041), [NIEHS catalogue](https://catalog.data.gov/dataset/comparative-toxicogenomics-database-ctd) | Curated and integrated environmental exposure, genetic/biological, phenotype and disease literature associations; includes inferred relationships. | T06/T08 source-linked clinical exposure/disease evidence and literature metadata; assess which human conditions and clinical endpoints have published evidence, with separate curation/inference status. | Direct CTD terms could not be retrieved in this review; hold acquisition/redistribution. Exposure-responsive expression is not inherited susceptibility; no mechanistic/target network integration. |
| [T3DB](https://www.t3db.org/), [terms](https://www.t3db.ca/downloads) | Toxicological reference cards with chemical identifiers, synonyms, clinical information and citations, among other biological annotations. | Include all planned source assessment: V01/T08 compare clinical naming, exposure category and cited clinical literature with CTD and existing references. | Limit to clinical reference metadata; exclude target/mechanism/structure/sequence datasets and toxicity rankings. Commercial reuse/redistribution requires explicit permission according to its downloads page. |
| [UniProt Tox-Prot](https://www.uniprot.org/help/Toxins) | Reviewed animal venom-protein annotations within Swiss-Prot, covering multiple taxa. | V02-owned source/reference identity, taxonomy and publication reconciliation; distinguish literature claims from observed patient exposure. Reuse existing UniProt convention, not a new data owner. | No sequence payload, molecular interaction or activity data integration. Annotation is not a clinical outcome or proof of species identification. Verify version and licence for any permitted metadata. |
| [VenomZone](https://venomzone.expasy.org/), [resource survey](https://venomzone.expasy.org/10897) | Taxonomy-oriented portal and curated literature/resource index, linked to Tox-Prot. | V02 review coverage across taxa, reconcile taxonomic names and cited sources used in published clinical case reports; document overlapping reference coverage. | Portal and Tox-Prot links are not independent evidence. No biological activity or target data joins. |
| [ConoServer](https://www.conoserver.org/), [resource survey](https://venomzone.expasy.org/10897) | Specialist cone snail reference database. | V02 include species/name and bibliographic metadata assessment for marine exposure identification and completeness of clinical literature. | Live availability/terms not independently verified; published resource description only. No molecular data or prediction tools. |
| [ArachnoServer](https://arachnoserver.qfab.org/), [resource survey](https://venomzone.expasy.org/10897) | Specialist spider reference database. | V02 include species/name and publication reference assessment for comparing evidence completeness and attribution of spider exposures. | Live availability/terms not independently verified; no molecular data or prediction tools. Taxonomic attribution must remain graded. |
| [VenomsBase vision](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259279/) | Proposed cross-taxon FAIR knowledgebase and harmonisation initiative. | Assess interoperability, taxonomy, metadata and provenance conventions; compare proposed standards with current V02 source receipts. | Vision paper is not proof of a deployed database/API. Track availability through literature review; no new service. |
| [IUPHAR/BPS Guide to Pharmacology](https://www.guidetopharmacology.org/), [data documentation](https://www.guidetopharmacology.org/download.jsp) | Expert-curated pharmacological reference with stable drug identifiers and literature, among other data. | T06 human therapeutic-drug naming and literature-reference reconciliation, ordinary clinical medication context only. | Database ODbL; contents CC BY-SA 4.0 per publisher. No venom/chemical target, binding, activity or interaction data integration. |
| [ClinVar](https://www.ncbi.nlm.nih.gov/clinvar/) | Human variant–condition classifications and clinical assertions. | Use A's shared reference owner for human rare-disease/PGx comparison; no duplicate source. | Not exposure-specific causal evidence; retain conflicts and ascertainment. |
| [gnomAD](https://gnomad.broadinstitute.org/) | Population reference allele frequencies and genomic coverage. | T01/T06 assess representation and frequency context for established human pharmacogenetic variants and rare-disease assertions. | Coverage, ancestry grouping and ascertainment limitations; no individual ancestry inference, prevalence extrapolation or individual-level data. Verify current release and terms. |
| [Open TG-GATEs primary report](https://doi.org/10.1093/nar/gku955), [archive identifier](https://doi.org/10.18908/lsdba.nbdc00954-01-000), [availability registry](https://kghub.org/kg-registry/resource/open-tggates/open-tggates.html) | Existing experimental expression and conventional toxicology observations in human/rat cell and animal studies, primarily drug-related. | T06/T05 catalogue study-design metadata for human therapeutic safety benchmark feasibility and interpretive differences between measured expression and germline genotype. Use existing VenomSeq and method owners; no new model. | Registry reports original site offline in October 2026 and archived copies; original site/archive/terms not directly validated. No experimental payload acquisition or cross-species exposure/potency prediction. No clinical outcome inference from nonhuman or in-vitro evidence. |
| [PharmCAT](https://pharmcat.clinpgx.org/), [ClinPGx](https://www.clinpgx.org/), [PharmVar](https://www.pharmvar.org/) | The established human PGx tool, evidence and nomenclature sources described in A. | Same A ownership, no duplicate catalogue entry or second integration. | All A limitations apply. |

## C. Cross-condition research design and future incorporation

The first useful comparison is **quality and coverage of clinical evidence**,
not a pooled predictor. Preserve separate evidence levels for (1) clinically
established pharmacogenomic assertions, (2) reported genetic associations, (3)
clinical exposure/outcome observations, (4) expression/experimental study
metadata, and (5) reference/taxonomy or literature-only records. Do not count
shared citations, summary annotations or duplicated source records as
independent observations. Clinical outcome terms use the existing qualified
HPO/MONDO conventions where suitable; record source literal, mapping version,
exact/broader/ambiguous/unmapped relationship. Consider drug and diagnostic
nomenclature only after a real mapping gap. No generic knowledge-graph service.

| Future question | Existing owner and proposed comparison | Minimum evidence / decision |
| --- | --- | --- |
| Which established human adverse-drug relationships have reproducible annotation, consistent guideline interpretation and population coverage? | T06 PGx benchmark; ClinPGx, CPIC, PharmCAT, PharmVar, ClinVar and gnomAD; compare source versions and independent reference labels. | Prespecified agreement, missing/ambiguous/no-call handling, source overlap, evidence-level disagreement; no patient recommendations. |
| Which rare adverse reaction studies justify a new clinical genetics question? | T06 clinical susceptibility feasibility; ClinPGx literature, CTD clinical exposure/disease references and original clinical studies. | Ascertainment, linked genotype and clinical outcomes, controls, ancestry/confounding and independent validation; do not turn case reports into incidence estimates. |
| Across clinical toxinology conditions, how much variability is attributable to differences in published phenotyping and exposure identification? | V01/V02 source work using all clinical and taxonomic reference resources in B. | Compare observed clinical endpoint definitions, attribution resolution, study populations and missingness; retain denominator and original citation. No pooled hazard or individual susceptibility score. |
| Can evidence frameworks transfer across rare disease and medication-related phenotypes? | T01/T05/T06; ClinGen, ClinVar and ClinPGx. | Distinct clinical context, inheritance and assertion scope; do not equate disease pathogenicity and drug response. |
| What study designs are missing for a valid human clinical response analysis? | T06 source feasibility; publication-level metadata and independently admitted clinical datasets. | Require joint human genotype, documented exposure and observed outcomes, method/rights/institutional/N0/N1 qualification and independent replication. Hold if unidentifiable. No new exposure or molecular experiments. |

For each source at subsequent qualification: record dated source URL, resource
type, exact release, stable reference IDs, source ownership, observed
response/hash if acquired, rights/redistribution, data granularity, scope and
excluded fields, provenance/overlap, intended clinical question, admission
outcome and limitations. Reuse T08 and existing file-level exchange; do not
pre-build a schema or adapter for every source. Review all rows even if the
result is unavailable, excluded-content-only, overlapping, no real consumer or
rights-held. Such dispositions are legitimate and do not make all sources
mandatory dependencies of the narrow PGx benchmark. This planning review has not
downloaded payloads, called data APIs, run software, changed data rights or
executed any biological or clinical analysis.

## D. Owner continuation: preserve eligible reference snapshots on Hugging Face

[Executed account and CPIC source
receipt](../../../research/qualification/t06-hf-reuse-2026-12-06.md) reconciles
the visible 112 Hub repositories, existing atlas/rare-disease/pharmacovigilance
assets and first exact CPIC change-log/licence bytes. Prefer rights-cleared
exact snapshots on the existing canonical dataset rather than new repositories
or redundant copies. Retain source-linked Bronze when rights, data sensitivity,
clinical-only scope, duplication, availability or storage justify it. Source
decisions remain per object, and actual publication requires a reviewed release
with verified transfer and read-back. The full CPIC SQL gzip download failed at
DNS; no full database, PharmCAT execution or upload observed. The owner's later
direction supersedes the previous planning-only restriction for eligible bounded
increments, not the qualification, safety, rights or institutional gates.
