# Cross-stream capability crosswalk

Owner directions 25 and 29 November 2026. Read this with
[milestones](dependencies.json), [execution order](tracks.md) and
[workflow](workflow.md). One Rare-Venomics repository, three scientific streams
sharing the existing engineering work. This crosswalk identifies reuse and the
next real consumer, not an additional milestone/status register. The existing
plans, dependency graph and issue/PR receipts remain authoritative for readiness
and acceptance. T02 Kabuki remains the Rare Disease critical path; V01 is
independently scheduled. T06 has an independent host-response route and remains
the conditional genetic
susceptibility bridge under the 11 December owner direction.

## Capability ownership and just-in-time triggers

1. Shared capability / existing owner: Programmatic acquisition and source
   receipts — T08 catalogue; [existing CLI](../tools/catalogue/README.md)

   Rare Disease consumer: T01 source/reference intake

   Clinical Toxinology / Comparative Venomics consumers: V01.01 and later
   eligible omics; V02 source feasibility

   First use and smallest shared increment: Now: reuse official API, exact
   identifiers, bounded HTTP/hash/cache patterns and source-specific allowlists.
   Add an adapter only after a real source response and consumer require it.

   Evidence before reuse / boundary: Exact source identities, response
   integrity, schema and safe projection. Do not mix human event text into
   public catalogue or alter existing rare-disease seed.

2. Shared capability / existing owner: Source, study and biological/event
   identity — T01 and V01 data owners

   Rare Disease consumer: T01.01–T01 admission, T02 independent replication

   Clinical Toxinology / Comparative Venomics consumers: V01.02 clinical
   event/report overlap; V02 animal, specimen, pool and exposure linkage

   First use and smallest shared increment: Now: reuse study–report–dataset
   reconciliation, original-source joins and explicit unknown/overlap
   dispositions. Event/assay schemas remain domain-specific.

   Evidence before reuse / boundary: Distinguish accession, assay, specimen,
   person/event, report and care contact; require independent evidence, not a
   common identifier or two publications.

3. Shared capability / existing owner: Literature and novelty —
   [N0–N3](../research/novelty-priority-protocol.md)

   Rare Disease consumer: E2/E3 then T03–T05

   Clinical Toxinology / Comparative Venomics consumers: V01.02/04/05 and V02
   question-specific feasibility/N1

   First use and smallest shared increment: Now: reuse saved exact queries,
   dated provider receipts, publication–dataset links, original versus
   incremental analyses; evaluate Searchright/Sourceright at actual export
   boundary.

   Evidence before reuse / boundary: Verified DOI/PMID and coverage, overlap and
   novelty limits, no forced new provider or duplicate review system.

4. Shared capability / existing owner: Semantic context — T01.09a / T03–T05

   Rare Disease consumer: Existing MONDO, HPO, Uberon/CL and qualified
   annotation maps

   Clinical Toxinology / Comparative Venomics consumers: V01.02/03
   clinical/exposure mappings; V02 documented taxon/specimen context

   First use and smallest shared increment: Now: reuse source/version/rights and
   exact/broader/ambiguous/unmapped semantics; only add required
   HPO/exposure/taxonomy terms after an observed mapping gap.

   Evidence before reuse / boundary: Source-literal and evidence preserved,
   direction and coverage tested, annotation never becomes observed phenotype.
   No ontology graph service.

5. Shared capability / existing owner: Evidence/document extraction — T01
   original study source replay; V01.03

   Rare Disease consumer: Molecular eligibility, original-control provenance and
   study overlap

   Clinical Toxinology / Comparative Venomics consumers: V01 clinical features,
   chronology and uncertainty; V02 animal/assay source spans

   First use and smallest shared increment: Use existing deterministic source
   replay and source spans; evaluate CiteWeft/established NLP only if actual
   available text exceeds baseline. Share extraction provenance/validation
   concepts first, not a speculative generic NLP engine.

   Evidence before reuse / boundary: Independently adjudicated reference, locked
   event/study split as applicable, error and abstention, negation and
   temporality; privacy and appropriate local processing.

6. Shared capability / existing owner: Source and scientific QC — T01/T07 and
   V01 owners

   Rare Disease consumer: Source-specific preprocessing, sample/control origin,
   covariates, biological independence

   Clinical Toxinology / Comparative Venomics consumers: V01.02 clinical event
   QC; V02 animal identity, pooling, assay QC and linkage uncertainty

   First use and smallest shared increment: Now: reuse fail-closed admission and
   separate technical/scientific receipts. Keep HM450 QC and clinical event QC
   in their respective tracks.

   Evidence before reuse / boundary: Actual input hashes, exclusions, design
   estimability, independent reference and appropriate device/institution. No
   transfer of methylation-specific method acceptance.

7. Shared capability / existing owner: Typed data exchange and methods — T07,
   existing [technology policy](tech-stack.md)

   Rare Disease consumer: Qualified methylation contrasts, annotation and
   pathway models

   Clinical Toxinology / Comparative Venomics consumers: V01.04/05 epidemiology;
   V02 admitted comparative analysis; T06 host-response questions

   First use and smallest shared increment: Use original formats/JSONL and
   simple CSV first; Arrow/Parquet or shared numerical functions only when a
   named actual consumer needs them. Qualify selected method at its existing
   owner, not twice.

   Evidence before reuse / boundary: Identical semantics/IDs/units/nulls,
   uncertainty, independent numerical reference and consuming domain contract.
   Rust > Julia > Python > R after suitability; no generic inference engine or
   forced port.

8. Shared capability / existing owner: Hosting, releases and governance —
   T00/T09, [publisher](../tools/hf-release/README.md)

   Rare Disease consumer: Source-linked Bronze and existing reviewed release,
   optional raw mirror

   Clinical Toxinology / Comparative Venomics consumers: V01/V02 metadata and
   separately cleared outputs

   First use and smallest shared increment: Now: same official Hub client,
   manifest/allowlist/hash/read-back and runner policy; separate release IDs and
   paths, existing Hub ID.

   Evidence before reuse / boundary: Actual exact-byte transfer, source-specific
   rights and institution/disclosure decision. GitHub code/metadata only, Hub
   storage only; a public URL is not approval to redistribute.

9. Shared capability / existing owner: Reporting and interpretation — existing
   N0–N3 / StandardFlow candidate

   Rare Disease consumer: Clinical rare-disease reporting and selected
   validation claims

   Clinical Toxinology / Comparative Venomics consumers: CINEX/STROBE/RECORD as
   applicable to the actual design

   First use and smallest shared increment: Use existing reporting lifecycle and
   manuscript bundles. Reuse qualified StandardFlow packs only where
   appropriate; no new reporting engine.

   Evidence before reuse / boundary: Complete prespecified analysis families,
   negative findings, limitations, source/claim links; publication gate does not
   mean clinical validity.

10. Shared capability / existing owner: Cross-stream scientific question —
    [T06](tracks/t06-toxin/index.md)

    Rare Disease consumer: Host genotype/phenotype research

    Clinical Toxinology / Comparative Venomics consumers: Envenomation exposure
    and heterogeneous host response

    First use and smallest shared increment: Conditional only: use shared
    evidence representations and already qualified methods when independently
    admissible data support an identifiable question.

    Evidence before reuse / boundary: Separate admission, quantitative evidence,
    rights, independent validation and N1. No implied causal linkage between
    unpaired studies; no redirection of existing rare-disease programme.

11. Shared capability / existing owner: Quantitative Silver Lake and Layered
    Hybrid GraphRAG — [T08][t08-graphrag-cw] (`T08.silver_feature_lake`,
    `T08.layered_hybrid_graphrag`)

    Rare Disease / Clinical Toxinology / Comparative Venomics / T06 consumers:
    All streams share Layer 0 (provenance), Layer 1 (HGNC/Ensembl, UniProt,
    MONDO, HPO, Uberon/CL, taxa, drugs/toxins), Layer 2 (studies, clinical
    context, BM25 + dense Biomed embeddings), and Layer 3 (Gold result edges).

    First use and smallest shared increment: Extend `study_evidence_graph.py`,
    `rare_disease_graph.py`, `tools/catalogue`, `dense_retrieval.py`, and
    `WP-BIOMED-EMBEDDINGS-01` into immutable Hugging Face Parquet/index
    snapshots queried via DuckDB `hf://`, with zero always-on servers.

    Evidence before reuse / boundary: Complete Layers 0–2 before scaling
    factorial analyses. GraphRAG guides discovery and pairing only; numeric
    inference reads immutable Hugging Face files directly.

12. Shared capability / existing owner: Incremental Sharded Factorial Runner —
    [T08][t08-graphrag-cw] (`T00.modular_workflows`,
    `T08.factorial_analysis_pipeline`)

    Rare Disease / Clinical Toxinology / Comparative Venomics / T06 consumers:
    Standardized stream tranche CLIs (`methylation_cpg`, `regional_pathway`,
    `transcriptomics_response`, `venom_proteomics`, `clinical_toxinology`,
    `pgx_corpus_replay`, `cross_layer_concordance`).

    First use and smallest shared increment: Content-addressed cell keys
    diffed against `gold/results_index.parquet`, sharded across GitHub Actions
    matrix workers, writing Tier 1 `exploratory_atlas` summary edges to
    Layer 3 and explicit `not_applicable`/`held` receipts for unlinked pairs.

    Evidence before reuse / boundary: Tier 2 confirmatory claims retain N0–N3
    and frozen protocol gates.

[t08-graphrag-cw]: tracks/t08-graphrag-factorial/index.md

## Execution rule (Ponytail full)

At the start of each ready batch, name its actual scientific consumer and any
concrete upcoming consumers in the other streams, then choose reuse / small
extension / existing external tool / defer. Where consumers need the same
semantics, qualify the smallest common capability once at its existing owner
immediately before the first consuming task. If another use is only
hypothetical, keep the first implementation narrow and reusable at its existing
boundary; do not introduce a shared library, service, extra project or
dependency for a speculative consumer. Record the selected decision and exact
receiving evidence in the owning existing plan/PR; do not copy status here.

- Preserve each stream's current prerequisites, including N0/N1, source rights,
  applicable institutional and actual-device gates. A completed shared technical
  contract is not clinical inference or scientific admission. No blanket
  prerequisites across streams.
- Existing T01/T07/T02 scientific work continues in its established order.
  V01.01 source retrieval and literature metadata can proceed in parallel when
  paths and source rules permit. V01.02/03 must await actual event data and
  appropriate permissions; a missing source is a hold, not a reason to build
  infrastructure.
- Reuse current strict verification, exact-current-base native-hook replay,
  privacy, dependency and provider checks. Review and merge one bounded
  increment when accepted; preserve failure receipts and verify receiving main;
  prune only observed merged heads. Update the owning track and GitHub issue;
  archive only the completed increment. Do not edit or merge competing drafts
  without their owner and acceptance.
- Do not add capabilities just to fill this crosswalk. If an extension has no
  consumer, delete/defer it; if two consumers' scientific semantics differ,
  share only source/IO/assurance, not the method or admission decision.

## Immediate sequence

1. Reuse the [received T09 preservation
   increment](archive/t09_ready_source_preservation_20261208/index.md): all 16
   registered input releases have immutable verification, including V01
   metadata/aggregates and the December catalogue consumed by the existing audit
   adapter. Follow the [actual publication
   receipt](../research/qualification/acquisition-admission-2026-12-08/source-publication-attempt-3.json)
   and [V01 acquisition record](tracks/v01-toxinology/acquisition.md). The
   institutional determination for current use is received; remaining source
   access, scientific QC and N1 retain their own evidence requirements.
2. Use the existing official sources and acquisition code for a bounded data
   intake with receipt. Prioritise resolving event-level access and public
   aggregate/source metadata, not an ontology or NLP platform. Do not transfer
   human records into GitHub/Hub.
3. When actual bytes permit, do V01.02 structured/source reconciliation. Reuse
   source and evidence conventions from T01, and qualify any genuinely shared
   increment there or in its existing capability owner. Only then select a
   useful V01.03 extraction baseline.
4. Reconcile any changed dependency or consumer in the existing graph and owning
   plan as part of the same receiving change; do not duplicate track state in
   the crosswalk. T09 original scope is now complete: the
   [estate and actual schedule
   receipt](../research/qualification/t09-estate-schedule-2026-12-08.md)
   records both observed boundaries. Full acquisition of the 29-accession
   inventory and scientific admission remain incomplete; keep T06 conditional
   and rare-disease E2/E3 priority unchanged.

## First Comparative Venomics consumer

[V02](tracks/v02-comparative-venomics/plan.md) initially needs a cited source
and
linkage assessment. Reuse V01 source records and T08 catalogue conventions.
V01 continues to own patient events and clinical QC; V02 owns the animal and
venom evidence. Add an acquisition adapter, mapping or analytical method only
when the selected input exposes a concrete gap. The accepted
[offline metadata replay](../scripts/venomics_metadata.py) checks the four
acquired
provider responses through the existing Python runtime and test discovery.
The [provenance
follow-up](../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
reuses that boundary and corrects the curated interpretation. No new runtime
dependency, workflow or second catalogue is required.

## Conditional T06 pharmacogenomic reference (6 December 2026)

[Issue #117 and T06
plan](tracks/t06-toxin/plan.md#6-december--upstream-pharmacogenomics-and-clinical-toxicogenomics-issue-117):
T06 owns the bounded human PGx reference/receiving benchmark and clinical
susceptibility feasibility; use the existing T08 source receipt, V02 reference
identity and V01 clinical outcome ownership. Qualify unmodified PharmCAT plus
documented external inputs only; defer any custom receiver until an observed
gap. The [complete clinical reference resource
assessment](tracks/t06-toxin/reference-resources.md) includes all previously
proposed sources and the wider ClinPGx ecosystem, with individual dispositions,
shared ownership and no blanket implementation requirement. CTD and curated
venom reference metadata must retain direct/inferred evidence and distinct
scientific admission; no new resource integration yet. No new catalogue,
service, fork, or scientific stream; no toxin activity/interaction prediction.
Keep the existing T02 priority and VenomSeq scope.

For the T06 known-call reference consumer, prefer the existing Rust catalogue
and versioned ClinPGx/CPIC/PharmVar data; use a small source-specific exact
lookup only as needed. PharmCAT is a pinned comparator rather than a required
runtime. See the [bounded receiving
candidate](../research/qualification/t06-native-pgx-reference-2026-12-06.md);
source rights, native verification and scientific admission remain separate.

## 7 December — consolidated engineering preparation

The [medallion engineering
sequence](../research/medallion-layout.md#7-december--engineering-complete-science-pending-sequence)
is the owner-directed batching order within existing tracks. The
[domain standards and export
boundaries](../research/interoperability.md#7-december-2026--standards-selection-and-receiving-boundaries)
identify OMOP CDM 5.5 for admitted clinical events, Phenopackets for rare
disease phenotype/genotype, MIAME/MINSEQE and native matrices for assays,
and Darwin Core/OBIS for animal evidence. Shared provenance and exact file
contracts remain T00/T08/T09-owned. V01 owns clinical event and CDM projection;
T01 owns cohort identity, T07 assay/method, V02 animal identity and linkage.
No shared patient/animal identity namespace, invented longitudinal records,
universal OMOP store, or new scientific gate for unrelated streams.

Current bounded pre-CDM routing candidate uses the existing V01 extraction
fact type in a separate file, without touching competing extraction PR #113.
It is a routing check, not a complete ETL, concept mapping or admission.
Local focused tests on Python 3.13.5: missing-module failure before
implementation; then five tests passed, 21/21 statements and 14/14 branch
outcomes in the new module. Existing extraction dependency blob
acd60609c28ae62deb63bd46f848df689913f873 matched the pinned base.
Full repository strict validation and actual native hook replay remain
required on the exact receiving tree; no hosted or scientific acceptance
claimed by these local checks.

## 11 December — independent streams and shared linkage

The owner now authorises independent V01 aggregate/event, V02 animal and T06
host-response research. Reuse the same publisher and source-disposition
registry.
Each source has one owner and may have multiple documented consumers.
Source preservation is distinct from its question-specific N0/N1 admission.
The linked V01/V02 result retains one protocol and receipt; a missing clinical
link does not hold the independent animal or host-response route.
