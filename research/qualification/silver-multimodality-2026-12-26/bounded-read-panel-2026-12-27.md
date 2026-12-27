# Independent review of public Silver readback

Three read-only reviewers accepted the corrected engineering scope for
hosted verification. The [review record][panel] identifies the initial
18 files, the two-file intake correction and the final 17 sources. The
panel record and package handoff are separate. An independent
administrative review caught a label error in this report. Each
eight-byte trailer records a footer length. The corrected record
distinguishes the two sizes. The final [layout guide][layout] carries
the current counts and compatibility instructions. This change leaves
the dated Gold guide as received.

## What the reader verifies

**Ranges.** A server can return a whole small file under HTTP 206. The
reader requires an exact trailer and footer after each count. With four
invented files, the logged lengths matched the test server's bodies. The
reader reviewer rejected 256 malformed traces. The reported total covers
the logged response lengths. Redirects and unlogged retries may add traffic.

**Scope and exclusions.** The catalogue reviewer changed byte totals while
keeping both digests intact. The receiver now recomputes all three totals
and checks the entire review. It also rejects a newly pinned publication
with contradictory exclusion counts or an incomplete object inventory.

**Intake recheck.** The integrator deliberately changed the receipt and
its trusted digest together. Twelve of 13 invalid cases initially passed.
The corrected reader requires integer counts, seven different paths and
a completed gate with scientific admission explicitly false. Both affected
reviewers confirmed rejection of invalid inputs. The valid receipt stayed
unchanged. All 150 focused tests passed on the corrected reader.

## What can be reused

**Key and cache.** Two reviewers independently found that editing the review
alone left the metadata key unchanged. The key now covers the review and
the shared reader code. Changing each tested file in isolation invalidated
the key. Rehashing a manifest with a different graph revision or snapshot
ID also failed the reconstructed cache check.

**Compatibility and history.** Older tables lack the new integer field.
Read mixed releases by column name and keep absent byte counts unknown.
The 26 December record retains its original four releases. The current
[reader requirements][reader] cover five releases and seven manifests.

## What remains held

**Hosted readback.** The tests verified the local implementation. A live
claim requires the hosted receipt and independent comparison to its graph.
New publication and warm reuse each require their own evidence. No mapping,
analysis or scientific approval follows from this review.

[panel]: bounded-read-panel-2026-12-27.json
[reader]: README.md#how-to-verify-a-run
[layout]: ../../medallion-layout.md#gold-catalogue-and-current-publication-boundary
