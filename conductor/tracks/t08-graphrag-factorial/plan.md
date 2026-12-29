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
- [~] Reconcile time-critical reference members individually. Preserve exact
  archive/member identity, verify private retention where required, resolve
  source-specific rights, and receive any eligible durable CI-readable release.
  Keep the original archive identity separate from a replacement carrier.
  Preserve historical pins across any regeneration or redaction.
  The [private readback procedure](../../../research/qualification/bronze-backup-reconciliation-2026-12-19/reference-members-README.md#private-readback)
  checks the retained ZIP in place. The last recorded private verification
  is from 19 December. Both later comparisons used a different carrier.
  Keep both members on hold pending a fresh read and terms for the two
  historical resources.
- [x] Verify the [49 registered inputs on 25 December](https://github.com/edithatogo/rare-venomics/actions/runs/51777934994).
  Of these, 36 releases contain 326 distinct objects under `bronze/` at their
  respective revisions. The 15 selected files in each earlier CPIC snapshot
  and the eight reviewed supplements were included.
- [x] Receive [provider listings](https://github.com/edithatogo/rare-venomics/actions/runs/51791614965)
  for nine fixed sources. Keep their counts separate from complete inventories.
- [x] Confirm immutable readback of both additional workbooks and their
  notice in the [50-release transfer][bronze-verified]. All 32 dated
  workbooks are present. Each original scientific selection still uses 15.
- [x] Verify all eight approved supplements in one archive-only run.
  The full plan includes the same eight objects.
- [x] Reconcile both current MetaboLights directories to their checksum
  catalogues and record [administrative decisions for all 18 sources](../../../research/qualification/bronze-backup-reconciliation-2026-12-19/study-receiving-2026-12-26.md).
- [x] Receive current study and article checks for 252 files, compare the
  historical reference members in a separate carrier and verify the CPIC
  distribution again. Keep the [file decisions and holds](../../../research/qualification/bronze-backup-reconciliation-2026-12-19/study-decisions-2026-12-26.md)
  separate from the publisher receipt.
  The [reviewed manifest](../../../research/releases/2026-12-26-bronze-inventory/manifest.json)
  selects 18 text files and five spreadsheets from the 252 locations.
  Eight originals remain in earlier releases. The [source register](../../../research/releases/2026-12-26-bronze-inventory/source-status.json)
  lists the outstanding decisions for all 18 records. The contact check
  reports counts only. An empty field cannot establish disclosure approval.
- [ ] Resolve the remaining inventory and rights checks for the 18 fixed
  sources in [issue 398](https://github.com/edithatogo/rare-venomics/issues/398).
  Track failed transfers and missing receipts separately. On 26 December
  the [first five releases][bronze-selection] covered eight earlier originals
  and 23 of 252 study and article locations. The
  [27 December selection][current-selection] adds 224 paths in 16 releases.
  Keep all 224 paths even though they represent 218 distinct contents.
  The selection now covers 244 of 248 study files and three of four article
  attachments. Two archives, two text files with contact fields and one
  document remain linked at source.
  For PXD021561 the [publisher collection][component-review] accounts for
  two supplements under CC BY-NC 4.0. Their relationship to the 32 project
  declarations and their disclosure status remain open. Preserve the dated
  PMC census and the existing selection.
  The [registered and archive-only receipts](../../../research/qualification/release-metadata-readback-2026-12-27/README.md)
  match all 21 reviewed releases at two different inventory revisions.
  Run 52283698360, attempt 2, verified 67 registrations including 54
  Bronze releases. Run 52294017629 verified the 255 original paths,
  28 supporting entries and 21 generated manifests separately.
  The archive-only run acquired no new originals from upstream sources.
  It checked 23 originals by download and 232 by LFS digest. The
  [25 December guide][bronze-receiving] explains the earlier report fields.
  The [worked examples][selection-accounting] compare two failures,
  a cancellation and a partial recovery.
- [ ] Reconcile the complete file inventory and the two private reference
  members before completing this milestone. A verified registered batch
  provides evidence only for its selected objects.

## Phase 2 — Silver lake and GraphRAG (`T08.silver_feature_lake`, `T08.layered_hybrid_graphrag`)

- [x] Declare five modality column contracts and deterministic Silver table
  descriptors, including sample-metadata and feature-map URI plans. Validate
  required identifiers and reject embedded dense-matrix keys.
- [ ] Implement and qualify typed Parquet normalisation, harmonisation,
  sample linkage and feature-to-entity mappings for each admitted source.
  Preserve units, genome builds, nullability, mapping uncertainty, rights
  and source identities; publish eligible outputs through the existing
  trusted publisher with immutable readback.
  [Methylation qualification](../../../research/qualification/methylation-silver-2026-12-26/README.md)
  covers 24 matrices. Only GSE299394 cell lines supplied numerical tables
  for this public release. Two hosted checks verified all eight objects and
  reproduced a join of 13,922,864 rows on 17 technical keys.
- [x] Build content-addressed JSON metadata Layers 0–2 from registered
  releases and the existing study graph, with BM25, deterministic token-hash
  projections and neighbour retrieval, plus a basic Layer 3 edge container.
- [ ] Integrate qualified biological entities and feature mappings, reuse
  the existing biomedical/dense-retrieval components after evaluation, and
  enforce semantic graph and provenance-bound Gold result contracts.
  A modality anchor does not establish biological linkage.
  The [public gene lookup][gene-lookup] covers the two reviewed expression
  and CPIC maps. It retains all 25,148 feature keys in the checksums and
  distinguishes 24,470 unique HGNC IDs. Fourteen IDs occur in both maps.
  The two Layer 1 links support identifier lookup. All 300 planned pairs
  still lack reviewed linkage. Check the separate receipt before claiming
  hosted reconstruction. Other entity and sample mappings remain open.
  The [public catalogue evaluation](../../../research/qualification/public-graphrag-relevance-2026-12-23/README.md)
  covers metadata and file links. It leaves biological relevance, numerical
  validation and clinical use open.
- [x] Publish and independently receive immutable HF Parquet and index
  snapshots. The [28 December checks][protected-snapshots] matched the
  [five Silver releases][silver-reads] to 16 tables in four protected runs.
  Each used its own plan and graph. Hosted DuckDB counted rows with bounded
  reads. Independent readback of all 37 objects matched 171,529,719 bytes.
  A separate Arrow check confirmed 18,964,286 keys within the five releases.
  The graph retained
  the same input layers after receiving two historical references and
  41 metadata decisions.
  The [earlier learned index][historical-index] and its successor supplied
  707 and 710 node and vector pairs. Independent readback verified the nine
  objects in each release. These checks cover metadata. The mapping, method
  and sample holds above remain.
- [x] Check within-publication key coverage on generated fixtures for all
  five table contracts. The [structural checks][silver-keys] compare
  complete objects separately from the bounded count queries. Only
  protected main can supply the actual readback receipt.

[gene-lookup]: ../../../research/qualification/public-feature-identifiers-2026-12-28/README.md
[protected-snapshots]: ../../../research/qualification/release-metadata-readback-2026-12-27/protected-medallion-2026-12-28.json
[historical-index]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/manual-publication-receiving-2026-12-20.json
[silver-keys]: ../../../research/qualification/silver-object-keys-2026-12-27/README.md
[silver-reads]: ../../../research/qualification/silver-multimodality-2026-12-26/README.md#how-to-verify-a-run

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
- [x] Verify a scheduled discovery write and its merged report independently
  of the manual run. Check branch recovery, advancing main, ambiguous PRs
  and failed API calls separately in the existing 14 shell fixtures.
- [x] Share setup across six read-only Python profiles. Keep the caller
  events, permissions, source pins and acceptance checks. Include the shared
  file in each existing path filter. The execution step has a limit of 15,
  20 or 30 minutes. The full job allows 30 minutes including setup and
  receipt upload. This raises four job limits. Keep the trusted Hub
  publisher and independent scientific and privacy checks separate.

The bounded lifecycle and handoff source was received in [PR426][modular-receiving]
with exact-tree native-hook and 44-command receiving verification. The manual
[discovery run 50478920377][discovery-writer] also exercised the real same-run
handoffs for the two original metadata-only shard-zero tranches and opened
[bot-authored PR433][discovery-pr] after the
owner enabled the required repository setting. On 22 December the
[scheduled writer][schedule-run] created [PR459][schedule-pr]. Its report
matched both the original artifact and the merged file byte for byte.
The [receipt][schedule-proof] applies to the producer revision. The separate
shell tests cover recovery cases that the live run did not exercise.
The [orchestrator](../../../.github/workflows/medallion-graphrag-orchestrator.yml)
calls all four reusable workflows. The [intake report](../../../research/registries/discovery-intake-latest.json)
uses the 26 December coverage register. The read-only discovery workflow
accepts `contact-review` with the public study retry option to recheck 20
text files without repeating the other 232 identity checks. It has no
publication permission. The [review record](../../../research/qualification/bronze-backup-reconciliation-2026-12-19/contact-review-2026-12-26.md)
covers that selection and the handling of incomplete checks.
On 26 December six unowned read-only Python qualification workflows were
consolidated behind `reusable-python-qualification.yml` in
[the workflow consolidation audit][workflow-audit], keeping the trusted
publisher and scientific/privacy lanes separate and completing
`T00.modular_workflows`.

[workflow-audit]: ../../../research/qualification/modular-workflows-2026-12-26/workflow-consolidation-audit.md

[schedule-run]: https://github.com/edithatogo/rare-venomics/actions/runs/51063605079
[schedule-pr]: https://github.com/edithatogo/rare-venomics/pull/459
[schedule-proof]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/scheduled-discovery-receiving-2026-12-25.json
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
- [x] Verify the public [Gold metadata index][ids-gold], run the
  [eight eligible metadata shards][ids-original] and reconcile every
  metadata decision. Check [reuse on main][ids-warm] for the same key.
- [ ] Verify the scientific results index and run every eligible
  scientific shard after its prerequisites pass. Reconcile complete,
  held, failed and null families before reuse or promotion.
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

[component-review]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/publisher-components-2026-12-27.json
[selection-accounting]: ../../../research/qualification/bronze-transfer-recovery-2026-12-27/selection-accounting.md
[current-selection]: ../../../research/qualification/metabolights-raw-publication-2026-12-27/README.md#fixed-selection
[bronze-selection]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/study-decisions-2026-12-26.md#receiving-the-selection
[bronze-receiving]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/bronze-receiving-2026-12-25.md
[bronze-verified]: ../../../research/qualification/bronze-backup-reconciliation-2026-12-19/registered-transfer-2026-12-25.md

## 26 December Gold reconciliation

The [Gold receiver][gold] joins the four reviewed Silver releases to their
six original manifests. It also indexes 15 earlier report scopes. These
inventories remain separate from the 450 metadata decisions. A complete
cold run accounts for all eight eligible shards. A verified cache can supply
the 41 metadata receipts while keeping 302 holds and 107 inapplicable
decisions. All 450 scientific holds remain explicit.

Only two original frozen consumers may replay on trusted main after explicit
opt-in. The public projection contains metadata only. Review the run-specific
evidence before claiming deployment, numerical execution or a cache hit.
No broader scientific status changes here.

[gold]: ../../../research/qualification/medallion-gold-2026-12-26/README.md

## 27 December Wave 2 receiving

The non-participant *Bothrops atrox* proteomics Silver dataset (`pntd.0008299`,
CC BY 4.0) is now published via [`hosted-proteomics-silver`][prot-run] at
immutable Hub revision `b7f2229cf78d78644087c0ac40074fa8e7da0734` (release
`silver-prot-bothrops-ddd40a2a4ac22ed7bb999c90e3`). All 7/7 remote objects and
DuckDB 2.0.1 `hf://` query parity (`1,302` rows, `14` samples, `93` isoforms,
`13` families, `0` Control or participant rows, nullable `uniprot_accession`)
are recorded in [proteomics receiving][prot-recv]. PR #509 left the graph
and its reader unchanged.

Both receiving-main read-only RV-A1 canary executions (`52055570390` on
`0bab8cf` and `52080559402` on `4eba5f9`) verified `GSE191274` with
`acquisition_authorised: false` and `scientific_admission: false` in
[RV-A1 receiving][rva1-recv]. `WP-T08-SEARCHRIGHT-CATALOGUE-01` transitions to
`received`.

[prot-run]: https://github.com/edithatogo/rare-venomics/actions/runs/52084566052
[prot-recv]: ../../../research/qualification/silver-multimodality-2026-12-26/proteomics-publication-receiving-2026-12-27.json
[rva1-recv]: ../../../research/qualification/searchright-catalogue-2026-12-18/rv-a1-canary-receiving-2026-12-27.json

## 27 December public Silver readback

Layer 0 now binds five receipts to seven Bronze manifests. The Gold
catalogue requires all 16 observed table counts and byte totals. The
metadata key includes the reviewed ranges and the code that checks them.
Before claiming reuse, verify the exact main run, the published immutable
catalogue and a second run with the same key. Count a zero-shard run only
when it reconstructs all 41 eligible metadata receipts. The 450 scientific
holds and the source inventory requirements remain in force.

## 28 December — Protected Gold metadata

After PR 533 merged at `2687a141`, [run 52236121295][gold-main-build]
executed all eight metadata shards. The [publisher][gold-main-publication]
wrote eight objects to the Hub at revision
`c3a920bcf5f1fcb1955232fd335eb10212d63291`.
Independent readback matched all 98,100 bytes. The [next run][gold-main-reuse]
verified the Silver inputs again and recovered all 41 eligible metadata
decisions without scheduling another shard. The [receipts][protected-snapshots]
also retain the 302 held and 107 inapplicable metadata decisions. Both
historical families remain references. All 450 scientific cells remain held.

[gold-main-build]: https://github.com/edithatogo/rare-venomics/actions/runs/52236121295
[gold-main-publication]: https://github.com/edithatogo/rare-venomics/actions/runs/52266218956
[gold-main-reuse]: https://github.com/edithatogo/rare-venomics/actions/runs/52267181739

### Counting tables and source links

Run this DuckDB query in the verified Gold directory. Each of the three
pharmacogenomics tables has three source releases. A direct join returns
22 source links across 16 tables. Group the sources first to count each
table once and keep every release with its manifest hash.

```sql
WITH sources AS (
  SELECT dataset_id, normalization_id,
         list(struct_pack(release_id := release_id,
                          manifest_sha256 := manifest_sha256)
              ORDER BY release_id) AS bronze_releases
  FROM read_parquet('bronze_sources.parquet')
  GROUP BY dataset_id, normalization_id
)
SELECT t.*, s.bronze_releases
FROM read_parquet('silver_tables.parquet') AS t
LEFT JOIN sources AS s USING (dataset_id, normalization_id)
ORDER BY t.dataset_id, t.normalization_id, t.table_name;
```

Expect 16 unique table addresses, five publications and no missing source
lists. The table files total 171,416,865 bytes. The 37-object readback also
includes manifests and other metadata. A missing source list needs review.
Keep table rows, observation keys and people separate.

### 28 December 2026 — Receiving a reviewed discovery producer

The [catalogue review][catalogue-pin-20261228] keeps all 18 requests
and changes only the producer revision. Retain the previous eight
failures. The three partial upstream controls cannot qualify the full
subscription. Check the full source ledger and all nine objects on
the immutable publication revision before accepting the handoff.
No study selection, molecular admission or automatic approval follows.

[catalogue-pin-20261228]: ../../../research/qualification/searchright-catalogue-2026-12-18/producer-review-20261228.md

### Protected readback for the public feature lookup

After PR 542 merged at `09bd5e0b`, the [first build][ids-original] ran
the optional identifier check and all eight metadata shards. The
expression map had 25,132 rows with 24,469 exact matches. The CPIC
map had 16 rows with 15 exact matches. Fourteen HGNC identifiers were
present in both sources. Do not join participants or studies on these
identifiers.

The [Gold publisher][ids-release] verified all eight objects at the
[immutable revision][ids-gold]. An independent check of 16 Silver tables
found five Silver publications and seven Bronze source manifests. The
table files totalled 171,416,865 bytes. Every table had its source list.
The [second build][ids-warm] kept the optional check off and reused all
41 eligible metadata decisions with the same key. It ran zero new
shards. Both builds preserved 302 held and 107 inapplicable metadata
decisions. All 450 scientific cells remained held.

The [graph publisher][ids-index] verified [nine objects][ids-graph] on
the same source tree. Its 173 source identities supported 726 nodes,
685 edges and 726 vectors of dimension 384. The graph parent is the
Gold revision above. These checks establish transport and reconstruction.
They confer no retrieval quality, methodological or clinical approval.

### Catalogue publication on the reviewed producer

After PR 544 merged at `33468420`, [run 52379588868][ids-search]
verified [nine catalogue objects][ids-catalogue]. The 18 requests
returned ten complete results and eight failures. The 676 observations
represented 674 distinct source accessions. Keep 19 candidates, 33 holds
and 624 exclusions separate. All 42 additional observations from the
DataCite Niemann–Pick request were exclusions. No automatic approval
or acquisition follows from this publication.

[ids-original]: https://github.com/edithatogo/rare-venomics/actions/runs/52362907252
[ids-release]: https://github.com/edithatogo/rare-venomics/actions/runs/52367298580
[ids-gold]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/5c847a117df40964656f70f474f51e0e0347367a
[ids-warm]: https://github.com/edithatogo/rare-venomics/actions/runs/52367878495
[ids-index]: https://github.com/edithatogo/rare-venomics/actions/runs/52368988169
[ids-graph]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/4af9a9016815169eac345c658892bc226aa13afd
[ids-search]: https://github.com/edithatogo/rare-venomics/actions/runs/52379588868
[ids-catalogue]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/4c645b4f9a2446ddbd8c67e32514f1e8b256ca17

### 28 December — Public methylation probe coverage

The [technical comparison][probe-coverage] matched all 818,992 literal
GSE299394 IDs to the pinned EPIC B5 reference. Seven IDs share a position
with another reference identifier. Keep all seven distinct. The counts
and digests describe the public engineered cell line only. Require the
separate protected receipt for hosted verification. The existing Silver
tables retain their unmapped status. No reference redistribution, gene,
sample, biological link or analysis approval follows.

[probe-coverage]: ../../../research/qualification/public-epic-coverage-2026-12-28/README.md

### Protected readback of the public probe comparison

On main at `ff71f7bf`, the [first build][cell-check] checked the
gene maps and all 818,992 GSE299394 identifiers. The comparison matched
the reviewed index, including seven identifiers at shared positions.
This build ran eight metadata shards. The [Gold publisher][cell-gold-run]
verified eight objects at the [new revision][cell-gold]. The
[second build][cell-cache] left both optional checks off. It reused the
same 41 metadata decisions and ran zero new shards.

The [graph publisher][cell-graph-run] verified [nine files][cell-graph]
with 173 source inputs, 726 nodes, 685 edges and 726 vectors of length
384. These files precede the addition of probe coverage to the release
node. They carry no new biological or participant links. All 450
scientific decisions remain held.

[cell-check]: https://github.com/edithatogo/rare-venomics/actions/runs/52482587481
[cell-gold-run]: https://github.com/edithatogo/rare-venomics/actions/runs/52484476673
[cell-gold]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/14f813aed8a3cadb2a3c890999e5bd0a720756b1
[cell-cache]: https://github.com/edithatogo/rare-venomics/actions/runs/52484999959
[cell-graph-run]: https://github.com/edithatogo/rare-venomics/actions/runs/52486339075
[cell-graph]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/220b51982fdfa08aed1476e08aba858b7ced92c5

### 29 December — Probe coverage in release provenance

Keep the [public comparison][probe-coverage] on the original release
node in Layer 0. Show it when that node is returned. A local replay
matched the top eight results for 26 queries in each of three search
modes. It retained all 685 edges and kept all 300 pairs on hold.
All 450 cell IDs and the plan’s metadata cache key change. Recheck
Gold and graph inputs on protected main before recording a hosted
result. Keep earlier receipts with the versions that produced them.
