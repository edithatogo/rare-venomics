# Independent receiving and assurance-plan review

**Decision: accepted within the recorded scope.** PR 218's receiving receipt
matches the actual main Strict and publication artifacts. The existing assurance
plan can safely acknowledge its previously published immutable snapshot using
the existing `reuse` path, subject to implementation and the normal current
gates.

The reviewer is separate from the receiving-record author. This review made no
repository changes and ran no scientific analysis. Exact reviewed record hashes,
artifact hashes and individual bounded immutable readbacks are in [the review
JSON](receiving-independent.json). The two reviewed records are
[prior-package-receiving.json](../prior-package-receiving.json) and
[release-inventory-diagnosis.json](../release-inventory-diagnosis.json).

## Receiving evidence

The complete clean checkout at `8a157bacaa2b7a7f04728c8a6f11e9524f45c644` has
tree `122e880af71f6e1bbc57545737994534d40bc9c0`. An independent reconstruction
over 1,495 regular files and symlinks reproduced source fingerprint
`a990388188526d65630413485c09985844339051fc170f2fecdffdec3eed05c3`. It used the
documented componentwise Path ordering, file-kind markers and NUL separators.
GitHub readback also confirmed PR 218's merged head and both successful main
workflow runs.

The Strict artifact's ZIP CRC, receipt hash, revision and source fingerprint
match; all 44 checks passed and its dirty-path list is empty. The publication
artifact's ZIP CRC and receipt hash match and its registry has 38 releases. The
scope here is the following three selected releases.

Release IDs below have the prefix `2026-12-11-`. Generated objects are the
manifest and provenance. Download and LFS columns count SHA-256 checks from byte
downloads and LFS metadata respectively.

| Release | Payloads | Generated | Rows | Download | LFS |
| --- | ---: | ---: | ---: | ---: | ---: |
| venomics-curation | 164 | 2 | 166 | 103 | 63 |
| t06-early-vit-originals | 32 | 2 | 34 | 32 | 2 |
| venomics-vit-results | 38 | 2 | 40 | 37 | 3 |
| Total | 234 | 6 | 240 | 172 | 68 |

Every selected receiving-record row equals its original publication-artifact
row, including the path, size, hashes, method and status. All manifest payloads
are covered and each release has unique paths. The later original inventory
reports all three as `remote_verified` at the final immutable commit.

Two apparent counterexamples were checked against the actual publisher code. The
publication receipt's nonempty `missing_paths` lists pre-upload additions,
rather than objects missing after final verification. The later inventory
returns one fewer row per release because `existing_provenance` verifies the
provenance separately from the returned payload-plus-manifest inventory. Neither
observation is evidence of an incomplete release.

The reviewer additionally downloaded all six selected immutable
manifest/provenance objects and matched their recorded bytes. This is a bounded
independent readback. It is **not** a claim that all 240 payloads were
downloaded again. The complete inventory evidence retains the original
publisher's distinct byte-download and LFS-metadata methods.

## Assurance diagnosis and proposed repair

The old assurance manifest expects root `README.md` SHA-256
`289f3c6272a3527f2cfc044233139aacf214e8da86b4b110ae61278020d467c2`, with guarded
replacement preimage
`c88f3a977feaf8eb6f05ad35d1081ab6bc13babe7388a1a646af4713e9c50a08`. The actual
historical failed-run parent, `46721f972503d093d174da967cc95d25ffb62f53`,
contains a 12,878-byte README with SHA-256
`b9ddadbeb99e2714c8c18ab24e40928de554dc943b74afd88ea7780a6b44aad7`. Independent
immutable readback therefore supports the stale guarded-root-document
explanation.

One evidence-label repair was requested and completed before acceptance. The
original failure artifact records `ReleaseError` at that historical parent,
without a detailed reason. The detailed preimage-mismatch message belongs to the
current read-only reproduction at `069b24a99220bd1872966ddcf7cdfab4ccf4be4f`.
The corrected diagnosis now preserves both events separately.

At immutable revision `2d950e9df47000e35efdaa61681150156bc25805`, the reviewer
freshly downloaded the four original assurance payloads, manifest and
provenance. Every expected payload and manifest size/hash matches. Original
provenance retains its real source revision
`555af36ee85daabaa2c5e3d2e6cfd4b5ade30523`; it is not relabeled as new work.

Reading `read_plan`, `publish_input`, `inspect_input`, `existing_provenance` and
`verify_remote` supports the narrow repair: use the already implemented `reuse`
mode pinned to that exact immutable revision, keeping the original manifest
unchanged. That branch checks the existing objects and provenance before any
upload or replacement path. It does not replace the latest Hub README or weaken
its preimage guard.

The strongest alternative was that the historical release had never completed,
so reuse would merely conceal an incomplete publication. Exact immutable payload
and provenance readback contradicts that alternative for this manifest. The old
failed workflow remains failed; reuse identifies a verified historical snapshot
and still needs the current implementation and receiving gates.

## Limits retained

This review accepts the consistency of the cited receiving evidence and the
proposed bounded repair. It supplies no new biological effects, clinical
admission, owner-device acceptance, privacy approval, source-rights expansion,
current candidate Strict success or receiving-main success. The historical
assurance and Markdown advisory failures remain recorded. Legacy repository URLs
in original provenance remain unchanged.

The reviewer independently received twelve bounded manifest/provenance/assurance
objects plus the historical failed-parent README. The current-main README
observation in the diagnosis is author evidence. The full prior payload
inventory was checked against original CI artifacts, with its verification
methods preserved.
