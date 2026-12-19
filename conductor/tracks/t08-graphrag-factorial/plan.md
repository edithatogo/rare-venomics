# T08 — Layered GraphRAG and factorial execution plan

Execute in the owner's 19 December priority order below. This plan describes
work and acceptance boundaries; `conductor/dependencies.json` remains the sole
mutable milestone-readiness record. Historical completed scopes do not imply
that their broader preservation or scientific extensions are complete.

## Delivery priorities

| Priority | Work |
| --- | --- |
| P0 | Preserve time-critical reference assets |
| P0 | Complete Bronze dataset backup |
| P0 | Remove Conductor scalability bottlenecks |
| P1 | Build the Silver feature lake |
| P1 | Complete layered hybrid GraphRAG |
| P1 | Implement the factorial analysis engine |
| P1 | Advance Rust and performance engineering |
| P2 | Scale scientific studies |
| P2 | Mature automation and assurance |
| P3 | Conditional storage and compute extensions |

The P0 streams can progress in parallel when their ownership and receiving
boundaries permit. Complete the Bronze, Silver and graph prerequisites before
scaling factorial analyses. Existing independently admitted studies and Rust
qualification retain their scoped dependencies; a held source does not create
a blanket hold on unrelated work. Use the existing publisher and qualified
storage components; introduce no second catalogue, scheduler or publication
route.

The [existing performance and Rust plan][performance-plan] governs the parallel
P1 method work: profile first, retain independent numerical and masking parity,
and qualify each selected port before substitution. Source, transfer, method,
scientific and external certification acceptance remain distinct.

[performance-plan]: ../t07-backend-qualification/performance-and-rust-plan.md

## Phase 1 — Complete dataset backup (`T09.complete_dataset_backup`)

- [x] Register cross-stream audit and versioned external CPIC snapshot pin
  metadata in `research/registries/dataset-backup-inventory.json` and
  `scripts/dataset_backup_inventory.py` (audit + deterministic `plan-backup`,
  distinguishing unfinished work from received history; the immutable central
  context-engine pin owns capacity and validation).
- [ ] Reconcile time-critical reference members individually: preserve exact
  archive/member identity, verify private retention where required, resolve
  source-specific rights, and receive any eligible durable CI-readable release.
  A replacement transport carrier is not the original archive; regenerated
  or redacted bytes cannot silently replace historical pins.
- [ ] Complete source inventory and rights checks for the 18 pending
  envenomation sources (`envenomation-archive-2026-12-18/coverage.json`) and
  qualify the `2026-12-11` CPIC storage increment without altering immutable
  historical `2026-12-06` scientific pins.
- [ ] Run the existing `publish-hf.yml` (`hosted-pipeline`) for reviewed eligible
  inputs, then reconcile immutable readback against the complete source/file
  denominator. Keep missing, held, failed and duplicate dispositions explicit;
  a count of registered releases alone does not prove complete dataset backup.

## Phase 2 — Silver lake and GraphRAG (`T08.silver_feature_lake`, `T08.layered_hybrid_graphrag`)

- [x] Declare five modality column contracts and deterministic Silver table
  descriptors, including sample-metadata and feature-map URI plans. Validate
  required identifiers and reject embedded dense-matrix keys.
- [ ] Implement and qualify typed Parquet normalisation, harmonisation,
  sample linkage and feature-to-entity mappings for each admitted source.
  Preserve units, genome builds, nullability, mapping uncertainty, rights
  and source identities; publish eligible outputs through the existing
  trusted publisher with immutable readback.
- [x] Build content-addressed JSON metadata Layers 0–2 from registered
  releases and the existing study graph, with BM25, deterministic token-hash
  projections and neighbour retrieval, plus a basic Layer 3 edge container.
- [ ] Integrate qualified biological entities and feature mappings, reuse
  the existing biomedical/dense-retrieval components after evaluation, and
  enforce semantic graph and provenance-bound Gold result contracts.
  A modality anchor does not establish biological linkage.
- [ ] Publish and independently receive immutable HF Parquet/index snapshots;
  verify actual DuckDB Silver queries and bounded remote reads in hosted
  execution. Existing Bronze HTTP range checks and metadata hybrid queries
  do not establish this Silver acceptance.

## Phase 3 — Modular workflow architecture (`T00.modular_workflows`)

- [x] Stand up read-only reusable discovery, Silver planning, GraphRAG and
  analysis-tranche workflows using `$/` self-repository references. The
  existing `publish-hf.yml` remains the separate trusted write boundary.
- [x] Receive the protected central work-package lifecycle correction and its
  exact context-engine pin. Preserve received history and all source-bound
  evidence; only unfinished records reserve capacity, and held paths remain
  reserved until actual receiving.
- [x] Qualify same-run artifact ID, checkout revision and SHA-256 handoffs
  from discovery to intake PR and from GraphRAG to metadata-only shards.
  Reuse the producer graph rather than rebuild it for each shard. Keep the
  metadata-only dry-run boundary, reject stale or corrupted payloads, and
  retain append-only retry artifacts. No forced branch resets.
- [ ] Qualify scheduled discovery writer execution independently of shell
  fixtures and read-only PR runs. Recover report-only orphan branches without
  resetting them, preserve existing intake PRs across main advances, reject
  ambiguous multiple candidates, and retain API failures.
- [ ] Consolidate other redundant single-purpose workflows only after matching
  triggers, permissions, source pins, resource budgets and acceptance gates.
  Keep the trusted Hub publisher and independent scientific/privacy lanes
  separate.

The bounded lifecycle and handoff source was received in [PR426][modular-receiving]
with exact-tree native-hook and 44-command receiving verification. The manual
[discovery run 50478920377][discovery-writer] also exercised the real same-run
handoffs for the two original metadata-only shard-zero tranches and opened
[bot-authored PR433][discovery-pr] after the
owner enabled the required repository setting. This proves the actual writer
path and manual invocation; a scheduled invocation remains a separate pending
observation. The broader workflow milestone and remaining consolidation stay
open in the canonical dependency graph.

[modular-receiving]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/modular-lifecycle-receiving.json
[discovery-writer]: https://github.com/edithatogo/rare-venomics/actions/runs/50478920377
[discovery-pr]: https://github.com/edithatogo/rare-venomics/pull/433

## Phase 4 — Incremental factorial pipeline (`T08.factorial_analysis_pipeline`)

- [x] Register seven named stream tranches behind one metadata planning CLI.
  Actual scientific consumers retain their existing independent contracts.
- [x] Implement deterministic metadata cell IDs, optional JSON cached-ID
  skipping, modality/bridge dispositions and bounded shard descriptors.
  Exclude Layer 3 output changes from the input graph hash.
- [ ] Connect qualified stream consumers and existing source, QC,
  independence, design and frozen-protocol gates. Bind cache identities to
  immutable feature inputs, accepted method/software versions and parameters.
- [ ] Read and verify the immutable Gold results index, execute every planned
  eligible shard, and reconcile complete, held, failed and null result families
  before reuse or promotion. The current continuation replaces the former
  two-tranche, shard-zero
  examples with a sealed complete matrix and exact plan reconciliation;
  actual hosted acceptance is recorded separately.
- [x] Merge metadata-only Gold edge records into a new JSON snapshot while
  retaining explicit false scientific-admission flags.
- [ ] Receive actual exploratory and confirmatory scientific summaries with
  verified protocol, input, execution and full-result evidence before linking
  them into Layer 3. A syntactically valid freeze hash does not supply admission.

## Later scope — P2 and conditional P3

Scale the admitted study families and mature assurance through their existing
tracks and A01–A08 packages after the relevant P0/P1 capabilities are received.
Model quality, external certification and sustained operational performance
require observations; their implementation plans are not acceptance receipts.

For storage and compute, reuse the [medallion architecture](../../../research/medallion-layout.md)
and existing portability qualification. Establish a representative immutable
Parquet/query baseline before selecting an extension. Adopt a table format only
when its transaction, evolution or snapshot capabilities solve an observed
requirement and the chosen engines, catalogues, recovery and lifecycle operations
are qualified. Select array or distributed execution only for demonstrated
access-pattern or resource needs, retaining source identity and existing
scientific and hosting constraints.

## 19 December implementation continuation

The received PR429 baseline has a bounded continuation in
[the current qualification record](../../../research/qualification/silver-contracts-2026-12-19/README.md).
It adds the first real, already received AIHW aggregate Silver projection,
immutable remote-query receiving, fixed historical result-family receivers,
and full eligible metadata-shard scheduling and reconciliation. Remaining
checkboxes above describe broader acceptance and are not closed merely by
source integration.

The AIHW slice preserves source suppression and table-specific denominators;
it cannot supply biological mappings or admission for other modalities.
The first-results and VIT historical receivers preserve original complete
families without claiming a new fit. New scientific studies retain their
existing QC, source, independence, design, N1 and method gates.

No storage/compute extension has a demonstrated workload requirement in this
continuation. Continue measuring the immutable Parquet baseline before
proposing Iceberg, DuckLake, array storage or distributed execution.
