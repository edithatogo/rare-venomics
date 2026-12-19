# T08 — Layered GraphRAG and factorial execution plan

Execute phases strictly in medallion order so the complete data inventory and
layered graph exist before scaling automated analyses.

## Phase 1 — Complete dataset backup (`T09.complete_dataset_backup`)

- [x] Register cross-stream audit and versioned external CPIC snapshot pin
  metadata in `research/registries/dataset-backup-inventory.json` and
  `scripts/dataset_backup_inventory.py` (audit + deterministic `plan-backup`,
  distinguishing unfinished work from received history; the immutable central
  context-engine pin owns capacity and validation).
- [ ] Complete source inventory and rights checks for the 18 pending
  envenomation sources (`envenomation-archive-2026-12-18/coverage.json`) and
  qualify the `2026-12-11` CPIC pin increment without altering immutable
  historical `2026-12-06` pins.
- [ ] Run `publish-hf.yml` (`hosted-pipeline`) so 100% of eligible raw/source
  datasets are backed up immutably to Hugging Face Hub.

## Phase 2 — Silver lake & GraphRAG (`T08.silver_feature_lake`, `T08.layered_hybrid_graphrag`)

- [x] Add per-modality Silver Parquet normalizers (`methylation`, `expression`,
  `proteomics`, `clinical_aggregate`, `pgx_reference`) emitting standardized
  `sample_metadata.parquet` and feature-to-entity maps on HF Hub.
- [x] Extend `scripts/study_evidence_graph.py`, `scripts/rare_disease_graph.py`,
  `tools/catalogue`, `scripts/dense_retrieval.py`, and
  `WP-BIOMED-EMBEDDINGS-01` to materialize Layers 0–2 (Provenance, Biological
  Anchors, Study/Clinical Context + BM25/Biomed embeddings) plus the Layer 3
  schema into a versioned HF Parquet/index snapshot.
- [ ] Verify end-to-end DuckDB `hf://` range reads and hybrid graph+vector
  queries inside GitHub Actions with zero local data files (HTTP byte-range
  checks against published Bronze objects and hybrid queries run in
  `reusable-graphrag-build.yml`; Silver Parquet `hf://` reads pending upload).

## Phase 3 — Modular 4-workflow spine (`T00.modular_workflows`)

- [x] Stand up read-only reusable discovery, Silver planning, GraphRAG and
  analysis-tranche workflows using `$/` self-repository references. The
  existing `publish-hf.yml` remains the separate trusted write boundary.
- [ ] Receive the protected central work-package lifecycle correction and its
  exact context-engine pin. Preserve received history and all source-bound
  evidence; only unfinished records reserve capacity, and held paths remain
  reserved until actual receiving.
- [ ] Qualify same-run artifact ID, checkout revision and SHA-256 handoffs
  from discovery to intake PR and from GraphRAG to metadata-only shards.
  Reuse the producer graph rather than rebuild it for each shard. Keep the
  metadata-only dry-run boundary, reject stale or corrupted payloads, and
  retain append-only retry artifacts. No forced branch resets.
- [ ] Consolidate other redundant single-purpose workflows only after matching
  triggers, permissions, source pins, resource budgets and acceptance gates.
  Keep the trusted Hub publisher and independent scientific/privacy lanes
  separate. Verify the actual scheduled discovery intake PR route.

## Phase 4 — Incremental factorial pipeline (`T08.factorial_analysis_pipeline`)

- [x] Standardize existing stream consumers (`methylation_cpg`,
  `regional_pathway`, `transcriptomics_response`, `venom_proteomics`,
  `clinical_toxinology`, `pgx_corpus_replay`, `cross_layer_concordance`) under
  one tranche CLI contract and declarative tranche registry.
- [x] Implement the content-addressed factorial planner diffing desired cells
  against `gold/results_index.parquet`, emitting `not_applicable`/`held`
  receipts for unlinked/incompatible pairs, and sharding delta cells across
  GitHub Actions matrix workers.
- [x] Wire completed Tier 1 `exploratory_atlas` and Tier 2 frozen confirmatory
  Gold summaries back into Layer 3 of the Layered Hybrid GraphRAG snapshot.
