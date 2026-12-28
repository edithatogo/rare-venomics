# Receiving the reviewed catalogue producer

## Why change the pin

The [previous publisher][past] received 676 observations for 674
source-qualified accessions. Six OmicsDI queries and the DataCite
queries for Fabry and Gaucher failed with `invalid_response`. The other
ten queries completed. A stored snapshot records those outcomes. It
does not establish full provider coverage.

Change only `producer_revision` in the [filter profile][profile].
Keep the [18 requests][collection], source labels, disease terms,
taxonomy, exclusions and transport limits. The six disease terms cover
the existing human methylation subscription. No other stream gains a
new discovery query. Reuse the existing receiver and trusted publisher.

## Evidence for the selected revision

[Searchright PR 868][repair] restored the documented OmicsDI offset
and bounded the DataCite relationship projection. Preserve the
[original failed check][failed] and the [cancelled CI run][cancelled].
The selected [descendant][source] passed [five CI jobs][ci] and the
[focused regression and live qualification][live] on the same commit.
The [evidence record][record] binds nine source files, two upstream
artifacts and the prior receiver. It contains only metadata and digests.

| Check | Observed outcome | Limit |
| --- | --- | --- |
| OmicsDI | Four records across two pages | Diagnostic only |
| CLI control | Three partial sources | One page and one row per source |
| Local replay | Three exclusions, eight identical files | Test profile |
| Crossed inputs | Three rejections | No output written |

The test profile used the upstream control's profile name and producer
revision. Its manifest came from the same verified archive. The receiver
rejected that export against the previous pin and the normal collection
identity. The new pin also rejected the previous 18-request export.
The original immutable snapshot remains tied to its original producer.

In the evidence, `collection_control.pins` records the control inputs.
Use compact ASCII JSON with sorted keys and no final newline. Hash the
control profile and compare it with the pin. Check the manifest against
the matching archive member. Then hash the eight pins in the same JSON
format to reproduce the control snapshot. The `previous_` fields refer
to the earlier production files. Substituting either file changes the
control snapshot. Each `received_files` entry pairs the receiver's output
path with its SHA-256 digest.

DataCite may report more than 128 relationships. Preserve the reported
total, the first 128 entries in source order and the omission marker.
Do not treat a truncated relationship list as independent evidence.
Keep partial responses, failed requests and stable error codes distinct.
A successful control cannot establish that the eight source failures
will disappear.

## Receiving on main

Require the protected fixture handoff, the actual 18-request main run
and a fresh read of all nine published objects at the returned revision.
Check the producer, receiver and profile hashes before comparing the
provider outcomes. Retain the original denominator and show any new
failure, truncation or changed selection. Never infer withdrawal from a
missing observation. If the handoff fails, hold the new snapshot. A
rollback must recheck the earlier profile and its own export. Do not
attach previous bytes to another producer revision.

Discovery supplies candidates only. The rights registry, Bronze
selection, reviewed release manifests and all scientific holds stay
in force. No originals, participant values or access details belong in
this review.

[past]: https://github.com/edithatogo/rare-venomics/actions/runs/52352572859
[profile]: ../../registries/searchright-catalogue-profile.json
[collection]: ../../registries/searchright-collection.json
[repair]: https://github.com/edithatogo/searchright/pull/868
[failed]: https://github.com/edithatogo/searchright/actions/runs/50753378754
[cancelled]: https://github.com/edithatogo/searchright/actions/runs/50753378731
[source]: https://github.com/edithatogo/searchright/commit/49817a792daa3abf2e44ad8933cfb24af8cece93
[ci]: https://github.com/edithatogo/searchright/actions/runs/52239946547
[live]: https://github.com/edithatogo/searchright/actions/runs/52239946629
[record]: producer-review-20261228.json
