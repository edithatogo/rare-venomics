# Conductor project context

Read [agent instructions](../AGENTS.md), the selected [work
package](work-packages.json)
and its deterministic context packet first. Milestone readiness remains in
[dependencies.json](dependencies.json); [tracks.md](tracks.md) is generated from
it.
Current delivery policy is in [workflow.md](workflow.md), domain rules in
[effective policy](policy/current.md), and historical decisions in
[policy history](policy/history/README.md).

- [Work-package pilot and acceptance](tracks/t00-work-packages/index.md)
- [Product](product.md)
- [Product guidelines](product-guidelines.md)
- [Technology and data contracts](tech-stack.md)
- [General style guide](code_styleguides/general.md)
- [Workflow](workflow.md)
- [Tracks and execution dependencies](tracks.md)
- [A01–A08 repository and Hub assurance](tracks/t00-assurance/index.md)
-
  [Medallion-first layered GraphRAG and factorial pipeline][t08-graphrag-track]
-
  [Cross-stream capability crosswalk and just-in-time reuse](capability-crosswalk.md)
- [Machine-readable milestones](dependencies.json)
- [Setup receipt](../research/qualification/setup-receipt.md)
- [Source intake receipt](../research/qualification/initial-source-receipt.md)
- [Ponytail decisions](../research/ponytail-decisions.md)
- [Dataset rights](../research/dataset-rights.md)
- [Literature map](../research/literature/README.md)
-
  [Experiments and publication bundles](../research/experiment-publication-plan.md)
-
  [Executable Hub arrival graph, factor plans and source dispositions](../research/experiments/README.md)
-
  [Acquisition, publication and scientific admission reconciliation](../research/qualification/acquisition-admission-2026-12-08/README.md)
-
  [Observed Trusted Publisher acceptance](../research/qualification/hf-trusted-publisher-2026-12-08/README.md)
- [Backend audit](../research/methylation-backend-audit.md)
- [Rust additions and SeSAMe-rust assessment](../research/rust-port-roadmap.md)
- [Medallion layout](../research/medallion-layout.md)
- [Resources and hosting](../research/resources-hosting-reuse.md)
-
  [Ontology context implementation and source receipt](../research/qualification/ontology-context-2026-11-24.md)
-
  [Ontology and annotation priorities](../research/resources-hosting-reuse.md#ontology-and-annotation-priorities)
-
  [Genomic and cell-response model selection, alternatives and overlap audit](../research/model-selection-2026-11-28.md)
-
  [Free hosted-first execution and conditional local runners](../research/local-development.md)
- [Strict development and CI contract](../research/ci-plan.md)
-
  [Repository ownership, native hooks and pinned receiving integration](../research/repository-integration.md)
-
  [Accepted source/receiving increment and actual strict evidence](../research/qualification/contracts-hooks-2026-11-23.md)
-
  [HM450 preprocessing/annotation contract and executable recipe](../research/preprocessing-qualification.md)
-
  [HM450 QC/p-value v1 history and executable recipe](../research/qc-qualification.md)
-
  [Native QC v2 semantics, curated GCT and executable qualification](../research/native-qc-qualification.md)
-
  [Cohort-source curation and actual held declarations](../research/qualification/t01-cohort-curation-2026-11-23.md)
-
  [8 December cohort/covariate replay](../research/qualification/t01-cohort-resolution-2026-12-08.md)
-
  [8 December programme readiness and remaining production work](../research/qualification/research-program-readiness-2026-12-08.md)
-
  [Current identity and covariate source evidence](../research/qualification/t01-identity-covariates-2026-11-23.md)
- [Clinical journal routing](../research/journals.md)
-
  [Actual Hub metadata publication and remaining raw transfer](../research/qualification/hf-metadata-publication-2026-11-22.md)
-
  [7 December engineering acceptance review](../research/qualification/engineering-acceptance-2026-12-07.md)

## Current clinical information resource

The [Irukandji clinical guide and eAtlas documentation inventory][clinical-info]
connect primary clinical sources, the 51-field codebook, the new 17-field
literal review, and the preserved report/care and sweating comparisons.
Scientific readiness remains in the existing dependency registry.

[clinical-info]: ../research/analyses/irukandji-clinical-information-2026-12-13/README.md

## Scientific streams

- **Rare Disease (Rare Omics Atlas):** existing T01–T05 and applicable T07
  milestones; unchanged scientific priority and identifiers.
- **Clinical Toxinology:** [V01 source reconciliation, clinical information
  extraction and research opportunities](tracks/v01-toxinology/index.md),
  tracked by
  [issue #30](https://github.com/edithatogo/rare-venomics/issues/30). V01
  retains human events, clinical outcomes and their source ownership.
- **Comparative Venomics:** [V02 animal variation, venom evidence and clinical
  linkage](tracks/v02-comparative-venomics/index.md). The [29 November
  source-feasibility assessment](tracks/v02-comparative-venomics/feasibility.md)
  records the available evidence, source corrections and a decision to narrow
  source work while holding the proposed clinical comparison. The bounded
  metadata replay and assessment are [accepted and
  archived](archive/v02_source_feasibility_20261129/index.md). Current
  [milestone scopes](dependencies.json) record completed, frozen finite-study
  results for the selected 14-animal Bothrops profiles and the same V01-owned
  14-pair clinical pilot. Additional sources and new contrasts retain their own
  admission requirements; no additional matched clinical pairs are established.
  The
  11 December direction adds independent `V02.animal_results` alongside the
  existing linked clinical endpoint.
- **Cross-stream:** existing [T06](tracks/t06-toxin/index.md) now also owns
  independent
  host-response results. Genetic susceptibility remains conditional on
  separately admissible linked genotype, exposure and response data. The
  independent streams retain shared tooling and explicitly qualified links.
- **Shared:** T00 governance, T08 catalogue, T09 data releases, existing
  ontology, literature, method and publication controls. Shared infrastructure
  is not shared biological replication. No new Conductor installation or
  separate ticketing system.

The [machine-readable V01 milestones](dependencies.json) are independent of
methylation-specific prerequisites. PRs #28, #36 and #37 are now received; the
rare-disease scientific scope is unchanged. V01's initial four-object metadata
release and its generated manifest/provenance are published and
immutable-read-back verified at HF `f1d26042e9b1c4d087b84ef709ba5bbab3811e94` by
the actual Trusted Publisher job; see the [8 December
receipt](../research/qualification/hf-trusted-publisher-2026-12-08/README.md).
The earlier credential failure remains historical evidence in the [accepted
implementation/preflight
correction](archive/v01_publication_preflight_20261127/index.md). The acquired
public subsets can enter scoped clinical QC; unreleased originals
and scientific inference retain their own holds. See the [acquisition and
release
record](tracks/v01-toxinology/acquisition.md).

## Execution rule

Schedule ready milestones, not numeric track labels. T00 context enables T01
discovery and a synthetic/committed-corpus backend baseline. Patient-data
inference requires T01 analysis admission, the selected T07 backend, actual
revision-bound qualification on the eligible hosted route or documented approved
fallback and an analysis-specific N1 freeze. Optional Rust ports and unneeded
model layers remain separate branches.

A source manifest, completed code test, statistical acceptance and an
institutional decision are different receipts. Never satisfy a missing criterion
by renaming it. When an external prerequisite is unavailable, record its owner,
resolution and affected downstream milestones; continue independent authorised
work.

The owner's 24 November ontology extension is implemented within existing
T01/T03/T04/T05 responsibilities. T01 qualifies selected source bytes and
catalogue context; the consuming scientific track evaluates any predictive or
interpretive benefit. Optional ontologies and knowledgebases do not become
universal prerequisites, and disease annotations do not become observed
participant phenotypes.

## 11 December — independent source and analysis routes

The owner authorises independent V01, V02 and T06 streams plus linked studies.
The
[source expansion package](../research/qualification/venomics-source-expansion-2026-12-11/README.md)
records exact source acquisition, rights, remaining access requirements and
separate publication outcomes. Independent aggregate, animal and host-response
results have applicable admission milestones in the existing dependency graph.
The original joint V01/V02 question and conditional genetic-susceptibility
question retain their linked evidence requirements. Source preservation does
not trigger scientific execution.

## 19 December — P0 delivery and medallion prerequisites

The owner's 19 December priority order supersedes the earlier sequence for
modular workflow engineering. Time-critical reference preservation, Bronze
backup (`T09.complete_dataset_backup`) and Conductor lifecycle/modular workflow
work (`T00.modular_workflows`) can progress in parallel where ownership and
receiving boundaries permit. GitHub Actions execution and eligible Hugging Face
backup retain the existing hosting and retention policy. Bronze backup,
harmonized Silver tables (`T08.silver_feature_lake`) and Layers 0–2 of the Layered
Hybrid GraphRAG (`T08.layered_hybrid_graphrag`) still precede scaling the two-tier
factorial pipeline (`T08.factorial_analysis_pipeline`). Bounded engineering
receipt does not complete broader scientific milestones. See the [GraphRAG and
factorial track][t08-graphrag-track].

[t08-graphrag-track]: tracks/t08-graphrag-factorial/index.md

## 19 December — performance engineering and Rust maturity

The [T07 performance and migration plan][performance-rust-plan] connects
shared repository-standards F04 harness inheritance, complete SeSAMe numerical
and masking repair, P1 QC/enrichment ports and the later library roadmap.
Implementation and method acceptance remain open at their stated scopes.

[performance-rust-plan]: tracks/t07-backend-qualification/performance-and-rust-plan.md
