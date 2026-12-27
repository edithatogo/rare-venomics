# Advisory search over long work packages

The [earlier preparation][first] for [PR 506][pr] stopped before
ranking. The objective and acceptance entries together reached 16,763
characters. Editing that record restored the [current run][second] at
15,551 characters. A valid new work package can cross the same bound.

Advisory preparation checks the entire record before selecting text.
It keeps the complete objective and the longest suffix of complete
acceptance entries that fits in 16,000 characters. Original order and
line breaks are preserved. The request and final report expose
`package_views` keyed by package identifier for shortened records,
including those outside a shortlist. Each value gives
`omitted_prefix_entries` and `acceptance_entries`. The corresponding
dense document carries the same counts in `advisory_view`. These
counts supply no ranking tokens.

On the earlier source this keeps entries 4 through 53. Readers should
check the full package at the recorded path and digest. Earlier terms
may be absent from search, and later position implies no priority.
A change to any omitted text invalidates prior receipts. The original
byte and field limits still apply. Full text must fit the separate
32,000-character document limit. Standalone dense search continues
to use the complete document.

## Verification

[Local comparisons](qualification.json) cover both revisions, including
the prior failure. All 121 documents in the shorter revision match the
full corpus. Both advisory entry points also agree when only packages
are available. The [frozen panel][panel] replays with its original
inventory, saved embeddings and scores. No new model was run for these
local checks. Ranking quality for shortened inputs remains unknown.

Run the offline tests from the repository root with the pinned project
Python environment.

```sh
python -m unittest scripts/tests/test_advisory_triage.py \
  scripts/tests/test_dense_retrieval.py \
  scripts/tests/test_advisory_public_snapshot.py \
  scripts/tests/test_advisory_reference_evaluation.py \
  scripts/tests/test_advisory_reranker.py scripts/tests/test_dense_encoder.py \
  scripts/tests/test_triage_observer.py
```

See the [independent review](review.json) for the earlier defects and
repairs. Keep the lexical default, deterministic rule priority, no-action
policy and human review requirements.

[first]: https://github.com/edithatogo/rare-venomics/actions/runs/52076780902
[second]: https://github.com/edithatogo/rare-venomics/actions/runs/52077942358
[pr]: https://github.com/edithatogo/rare-venomics/pull/506
[panel]: ../advisory-public-2026-12-27/decision.md

## Informational labels

Both catalogues use seven of the 17 [observer policy][policy] terms.
The [test][terms-test] checks every label candidate and precedent tag in
the current catalogue and in the frozen panel. A label candidate must
have an observer-approved term. The policy remains observation-only.

At 08:23 UTC on 27 December the repository had four configured labels.
None matched the seven catalogue terms. The deterministic Renovate
description `dependencies` stays outside the candidate vocabulary.
The observer uses `kind:dependencies` for dependency-related titles.
Their assignment rules differ. Neither description authorizes a label
change, and action labels stay outside both catalogues.

The [comparison](qualification.json) lists the source digests, approved
subset, unused policy terms and observed names. No label was created or
applied. Per-label calibration and independent writer review remain open.

[policy]: ../../../conductor/triage-policy.json
[terms-test]: ../../../scripts/tests/test_triage_observer.py
