# Bronze contact-review receiving receipt

This receipt records the hosted `contact-review` run [51981918396][run] on
protected `main` at revision `d566ee6423b7634897b23cbae07444288db9d25e`. The
workflow ran `Reusable Discovery Intake` with selector `contact-review` via
`workflow_dispatch` on 26 December 2026. Structured counts and digests sit in
[contact-review-receiving-2026-12-26.json][receipt].

## Observed totals

All 20 `study-check-*` slots (`r34`-`r43` and `r149`-`r158`) completed with
`status: verified`, `independent_hash_match: true`, `document_review: true`,
`disclosure_approved: false`, `publication: false`, `raw_retained: false` and
`scientific_admission: false`. Run [51981918396][run] completed 27 jobs
(21 succeeded, 6 skipped) and uploaded 21 unexpired artifacts.

| Scope | Slots | Observed bytes | Selected | Excluded |
| --- | ---: | ---: | ---: | ---: |
| `MTBLS9306` (`r34`-`r39`) | 6 | 78,338 | 5 | 1 (`r36`) |
| `MTBLS5430` (`r40`-`r43`, `r149`-`r158`) | 14 | 2,221,787 | 13 | 1 (`r153`) |
| Total | 20 | 2,300,125 | 18 | 2 |

The summed size matches the 2,300,125 bytes recorded in the
[prior review][prior-md]. All 20 `sha256`, `size_bytes` and `locator_sha256`
values match [study-files.json][study-files] and
[source-file-measurements-2026-12-26.json][measurements]. All 18 selected text
files (2,266,162 bytes) match [manifest.json][manifest]. Both excluded
investigation records (33,963 bytes) stay absent from the manifest and remain
source-linked (`public_copy_approved: false`).

## Screening outcome

The [revised reader][reader] matched the exact file hash at the measured
revision (`91a578f3...6de`).

- **18 selected manifest text files:** every slot returned
  `contact_fields: 0`, `contact_fields_with_values: 0`, `email_markers: 0`,
  `local_paths: 0`, `notice_markers: 0` and `restricted_markers: 0`, unchanged
  from the earlier measurement ledger.
- **2 excluded investigation records (`r36`, `r153`):** the revised reader
  returned `contact_review_incomplete: 1` without numeric contact-field counts.
  The earlier reader had recorded `contact_fields: 16` and
  `contact_fields_with_values: 6` on each (12 populated fields total). Marker
  counts stayed identical: `r36` had `email_markers: 6` and `notice_markers: 2`;
  `r153` had `email_markers: 5` and `notice_markers: 2`; both had
  `local_paths: 0` and `restricted_markers: 0`.

## Discovery intake and Hub state

Artifact `medallion-discovery-intake-1` (ID `17925093115`, 2,784 bytes) carried
three JSON payloads. `backup-plan.json` (`e7875f37...fd7`) and
`discovery-intake-report.json` (`a1727805...e90`) match the earlier
[contact-review receipt][prior-json]. `discovery-audit.json`
(`069154c6...70a`) differs from the earlier run `51956586385` hash
(`2ec7fa06...bc4`). The report keeps 18 unresolved envenomation sources
(17 pending, 1 rights hold), 44 publish releases and 7 reuse releases.

On Hugging Face Hub (`edithatogo/rare-omics-atlas`), the `commits/main` API
ignored `?path=...` and returned the three latest repository-wide commits
(HEAD `e337d8f9094438538f11cec59bd933d66a93dde3`). Querying
`tree/main/releases/2026-12-26-bronze-inventory?expand=true` verified commit
`1c14a793ae7dd5bf785bf771985ec2df1ec17669` (`2026-12-26T14:32:42.000Z`):

| File | Bytes | Git OID | Matches local SHA-256 |
| --- | ---: | --- | --- |
| `NOTICE.md` | 3,716 | `6cd38e222e7e0c7056fbfd1f17c8f7b93d85c3b6` | Yes |
| `manifest.json` | 22,192 | `3d5330b90dcedae44f9043245ae924c5857160c9` | Yes |
| `provenance.json` | 7,224 | `5174be82a1dce915bae79ee0ebef7de90b4fb4db` | Hub-only (28 objects; manifest SHA-256 matches) |

## Governance and open holds

This receiving check confers no approval or admission:

- `disclosure_approved: false`, `publication: false`, `raw_retained: false`,
  `scientific_admission: false`, `transfer_credit: 0` and
  `whole_archive_complete: false`.
- A zero count does not establish disclosure or redistribution approval. Header
  heuristics do not inspect unknown labels or free text.
- Both excluded investigation records (`r36`, `r153`) stay at source.
- All 18 source decisions on [Issue #398][issue], third-party rights reviews,
  the 2 private reference members in [reference-status.json][ref-status]
  (`annotation-native-gene-pairs.tsv`, `technical-cohort-qc-denominator.txt`)
  and `CPIC-v1.61.0-export` remain open and `public_copy_approved: false`.
- No emails, personal names, raw contact values, excluded source URLs or
  private paths are recorded in this receipt.

[run]: https://github.com/edithatogo/rare-venomics/actions/runs/51981918396
[receipt]: contact-review-receiving-2026-12-26.json
[prior-md]: contact-review-2026-12-26.md
[prior-json]: contact-review-2026-12-26.json
[study-files]: ../../releases/2026-12-26-bronze-inventory/study-files.json
[measurements]: source-file-measurements-2026-12-26.json
[manifest]: ../../releases/2026-12-26-bronze-inventory/manifest.json
[ref-status]: ../../releases/2026-12-26-bronze-inventory/reference-status.json
[reader]: ../../../scripts/bronze_study_check.py
[issue]: https://github.com/edithatogo/rare-venomics/issues/398
