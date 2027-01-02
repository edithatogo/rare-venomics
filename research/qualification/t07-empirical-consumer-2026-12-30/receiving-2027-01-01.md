# T07 input qualification on 1 January 2027

[PR 566][pr] merged at `474b6999` on top of `247beeb9`. The 39 files
at the merge matched the PR tree. The [PR check][pr-job] and
[main check][main-job] both failed at step 6, the ownership check.
The historical checksum capture passed in both runs. Neither native
runtime job started. The [main Strict run][strict] passed all 44 checks.
It does not supply the missing native qualification.

## Reproducing the ownership decision

Compare the full change, including both package records. Use the
reservations from the receiving commit. T07 owns 37 paths. Assurance
owns `.github/workflows/ci.yml` and `scripts/hooks.py`. T08 has no
changes in this comparison. The original check dropped the two Assurance
paths. It could only assign a route change to T07 and T08.

The amended check retains the T07 and T08 contexts. It allows Assurance
to contribute the two verification files together when T07 explicitly
owns both changed records. Neither file grants access to route code.
Outside a route change, a linked Assurance or Biomed writer can contribute
literal paths when T07 maintains both changed records. An unmatched path,
an overlapping assignment or a missing record stops the handoff.

Replaying the original comparison with this check accounted for all 39
paths. The pinned context engine accepted all three contexts and their
separate conflict checks. The original 1,514 evidence entries passed the
package audit. Recheck the full change on each new PR and on main.

## Independent loader limits

The mocked directory count test used the full temporary path 64 times.
One valid temporary directory produced a 4,415-byte value before the
test could check the directory count. The same test passed with a shorter
temporary directory. Use a short absolute directory for the count test.
Measure UTF-8 bytes in the separate length test. The production limits
remain 64 directories and 4,096 bytes. This checks fixtures only.

[pr]: https://github.com/edithatogo/rare-venomics/pull/566
[pr-job]: https://github.com/edithatogo/rare-venomics/actions/runs/53139571289/job/164554017327
[main-job]: https://github.com/edithatogo/rare-venomics/actions/runs/53141707089/job/164560744961
[strict]: https://github.com/edithatogo/rare-venomics/actions/runs/53141707065
