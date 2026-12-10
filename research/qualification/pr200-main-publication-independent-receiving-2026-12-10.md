# PR200 main publication — independent receiving, 10 December 2026

**Publication and independent receiving are complete for the four PR200 releases.** The actual publisher inventory contains 29 registered input releases, 204 declared objects and 232 remote verification records. The four new releases transferred 14 unchanged originals totaling 20,842,755,452 bytes. All four generated provenance records bind the accepted source revision, manifest and publisher hashes.

Scientific admission, sample admission, N1 freeze and disease-effect fitting remain false. The published engineering bundle retains 2 passed, 164 held and 0 failed cells; its execution receipt explicitly remains `partial`. Source transfer and publication completion do not complete those held scientific configurations.

## Exact observed workflow and artifact

The [publisher workflow](https://github.com/edithatogo/rare-venomics/actions/runs/48485588281) completed successfully on [main `2774763f569f4fcfb0026cac12739c381834b149`](https://github.com/edithatogo/rare-venomics/commit/2774763f569f4fcfb0026cac12739c381834b149), tree `6a0871bfdda5c2e13ee16a3efbac387ef71e4910`. Its completed status was updated at 06:45:36 UTC (16:45:36 Australia/Brisbane) on 10 December 2026. Receiving remained pinned to this commit after later main changes.

| Evidence | Exact identity |
|---|---|
| Publisher run / hosted-pipeline job | `48485588281` / `148945525405` |
| Strict prerequisite run / gate artifact | `48485588349` / `16373141488` |
| Strict-gate ZIP SHA256 | `7a207866c4cfe5fe05cfb19cca69eb28b3e1aa7399521783c5eb1edcb6afd110` |
| Publisher artifact | `16374208282`, 86,170 bytes, 26 ZIP members |
| Publisher artifact SHA256 | `219a8ea9d74db118e9f181500df43346ac364f12959a7cfbf1d331d2903f90b2` |
| Accepted pipeline configuration SHA256 | `0a68b12d9d835e54d9b6db11dea1fd0326c9054d1b8e4b03f410030d3a0e6a98` |
| Immutable input inventory revision | `b7ca2b84a6340b9285ff817bfac935eb16d864f3` |
| Immutable engineering output revision | `9149ed6574106632fa7c32d881c60a9c757d0ae2` |

The publisher artifact was downloaded independently. Its size and SHA256 match the GitHub API artifact digest, and every ZIP member passed CRC verification. Actual input-publication and inventory receipts both report complete, with all 29 registrations present. All accepted manifest, source, configuration and execution-code bindings were checked against exact GitHub file bytes and Git blob hashes.

## Four newly published releases

| Release | Originals | Original bytes | Declared objects | Inventory remote records | Publication commit |
|---|---:|---:|---:|---:|---|
| 2026-12-10-methylation-matrices-wave7 | 2 | 5,812,694,831 | 4 | 5 | [`59ecb7d786b4f19f1f9f523e0d41ff58c91fea44`](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/59ecb7d786b4f19f1f9f523e0d41ff58c91fea44) |
| 2026-12-10-rare-disease-processed-originals | 7 | 19,494,824 | 8 | 9 | [`59616c296efd62073051929cf0c51afb21341fa6`](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/59616c296efd62073051929cf0c51afb21341fa6) |
| 2026-12-10-rare-disease-array-chromatin-originals | 4 | 1,871,191,717 | 5 | 6 | [`180305399685c9771dc034a34fcce368f3a018ed`](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/180305399685c9771dc034a34fcce368f3a018ed) |
| 2026-12-10-kabuki-neural-chip-original | 1 | 13,139,374,080 | 2 | 3 | [`b7ca2b84a6340b9285ff817bfac935eb16d864f3`](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/b7ca2b84a6340b9285ff817bfac935eb16d864f3) |

These four manifests declare 19 objects: 14 originals and five notices/review objects. Their inventory records total 23 because the inventory adds one generated manifest per release. The 27 complete publication objects additionally include four generated provenance records. Across all 29 releases, the actual inventory count is therefore **204 declared objects and 232 remote verification records**. Provenance is separately validated by the accepted publisher and this receiving.

## Independent public readback

All 14 original files have independently retrieved size and SHA256 identities from actual LFS metadata at the immutable input revision. For seven bounded small originals, complete HTTP byte streams were also hashed: 19,494,824 bytes, with no payload retention or inspection of rows or values. Large originals were not downloaded to this receiving workspace.

All 13 small new-release metadata objects—five declared notice/review objects, four manifests and four provenance records—were read back in full from the immutable revision. Every size and SHA256 matched the accepted manifests and actual publication receipts. Each provenance object list, source revision, publisher hash and manifest hash matched.

The first observation at revision `180305399685c9771dc034a34fcce368f3a018ed` correctly showed only three release prefixes while publication was in progress. That partial observation is retained. Final receiving uses the completed input revision and does not overwrite the earlier observation.

## Verified source-cache cleanup receipts

Each of the four hosted publication receipts records completed cleanup of exactly the newly fetched source files after verified publication. Together they report 14 fetched and 14 removed files, 20,842,755,452 bytes fetched and removed, and zero retained entries. Each count and byte total matches its accepted original-object declarations. The source disk-budget records also retain the before/after measurements and 2 GB reserve.

This is verification of the actual retained cleanup receipts and their consistency. It is not an independent inspection of the hosted runner filesystem after the job ended.

## Existing releases and AIHW

The prior PR194 evidence remains the reference for the unchanged 25 releases, 185 declared objects and 209 inventory remote records. Every retained manifest pin and object/remote-record identity matches the current artifact exactly; unchanged originals were not downloaded again. The referenced independent readback contains 25 fully read small objects totaling 520,003 bytes.

- Prior publisher artifact SHA256: `d9c76b2eed1f8b3ca681031a1c53b2d4e13df5460258c826c7ac11ff4ab6e48e`.
- Prior inventory-member SHA256: `5a90e4bba71cb3fb0b1b29c37bba39e3f5761cebae28592f504c574a45ec6e2e`.
- Prior independent readback SHA256: `d4fb1b6707da41b05df287adb20c5c6f785b1014338fe622631cc38f65705b8b`.

The existing AIHW release `2026-12-10-v01-aihw-animals` is `remote_verified` in the actual current inventory, with 3 declared objects and 4 inventory remote records. Its manifest SHA256 is `8203600f3149cb6f98694e80304c13c2d8776f70e4c6c3f672a312a48a7d7c0d`. It is an already published public aggregate release; this does not admit clinical event records.

## Fresh engineering output

The [fresh engineering bundle](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/9149ed6574106632fa7c32d881c60a9c757d0ae2) has analysis ID `4a5f85f9194e4395d632480c752a45684dd7f2353e1f6102c2cad8cec8ce807f`. All 20 objects, totaling 457,278 bytes, were independently downloaded from the exact output revision. Their bytes match both the publisher receipt and the 20 corresponding artifact members. The output manifest explicitly lists 19 members and is the twentieth object itself.

The accepted configuration, three execution-code hashes, Conductor dependency hash, input-receipt hash, run hash and central validation result all match. Central validation passed. The result contains all 166 registered cells: **2 passed, 164 held, 0 failed**. The two passing consumers are the existing synthetic technical receiving and catalogue audit. Publication is complete while the engineering execution receipt preserves `execution_status=partial`.

## Historical repository alias and retained checker attempt

The accepted publisher and manifests retain the historical source repository URL `https://github.com/edithatogo/rare-omics-atlas`. The first final checker expected the canonical `rare-venomics` name and stopped on that assertion. Its source and failed receipt are preserved. GitHub API redirects identify the same repository ID, `1467227964`; the exact canonical commit and tree match, and an ordinary public HEAD request to the historical commit URL resolves successfully to the canonical repository.

The subsequent receiver uses this exact accepted provenance contract and binds the alias-resolution evidence. It reused the prior immutable input readbacks only after checking their retained byte identities, then completed the output readback. Published source bytes, manifests, workflow and remote references were not changed.

## Scope

This is an actual independent technical receiving record from one agent context. It does not claim a new full download of large originals, a new source-specific rights determination, cohort admission, N1 acceptance or fitted disease effects. No raw cohort rows, values, donor links or credentials are included in this public projection.
