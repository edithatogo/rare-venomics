# A07 temporal baseline: preparation and qualification

Prepared 17 December 2026 for [WP-A07-TEMPORAL-BASELINE-01][package] on
base `667667dccb4d8f0466f816364540aaa9dd173aba`. The [A07 plan][plan]
defines the bounded engineering question. [Architecture decisions][models]
link the conditional T05 and T06 extensions.

## Implemented boundary

The new standard-library benchmark compares smoothed per-workflow failure
frequencies with first-order outcome transitions. It consumes a bounded,
hash-verified snapshot and writes an advisory JSON receipt. There are no
live API calls, GitHub write actions, neural dependencies or model weights.

The retrospective protocol uses commit-group prediction times, strict
result-availability cutoffs, whole-group boundary purging and first-attempt
decisive outcomes. Earlier evaluation outcomes can become observable to
later predictions: this is prequential evaluation, not an untouched test
set. The source was inspected before the demonstrator rules were chosen.

The estimand is performance within the snapshot's completed, decisive,
unrepeated first-attempt subset. A result that was historically observable
can be absent because its run was later retried before capture. This is not
a reconstruction of every historical run or an online agent's information.
Appending records can also move the 70% cutoff and change purged history.
Changing the cohort or cutoff requires a new analysis; only the unchanged
cohort and split support the stated future-label invariance checks.

The executable [tests][tests] include hand-worked arithmetic, unavailable
predecessors, equal-time and same-commit cases, future-label invariance,
reruns, workflow identity changes, malformed inputs and empty-data holds.
Existing Strict CI discovery includes the new module; no new schedule or
workflow is introduced.

## Fixed input and reference arithmetic

Source: [operations-input.json][input], observed
`2026-12-10T20:38:55Z`, 174,876 bytes.

SHA-256:
`d2c738b643a0c98df7eaba323b925f8a740c1331f4adb939db2823d6d09ee711`.

| Quantity | Observed/reference value |
| --- | ---: |
| Captured runs | 302 |
| Captured commit groups | 183 |
| Eligible first attempts | 291 |
| Exclusions | 11 |
| Warmup eligible runs | 143 |
| Evaluation eligible runs | 148 |
| Evaluation failures | 16 |
| Per-workflow cold starts during evaluation | 4 |
| Evaluation rows in workflows absent from warmup | 73 |

The 11 exclusions are nine cancelled runs, one skipped run and one latest
rerun whose initial outcome is unknown. The cutoff is
`2026-12-07T21:00:50Z`; no commit group crosses it in this snapshot.

An independent read-only arithmetic calculation preceded implementation.
The real-snapshot regression test retains these reference values:

| Fixed comparator | Brier score | Log loss |
| --- | ---: | ---: |
| Smoothed workflow rate | 0.05542178027879753 | 0.208682076268079 |
| First-order transition | 0.038898573308487984 | 0.17238805311591837 |

These numbers are reference arithmetic, not evidence that a neural model
was evaluated. All 16 evaluation failures belong to repository assurance.
A pooled improvement can reflect that one persistent sequence; it does not
establish generalisation, incident independence, causal repair benefit or
prospective operational utility.

## Replay

From the repository root, after installing the pinned existing tooling:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/a07_temporal_baseline.py \
  --snapshot \
  research/qualification/assurance-2026-12-11/operations-input.json \
  --expected-sha256 \
  d2c738b643a0c98df7eaba323b925f8a740c1331f4adb939db2823d6d09ee711 \
  --source-revision "$(git rev-parse HEAD)" \
  --output artifacts/a07-temporal-baseline.json
```

The receipt binds consumed bytes and actual implementation hashes. The
source revision is the caller's declared base; it does not replace code
hashes or a current verification receipt. Output overwrite requires an
explicit flag; the input cannot be overwritten.

## Preparation attempts and receiving evidence

The initial local checkout baseline failed with missing pinned tooling
and context-engine cache. A subsequent restored clean worktree baseline
also failed: missing Rust/native tools, context cache and hook setup,
plus Git certificate failures affected dependency/history access. The
shared harness ran 1,787 tests with five skips and one missing-hook error;
17 publisher checks failed during that attempt. These failures are retained
as failed setup attempts, not converted into passes.

The pinned Python, Rust, Cargo, native tools, context engine and isolated
privacy scanner were then installed. The native hook installation succeeded.
After Git history and certificate configuration were corrected, the
14-test metadata-verification module passed in 5.006 seconds. That result
covers only that module and does not make the earlier baseline successful.

The workspace repeatedly disconnected during candidate preparation.
API staging uses the route already authorised by AGENTS.md: actual
installed-hook commit replay on the exact current-base merge tree,
full current hosted checks and observed tree identity before merge.
No bypass, substituted scanner or relaxed coverage criterion is introduced.

The [review record][review] distinguishes completed independent review,
interrupted attempts and remaining checks. Current candidate and receiving
observations belong to the associated PR and CI evidence. This preparation
record does not itself assert full-suite, hosted or receiving acceptance.
Unmeasured benchmark wall time and peak memory remain unavailable.

## Interpretation and next decision

All outputs deny A07/scientific promotion, real-cohort admission, automated
actions, retry-effect estimation and neural-world-model qualification.
Metadata update intervals are not verified MTTR, queue time or CPU usage.

Retain the simple comparators. A future small recurrent model requires a
named consumer, stronger prospective evidence, a separate untouched
evaluation window and a predeclared useful improvement at measured cost.
T05 paired representations and T06 dynamics retain their own admission and
evaluation conditions. Only free standard public CPU execution and USD 0
external-service cost are in scope.

[package]: ../../../conductor/work-packages/WP-A07-TEMPORAL-BASELINE-01.json
[plan]: ../../../conductor/tracks/t00-assurance/temporal-evaluation.md
[models]: ../../world-model-evaluation-2026-12-17.md
[tests]: ../../../scripts/tests/test_a07_temporal_baseline.py
[input]: ../assurance-2026-12-11/operations-input.json
[review]: review.json
