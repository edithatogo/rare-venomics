# Receiving the first public study check

[Run 51887104092][run] checked a fixed selection of 252 paths. The
[initial receipt][ledger] records the job outcomes on
`290f54f404053a135d9261a4c94718355e71bb87`. The run failed.
119 files matched the expected length and provider checksum,
covering 22,038,750,387 bytes. All 17 batches returned receipts.
The remaining 133 checks failed. Count each path once, even when two
paths have identical contents.

| Batch | Receipt | Files matched | Matched bytes |
| --- | --- | ---: | ---: |
| [0](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726477) | verified | 4 / 4 | 9,755,582 |
| [1](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726511) | incomplete | 20 / 39 | 1,905,215,361 |
| [2](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726591) | incomplete | 23 / 31 | 1,642,826,380 |
| [3](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726867) | incomplete | 7 / 13 | 1,678,014,372 |
| [4](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726561) | incomplete | 5 / 9 | 2,092,483,786 |
| [5](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726431) | incomplete | 4 / 9 | 1,663,084,782 |
| [6](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726655) | incomplete | 1 / 9 | 417,647,356 |
| [7](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726538) | incomplete | 4 / 14 | 1,101,973,805 |
| [8](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726296) | incomplete | 6 / 16 | 1,421,286,179 |
| [9](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726483) | incomplete | 4 / 14 | 1,098,458,768 |
| [10](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726537) | incomplete | 5 / 19 | 1,002,547,130 |
| [11](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419726430) | incomplete | 12 / 18 | 2,674,244,273 |
| [12](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419727651) | incomplete | 2 / 12 | 688,764,117 |
| [13](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419727819) | incomplete | 6 / 10 | 2,306,108,222 |
| [14](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419727932) | incomplete | 4 / 10 | 1,556,437,502 |
| [15](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419727916) | incomplete | 1 / 10 | 385,709,620 |
| [16](https://github.com/edithatogo/rare-venomics/actions/runs/51887104092/job/160419728046) | incomplete | 11 / 15 | 394,193,152 |

| Reported error | Files |
| --- | ---: |
| ConnectionResetError | 1 |
| RemoteDisconnected | 1 |
| URLError | 5 |
| ValueError | 126 |

The original check combined several causes under `ValueError`.
These codes alone cannot distinguish a short response from changed
contents. A missing receipt earns no file credit. The four documents in
batch 0 matched their MD5 declarations. The deposit checks use provider
SHA-256. The ledger keeps each original JSON report and its GitHub
artifact identity. Re-encoding the report as sorted, two-space JSON with
one terminal line feed must reproduce the recorded member SHA-256.

## Recovery boundary

Use the [existing manual intake][workflow] on trusted main with
`retry_public_study_files`. The fixed matrix runs 159 jobs, two at a time.

- Retry 131 instrument files, one ZIP and one CSV that failed their
  initial checks. Their declared lengths total 35,847,060,046 bytes.
- Review 25 documents and one ZIP that matched in the first pass.
  The 391,728,362 bytes already count towards the initial matches.
- Keep the 93 other matches. No second download is needed for them.

Each job checks one file. Rerunning failed jobs preserves independent
successes. The ordinary 17 batches remain available for a full check.

The reader uses the [study index][study] and [four supplements][article]
from the first check. It matches the ledger digest, source revision,
batch, locator digest and available provider evidence. An earlier
document match also binds its observed SHA-256. A short response can
resume only on the runner that received the prefix. The same URL must
return the exact remaining range or a complete replacement. Verify
length and the whole file checksum before counting any match. A fresh
job starts with an empty temporary directory.

The first pass did not check contact columns, Office link targets or ZIP
directories. Review all 26 documents and both ZIP directories. Counts
distinguish contact fields from those with values. Incomplete text checks
remain explicit. Ignore whitespace before a header. Treat a contact label
after the header as ambiguous and an empty table as unassessed. The ZIP
checks read only the directory. No instrument file is opened for document
review. Never retain contact data, addresses or local paths. Discard all
temporary objects before exit.

The separate [CPIC check][cpic] can count SQL operator patterns outside
COPY rows and administrative field categories inside them. Require all
five integer counts, bounded by the earlier profile, before uploading the
receipt. These are text patterns. The check executes no SQL and records
no individual field values. The database remains excluded from publication.

None of these checks clears disclosure or redistribution, registers
a publisher input, proves Hub retention or admits a study for analysis.
Receive the hosted checks and review individual files before changing
the [archive selection][issue].

[run]: https://github.com/edithatogo/rare-venomics/actions/runs/51887104092
[ledger]: study-attempt-2026-12-26.json
[workflow]: ../../../.github/workflows/reusable-discovery-intake.yml
[study]: metabolights-current-2026-12-26.json
[article]: mouse-supplement-review-2026-12-26.json
[cpic]: ../../../.github/workflows/t06-cpic-source.yml
[issue]: https://github.com/edithatogo/rare-venomics/issues/398
