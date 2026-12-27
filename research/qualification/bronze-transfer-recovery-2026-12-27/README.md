# Resuming reviewed Bronze inputs

The [automatic publisher][push] on the revision that received [PR 520][pr]
held the registered transfer. The job verified 51 of 67 releases and 839 of
1,079 declared entries. The 16 new preservation releases account for all
240 missing entries. Replaying the [reconciler][reconcile] on that exact
checkout reproduced the hosted receipt byte for byte.

## What happened

The runner made 19 file selections. Three downloads passed local verification
and put 932,616,041 bytes in the runner cache. None qualified for cleanup or
archive credit. All 16 releases stopped on a source error before a commit.
Available disk exceeded the required reserve. Three earlier connection
refusals were retried. The terminal errors lack the details needed to
diagnose each one. Direct checks separately reproduced short responses and
HTTP 503s. These observations cannot distinguish the final cause in the
hosted job.

Two later commits published experiment output and search metadata. At
[that later revision][later], none of the 224 proposed original paths or
16 notices was present. The [registered plan][plan] and the [source
decisions][selection] remain fixed. The 224 originals have 218 distinct
SHA-256 values. Preserve every approved provider path.

## Recovery boundary

The [delivery contract][delivery] describes the two-reader limit and serial
release publication. The existing [study reader][study] accepts the exact
remaining bytes from the same address or a complete restart. A fresh runner
cannot resume a previous runner's temporary file. A transfer must still match
the approved whole-file size and SHA-256. Successful readback of the whole
release at an immutable Hub revision precedes cleanup.

The publisher replaces its failed progress snapshot after every release.
The final receipt can be complete only after the whole command finishes.
A forced stop can lose the current release's in-memory counts. A runner loss
or a job timeout can still prevent the upload of saved evidence. The next
eligible invocation checks the Hub again, including any release committed
while a receipt was being written.

## Verification

The [qualification record][evidence] keeps the failed hosted observation
separate from the direct source reads. Four distinct previously failing files
matched all 801,164,074 approved bytes. Two were read with the intermediate
candidate and two with the final transfer code. A separate study-reader
check repeated the first file. No source bytes were kept or uploaded by
these tests. This sample does not predict how long a fresh hosted run needs.

All 255 targeted tests passed. Synthetic fixtures covered every prefix of
both 67-release receipts, including a failed status with all rows present.
All 136 combinations stayed held. Twelve child-process interruptions while
writing the next receipt preserved the previous snapshot. Tests also cover
the initial write, retry exhaustion, a full restart, wrong offsets, changed
destinations, existing caches, mixed pairs and incorrect digests.

The [independent reviews][review] cover code and supplied metadata.
Publication requires a separate observation on protected main. No participant
values, new source, disclosure permission, scientific admission or complete
backup claim is added here.

[push]: https://github.com/edithatogo/rare-venomics/actions/runs/52141100796
[pr]: https://github.com/edithatogo/rare-venomics/pull/520
[reconcile]: ../../../scripts/bronze_reconcile.py
[later]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/8385b2fcf88485cd3aea781f2ff53b08ac6686d1
[plan]: ../../experiments/pipeline.json
[selection]: ../metabolights-raw-publication-2026-12-27/README.md
[delivery]: ../../experiments/source-delivery.md
[study]: ../../../scripts/bronze_study_check.py
[evidence]: qualification.json
[review]: review.json
