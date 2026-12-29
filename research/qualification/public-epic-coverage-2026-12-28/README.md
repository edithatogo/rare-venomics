# Public EPIC probe coverage

All 818,992 literal probe identifiers in the [GSE299394 feature
map][publication] occur in the [pinned EPIC B5 reference][contract].
Seven identifiers share a position with another reference ID. The
[comparison record][index] preserves them individually. These matches
describe the released feature axis only. The catalogue label GPL21145
cannot identify the exact manifest used to produce the matrix.

| Quantity | Count |
| --- | ---: |
| Reference rows | 866,553 |
| Exact probe identifiers in both sources | 818,992 |
| Reference identifiers outside the Silver axis | 47,561 |
| Silver identifiers alone at their reference position | 818,985 |
| Silver identifiers with a second reference ID at that position | 7 |
| Different positions among Silver identifiers | 818,989 |
| Positions shared with another reference ID | 4 |
| All reference IDs at those four positions | 8 |

Each shared position has at least two IDs. Eight reference IDs across
four shared positions give exactly two per position. Seven are on the
Silver axis and one falls outside it. Counting only Silver rows would
miss that collision. Use the whole reference before restricting a join
to the Silver keys. Position here means chromosome and zero-based start
in hg38. The comparison retains strand and mapping quality in the
checksum. It applies no quality threshold, mask or new exclusion.

## Read-only comparison

The [checker][code] verifies the metadata graph and requires a single
Layer 0 methylation publication identical to the retained receipt. It
uses only the reviewed non-participant feature map. It checks the
complete object before parsing, including its length and digest.
The [shared reader][map] closes each failed response before the next
attempt. A length or digest mismatch stops the check immediately.
Every technical key must retain GSE299394, the full source digest
and a unique literal probe ID. The original mapping status stays
unmapped. Genome build, gene symbol and entity ID stay null in Silver.

The [reference reader][reader] verifies the ordering and coordinate
files against both pinned digests. The two files must agree by row.
Use every full reference ID once, including non-CpG entries when
counting shared positions. Require each selected probe to match its
complete identifier and have a reference position. Keep the reference
ordinal one-based. Never remove a suffix or collapse probes by position.

For the axis hash, append LF to each literal ID in original feature-map
order. For the relation hash, write one compact ASCII JSON array per
line in the same order with a final LF. Each array contains the probe
ID, reference ordinal, an array of chromosome, integer start, strand
and integer mapping quality, and a status string. The status is
`single_identifier_at_coordinate` for one reference occurrence and
`multiple_identifiers_at_coordinate` for more than one. Use SHA-256
for both byte streams. Retain only digests and counts.

An independent DuckDB 2.0.1 replay read the same three pinned objects.
It assigned row numbers to each reference table and the feature map
in file order with one thread. It checked row and key counts before
joining the reference files by ordinal. It counted all reference IDs
per chromosome and start, then left-joined the features by literal ID.
Both hashes and every count reproduced. Including strand in the
position would yield 818,990 distinct triples. The comparison keeps the
more conservative chromosome and start grouping for ambiguity.

## Execution and receiving

Only a main-branch dispatch of the [Medallion orchestrator][workflow]
with `qualify_probe_identifiers` selected requests this check. Leave
intake and numerical replays off. The reusable graph job uses read-only
permissions. It checks the existing public Silver objects and keys
first. The optional step uses Python 3.15.2 and PyArrow 26.0.1, with a
210-second command bound inside a four-minute step. The existing job
timeout still applies. A failed or skipped step provides no receipt.

The local shell replay used invented provider IDs. It took 19.67
seconds and recorded 814,272 KiB as the largest child resident-set
high water mark. This measurement excludes the rest of the hosted job.
It establishes neither hosted capacity nor a performance qualification.

On main, require the upload step to succeed. Match the job log and
provider artifact ID, ZIP digest, byte count, source, run and attempt.
Open the single JSON member and compare its hash with the step log.
Verify the index digest, exact comparison and false boundary flags.
Check the initial graph digest against the metadata snapshot before
attaching historical families. The separate artifact name is
`public-probe-coverage-<commit>-<run>-<attempt>`. Retention is 14 days.

## Find the methylation tables in each Gold revision

The [26 December guide][first-guide] gives the original inventory
counts. The linked publisher runs and their receipts identify the
three immutable revisions. The two later catalogues include a fifth
publication and record the bytes logged during DuckDB reads.

| Gold revision | Run | Bronze manifests | Silver releases | Tables |
| --- | --- | ---: | ---: | ---: |
| [`d4dd2b2c`][rev-one] | [52032522250][one] | 6 | 4 | 13 |
| [`c3a920bc`][rev-two] | [52266218956][two] | 7 | 5 | 16 |
| [`5c847a11`][rev-three] | [52367298580][three] | 7 | 5 | 16 |

Join on both `dataset_id` and `normalization_id`. In `silver_tables.parquet`
select `gse299394` and match the normalization ID in the [index][index].
Check the four full addresses and digests against the original
[publication receipt][publication]. The first three tables below share
the `silver/methylation/gse299394/` prefix. The fourth indexes the wider
source inventory and uses `silver/methylation/source_index/`.

| Table | Rows | Unit |
| --- | ---: | --- |
| `features` | 13,922,864 | Probe and technical key |
| `sample_metadata` | 17 | Technical key |
| `feature_entity_map` | 818,992 | Original probe identifier |
| `source_index` | 50 | Indexed source file |

The four tables total 156,180,115 bytes and link to one [Bronze
manifest][origin]. Their addresses and hashes agree across all three
catalogues. This probe check reads only the feature map.

All 13 original records agree on their shared fields. Across the full
inventory, joining the tables directly to their sources gives 19 links
in the first catalogue and 22 in each later one. Each of the three CPIC
tables has three source manifests. Count each table once when adding
sizes. In each expanded catalogue, `duckdb_bytes` totals 115,168 bytes
from logged trailer and footer reads, including 76,297 for methylation.
The original catalogue lacks this field. Its byte count is unknown.

To compare the metadata decisions, match the tranche, source, target,
mode and tier. Each combination occurs once per catalogue. In each
transition the graph revision changed and all 450 cell IDs changed.
The 41 completed metadata checks also received new evidence hashes.
Outcomes remained the same, with 302 holds and 107 inapplicable cases.
All 450 scientific decisions stayed on hold. Matching the five fields
supports this comparison only. Reuse still requires the exact metadata
key and a verified cache.

[first-guide]: ../medallion-gold-2026-12-26/README.md
[origin]: ../../releases/2026-12-10-rare-disease-array-chromatin-originals/manifest.json
[one]: https://github.com/edithatogo/rare-venomics/actions/runs/52032522250
[two]: https://github.com/edithatogo/rare-venomics/actions/runs/52266218956
[three]: https://github.com/edithatogo/rare-venomics/actions/runs/52367298580
[rev-one]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/d4dd2b2cf0e803ff89cb81085c3d2182dd48d5bf/gold/medallion/v1/59e7533b673526a9ae3c7fc4ccbbbf10e66f98d16057a2f8fc4ca33952e7c700/6edf5f74413daca68a0fa14497dbb3365d9119276ec5b67284617c469666be35
[rev-two]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/c3a920bcf5f1fcb1955232fd335eb10212d63291/gold/medallion/v1/e50ea3ebccec503795f009083a6ac2519180c05a793fd535babe2da232437ea5/c793bb5458e84f1ad7427b92cef740b9d1fd7d1a4751b7a7315b3e527fd591b0
[rev-three]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/5c847a117df40964656f70f474f51e0e0347367a/gold/medallion/v1/8db218472d7aa15355c4badea113c92b3f52b533b827fea09385da2c25092988/59afb9f424162a1aaabe0174d60b13c6c1ae8d7ed097de62fba903f5c9cd77ad

## Limits

Follow the [cell-line notice][notice] and reference terms. Temporary
reference files are for analytical use only. No reference rows, sample
measurements, participant records or new crosswalks leave the job.
The check writes no Silver or Gold data and adds no graph edge. The
shared reader and workflow edits change the software identity for
future frozen replays. Existing results keep their original identity.
These matches cannot establish a biological link, gene assignment,
specimen identity or scientific finding.

[publication]: ../methylation-silver-2026-12-26/publication-receiving.json
[contract]: ../../contracts/epic-platform-reference-v1.json
[index]: index.json
[code]: ../../../scripts/silver_probe_identifiers.py
[map]: ../../../scripts/silver_gene_identifiers.py
[reader]: ../../../scripts/epic_reference.py
[notice]: ../methylation-silver-2026-12-26/NOTICE.md
[workflow]: ../../../.github/workflows/medallion-graphrag-orchestrator.yml

## Where the counts appear in the graph

The [graph builder][builder] adds `public_probe_coverage` to the Layer 0
node for `2026-12-10-rare-disease-array-chromatin-originals`. The counts
refer only to the GSE299394 cell line within that release. A query that
returns the node gets a copy of the comparison. The counts do not enter
the search text or the score. No new relationship follows from a match.

The [Silver reader][lake] checks the index and reference contract against
their expected digests. It checks the full public receipt, including
the exact feature object, normalization and immutable revision. The
graph verifier reconstructs the release before accepting the counts.
A changed index, missing contract or copy on another node fails the check.

The graph, Gold and factorial plans include the two comparison inputs.
Rebuild them together. Check all 450 metadata decisions against the
new plan. Compare the graph payload with the reviewed index at readback,
including the four shared positions and all seven ambiguous IDs. Keep
the unmapped Silver values and all admission holds. To replay an earlier
snapshot, use its original source revision, receipts and model.

[builder]: ../../../scripts/layered_hybrid_graphrag.py
[lake]: ../../../scripts/silver_feature_lake.py
