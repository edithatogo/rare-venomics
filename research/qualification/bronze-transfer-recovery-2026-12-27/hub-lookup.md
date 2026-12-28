# Public Hub revision lookup before Bronze intake

## What happened on main

In [run 52177450807][run], the assurance job validated the six local
objects on the reviewed December 11 metadata plan. Its initial public
Hub lookup returned HTTP 429 before it processed a release. The failed
receipt retains zero releases. The integrator requested a second attempt
of the failed job after one rate limit window. That attempt used the
same main revision and plan. It verified the five remote objects at the
fixed revision, including the four registered objects. The two counts
refer to different inventories.

The [record](hub-lookup.json) binds the job and artifact IDs, digests,
source, plan and outcome for both attempts. Both original archives
matched their upload logs, provider sizes and SHA-256 values. They
passed ZIP integrity checks. Their metadata receipts were inspected
separately despite sharing an artifact name. The assurance job has
read-only access. It performed no publication.

## Recovery in the existing reader

Only the initial unpinned batch lookup can wait. A 429 permits one
further call on the same unauthenticated client. Each request sets a
30-second client timeout. For a reset on an exhausted quota or numeric
Retry-After, take the longer applicable delay. Without a hint, use one
300-second window. Add a second for rounding. Reject ambiguous, malformed
or excessive waits and propagate a second failure. A pinned revision
continues to skip both calls. This introduces no retry around an individual
release, an integrity check or a write.

Before waiting, replace the failed receipt atomically with the HTTP
status and planned wait. No response text, headers or URLs are retained.
The final receipt keeps that record. A recovered inventory and its
planning copy must agree exactly, including numeric types, and retain
the whole file digest. Legacy inventories need no extra field.

## Verification and limits

The pre-change lookup failed eight assertions across four new tests.
R04 and R06 found that the first repair broke the downstream planning
reader. R06 also identified ambiguous wait hints and the missing
explicit request timeout. The planning failure and three malformed
headers were reproduced before repair. The updated tests verify both
inventory copies, legacy reads, interruption during a wait, exhaustion,
invalid revision, single publication and no retry after release work
begins.

The integrator ran the offline tests with the locked Python environment.
All 85 transport tests and 72 planning tests passed. Coverage included
all 24 executable lines and 12 branch exits in the new lookup.
Both reviewers cleared the four Python files on static reinspection.
Both changed runtime file digests were renewed in the 15-file source
inventory, retaining its three findings. The original two hosted attempts
predate this repair. They do not demonstrate automatic recovery, transfer
of another dataset or any scientific admission.

[run]: https://github.com/edithatogo/rare-venomics/actions/runs/52177450807
