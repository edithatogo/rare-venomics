# Universal health and historical workflow retirement

The [local record](qualification.json) covers an integration preview with
the queued source changes. It lists exact source digests, test results and
unresolved findings. Its staged tree identifiers are distinct from GitHub
run identities. The [panel review](review.json) separates actual source
review from execution.

## Shared checks

Adopt [central PR #703][shared] at commit
`94fc9496757c356bb6a8d1cd2036b7bae0939327`. The two exact Git objects for
Conductor and Ponytail are declared separately. Their contents remain
unscanned. The local and central installers produced the same Actionlint
1.17.1 executable. It resolves the immutable same-repository calls directly.
The first local repair removed the parser exceptions and limited cache
access to reads. Both callers in the later incoming change disable
caches entirely. At 09:31 UTC the repository assurance
workflow was manually disabled. GitHub records an external change at
09:41:30 UTC. The [next main run][prior] failed the previous single-gitlink
check and the separate OpenGrep disposition check. Keep both failures
and qualify any new candidate separately. No provider setting was
changed by the local checks.

[prior]: https://github.com/edithatogo/rare-venomics/actions/runs/52090791610

The shared six-tool check passed locally. Markdownlint checked 592 files
and verified 109 immutable Markdown identities separately. Spelling
coverage counted 3,701 paths. Twelve binary bodies and fifteen native
configuration bodies were outside spelling coverage. Lychee checked 3,026
offline links and excluded 3,171. The 18 long tables retain all 312 data
cells and the original field order. The extra immutable entry protects
the already reviewed public advisory decision. The queued T02 and T07
reports use shorter column headings with definitions.

Preserve the previous configuration, parser test and CI plan in the
`prior-source` directory. Four historical package references keep their
old digests. The current implementation has three separate bindings.
The local package preflight checked 1,044 references at the repair tree.
The subsequent package integration and hosted checks have distinct totals.

## Wave 2 integration

[PR 509](https://github.com/edithatogo/rare-venomics/pull/509) advanced to
`5295324c` during integration. The [comparison](wave-integration.json)
covers that revision. Keep both caller workflows and the reviewed source
inventory unchanged from that commit. The temporary Actionlint 1.7.12
exceptions are retained as a text fixture. The active 1.17.1 parser
understands both keys. The first hook retained three failed checks with
the older binary. Installing the pinned parser resolved those local
checks. The 61 focused tests and all six shared tools passed locally.

Both catalogue receipts replayed byte for byte. The seven object
identities and query digest agree with the Silver publication. Keep
the earlier health trial and independent review tied to their original
trees. The comparison uses only three existing bounded reports. All
three prior workflow failures stand. A clean hosted run is still
required for the integrated revision.

## Outstanding findings

The A03 preflight identified 61 findings on the first combined tree.
Thirteen references had both an invalid definition and a broken use.
Repairing their links to existing Git objects removed 26 findings. The
35 remaining findings are listed by file, revision, digest and reference.
They comprise 23 missing final newlines, 11 CRLF files and one encoding
finding. Thirty-three files have prior digest evidence. Two are named
before-and-after coverage reports. Preserve the original bytes and all
35 findings. No line-ending or encoding rule changed.

The two-stage Cosign check verified version 3.1.7 and the ALint 0.24.0
checksum signature from the original release identity. A download retry
recovered from HTTP 503. All five ALint controls passed. The native report
keeps 11 notes and 11 warnings. All warnings identify same-repository
calls using the immutable `$/` syntax. A02 counts these separately from
the 375 pinned external references. No ALint suppression was added.

RepoHealth 0.5.3 reported 81/100 on a full local history without tags.
Fetching the existing `v0.1.0-alpha.1` tag changed only the release check
and raised the score to 83 on the same tree. The later tree also scored
83. All 36 native checks and all three controls were retained. Scores
remain advisory. There is no new tag or release.

## Completed cleanup

The [7 December record][cleanup] documents completion of the approved
44-branch operation. GitHub recorded successful jobs on 7, 10 and 20
December against the same list. The later runs followed workflow edits.
Their successful status alone cannot establish any deletion count.

Retain the final workflow as a plain-text fixture. Check its exact hash
and absence from the live workflow directory before running the local
fixture tests. This change performs no remote branch operations. A02 now
requires zero findings in the repository test. All 121 checkout steps
disable credential persistence. The 61 focused tests and both independent
central gitlink tests passed. The checks do not grant any hosted, release,
provider or scientific approval.

[shared]: https://github.com/edithatogo/repository-standards/pull/703
[cleanup]: ../merged-branch-maintenance-2026-11-24.md
