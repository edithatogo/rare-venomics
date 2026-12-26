# Methylation Silver

The scope starts at the exact objects in [Bronze](bronze.json). The public
[Actions run](https://github.com/edithatogo/rare-venomics/actions/runs/51908905036)
reconciled the input plan on 26 December 2026. The selection binds 50 paths,
release identities, byte counts and SHA-256 digests from the three matching
receipt copies. Each member's release and path are hashed separately as UTF-8.
The selection digest covers compact, key-sorted JSON ordered by path digest.
This is evidence of the registered archive. A fresh full read, a successful
conversion and publication each require their own evidence.

[The registry](../../registries/methylation-silver.json) fixes ten source
manifests and the factual catalogue release. The planner checks their identities
against the live pipeline and rechecks notices and catalogue tables. It reports
assay memberships, keeping unknown counts null. Parent accessions, duplicate
assays and technical replicates cannot establish participant identities.
GSE152427 contributes the signal matrix only. Its reference-only archive is
excluded. GSE218186 covers the public IC1 source only. GSE167230 has multiple
platforms. See the [source review](../methylation-catalogue-2026-12-18/README.md).

The 44 array objects comprise 24 compressed numerical tables and 20 raw
archives. The raw files need a separately qualified method. The six other
objects from GSE199836 and GSE86832 need sequencing-specific contracts. The
selected GSE199836 results cannot define a complete feature universe. No
controlled companion data, donor links or clinical interpretation are included.

## Read-only qualification

The [Silver workflow](../../../.github/workflows/reusable-silver-normalize.yml)
builds the plan offline. A same-repository PR targeting main or a manual main
run may also check public immutable LFS metadata and a bounded prefix of each
array matrix. This reports only controlled column classes and aggregate counts.
No sample labels, individual measurements or signed URLs belong in logs or
artifacts. The prefix check cannot admit a table. Preserve the existing
synthetic and aggregate checks separately.

No release, analysis, new experiment, method approval, novelty claim, protocol
freeze or participant disclosure follows from this step.

## Numerical table qualification

[Hosted layout evidence][layout] from PR 484 covered all 24 distinct matrix
objects at the selected revision. The registry identifies the exact artifact,
checkout and receipt. It specifies separators, channel order, header width,
known repeated labels and the extra source fields for each file. The file
suffix alone cannot select a parser.

On a relevant same-repository PR, or a Medallion main dispatch with
`qualify_methylation` selected, six fixed jobs read immutable public files
in disposable runner storage. The largest three tables each have their own
job. Each receipt includes the source identity and byte counts, digests for
the three generated files, technical counts, runtime and memory information,
and the outcome for each input. A failed object fails its job. Reconciliation
must include every matrix. No participant Parquet files leave the job.

The explicit `methylation_source_observations_v1` schema is a technical Silver
projection. It is separate from the strict synthetic, fully gene-mapped
contract. Use the full source SHA-256 and dataset ID with the sample key and
probe key in joins. A second file from the same series can repeat probes.
Each multichannel label must match its expected role class before grouping.
One unconfirmed GSE125367 signal field is retained as an unspecified value.
Order alone never certifies a channel. Missing probe identifiers are rejected.

The reader checks full compressed bytes before parsing. It checks full gzip
integrity and measures expanded sizes and digests, enforcing the earlier
expanded identities where available. A second pass compares every typed
Parquet row group with the source, including keys, nulls and binary64 values.
DuckDB joins every Parquet row using the dataset, source and both technical
axes. The initial [full run][first-full] hit the engine memory limit on
large tables. Each join now covers at most 262,144 keys against the reloaded
sample table and the matching slice of the probe map. The verifier checks
each batch and the sum over all row groups. It independently requires that
the full probe axis is unique and equal to the source axis. Receipts include
the number of batches and largest join. Numeric qualification preserves
source beta fractions, M-values, detection values, signal channels, beta-prime
and unspecified numerical measurements separately.
No intensity conversion, imputation or statistical exclusion is applied.

Technical keys are local to a file. A key identifies exact one-based source
columns in the data rows. A shared header after removing channel markers
can bind fields within one matrix. Unresolved fields keep separate keys.
No linkage follows from co-occurrence, order, array count or equal dimensions.
Every probe retains its literal suffix. The entity map records unmapped probes
and leaves genes and genome builds null. A single catalogue platform is a
series annotation. Multiple or unknown platforms stay null.

[first-full]: https://github.com/edithatogo/rare-venomics/actions/runs/51917246046
[layout]: https://github.com/edithatogo/rare-venomics/actions/runs/51914967013

## Disclosure and independent receiving

The release decision for this increment allows reviewed non-participant
tables and disclosure-safe metadata only. All 23 other matrix projections
remain in runner scratch until verified and deleted. Shard artifacts contain
only fixed technical fields. Even on failure, raw labels, probes, messages,
cells and signed URLs must stay out. The receiver binds each of six unique
provider artifact IDs to its exact payload SHA-256, checkout, run, attempt,
pinned inputs, runtime and complete set of files. Counts must reconcile across
the source positions, measurement roles, probes, output rows and DuckDB join.
A missing or failed shard cannot contribute a partial success.

Every object has a numerical scope. For a matrix, the plan lists each
measurement role with its source unit. The file index uses ordered, parallel
`source_channels` and `channel_units` lists. Raw and sequencing entries
leave both null. In a matrix, the reported null count for a channel covers
only its source cells. A null column position indicates an absent channel.
The source SHA-256 anchors the original lexical representation.

One additional check runs against the GSE299394 cell-line tables before
cleanup. It requires 17 distinct pairs, all 34 source columns, an allowed
probe vocabulary and exact sample and unmapped-feature fields. It rejects
custom Parquet or Arrow metadata, including nested field metadata. It builds
and rereads the 50-row file index and checks a bounded DuckDB join. The
preflight records only technical counts, a query checksum and five file
identities. A disclosure hold leaves the technical result visible. A passing
preflight confers no publishing authority. See the [notice](NOTICE.md).

For read-only requalification on protected main, use the existing workflow.

```sh
gh workflow run medallion-graphrag-orchestrator.yml \
  --ref main -f qualify_methylation=true
```

Read the `methylation-summary-<attempt>` artifact with all six referenced
receipts. Repeat a complete attempt after any missing shard. The routine
planning path does not download the matrices. The following local checks
use invented values and committed public file metadata.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python -m unittest scripts.tests.test_methylation_silver
uv run --project tools/hf-release --frozen --python 3.15.2 \
  --with pyarrow==26.0.1 --with duckdb==2.0.1 \
  python -m unittest discover -s \
    research/qualification/methylation-silver-2026-12-26 -p 'test_*.py'
```

## Hosted results

[Read-only qualification][full] rechecked all 24 matrices across 16 series.
The [retained evidence](verified-matrices.json) includes the first attempt's
failures and exact provider identifiers. Source cells are counted before
pairing. Joined rows preserve the channel positions.
Peak memory is the process high-water mark, rounded to MiB.

| Job | Files | Source cells | Joined rows | Nulls | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| additional | 7 | 257,486,840 | 127,328,728 | 766 | 703 |
| core | 9 | 283,878,582 | 215,393,292 | 49,436 | 2,579 |
| large-beta | 1 | 610,328,552 | 610,328,552 | 0 | 1,037 |
| large-series | 1 | 241,826,360 | 241,826,360 | 9,404 | 720 |
| large-signal | 1 | 915,492,828 | 305,164,276 | 0 | 659 |
| primary | 5 | 310,315,120 | 157,923,936 | 0 | 1,184 |
| Total | 24 | 2,619,328,282 | 1,657,965,144 | 59,606 | — |

The full check used 9,139 joins. The largest contained 262,144 keys.
A direct comparison with the first attempt checked the 21 successful
source projections again, including all 63 Parquet identities. All three
earlier memory failures required a new, successful run.

There are seven raw-only series. GSE74432 and GSE97362 are primary.
GSE104812, GSE120428, GSE66552, GSE92577 and GSE92579 are the others.
The [technical review](review.md) records the scope of these holds.

## Confirmation on main

[PR 484][conversion] merged while Strict and Codecov were still running.
Both subsequently passed. The [receiving record](conversion-receiving.json)
binds the 20 changed files, both 44-check Strict results and the exact
eight hosted Silver jobs on each revision. The [main replay][main] reproduced
all 72 Parquet identities for the 24 source matrices. It also reproduced
the independent public preflight, including the factual index, notice
and grouped query. The Nextflow evidence covers synthetic comparisons only.

[conversion]: https://github.com/edithatogo/rare-venomics/pull/484
[main]: https://github.com/edithatogo/rare-venomics/actions/runs/51924830776

[full]: https://github.com/edithatogo/rare-venomics/actions/runs/51921864740

## Public release boundary

The only numerical source in the [release profile](normalization.json)
is the engineered cell line in GSE299394. Its 818,992 markers and 17
technical keys yield 13,922,864 rows with two source fields per row.
Only this source's three Parquet tables, the factual index, the notice,
the profile and two publisher controls are eligible. The full release
is capped at 512 MiB. Participant tables have no publishing path here.

The existing protected [publisher](../../../.github/workflows/publish-hf.yml)
accepts the fixed `hosted-methylation` target on current main. Its dry check
and upload regenerate and verify exact identities independently. Source
code digests, the full projection counts and a grouped query checksum
must match the profile. A partial or changed destination stops the job.
An identical release may reuse the original provenance after checking
ancestry, profile identity and the original publisher digest.

Publication requires a successful current-main Strict gate. The receiver
checks all eight files at an immutable Hub revision, rereads the index
and runs the grouped DuckDB join over HTTPS. A local preflight alone
cannot establish receiving. Preserve the publication receipt with the
actual Hub commit before advertising a queryable address.

## Received public Silver

The [publication receipt](receiving.json) records [the protected run][writer]
after [PR 486][release-code]. It resolves the original publication hold
in the [candidate review](review.md) for this eight-object family only.
See the [receiving review](receiving-review.md) for the checks and limits.
The writer checked the complete immutable bytes and repeated the grouped
query. The [table folder][tables] contains three typed Parquet files, the
notice and the profile. The [index folder][index] contains the 50 file
records. The publisher stores the manifest and provenance separately.
The [repeat run][replay] found and verified the identical objects and
repeated the remote query without creating a new Hub commit.

Use [the producer commit][producer] in `edithatogo/rare-venomics` for the
source code. The publisher retains a legacy GitHub repository address in
its controls. The Hub dataset is `edithatogo/rare-omics-atlas`.

PR 486 was merged before Strict and Codecov completed. Both subsequently
passed. GitHub cancelled the PR workflow in a separate graph stage after
all eight Silver jobs had passed. Run 51932859606 on the merged revision
reproduced all 72 table identities, the index and the query. The eight
Silver job outcomes and independent archive digests are in the receipt.

Use the existing plan to obtain the four immutable dataset addresses.
Run the Python example in the pinned DuckDB 2.0.1 environment.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/silver_feature_lake.py plan --out silver-plan.json
```

Read `received_methylation.table_uris` in the plan. The separate planned
descriptors keep their unverified state. The dataset key in the received
tables is `GSE299394`. The folder uses lowercase. Join the sample and probe
axes with both the dataset and the full source digest. The following query
checks counts on the public projection. It does not read the other matrices.

```python
import json
from pathlib import Path

import duckdb

plan = json.loads(Path("silver-plan.json").read_bytes())
received = plan["received_methylation"]
uris = received["table_uris"]
with duckdb.connect(config={"threads": 2, "memory_limit": "2GB"}) as db:
    db.execute("INSTALL httpfs")
    db.execute("LOAD httpfs")
    for name in ("features", "sample_metadata", "feature_entity_map"):
        db.read_parquet(uris[name]).create_view(name)
    rows = db.execute("""
        SELECT count(*), count(f.beta_value), count(f.detection_p_value)
        FROM features f
        JOIN sample_metadata USING (dataset_id, source_sha256, sample_id)
        JOIN feature_entity_map USING (dataset_id, source_sha256, probe_id)
    """).fetchall()
    assert rows == [(13_922_864,) * 3]
    db.read_parquet(uris["source_index"]).create_view("source_index")
    counts = db.execute("SELECT count(*) FROM source_index").fetchall()
    assert counts == [(50,)]
```

The [independent reader](receive.py) runs with read-only permissions during
a full methylation recheck. A same-repository PR that only changes
`scripts/silver_feature_lake.py` also rechecks the public addresses while
skipping the matrix conversion. The reader checks all eight object
identities against the receipt and requires an exact HTTP 206 range on
the feature file. It rereads the entire index and repeats the grouped
query using the four commit-pinned `hf://` paths. This query streams
the selected columns and can read a large part of the file. It creates
no persistent local copy of the measurement tables. The hosted
`medallion-silver-plan` artifact separates that new check from the historical
receipt. See `methylation-public-receiving.json` for the live result.

[producer]: https://github.com/edithatogo/rare-venomics/commit/6fd9cca998ceb7980f2213c3b24b3c8580ebc39f
[release-code]: https://github.com/edithatogo/rare-venomics/pull/486
[replay]: https://github.com/edithatogo/rare-venomics/actions/runs/51935613170
[writer]: https://github.com/edithatogo/rare-venomics/actions/runs/51935104915
[tables]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/e1ed5656abb5892102b2dc56f1bd9d7a497017cb/silver/methylation/gse299394/e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2
[index]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/e1ed5656abb5892102b2dc56f1bd9d7a497017cb/silver/methylation/source_index/e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2
