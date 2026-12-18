# Planned technology and data contracts

Status: source-reviewed candidates; the owner fork's existing corpus was
replayed in an isolated workspace, but no scientific backend is accepted for the
atlas. **Preference: Rust > Julia > Python > R**, after scientific suitability.
See [selection policy](../research/language-dependency-triage.md) and [candidate
audit](../research/rust-candidate-audit.md).

1. Function: Typed metadata / results

   Preferred candidate to assess: Rust Polars, Arrow/Parquet

   Reference / fallback and gate: DataFusion CLI if SQL suffices; retain a
   simpler existing DuckDB query. One engine per stage

2. Function: HPO / ontology / intervals

   Preferred candidate to assess: `hpo`, `ontolius`, `bedrs`/`gia`, each only
   when needed

   Reference / fallback and gate: Semsimian only for a real weighted/negated
   phenotype need; its Python-free build is unverified. Preserve full HPOA
   evidence; qualify MONDO and coordinates

3. Function: Raw Illumina array QC

   Preferred candidate to assess: No complete Rust replacement qualified

   Reference / fallback and gate: R minfi/SeSAMe reference; SeSAMe2 C CLI
   candidate with licence, mask and platform conformance gates

4. Function: Differential CpG models

   Preferred candidate to assess: Owner MassDynamics-derived `limma-rust`
   (`limma-core`)

   Reference / fallback and gate: Original 104-test corpus plus fresh public
   synthetic R slice pass (110 tests); supported API/label/consumer contract,
   target-device and fixed M-matrix acceptance still required; global
   moderation/FDR

5. Function: DMR / probe-aware enrichment

   Preferred candidate to assess: Exact validated DMR / missMethyl workflow
   until suitable replacement

   Reference / fallback and gate: Generic Rust enrichment or interval grouping
   does not reproduce the method

6. Function: Networks

   Preferred candidate to assess: `petgraph` with only required algorithm crates

   Reference / fallback and gate: `rustworkx-core`, `leiden-rs`, or alternative
   `graphrs`; signed/multilayer objective and holdout checks

7. Function: Hierarchical inference

   Preferred candidate to assess: Assess `nuts-rs` with a qualified
   model/gradient route

   Reference / fallback and gate: Julia Turing fallback/reference; a sampler
   alone is not a full probabilistic model language

8. Function: Biochemical kinetics

   Preferred candidate to assess: `diffsol`; `rebop` or `differential-equations`
   for their specific stochastic processes

   Reference / fallback and gate: Julia Catalyst/SciML where reaction
   construction or semantics require it; quantitative data first

9. Function: Ranked expression enrichment, later

   Preferred candidate to assess: Native `rsfgsea` CPU classic mode if required

   Reference / fallback and gate: Exact fgsea comparison; not a substitute for
   missMethyl's array correction

10. Function: Frontier kernels / derivatives

    Preferred candidate to assess: Existing Rust facilities; num-dual before
    experimental Enzyme where sufficient

    Reference / fallback and gate: No initial GPU/AD stage; CPU float64
    reference. Python only for a required specialist method

**File boundaries:** Parquet for typed columnar tables of metadata/results;
Arrow IPC for selected interchange; original IDAT retained; HDF5 or another
labelled chunked matrix format if required, with explicit sample/probe axes. Do
not melt an entire methylation matrix to billions of rows just to use Parquet.
Files avoid language embedding and do not promise zero-copy reads across
separate processes.

**Dual-store Hugging Face split (18 December):** Keep quantitative assay tables
in `silver/<modality>/<dataset_id>/*.parquet` (streamed on GitHub Actions via
DuckDB `hf://` range reads) and store the Layered Hybrid GraphRAG
(`nodes.parquet`, `edges.parquet`, BM25, and dense Biomed embedding shards) in
`graphrag/<snapshot>/` on Hugging Face Hub with zero always-on database
servers. See [the GraphRAG and factorial track][t08-graphrag-ts].

[t08-graphrag-ts]: tracks/t08-graphrag-factorial/index.md

**Schema rules:** stable `study_id`, `assay_id`, `sample_id`, documented
`participant_id`, `disease_id`, `mechanism_id`, `ontology_release`, `platform`,
`tissue`, `coordinate_build`, `feature_id`, `model_version`,
`source_provenance`; null is not false. Record beta/M units, transformations,
masks, tested feature universe and multiple-testing method separately.

**Cross-language gate:** when implementation is authorised, round-trip one
synthetic Arrow/Parquet table through the actual producer and consumers. Check
IDs, null/NaN, numeric precision, list/categorical types, schema and provenance;
semantic equality is separate from byte-identical file hashes. Pin independently
versioned Arrow/Polars/runtime implementations. Add no unused runtime just to
test every possible language.

The [focused backend audit](../research/methylation-backend-audit.md)
distinguishes the actual owner fork from the historical sinmojito review.
Neither faer nor statrs is installed in the owner fork; additions are
conditional. It also records SeSAMe2's float64-test versus production-export
distinction. The [local development policy](../research/local-development.md)
requires official Actions runners and records the purchase-verified M1 Max/32 GB
and i9/128 GB/RTX 4060 8 GB hardware. [Reference/hosting
decisions](../research/resources-hosting-reuse.md) stage additional ontologies
and reuse existing account assets. The isolated Rust baseline is not a runner
installation or an accepted atlas backend. See the [initial setup
receipt](../research/qualification/setup-receipt.md).
