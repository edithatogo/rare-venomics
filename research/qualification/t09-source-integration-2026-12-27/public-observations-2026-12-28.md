# Public source checks on 28 December 2026

The [evidence record](public-observations-2026-12-28.json) retains the
run, attempt, job, artifact and source digests. These are separate from
the approved backup inventory. No publisher, public copy, complete archive
or scientific decision follows from these checks.

## Historical job receipts

The [receiving record][receipt] binds twelve successful jobs to the
[technical contract][technical] for their actual producer revision
`2687a141c0eead1806b767577c95b108ba53b8f0`. This revision has a different
source map from the original [receiving contract][prior]. The reader
continues to require the original contract. Only the exact reviewed
envelope also selects the historical map.

The accepted measurements cover 1,900,055,265 bytes of data files. The
twelve observations of the same 1,330-byte README count as one companion.
The 19 other observations and earlier failed qualification have zero
credit. The original payloads were transient. The receiving check used
the saved metadata and independently verified the job and upload
identities. It did not fetch original files or inspect their contents.

The [independent decision][technical-review] covers the technical
projection only. The existing transition remains inactive. A separate
approval for the exact files, the current source coverage and immutable
publisher readback are still required. Neither this evidence nor the
historical plan changes the live selection.

[receipt]: ../pxd016503-recovery-publication-2026-12-27/byte-receiving.json
[technical]: ../pxd016503-recovery-publication-2026-12-27/technical-contract-2687a141.json
[prior]: ../pxd016503-recovery-publication-2026-12-27/receiving-contract.json
[technical-review]: ../pxd016503-recovery-publication-2026-12-27/independent-receiving-review.json

## Metadata observations

The following checks ran at
`b634372721b1575f41e1a3a69db1b88eac3874cf`. None read an original file
body or granted rights.

- The [MassIVE checks][massive] found eight declarations for PXD057613
  and nineteen for PMC9503785. Seven had HTTPS routes and twenty did
  not have a confirmed route. One file exceeded the release budget.
- The [iProX check][project] received two declarations for PXD080530.
  Three files were displayed. One remains unlocated. The independently
  retrieved public announcement matched both paths over plain HTTP.
  No original link was followed.
- The [HTTPS header check][head] stopped during certificate verification.
  There was no HTTP response status, confirmed byte count or checksum.
  Retain the failed run and the size hold. The plain HTTP declarations
  cannot resolve the HTTPS requirement.

[massive]: https://github.com/edithatogo/rare-venomics/actions/runs/52320039004
[project]: https://github.com/edithatogo/rare-venomics/actions/runs/52320253674
[head]: https://github.com/edithatogo/rare-venomics/actions/runs/52320518739
