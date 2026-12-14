# V02 — Source feasibility and offline metadata replay

Status: implemented, independently reviewed and accepted on receiving main on
29 November 2026. This archive closes the bounded assessment and replay in
[PR #53](https://github.com/edithatogo/rare-venomics/pull/53).
The [V02 scientific parent](../../tracks/v02-comparative-venomics/index.md)
remains open; no scientific animal dataset or clinical analysis is admitted.

**14 December 2026 availability note:** The two historical artifact links below
and their unauthenticated GitHub artifact-metadata endpoints returned HTTP 404
when checked at 13:47 UTC. Their bytes were not retrieved or reverified. The
original receiving identities, hashes and observed checks remain historical
evidence. Later V02 results and current source states are linked from the
[current track](../../tracks/v02-comparative-venomics/index.md) and
[public-source review](../../../research/qualification/v02-public-source-recheck-2026-12-14.md).

## Completed work and decision

The nine-source availability/linkage assessment and four-response offline replay
establish a public-metadata baseline: six publication records, one Crossref
dissertation record and eight animal BioSample records. These are metadata
counts; independent-animal and participant counts remain unknown. The replay
preserves pooling, source tissue and shared-voucher information.

Continue source and linkage qualification; hold the proposed Irukandji species
or life-stage comparison of human severity. The selected sources do not
establish
adequate independently identified comparator groups with compatible linked
outcomes. V01 retains the single clinical N1 contract and results receipt.

The [assessment](../../tracks/v02-comparative-venomics/feasibility.md),
[original source
register](https://github.com/edithatogo/rare-venomics/blob/e9c5d86ca9fa2862ea6818e02198dc86f776f5e0/research/registries/v02-source-feasibility.json),
[execution
receipt](../../../research/qualification/v02-source-feasibility-2026-11-29.json)
and [offline replay](../../../scripts/venomics_metadata.py) retain the source
corrections, exact request identities, access failures, commands and
limitations.
The assessment supplies N0 inputs; it is not a completed systematic search or a
new clinical result. It does not establish a manuscript claim by itself.

## Source and output identities

Four actual metadata responses totalled 33,681 bytes. Their individual URLs,
timestamps, byte counts and SHA-256 hashes remain in the execution receipt.
Original response bytes are transient outside Git. The retained projection
contains selected metadata; later responses require their own receipt.

1. Artifact: [Metadata
   projection](../../../research/catalogue/v02/2026-11-29/metadata.json)

   Bytes: 6,459

   SHA-256: `6b4b99816322f90523ddcf53356cdeff001b1e76828d02882965e1f5c2db1233`

2. Artifact: [Source register at
   PR #53](https://github.com/edithatogo/rare-venomics/blob/e9c5d86ca9fa2862ea6818e02198dc86f776f5e0/research/registries/v02-source-feasibility.json)

   Bytes: 22,202

   SHA-256: `636f9d9016305b9579edf3ec9bf8887755481d966cae8df558298f4d607edd81`

The source-register identity above describes the accepted PR #53 snapshot.
The [later provenance
correction](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
applies to the [current
register](../../../research/registries/v02-source-feasibility.json).
It does not alter the original response hashes, metadata projection or recorded
implementation checks. The historical structural profile did not verify every
biological interpretation.

The actual CLI and an independent replay reproduced the projection
byte-for-byte.
Eight targeted test methods, Ruff lint/format and strict Pyright passed on
Python 3.15.2. Targeted branch-enabled coverage was 99%; the full hosted
changed-line gate measured 98.6%. These are different coverage measurements.

## Implementation acceptance

1. Evidence: Independent review

   Observed result: Two reviews accepted implementation tree
   `cfd96a85b6a1d8a6f1c5cf8cbc1674696052fa9d`. A separate delta review accepted
   receiving tree `ce6bb27baf8c9c99b75f9fc941c390283051f221`, preserving every
   V02 implementation path and the original 41 milestone objects. Agent reviews
   and GitHub human approvals are distinct.

2. Evidence: Preserved failures

   Observed result: Original plan run `46230793215` and implementation run
   `46237300721` each passed 32/34 checks and failed inherited T01
   formatting/types. Their verified artifacts and limits remain in PR #53. The
   owner resolved the failures in PR #52; repaired main
   `30c89af204c06a2f0b4543fbb5854673eb4e3ddd` passed receiving run
   `46238666091`.

3. Evidence: Qualified candidate

   Observed result: Head `7417db99c28da3d92f4a212c0273727178e62220`; merge
   candidate `6a4bde1ab0d7a0a35282b56001305a4b98c04343`; tree
   `ce6bb27baf8c9c99b75f9fc941c390283051f221`.

4. Evidence: Actual installed hook

   Observed result: [Strict CI
   46238761493](https://github.com/edithatogo/rare-venomics/actions/runs/46238761493)
   created replay commit `a94fefd320d99f42b4be611f24906df1ae31b72a` with the
   exact candidate tree. All 34 strict checks passed in 185.647 seconds; all 132
   harness tests passed. Privacy/secrets, dependency review, inventory, coverage
   publication and Codecov/patch passed.

5. Evidence: Verified PR artifact

   Observed result:
   [15300947941](https://github.com/edithatogo/rare-venomics/actions/runs/46238761493/artifacts/15300947941):
   251,815 bytes; 52 ZIP members; CRC passed; SHA-256
   `61f800ab96b4f2b1d01d4b4b7379abf7e598b8efe9cf1910b0bec4d9da2da8bd`.

6. Evidence: Merge and receiving main

   Observed result: Merge `e9c5d86ca9fa2862ea6818e02198dc86f776f5e0` retained
   the tested tree. [Receiving Strict CI
   46239576487](https://github.com/edithatogo/rare-venomics/actions/runs/46239576487)
   passed all 34 strict checks, privacy, inventory and coverage publication.
   PR-only hook/dependency steps were correctly skipped. Exact-commit Codecov
   processing is complete with `ci_passed: true`.

7. Evidence: Verified receiving artifact

   Observed result:
   [15301881260](https://github.com/edithatogo/rare-venomics/actions/runs/46239576487/artifacts/15301881260):
   249,661 bytes; 50 ZIP members; CRC passed; SHA-256
   `a1658c4c9dc408fb1691e78b1e71be70060cc241eeb8b265a02f8c09d03bab37`. Strict
   receipt completed `2026-11-29T07:57:47.856378+00:00`.

The existing strict command was
`uv run --project tools/hf-release --frozen --python 3.15.2 python
scripts/verify.py --deep`.
The read-only hosted replay invoked the actual installed native hook; API
staging
alone was not acceptance. No owner-device qualification is claimed.

## Remaining work

`V02.source_feasibility` is complete for this bounded assessment and replay.
`V02.animal_evidence` remains pending and `V02.results` remains planned.
Scientific source-use conditions, biological independence, selected-method
qualification, applicable institutional/device evidence, clinical linkage and
N1/N2 retain their own criteria. The conditional Bothrops benchmark remains
subject to its named consumer and source admission.

This archive records the accepted implementation above. The integration PR for
this documentation closeout records its own checks and final receiving revision;
those later results do not require another receipt-only repository edit.
