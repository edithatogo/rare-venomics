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

## Concurrent ownership hold

The final live preflight found separately owned
[PR198](https://github.com/edithatogo/rare-venomics/pull/198)
overlapping AGENTS, the Conductor index/tracks/workflow and the CI contract.
The [fresh provider snapshot](preflight-open-prs.json) is retained separately
from the earlier no-overlap observation. The resolver correctly exits 1 for
these five overlaps. The package is held for integration until that ownership
is reconciled; independent draft qualification is not receiving acceptance.
PR198 also retains its explicitly recorded health/SAST hold. No competing
branch or assurance condition was changed.
