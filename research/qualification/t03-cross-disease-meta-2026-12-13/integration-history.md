# Receiving history for the numerical repair

PR #251 was merged by another process at 07:03:41 UTC on 13 December 2026,
while its independently reviewed numerical repairs were still being prepared.
The receiving commit is `0d6802da29f731c8faa69c63077e909d36c0b21d`.
Its tree equals the reviewed original head
`2f85d83f8e08ab1dd517b8a65f38d55fb17ce55a`; it does not contain these repairs.

The original merge is preserved. This candidate carries the repairs through a
protected follow-up on received main, retaining the exact five-file independent
numerical review and its original source identities. The earlier recommendation
to reconcile PRs #247, #248 and #249 inside the original PR remains historical;
the same source-bound receiving evidence now accompanies this substantive
follow-up. Original failed and cancelled executions remain unchanged.

The Conductor index correction reflects the existing finite-study V02 scopes.
The canonical milestone and dependency file is unchanged. Actual current-base
hook, provider, review and receiving-main checks remain required for this new
candidate; the earlier PR's checks do not accept the repaired source.

PR #254 was also merged by another process at 07:11:42 UTC, before its reviewed
repairs were integrated. Its receiving commit is
`afc78ad2187d147adddf306547088d7374b37cc0`; the reviewed SRS-08 source files
were unchanged by its intervening main-branch update. The two original merges
are retained. One bounded numerical-contract synchronization package now
receives both sets of independently reviewed repairs on that combined main.
This common engineering receiving boundary does not combine their scientific
studies or change either method's admission conditions.

The first PR #255 native-hook attempt at head
`83d8f01c49cb06d172ddd043e6831d9738d772e7` failed Clippy's `useless_vec`
check in the overflow regression test. All 43 other strict checks passed,
including the seven platform tests in both debug and release builds. The
[failed-attempt receipt](../sesame-rs-srs08-review-2026-12-13/native-failed-attempt.json)
preserves the exact tree, artifact and failure. The repair replaces that
test-only fixed-size vector with an array. It changes no algorithm, gate or
tolerance; the earlier four-file review remains tied to its original bytes.
The corrected candidate still requires a successful exact-tree native-hook
replay, provider checks and receiving-main verification.
