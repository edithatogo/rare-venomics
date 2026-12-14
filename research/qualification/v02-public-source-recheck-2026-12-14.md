# V02 source availability and foundation closeout

Recorded on 14 December 2026 (Australia/Brisbane). Repository review base:
`d7aa49126004b4923cb9938175731fd422752b6d`.

The received V02 foundation has a documented result and source trail. This
correction connects those records from the README, records the owner's current
rights determination and makes the remaining source limitations easier to
find. It does not change frozen results or admit another animal comparison.

## Received foundation and provenance

| Bounded increment | Authoritative record | Limit retained |
| --- | --- | --- |
| Initial source feasibility | [Accepted archive][feasibility] | The November metadata assessment did not admit the proposed Irukandji species/life-stage clinical comparison. |
| First independent and linked results | [First-results N2][first-results] | The selected 14-animal description contributes to the same V01-owned 14-pair clinical pilot. |
| Clinical extension | [13 December extension][clinical-extension] | The 52-comparison extension uses those same pairs; no additional pairs are inferred. |
| Separate published Bothrops table | [Aggregate receiving][aggregate-receiving] | The 2018 five-column table retains its aggregation, controls and variance limits. |
| Crotalus source qualification | [Source package][crotalus] | Source-reported animals, assays and runs remain distinct; no processed-value analysis is admitted here. |
| Additional available sources | [Source catalogue][catalogue] | Preserved originals, source-linked objects and unavailable inputs have separate states. |

The five completed V02 milestones retain their bounded meanings in
[Conductor dependencies](../../conductor/dependencies.json). The wider V02
scientific parent remains open. Existing source contracts, release selections,
frozen protocols and scientific outputs are unchanged by this package.

## Current rights and repository delivery

The owner stated, “Complete the open work. I have rights.” A subsequent
instruction requested all available useful data. The
[owner determination][rights] records both statements and the later approval
to submit this documentation package as one PR and merge after the required
checks. No additional licence document was inspected or licence identifier
inferred.

The retained Crotalus and Alatina provider metadata still have null licence
fields. Those observations describe what the providers returned. The owner's
current-use determination is a separate source of authority. The private
source bundle remains private and the existing public release selections are
unchanged.

## Retained source observations

The Alatina, Crotalus, PRIDE, NCBI, AVID and UQ observations below were collected
on 13 December UTC, corresponding to 14 December in Brisbane. Their received
response bytes, original timestamps and successful or failed request receipts
remain in the private bundle identified by the [source inventory][inventory].
Carukia and Morbakka rely on the earlier repository records linked there and
below. This delivery reuses those records; it does not represent them as newly
acquired responses.

| Source | Observed outcome | Remaining limitation |
| --- | --- | --- |
| Alatina Figshare `3471425.v6` | Fifteen listed originals and the versioned metadata response were received; provider lengths and MD5 values matched, with SHA-256 recorded. | Supplied trees, alignments and annotations have not been analysed or validated by this increment. |
| Crotalus Figshare deposits | Current metadata still identify the same three version-1 originals; their exact re-receipt matches the received source contract. | Field meaning, feature/row grain, repeated-cell aggregation and zero/non-detection/missingness definitions need source support for a future measurement contract. |
| PRIDE `PXD043541` | The retained 61-file provider response matches the earlier qualified projection. Thirty search outputs and the separate checksum file were already received. | Thirty instrument RAW files and one database remain source-linked, totalling 16,037,075,105 provider-declared bytes. |
| Three NCBI projects | RunInfo metadata were received for 8, 5 and 27 runs after three ENA file-report HTTP 500 responses. | Raw reads remain unreceived; run counts are not animal counts, and exact raw-file byte totals remain unknown. |
| AVID | DataCite collection metadata, the initiative page and NCBI umbrella metadata were received. The data portal returned HTTP 401. | No exact newly released biological payload was established. A Crossref 404 does not invalidate the independently resolved DataCite DOI. |
| UQ thesis `10.14264/89cc2ac` | Crossref metadata were received; the thesis landing page returned HTTP 403. | Thesis content and its underlying-file inventory remain unreceived. |
| Carukia life-stage study | The existing source record reports underlying data on request. | No public underlying-file location or new access receipt is established. |

The [Morbakka source audit][morbakka] narrows its remaining questions to the
paper's exact reference, an unresolved specimen alias and a collection-date
discrepancy. Those facts are not supplied by rights confirmation or by the
existence of a deposited sequence. Historical search-response coverage that
was not retained also remains unknown. No new sequence or activity analysis
was run to resolve these questions during this documentation increment.

## Public historical artifact availability

At **2026-12-14 13:47 UTC**, ordinary unauthenticated GET requests returned
HTTP 404 for both archived artifact links and their metadata API endpoints:

| Historical artifact | Public link | Metadata endpoint | Outcome |
| --- | --- | --- | --- |
| PR verification `15300947941` | [Artifact][pr-artifact] | [API][pr-artifact-api] | HTTP 404 for each; bytes not retrieved. |
| Receiving verification `15301881260` | [Artifact][main-artifact] | [API][main-artifact-api] | HTTP 404 for each; bytes not retrieved. |

The original archive's recorded receiving commits, artifact lengths, hashes
and successful checks remain historical evidence. This check cannot establish
that artifact bytes are currently available, and it does not replace their
original verification with a new success claim. The current documentation
candidate requires its own native-hook replay, hosted checks and observed
receiving revision through the existing PR route.

## Delivery boundary

The earlier local candidate expired with its temporary workspace. The saved
source bundle was restored and matched its recorded 225,102-byte length and
SHA-256 `dfedff84b597440e98f3c865604f3f7b79a05c93f6e56a99514642abb1328576`.
This candidate reconstructs the documentation from those preserved receipts
and current repository records; it does not claim recovery of the earlier
uncommitted blobs. Review and CI apply to the actual new candidate.

Repository acceptance and receiving evidence belong in this package's PR.
There is no new source-data release, scientific consumer, experiment,
clinical-linkage extension, access change or third-party contact in this
increment. Missing source facts constrain the claims that depend on them;
they do not prevent receiving an accurate catalogue.

[feasibility]: ../../conductor/archive/v02_source_feasibility_20261129/index.md
[first-results]: ../releases/2026-12-11-venomics-first-results/N2.md
[clinical-extension]: ../analyses/venomics-clinical-completion-2026-12-13/bothrops-extension.md
[aggregate-receiving]: scientific-use-2026-12-12/receiving.json
[crotalus]: v02-crotalus-source-2026-12-13/README.md
[catalogue]: v02-data-inclusion-2026-12-14/README.md
[inventory]: v02-data-inclusion-2026-12-14/source-inclusion.json
[rights]: v02-owner-rights-2026-12-14.json
[morbakka]: venomics-evidence-resolution-2026-12-12/morbakka/README.md
[pr-artifact]: https://github.com/edithatogo/rare-venomics/actions/runs/46238761493/artifacts/15300947941
[pr-artifact-api]: https://api.github.com/repos/edithatogo/rare-venomics/actions/artifacts/15300947941
[main-artifact]: https://github.com/edithatogo/rare-venomics/actions/runs/46239576487/artifacts/15301881260
[main-artifact-api]: https://api.github.com/repos/edithatogo/rare-venomics/actions/artifacts/15301881260
