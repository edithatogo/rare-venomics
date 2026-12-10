# PR192 / Wave6 — actual protected-main receiving

10 December 2026, Australia/Brisbane. Receiving context: `/root/capability_audit`.

**Wave6 acquisition, publication and immutable receiving passed at main `be722d5e4e6ead79a0169af1bccd9f1f9e9de180`, tree `3315f6b9090cdb4e8e59c7f3d053dd7ea8a01569`.** The source-preservation gate for the next separately qualified increment is satisfied. Scientific admission remains open.

## Actual execution and artifact receiving

[Main Strict 48476135629](https://github.com/edithatogo/rare-venomics/actions/runs/48476135629) passed all 44 full checks from a clean checkout: 387 harness tests and 103 publisher tests. The verifier content digest `f238756021541c95e814295e0123a853dcf8f6740148b2ee7d479c9337f3d488` was independently reproduced from 855 committed file blobs totaling 12,167,587 bytes. Its file predicate correctly excludes the one gitlink. No code tests were rerun by this receiver.

[Publisher 48476135659](https://github.com/edithatogo/rare-venomics/actions/runs/48476135659) completed successfully after its exact-main Strict gate. All three artifacts were actually downloaded; byte lengths and SHA-256 values match provider metadata, ZIP CRC checks passed, and members are unique.

| Artifact | Bytes | SHA-256 | ZIP members |
|---|---:|---|---:|
| Strict 16367994933 |291,543|`0e4657a0016e317234772e7ca9fc4aaebf98a3ceb8cddd811e3bc4657598212a`|62|
| Exact-Strict gate 16368495906 |375|`161c126cfb77ef329c71646d2cd5252fd9fc071a01dc33429dedec68293f7f23`|1|
| Pipeline 16369118251 |80,958|`f6d77fe8b2694188bcdafb041faa0eb0d3fdb7d048a852013cfd1d26b00aa917`|26|

## Wave6 immutable publication and measured resources

The release is published at [immutable Hub commit 53d72b8aff5ebf4cb7a3e1b278d4120f304e56a8](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/53d72b8aff5ebf4cb7a3e1b278d4120f304e56a8). The canonical manifest is 1,830 bytes with SHA-256 `266c1b9cee479f4010768e55cafdbe7a81225ed282afde3ad279b9d67c1398ec`. Provenance is 1,549 bytes, SHA-256 `66f75aacb47b2978ea1425e2769f175891163977d57fa0857e0a5b79ad1a3e02`.

All four small release objects—manifest, NOTICE, unchanged source review and provenance—were independently downloaded at that immutable revision and matched exactly. Separate immutable Hub path-info confirms the original archive’s 5,923,256,320-byte size and LFS SHA-256 `e3a273769ff0addc39c36e188ea1f5a2a3ac81c11cf7f81981baa737ef1059f8`. This receiver did not download the large archive again.

| Actual cache-volume measurement | Bytes |
|---|---:|
| Pending source before transfer |5,923,256,320|
| Existing operational reserve |2,000,000,000|
| Required minimum free space |7,923,256,320|
| Measured free before transfer |93,942,947,840|
| Measured free after immutable publication |87,992,115,200|

These are observed pretransfer/postpublication measurements. They do not measure peak SDK/cache usage.

## Complete registered-input receiving

The exact 24-input plan has SHA-256 `b27a37f600204246c705a7dfaab6892944dd698760bb3bcadf1f0c3a938c04bd`. Every manifest hash, consumer binding and 182 declared object pins matches committed main. All 111 Git-held payloads—71 retained artifacts and 40 metadata objects—were independently rehashed.

The publication receipt records 19 already-published releases, four verified immutable reuses and one newly published release. Inventory records all 24 as remotely verified. All 205 remote-object verification records match their source bindings: 155 downloaded SHA-256 checks and 50 LFS SHA-256 checks; none relies on legacy Git-blob-SHA1 acceptance. These publisher records were inspected, not replaced by a claim that this receiver independently downloaded every original.

## Engineering output and scientific limits

Fresh fixed-adapter execution published [Hub commit 8d5d6a7803b3ab9be3a60e0b07c6de3bfacde200](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/8d5d6a7803b3ab9be3a60e0b07c6de3bfacde200), analysis `7128966836a762b4308ca7f14c0013c1a4044ed70108b328574a888530bbf6f0`. Its output manifest SHA-256 is `9a70133061fa3d4ffff3a20aa2a76117d2a97ebcaea2d938d73e736a18aac9eb`; all 20 output objects, including the manifest, were independently downloaded and matched. Together with the four Wave6 small files, receiving covered 24 files/474,613 bytes.

The actual result is **2 passed reference/engineering cells, 164 held scientific cells and 0 failures** across 166 registered cells. The execution receipt is `partial`; the only passes are `CatalogueAudit` and `T07Receiving`. The immutable interpretation was prepared before publication and retains `publication: not_published`; the later publisher receipt establishes `published_verified`. Publication completion does not mean all 166 analyses were scientifically completed.

No patient/cohort admission, disease-effect fit or N1 freeze occurred. Later PR194/PR193 changes retain their own exact-current-base gates; this receipt neither publishes AIHW nor activates Wave7. Earlier receiving corrections and the initial unavailable active-job log are retained in the paired JSON without changing the observed final outcome.
