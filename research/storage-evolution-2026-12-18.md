# Storage evolution: evidence before a table-format change

18 December 2026. Engineering qualification under existing T08/T09 ownership.
This decision does not change scientific readiness, frozen studies, source
rights, publication authority or the accepted numerical methods.

## Decision

**Retain immutable source files, existing release manifests and the present
study freeze as the production baseline.** Selective Apache Iceberg is one
candidate for a demonstrated table-management requirement. DuckLake and direct
Parquet queries are alternatives with different operating costs. No new
catalogue service, scheduler, uploader or production dependency is selected.

The previous conversational preference for Iceberg and its numerical priority
scores were unmeasured opinions. They are not adoption evidence. Dataset count,
archived raw bytes and the number of coding agents do not establish a need for
concurrent table writers or distributed computation.

## What already works

The source audit is bound to main
`ff6a31d4895f9b4db234b375a20c4076c3a0dd44`. Existing responsibilities are:

### Requirement: Immutable inputs

Existing owner and implementation: `experiment_pipeline.read_arrivals` binds
reviewed manifests, full Hub revisions, object inventory, sizes and digests.

### Requirement: Unchanged-analysis reuse

Existing owner and implementation: `compute_analysis_id` and `known_output`
reuse a matching completed analysis while binding code, plan, runtime, lock and
relevant gates.

### Requirement: Coherent study freeze

Existing owner and implementation: `studies_orchestrator.freeze` and
`verify_freeze` bind source, rights, protocols, graph, catalogue, design and
arrivals.

### Requirement: Complete output receiving

Existing owner and implementation: `rare_disease_batch.finish_manifest` and
`verify_run` seal and verify retained outputs and their semantic cross-links.

### Requirement: Rebuildable index

Existing owner and implementation: `rare_disease_batch.build_index` deduplicates
verified runs, rejects identity conflicts and replaces a derived index outside
immutable runs.

### Requirement: Publication

Existing owner and implementation: The existing Hub publisher serializes
reviewed releases, guards the parent commit and reads back exact immutable
objects.

These are explicit file and study contracts, not general database transactions.
They already cover the current finite workflow; a second snapshot framework or
ingestion ledger would duplicate them. Whole-analysis reuse does not establish
partition-level or stage-level incremental computation. See the [existing
experiment pipeline](experiments/README.md), [study orchestration
guide](experiments/rare-disease-orchestration.md) and
[publisher](../tools/hf-release/README.md).

At the audited revision, `research/experiments/pipeline.json` registers 46 input
releases and 11 stages. Two stages use executable engineering/reference adapters
and nine retain `planned-science`. These are configuration counts, not fresh
publication receipts, independent cohort totals or scientific admission. The
dated 30-release receiving evidence remains valid at its original cutoff.

Related work is already owned: PR #386 supplies the typed study evidence graph;
PR #390 connects the sole orchestrator to it; PR #389 receives Searchright
discovery through the existing publisher. Their source paths and integration
remain with those packages. This qualification adds no competing consumer.

## Separate the architectural decisions

### Concern: Bronze originals

Present decision: Preserve byte-identical native files and immutable references.

Trigger for a further change: A source-specific acquisition or retention
requirement.

### Concern: Tabular queries

Present decision: Reuse JSONL/CSV and existing consumers; use typed Parquet at a
real analytical boundary.

Trigger for a further change: A named filter/join/projection is measurably
inadequate.

### Concern: Query engine

Present decision: Keep one suitable engine per consumer; DuckDB is an option for
SQL over Parquet.

Trigger for a further change: The actual query needs it and exact
identifiers/types/nulls round-trip.

### Concern: Transactional tables

Present decision: Compare DuckLake and Iceberg against the file baseline.

Trigger for a further change: Repeated mutations, independent writers or actual
multi-engine interchange need transactional table state.

### Concern: Dense molecular arrays

Present decision: Preserve labelled native matrices and exact axes/masks.

Trigger for a further change: Measured chunked/random access justifies Zarr,
HDF5 or another existing array format.

### Concern: Evidence graph

Present decision: Reuse the versioned graph and scientific checks.

Trigger for a further change: A demonstrated graph consumer needs another
representation.

### Concern: Study releases

Present decision: Keep the coherent study manifest and retained output bundle.

Trigger for a further change: Extend their existing contract for a qualified new
backend.

Arrow interchange, Parquet files, a SQL engine, a transactional table format,
array storage and a scientific graph serve different purposes. Selecting one
does not require deploying all the others. Dense probe-by-sample values must
not be expanded into a long table merely to use a preferred storage library.

## Candidate comparison

### Existing files and manifests

This is the simplest production choice for the current registered releases and
controlled publisher. It retains the material needed to replay implemented
consumers without a permanently running catalogue. Scientific execution and
numerical reproducibility retain their separate qualification requirements.
Retain the existing source, schema, eligibility, immutable identity and readback
checks. A local Parquet projection may make a specific query easier without
migrating the authoritative data.

### DuckLake

[DuckLake transactions][ducklake-transactions] can atomically change multiple
tables and schema within one committed database snapshot. That is relevant to
joint changes in assay, QC and eligibility records. It is a credible first
transactional candidate when the consumer is primarily DuckDB-based SQL.

[Catalogue choice][ducklake-catalogues] remains an operating decision: a local
DuckDB catalogue permits one writing process; SQLite supports multiple local
clients with serialized writes and retries; remote multi-user work normally
requires a durable shared database. A local catalogue on an ephemeral Actions
runner is not shared persistence across independent jobs.

### Apache Iceberg

[Iceberg][iceberg-reliability] supplies atomic table updates, snapshots and
reliable reads. [Schema and partition evolution][iceberg-evolution] can support
changing analytical tables, and interoperable table access may justify it when
several actual engines must share those tables.

Core table guarantees do not automatically make all scientific tables one
consistent study. The REST protocol's [multi-table commit][iceberg-rest] is
optional and requires actual server and engine support. Always retain the
study manifest binding the exact tables, external matrices, graph, annotations,
code and protocol. A tested table implementation does not qualify every reader
or writer for its selected format version, deletion mode or data types.

[PyIceberg's SQLite catalogue][pyiceberg-config] is explicitly for exploratory
or development use. It is suitable for a local experiment, not evidence of a
qualified concurrent production deployment. Snapshot tags and expiry are not
an archive policy by themselves: [maintenance][iceberg-maintenance] must retain
every required historical metadata and data file, including external objects.

### Other technologies

Delta Lake and Hudi have no named consumer requirement here and remain deferred.
Zarr/HDF5 concern array access; they are not competing table catalogues. A graph
database, vector store, object-versioning service or distributed Spark runtime
is not justified by this storage assessment. Reconsider a specific capability
when a real consumer exposes a gap.

## Hugging Face boundary

The current archive is the commit-versioned
`datasets/edithatogo/rare-omics-atlas` repository, with its existing reviewed
publisher. It remains the selected destination for eligible immutable releases.

Hugging Face now documents [PyIceberg integration with Storage
Buckets][hf-integration]. Its example stores table data and metadata in a
bucket while the SQLite catalogue remains local. This corrects a categorical
claim that Hugging Face cannot hold Iceberg tables.

[Buckets][hf-buckets] are mutable and non-versioned, distinct from the present
dataset repository. Availability of an integration does not qualify the
existing dataset publisher as an Iceberg warehouse. A future bucket/catalogue
deployment needs explicit recovery, retention, exact client compatibility,
rights and cost evidence; no bucket or paid service is created by this package.

## Qualification and decision rules

The concrete comparison is a synthetic eligible-assay query joining assay
metadata with QC decisions. The fixture contains identifiers, disease, tissue
and QC; it does not qualify molecular-file references, rights, annotation
releases, numeric matrices or scientific admission. The existing repository
contracts remain responsible for those additional scientific requirements.

1. Pin inputs, schemas, source code, package and extension versions. Compare the
   same selected assay identifiers in stable order and check the added null
   annotation. Broader missing-value and numeric round trips remain untested.
2. Append one valid assay/QC pair and replay the same ingestion. Distinguish an
   application-level idempotence key from an engine-native uniqueness promise.
3. Correct one QC decision and read the earlier coherent freeze from a fresh
   process. Retain the original result and explicit correction lineage.
4. Interrupt a related-table update. Show what each native engine guarantees
   and what the existing study-manifest validation must reject.
5. Add a nullable annotation without changing identity, null semantics or the
   frozen result. Fail on an unsupported operation rather than emulate success.
6. Record total functional-run time, retained file counts/bytes, exact
   dependencies and actual failures. A future workload qualification must
   separately measure query/update/reopen times, peak memory, network I/O,
   bytes rewritten and maintenance cost; these remain unknown here.
7. Exercise export to ordinary files and retention of the frozen study before
   adopting a backend. Production retention/cleanup, multi-writer contention,
   remote recovery and the qualified numerical workload remain separate tests.

The [executed comparison][qualification] passes ordered-identifier equality,
one append/replay, one QC correction, the earlier freeze in a fresh process,
one all-null annotation and the constructed incomplete-update checks for all
four candidates. The [portable-export continuation][portability] additionally
passes all eight original/current exports, 17 adverse controls and fresh reads
with only PyArrow installed while generated native source paths are unavailable.
It checks complete typed rows and declared logical export schemas. Native
catalogue recovery, retention after expiry/cleanup and representative workload
measurement remain future requirements. Replay receipts, failed
harness attempts, exact versions and independent review are retained. The 11
existing repository tests also pass for source identity, unchanged-analysis
reuse, freeze integrity, output sealing and index rebuilding. These are
separate evidence scopes.

The local synthetic comparison is a capability check, not a speed ranking or a
production acceptance test. Tiny-fixture timings do not establish a benefit on
the molecular workload, and a simulated interruption does not test power loss.

**Adopt a table backend only when all of these conditions hold:** a named
consumer requirement is unmet by the baseline; identical scientific semantics
and historical replay are demonstrated; the actual engine/catalogue pair passes
failure recovery and retention tests; its workload measurements meet a budget
declared before production qualification or remove observed operational
failures; and its persistent deployment has acceptable cost and maintenance
requirements. Predeclare the query/data shape, reader/writer concurrency,
elapsed-time and memory limits, retention/recovery requirements and operating
cost. Leave values unset until a real consumer supplies them.

If direct Parquet queries meet that requirement, stop there. Prefer DuckLake
when a DuckDB-centred, multi-table transactional workload is simpler to operate.
Prefer Iceberg when actual cross-engine table interoperability or a measured
advantage of the selected engine/catalogue supplies the missing capability.
Writer concurrency alone does not distinguish it from DuckLake. Neither choice
is a new prerequisite for the accepted Kabuki analysis or other independent
science.

## Conductor integration

One bounded work package, `WP-T09-STORAGE-QUALIFICATION-01`, records this audit,
current documentation, local experiment and independent review under existing
T08/T09 milestones. It does not create seven new scientific/storage tracks or
reopen the completed historical T09 release. Canonical readiness stays in
`conductor/dependencies.json`.

The package's acceptance is a reviewed storage decision and reproducible
engineering evidence. Production migration is conditional on the tests above;
an unneeded migration is not unfinished science. Native-hook, Strict CI,
privacy/dependency/provider checks and receiving-main verification still govern
repository delivery. The optional experiment does not enter the publisher,
scientific runtime or default dependency lock.

[ducklake-transactions]: https://ducklake.select/docs/stable/duckdb/advanced_features/transactions
[ducklake-catalogues]: https://ducklake.select/docs/stable/duckdb/usage/choosing_a_catalog_database
[iceberg-reliability]: https://iceberg.apache.org/docs/latest/reliability/
[iceberg-evolution]: https://iceberg.apache.org/docs/latest/evolution/
[iceberg-rest]: https://iceberg.apache.org/docs/latest/rest-protocol/
[iceberg-maintenance]: https://iceberg.apache.org/docs/latest/maintenance/
[pyiceberg-config]: https://py.iceberg.apache.org/configuration/
[hf-integration]: https://huggingface.co/docs/hub/en/storage-buckets-integrations
[hf-buckets]: https://huggingface.co/docs/hub/storage-buckets
[qualification]: qualification/storage-evolution-2026-12-18/README.md
[portability]: qualification/storage-portability-2026-12-18/README.md
