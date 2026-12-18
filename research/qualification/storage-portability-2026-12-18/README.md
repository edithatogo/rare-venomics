# Portable storage exports

18 December 2026. Bounded continuation of
`WP-T09-STORAGE-QUALIFICATION-01`.

## Acceptance boundary

The first storage comparison is received through PR392 and its PR395
follow-through. Its source, environment, results and receiving evidence remain
unchanged. This continuation implements the ordinary-file export requirement
from [the storage decision](../../storage-evolution-2026-12-18.md).

For the same four synthetic candidates, export both the original freeze and
the corrected, schema-evolved state to typed Parquet with a checksum manifest.
Move those exports, make the newly generated native source paths unavailable,
and verify the exports in a fresh process. Compare every typed assay and QC row,
the declared logical export schemas and nulls, and ordered eligible identifiers.

The original and corrected states both contain 200 eligible assays; matching
counts alone cannot establish state identity. Negative controls must reject
missing or changed objects, mixed states and inappropriate schema substitutions.

## Scope

Reuse the [accepted qualifier](../storage-evolution-2026-12-18/README.md), its
invented fixture, pinned packages and verified DuckLake extension. The native
adapters remain unchanged. The exported-file reader uses plain Parquet without
opening an Iceberg or DuckLake catalogue.

This is a local synthetic portability and retained-export replay check. It does
not qualify engine-catalogue backup, power-loss recovery, snapshot expiration,
garbage collection, compaction, concurrent writers, remote storage, molecular
matrices, scientific admission or production performance. Per-stage elapsed
times describe the observed run and do not rank production backends.

The production backend remains immutable files and coherent study manifests.
No production dependency, service, publisher, milestone state or scientific
definition changes.

## Actual result

The [recorded run](receipts/run-01.json) passed all four native fixture replays,
all eight relocated exports and all 17 adverse controls. The complete local
command took 25.160247 seconds, including fixture generation and validation;
this is not a query benchmark or a basis for ranking engines. See the exact
[command and exit status](receipts/run-01-command.json).

| Native candidate | Frozen assay/QC rows | Current assay/QC rows | Exported states |
| --- | --- | --- | --- |
| JSONL with manifests | 1,000 each | 1,001 each | Both passed |
| DuckDB over Parquet | 1,000 each | 1,001 each | Both passed |
| PyIceberg with SQLite | 1,000 each | 1,001 each | Both passed |
| DuckLake with DuckDB | 1,000 each | 1,001 each | Both passed |

Each frozen export retains the original four string assay columns. Each current
export adds a nullable string annotation with 1,001 null values; QC remains
Boolean. Every complete row matches the immutable fixture-derived state oracle.
The original and corrected 200-assay selections have distinct ordered hashes,
and those hashes agree across all four candidates for the corresponding state.

A [separate fresh-process replay](receipts/pyarrow-only-replay.json) then passed
all eight exports with **only PyArrow 26.0.1 installed**. DuckDB, PyIceberg and
SQLAlchemy were unavailable in that reader environment. The generated native
source paths were unavailable during both replay phases, and the extension
directory deliberately pointed to a nonexistent location. Only new disposable
paths were moved; they were restored afterward.

The adverse controls retain their actual commands, exit statuses and expected
failure messages. They cover missing or corrupted files, mixed states,
participant changes that preserve eligibility, duplicate identities, null or
string QC values, incorrect annotation types or values, changed provenance,
wrong or missing pins, optimized Python and reuse of an existing output folder.
Semantic controls recompute file and manifest hashes, so they demonstrate
rejection beyond a simple checksum comparison.

## Native state selection

The current Parquet export reads `nullable-annotation.parquet` and the corrected
QC file selected by `r2.json`; the older manifest's assay file lacks annotation.
The Iceberg frozen read verifies its snapshot schema and explicitly selects the
recorded columns. Its current read uses current metadata because a schema-only
commit need not create a new data snapshot. DuckLake reads both tables at the
selected database snapshot.

The exports use an explicit common logical schema. They do not preserve
Iceberg field IDs, arbitrary native types or complete catalogue metadata. The
receipt records native state identities and the selected columns separately
from exact physical-schema checks on the exported Parquet files.

## Reproduce

Use the [original pinned optional environment](
../storage-evolution-2026-12-18/README.md#actual-environment
) and its verified extension. The current [runtime receipt](receipts/runtime.json)
records the observed Python, packages and extension identity. Production
dependencies remain unchanged.

From the repository root, with the optional environment active:

```sh
export RV_STORAGE_EXTENSION_DIRECTORY=/absolute/path/to/verified/extensions
python \
  research/qualification/storage-portability-2026-12-18/qualify_portability.py \
  --output /absolute/path/to/a/new/disposable/run
```

An existing output directory is rejected. Keep the resulting native files,
relocated exports, source receipt, command receipt and controls together. The
native warehouse still contains location-specific references; the portability
claim applies to ordinary exported files. Recorded child-reader commands include
the source, verifier and manifest pins needed for exact replay.

The reader's `--read` mode accepts the recorded manifest and pins without loading
native table libraries. Reproduction of the complete native experiment still
requires the original pinned environment and extension. The fixture is invented
metadata, not molecular data or scientific admission.

## Integration and receiving

The [ownership record](receipts/ownership.json) preserves the first phase's
accepted source and receiving evidence. This continuation uses the same package
under the existing 100-record limit. It transfers only the two necessary package
metadata reservations and does not reopen completed historical T09 milestones.

The [unchanged local baseline](receipts/baseline.json) failed because required
native tooling, disk capacity and one upstream TLS path were unavailable. Its
original outcomes are retained. Hosted installed-hook replay, all current
required checks, independent candidate review and receiving-main verification
remain the repository delivery gates. The passing local export experiment alone
does not establish that receiving acceptance.
