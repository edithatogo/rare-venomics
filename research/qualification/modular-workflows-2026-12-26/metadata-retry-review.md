# Read-only qualification checks

A change to the shared workflow alone used to skip every caller.
All six pull request filters and all five existing push filters now include
that file. Removing any one entry in a test copy failed the regression test.
The metadata caller still runs only for same-repository pull requests and
manual dispatches on main.

PR 494 set a 30-minute job limit. The caller limits of 15, 20 and 30 minutes
apply to the execution step. Four jobs therefore have more time for setup
and upload. The sum of the job limits rose from 135 to 180 minutes.

## Metadata requests

The [earlier run][old] verified 40 search pages. On the same fixed inputs,
the [first shared job][pr] verified 34 and [main][main] verified 33. All
three verified 25 file declarations. The two failed runs held different
pages. Nine of the 13 had returned records in the earlier run. A missing
response provides no count. A [second PR attempt][retry] held seven pages.
Two also failed on the first attempt.

The reader retries the same URL only for curl exit 22 with an OmicsDI 404
or an NCBI 500. It saves the held row before waiting 1, 2 or 4 seconds.
Each request gets at most three retries. The run allows 16 retries in total.
Search and summary requests share that total. In the worst case they add
356 seconds of request time and backoff, plus processing overhead.

The [review](metadata-retry-review.json) identified two retry gaps.
The revised test checks both exit codes with all declarations valid.
Interrupting each wait preserved all prior errors. A partial receipt cannot
establish success.

Require one fresh run with all 25 declarations and all 40 first pages.
Count prior errors and truncated pages separately. Neither the source
permissions nor the admission rules change.

[old]: https://github.com/edithatogo/rare-venomics/actions/runs/50621523752
[pr]: https://github.com/edithatogo/rare-venomics/actions/runs/51987044207
[main]: https://github.com/edithatogo/rare-venomics/actions/runs/51987753692
[retry]: https://github.com/edithatogo/rare-venomics/actions/runs/51987044207/attempts/2
