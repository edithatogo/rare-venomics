# SRS-02b — optional math and exchange dependency qualification

## Rechecking the diagnostic on 31 December 2026

The 9 December qualification below used a single `lib.rs` blob.
Retain that identifier for the original experiment. Both jobs in the
[exchange workflow][current-workflow] now check the entire `meth-types`
tree at `c4aa807953d2a932a1e59b83e30e2d02ba0043c0`. They extract its five
tracked files from the checkout into fresh working directories. Review
a source or test change before refreshing that pin. The buffer job also
checks the workspace manifest from which the crate inherits its settings.

Each job creates its own artifact directory before recording evidence.
If that directory already exists, the job fails and skips the upload.
A later failure, including an audit rejection, still preserves the logs
from the current job. The build directories must also be new.

The first 14 full attempts reached the dependency check. The buffer
job passed on runs 2 through 14. Both jobs in each of 21 later attempts
had a stale source pin. Four cancellations supplied no checkout logs.
The [last of those failures][last-exchange] occurred on 27 December.
No full attempt passed.

Only the small diagnostic uses [the reviewed diagnostic lock][buffer-lock].
It includes the two local crates and 15 registry entries. For an update,
generate the lock from the isolated buffer manifest with Cargo 1.95.0.
Review the dependency tree, registry checksums, licences and advisories.
Repeat both tests and Clippy with the lock before updating its workflow
digest. Keep the diagnostics out of the production workspace.

On 31 December the local buffer check passed with Arrow buffer 57.3.3.
The separate full candidate resolved 134 packages. Its audit still
rejected chrono 0.4.46 and paste 1.0.15 before tests. Keep that failure
until the full dependency set passes the audit. The local checks used
installed tools and a fixed advisory snapshot. They give no hosted,
production, scientific or publication approval.

[current-workflow]: ../../../.github/workflows/sesame-rs-exchange-qualification.yml
[last-exchange]: https://github.com/edithatogo/rare-venomics/actions/runs/52178050272
[buffer-lock]: buffer.lock

## Original 9 December qualification

9 December 2026. [Workspace contract](../../contracts/sesame-rs-workspace.md),
[medallion](../../medallion-layout.md) and [system
architecture](../../methylation-system-architecture.md). Owner-directed faer and
Arrow/Parquet adapter candidate. #175 actual receiving Strict 48223254778 ZIP
16246648982 independently verified 279280 bytes, SHA256
c87362ce487c923dd7f42c6b0a58db1638d0c0b630c391a8553ae64289d7b09d, 62 unique
CRC-valid members, clean main 01986c69b4f44104b74bdb4195fc332ff6cd5b6a, 44/44
checks, 330 harness/90 publisher tests and six native tests each debug/release,
60/60 new crate covered lines. Source digest
d37b36a81c3fc2670cf007892ad404f24d8bb0b5977239f17fa59f1fd53da8fc matches
premerge; all four exact-head provider checks successful.

This is a temporary overlay onto the existing meth-types workspace for actual
dependency resolution and qualification, not a second production workspace or
reader. #176 and #177 own reader/RunInfo/defensive/gzip/address pairing and
their production paths. No competing meth-io parser or change to either branch,
T07 plan, or existing mandatory lock. The candidate meth-io module contains only
optional Arrow exchange. After actual lock/feature/tests/advisory and review
evidence, receive the exact compatible adapter into the then-current production
workspace, reconciling the reader owner's lock rather than replacing it. No
direct GPL link or new solver.

## Exact direct candidate versions and registry identities

1. Dependency: faer

   Exact version: 0.23.2

   Official registry checksum:
   3cb922206162d9405f9fc059052b3f997bdc92745da7bfd620645f5092df20d1

2. Dependency: arrow-array

   Exact version: 57.3.3

   Official registry checksum:
   045909b258aa883996a25ed4f82aeddb7612b17af4273c623b53497facee1640

3. Dependency: arrow-buffer

   Exact version: 57.3.3

   Official registry checksum:
   72be03105a6ee460ecaad494c2c843a79bef2178d22c284f32e187b9cd84949d

4. Dependency: arrow-schema

   Exact version: 57.3.3

   Official registry checksum:
   1a1c956458f2c82e89aefc0213e76e41ef75bad8dffa21928e5601e80c9bf139

5. Dependency: arrow-ipc

   Exact version: 57.3.3

   Official registry checksum:
   6327db8c20ccb2786d23744fbf1cb7c520b7b00085380ff573e01272a9cc5dd6

6. Dependency: parquet

   Exact version: 57.3.3

   Official registry checksum:
   a0e2e41167a6280b89c982901f276394e8fd17158cc913b7784401a129e16a5c

7. Dependency: bytes

   Exact version: 1.12.2

   Official registry checksum:
   776dfebd015e2d8732c684a2c71003674ccb49457b539b9e82151ba38e96dd7c

Official crates.io-index records verified non-yanked, MSRV within 1.95.0; exact
index blobs respectively bfe1bd81a245e93f3d4aebcb8cb8a6d109710af6,
e81d91d658d2d61636e11f15be8a5d1f798c4126,
c85069800d9f9147a7117ccb5162d920c544bf0e,
0928968d2d7cfab1dab5530df8adf9d8d5dd748d,
a2c226f2d9d4a7b157c332c873627fca90c7f302,
bfaf744501ad39759b41ca377c7695cc80409664,
197b9ad1a9dc4532bff2791c3da6e44c44f41350. Non-yanked direct pins are not
transitive closure, licence, build or advisory acceptance. Use no default
features, faer std/linalg only, Parquet arrow/snap/lz4 only. bytes is used by
the in-memory Parquet test reader. Inspect actual normal/build dependency
closure and linked native libraries. No GPU/Python/native BLAS/zlib/zstd route.
Zarr remains deferred.

## Actual qualification required

Local Rust and registry resolution unavailable. Test source blobs authored
before adapter implementation; no actual local native RED/GREEN claimed. Reuse
pinned existing bootstrap and a scratch copy of the received named matrix type,
assert exact source blob 83626324f2498b308a127aa72e766b05e190d17d. Generate
actual lock using Cargo 1.95.0, preserve generated lock and formatted candidate
files, then run every build/test with --locked, including default, faer-view,
arrow, parquet and combined routes. Record real feature trees, metadata,
advisory audit, Clippy, release tests and coverage. The existing mandatory
Strict workspace and its coverage remain unchanged until actual reviewed
adoption; this diagnostic is a separate specialized check, not a substitute. If
any dependency/compile/test/audit fails, retain and fix the concrete failure,
not the gate. Before subsequent production adoption, independently validate the
generated exact lock, source/feature/dependency/advisory/licence closure, actual
installed hook and production coverage and receiving. No new external dependency
installed into main by this PR.

Known answers: faer pointer equality, column-major element order, signed zero
and NaN bits; Arrow owned Vec transfer and borrowed pointer equality; reject
wrong shape and direct projection of nulls rather than invent values. IPC and
compressed Parquet small invented four-row engineering fixture retains ordered
feature IDs, schema assay identity, null vs valid NaN, exact integer >2^53 and
separate status values. This is not a universal assay schema, production
multi-assay store, claimed zero-copy file decoding, numerical fit or scientific
evidence. The full immutable medallion axes/status/metadata, eligible real-array
comparison, CPU QCDPB, weighted inference and uncertainty remain separate. No
patient-level data, publication, accelerator, paid allocation or activation.

## Actual first attempt — full dependency gate rejected

Run 48225011120 resolved an actual 133-package lock, preserved in artifact
16246009799 (18291 B, SHA256
9f1c8beeaacd0c1074c6e85105d6a612af6e270b73eb8db3eef27a5d7ded5dc9, 18 unique
CRC-valid members). The audit rejected two unmaintained dependencies: chrono
0.4.45 (RUSTSEC-2026-0543, via Arrow/Parquet) and paste 1.0.15
(RUSTSEC-2024-0436, via gemm and Parquet). No full native candidate tests
executed because the advisory gate runs first. See [machine
receipt](rejected-dependency-resolution.json). Latest inspected registry
candidates faer 0.24.4 still depends on gemm 0.19 with paste; Arrow/Parquet
60.2.0 still require chrono. No speculative upgrade or advisory exemption. Keep
full gate failing until a compatible maintained dependency solution is reviewed.
Add independent buffer-only diagnostic with exact arrow-buffer 57.3.3, whose
direct normal dependencies do not contain either rejected package; actual
transitive resolution/audit and pointer/count/validity tests required. It does
not qualify Arrow arrays, IPC, Parquet, faer or any scientific method. No
competing production member changes.
