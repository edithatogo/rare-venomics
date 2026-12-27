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

## Received public tables

The [protected publisher](https://github.com/edithatogo/rare-venomics/actions/runs/51935104915)
verified [eight objects at an immutable revision](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/e1ed5656abb5892102b2dc56f1bd9d7a497017cb).
A [second run](https://github.com/edithatogo/rare-venomics/actions/runs/51935613170)
verified the same release in place. Both ran from the merged PR 486 source
and passed the same Strict gate. The 156,194,237 bytes cover three tables
from one engineered cell-line file, the factual index of 50 files, the
notice, normalization profile, manifest and provenance. The hosted reader
checked every object and reproduced the grouped join of 13,922,864 rows
across 17 technical keys. Participant measurements remain excluded.

The [receiving record](publication-receiving.json) retains the original
publication receipt, the fields omitted or changed on recheck, and the
two pairs of provider artifact identities. For the second receipt, omit
the listed fields from the first and apply the replacements. Serialize each
as sorted JSON with two-space indentation and a trailing newline. Both
digests must match their respective publication members. An independent
review matched all eight paths, sizes and Git identities, including four
LFS pointers, and checked the four downloaded control files by SHA-256.
The full table readback and query ran on the hosted publisher.

Use `scripts/silver_feature_lake.py plan` and select `received_methylation`.
Its three `table_uris` use the pinned revision. The factual index is under
`source_index_uri`. Planned descriptors remain unverified. This receipt
confers no participant linkage, biological mapping or scientific admission.

## Reproducing the received tables

[PR 486](https://github.com/edithatogo/rare-venomics/pull/486) landed at
`6fd9cca998ceb7980f2213c3b24b3c8580ebc39f`. All 17 changed files and the
provider's test merge have the same Git tree as main. The eight Silver jobs
passed on the [PR run](https://github.com/edithatogo/rare-venomics/actions/runs/51931989803).
That workflow was later cancelled. The [main replay](https://github.com/edithatogo/rare-venomics/actions/runs/51932859606)
completed, including the graph and metadata jobs. [Strict CI](https://github.com/edithatogo/rare-venomics/actions/runs/51932342225)
and the [registered Bronze readback](https://github.com/edithatogo/rare-venomics/actions/runs/51932342341)
also passed on main.

The [engineering review](implementation-review.json) records the exact
files, provider receipts and independent checks. It distinguishes those
results from receiving the changed code below.

- **S1** covers both earlier runs and both new Silver job sets. The reviewer
  verified 28 ZIP digests and compared 96 technical records. Each run
  represents the same 24 matrices, 72 Parquet files, 2,619,328,282
  measurements, 59,606 missing values and 1,657,965,144 joined rows. These
  are technical attestations. The hosted conversion discards the participant
  tables. The independent column check used 17,595 invented values.
- **S2** addresses a checksummed receipt that reports a changed output. The
  original receiver rejected 39 of 120 altered records. [The comparison](check_replay.py)
  rejected the other 81. Run it after structural verification and before
  uploading the summary. It checks the same six current-run files against
  [the retained reference](verified-matrices.json), matching by compressed
  source digest within each shard. Retry count, elapsed time and free-space
  observations can vary. All table counts and byte identities must match.
  An explicit public hold remains a hold without dropping a valid technical
  measurement. A changed verified preflight fails.
- **S3** covers the public reference above. Both publisher ZIP pairs and
  all eight selected members matched. Seventeen altered or linked receipt
  cases failed. Absent evidence exposes no table address.
- **H1** remains open until the candidate has its own hosted and protected
  receiving results. The comparison grants no publication or analysis
  authority. The release profile and all six derivation inputs are unchanged.

## Graph and factorial verification

See the [graph evaluation](../public-graphrag-relevance-2026-12-23/README.md)
for retrieval modes, evidence limits and the independent relevance work.

- Finding: GR1
  - Observation and repair: Recheck every provider archive before treating
    retries as duplicates. Reject changed archive digests and incorrectly
    typed identifiers.

- Finding: GR2
  - Observation and repair: Match the complete result family inventory and
    preserve all attempts. The synthetic Parquet check retained three passing
    and two failed attempts.

- Finding: GR3
  - Observation and repair: A new graph seal could conceal an empty index.
    Reconstruct the deterministic indexes from the nodes. Link the earlier
    AIHW readback only to its exact release.

- Finding: GR4
  - Observation and repair: Reject an empty dataset set and boolean
    substitutes for numeric IDs. Reconcile the full plan even when there are
    no new shards.

- Finding: GR5
  - Observation and repair: Reuse identical download and verification steps.
    Check the matrix outcome against the expected work so a later failure
    cannot disappear.

- Finding: GR6
  - Observation and repair: Reject malformed, blank and duplicate evidence
    identities. The full catalogue check resolved 625 directed links to 19
    evidence records.

- Finding: GR7
  - Observation and repair: Hold the two singleton stream references that lack
    datasets. Invalidate earlier case IDs when the execution contract changes.

- Finding: GR8
  - Observation and repair: Removing an entire received release or changing a
    reference into a dataset survived a new graph seal. Reconstruct Layer 0
    from the source catalogue. The recheck rejected all 26 altered cases and
    22 receipt substitutions.

- Finding: GR9
  - Observation and repair: A report with 24 IDs and no rankings passed the
    initial handoff. Match the scorer's digest, frozen cases, five methods per
    question and both sets of denominators. Keep the measured outcome separate
    from engineering acceptance.

| Metadata scope | Completed | Held | Inapplicable | Reused |
| --- | ---: | ---: | ---: | ---: |
| Previous main run | 43 | 300 | 107 | 0 |
| Revised offline plan | 41 | 302 | 107 | 0 |
| Repeat with the revised receipts | 0 | 302 | 107 | 41 |

The 450 ordered cases agree except for the two newly held references.
To reproduce the disposition hash, sort by tranche, source dataset and
target dataset. For each case, use those three keys followed by the prior
status, revised status, replay status and revised case ID. Hash the compact
UTF-8 JSON array of these rows without a trailing newline. An omitted shard
rescheduled eight cases while 33 remained reusable. Both registered
scientific families stayed held. No new numerical or clinical result follows.

## Query and verify the public release

Open the [public tables][tables] and the separate [file index][index].
The canonical [producer commit][producer] is in `edithatogo/rare-venomics`.
The publisher controls retain an earlier GitHub repository address.
The Hub dataset is `edithatogo/rare-omics-atlas`.

Generate the plan from a checkout of this repository.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/silver_feature_lake.py plan --out silver-plan.json
```

Read the three table addresses from `received_methylation.table_uris` and
the fourth from `received_methylation.source_index_uri`. The plan uses the
lowercase catalogue key `gse299394`. The Parquet `dataset_id` is the GEO
accession `GSE299394`. Use that exact case for filtering. Always join on
the full dataset, source digest and technical key. The profile gives
the units and the [notice](NOTICE.md) gives the citation requirements.

The following Python example uses DuckDB 2.0.1. It streams the selected
public columns and can read a large part of the feature file.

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
        WHERE f.dataset_id = 'GSE299394'
    """).fetchall()
    assert rows == [(13_922_864,) * 3]
    db.read_parquet(received["source_index_uri"]).create_view("source_index")
    counts = db.execute("SELECT count(*) FROM source_index").fetchall()
    assert counts == [(50,)]
```

The [read-only verifier](receive.py) consumes the exact plan file before
the workflow uploads it. It checks all eight object identities, requires
a four-byte HTTP 206 response with the correct range and verifies the
dataset and source keys on all 17 technical sample records. It compares
the entire 50-row index with the reviewed file metadata and repeats the
grouped query over four revision-pinned `hf://` addresses. This uses the
publisher's SQL through a different client path. The original full-byte
readback remains a separate result.

The full methylation check runs this verifier. A same-repository PR
changing only `scripts/silver_feature_lake.py` runs the public check
without starting the six matrix jobs. On success, compare `plan_sha256`
in `methylation-public-receiving.json` with the exact `silver-plan.json`
in the same `medallion-silver-plan` artifact. A fresh read has its own
run, attempt and checkout. The plan still reports historical evidence.
A failed reader stops the job and retains only a short failure record.

The [review](receiving-review.md) records the checks and limitations.

[producer]: https://github.com/edithatogo/rare-venomics/commit/6fd9cca998ceb7980f2213c3b24b3c8580ebc39f
[tables]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/e1ed5656abb5892102b2dc56f1bd9d7a497017cb/silver/methylation/gse299394/e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2
[index]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/e1ed5656abb5892102b2dc56f1bd9d7a497017cb/silver/methylation/source_index/e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2
