# One-shot branch maintenance — 24 November 2026

The owner expressly requested pruning after verified integration. The native
GitHub connector does not expose a branch-deletion operation. The [bounded
trusted-main job][archived-job] addresses
that existing maintenance task without broadening PR CI permissions or
installing a standing privileged automation.

At main 73f082b7b9cf6128d33f36edb9d24d4f0838cd8f, the 13 listed remote branch
heads exactly match merged PR heads. PR #1's Renovate ref is already absent.
PR #3
was closed unmerged, #17 is active, and main is retained. The allowlist is
limited to the verified merged PRs #2, #4–#14 and #16. The job only triggers
when this specific file is pushed to trusted main after ordinary
strict/native-hook/privacy/dependency and provider review. It revalidates merged
state, repository/ref/head, ancestry to receiving main, absence of an open PR
using the branch, and current remote SHA, then uses an explicit Git lease for
deletion. A moved or unmerged ref is retained. A network/API/push error is a
failure, not proof of pruning. No PR workflow receives write permissions, and no
patient inputs, HF writes, or external communications are involved.

This is a proposed maintenance candidate, not an observed deletion receipt.
After its accepted merge, record the actual Actions job and re-list remote refs;
remove the one-shot file later as routine cleanup or use the repository's native
automatic branch-deletion setting for future PRs. This job does not delete
itself or any new/unlisted branch. See
[issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15).

## Observed execution and squash-merge correction

PR #19 merged at `dc2433ddb9d5778ce2a1df37b1d001068209d19a`. [Run
45406048176](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45406048176),
job `138486949200`, actually deleted seven approved branches (#9–#14 and #16).
Six approved branches (#2 and #4–#8) were retained because their original heads
are not ancestors after squash integration. The run succeeded, but did not
complete all requested pruning. The existing review thread
`PRRT_kwDOV3QfPM67XUK5` identifies this defect.

The correction checks the recorded merge commit of a closed, merged,
same-repository PR against receiving main. It retains the original exact
head/ref and current remote-head checks, absence of open-PR usage, and the
atomic deletion lease. This supports squash/rebase integration without
permitting deletion of an advanced branch. Missing/malformed metadata and API
failures still fail closed. The original allowlist is preserved;
now-merged #17, #19, #20
and #21 are added at their exact unchanged heads. Main and unmerged #3 remain
excluded. Real temporary Git repositories exercise squash integration, advanced
heads, open usage and a deletion race against the actual workflow shell, using
only mocked remote PR metadata.

At review, all six recorded squash merge commits and all four newly listed merge
commits are ancestors of receiving main; all ten live refs retain their recorded
PR heads. A successor workflow definition is not deletion evidence. Receive its
current-base checks, then its actual trusted-main run and remote re-list. The
[native receiving
receipt](t07-native-reference-candidate.md#receiving-history-reconciliation)
preserves the earlier merge-order evidence gaps; later checks do not rewrite
them.

## 29 November — bounded cleanup after repository rename

The existing one-shot workflow still names `edithatogo/rare-omics-atlas` in its
job and shell guards. The same repository now uses `edithatogo/rare-venomics`;
its repository ID is 1467227964. Update both guards to the current name and
reuse the existing reviewed route. Keep the trusted-main-only trigger, exact
workflow path, existing job permissions, full checkout and every deletion guard.
No general write-enabled PR job or additional workflow is introduced.

Replace the historical allowlist with the exact accepted heads from this
receiving batch. PR #52 is merged and verified. PR #55 merged at
`1a91b6568cdc63edfc27141c61b5e72d21571413` with the exact qualified tree;
its receiving-main strict/native evidence has passed independent review in
[Strict CI
46244370507](https://github.com/edithatogo/rare-venomics/actions/runs/46244370507)
and [native
46244370477](https://github.com/edithatogo/rare-venomics/actions/runs/46244370477).
Do not integrate this cleanup candidate until each
listed PR has merged and its receiving-main evidence has passed. The runtime
checks independently retain an unmerged, moved or actively used ref, and fail
closed when required metadata or ancestry cannot be verified. Receiving CI and
native evidence are separate prerequisites for integrating this candidate; the
cleanup job does not itself verify those CI artifacts.

1. PR: #52

   Branch: `codex/t01-receiving-strict-recovery-20261129`

   Expected head: `03c2cbc86aa7f9307a6c9f91174905a160263bf6`

2. PR: #55

   Branch: `codex/t07-native-named-consumer-20261129`

   Expected head: `8cea1bd9fe6b4a7faaff371f8bdeb02e6e952d15`

The existing real-Git regression was executed against the prepared workflow
with the current repository-name fixture. One test with five guard scenarios
passed: squash integration, an advanced head, open head-branch use, open
base-branch use and an injected observation-to-deletion race. The race uses
Git's actual remote-head lease, not a mocked successful deletion. No live
repository branch
was deleted by these local tests; the isolated local fixture exercises deletion.

Actual cleanup acceptance requires the current-base installed hook and hosted
gates, the observed trusted-main pruning run, its precise deletion/retention
log and a fresh remote-ref listing. Record those outcomes in the owning PR;
a prepared workflow or successful test is not a deletion receipt. Main,
other-owner work and unlisted branches are outside this allowlist. Every
listed branch's recorded merge commit must remain an ancestor of receiving
main; the committed code and merge history remain available after ref removal.

## 29 November — incomplete open-PR metadata correction

An [independent PR #60
counterexample](https://github.com/edithatogo/rare-venomics/pull/60#issuecomment-7253926074)
showed that the original open-use guard validated page arrays but not the PR
records inside them. Both `[[{}]]` and `[[{"state":"open","number":99}]]`
returned `false` with jq exit zero. Replaying the actual workflow shell against
an isolated local bare Git remote reproduced deletion of the fixture branch in
both cases. That failure supersedes the earlier guard acceptance. No live
repository branch was changed by the reproduction.

The corrected guard requires at least one response page and validates every
open PR before evaluating branch use: an object, open state, positive integer
number, complete head/base objects, nonempty string refs and repository
identities, and a base repository matching the current repository. Repository
identities must contain nonempty owner/name components without whitespace.
Missing, null, incorrectly typed or empty required fields fail before deletion.
An outer `[]` is an incomplete response and fails; `[[]]` remains the valid
empty first page. A malformed later page cannot be hidden by valid earlier
records. Valid fork PRs remain distinguishable by their full repository
identity.

The focused command
`tools/hf-release/.venv/bin/python scripts/tests/test_prune_workflow.py -v`
passed two tests covering 40 actual-shell scenarios: eight squash,
advanced-head,
open-use, unrelated-fork, pagination and exact-lease cases, plus 32 malformed
response/record cases. Each malformed case exits nonzero and independently
re-lists the local remote to verify that its exact branch head is unchanged.
The two original incomplete records are included as regressions. The existing
trusted-main/path trigger, action pins, permissions, merge ancestry checks,
exact #52/#55 allowlist, deletion lease and post-delete re-list are unchanged.

These focused results do not establish a full local strict pass or an actual
repository cleanup. The consolidated candidate still requires its current-base
installed hook, hosted checks and independent review, followed by the actual
trusted-main job and independent live remote-ref listings after integration.

## 7 December — homepage reconciliation and bounded old-branch cleanup

The owner requested a mature project homepage and pruning of merged refs.
At observed main `de4ba1d1b104d223f503ebe4d650d081e81f4cf1`, the complete API
inventory contained 54 branches,
134 closed PRs, three open PRs and 321 commits reachable from main (paginated
until exhausted). Exactly 44 unchanged unprotected refs matched closed merged
same-repository PR heads, their recorded main merge commits were in the main
ancestry, and no open PR used any of the refs as head or base. The refreshed
one-shot workflow contains only these explicit PR/ref/SHA triples. It retains
all runtime identity, main ancestry, open-PR validation and Git deletion-lease
guards; no recurring writer, broader permission or new deletion logic.

Main, all open-PR branches, and refs without exact merged-PR ancestry proof
remain outside the allowlist (including superseded PR branches). Automatic
branch deletion on merge was already enabled. Preserve all historic receipts.
The homepage links the current scientific tracks and actual bounded receipts,
corrects the superseded blanket local-runner rule, and makes the unresolved
code licence explicit. Current-base strict/required checks and independent
review must pass before this candidate is merged. The exact main receiving
check for the preceding merge must be green. Actual branch deletion requires
observed trusted-main job output and fresh remote re-list; this plan does not
claim that any ref has already been deleted.

## 7 December — observed homepage and branch-cleanup completion

PR [#144](https://github.com/edithatogo/rare-venomics/pull/144)
merged as `5a10b8b3df8ab0d41df51f0fb2beea47e5033008` with the
qualified tree `df749de2a980d63c4e26294940e5a4d4bd2978aa`.
The [receiving-main Strict
CI](https://github.com/edithatogo/rare-venomics/actions/runs/47815568240)
completed successfully on that exact receiving commit.

The [trusted-main
cleanup](https://github.com/edithatogo/rare-venomics/actions/runs/47815568412),
job `146616779140`, completed successfully. Its actual log records
44 deletions, zero retained allowlisted refs and zero already-absent refs.
Each deletion record matches the received exact PR/ref/head allowlist.
The final output was `Deleted: 44; retained after checks: 0` at
22:02:05 Australia/Brisbane. A subsequent complete remote branch
listing contained ten refs, including main, and none of the 44
allowlisted branches. This is the inventory before receiving #142/#143.

The README's 45 relative links were checked against the exact
nontruncated receiving tree; none were missing. This completes
the bounded homepage and historical merged-ref maintenance increment.
Unlisted and superseded refs remain retained. T00's conditional
official-device milestone and each stream's scientific admission
remain open.

## 27 December 2026 — retain the completed operation as evidence

The December maintenance finished on 7 December. Later workflow edits
triggered the same allowlist again on 10 and 20 December. The final
[workflow source][archived-job] is now a plain-text test fixture. Its
SHA-256 matches the version at commit
`4fc3410fc40b36efcd9927cbf5efde0a3d0de1f7`. The historical run links,
prior scope and outcomes above are unchanged. A future operation requires
a new bounded decision. This change requests no ref deletion.

[archived-job]:
  universal-health-2026-12-27/prior-source/prune-merged-20261124.yml.txt
