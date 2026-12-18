# T08 — Layered GraphRAG and factorial specification

## 1. Execution and persistence boundary

- **Hosted-only execution:** All discovery, ingestion, graph construction, and
  eligible analyses run on GitHub Actions (`ubuntu-24.04` default). Pluggable
  remote compute (such as `colab-compute-dispatch.yml`) is invoked only for
  rare >14 GB or GPU workloads behind the same tranche CLI.
- **Zero local retention:** No repository clone or dataset payload is required
  on a personal machine. GitHub Actions streams inputs and publishes immutable
  artifacts to Hugging Face Hub (`edithatogo/rare-venomics`) via OIDC.

## 2. Dual-store Hugging Face medallion separation

Raw numeric matrices (450k CpG probes, RNA expression, MS peaks) are never
embedded directly into GraphRAG nodes or vectors:

1. **Bronze Backup (`T09.complete_dataset_backup`):** Immutable raw/original
   source files and rights/SHA-256 manifests published via `publish-hf.yml`.
2. **Quantitative Silver Lake (`T08.silver_feature_lake`):** Harmonized
   per-modality Parquet tables (`silver/<modality>/<dataset_id>/*.parquet`),
   `sample_metadata.parquet`, and feature-to-entity maps (CpG-to-gene/region,
   peptide-to-UniProt/toxin, star-allele-to-gene/drug). Queried on demand in
   GitHub Actions via DuckDB `hf://` range reads without full downloads.
3. **Layered Hybrid GraphRAG (`T08.layered_hybrid_graphrag`):** Versioned
   immutable Parquet + index snapshot on HF Hub (`graphrag/<snapshot>/`) with
   zero always-on database servers:
   - **Layer 0 (Provenance):** Datasets, HF files, SHA-256, licences, access.
   - **Layer 1 (Biological Anchors):** HGNC/Ensembl genes, UniProt proteins,
     Reactome/GO pathways, MONDO diseases, HPO phenotypes, Uberon/CL tissues,
     NCBI taxa, and ChEMBL/CPIC drugs/toxins.
   - **Layer 2 (Study & Clinical Context):** Publications, cohorts,
     biological units, clinical/exposure records, QC/exclusion flags, plus
     BM25 lexical and dense Biomed embedding shards.
   - **Layer 3 (Derived Gold Results):** Structured summary edges (effect
     sizes, q-values, direction, enriched pathways, concordance) written back
     by completed factorial runs so every new dataset is cross-queryable.

## 3. Graph-before-analysis gate

Automated factorial scaling (`T08.factorial_analysis_pipeline`) depends on
completing Bronze dataset backup, Silver feature tables, and GraphRAG Layers
0–2 (`T08.layered_hybrid_graphrag`). This guarantees that every dataset and
linkage anchor is resolved before combinatorial execution begins.

## 4. Modular 4-workflow spine (`T00.modular_workflows`)

Converge fragmented single-purpose workflows onto four reusable `workflow_call`
building blocks invoked via `$/` self-repository references:

1. **`_discovery-intake`:** Scheduled connector sweep (GEO, PRIDE/MassIVE,
   CPIC/ClinPGx, EuropePMC/Searchright) opening batched intake PRs with
   validated licences, hashes, and versioned external snapshot pins.
2. **`_hf-backup` (`publish-hf.yml`):** Manifest validation, public fetch,
   rights/hash gate, OIDC Bronze upload, and Silver Parquet normalization.
3. **`_graphrag-build`:** Builds/updates Layers 0–2 (and merges Layer 3 Gold
   edges) into a versioned immutable HF Hub snapshot.
4. **`_analysis-tranche` (`factorial-run`):** Single generic runner taking
   `(tranche_id, batch_manifest, graphrag_rev)` and archiving Gold receipts.

## 5. Content-addressed incremental factorial and governance

- **Content-addressed cells:** Every cell is keyed by
  `cell_id = sha256(tranche_version + params + sorted(input_sha256s) +`
  `graph_rev)`. A planner diffs desired cells against
  `gold/results_index.parquet` on HF Hub and schedules only missing or
  invalidated cells.
- **Sharded execution:** Cells are grouped into `(tranche, shard_k)` batches
  to stay within GitHub Actions' 256-job matrix and 20-concurrent-job limits.
- **Two-tier factorial governance:**
  - **Tier 1 (`exploratory_atlas`):** Automated execution for
    modality-compatible single datasets and for multi-layer pairs that share a
    verified Layer 1 or Layer 2 bridge. Incompatible or unlinked pairs emit
    explicit `not_applicable` or `held` receipts.
  - **Tier 2 (Confirmatory):** Promising cross-layer hypotheses surfaced by the
    GraphRAG are promoted into frozen protocols (`freeze.json`) with N0–N3
    novelty/priority checks and strict independent replication.
- **Quantitative boundary:** Hybrid GraphRAG drives discovery, pairing, and
  routing only. Statistical analyses read immutable HF Silver/Bronze files
  directly and never compute over RAG-summarized numbers.
- **Registry decoupling:** Dataset and tranche declarations live in declarative
  registries decoupled from runner code, paired with resolving the
  `MAX_PACKAGES = 100` archival cap in `conductor/work-packages/`.
