# Verifying the keys of public Silver tables

The [bounded reader](../silver-multimodality-2026-12-26/receive_plan.py)
checks the public addresses and row counts. A valid footer can survive a
change in the body of a table. The [full reader](../silver-multimodality-2026-12-26/verify_public_keys.py)
therefore verifies every byte and checks the keys within each publication
before Gold can use cached results, import history or export metadata.

## Expected observations

| Publication run | Feature rows | Metadata keys | Mapping keys | Structure |
| --- | ---: | ---: | ---: | --- |
| 50564610729 | 12 | 1 | 12 | Complete grid |
| 51935104915 | 13,922,864 | 17 | 818,992 | Complete grid |
| 51975054632 | 4,825,344 | 192 | 25,132 | Complete grid |
| 51977204997 | 214,764 | 32 | 16 | Workbook rows |
| 52084566052 | 1,302 | 14 | 93 | Complete grid |

All 16 public tables must match the reviewed sizes and digests. In each
grid the two axes have unique keys. Each observation must join to both
axes. Each technical column must cover every distinct feature. This
condition and the exact row total rule out duplicated pairs. Ordinals
exist only inside the local query. In the fifth group a label must agree
with its identifier, and the identifier must also be unique on its own.
All 93 biological mappings remain on hold.

Workbooks vary in length. The reader checks the declared row count and
distinct source row numbers for each edition, source and gene. In each
reviewed group, the first source row must be two. Later rows may have
gaps. Editions may share a mapping.
The separate 50-row methylation file index must equal the reviewed
release plan. It adds no observations.

## Bounded queries already received

The [preview](https://github.com/edithatogo/rare-venomics/actions/runs/52116088083)
completed on attempt two. Attempt one failed during the projection
runtime inventory after HTTP 503 responses. The
[protected run](https://github.com/edithatogo/rare-venomics/actions/runs/52118823899)
completed on its first attempt. Both matched the 16 address and count
records, including 18,964,286 feature rows in total. Each query used the
expected prefix, trailer and footer ranges. All 450 scientific cells
remained on hold. Neither run included the new full-object step.

## Protected failure and offline repair

On 28 December the [first full read](https://github.com/edithatogo/rare-venomics/actions/runs/52196498024/job/161408386809)
passed the address checks and the 18 offline tests. DuckDB then reported
`OutOfMemoryException`. The workflow skipped historical import and Gold
reconciliation. No table or memory peak was identified in the hosted log.

Both row orders of a synthetic 17 by 818,992 grid exhausted the spill budget
with the old reader. DuckDB's plan joined the two dimensions before reading
the observations. The revised connection keeps the declared join order and
build sides. It streams observations through each dimension and counts the
features reached in each column with a bitmap. A repeated pair cannot stand
in for a missing pair, even when the two marginal counts agree.

The [offline results](bounded-readers.json) cover both row orders at the
methylation and expression dimensions. All four final queries completed
without spill. The highest DuckDB buffer reading was 201,026,786 bytes.
The generated keys contain no measurements. The existing factual file
index was checked separately. Hosted verification remains required.

## What to verify on protected main

Use a scheduled or default manual run of the existing
[orchestrator](../../../.github/workflows/medallion-graphrag-orchestrator.yml).
The [build](../../../.github/workflows/reusable-graphrag-build.yml)
keeps the count and key receipts separate. The bounded review specifies
115,168 DuckDB bytes plus 64 prefix bytes. The full read covers
171,416,865 object bytes before retries. It permits at most three attempts
per object, a 360-second process limit and a seven-minute step limit.
DuckDB uses two threads, a 1 GB memory setting and at most 2 GB of spill.

Match the successful job, checkout, run, attempt and provider archive
digest. Check `silver-key-check.json` against the canonical digest of
`silver-range-check.json`, the input graph, the reviewed selection,
the snapshot and every group above. Require the factual index and all
negative admission flags. Only public technical identities, aggregate
counts and digests leave scratch in the key receipt. A preview must
omit this receipt and retain a null key digest. Existing published
artifacts keep their original identities.

[Qualification](qualification.json) and the [review](review.json)
describe the offline controls and the earlier fifth publication. They
cannot establish that a subsequent protected read succeeded. No check
joins people across publications, processes participant values or grants
scientific admission.
