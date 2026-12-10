# Source receiving and processed originals — 10 December 2026

## Scope and ownership

This is one source-delivery package under the existing T01/T08/T09 and V01
owners. It follows the [existing delivery contract](../experiments/source-delivery.md)
and relates to [issue 15](https://github.com/edithatogo/rare-venomics/issues/15)
and [issue 30](https://github.com/edithatogo/rare-venomics/issues/30).
Its implementation base is `d81738b53612efffede4566839b55a6835507f39`, on
`source-delivery/v01-methylation-20261210`. One integration owner receives
the separately scoped implementation, source qualification and independent
reviews. Active work-package, numerical and scientific owners remain separate.
The [combined independent review](source-receiving-additive-review-2026-12-10.md)
records exact receiver/source findings, matrix-rights challenges and the
retained original and amended test evidence.

A fresh ownership check found that [PR202](https://github.com/edithatogo/rare-venomics/pull/202)
had expanded to the shared dependency graph, T01 plan and four V01 documents.
The six corresponding proposals from this package were retained privately and
restored to the implementation base before delivery. Their current-plan
reconciliation stays with that active owner. This package retains the new
receiver, source contract, actual receipts, experiment-plan hold explanation
and source-ledger reconciliation. The earlier independent review records its
proposal cutoff; it is not a claim that those six proposals were merged here.

The first consumer is V01.02 structural source receiving. The other component
preserves exact source originals through the existing trusted publisher.
No new dependency, workflow, model, scientific adapter or repository is added.
Reuse decisions follow the [cross-stream capability crosswalk](../../conductor/capability-crosswalk.md):
reuse the existing exact-file verifier and publisher; add only the bounded
two-snapshot receiving contract. V02 requires no new implementation here.

## Actual V01 receiving

The [snapshot contract](../contracts/v01-eatlas-source-snapshots-v1.json)
distinguishes the original expanded 2018 CSV from the historical layer's
current WFS projection. It pins exact bytes, codecs, original ordered headers,
row/type counts and the source-key comparison. The expected contract SHA-256
is supplied independently:

```text
803838a8f8e37d12ae379baf7c5b0f0d535f0acdfae247a72d012c0a4630306c
```

The [actual private receiving result](v01-source-receiver-2026-12-10.json)
passed on Python 3.15.2 in 0.136369603 seconds with empty stderr. It received
1,081 expanded-source rows and 265 historical-projection rows, with all
265 historical source keys contained in the expanded snapshot and 816
additional expanded keys. The output contains source metadata and counts,
not source identifiers, cell values or narratives. The exact private command
and runtime record are retained with the evidence package.

The expanded CSV's cp1252 codec is an observed lossless round trip, not a
provider CSV declaration. The historical projection preserves its UTF-8
declaration and truncated field names. The missing original 2017 workbook
remains an artifact-specific gap; it does not block receiving these two
snapshots. Source keys do not establish independent people or clinical events.

The [independent fixture replay](v01-source-receiving-fixture-amendment-2026-12-10/execution.json)
records exact candidate hashes and twelve additional invented-byte checks,
separate from the author's seventeen tests. Wrong contract identity, source
kind, field interpretation, structural shape or source-key containment fails
without emitting source values. All scientific-admission flags remain false.
The original review and executed fixture are retained privately without
rewriting their bytes. The public amended fixture uses an explicit invented
record-identifier marker; the same twelve checks passed again after that
marker triggered a generic-key finding in the unchanged secret scanner.

## Fourteen additional source originals

The [source qualification](methylation-processed-originals-2026-12-10.json)
records fourteen complete HTTP 200 responses: 3,404,959,220 compressed bytes
and 8,169,172,436 expanded bytes checked. Every complete gzip CRC passed;
no payload retry or failed payload transfer occurred. Qualification streamed
the bytes without retaining payloads or interpreting matrix values.

Thirteen matrices come from ten existing core accessions. The additional
GSE86832 WGBS table is a technical source linked to the existing array
comparison. It is not an additional rare-disease cohort. The canonical
29-accession list, existing raw releases and all prior input registrations
remain intact. Source-specific rights, attribution and exclusions are in the
[notice](../releases/2026-12-10-methylation-processed-originals/NOTICE.md).

The [new manifest](../releases/2026-12-10-methylation-processed-originals/manifest.json)
contains fourteen originals, the notice and aggregate qualification metadata.
Generated manifest and provenance objects bring the intended immutable release
inventory to eighteen. Registration 30 uses `consumer_stages: []`. Actual
publication and independent immutable receiving are required after protected
integration; their results must not be inferred from source qualification.

## Verification and retained limits

The clean implementation base passed all 44 strict checks. Earlier local
attempts exposed a missing Rust command path and stale paths in relocated
compiled test binaries. Those failed receipts remain retained; package cache
rebuilds resolved the environment before code changes.

The first full candidate run passed 43 of 44 checks; its sole failure was
the invented marker in the retained review fixture. Original script, review
and failed run are retained. The amended fixture passed the same independent
checks and the unchanged secret scanner. Final complete-tree verification
remains a separate integration gate; the earlier run is not relabelled passed.

The publisher adds exactly fourteen approved URL literals. An independent
OpenGrep review ran the existing default recipe and its positive/safe controls.
It reviewed the two format-required Git-object identity findings against the
changed source and unchanged whole-object SHA-256/size checks. The exact review
is [recorded with the previous publisher work](https://github.com/edithatogo/rare-venomics/pull/200#issuecomment-7579336293).
Normal current-base strict, privacy, dependency, coverage, assurance and
installed native-hook replay gates remain required for final integration.

The [previous source-package receiving summary](source-delivery-pr200-received-2026-12-10.json)
preserves its actual publication and scientific holds, including its historical
assurance failure. Current source descriptions supersede stale access wording;
original receipts and failed attempts are not rewritten. No clinical QC,
biological independence, numerical production acceptance, N1 freeze or disease
effect estimate follows from this source-preservation package.
