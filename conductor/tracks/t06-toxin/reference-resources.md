# T06 cross-condition clinical reference resources — planning assessment

**14 December 2026 update:** Use the [row-by-row rights and receiving
reconciliation](../../../research/qualification/t06-reference-reconciliation-2026-12-14/README.md)
for subsequent evidence, including the exact ClinPGx archive and the two
CPIC releases. Statements about missing transfers, unverified terms or no API
calls below describe the original review, not the later receipts.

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

1. Resource / primary documentation: [ClinPGx curated
   evidence](https://www.clinpgx.org/page/pgkbOverview)

   Actual contribution: Individual study variant annotations; summary
   annotations (formerly clinical annotations); clinical guidelines; regulatory
   labels; VIP gene summaries; drug-centred pathways.

   Planned use and insight: Separate individual study evidence from aggregated
   assertions; compare reported human adverse reactions and evidence strength
   across clinical conditions.

   Key boundary: Preserve study, phenotype, allele, evidence level and
   uncertainty. Summary and its underlying papers are dependent, not replicate
   observations.

2. Resource / primary documentation: [ClinPGx pharmacogene
   tables](https://www.clinpgx.org/page/pgxGeneRef)

   Actual contribution: Allele definitions, functional assignments, phenotype
   and diplotype–phenotype tables, frequency tables, identifiers, example CDS
   tables and workflow diagrams.

   Planned use and insight: Human reference nomenclature, genotype–phenotype
   reproducibility, population coverage and reporting conventions; compare with
   rare-disease functional classifications.

   Key boundary: Predicted function differs from observed phenotype. CDS
   examples are not approved local clinical rules. Population grouping is not
   personal ancestry or a disease risk estimate.

3. Resource / primary documentation: [ClinPGx
   API](https://api-beta.clinpgx.org/),
   [downloads](https://www.clinpgx.org/downloads), [data usage
   policy](https://www.clinpgx.org/page/dataUsagePolicy)

   Actual contribution: REST JSON for annotations and reference entities; bulk
   release archives reported by
   [KG-Registry](https://kghub.org/kg-registry/resource/clinpgx/clinpgx.html).
   The beta API documents changing contracts and rate limits.

   Planned use and insight: Prefer a versioned, rights-cleared small release or
   existing source metadata references to a live integration. Use a dated source
   manifest and reconcile legacy IDs; later test actual schema/coverage for
   named human PGx consumer.

   Key boundary: Direct downloads/terms pages were JavaScript-only in this
   review; registry reports CC BY-SA 4.0 for certain archives, not verified here
   for exact bytes. Verify data usage and share-alike obligations before
   retrieval/redistribution; no calls, notification to provider or automated
   collection now.

4. Resource / primary documentation: [PharmCAT](https://pharmcat.clinpgx.org/),
   [v3.4.0 release](https://github.com/PharmGKB/PharmCAT/releases/tag/v3.4.0)

   Actual contribution: VCF preprocessing, named allele/diplotype matching,
   phenotype interpretation, HTML and structured JSON reports, upstream research
   frequency tooling.

   Planned use and insight: Pinned upstream executable as an independently
   checked human PGx reference; supported extension via documented external
   allele definitions and outside calls.

   Key boundary: Software MPL-2.0 is not the licence of each bundled data
   source. No fork, port, wrapper until actual need, or treating custom
   definitions as clinically validated. Complex structural alleles, phasing,
   missingness and outside-call provenance remain separate.

5. Resource / primary documentation: [CPIC](https://cpicpgx.org/), [CPIC
   API](https://api.cpicpgx.org/)

   Actual contribution: Peer-reviewed guidelines and structured gene–drug
   actionability/function/phenotype tables.

   Planned use and insight: Compare validated adverse-drug-response evidence
   with underlying annotations and guideline version; benchmark clinical
   interpretation without reproducing prescribing rules.

   Key boundary: CPIC source and ClinPGx reuse are not independent clinical
   outcomes. Guideline actionability differs from association strength. Confirm
   release, schema and terms.

6. Resource / primary documentation: [PharmDOG and
   GSI](https://www.clinpgx.org/explore/tools)

   Actual contribution: PharmDOG (formerly DDRx) focuses on actionable guidance,
   accepts entered results and supports prioritisation of sources; GSI compares
   genotype-based guidance. Launch notes describe CYP2D6 phenoconversion and
   user-supplied phenotypes in PharmDOG.

   Planned use and insight: Manual reference for presentation, source
   disagreement and the distinction between inherited and observed functional
   phenotype, using invented cases if later qualified.

   Key boundary: Not a second caller, not an automation target, not a hosted
   personal genotype upload or clinical deployment.

7. Resource / primary documentation: [PharmVar](https://www.pharmvar.org/),
   [downloads](https://www.pharmvar.org/download), [API
   documentation](https://www.pharmvar.org/documentation)

   Actual contribution: Versioned pharmacogene haplotype and allele definitions,
   provenance and reference mappings; downloads and key-requiring beta API.

   Planned use and insight: Independently verify human allele definitions/names
   and reference-build mappings; distinguish caller representation from a
   clinically asserted functional interpretation.

   Key boundary: Structural/rearrangement definitions can be absent from
   downloads. Do not assume all definitions or frequency estimates are
   interchangeable. No key requested.

8. Resource / primary documentation: [DPWG and FDA guidance
   sources](https://www.clinpgx.org/page/prescribingSources)

   Actual contribution: Distinct guideline and regulatory-label sources curated
   by ClinPGx; FDA includes its table of pharmacogenetic associations.

   Planned use and insight: Study differences in evidence requirements, label
   language, and interpretation of established safety associations.

   Key boundary: Distinct authorities, not independent experimental replication;
   no rule execution or prescribing recommendations.

9. Resource / primary documentation: [ClinGen](https://clinicalgenome.org/),
   [ClinVar](https://www.ncbi.nlm.nih.gov/clinvar/docs/help/)

   Actual contribution: Gene/variant validity and classification frameworks;
   public submitted variant–condition assertions with review status and
   conflicts. ClinPGx is a ClinGen affiliate.

   Planned use and insight: Reconcile evidence classes, condition-specific
   assertions and rare disease/PGx overlap; retain submitter, assertion date,
   review status, identifiers and conflicts.

   Key boundary: Pathogenicity for a Mendelian condition is not an
   exposure-specific effect. A drug-response assertion is not a susceptibility
   estimate. Reuse T01 human reference ownership.

10. Resource / primary documentation: [CIViC](https://civicdb.org/), [ClinPGx
    overview](https://www.clinpgx.org/page/overview)

    Actual contribution: Related clinical cancer variant evidence resource and
    planned interoperability partner.

    Planned use and insight: Compare evidence representation for human
    therapeutic safety and variant interpretation when a relevant clinical
    overlap is documented.

    Key boundary: Somatic tumour and germline patient context must remain
    separate; no oncology-specific implementation in this track.

11. Resource / primary documentation: [ClinPGx education and focus
    views](https://www.clinpgx.org/explore/tools),
    [portal](https://www.clinpgx.org/)

    Actual contribution: Educational materials, exercises, and focused clinical
    views (including paediatrics reported by
    [Rutgers](https://www.libraries.rutgers.edu/databases/clinpgx)).

    Planned use and insight: Reference for transparent reporting and identifying
    age-specific limitations of established human evidence.

    Key boundary: Not an independent data source; do not assume paediatric
    generalisability or complete age-specific evidence.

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

1. Resource / evidence: [Comparative Toxicogenomics Database
   (CTD)](https://doi.org/10.1093/nar/gkag1041), [NIEHS
   catalogue](https://catalog.data.gov/dataset/comparative-toxicogenomics-database-ctd)

   What it provides: Curated and integrated environmental exposure,
   genetic/biological, phenotype and disease literature associations; includes
   inferred relationships.

   Planned incorporation and question: T06/T08 source-linked clinical
   exposure/disease evidence and literature metadata; assess which human
   conditions and clinical endpoints have published evidence, with separate
   curation/inference status.

   Limit or disposition: Direct CTD terms could not be retrieved in this review;
   hold acquisition/redistribution. Exposure-responsive expression is not
   inherited susceptibility; no mechanistic/target network integration.

2. Resource / evidence: [T3DB](https://www.t3db.org/),
   [terms](https://www.t3db.ca/downloads)

   What it provides: Toxicological reference cards with chemical identifiers,
   synonyms, clinical information and citations, among other biological
   annotations.

   Planned incorporation and question: Include all planned source assessment:
   V01/T08 compare clinical naming, exposure category and cited clinical
   literature with CTD and existing references.

   Limit or disposition: Limit to clinical reference metadata; exclude
   target/mechanism/structure/sequence datasets and toxicity rankings.
   Commercial reuse/redistribution requires explicit permission according to its
   downloads page.

3. Resource / evidence: [UniProt Tox-Prot](https://www.uniprot.org/help/Toxins)

   What it provides: Reviewed animal venom-protein annotations within
   Swiss-Prot, covering multiple taxa.

   Planned incorporation and question: V02-owned source/reference identity,
   taxonomy and publication reconciliation; distinguish literature claims from
   observed patient exposure. Reuse existing UniProt convention, not a new data
   owner.

   Limit or disposition: No sequence payload, molecular interaction or activity
   data integration. Annotation is not a clinical outcome or proof of species
   identification. Verify version and licence for any permitted metadata.

4. Resource / evidence: [VenomZone](https://venomzone.expasy.org/), [resource
   survey](https://venomzone.expasy.org/10897)

   What it provides: Taxonomy-oriented portal and curated literature/resource
   index, linked to Tox-Prot.

   Planned incorporation and question: V02 review coverage across taxa,
   reconcile taxonomic names and cited sources used in published clinical case
   reports; document overlapping reference coverage.

   Limit or disposition: Portal and Tox-Prot links are not independent evidence.
   No biological activity or target data joins.

5. Resource / evidence: [ConoServer](https://www.conoserver.org/), [resource
   survey](https://venomzone.expasy.org/10897)

   What it provides: Specialist cone snail reference database.

   Planned incorporation and question: V02 include species/name and
   bibliographic metadata assessment for marine exposure identification and
   completeness of clinical literature.

   Limit or disposition: Live availability/terms not independently verified;
   published resource description only. No molecular data or prediction tools.

6. Resource / evidence: [ArachnoServer](https://arachnoserver.qfab.org/),
   [resource survey](https://venomzone.expasy.org/10897)

   What it provides: Specialist spider reference database.

   Planned incorporation and question: V02 include species/name and publication
   reference assessment for comparing evidence completeness and attribution of
   spider exposures.

   Limit or disposition: Live availability/terms not independently verified; no
   molecular data or prediction tools. Taxonomic attribution must remain graded.

7. Resource / evidence: [VenomsBase
   vision](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259279/)

   What it provides: Proposed cross-taxon FAIR knowledgebase and harmonisation
   initiative.

   Planned incorporation and question: Assess interoperability, taxonomy,
   metadata and provenance conventions; compare proposed standards with current
   V02 source receipts.

   Limit or disposition: Vision paper is not proof of a deployed database/API.
   Track availability through literature review; no new service.

8. Resource / evidence: [IUPHAR/BPS Guide to
   Pharmacology](https://www.guidetopharmacology.org/), [data
   documentation](https://www.guidetopharmacology.org/download.jsp)

   What it provides: Expert-curated pharmacological reference with stable drug
   identifiers and literature, among other data.

   Planned incorporation and question: T06 human therapeutic-drug naming and
   literature-reference reconciliation, ordinary clinical medication context
   only.

   Limit or disposition: Database ODbL; contents CC BY-SA 4.0 per publisher. No
   venom/chemical target, binding, activity or interaction data integration.

9. Resource / evidence: [ClinVar](https://www.ncbi.nlm.nih.gov/clinvar/)

   What it provides: Human variant–condition classifications and clinical
   assertions.

   Planned incorporation and question: Use A's shared reference owner for human
   rare-disease/PGx comparison; no duplicate source.

   Limit or disposition: Not exposure-specific causal evidence; retain conflicts
   and ascertainment.

10. Resource / evidence: [gnomAD](https://gnomad.broadinstitute.org/)

    What it provides: Population reference allele frequencies and genomic
    coverage.

    Planned incorporation and question: T01/T06 assess representation and
    frequency context for established human pharmacogenetic variants and
    rare-disease assertions.

    Limit or disposition: Coverage, ancestry grouping and ascertainment
    limitations; no individual ancestry inference, prevalence extrapolation or
    individual-level data. Verify current release and terms.

11. Resource / evidence: [Open TG-GATEs primary
    report](https://doi.org/10.1093/nar/gku955), [archive
    identifier](https://doi.org/10.18908/lsdba.nbdc00954-01-000), [availability
    registry](https://kghub.org/kg-registry/resource/open-tggates/open-tggates.html)

    What it provides: Existing experimental expression and conventional
    toxicology observations in human/rat cell and animal studies, primarily
    drug-related.

    Planned incorporation and question: T06/T05 catalogue study-design metadata
    for human therapeutic safety benchmark feasibility and interpretive
    differences between measured expression and germline genotype. Use existing
    VenomSeq and method owners; no new model.

    Limit or disposition: Registry reports original site offline in October 2026
    and archived copies; original site/archive/terms not directly validated. No
    experimental payload acquisition or cross-species exposure/potency
    prediction. No clinical outcome inference from nonhuman or in-vitro
    evidence.

12. Resource / evidence: [PharmCAT](https://pharmcat.clinpgx.org/),
    [ClinPGx](https://www.clinpgx.org/), [PharmVar](https://www.pharmvar.org/)

    What it provides: The established human PGx tool, evidence and nomenclature
    sources described in A.

    Planned incorporation and question: Same A ownership, no duplicate catalogue
    entry or second integration.

    Limit or disposition: All A limitations apply.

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

1. Future question: Which established human adverse-drug relationships have
   reproducible annotation, consistent guideline interpretation and population
   coverage?

   Existing owner and proposed comparison: T06 PGx benchmark; ClinPGx, CPIC,
   PharmCAT, PharmVar, ClinVar and gnomAD; compare source versions and
   independent reference labels.

   Minimum evidence / decision: Prespecified agreement,
   missing/ambiguous/no-call handling, source overlap, evidence-level
   disagreement; no patient recommendations.

2. Future question: Which rare adverse reaction studies justify a new clinical
   genetics question?

   Existing owner and proposed comparison: T06 clinical susceptibility
   feasibility; ClinPGx literature, CTD clinical exposure/disease references and
   original clinical studies.

   Minimum evidence / decision: Ascertainment, linked genotype and clinical
   outcomes, controls, ancestry/confounding and independent validation; do not
   turn case reports into incidence estimates.

3. Future question: Across clinical toxinology conditions, how much variability
   is attributable to differences in published phenotyping and exposure
   identification?

   Existing owner and proposed comparison: V01/V02 source work using all
   clinical and taxonomic reference resources in B.

   Minimum evidence / decision: Compare observed clinical endpoint definitions,
   attribution resolution, study populations and missingness; retain denominator
   and original citation. No pooled hazard or individual susceptibility score.

4. Future question: Can evidence frameworks transfer across rare disease and
   medication-related phenotypes?

   Existing owner and proposed comparison: T01/T05/T06; ClinGen, ClinVar and
   ClinPGx.

   Minimum evidence / decision: Distinct clinical context, inheritance and
   assertion scope; do not equate disease pathogenicity and drug response.

5. Future question: What study designs are missing for a valid human clinical
   response analysis?

   Existing owner and proposed comparison: T06 source feasibility;
   publication-level metadata and independently admitted clinical datasets.

   Minimum evidence / decision: Require joint human genotype, documented
   exposure and observed outcomes, method/rights/institutional/N0/N1
   qualification and independent replication. Hold if unidentifiable. No new
   exposure or molecular experiments.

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
