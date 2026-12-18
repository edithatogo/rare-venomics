# Rare Venomics storage candidate qualification

**18 December 2026. Actual local synthetic execution, not production adoption.**

All four candidates passed the bounded functional comparison. These results
support retaining the existing file-and-manifest architecture while deciding
whether a transactional format solves a measured operational problem. They do
not establish that Iceberg or DuckLake is faster, cheaper or scientifically
more valid for Rare Venomics.

This experiment implements a minimal analogue of immutable file manifests;
it does not execute or audit the repository's existing readers/publishers.
The repository already has coherent snapshot and idempotence mechanisms.

## Actual environment

- Python 3.15.2.
- DuckDB 2.0.1, PyArrow 26.0.1, PyIceberg 0.12.0 and SQLAlchemy 2.1.10.
- DuckLake extension `08089b16dc`, installed from DuckDB's core extension source.
- All packages were installed in the isolated `.venv` under this scratch folder.
- Exact observed dependency versions are in `requirements-observed.txt`.
- `environment.json` records the extension's path, size and SHA-256.

The experiment changed only disposable local files. No datasets were downloaded
or published, and no remote catalogue, credentials or paid service was used.
Installing Python packages and the official extension was the only external
network activity. This source/evidence bundle is now incorporated into the
repository under `WP-T09-STORAGE-QUALIFICATION-01`; its production dependencies
and storage backend are unchanged.

## Fixture and comparison

The deterministic fixture contains 1,000 invented assay rows, 1,000 corresponding
QC rows and 500 invented participant identifiers. Each participant intentionally
has two assays. Eligibility in this experiment means only the test predicate
`disease=kabuki AND tissue=blood AND qc_pass`. It is not scientific admission,
and the assay count is not an independent-participant count.

The same ordered eligible assay identifiers were compared against a Python
reference after every relevant state change. Each candidate used native
library operations and one controlled writer:

### Candidate: Immutable JSONL + SHA-256 manifests

Initial eligible assays: 200

After one append: 201

After one QC correction: 200

Rows after append replay: 1,001

Fresh-process original freeze: Same original 200 identifiers

### Candidate: DuckDB over immutable Parquet + manifests

Initial eligible assays: 200

After one append: 201

After one QC correction: 200

Rows after append replay: 1,001

Fresh-process original freeze: Same original 200 identifiers

### Candidate: PyIceberg with local SQLite SQL catalogue

Initial eligible assays: 200

After one append: 201

After one QC correction: 200

Rows after append replay: 1,001

Fresh-process original freeze: Same original 200 identifiers

### Candidate: DuckLake with local DuckDB catalogue

Initial eligible assays: 200

After one append: 201

After one QC correction: 200

Rows after append replay: 1,001

Fresh-process original freeze: Same original 200 identifiers

Equal counts alone were insufficient: ordered-identifier hashes and complete
identifier lists were checked. The original ordered hash is
`44170900bb5192323b37823e32053683cad7f62ba4e505c7a64b91acf7eba942`.
The appended and corrected states have different recorded hashes.

All candidates also preserved existing identifiers and eligibility after adding
an all-null annotation. JSONL/Parquet used new immutable files; Iceberg used a
native nullable-string schema addition; DuckLake used `ADD COLUMN VARCHAR`.

## Partial updates and idempotence

**File manifests:** the application rejects an unpaired pair of in-memory row
lists before writing new immutable files or a manifest. The previously frozen
pair continues to read. This checks the application preflight and manifest
selection; it does not simulate a crash between physical file writes, rename
atomicity or a concurrent publication.

**Iceberg:** committing the new assay before the matching QC record produces an
observable mixed current state. The application rejects mismatched key sets.
The explicit pair of old table UUIDs and snapshot IDs remains readable, including
from a fresh process after the later QC correction. Both initial snapshots were
tagged `study-freeze`; no expiry or physical cleanup was attempted.

**DuckLake:** an assay-only insert inside a transaction remained invisible to a
second connection in the same process. Rolling that transaction back restored
the original state. The actual paired append was committed in one transaction.
The original database snapshot remained readable after correction and schema
change, including from a fresh process after closing the writer.

**Replay control belongs to the application in all four tests.** A same-key,
same-content preflight identifies the repeated append as a no-op. This is not a
claim of engine-enforced uniqueness, exactly-once delivery, process-crash
recovery or multi-writer safety. The pair-completeness check deliberately covers
the constructed failure, not arbitrary semantic inconsistency.

## Evidence and failed attempts

`run-04/receipt.json` records the passing run after independent review. The
earlier passing `run-03/receipt.json` and its exact
`attempts/qualify_storage.attempt3.py` remain intact. `run-01/receipt.json` and
`run-02/receipt.json` retain failures. `execution-history.json` binds each
receipt to the exact script SHA-256 and actual exit status; earlier scripts and
the prior environment record are preserved under `attempts/`.

Both failures were in the experimental harness, not established storage-engine
defects:

1. DuckDB 2.0 left a scalar result unfinished after `fetchone()`. The next Arrow
   registration failed. Consuming the query with `fetchall()` fixed the caller.
2. A table alias placed after a DuckLake time-travel clause did not parse. A
   subquery around each historical table read resolved the SQL syntax.

No failed result has been overwritten or relabelled as a pass.

Independent review found that the original assertion-based checks could be
disabled by Python optimization. The entry point now explicitly raises before
execution under `-O` or `PYTHONOPTIMIZE`. Both normal execution and a fresh read
check Python 3.15.2, every version in the observed requirements file, and that
file's SHA-256 against `environment.json`. Before loading DuckLake, the retained
binary's size and SHA-256 must match. After loading, the reported extension
version and resolved binary path must match, and its size and SHA-256 are checked
again. DuckDB's normal extension signature verification remains enabled. These
are reproducibility checks, not a security boundary against modification of the
script and its expected evidence together.

`controls-run04/receipt.json` retains 12 expected rejections and one successful
portable-entry check. The rejected cases cover optimization by flag and
environment, three invalid argument combinations, the wrong extension size,
wrong extension hash, changed package pin, changed requirements-file hash,
changed Python pin, wrong loaded extension version, and an existing output
directory. The positive case loads the original extension from an explicitly
supplied directory and reads the exact original 200-identifier freeze.
`verify_controls.py` records the commands, overrides, exit codes and captured
output. `ruff-review.json` records explicit lint and format checks of both
scripts using the repository's Ruff configuration. These checks do not imply
the experiment runs in the repository's normal test or coverage scopes.

## Reproduce

Use a clean working directory outside Git. Copy `qualify_storage.py`,
`verify_controls.py`, `environment.json` and `requirements-observed.txt` there.
The repository retains small receipts; native warehouses, catalogue files and
the extension are separately retained in the complete archive identified by
`archive-reviewed-receipt.json`. No native binary is stored in this Git tree.

In that clean working directory, recreate the isolated dependencies:

```sh
uv venv --python 3.15.2 .venv
uv pip install --python .venv/bin/python -r requirements-observed.txt
```

Copy the exact extension from the retained archive, or use DuckDB's ordinary
official installation command below. The replay checks its pinned hash and
version; a newer/different binary fails and needs a separate qualification.

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
import duckdb
with duckdb.connect() as connection:
    directory = str(Path('extensions').resolve())
    connection.execute('SET extension_directory=?', [directory])
    connection.execute('INSTALL ducklake')
PY
.venv/bin/python -u qualify_storage.py --output run-04
.venv/bin/python verify_controls.py
```

Both output directories must be absent. Keep all original evidence intact.

Use the retained official extension at the relative path in `environment.json`.
The script verifies and loads that exact binary; it does not install or download
a replacement. The default extension directory is `extensions` beside the
script. To use an existing copy elsewhere, set `RV_STORAGE_EXTENSION_DIRECTORY`
to the directory containing `v2.0.1/linux_amd64/ducklake.duckdb_extension`:

```sh
RV_STORAGE_EXTENSION_DIRECTORY=/absolute/path/to/extensions \
  .venv/bin/python -u qualify_storage.py --output run-reproduction-portable
```

An omitted or different binary fails qualification before a new output directory
is created. The retained binary is for the observed Linux amd64 environment;
other platforms need a separately recorded qualification. The requirements
freeze pins versions, not package-wheel hashes. Do not enable Python optimization.

To re-read one original freeze in the existing location:

```sh
.venv/bin/python qualify_storage.py --read iceberg \
  --freeze run-04/pyiceberg_sqlite/freeze.json
.venv/bin/python qualify_storage.py --read ducklake \
  --freeze run-04/ducklake_local/freeze.json
```

`--read` and `--freeze` must be provided together; `--read` cannot be combined
with `--output`. These read examples refer to the newly generated `run-04`,
not the historical receipt-only directories in this repository.

Native catalogue and warehouse metadata contain absolute scratch paths. Moving
those archived files is not automatically a valid relocation. Regenerate the
synthetic experiment in its new directory; portable remote warehouse publication
needs its own qualification.

## What this does not measure

Each receipt includes elapsed wall time, retained files and retained bytes as
execution diagnostics. They include setup, imports, validation and different
retention/layout behavior. DuckLake may inline small data into its catalogue.
The file baseline makes full immutable copies. Consequently those numbers are
**not comparable query benchmarks or evidence of a performance/storage winner**.

The fixture qualifies only the listed assay/QC rows. It contains no molecular-file
references, rights/consent checks or numerical arrays. There was no large-matrix
test, remote/Hugging Face publication, Rust-client interoperability test, clinical
analysis, original Kabuki rerun, multi-process
write contention, killed-process crash recovery, snapshot expiry, orphan-file
cleanup, garbage collection or compaction. Catalogue loss/rebuild and relocation
were not exercised. Such claims remain unqualified.

## Decision implications and primary references

Retain the current production path. DuckDB querying existing Parquet is a
reasonable next step when an actual SQL consumer warrants it. DuckLake is a
credible transactional candidate if coordinating several tables in one SQL
transaction is the material need. Iceberg is a credible candidate when specific
required engines or tools need its table interoperability and the exact
catalogue/client combination qualifies. A shared-writer requirement alone does
not favor Iceberg; both transactional candidates require an appropriate
catalogue and contention tests. Schema evolution was demonstrated here for
both formats, while partition evolution was not tested. Neither replaces
scientific lineage and the study-level freeze.

- [DuckDB Parquet](https://duckdb.org/docs/2.0/data/parquet/overview): querying
  Parquet does not itself require a lakehouse migration.
- [Iceberg REST protocol](https://iceberg.apache.org/docs/latest/rest-protocol/):
  multi-table commit is optional and requires exact server/client support.
- [PyIceberg configuration](https://py.iceberg.apache.org/configuration/): its
  SQLite catalogue is documented for development/exploration.
- [DuckLake transactions](https://ducklake.select/docs/stable/duckdb/advanced_features/transactions)
  and [catalogue choices](https://ducklake.select/docs/stable/duckdb/usage/choosing_a_catalog_database):
  database-wide snapshots; catalogue choice determines supported access patterns.
- [Iceberg maintenance](https://iceberg.apache.org/docs/latest/maintenance/) and
  [DuckLake snapshot expiry](https://ducklake.select/docs/stable/duckdb/maintenance/expire_snapshots):
  historical study references require an explicit retention policy.
- [HF Bucket integration](https://huggingface.co/docs/hub/en/storage-buckets-integrations):
  PyIceberg can store data and metadata in a Bucket while its example SQL
  catalogue stays local.
- [HF Storage Buckets](https://huggingface.co/docs/hub/storage-buckets): mutable,
  non-versioned working storage distinct from commit-versioned dataset releases;
  account allowance and costs must be assessed before a new operational store.

This qualification warrants a conditional choice, not a production migration.
