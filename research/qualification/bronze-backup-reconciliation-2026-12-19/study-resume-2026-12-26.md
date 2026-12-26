# Resuming the public file checks

A change to main interrupted the [first recovery run][retry]. The run
ended as cancelled. The [checkpoint][record] preserves 85 successful
one-file jobs, 15 failures and 59 cancellations. No failed or cancelled
job supplied a file receipt. This record adds zero files to the archive.

## Accounting

The [initial attempt][initial] matched 119 of 252 public file paths. The
first 85 recovery jobs added 69 new matches and repeated 16 earlier
matches for document checks. That brings the total to 188 distinct paths
and 38,776,188,640 bytes summed over those paths. Different paths can
have the same content.

| Check | Paths | Bytes by path |
| --- | ---: | ---: |
| Verified across both runs, each path counted once | 188 | 38,776,188,640 |
| Awaiting a first match | 64 | 19,109,621,793 |
| Already matched and awaiting a further check | 10 | 354,457 |

The last row is a subset of the first. The remaining 74 jobs cover
19,109,976,250 bytes, including the rechecks.

## Receiving conditions

Each successful entry retains its original run, job, selector and artifact
identity. The downloaded ZIP matched GitHub's digest. Each ZIP contained
one JSON receipt whose SHA-256 and contents were checked against that
job and its entry in the frozen plan. The study files stayed on ephemeral
runners. No file names, contact values or study file bodies are added here.

[Job r85][first] reported that main had changed. [PR 484][change] landed
during the run. After saving the available results, the operator
cancelled the remaining work on the superseded revision. The check that
requires the current main revision at both ends of each job stays in force.

To continue this checkpoint, dispatch the existing read-only discovery
workflow on main with `retry_public_study_files=true` and
`recovery_start=85`. The default start of zero keeps the full
retry available. A start index selects a suffix of the original fixed list.
The continuation must therefore return r85 through r158 with the original
batch numbers and a batch count of 159. The input cannot supply URLs.

A successful continuation alone cannot establish full coverage. Reconcile
it with both earlier runs and require the same file identities for every
recheck. Review disclosure and redistribution separately before selecting
any new file for publication. Confirm selected bytes on the Hub after
publication. The checks leave the full inventory and scientific decisions
open.

[record]: study-checkpoint-2026-12-26.json
[initial]: study-attempt-2026-12-26.json
[retry]: https://github.com/edithatogo/rare-venomics/actions/runs/51908937384
[first]: https://github.com/edithatogo/rare-venomics/actions/runs/51908937384/job/160489491855
[change]: https://github.com/edithatogo/rare-venomics/pull/484
