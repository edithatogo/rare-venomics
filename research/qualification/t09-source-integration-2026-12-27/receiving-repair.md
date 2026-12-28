# T09 receiving after PRs 525 and 537

GitHub records [PR 537][assurance] merging at 13:16:37 UTC and
[PR 525][archive] at 13:17:02 UTC on 28 December 2026. All 28 files from
the first merge survived the second. All 244 files from the second match
its final head. The [retained source manifest][v6] covers 239. The other
five are that manifest, three inactive proposals and the
[original handoff][handoff].

## What failed

The [PR check][pr-ci] on the T09 head passed 41 of 44 checks. The contract
and test failures include 14 outdated package digests. Pyright reported
18 errors in two Python files. The [main audit][audit] reproduced the
14 mismatches byte for byte in an independent local replay. Seven hashes
in the earlier T09 proposal also differ from the merged files. Applying
that proposal in full would discard intervening changes, including work
on the two CPIC editions.

The [first publisher][displaced] stopped at its current-main check before
any writer ran. The [combined main check][strict] reproduced all three
failures and passed the other 41 checks. The [second publisher][combined]
stopped at its Strict gate. Both runs skipped all 15 downstream jobs.
The [receiving record][repair] separates these runs from the earlier
successful registered transfers.

## What changed

- The ZIP selector uses one integer for the reported index, file record
  and selected source. The diagnostic receiver indexes its sources using
  the two fixed indices in their original order. It performs no numeric
  coercion on values from the contract.
- The MassIVE receiver retains the same typed list of seven file records
  if a metadata page fails. The tests verify their order and the absence
  of original requests. A second ZIP test checks that selecting slot one
  uses its own source and record.
- The active T09 package receives 35 additional reservations for 116
  previously uncovered paths. It retains the existing 64 criteria and
  groups the three additional archive conditions with the final entry.
  All 14 prior digests remain available alongside the merged and repaired
  digests. The source manifest continues to describe its historical bytes.
- The publisher inventory keeps all three review decisions. It retains
  the newer pipeline and rare-disease files, binds the two changed files
  and adds the two reviewed receivers. The spelling entries cover exact
  identifiers and excerpts in seven retained files. One extra expression
  covers the escaped terminal colour sequence in the spelling proposal
  itself. An altered excerpt and the same text in a different file still
  fail spelling checks.

## Receiving boundary

The three independent reviews covered package ownership and capacity,
the Python diagnostics and source bindings, and the distinction between
storage and release authority. These were static agent reviews with no
provider calls. The integrator checked the run archives, inputs and
synthetic fixtures separately. Verification of this repair on the PR and
on protected main remains pending until each run passes and the received
files match the reviewed tree.

The two CPIC snapshots remain separate from live API observations.
A historical check on a source does not qualify changed code. Recheck
the actual deployed receiver before using its observations. The release
register, rights decisions and publisher permissions stay unchanged.
The PMC, PRIDE and PXD016503 preparations still require their own
receiving decisions and immutable evidence. Keep all 18 inventories and
the private-reference holds open. No participant data or scientific result
is released by this repair.

[assurance]: https://github.com/edithatogo/rare-venomics/pull/537
[archive]: https://github.com/edithatogo/rare-venomics/pull/525
[pr-ci]: https://github.com/edithatogo/rare-venomics/actions/runs/52279808578
[strict]: https://github.com/edithatogo/rare-venomics/actions/runs/52303019990
[audit]: https://github.com/edithatogo/rare-venomics/actions/runs/52303019948
[displaced]: https://github.com/edithatogo/rare-venomics/actions/runs/52302948161
[combined]: https://github.com/edithatogo/rare-venomics/actions/runs/52303019998
[v6]: current-base-integration-v6.json
[handoff]: serial-handoff.json
[repair]: receiving-repair-2026-12-28.json
