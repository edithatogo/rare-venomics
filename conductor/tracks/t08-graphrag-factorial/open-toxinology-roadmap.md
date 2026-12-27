# Open-data toxinology and toxicology capability roadmap

Owner direction: 23 December 2026 (Australia/Brisbane). Planning audit base:
[052ce446c0d07c45549a8b1f6213e207909a643c](https://github.com/edithatogo/rare-venomics/commit/052ce446c0d07c45549a8b1f6213e207909a643c).
This is an additive capability plan, not another readiness ledger, scientific
protocol or claim of execution. Apply Ponytail (full): extend existing owners,
contracts and hosted workflows; no duplicate catalogue, engine or publisher.

## 1. Scope and admission

Start with Irukandji syndrome, associated taxa and Australian marine
envenomation. Expand the same capabilities to other marine/terrestrial
envenomation, clinical poisoning, environmental exposure and public-health
burden, with relevant international comparators. Define each discovery census
by provider, topic, taxonomic aliases, geography, time, version and cutoff.

**Public/open only for new work.** Require legitimate ordinary public access
without privileged accounts, individual application, custodian permission or
private routes, plus a verified compatible research-use basis. Public
availability, open licensing, noncommercial terms and redistribution are
distinct. Mirror only exact objects with verified public redistribution
rights. Eligible public but non-redistributable sources may remain
source-linked with lawful ordinary public retrieval; no private mirror as a
workaround. If reuse itself is unclear, hold. Private, controlled, request-only,
confidential and unreleased payloads are excluded: no requests, downloads,
ingestion, analysis or new consumer linkage. Record only lawfully public
metadata and the exclusion reason. Preserve immutable historical receipts and
frozen results without reopening them or selecting private inputs for this
extension. Do not infer that prior owner authority makes a dataset open.

Public clinical material still requires privacy review, safe aggregation,
source-specific ethics and disclosure controls. Exclude identifying narratives,
row keys, identifying combinations and small-cell disclosure from release or
retrieval indexes. Biomedical work is observational, descriptive and clinical:
no toxin design, optimisation, functional enhancement, new experimental
perturbations or unsafe aggregation. No sequence or assay payload is selected
merely because it is public; apply existing domain safety and relevance gates.

All discovery, acquisition, normalisation, quantitative analyses, validation
and artifact generation for this extension run on eligible GitHub Actions
runners. Reuse existing reviewed workflow calls and resource budgets; no local
analysis, private compute or external compute dispatch. Hugging Face stores
eligible immutable artifacts through the existing trusted publisher and actual
readback. No blanket publication, clinical deployment, paid compute or
third-party contact is authorised by this plan.

## 2. Source completeness audit and discovery

See the [23 December bounded public-source metadata census][public-census].
Its candidate dispositions and unresolved provider enumeration are not
source-admission or preservation decisions.

Preserve the following starting evidence without repeating completed work:

- [V01 source register](../v01-toxinology/sources.md) and
  [12 December qualification](../../../research/qualification/venomics-evidence-resolution-2026-12-12/README.md):
  original October 2017 CSV and historical WFS (265 keys), expanded November
  2018 CSV (1,081 keys), and CSIRO IPT versions 1.0, 1.10 and 1.11 (same
  expanded keys). Source records are not unique cases, people or independent
  cohorts. The underlying unreleased database and forecasting input, native
  historical workbook and unknown linkage retain their distinct dispositions.
- [13 December clinical inventory](../../../research/analyses/irukandji-clinical-information-2026-12-13/README.md):
  1,013 source-classified sting rows, 51-field codebook, and 17-field literal
  audit. Public aggregate evidence release only; do not re-ingest private
  clinical profiles or count all rows as confirmed Irukandji.
- [V02 source census](../../../research/qualification/v02-data-inclusion-2026-12-14/README.md):
  nine historical entries and thirteen later source families; explicitly not
  exhaustive. Selected originals and source references differ from complete
  file inventories. Existing private source material is not a new input.
- [18-source envenomation coverage](../../../research/qualification/envenomation-archive-2026-12-18/coverage-2026-12-19.json):
  retain denominator, pending/held dispositions and original receipts.
  The incumbent T09 package owns its completion. Do not restart it.
- [Clinical release receiving](../../../research/qualification/dependency-refresh-2026-12-13/pr257-clinical-receiving.json):
  41 remote objects at Hub revision 48f963be2bcfd961a115c208ee531a1db8f0a3cc.
  Retain the overall workflow failure despite the verified bounded release.
  Current independent full-Hub census remains a future hosted task.

Priority discovery leads (not newly verified acquisitions):

- **Domain** CSIRO and marine data
  - **Public sources to census** CSIRO Data Access Portal and marine IPT,
    eAtlas, AODN/IMOS, Research Data Australia, Keesingia gigas
    sightings/strandings, Jellyfish Database Initiative, public forecasting
    artifacts
- **Domain** Biodiversity/ecology
  - **Public sources to census** ALA, OBIS, GBIF, WoRMS, museum/university
    repositories; accepted names, synonyms and uncertain identifications; AIMS
    and Bureau of Meteorology environmental summaries
- **Domain** Clinical/surveillance
  - **Public sources to census** Open article tables and supplements, AIHW, ABS,
    public state injury/ED and lifesaving aggregate reports, public
    poison-information surveillance and official clinical guidelines
- **Domain** Biomedical context
  - **Public sources to census** Publicly licensed observational study tables,
    public article/metadata repositories, accession discovery and existing
    qualified reference metadata; no unrestricted molecular payload sweep
- **Domain** Economic/population
  - **Public sources to census** ABS population, geography and SEIFA; AIHW
    utilisation, IHACPA public cost and pricing releases, MBS/PBS, public
    workforce, transport/retrieval and published utility/cost estimates
- **Domain** Research discovery
  - **Public sources to census** DataCite, Crossref, PubMed, Europe PMC,
    institutional repositories and existing Searchright provider/catalogue
    contracts

Resolve aliases and scope by primary provider, not search-result count.
Include negative searches, failed providers, pagination and cutoff coverage.
For each dataset record stable identifier, canonical provider/version,
original and derived representation relationships, geography/time/unit,
inventory denominator (unknown if unavailable), access and licence evidence,
reuse and redistribution, disclosure risk, rights-compatible consumer,
expected/received objects, hashes and immutable release identity or hold.
Retain explicit excluded-private, rights-held, unavailable, duplicate,
source-linked-public and verified-mirrored dispositions. Count datasets,
versions, files and biological units separately. Completeness is relative to a
dated reproducible census, not a promise to find every future deposit.

## 2a. Comparative animal genomic evidence coverage — 24 December 2026

Owner-directed continuation of the P0 discovery capability, not a new track,
scientific protocol, or claim of search execution. Audit base: Rare Venomics
`755e2154a5b6e86a6c0bb412cd496f5c7d017a06`; observed upstream Searchright
`78d0e298332a44691247454224cf648eb6b2edf0`. Existing receiver profile
`human-methylation-candidates` and its 18-query rare-disease subscription
remain unchanged. PR389 established reusable Searchright receiving; PR450
records a verified metadata snapshot with ten completed and eight failed
requests, not exhaustive coverage. The existing V02 catalogue and 23 December
public-source census are bounded starting evidence, not complete genomic
inventories. Preserve their source dispositions and historical rights decisions.

### Scope and success criterion

Start with Australian marine and terrestrial biodiversity relevant to clinical
envenomation, then consider international comparative evidence where a named
descriptive clinical or biodiversity question warrants it. Define the
geographic scope, accepted taxonomic context and synonyms from authoritative
taxonomy, inclusion criteria and versioned cutoff before evaluating coverage.
Track published study-level evidence and non-sensitive aggregate repository
coverage, not a comprehensive aggregation of venom-associated molecular
sequences, toxin gene/variant annotations, functional activity measurements or
downloadable molecular payloads. No unrestricted molecular search, accession
harvest, sequence/function linking, toxin ranking, payload mirror, automated
acquisition or new model training is authorised by this planning increment.
Separately proposed molecular work must have an independently assessed,
specific legitimate scientific consumer and applicable domain-safety, source,
rights, method and N0/N1 admission; public availability alone is insufficient.
Do not convert an exclusion or unresolved provider into a successful zero.

Completeness means accounted-for coverage of the reviewed, finite metadata
scope as of its cutoff, not every extant or future animal dataset. Report
eligible, excluded, unavailable, partial, failed and unassessed coverage
separately; never claim that study counts equal unique datasets, specimens,
animals or independent cohorts. Preserve source-reported versus adjudicated
taxonomy and distinguish Australian occurrence, study locality and specimen
provenance. Review relevance, scope, privacy, safety, rights and publication
separately; hold ambiguity. Retain prior accepted evidence without reopening
private or controlled sources.

### Ownership and capability sequence

- **Turn grouping** 1
  - **Incumbent owner** V02 with T08
  - **Deliverable and receiving checkpoint** Reconcile prior study-level
    inventory and existing coverage receipts; write a bounded
    clinical/biodiversity evidence question, scope and exclusion register. No
    live search or molecular-source expansion.
- **Turn grouping** 2
  - **Incumbent owner** Searchright upstream with T08
  - **Deliverable and receiving checkpoint** Inventory generic existing public
    catalogue/bibliographic capabilities, their documented coverage and
    limitations; reconcile producer revision and failed requests. Reuse
    supported provider contracts; defer unsupported capabilities, do not add a
    domain-specific harvesting adapter.
- **Turn grouping** 3
  - **Incumbent owner** T08
  - **Deliverable and receiving checkpoint** Specify and review a study-level
    metadata-only receiving contract and aggregate coverage report using
    existing receipts and inert fixtures. Preserve the human methylation
    profile; no new automatic subscription or molecular identifiers/payloads.
- **Turn grouping** 4
  - **Incumbent owner** T08 with V02
  - **Deliverable and receiving checkpoint** Qualify the finite reviewed
    evidence scope on eligible GitHub Actions using existing supported discovery
    mechanisms only after scope and safety review; retain
    negative/failed/partial outcomes and adjudicated aggregate counts. No
    sequence retrieval or operational molecular catalogue.
- **Turn grouping** 5
  - **Incumbent owner** V02 with T09
  - **Deliverable and receiving checkpoint** Reconcile duplicate published
    evidence, uncertain taxonomic/specimen claims and rights; preserve eligible
    reviewed non-sensitive summaries with exact existing manifest and immutable
    Hub readback. Do not mirror raw data.
- **Turn grouping** 6
  - **Incumbent owner** T08 Silver
  - **Deliverable and receiving checkpoint** Use existing typed
    metadata/aggregate contracts and installed hosted runtime; qualify grain,
    missingness, provenance, replay and query correctness. No new schema or
    database unless demonstrated necessary.
- **Turn grouping** 7
  - **Incumbent owner** T08 retrieval, only if justified
  - **Deliverable and receiving checkpoint** Compare ordinary structured and
    lexical retrieval against any existing graph alternative on representative
    safe clinical/biodiversity evidence questions. Require verified edges and
    citations, no molecular-function graph or inferred links.
- **Turn grouping** 8
  - **Incumbent owner** Root integrator
  - **Deliverable and receiving checkpoint** Reconcile actual receipts,
    independently scoped agent-panel findings, current-base native-hook/hosted
    checks and protected receiving-main verification; report bounded coverage,
    residual gaps and next approved question.

These groupings are proposed turn-sized capability checkpoints, not separate
PRs, fixed time estimates, actual agent assignments or new milestone IDs.
Multiple compatible turns can share a single candidate. A turn may stop on
a genuine prerequisite; no acceptance without evidence. For each turn return
current base/head, path ownership, exact reviewed inputs and outputs, actual
checks, unresolved dispositions and one next safe action. The root integrator
serialises all shared path changes and merges; read-only preparation may
overlap. Do not start a new worker or competing package for an incumbent
reservation.

Use existing `WP-T08-SEARCHRIGHT-CATALOGUE-01` for the producer/receiver
boundary; `WP-T09-ENVENOMATION-INTAKE-01` for its already selected finite
source inventory; `WP-T08-MEDALLION-CONTRACTS-01` for typed Silver and
retrieval qualification. V02 owns scientific scope; V01 owns human clinical
events. This roadmap package owns planning only. Recheck the actual producer
and consumer revisions, open PRs and writer reservations before implementing.
No new top-level track, workflow, scheduler, publisher, graph engine,
credential, paid service or scientific status transition is proposed.

## 3. Capability tranches and receiving gates

The [public-context Silver receiving candidate][public-context] extends the
existing received AIHW slice with two fixed, source-linked public ABS-derived
reference tables. Actual hosted materialization and publication remain
separate incumbent T08 receiving steps.

These are deliverable groupings, not new milestone IDs or status claims.
Use the canonical [dependencies](../../dependencies.json) and existing active
packages; their owners integrate changes to reserved paths. Independent,
already-admitted studies retain their existing scoped prerequisites.

- **Order** P0 discovery
  - **Existing owner/milestone** T08.api_catalogue; V01.source_metadata;
    V02.source_feasibility; T06.toxicology_sources
  - **Minimum receiving output** Dated provider/alias census, explicit
    public-only eligibility and completeness ledger
- **Order** P0 preservation
  - **Existing owner/milestone** T09.complete_dataset_backup; T09.hf_publication
  - **Minimum receiving output** Existing exact-byte manifest, source rights,
    immutable eligible Hub readback, all gaps reconciled; public source-linked
    inputs separately counted
- **Order** P1 harmonisation
  - **Existing owner/milestone** T08.silver_feature_lake;
    V01.clinical_source_qc; V02.animal_evidence
  - **Minimum receiving output** Typed source-bound tables, mapping uncertainty,
    units, overlap/QC, safe projections and hosted DuckDB/Parquet query receipts
- **Order** P1 evidence retrieval
  - **Existing owner/milestone** T08.layered_hybrid_graphrag;
    T01.ontology_context
  - **Minimum receiving output** Qualified provenance/entity/context graph,
    cited retrieval evaluation and immutable snapshots
- **Order** P1 analysis
  - **Existing owner/milestone** T00.modular_workflows;
    T08.factorial_analysis_pipeline; V01/V02/T06 science owners
  - **Minimum receiving output** Compatible cells only, frozen study contracts,
    exact-input hosted execution, full uncertainty and negative results
- **Order** P2 synthesis
  - **Existing owner/milestone** Existing Gold, N0–N3 and publication owners
  - **Minimum receiving output** Cross-study synthesis and conditional Platinum
    products with reproducible source-to-result lineage

Keep separate source, byte, method, scientific, disclosure and publication
gates. The fixed 18-source package and active T08 medallion package remain the
incumbents; do not add competing registry writers or retarget their branches.
Use actual role-separated agent-panel reviews (source/rights, domain science,
statistics/economics, reproducibility/privacy as applicable), retain dissent,
reviewed identities and repairs; never fabricate review or waive existing gates.

## 4. Scientific and decision analysis families

For each family define question, population, observation unit, estimand,
source support, comparators, design, methods, uncertainty, missingness,
multiplicity and validation before admission. Factorial planning enumerates
compatible cells, not every possible pair. Mark non-estimable/held cells and
report full families. Exploratory outputs are not confirmatory evidence.

- **Family and owner** V01 clinical
  - **Planned analyses subject to public-data feasibility** Syndrome/diagnostic
    certainty, symptoms, chronology, clinical course, care pathways,
    utilisation, outcomes and documentation uncertainty; source-stratified
    descriptive analysis and evidence synthesis; prognostic validation or
    comparative treatment assessment only with independent eligible observations
    and credible confounding control
- **Family and owner** V01 epidemiology
  - **Planned analyses subject to public-data feasibility**
    Ascertainment/overlap, seasonal and secular trends, geographic and
    environmental associations, age/sex strata, rate standardisation and
    uncertainty, bias/missingness and sensitivity analysis; incidence only with
    defensible numerator, denominator and coverage; aggregate analysis where
    person/event identity is unavailable
- **Family and owner** V02 ecology and biomedical
  - **Planned analyses subject to public-data feasibility** Observational taxon
    distributions, reporting/sampling bias, specimen and life-stage provenance,
    non-sensitive descriptive summaries of existing qualified measurements and
    clinical literature; distinguish observational ecology from culprit
    identification, verified event linkage from mere spatial/temporal
    coincidence
- **Family and owner** T06 host response
  - **Planned analyses subject to public-data feasibility** Existing qualified
    public clinical and observational host-response evidence; descriptive
    phenotypic and pathway context, source heterogeneity and independent
    replication when supported; no inferred individual susceptibility or new
    mechanistic intervention claims
- **Family and owner** V01 economic / burden
  - **Planned analyses subject to public-data feasibility** Resource use and
    cost-of-illness from compatible public aggregates; direct medical costs,
    retrieval/transport, workforce and societal costs where evidenced; cost
    year, currency, perspective and unit definitions; incidence/prevalence-based
    burden, DALY/QALY estimates only with defensible duration,
    disability/utility and population evidence
- **Family and owner** V01 health services and policy
  - **Planned analyses subject to public-data feasibility** Budget impact,
    service capacity, equity and remoteness, access scenarios, prevention and
    clinical-service evaluations using public aggregates; scenario and
    probabilistic sensitivity, structural uncertainty, external validation and
    value-of-information where parameters support them
- **Family and owner** Cross-stream synthesis
  - **Planned analyses subject to public-data feasibility** Systematic/scoping
    reviews, evidence maps, meta-analysis or narrative synthesis as appropriate,
    overlap-safe estimates, heterogeneity and transportability;
    publication-quality evidence tables with traceable claims

Use aggregate geographic linkage at compatible vintages; never infer
individual residence/exposure or causality from area-level relationships.
Hospital separation, ED attendance, retrieval, encounter, incident, person,
observation, assay and publication are distinct units. Fee schedules, prices,
funding weights and actual economic costs are distinct. Do not impute
unobserved care quantities, outcomes or rates as facts. Label scenario inputs
and assumptions. For decision models report calibration/validation, parameter
source, ranges, correlation, sensitivity and alternative structures. Use
established methods appropriate to each scientific question.

## 5. Reuse the repository estate before implementing

The following public repositories were confirmed by connected GitHub
inspection; their README scope is not a production qualification. Prefer a
pinned published interface and a named consumer; obtain actual producer and
receiver verification, licence compatibility, numeric/semantic parity and
source evidence. Reuse a simple export or method before adding runtime coupling.

| Existing repository | Candidate reuse and boundary |
| --- | --- |
| [searchright](https://github.com/edithatogo/searchright) | Existing discovery/catalogue integration; reproducible literature searches, export IDs, prior-art and bibliometrics |
| [sourceright](https://github.com/edithatogo/sourceright), [citeweft](https://github.com/edithatogo/citeweft) | Citation identity and evidence spans; qualify against deterministic public-document baseline, no invented clinical assertions |
| [standards_check](https://github.com/edithatogo/standards_check) | Canonical StandardFlow successor, applicable reporting packs (PRISMA, STROBE/RECORD, CHEERS as supported), not legacy duplicate renderer |
| [rareburden-commons](https://github.com/edithatogo/rareburden-commons) | Public aggregate burden, hierarchy and overlap-safe aggregation, parameter uncertainty, GATHER and provenance; qualify toxinology semantics separately |
| [digitalequity](https://github.com/edithatogo/digitalequity) | Public ABS/SEIFA geography, population, area-level access and denominator contracts; no individual linkage or unqualified transfer of causal estimates |
| [global-medicines-atlas](https://github.com/edithatogo/global-medicines-atlas), [reimbursement-atlas](https://github.com/edithatogo/reimbursement-atlas) | Current public medicines and reimbursement exports, including public MBS/PBS where qualified; do not treat listed fees or prices as observed resource costs |
| [NationalWeightedActivityUnitWrapper.jl](https://github.com/edithatogo/NationalWeightedActivityUnitWrapper.jl), [dapane](https://github.com/edithatogo/dapane) | Existing NWAU command boundary and successor routing; qualify exact public pricing year/inputs and accepted provider before use; no duplicate calculator or private parameters |
| [microcosting_healthworkforce](https://github.com/edithatogo/microcosting_healthworkforce) | Publicly reusable, dated workforce unit-cost method only; exclude nonpublic inputs and validate applicable conditions |
| [careops-sim](https://github.com/edithatogo/careops-sim) | Conditional aggregate service-capacity and DES scenario model; no clinical simulation claim or individual data; compare simple spreadsheet/analytical baseline first |
| [limma-rust](https://github.com/edithatogo/limma-rust) | Existing qualified numerical boundary only for supported, relevant already-approved statistical methods; no unqualified method extension |
| [repository-standards](https://github.com/edithatogo/repository-standards) | Canonical Conductor, CI, governance, medallion profiles, release and provenance; propose shared improvements upstream rather than fork |

Private clinical registry/simulation projects and private datasets are out
of scope as sources and dependencies; only public documentation or publicly
released interfaces can be considered later. No other repository is changed
by this package. Record real integration gaps at producer owners after
a representative consumer fails or a capability is proven missing.

## 6. Medallion and retrieval decision

Retain [existing medallion layout](../../../research/medallion-layout.md)
and [T08 specification](spec.md).

- Bronze: immutable eligible public originals or exact source references,
  provider identities, licences, checksum and receiving evidence.
- Silver: typed, versioned harmonised clinical, occurrence, environmental,
  study, assay-context, utilisation, cost and denominator tables with domain
  contracts, provenance and linkage uncertainty.
- Gold: study-specific validated tables, estimands, effects/uncertainty,
  complete families, diagnostics and frozen protocol/receipts.
- Platinum: **conditional logical publication/synthesis profile**, not a new
  database, mandatory pipeline stage or duplicated Gold. Use when a named
  consumer requires reusable cross-study evidence tables, burden estimates,
  economic or service decision-model outputs, evidence-to-policy summaries,
  or publication packages beyond Gold. Require versioned contributing Gold
  identities, overlap-safe synthesis, parameter/assumption registry, review,
  uncertainty, scope/rights, full lineage, stable schemas and immutable
  readback. A single-study report can stay Gold; an ordinary export is not
  Platinum. Start with a manifest and small tables under the existing Hub
  layout only after one real qualifying consumer. No new Hub repository.
  No automatic publication or clinical/policy recommendation from synthesis.

Use existing T08 Layer 0 provenance, Layer 1 entity anchors, Layer 2 study
context, and Layer 3 qualified Gold result links. Add pointers to accepted
Platinum outputs only if the first real consumer requires them. The graph
links datasets, publications, taxa, phenotype/clinical concepts, geography
and economic parameters with evidence, uncertainty, validity period and
typed relationship provenance. Keep observed source edges distinct from
inferred or curated associations, unknowns, and explicit non-links. Do not
index sensitive source-level data or dense numerical matrices.

Start with existing immutable Parquet/JSON graph, DuckDB SQL/joins and BM25.
Retain the existing graph-before-factorial-scaling gate. Qualify explicit
graph traversal for multi-hop questions; add dense semantic retrieval or
hybrid GraphRAG only if representative cited queries outperform the simpler
baseline materially on correctness, coverage, precision/recall, citation
support, latency, cost, maintenance, reproducibility and disclosure risk.
Compare lexical, SQL, graph and hybrid variants with held-out source-linked
queries and abstention. No mandatory embedding/LLM invocation, graph service,
vector database or new index framework. Quantitative jobs read the exact
immutable data, never RAG-generated numeric summaries. Graph changes only
invalidate dependent analyses when relevant input identity changes.

Retain immutable file/manifest storage. Iceberg/DuckLake are conditional
only for demonstrated transactional table update, multiwriter, incremental
evolution or large-table management needs; not for ordinary reproducibility
or read-mostly releases. Keep independently reproducible standard file exports.
No storage migration or infrastructure is warranted by this plan alone.

## 7. Measured infrastructure adoption gate

Decision, 23 December 2026: retain the current stack. Do not introduce
additional infrastructure on the basis of catalogue size, speculative
future growth, layer naming or a failed source/scientific gate.
Use the existing GitHub Actions, immutable Hugging Face manifests,
Parquet, DuckDB, pinned retrieval and trusted publication path.
The first Platinum candidate requires no additional service.

The [four-stage hosted qualification run][platinum-run] at candidate
`a01cb255b3bb2d06dec685c8fb00fd7daf54093b` passed all four jobs.
Provider-reported compressed artifact identities and observed log spans:

| Job | Artifact ID | ZIP bytes | First-to-last job log span (s) |
| --- | ---: | ---: | ---: |
| normalize | 17668425424 | 21879 | 11.234 |
| summarize | 17668130562 | 866 | 11.359 |
| aggregate-replay | 17667526498 | 3084 | 10.693 |
| platinum-synthesis | 17667014623 | 3767 | 12.080 |

The logged interval spans approximately 62 seconds from first job log
to final job log, including inter-job gaps but excluding any initial
queue. Each job has an existing ten-minute timeout. This is one
successful small hosted qualification, not a repeated benchmark,
percentile latency, compute-only timing, memory/disk measurement,
billing estimate or proof of capacity for future whole-source workloads.
The Hub reports 51,157,689,121 bytes of storage across all revisions
at `b3d44791001b18ffc4a49cf7193ef63daf1d9c86`; that is not an active
table size, measured query working set, or proof of a storage limit.
The [existing publication receiving record][manual-receiving] verifies
a nine-object graph snapshot (8,281,274 bytes; 707 node/vector rows)
and the bounded AIHW Silver family. The preserved synthetic performance
canary does not establish performance acceptance. Generic Gold
publication failure and the independent relevance hold remain distinct.

### Evidence required before a technology change

- **Candidate** Iceberg, DuckLake or another transactional table format
  - **Trigger for evaluation, not automatic adoption** A named consumer
    repeatedly needs atomic row/table updates, concurrent commits, incremental
    evolution or large-table maintenance that immutable files plus the existing
    single writer cannot meet. Measure update frequency, writer
    contention/conflicts, rewrite amplification, bytes scanned and recovery.
- **Candidate** Persistent SQL service or managed warehouse
  - **Trigger for evaluation, not automatic adoption** Repeated interactive or
    concurrent demand cannot meet an agreed latency, throughput or resource
    budget using indexed/partitioned Parquet, DuckDB and cached immutable
    exports. Measure actual concurrency, query mix, scan bytes, cold/warm
    latency and maintenance cost.
- **Candidate** Graph/vector database or additional retrieval model
  - **Trigger for evaluation, not automatic adoption** An independently judged
    public-safe retrieval workload materially benefits over existing exact/SQL,
    BM25, traversal and pinned hybrid options. Measure relevance, citation
    support, false links, abstention, index/refresh cost, latency and
    reproducibility. Adjacency alone is not a benefit.
- **Candidate** Distributed compute, GPU or larger runner
  - **Trigger for evaluation, not automatic adoption** A frozen admitted
    workload repeatedly exceeds a reviewed standard-runner time, memory or disk
    budget after profiling, batching, shard sizing and reuse. Compare
    scientifically equivalent whole-family outputs and actual end-to-end
    resource/cost evidence; paid compute requires separate authority.
- **Candidate** Additional scheduler, queue or orchestration service
  - **Trigger for evaluation, not automatic adoption** Measured backlog,
    recovery, workflow constraints or throughput cannot be addressed with
    existing Actions concurrency, artifact handoffs and bounded
    retry/reconciliation. Distinguish provider queue delay, source failure and
    compute time.
- **Candidate** New storage service, repository or permanent serving endpoint
  - **Trigger for evaluation, not automatic adoption** Demonstrated
    rights/availability, durability, access or service-level need not met by the
    existing eligible immutable Hub/release route. Verify actual terms, object
    limits, access and transfer requirements; no private mirror workaround.

Use the existing [T07 performance plan][performance-plan] and central
F04 measurement contract rather than establish another benchmark engine.
For each named workload, agree the service/resource budget and material
benefit threshold before comparison; freeze source, rights, inputs,
method, output oracle, software/runtime and workload size. Record
cold/setup/network and warm compute separately, wall time, peak process
and child RSS with scope, disk and transfer bytes, retries/failures,
concurrency and cost when measurable. Unobserved metrics remain unknown.
Use matched hosted repetitions and uncertainty; keep complete families,
failed and null observations. Prefer a single bounded optimisation
experiment, such as pruning scans, removing copies, caching exact
identities or changing batch size, before a new engine.

Evaluate the simplest adequate existing baseline and then at most
one justified challenger at a time. The proposed upgrade must resolve
the measured deficit materially, preserve output equivalence, provenance,
rights, privacy, reproducibility and independent review, and fit
maintenance and cost budgets. Include an export/rollback route and
owner. A hard requirement such as transaction semantics still needs a
concrete consumer and a demonstrated test; do not wait for data loss.
Otherwise retain the baseline or defer. Missing evidence is not a
permission to deploy, spend, bypass protection or run outside GitHub
Actions. New clinical/scientific acceptance is never inferred from
infrastructure performance.

## 8. Review and handoff

First execute the bounded public-source census under the incumbent T09/T08
owners; reconcile eligibility and immutable readback before adding new
consumers. In parallel, prepare Silver contracts and economic parameter
schemas against metadata and invented fixtures only. Do not promote any
existing scientific milestone or claim a new analysis from this roadmap.
For each subsequent candidate require actual applicable native-hook and
hosted/provider checks, current-base agent-panel review, protected receiving
and exact source/run/artifact evidence. Link accepted outputs to the canonical
dependency graph through its existing integrator. Archive only bounded
received work. No duplicated status register or speculative service.

## 9. P0 public host methylation discovery — 24 December 2026

Owner direction: systematically identify publicly discoverable DNA methylation
datasets relevant to clinical intoxication (including environmental exposure)
and envenomation. This is a metadata-first observational evidence census,
not a new experiment, unrestricted molecular payload sweep, or susceptibility
prediction programme. Apply section 1, existing domain safety and disclosure
gates, and public-only eligibility. No toxin design, optimisation, functional
enhancement, new perturbation experiments or individual susceptibility
inference. Keep ineligible and unknown records as minimal public metadata
with reasons. A comprehensive census is relative to its reviewed scope,
providers, search protocol, cutoff and documented residual coverage.

### Existing contracts and ownership

- Searchright Track 20 owns the shared dataset collection contract; Tracks
  03/04, 06, 11 and 38 own runtime/connectors, identity, source selection and
  live qualification respectively. See its
  [collection contract][sr-contract] and [producer work package][sr-track].
- Rare Venomics `WP-T08-SEARCHRIGHT-CATALOGUE-01` owns collection/filter
  profiles, the existing receiver, native enrichment and publication
  integration. `T08.api_catalogue` and `T09.metadata_publication` are the
  immediate receiving boundaries. Preserve the 18-query rare-disease
  subscription and its immutable results; do not replace that profile.
- Root coordinates this roadmap through `WP-OPEN-TOXICOLOGY-ROADMAP-01`.
  The existing `WP-T09-ENVENOMATION-INTAKE-01` retains the fixed 18-source
  inventory and its unresolved dispositions. Link overlaps rather than
  add denominators or restart its work. `T06.toxicology_sources` owns
  clinical/observational relevance; V01/V02 supply clinical and nonhuman
  observational context. T01/T07 own existing methylation contracts and
  methods, not a second discovery implementation.
- Reuse `catalogue-source-refresh.yml`, the native catalogue, the trusted
  `publish-hf.yml` and T08 medallion contracts. Keep one integrator and one
  writer per path. No new provider runtime, publisher, scheduler, dependency
  graph or independent readiness ledger. Root receives all shared paths
  through their incumbent owners.

### Protocol and provider coverage

Freeze a dated versioned protocol before any hosted search. Define clinical
envenomation, poisoning/intoxication and environmental exposure as separate
broad discovery strata; distinguish acute and chronic exposure, human
clinical, existing nonhuman observational and adjacent non-eligible studies.
Use general clinical terminology and controlled vocabulary aliases, record
their versions, and keep uncertain exposure context held. Include source-
declared DNA methylation/methylome, bisulfite sequencing, methylation-array
and other DNA methylation assay descriptors. Distinguish RNA or histone
methylation, methyltransferase expression, unrelated transcriptomics and
proteomics from measured DNA methylation. Do not equate a title match or
source label with an eligible assay. Include both broad metadata discovery
with modality screening and provider-native assay-field searches where
supported. Record the actual translation and exclusions for each provider;
do not assume equivalent indexing.

- **Coverage tier** A
  - **Source** GEO DataSets, OmicsDI, DataCite
  - **Qualification decision** Existing collection adapters; qualify exact live
    producer and receiver revision, preserve provider-specific failures.
- **Coverage tier** B
  - **Source** BioStudies/ArrayExpress, SRA/BioProject, ENA
  - **Qualification decision** Primary metadata discovery; assess actual
    supported API and reuse existing provider/identity contracts. Add only
    missing approved adapters after contract and live checks.
- **Coverage tier** C
  - **Source** EWAS Catalog, EWAS Data Hub and relevant public epigenomic
    catalogues
  - **Qualification decision** Assess public availability, terms, study-level
    linkage and data versus association-only records; source-linked metadata
    where appropriate.
- **Coverage tier** D
  - **Source** Zenodo, Figshare and institutional deposits
  - **Qualification decision** First use DataCite coverage; add native discovery
    only for demonstrated gaps and lawful metadata access.
- **Coverage tier** E
  - **Source** PubMed, Europe PMC and Crossref
  - **Qualification decision** Existing scholarly discovery route where
    qualified; reconcile publications, dataset accessions and public supplement
    references. No claim that papers themselves contain methylation datasets.

Maintain a reviewed provider-by-scope coverage matrix. For each search retain
native query, profile/version, producer and consumer revisions, source
timestamp/cutoff, request identity, pagination/count outcome, record/export
digest, retry/budget limits, failures and zero-result status. Use bounded
profile partitions and native provider policies; existing collection limits
include 32 requests, and the current Rare Venomics receiver bounds exports to
32 MiB and 10,000 observations. Do not silently truncate, raise ceilings,
bypass rate limits or treat exit zero as complete. Where a provider is
unsupported, blocked, rights-held or inconsistent, preserve the gap. Extend
upstream only when needed; do not implement another downstream provider loop.

### Capability tranches and turn-sized handoffs

These are planning slices under existing milestones, not additional
milestone IDs. Turn counts are estimates for a focused extra-high reasoning
session with approved access, not guarantees of runtime or model capacity.
A turn ends at the next verifiable artifact, independent review/receiving
gate or external hold. Recheck current main, open PRs, path reservations
and exact prior receipts at every continuation.

- **Slice** M0 Protocol
  - **Incumbent owner** T08 + T06, root integrator
  - **Output and acceptance** Reviewed scope, vocabulary version, provider
    census, public-only rules, search/screening and completion contract;
    preserve historic profile.
  - **Indicative turns** 1
- **Slice** M1 Producer readiness
  - **Incumbent owner** Searchright Track 20 with 03/04/06/11/38
  - **Output and acceptance** Current exact source/CI and previously held
    OmicsDI/DataCite outcomes reconciled; supported adapters distinguished from
    advisory sources; protected producer receiving or explicit hold.
  - **Indicative turns** 1–2
- **Slice** M2 Core subscription
  - **Incumbent owner** T08.api_catalogue
  - **Output and acceptance** Disjoint versioned metadata-only profile(s),
    deterministic fixture checks, receiver compatibility, bounded batch plan;
    existing rare-disease subscription unchanged. Protected receiving before
    hosted execution.
  - **Indicative turns** 1–2
- **Slice** M3 Core hosted census
  - **Incumbent owner** T08.api_catalogue + Searchright
  - **Output and acceptance** GitHub Actions execution of the reviewed core
    batches; exact source outcomes and immutable exports, partial/failure
    ledger, native accession enrichment queue.
  - **Indicative turns** 1–3
- **Slice** M4 Coverage extension
  - **Incumbent owner** Searchright Track 20/04/11 and T08
  - **Output and acceptance** Provider gap review; reuse qualified scholarly and
    catalogue routes; bounded additive adapter packages only for demonstrated
    gaps, each with focused tests, live receipt and receiving pin.
  - **Indicative turns** 1–3 per missing adapter or integration
- **Slice** M5 Screening and reconciliation
  - **Incumbent owner** T08 + T06, T01/V01/V02 consultation
  - **Output and acceptance** Each candidate receives measured-modality,
    relevance, access/rights and duplication disposition. Verify primary study
    identity and publication/dataset/version relationships; distinguish samples,
    assays, subjects and cohorts; do not infer independent recruitment.
  - **Indicative turns** 1–3 initially; repeat bounded review batches
- **Slice** M6 Preservation and catalogue
  - **Incumbent owner** T09.metadata_publication, T09.complete_dataset_backup,
    T08.silver_feature_lake
  - **Output and acceptance** Exact metadata export and reviewed profiles
    archived using the existing trusted publisher; source-linked or separately
    approved original-object dispositions; immutable readback and typed
    catalogue replay.
  - **Indicative turns** 2–4 initially; source-dependent
- **Slice** M7 Coverage closure
  - **Incumbent owner** T08/T06/T09
  - **Output and acceptance** Dated coverage report; all planned
    strata/providers reconciled, failed/partial/unsupported and unknown coverage
    explicit, role-separated panel review and receiving evidence. Repeat only
    changed or unresolved partitions on later refresh.
  - **Indicative turns** 1–2

M0 and M1 may proceed in parallel on disjoint paths; M2 waits for applicable
producer compatibility, M3 for protected profile receiving, M5 can screen
completed batches while M4 fills separate coverage gaps, and M6 follows
source-level review. Root serialises overlapping integration. Preserve failed
gates, actual versus simulated review and dissent. No local data processing:
all live searches, validation, candidate materialisation, archival and
readback for this extension run through approved GitHub Actions workflows.

### Definition of completion

- Every declared provider/scope partition has an exact run outcome or
  documented unresolved hold; complete requires exhaustion and consistent
  source counts, not merely a successful workflow. Audit known eligible
  historical seeds and explain missed seeds, overlap and coverage limitations.
- Every observation has a traceable source receipt and screening disposition.
  Keep original observations alongside reconciled study/version/accession
  identities; no deletion inferred from failed searches or duplicate cohorts
  inferred from accession overlap. Counts are separate by provider records,
  unique accessions, reviewed datasets, and biological units when known.
- Metadata archival and original-file preservation are different gates.
  Retain only approved public metadata and eligible reviewed source objects;
  public-source-linked, rights-held, excluded, unavailable and mirrored remain
  distinct. No new raw payload selection merely because metadata matched.
- Confirm exact immutable Hub revision and readback through existing T09
  publication; reconcile the existing Silver catalogue rather than create a
  parallel one. Later scientific use requires independent source, ethics,
  method, biological-unit and N0/N1 admission under the appropriate track.
- Publish a dated coverage and disposition report (no blanket publication
  authority); quantify unresolved coverage rather than assert all worldwide
  deposits have been found. The discovery capability can be received with
  explicit provider holds, but label the census partial until required
  coverage is resolved. No change to canonical milestone readiness from
  this plan alone.

## 10. Hosted archive-first execution and interpretation — 24 December 2026

The owner-approved follow-through is one shared evidence lifecycle with
separate scope and admission boundaries. The distinct host methylation and
comparative animal study-level evidence plans in sections 9 and 2a retain
their original limits; neither grants authority to expand the other. The
latter remains non-sensitive aggregate and study-level metadata only.
Apply the public-only observational boundary, source-specific rights and
privacy review, and the exclusions in section 1 before any receiving action.
The next concrete delivery is a reviewed, finite metadata/aggregate evidence
increment, not a bulk payload acquisition or automated analysis campaign.

- **Handoff** Discovery and screening
  - **Current owner** T08/Searchright with T06 or V02
  - **Required evidence before progression** Reviewed finite scope and provider
    coverage; exact revision-bound outcomes, including failures, exclusions and
    unknowns.
- **Handoff** Archive
  - **Current owner** T09
  - **Required evidence before progression** Existing trusted-main publisher and
    approved exact manifest; source-specific eligibility and rights, immutable
    receipt and verified readback. Source-linked and archived remain distinct.
- **Handoff** Pipeline receiving
  - **Current owner** T08 with applicable T01/T07/T06 owners
  - **Required evidence before progression** Existing typed Silver and
    registered consumer contracts; qualified fixture controls, provenance,
    missingness and applicable method/admission evidence.
- **Handoff** Hosted execution
  - **Current owner** T00/T08 with scientific owner
  - **Required evidence before progression** Existing eligible
    descriptive/observational aggregate analysis interface; frozen question,
    input identities and exact hosted run/output receipts. Retain null, failed
    and held outcomes.
- **Handoff** Interpretation
  - **Current owner** T06 or V02/V01 with role-separated panel
  - **Required evidence before progression** Inspect complete verified aggregate
    outputs, bias, uncertainty, applicability and limitations. Record dissent
    and N2 separately; no automatic scientific, clinical or publication
    acceptance.

Use the existing `catalogue-source-refresh.yml`, `publish-hf.yml`,
`research/experiments/pipeline.json` and applicable existing modular
Silver/analysis interfaces, through their incumbent writers. The current
Hugging Face atlas is `edithatogo/rare-omics-atlas`. All execution and
readback for this extension occur on approved GitHub Actions runners; no
local data processing or new service, scheduler, account setting, credential
or publisher. Successful transfer or synthetic qualification does not imply
scientific readiness. Do not activate a consumer until its independently
reviewed scope, inputs, rights, privacy, method and N0/N1 gates are satisfied.
No toxin optimisation, sequence/function linking, new perturbation,
individual susceptibility prediction or unrestricted molecular payload
collection. Preserve the complete analysis family and all non-inference
boundaries. Eligible reviewed result preservation and public release remain
distinct from computation and interpretation.

### Root integration checkpoint

PR [463][host-plan-pr] and PR [464][comparative-plan-pr] originally modified
the same two roadmap/package paths. This candidate consolidates both
planning scopes without changing the dependency graph, existing active
implementation reservations, or frozen inputs. Retain prior PR460,
the original candidate revisions and both owner-refinement comments as
historical evidence. The actual consolidated head requires fresh applicable
native-hook/hosted checks, independent role-separated review and protected
receiving-main verification. No plan, candidate CI or historical result
substitutes for live discovery, transfer or scientific evidence.

## 11. Rare Omics Atlas lifecycle and Ponytail delivery — 24 December 2026

Owner direction: Rare Venomics is a general, continuously versioned
multi-omics research platform. Methylation is its initial qualified modality,
not its scope limit. The following shared capability increments apply first
to independently eligible benign rare-disease sources. Existing host and
comparative study-level observational boundaries in sections 9–10 do not
expand. Preserve the fixed 18-source denominator and all source-specific
rights, privacy, linkage, method and scientific admission gates.

Use the [T08 specification](spec.md), [T08 plan](plan.md), existing T09
publisher and T00 workflow spine. Root coordinates the incumbent package
owners; these are acceptance slices, not new tracks or readiness IDs.

- **Slice** RV-A1
  - **Existing owner** T01 / T08 catalogue
  - **Smallest independently verifiable deliverable** Manual accession or
    provider URL and Searchright use one reviewed registration and existing
    manifest path. Preserve provider revision, file selection, rights, aliases,
    duplicates and held dispositions.
- **Slice** RV-A2
  - **Existing owner** T09
  - **Smallest independently verifiable deliverable** Existing hosted-pipeline
    push/schedule/manual routes archive eligible exact originals to the current
    Hub; verify immutable bytes and retain failures. One reviewed registration
    must not require bespoke workflow code.
- **Slice** RV-A3
  - **Existing owner** T07 / T08
  - **Smallest independently verifiable deliverable** Bind actual verified
    Bronze arrival to the existing modality adapter, QC and typed Silver
    materialisation. Use native matrices and existing Parquet/DuckDB contracts.
- **Slice** RV-A4
  - **Existing owner** T01 / T07 / T08
  - **Smallest independently verifiable deliverable** Add first-class glycomics
    via a small reviewed processed rare-disease reference, then other needed
    modalities. Preserve measured composition versus resolved structure,
    uncertainty, assay, units, specimen and glycan identifiers; do not force
    gene-only mapping.
- **Slice** RV-A5
  - **Existing owner** T08
  - **Smallest independently verifiable deliverable** Publish an immutable
    quantitative atlas and evidence graph snapshot with verified file
    identities, typed entity links and complete provenance.
- **Slice** RV-A6
  - **Existing owner** T02–T05 / T08
  - **Smallest independently verifiable deliverable** Declare an approved
    method, version, parameters and whole-eligible-atlas or subset selector;
    freeze its resolved cohort/feature set, comparability, linkage, exclusions
    and required grain. Extend beyond pairwise where qualified.
- **Slice** RV-A7
  - **Existing owner** T00 / T08
  - **Smallest independently verifiable deliverable** Reuse the existing
    planner, runner and sole publisher. Advance compatible ready work on
    reviewed arrival or schedule; use immutable inputs and relevant
    method/annotation identities to skip unchanged work. Preserve complete
    result families and all held or failed outcomes.
- **Slice** RV-A8
  - **Existing owner** T02–T05 / T08
  - **Smallest independently verifiable deliverable** Qualify reusable
    rare-disease effect synthesis, pathway enrichment and observational
    network/module analyses; add multi-view methods only when suitable inputs
    and validation support them.

### Fastest route to useful automation

1. Finish the incumbent Silver and discovery receiving candidates before
   modifying their reserved implementation paths. Use the existing
   registration, source dispositions and trusted publisher, not another
   intake queue, upload service or scheduler.
2. Demonstrate one small reviewed public rare-disease URL-to-Bronze-to-Silver
   cycle with actual hosted execution and immutable Hub readback. Prefer
   existing processed inputs and qualified adapters to new raw workflows.
3. Reuse existing graph and scientific consumer contracts for an admitted
   subset analysis; persist the result family and exact input/output identity.
   Demonstrate no unnecessary rerun for unchanged inputs and selective
   invalidation when an applicable source or method changes.
4. Qualify a differently formatted eligible reference, prioritising
   glycomics. Add genomic variation, other epigenomics, metabolomics,
   lipidomics, glycoproteomics and single-cell/spatial representations as
   justified by named consumers. Do not build a universal parser.
5. Scale the approved subset and whole-eligible-atlas planner only after
   those receipts. Quantitative analyses consume the native/typed files,
   not inferred or LLM-generated graph values. Use study-specific controls,
   effect estimates and uncertainties where cohorts are unpaired.

GitHub Actions remains the event, governance and compute boundary and
Hugging Face is durable storage. The graph supports selection and context;
scientific acceptance remains independent. URL submission or graph adjacency
is not authority to fetch, redistribute, pair specimens or execute analyses.
No additional private data, raw venom-related payload scope, toxin design,
functional enhancement, perturbation or clinical deployment is authorised.

### Conditional scientific executor: Nextflow and nf-core

Retain the [7 December orchestration decision][atlas-orchestration] and its
measured adoption criteria. Native Actions and existing qualified CLIs are
the default. If a maintained, version-pinned nf-core workflow genuinely
replaces bespoke multi-step processing for a benign rare-disease consumer,
evaluate Nextflow as the single challenger instead of automatically piloting
Snakemake first. Array methylation and sequencing methylation are different
workloads; existing frozen methods remain the reference, and a candidate
must be appropriate to the actual platform.

Use a bounded synthetic or benign public-reference comparison on GitHub
Actions with no paid compute. Compare whole-output semantics, method
compatibility, actual wall time, selective reruns, restart behavior,
held/failure propagation, resource use and maintenance cost. Preserve the
existing immutable result index as cross-run authority; an ephemeral
Nextflow work directory is not durable resume. Require actual receipts,
review and rollback before adoption. No new scheduler, hosted orchestration
service or dependency installation is approved by this planning change.
Do not move discovery, rights, cohort selection or Hub publication into
Nextflow. Do not replace a qualified method without its own acceptance.

### Receiving and ownership

Root incorporates these increments through incumbent T08/T09/T00 and
scientific owners after their current protected receiving. The existing
[T08 implementation handoff][atlas-implementation] retains its active scope.
No canonical milestone status is changed by this specification. Fresh
applicable installed-hook, hosted checks, actual independent role-separated
review and protected receiving are required for the exact candidate.

[atlas-orchestration]: ../../../research/acquisition-orchestration-2026-12-07.md
[atlas-implementation]: https://github.com/edithatogo/rare-venomics/pull/462#issuecomment-8015449513

[host-plan-pr]: https://github.com/edithatogo/rare-venomics/pull/463
[comparative-plan-pr]: https://github.com/edithatogo/rare-venomics/pull/464

[sr-contract]: https://github.com/edithatogo/searchright/blob/78d0e298332a44691247454224cf648eb6b2edf0/docs/dataset-collection.md
[sr-track]: https://github.com/edithatogo/searchright/blob/78d0e298332a44691247454224cf648eb6b2edf0/conductor/tracks/20-broader-discovery/dataset-collection-20261218.md

[public-census]: public-source-census-2026-12-23.json
[public-context]: ../../../research/qualification/public-context-silver-2026-12-23/README.md

[platinum-run]: https://github.com/edithatogo/rare-venomics/actions/runs/51344586462
[manual-receiving]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/manual-publication-receiving-2026-12-20.json
[performance-plan]: ../t07-backend-qualification/performance-and-rust-plan.md
