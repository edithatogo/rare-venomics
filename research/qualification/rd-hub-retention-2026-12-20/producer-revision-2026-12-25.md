# Keep archived public plans verifiable as the catalogue advances

## Scheduled observation

[Run 51795783091](https://github.com/edithatogo/rare-venomics/actions/runs/51795783091)
on `a889d7dd` verified all 36 registered Bronze releases. Its
[reconciliation](https://github.com/edithatogo/rare-venomics/actions/runs/51795783091/artifacts/17852944648)
covered 328 entries, 323 distinct paths and 326 distinct revision and path
pairs. The separate public planning job failed during dry-run bundle validation
with `ValueError`. The [failure receipt](https://github.com/edithatogo/rare-venomics/actions/runs/51795783091/artifacts/17853761808)
contains no publication receipt. The schedule as a whole failed.

## Cause and repair

The trusted verifier could read the publisher's newer catalogue when checking
a historical graph. Replaying the approved [producer run](https://github.com/edithatogo/rare-venomics/actions/runs/50565030576)
against that catalogue reproduced `typed graph source projection differs`.
Using the producer's exact files with the same verifier restored agreement.

The current publisher checks the producer commit and its ancestry, opens a
detached worktree and uses its files as data. The current code validates the
original bundle, regenerates and seals the expected public plan, and compares
the bytes. Immutable readback opens a fresh checkout of that same producer.
Each checkout is removed on success and on validation failure. The live
verifier, allowlist, provider checks, source pins, archive hashes, no-overwrite
rule and private boundary stay in force.

## Reproducing the checks

From the repository root, use the locked publisher environment.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -m unittest discover -s tools/hf-release/tests \
  -p 'test_rare_disease_evidence*.py' -v
```

Both new regressions failed on the old code. All 81 focused tests passed on
the repaired tree, including historical and successor cases. A publisher-only
metadata change preserved the historical archive. Altering the producer
fixture during readback still failed and removed the checkout.

The integrator also replayed the pinned public ZIP locally and checked its
mirror. All 61 producer members and 71 source and notice files passed. Both
ZIP digests matched the previously verified [hosted readback](https://github.com/edithatogo/rare-venomics/actions/runs/51757743265).
The [review record](producer-revision-review-2026-12-25.json) binds the code,
attempts and byte identities.

## Receiving boundary

Require protected checks, receiving-main Strict and the trusted publisher's
matching dry and upload selections with complete immutable readback. Check
the next scheduled run separately. Local replay establishes no remote write,
completeness of original sources or scientific admission. Search, dataset
selection, source registrations, rights and readiness are unchanged.
