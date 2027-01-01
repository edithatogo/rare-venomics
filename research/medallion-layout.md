# Medallion storage and qualification

**18 December 2026 decision: retain the existing immutable file/manifest
backend; qualify a storage change against a named consumer.** Bronze/Silver/Gold
describe evidence and admission boundaries. Iceberg and DuckLake are optional
table-format candidates, and neither is selected for production. The
[storage comparison and adoption criteria](storage-evolution-2026-12-18.md)
replace the earlier assumption that researcher count alone settles this choice.

The existing [study freeze](../scripts/studies_orchestrator.py),
[unchanged-analysis reuse](../scripts/experiment_pipeline.py) and
[immutable output receiving](../scripts/rare_disease_batch.py) already provide
the current workflow's identity, reuse and readback controls. Reuse them under
any future table backend. A database snapshot does not replace source rights,
biological identity, an external matrix, code or a frozen study protocol.

## Current scientific and operational status

The [accepted Kabuki CpG comparison][kabuki-results] and
[venom and host-response results][venomics-results] establish scientific
outputs in their stated scopes. Broader cohort admission, clinical deployment
and new analyses retain their own requirements. The original T09 estate and
scheduled-publication scope was [received and archived][t09-received]. Later
source registrations each require their own immutable receiving evidence.

The layer descriptions below preserve their **initial setup status**. Dated
engineering receipts and historical zero-result statements do not supersede
the current [Conductor readiness record](../conductor/dependencies.json).

[kabuki-results]: qualification/kabuki-cpg-completion-2026-12-10.md
[venomics-results]: releases/2026-12-11-venomics-first-results/N2.md
[t09-received]: qualification/t09-estate-schedule-2026-12-08.md

## Automatic Bronze pickup

All three streams use the same [reviewed input register](experiments/pipeline.json).
A search decision or a manifest file alone leaves a dataset outside the
publisher's selection.

1. Check access, redistribution and hosting for each object under the
   [rights register](dataset-rights.md). Keep restricted originals in their
   approved environment. Keep participant methylation values off the public
   Hub. Only reviewed non-participant tables and disclosure-safe metadata
   may enter the public methylation release.
2. For a cleared new release, record the ID, owning milestone, manifest
   path and exact SHA-256 in `input_releases` with mode `publish`. A
   storage-only release can have empty `consumer_stages`. Mode `reuse`
   checks a pinned existing release.
   The publisher tests compare Bronze manifests in
   `research/releases/<release>/manifest.json` with the reviewed register.
   A manifest marked `release_registered: true` or
   `preparation_status: source_qualified_awaiting_publication` needs a matching
   path and release ID. The plan reader checks the file digest and any reuse
   revision. Any explicit registration flag must agree with the register.
   Correct inconsistencies before merge. Neither marker authorizes uploads.
   Merge the reviewed change through protected checks.
3. The main push starts the [standard publisher](../.github/workflows/publish-hf.yml).
   After Strict CI succeeds on the exact current main, the default batch
   considers the full register without a manual dispatch or release selector.
   A six-hour schedule provides further opportunities to check for arrivals.
   Queue delays, unavailable sources and failed gates can defer pickup.
4. Check the run's `bronze-reconciliation-*` artifact. Match the plan digest
   and release ID in `input-publication.json` and `inventory.json`. Require
   `remote_verified` at the immutable Hub revision and check outstanding
   holds in `bronze-reconciliation.json`. Read the transfer outcome separately
   from downstream analysis and whole-study coverage.

The [30 December push](https://github.com/edithatogo/rare-venomics/actions/runs/52655891305)
verified 60 existing releases and seven pinned reuses. Of those 67 releases,
54 contained Bronze paths. Examples by stream include
`2026-12-08-methylation-originals-wave1` (rare disease),
`2026-12-11-v01-public-sources` (clinical toxinology) and
`2026-12-11-v02-animal-originals` (comparative venomics).
The [offline transport test](../tools/hf-release/tests/test_pipeline.py)
checks how an additional registration changes the next batch and how a
repeat run avoids duplicate writes.

The acquisition step uses `continue-on-error` so the job can check the
inventory and preserve receipts after a failure. In
[one failed run](https://github.com/edithatogo/rare-venomics/actions/runs/52141100796/attempts/1),
GitHub marked acquisition successful even though the step's shell exited
with code 1. Check the final job result and each release receipt. A failed
batch can still contain verified transfers.

The two outcomes in `bronze-reconciliation.json` describe the whole
acquisition and inventory steps before GitHub applies `continue-on-error`.
Read `step_outcomes.acquisition` and `step_outcomes.inventory` alongside
the release rows. A step may fail after transferring some files. A
successful step alone cannot verify any object. If a step was skipped or
cancelled, its label records that state. Older receipts and runs that
never reach reconciliation may lack these outcomes. Treat them as unknown.
The job summary and the reconciliation log also show both outcomes.

The [two ZIP checks](qualification/mtbls9306-zip-members-2026-12-27/README.md)
show what a registered release covers. Twelve members matched originals
already in Bronze. Neither ZIP was retained. The
[investigation files](qualification/metabolights-investigation-diagnostics-2026-12-27/README.md)
stay at source because their strict screens stopped early.

## Receiving the registered experiment

An empty `consumer_stages` list leaves a release available for archival.
It means this experiment assigns no stage to that input. The discovery
report counts these releases in `unpiped_release_count`. The register
also includes planned stages that cannot execute.

At [the 30 December inventory][reuse-inventory], all 67 releases verified.
Of these, 64 had no assigned stage. E0 had four entries and stayed on hold.
Only synthetic receiving and the catalogue audit received input snapshots,
covering 30 and seven entries respectively. The [original run][reuse-original]
passed both checks and held all 164 scientific cases. The later run
verified the same analysis at its new Hub revision and wrote `skip.json`.
It ran no additional cases. A bundle marked complete can contain holds.
The original execution status was partial.

For reuse, supply the existing publisher's current `inventory-inputs`
receipt. Its source must match the checkout and its plan must match the
experiment. Every known output must have been verified at that inventory's
Hub revision under `gold/experiments/<experiment_id>/<analysis_id>`.
The selected analysis must also match the plan. Reject unexpected fields
before copying a result into the skip receipt. The producer verifies the
output bundle and its input receipts. The reader checks the reported pins
before deciding whether to skip. The original producer commit and input
receipt digest can differ from those of the current run.

The publisher lists the experiment directory recursively at one pinned
Hub revision. It groups the files by analysis and checks each complete
file list against its manifest. Each manifest and object still undergoes
download, size and digest checks. Each bundle must pass semantic validation
and match its immutable destination. A missing experiment directory
means there are no prior results. An existing directory with no files
stops reconciliation. The publisher and reader accept at most 100 analyses
per inventory. Each analysis allows up to 600 objects plus its manifest.
Crossing either limit stops reconciliation without selecting a subset.

A new completed analysis must fit at the exact Hub revision used for the
write. Once the hundredth slot is occupied, the publisher refuses a new
analysis before upload. It can still verify an existing match. Failed
attempts stay in their separate directory and consume no completed slot.

A valid inventory without a match permits a fresh run. An inconsistent
inventory stops the run before output creation. Keep earlier inventories
with their own source revisions. When the receiving code changes, the
analysis identity changes. The usual protected run must supply fresh
evidence for that identity.

The medallion workflow checks pull requests that change a file in the
factorial code or environment hashes. The workflow test follows those
path lists. On pull requests the factorial stage previews metadata only.
Other jobs can verify public inputs, check synthetic fixtures and retain
artifacts. The trusted publisher on protected main verifies the inputs
and receives public outputs under the existing release rules.

On 30 December, the [protected metadata run][reuse-gold-cold] on
`c242957a` scheduled 41 cells in eight shards. The [standard publisher][reuse-gold-publish]
verified eight Gold metadata files at Hub revision
`1ebec97c6da709589d853266532592716ac3aab9`. The [next run][reuse-gold-warm]
reused all 41 cells with zero shards. The other 302 cells stayed on hold
and 107 were inapplicable. All 450 scientific decisions remained on hold.
This evidence belongs to that checkout. A new reader changes the cache key.

[reuse-gold-cold]: https://github.com/edithatogo/rare-venomics/actions/runs/52768192017
[reuse-gold-publish]: https://github.com/edithatogo/rare-venomics/actions/runs/52780445719
[reuse-gold-warm]: https://github.com/edithatogo/rare-venomics/actions/runs/52781217349
[reuse-original]: https://github.com/edithatogo/rare-venomics/actions/runs/52730488637
[reuse-inventory]: https://github.com/edithatogo/rare-venomics/actions/runs/52741574830

## Gold catalogue and current publication boundary

The [26 December Gold guide][gold-catalogue] describes four public Silver
projections. The current catalogue covers five projections, 16 tables and
seven Bronze manifests. The decision index covers all 450 planned cells.
The graph sidecar records 41 eligible metadata checks and two historical
families. Consult the run manifest for executed and reused checks. All
450 scientific decisions and all 93 protein mappings remain on hold.

Before a public graph can supply neighbours, a file location or a Gold
planning input, the reader rebuilds the study records from the reviewed
catalogue. Layer 2 must match the pinned study plan, ordered nodes,
directed links, evidence records and evidence count. A different record
with a valid identifier cannot support the link. Requesting citations
controls what a query displays. The reader always checks the sources.
Search indexes have separate checks. A verified catalogue link does not
establish a biological pairing or authorize scientific analysis.

In `silver_tables.parquet`, `prefix_bytes` records the four signature bytes.
The [Silver reader][silver-reader] sums the validated `Content-Length`
headers from the logged trailer and footer reads in `duckdb_bytes`. This
count excludes headers, redirects and unlogged retries. For comparisons
across releases, select columns by name and check for the field first.
Earlier catalogues omit it. Treat a missing value as unknown. The cache
key binds the reader, the review and the graph, so an earlier catalogue
cannot authorize reuse for the expanded selection.

GitHub retains the full, separately gated replay export under its artifact
retention policy. The Hub receives a closed metadata projection at
`gold/medallion/v1/<metadata_key>/<content_id>/`. Read the exact immutable
revision from its verified publication receipt. The public files exclude
numerical family outputs and participant values.

[gold-catalogue]: qualification/medallion-gold-2026-12-26/README.md
[silver-reader]: qualification/silver-multimodality-2026-12-26/README.md#how-to-verify-a-run

## Layer contracts and initial setup status

1. Layer: Bronze

   Contents: Unmodified source archives; source URL/revision, local SHA-256,
   source notices and retrieval receipt

   Promotion rule: Complete transfer and format checks; preserve originals and
   restrictions

   Initial status: Three Kabuki raw archives and source metadata retrieved
   outside Git

2. Layer: Silver

   Contents: Admitted assay/sample manifest, QC and labelled beta/M matrices;
   pinned disease/gene/ontology mappings

   Promotion rule: Qualified preprocessing, explicit inclusion/exclusion,
   identity/covariates, institutional analysis admission

   Initial status: No scientific Silver matrix produced

3. Layer: Gold

   Contents: Prespecified contrasts, effects/SE, pathway/module results,
   validation and figures

   Promotion rule: Reproducible selected method, complete provenance,
   uncertainty and held-out evaluation

   Initial status: No scientific Gold result produced

## Simple physical arrangement

Use one local data root with bronze, silver and gold directories when each layer
first exists. A reference-cache directory holds pinned public annotations. These
paths are ignored by Git. The ignored local data root is a working cache.
Permanently preserved selected objects are identified by immutable Hub revisions
in the [current receiving
record](qualification/acquisition-admission-2026-12-08/README.md); unreceived
objects remain transient or source-linked.

Keep small factual registries and receipts in research/registries and
research/qualification. Use Arrow/Parquet for tabular records, annotations and
results when an actual consumer exists. Keep IDATs in their original format and
dense methylation matrices in an appropriate labelled/chunked format. Do not
turn every probe-by-sample value into a long Parquet row merely to use a
preferred library.

The Rust API catalogue produces normalized Silver **metadata** with a reviewed
source/identity contract. The five December catalogue tables are now preserved,
and the existing catalogue adapter has executed on their verified arrival.
Synthetic engineering Gold and the metadata audit result are preserved through
the existing publication pipeline. The [actual receiving
receipt][actual-receiving-receipt]
verifies all 16 registered input releases and the 20-object output bundle, with
two engineering/reference checks passed and 164 scientific cells held.
This engineering receipt did not produce an admitted-cohort Silver beta/M
matrix or scientific Gold result. Later scientific results are linked above.
Each new cross-language Arrow/Parquet consumer still needs its own round-trip
qualification.

## A versioned result

Each promoted artifact needs its input hashes, source/annotation revisions,
assay/sample axes, preprocessing or model version/flags, exclusion reasons,
units, feature universe, rights classification and the current experiment
freeze. Preserve derivation links rather than copying inputs indiscriminately.
Cohort-wide moderation/FDR must not change merely because files are split into
partitions.

Disease effects should first be estimated with each study's own controls. A
later joint model consumes qualified estimates and their uncertainty; it does
not concatenate all unrelated controls into an assumed universal healthy group.
Adding diseases should trigger joint refitting of the defined model, with
order-invariance checks where appropriate.

## GitHub–Hugging Face integration

The original [T09 release manifest](releases/2026-11-22/manifest.json) and
subsequent [registered input manifests](experiments/pipeline.json) preserve
reviewed sources in one public Hugging Face dataset. Each object has its own
source/reuse basis, byte count and SHA-256. One source-bound artifact decision
is reused for identical bytes; there is no additional mandatory human sign-off.
The [received preservation
increment](../conductor/archive/t09_ready_source_preservation_20261208/index.md)
completes all 16 registered inputs, including 26 additional source/reference
payloads and five December catalogue tables. It does not complete original-file
acquisition for all 29 catalogue accessions. The owner-confirmed institutional
determination covers current use; scientific source eligibility, QC and N1
remain separate. The estate correction and scheduled-trigger hold in that
earlier increment was subsequently resolved by the [T09 receiving
record][t09-received]; it is not an outstanding blanket storage prerequisite.

Use one atlas metadata/results dataset if a release is made and register it in
the existing account catalogue. Repository visibility is not a folder-level
permission system. Do not create three public HF repositories merely to match
the three layer names. [Rights register](dataset-rights.md) and
[hosting/resource policy](resources-hosting-reuse.md) govern individual objects.

## Actual operational boundary

[The official Hub publisher](../tools/hf-release/README.md) verifies a fixed
allowlist, then delegates authentication, uploads and commits to
`huggingface_hub`. It binds publication to a clean reviewed GitHub revision and
reads back exact Hub object hashes/sizes. GitHub stores code, source/rights
manifests and receipts; Hugging Face stores the eligible large objects. Raw
arrays do not pass through Git history. An authenticated cloud publication from
a pinned GitHub checkout is recorded separately from an Actions job.

The [publication workflow](../.github/workflows/publish-hf.yml) uses the
existing native Hugging Face Trusted Publisher binding on trusted main. Its V01
canary has [actual six-object publication/read-back
evidence](qualification/hf-trusted-publisher-2026-12-08/README.md). The
owner-authorised pipeline extends the same workflow to registered input
manifests and bounded generated outputs. The [local
qualification](../.github/workflows/local-qualification.yml) and manual device
route remain available for a demonstrated fallback need. Configuration and
executed workload acceptance remain separate.

The earlier owner-authorised [V01 public metadata
activation](../.github/workflows/publish-v01-public-metadata.yml) remains a
historical one-shot publication-only route on GitHub-hosted infrastructure:
exact approved manifest SHA-256, successful Strict CI on the same trusted main
revision, no source fetch, no overwrite, no patient-level or raw molecular data.
A new activation is required for another release; ordinary main updates do not
republish. Use the existing official client, scoped `HF_TOKEN` secret and
immutable read-back. If the activation revision's Strict CI is cancelled, rerun
that exact main run or use the existing trusted manual route; a failed
publication can be retried at the same revision. No scientific execution or
actual-device qualification on this lane.

**10 December technical consolidation:** the preceding static-token route is
historical and its workflow now provides manual route information only. V01's
six-object release was [received through the Trusted
Publisher](qualification/hf-trusted-publisher-2026-12-08/README.md). Use the
existing `publish-hf.yml` target `hosted-v01`, release `2026-11-25-v01`, for a
manual attempt under its unchanged manifest and no-overwrite contract. Its
automatic marker selector remains unchanged apart from the main-push event
following the new read-only Strict prerequisite; no new marker or source release
is introduced. See the [owning assurance
record][owning-assurance-record].

## 7 December — engineering-complete, science-pending sequence

Owner direction: prepare independent implementation work together but keep
one writer per path and bounded review/receiving increments. Reuse T08/T09
and the [existing interoperability contract](interoperability.md), not a new
lakehouse. Logical transformations and actual hosting acceptance are separate.
Keep T09's three-archive mirror open until its exact read-back passes; it
does not block local synthetic preparation.

1. Batch / existing owner: A T00

   Ready engineering work and acceptance target: Reconcile current main,
   competing PRs, exact hook/strict/provider receipts. Review dependency updates
   independently.

   Scientific execution gate: No scientific promotion.

2. Batch / existing owner: B T08/T09

   Ready engineering work and acceptance target: Reuse catalogue/source rights
   and release publisher; validate domain-specific Bronze-to-Silver and
   Silver-to-Gold manifests, exact hashes/versions, explicit no-overwrite,
   local-only data paths; test with invented fixtures.

   Scientific execution gate: Source rights, approved environment, actual
   transfer/read-back for a release. No new public release.

3. Batch / existing owner: C T01/T07

   Ready engineering work and acceptance target: Receive selected HM450
   source/sample/design/QC contracts and existing full-scale qualification; use
   the simplest established production reference, with separate failure
   receipts; no duplicate preprocessing engine.

   Scientific execution gate: Real linkage, source, QC and post-QC rank plus
   applicable institutional decision.

4. Batch / existing owner: D T02/T07

   Ready engineering work and acceptance target: Wire existing named synthetic
   study reader, complete family fits, frozen common-region consumer and writer
   into an end-to-end invented discovery/replication harness; preserve native
   sample axes, masks, region member IDs, full-family moderation/FDR and
   immutable discovery definition. Add only missing orchestration and tests
   after inspecting existing harness.

   Scientific execution gate: T01 admission, accepted exact production
   method/workload, current N0/N1 and frozen blinded replication.

5. Batch / existing owner: E T00/T02/T09

   Ready engineering work and acceptance target: Reuse existing run/verification
   receipts and central standards for immutable input/command/toolchain/output
   identity, logs, exclusions, units, result family, workflow/ER and
   BPMN/Mermaid documentation; map manuscript claim to cleared artifact, not
   sensitive data.

   Scientific execution gate: Actual results and approved disclosure; N2/N3.

6. Batch / existing owner: F T03

   Ready engineering work and acceptance target: Prepare effect alignment and
   shared-control covariance checks using invented tables; retain difference
   versus equivalence.

   Scientific execution gate: E2/E3 and separately admitted comparison cohorts
   and N1.

7. Batch / existing owner: G V01

   Ready engineering work and acceptance target: Receive existing extraction
   comparator and annotation PRs; prepare conservative clinical CDM routing,
   then source-specific ETL and explicit mapping/loss audit when event data are
   accessible.

   Scientific execution gate: V01 clinical source access, source QC, applicable
   institutional approval, method and N1.

8. Batch / existing owner: H V02

   Ready engineering work and acceptance target: Extend only the existing
   source/animal/specimen linkage replay for verified taxon, pool and
   measurement metadata; standards-based export only at real consumer.

   Scientific execution gate: Eligible animal evidence and linked clinical units
   for the selected clinical question.

9. Batch / existing owner: I T05/T06

   Ready engineering work and acceptance target: Preserve separate
   paired/unpaired multiomics contracts and current PGx work; add bounded
   missing consumer after actual source/reference evidence.

   Scientific execution gate: Actual pairing, eligibility, reference and N1.

10. Batch / existing owner: J T04 / limma fork

    Ready engineering work and acceptance target: Qualify selected existing
    producer/receiver in parallel; prepare simple pooling baselines only for a
    justified consumer. No forced Rust port, model framework or prerequisite of
    a qualified reference.

    Scientific execution gate: Adequate independent effect/SE tables and frozen
    validation design; LM03 gates remain.

No new scientific track, statuses or milestone dependencies; use the existing
Conductor graph and issue ownership. B–E prioritise the Kabuki critical path,
G/H may proceed independently on nonoverlapping paths. Preserve all previous
receipts and failure evidence, and never mark a scientific track completed from
a synthetic check. Each batch's acceptance is an actual revision-bound
workload plus required code gates, not this plan.

## 7 December — observed acceptance before expansion

The [dated engineering
review](qualification/engineering-acceptance-2026-12-07.md)
maps the sequence above to actual retained V01/T07 results, domain contracts and
publisher hardening. The existing native harness and separate receiver are the
implemented modular route; no generic lakehouse is added. Small invented Git
fixtures preserve local replay, while HF preservation, selected production
schemas, source rights and scientific admission retain their separate gates.

## 8 December — executable modular pipeline

The [reviewed pipeline configuration](experiments/pipeline.json) registers exact
input manifests and fixed consumer IDs. Adding a source consists of its rights
and immutable byte contract plus a reviewed registration; adding an analysis
consists of a tested local adapter and prespecified finite plan with existing
Conductor gates. The [source dispositions](experiments/source-dispositions.json)
make eligible, source-linked and held data visible without silently discarding
them. See [the operator and extension guide](experiments/README.md).

Bronze preserves original bytes; Silver inputs retain named axes, provenance
and scope; Gold keeps complete results, failures/holds and interpretations.
Synthetic Gold is labelled as engineering evidence. Runtime outputs use their
own validated publication contract, including the source revision, immutable
HF arrivals, plan and per-file digests. They are not represented as tracked
source metadata. Input and output roles are explicit to prevent a publication
feedback loop. The first scientific factor plans remain held until their own
source, independence, method and N0/N1 requirements pass.

## 9 December — shared assay and columnar storage enhancements

Adopt the [five-stage methylation
architecture](methylation-system-architecture.md) and [SeSAMe.rs workspace
design](contracts/sesame-rs-workspace.md) within existing Bronze/Silver/Gold.
Computational stages are not new storage tiers. Original supplied matrices
remain Bronze; generated signals/calls/counts and QC are Silver with explicit
admission state. Observed Silver is immutable; separately version normalized,
posterior, calibrated-weight and imputed views, retaining protected-locus and
structural/no-call status. Use Arrow IPC and compatible buffers, Parquet for
typed metadata/mapping/status/result tables and optional dense chunked Zarr only
for actual need. Distinguish array FP64 beta/M from exact integer sequencing
counts and modification classes; faer borrowed views are a CPU numerical
contract, not a universal assay estimator. Preserve exact axes/status/hash per
block and full analysis family, measure actual layout/decode/transfer copies.
Existing trusted publisher, source-specific rights and immutable release
decisions apply. No new lakehouse, dataset, migration, runtime dependency or
scientific admission.

[actual-receiving-receipt]: qualification/acquisition-admission-2026-12-08/source-publication-attempt-3.json
[owning-assurance-record]: ../conductor/tracks/t00-assurance/plan.md#10-december--publication-trigger-remediation

## 18 December — graph-first layered GraphRAG and factorial Gold

Owner direction on 18 December 2026 establishes hosted-only GitHub Actions
execution and Hugging Face Hub backup with zero local retention. Separate
quantitative per-modality Silver Parquet tables
(`silver/<modality>/<dataset_id>/*.parquet`, streamed via DuckDB `hf://`)
from the Layered Hybrid GraphRAG (`graphrag/<snapshot>/`: Layer 0 provenance,
Layer 1 biological/ontology anchors, Layer 2 study/clinical context + BM25
and Biomed embeddings, Layer 3 derived Gold result edges). Complete Bronze
backup, Silver feature tables, and GraphRAG Layers 0–2 before scaling
incremental content-addressed factorial analyses (`gold/results_index.parquet`).
See [the GraphRAG and factorial track][t08-graphrag-medallion].

[t08-graphrag-medallion]: ../conductor/tracks/t08-graphrag-factorial/index.md
