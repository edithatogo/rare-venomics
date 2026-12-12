# Work-package maintenance pilot

This is the implementation/measurement receipt for `WP-MAINT-01`, authorised on
10 December 2026. The [package](../../../conductor/work-packages.json) groups
the
agent instructions, effective policy, deterministic context, Conductor checks,
acquisition pilot and workflow reuse into one receiving candidate. The central
producer and account-default guidance have separate repository boundaries.

## Implemented and observed

- The central [contract and
  resolver](https://github.com/edithatogo/repository-standards/pull/406)
  were independently reviewed, passed hosted policy/privacy/security checks and
  were received at `71a715290062489467f625d87ee887336133e411`. All 11 changed
  blobs match receiving main; five receiving push workflows passed. The local
  adapter verifies the pinned module's bytes before use.
- The [account-default guidance](https://github.com/edithatogo/.github/pull/13)
  was received at `b7902e7bbbad92dbc93c2b75164ca010308088ac`, after independent
  policy review, unchanged baseline/candidate community conformance and actual
  hosted privacy checks. All three changed blobs match receiving main; the
  receiving privacy run passed. AGENTS adoption remains repository-local;
  supported shared community files retain their normal inheritance.
- Four agent contexts contributed to the coordinated implementation. Policy,
  shared core and acquisition had explicit disjoint ownership; one integrator
  received their changes. Independent reviewers reproduced and verified repairs
  for reconciliation, path/branch validation, generated-view consistency,
  cross-owner renames and per-object stream failures. No simulated review is
  represented as independent execution.
- The local Python 3.15.2 harness passed **427 tests** after receiving upstream
  #195 and the publisher suite
  passed **104 tests**. Focused core/adapter/acquisition suites passed 36/12/15
  tests respectively. The two new consumer modules have approximately **99%**
  combined statement/branch coverage. Ruff, formatting, strict Pyright,
  actionlint, package/ownership checks and source/history Gitleaks passed.
- The [acquisition pilot](../../acquisition-batches/README.md) verified two
  pre-reviewed public reference objects, totalling 6,027,603 bytes, and then
  performed a hash-bound repeat attempt. Both checked fresh bytes and full
  gzip CRC, retained aggregate receipts and removed temporary originals.
  The current attempts took 9.082 and 8.109 seconds. No scientific inference
  or publication was performed.

The full local Strict command retained failures because Rust/cargo/rustup are
unavailable here. Its first integrated attempt also exposed a test-import
assumption and missing PATH preparation; those were repaired before the full
414-test Python harness passed; the received #195 base then passed 427 tests.
Actual current-base hosted native-hook/Strict,
privacy/dependency/provider checks and receiving-main are required separately.
Do not read the local partial result as a full Strict pass.

## Completed hosted acquisition and independent receiving

The repaired package head `af2e35ccccb672174934a6c70c605afb8bad1f85` passed
actual hosted installed-hook replay, full Strict verification, privacy,
dependency review and workflow security. Its tested merge tree was
`0d3e68ccdaf538fe57d9b59c1b87e90e09a7f5c7`, against the then-current main
`96ae0ae13795ef8fd5e5fc49adb0c4c6b0b112c2`. These are exact historical
candidate observations; they are not receiving evidence for a later tree.

The [independent complete series audit](hosted-series-batch.json) receives
[the actual 20-series run][series-run]: all 20 jobs and 33 objects succeeded,
totalling 27,825,071,893 observed bytes. Every small artifact archive matched
its provider SHA-256, and every object matched the reviewed source inventory.
The series inventory does not pre-pin source byte hashes or sizes; the receipts
establish observed identities. Twenty objects received TAR header/member-bound
checks and 13 received complete direct-gzip CRC checks. Nested gzip members in
TAR files were not decompressed. No row-level inspection, scientific admission
or publication is inferred. The exact runner reports temporary-original cleanup;
the independent reviewer did not inspect the ephemeral runner filesystem.

The separate [six-platform run][platform-run] passed all six pre-pinned byte,
SHA-256 and complete gzip checks, totalling 367,044,575 bytes. Its provider
artifact is bound in the existing PR199 receiving record. Neither successful
transfer nor a source receipt admits a scientific consumer.

The [independent assurance review](assurance-independent-review.json) verifies
the existing PR198 adoption of accepted central PR407. The original SAST scan
still reports two findings; the exact source/finding review classifies both as
not applicable, with zero undisposed findings and no analysis errors. Seven
invalid variants remain rejected. The unchanged Qodana supplement retains six
advisory findings. No duplicate central implementation or consumer declaration
is introduced by this package.

## Using the context harness

The existing bootstrap installs the pinned shared engine. The adapter provides
read-only inspection; it does not edit readiness or operate GitHub:

```sh
python scripts/repo_context.py package WP-MAINT-01
python scripts/repo_context.py ready
python scripts/repo_context.py conflicts WP-MAINT-01 --changed-from origin/main
python scripts/repo_context.py validate
python scripts/repo_context.py reconcile
```

Use the repository's documented pinned `uv run` environment when invoking these
commands. `--snapshot` accepts explicitly captured, root-relative provider
observations. Missing or supplied snapshots retain unknown freshness; re-observe
live PRs before integrating. The committed [PR snapshot](open-pr-snapshot.json)
is dated evidence of this pilot, not a forever-current lock or merge authority.

`ready` reports direct recorded prerequisites only. The context preserves
broader parent scope and scientific holds. Evidence hashes establish byte
integrity, not an investigator's acceptance. Source manifests, execution,
statistical acceptance and publication remain different evidence types.

The contract checker now rejects invalid package declarations, overlapping
writer reservations, bad evidence hashes and stale generated tracks. Regenerate
the derived view after a legitimate dependency update:

```sh
python scripts/repo_context.py render-tracks > conductor/tracks.md
```

The batch runner resolves its exact inputs from the existing SHA-bound source
ledgers. Both existing workflow callers use one component and retain their
permissions, event restrictions and resource bounds. A batch with a held or
failed object exits unsuccessfully and preserves its per-object evidence; a
successful earlier receipt cannot replace new byte verification. The source
inspection workflows do not publish data or admit a cohort.

## Measurement and limits

[Measurements](measurements.json) contain byte counts, hashes, the declared
context file set, workflow-line counts and observed pilot outcomes. Original
instructions, track narrative and CI decisions remain preserved in
[policy history](../../../conductor/policy/history/README.md). This is less
current control text to maintain; it is not a measured reduction in model tokens
or proof of improved scientific work.

The [50-PR baseline](pr-baseline.json) has truncated boundary days. It provides
a
count and traceable sample, not a matched denominator of accepted capabilities.
The pilot has not yet measured sustained PR reduction, CI minutes per accepted
capability, conflict rate or maintenance time. Compare equivalent completed
packages after adoption and retain review repairs and failed attempts.

Post-merge receiving results belong in the existing PR/CI record. Carry source
ledger closure into the next compatible substantive package, after verifying
the actual received revision, instead of opening a receipt-only follow-up PR.
The [local qualification](local-qualification.json) remains a dated pre-merge
observation; the live PR and receiving checks establish subsequent delivery.

## Serial integration and ownership

The earlier [provider preflight](preflight-open-prs.json) found five overlaps
with separately owned [PR198][assurance-pr]. The resolver correctly held that
integration. Its [prospective receipt](integration-qualification.json) retains
427 passing harness tests, 114 passing publisher tests and the then-current
46 N1 Markdown findings. Those failures and ownership observations remain
historical; they are not rewritten as successful checks on a later tree.

PR201 subsequently merged at `7007811eab870dcc61aef0c093045e79de93a59d`.
The N1 source received in that merge passed default Markdown lint, with SHA-256
`5b3bb321969a6391a1ccafc2d705045de0a1c02e0e6921a7b4f850fba8d6e548`.
The [historical two-line handoff](n1-format-handoff/README.md) checked an older,
explicitly bound source whose prospective text said **NOT FROZEN**. It was not
applied to the received N1. The [historical preservation
receipt](n1-format-handoff/preservation-receipt.json) and [dated documentation
review](documentation-independent-review.json) describe their recorded sources;
they do not establish the current canonical freeze or admission state. Current
state belongs to the owning scientific track's latest dated source-bound record.
This package supplies no fitted effects or scientific admission.

PR198 merged at `d81738b53612efffede4566839b55a6835507f39`, receiving its exact
reviewed head `38661b79ed5f776fb81648c759cef2e5e3ecabda` and tree
`cd5b9570a93ba7fb033d330e7fa966c3b0768e7e`. Its actual current-base installed
native-hook replay and all 44 Strict checks passed, alongside the protected
privacy, dependency, coverage and specialized health/SAST/workflow checks.
The accepted central assurance pin is
`fa7e62a63b4b703fd98df248b8c226c163ec709c`.

PR202 subsequently merged at `70036e3cd57199d976113ef292e2fea863ded91b`,
receiving head `7d96a12f2f7621c40c60f18b7cb07663837bf917` and tree
`c112351284e5f8675f88da6fd296dafe077169a2`. Its source owner reconciled the
[canonical admission and discovery
history](../canonical-kabuki-admission-discovery-history-receiving-2026-12-10.json)
and retained the original protocol, failed attempts and separate lineages. This
package receives that graph unchanged and regenerates its track view; the
maintenance work makes no new scientific determination.

The accepted central history scanner is pinned at
`57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf`. The [current CI
contract](../../ci-plan.md) receives its validated full-history route while
retaining strict current-source and staged checks. Our intervening `f61afbb1`
run passed 43 Strict checks but failed the older raw history scan on eight
historical metadata labels; that failure remains an actual failed observation.
The current package must qualify with the received scanner and its own exact
source, rather than relabelling that run.

PR203 then merged at `53865d90d6943d323cc68c7b06a48caf86a44eca`. Its 23
source-delivery paths do not overlap this package. They are preserved exactly
from that received main, as are the canonical graph and scanner integration.

The reviewed integration incorporates main `53865d90`. Its concise control
documents receive the updated operating contract; original source and review
bindings remain in their immutable parent history. The earlier
[post-receiving ownership snapshot](receiving-open-prs.json) recorded PR188's
numerical scope and PR202's then-separate invocation repairs. At that snapshot's
cutoff, neither overlapped this package's writer reservations. Provider
observations are dated inputs, not enduring locks; recheck live heads and
conflicts before final integration.

The package remains in review until its own exact current-base hosted gates
and receiving checks are observed. Parent success cannot substitute for those
results. The optional Rust exchange retains its denied maintenance advisories
and is not adopted here. Native/scientific owner work retains its own acceptance
boundary. No scientific status or assurance condition is changed by this pilot.

The workflow now batches compatible repairs before a push and carries routine
later execution observations in the existing PR/CI record. The next substantive
package must verify actual receiving, record source-bound acceptance/receiving
evidence and release accepted path reservations before reusing them. This
avoids a receipt-only successor PR while keeping unresolved scope reserved.

Execution and review receipts remain in this candidate. The original failed
runs and earlier measurements remain linked to their actual source revisions.
Later hosted and receiving observations are recorded in the existing PR.

[series-run]: https://github.com/edithatogo/rare-venomics/actions/runs/48484746392
[platform-run]: https://github.com/edithatogo/rare-venomics/actions/runs/48484746373
[assurance-pr]: https://github.com/edithatogo/rare-venomics/pull/198
