# T08 — Layered GraphRAG and factorial execution plan

Execute phases strictly in medallion order so the complete data inventory and
layered graph exist before scaling automated analyses.

## Phase 1 — Complete dataset backup (`T09.complete_dataset_backup`)

- [ ] Audit all 29 core datasets, 49 additional sources, 18 pending
  envenomation sources (`envenomation-archive-2026-12-18/coverage.json`), and
  external reference portfolios (`T06` CPIC) against `pipeline.json`.
- [ ] Complete source inventory and rights checks for pending sources; adopt
  versioned dated external snapshot pins (fixing upstream `2026-12-11` CPIC
  drift without altering immutable historical `2026-12-06` pins).
- [ ] Decouple declarative dataset/tranche registries from runner code and
  unblock `MAX_PACKAGES = 100` via received-package archival or central limit
  update in `edithatogo/repository-standards`.
- [ ] Run `publish-hf.yml` (`hosted-pipeline`) so 100% of eligible raw/source
  datasets are backed up immutably to Hugging Face Hub.

## Phase 2 — Silver lake & GraphRAG (`T08.silver_feature_lake`, `T08.layered_hybrid_graphrag`)

- [ ] Add per-modality Silver Parquet normalizers (`methylation`, `expression`,
  `proteomics`, `clinical_aggregate`, `pgx_reference`) emitting standardized
  `sample_metadata.parquet` and feature-to-entity maps on HF Hub.
- [ ] Extend `scripts/study_evidence_graph.py`, `scripts/rare_disease_graph.py`,
  `tools/catalogue`, `scripts/dense_retrieval.py`, and
  `WP-BIOMED-EMBEDDINGS-01` to materialize Layers 0–2 (Provenance, Biological
  Anchors, Study/Clinical Context + BM25/Biomed embeddings) plus the Layer 3
  schema into a versioned HF Parquet/index snapshot.
- [ ] Verify end-to-end DuckDB `hf://` range reads and hybrid graph+vector
  queries inside GitHub Actions with zero local data files.

## Phase 3 — Modular 4-workflow spine (`T00.modular_workflows`)

- [ ] Stand up reusable `workflow_call` modules (`_discovery-intake`,
  `_hf-backup`, `_graphrag-build`, `_analysis-tranche`) using `$/`
  self-repository references.
- [ ] Consolidate redundant single-purpose workflows onto the four modules and
  enable scheduled discovery auto-PR intake.

## Phase 4 — Incremental factorial pipeline (`T08.factorial_analysis_pipeline`)

- [ ] Standardize existing stream consumers (`methylation_cpg`,
  `regional_pathway`, `transcriptomics_response`, `venom_proteomics`,
  `clinical_toxinology`, `pgx_corpus_replay`, `cross_layer_concordance`) under
  one tranche CLI contract and declarative tranche registry.
- [ ] Implement the content-addressed factorial planner diffing desired cells
  against `gold/results_index.parquet`, emitting `not_applicable`/`held`
  receipts for unlinked/incompatible pairs, and sharding delta cells across
  GitHub Actions matrix workers.
- [ ] Wire completed Tier 1 `exploratory_atlas` and Tier 2 frozen confirmatory
  Gold summaries back into Layer 3 of the Layered Hybrid GraphRAG snapshot.
