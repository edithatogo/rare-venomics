# Reference data, hosting and reuse

**Decision review: 22 November 2026.** These are source, bounded public-source
qualification and architecture decisions; no patient files, ontology snapshots
or derived results were uploaded. Public access, source research reuse, source
redistribution, institutional analysis admission and artifact-specific cloud
hosting are separate questions. Use the [source/intake
policy](source-access-ethics.md), [rights synthesis](dataset-rights.md) and
[per-accession rights register](registries/dataset-rights.json) together; none
substitutes for the separate [file-integrity
receipt](qualification/initial-source-receipt.md) or the applicable
institutional determination.

## Keep the medallion structure small

Bronze, Silver and Gold describe the state of a file. They do not grant new
rights or require three services, databases or Hugging Face repositories.

1. Layer: Bronze

   What belongs here: Unmodified source files, retrieval URL,
   accession/revision, checksum, source terms and consent/use notices

   Initial storage/publication decision: Authorised local integrity/header
   checks may proceed where source terms support download. Keep bytes outside
   Git; record the actual retrieval and check scope. A first public release can
   contain accession/URL/hash manifests. A raw-file mirror is optional and
   requires source distribution support plus an artifact-specific
   disclosure/hosting decision

2. Layer: Silver

   What belongs here: QC-qualified matrices, participant–specimen–assay map,
   masks, harmonised feature and ontology tables

   Initial storage/publication decision: Patient-level beta/M values and rare
   phenotype/variant combinations remain human molecular information. Parquet
   conversion or pseudonyms do not make them anonymous. Publish only approved,
   appropriately minimised projections

3. Layer: Gold

   What belongs here: Frozen contrasts, effect/uncertainty tables, benchmark
   receipts, aggregate findings and manuscript figures

   Initial storage/publication decision: Preferred first public output after
   disclosure and rights review. A tiny stratum or identifying combination can
   remain sensitive even in a results table; synthetic fixtures are a useful
   openly reproducible alternative

**Hugging Face is technically suitable** for versioned Parquet tables and other
dataset files. It is not automatically an approved custodian for every
human-data source, and a private or gated repository is not a substitute for
permission, consent scope or institutional cloud approval. Keep raw files in
their original formats; use Parquet for metadata and results and a labelled
matrix format where appropriate. Retain the [interchange
contract](interoperability.md).

The [Hub Terms](https://huggingface.co/terms-of-service) require the uploader to
have the rights to post the content and grant hosting/service rights; public
repositories allow broad access and reuse subject to accompanying licences. The
[content policy](https://huggingface.co/content-policy) also applies. A
repository-level licence tag cannot relicense its third-party inputs. Preserve
source notices, attribution and restrictions per object; use mixed-licence
metadata when necessary. Do not redistribute restricted OMIM/KEGG/HMDB content
by calling it a derived Silver table.

The [GEO disclaimer](https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html)
states that NCBI places no restrictions on use or distribution of GEO data and
preserves possible source-owner rights. Its
[FAQ](https://www.ncbi.nlm.nih.gov/geo/info/faq.html) requires appropriate
permission for fully public deposition. The bounded rights review found no
contrary source notice for the proposed secondary research in the inspected GEO
seed material. Record this positive finding; do not leave every source
“permission unknown” or demand unpublished consent forms by default. Inspect
actual file notices and proposed outputs without treating an unseen notice as a
known restriction. The institution's pathway remains separate, without assuming
every public-data project needs a new full HREC application.

### Per-artifact release decision

The [29-accession rights register](registries/dataset-rights.json) distinguishes
research reuse, raw/Bronze distribution, Silver distribution, aggregate Gold
candidates and institutional status. It includes parent/subseries records and
does not count 29 independent cohorts. Public GEO raw and Silver data are
**conditional distribution candidates**, rather than universally prohibited.
Exact file notices, required attribution, disclosure implications and the
destination must be recorded before an actual upload. PXD003403 retains a
specific legacy-licence question; unverified cell-model leads retain source-file
qualification tasks. The newly checked GSE128801/GSE120428 arrays and GSE301386
chromatin-reference listings are source-qualified leads, not completed file or
scientific qualifications. Human sequencing associated with GSE120428 remains
controlled EGA material and is excluded from this public-source path.

Keep the article licence, data licence/notice and repository policy in distinct
fields. An article's NC/ND restriction is not automatically imposed on
independent numerical analysis of separate GEO data. A permissive article
licence likewise does not relicense third-party datasets. The explicit CC0 data
waivers found in some papers apply within their stated scope; retained notices
and exceptions still matter.

For each intended HF object, record its accession inputs, source URLs/revisions,
exact file or derivation hash, applicable notices, intended public/private
visibility, disclosure assessment and institutional hosting disposition where
applicable. Original aggregate results, benchmark summaries, analysis
specifications and the atlas's own factual provenance catalogue are the
preferred first outputs. Model weights, embeddings and individual prediction
scores are separate output classes; a Gold label does not settle their rights or
disclosure characteristics. A licence tag should describe rights actually held,
never broaden source permissions.

For the first release, prefer **one public atlas metadata/results dataset**,
registered in the existing account catalogue, with logical paths for eligible
artefacts. Keep differently restricted data in separately controlled storage
only if permitted. Do not create one repository per disease or per medallion
layer. Hugging Face visibility applies to the repository, not independently to a
Bronze folder. Use pinned commit revisions, file hashes and a dataset card that
states sample/assay counts, limits, exclusions, provenance and intended use.
Check [current storage limits](https://huggingface.co/docs/hub/storage-limits)
and [dataset-upload guidance](https://huggingface.co/docs/hub/datasets-adding)
before a real release; no quota/cost promise is made.

## Reuse already available in the account

The authenticated account and relevant repository cards were inspected on 22
November 2026. Read-only inspection is not a checksum validation or evidence
that every advertised source is present.

1. Existing asset:
   [dataset-estate-registry](https://huggingface.co/datasets/edithatogo/dataset-estate-registry)

   Reuse decision: Reuse its authoritative catalogue, schema and lifecycle when
   an atlas release actually exists

   Boundary: Do not build a competing estate registry. No new entry was
   published in this review

2. Existing asset:
   [rareburden-commons-open-source-snapshots](https://huggingface.co/datasets/edithatogo/rareburden-commons-open-source-snapshots)

   Reuse decision: Candidate source for already preserved MONDO and Orphadata
   releases, notices and hashes

   Boundary: Card records a bounded release history. Match the selected edition
   and verify exact bytes before use; do not treat the archive as the current
   full ontology by default

3. Existing asset:
   [rareburden-open-sources](https://huggingface.co/datasets/edithatogo/rareburden-open-sources)

   Reuse decision: Candidate MONDO rare subset and Orphadata source assets

   Boundary: The rare-only subset may omit bridging ancestors/relations needed
   for a graph. Select the appropriate product; do not import unrelated
   burden/population material

4. Existing asset:
   [rareburden-commons](https://github.com/edithatogo/rareburden-commons)

   Reuse decision: Reuse small provenance/source-release patterns and existing
   public source receipts

   Boundary: Its estimands concern burden, not methylation. Refer to stable data
   contracts where useful; do not add its entire Python runtime or governance
   system

5. Existing asset: [human-phenotype-ontology
   fork](https://github.com/edithatogo/human-phenotype-ontology)

   Reuse decision: Potential curated context; compare to a pinned official HPO
   release

   Boundary: A fork is not automatically the canonical, current ontology. Its
   README points to upstream downloads

6. Existing asset: [Searchright](https://github.com/edithatogo/searchright)

   Reuse decision: Candidate future CLI/export for N0–N3 search provenance and
   study/report deduplication

   Boundary: Source currently describes a technical alpha; no live
   provider/atlas consumer acceptance was run. A dated search log is sufficient
   initially

7. Existing asset: [Sourceright](https://github.com/edithatogo/sourceright),
   [CiteWeft](https://github.com/edithatogo/citeweft)

   Reuse decision: Consider existing reference verification or extraction only
   if needed

   Boundary: Do not replace direct primary-source checking with an unqualified
   integration; do not recreate these capabilities here

8. Existing asset:
   [repository-standards](https://github.com/edithatogo/repository-standards),
   [template-solo-rust](https://github.com/edithatogo/template-solo-rust)

   Reuse decision: Retain central scientific/native and dependency-selection
   policy; use starter only when a real crate is needed

   Boundary: No estate-wide change, copied policy engine, additional Conductor
   submodule or mandatory template scaffold

Public cards and inventories identify reusable **reference resources**, not an
existing qualified rare-disease methylation cohort. No account-wide completeness
claim is made. Private account evidence and mail contents are excluded from
public project artefacts. Existing unrelated Spaces are not required for this
project.

## Ontology and annotation priorities

**Owner-directed extension, 24 November 2026:** use a broad range of relevant
ontologies and reference resources through the existing T01/T03/T04/T05 work.
MONDO remains the disease identity anchor. The first additional consumer is
explicit tissue/cell context for the existing public catalogue; gene/region,
pathway and regulatory references follow the selected analysis. Additional
resources are selected for a named consumer, with a source-bound acceptance
result, rather than added as universal admission prerequisites.

Formal ontologies, annotation sets, identifier authorities and knowledgebases
serve different roles. Count each resource's **verified source**, **tested
consumer** and **scientific benefit** separately. The
[existing ontology receipt](qualification/ontology-source-receipt.md) verifies
MONDO/HPO/HPOA bytes and five disease-level mappings; it does not qualify every
resource below or establish participant-level phenotypes. The
[native reference receipt](qualification/t07-native-reference-candidate.md)
separately records bounded synthetic GO operation. The
[24 November ontology-context
receipt](qualification/ontology-context-2026-11-24.md)
records new Uberon/CL/Reactome byte verification, actual catalogue consumption
and separate native pathway qualification status. A source listed below without
its own execution receipt remains a candidate.

More annotations do not create more independent observations. Sample identity,
molecular diagnosis, age, tissue, sex, control selection and blood-cell
composition remain essential. A blood ontology term cannot estimate cell
proportions, and an annotated regulatory target is not a measured expression
change.

**Bounded continuation, 25 November:** T01.09b now implements and tests optional
`--hgnc` input to the existing [`ontology-context`
consumer](../tools/catalogue/README.md) for the five disease-reference genes.
The official [2026-10-06 complete and withdrawn
archives](https://www.genenames.org/download/archive/) are byte-qualified under
[HGNC CC0 terms](https://www.genenames.org/about/license/); the [source and
consumer receipt](qualification/hgnc-context-2026-11-25.md) records passed
focused tests and actual five-gene replay, with strict/hook/hosted receiving
status kept separate. Exact Approved ID/current-symbol joins avoid alias
ambiguity. HGNC-declared Entrez/Ensembl crossrefs remain source assertions,
without transcript/build, gene-mechanism or patient-phenotype qualification. The
historical three-input mode and wider T01.09b admission requirements remain
unchanged.

1. Resource / kind: **MONDO; OMIM identifiers** — disease ontology; external
   identifiers

   Consumer and priority: Core disease catalogue and explicit crosswalks;
   preserve original diagnosis and gene/variant mechanism

   Source, rights and semantic boundary:
   [MONDO](https://mondo.monarchinitiative.org/pages/download/) is CC BY 4.0.
   Preserve exact/narrow/broad predicates and release. OMIM prose, bulk tables
   and API have separate [terms](https://www.omim.org/help/agreement). The
   verified Kabuki Orphanet parent mapping is not exact subtype equivalence

2. Resource / kind: **HPO; HPOA** — phenotype ontology; disease annotation set

   Consumer and priority: Core disease context; observed participant phenotypes
   only when the source reports them

   Source, rights and semantic boundary: Preserve positive/negative/unknown,
   evidence, onset/frequency, annotation date and ontology date. Disease
   annotations are not imputed observations. Retain [HPO
   terms](https://human-phenotype-ontology.github.io/license.html),
   acknowledgement, version and integrity

3. Resource / kind: **Orphadata** — disease nomenclature and annotation products

   Consumer and priority: Selected-consumer disease reconciliation where the
   existing MONDO assertions are insufficient

   Source, rights and semantic boundary: Reuse eligible existing snapshots,
   selecting the actual [Orphadata product](https://www.orphadata.com/) and
   version with its notices. Existing Orphanet crossrefs do not constitute an
   independently downloaded/qualified Orphadata release; subtype/parent and
   disease/group relationships stay distinct

4. Resource / kind: **HGNC; Ensembl; array manifests** — gene identifiers and
   genomic references

   Consumer and priority: Immediate bounded HGNC identity binding for the five
   disease-reference genes; subsequent selected-platform gene/probe/transcript
   and genome-build joins

   Source, rights and semantic boundary: Pin
   [HGNC](https://www.genenames.org/download/),
   [Ensembl](https://www.ensembl.org/info/data/index.html), transcript policy,
   manifest/mask edition and source hashes. Require approved gene identity and
   preserve aliases, previous symbols, retired/ambiguous IDs and unmapped
   features. HGNC-declared Entrez/Ensembl crossrefs remain sourced assertions
   until the corresponding consumer is qualified. Nearest gene is not
   automatically the regulated gene

5. Resource / kind: **Sequence Ontology (SO)** — sequence-feature ontology

   Consumer and priority: Selected-consumer typing of promoters, exons,
   enhancers or variant consequences in T01/T05

   Source, rights and semantic boundary: Use an explicit [SO
   release](https://obofoundry.org/ontology/so.html). A feature type does not
   supply a genome coordinate, transcript or causal consequence; preserve build,
   evidence and the actual mapping method

6. Resource / kind: **Uberon; Cell Ontology (CL)** — anatomy and cell-type
   ontologies

   Consumer and priority: Immediate catalogue tissue/cell context, then T03/T05
   strata and cross-tissue sensitivity

   Source, rights and semantic boundary: Pin
   [Uberon](https://obophenotype.github.io/uberon/) and
   [CL](https://obophenotype.github.io/cell-ontology/) source bytes and notices;
   selected Uberon carries CC BY 3.0 and CL CC BY 4.0. Preserve exact source
   literals, mapping predicates, source tissue versus cultured/differentiated
   context, ambiguity and unmapped values. Blood, a cell mixture, is not a
   particular leukocyte; a cell-line name alone does not identify a cell type

7. Resource / kind: **Reactome** — curated pathway/reaction knowledgebase

   Consumer and priority: First selected pathway consumer after qualified
   region/gene mapping

   Source, rights and semantic boundary: [Data/derived files are
   CC0](https://reactome.org/license); images/software have other terms. Freeze
   human release, stable IDs, hierarchy and eligible measured-gene universe.
   Enrichment does not measure pathway activity

8. Resource / kind: **Gene Ontology (GO)** — function/process/location ontology
   with separate annotations

   Consumer and priority: Complementary prespecified functional analysis

   Source, rights and semantic boundary: Retain [CC BY 4.0
   terms](https://www.geneontology.org/page/use-and-license), ontology and
   annotation versions, evidence codes and full tested family. Shared
   GO/Reactome drivers are correlated annotations, not independent replication

9. Resource / kind: **EpiFactors; ENCODE; Ensembl Regulatory Build** — curated
   factors and assay/regulatory references

   Consumer and priority: Selected-consumer T03/T05 chromatin-factor classes and
   CpG/region-to-target evidence

   Source, rights and semantic boundary: Preserve the exact
   [EpiFactors](https://epifactors.autosome.org/), [ENCODE
   SCREEN](https://screen.encodeproject.org/index/about) or [Ensembl
   regulatory](https://regulation.ensembl.org/) asset, tissue/cell context,
   build, assay and evidence. Check each asset's current reuse terms. Keep
   overlap, proximity and experimentally supported links distinct; factor
   membership or a candidate regulatory element is not demonstrated target
   evidence

10. Resource / kind: **ECO; PROV-O** — evidence ontology; provenance vocabulary

    Consumer and priority: Selected-consumer representation of evidence type and
    derivation in existing tables

    Source, rights and semantic boundary: Use
    [ECO](https://evidenceontology.org/) when classifying a sourced assertion
    and the [PROV-O
    Recommendation](https://www.w3.org/TR/2013/REC-prov-o-20130430/) when an
    actual interchange needs it. Keep original evidence and derivation receipts;
    a term or provenance graph is not proof of truth. Do not invent numeric
    confidence or create an RDF service merely to adopt a vocabulary

11. Resource / kind: **Protein Ontology (PR); UniProtKB** — protein ontology;
    protein knowledgebase

    Consumer and priority: Conditional proteomics, isoform, complex or
    protein-form interpretation

    Source, rights and semantic boundary: Qualify
    [PR](https://github.com/PROconsortium/PRoteinOntology) and
    [UniProtKB](https://www.uniprot.org/help/license) source terms/version
    independently. Preserve species, gene/protein/form/isoform identity. Gene
    membership, protein abundance and activity are distinct quantities

12. Resource / kind: **Rhea; ChEBI** — reaction knowledgebase; chemical ontology

    Consumer and priority: Conditional measured metabolites/reactions or a
    specified metabolic model

    Source, rights and semantic boundary: Use [Rhea](https://www.rhea-db.org/)
    and [ChEBI](https://www.ebi.ac.uk/chebi/about/) with exact releases and
    asset notices. Retain reaction direction, stoichiometry, chemical identity,
    ionisation, stereochemistry and model compartment; no concentrations or flux
    inferred from membership

13. Resource / kind: **HMDB** — metabolite knowledgebase

    Consumer and priority: Conditional metabolomics interpretation/reference
    context

    Source, rights and semantic boundary: [Published
    terms](https://hmdb.ca/citing) limit commercial use/redistribution without
    permission; check exact download terms. A reference range is not a
    measurement in these patients

14. Resource / kind: **ClinVar** — variant assertion archive

    Consumer and priority: Conditional source eligibility or mechanistic
    stratification

    Source, rights and semantic boundary: Pin [source
    assertion](https://www.ncbi.nlm.nih.gov/clinvar/docs/access/), date,
    submitter, review status and conflicts. Present-day interpretation is not
    the original cohort classification; do not silently relabel cases

15. Resource / kind: **Open Targets** — aggregated disease-target evidence

    Consumer and priority: Conditional independently evaluable target context

    Source, rights and semantic boundary: [Platform data CC0 with source
    information](https://platform-docs.opentargets.org/licence). Retain primary
    evidence/date; remove held-out outcome-derived edges and duplicated source
    evidence

16. Resource / kind: **Monarch; Mammalian Phenotype Ontology (MP)** — aggregated
    knowledge graph; model-organism phenotype ontology

    Consumer and priority: Conditional cross-species corroboration, with species
    and orthology explicitly qualified

    Source, rights and semantic boundary: Retain [Monarch source-specific
    terms](https://monarchinitiative.org/kg/terms), [MP
    source](https://github.com/mgijax/mammalian-phenotype-ontology), species,
    allelic model, relation and primary provenance. Animal phenotypes are not
    observed human phenotypes; imported MONDO/HPO/GO edges are not new
    independent evidence

17. Resource / kind: **NCBI MedGen** — aggregated condition identifiers/records

    Consumer and priority: Targeted unresolved identifier/history reconciliation

    Source, rights and semantic boundary: Preserve source-specific assertions
    from [MedGen reports](https://www.ncbi.nlm.nih.gov/medgen/docs/ftp_info/).
    Aggregation, including external/UMLS-derived content, does not create a
    universal data licence or justify transitive exact equivalence

18. Resource / kind: **KEGG PATHWAY / GENES / DISEASE** — pathway, identifier
    and disease knowledge resources

    Consumer and priority: Conditional replication of prior analyses or a
    defined gap after Reactome/GO and HGNC/Ensembl

    Source, rights and semantic boundary: Retain [academic/service
    terms](https://www.genome.jp/kegg/legal.html) and [download
    conditions](https://www.kegg.jp/kegg/download/). Site/API access does not
    imply unrestricted bulk redistribution; no mandatory KEGG dependency

19. Resource / kind: **EMBL-EBI OxO / OxO2** — mapping services

    Consumer and priority: Optional unresolved crosswalk aid

    Source, rights and semantic boundary: Prefer explicit versioned SSSOM
    mappings. [OxO2's primary
    paper](https://ceur-ws.org/Vol-4111/Demo_Paper_1.pdf) motivates
    predicate/provenance-aware mapping. Verify service behaviour before a
    consumer; never chain arbitrary xrefs into equivalence

### Mapping and model safeguards

Keep a small provenance table: subject ID, mapping predicate, object ID, mapping
set/version, evidence/source and confidence/disposition. Distinguish exact
equivalence from relatedness or broader/narrower concepts. Do not merge
conditions through arbitrary transitive xrefs, especially different allelic
mechanisms in the same gene. Keep LoF/GoF, tissue and age strata where
scientifically necessary.

For each selected resource, retain its official product URL, immutable
release/revision, actual byte hash, notices/attribution and original evidence.
Qualify active/obsolete identifiers and replacement policies; report exact,
broader, narrower, related, ambiguous and unmapped coverage rather than treating
every xref as exact. Tests must exercise rejected/conflicting mappings and
preserve source labels. A curated source-label match, ontology term integrity,
clinical meaning and statistical benefit are separate checks. Keep unresolved
context visible; do not manufacture a match to improve coverage.

Use immutable reference releases for one frozen analysis; refresh at a new N0/N1
with a documented mapping diff. Freeze knowledge used to construct predictions,
hold out relevant outcome-derived edges, and compare molecular-only,
ontology-only and combined baselines. A phenotype–methylation concordance test
must not define both sides from the same disease label. Every additional source
needs a consumer and an ablation or interpretive purpose; a universal biomedical
knowledge graph is unnecessary initially.

At N1 name the independently measured outcome, eligible feature universe, split
unit and data available at prediction time. Freeze annotation releases, mapping
rules, graph edges and any ontology priors before the held-out outcome is
inspected; fit learned mappings, embeddings and tuning inside training folds. At
N2 report incremental performance, interval calibration, coverage,
source-removal ablations and negative transfer with uncertainty over independent
people/families/studies. Where the available cohorts cannot support such
evaluation, retain ontology context as descriptive annotation and say that
scientific benefit is untested. Multiple sources repeating the same primary
assertion count once for evidence, even when their identifiers differ.

## URL and evidence status

Primary landing pages/terms and the named public account cards were checked
during this review. Some dynamic endpoints are not fully readable in this
environment: OMIM's agreement was robots-blocked; the newer HPO app licence
endpoint returned 404; HMDB's main citation page failed while its
publisher-controlled test mirror supplied the use statement. These limitations
do not become licence clearance. Preserve the earlier public HPO licence source
and confirm exact current asset terms at intake.

The OxO landing page returned a JavaScript application shell. Third-party claims
that all OxO endpoints are retired were not accepted as a verified provider-wide
fact. OxO2's primary publication establishes the newer design; service
deployment/API compatibility remains untested. No OxO API compatibility
requests, assay downloads or checksum verification were performed merely by
opening a URL. HGNC's current download documentation points to its Google Cloud
Storage bucket; the Ensembl data page redirected to its June 2026 archive.
Select an explicit release rather than assuming a landing URL always provides
the latest edition.
