# Receiving deterministic reports and routing observations

## What ran

The two [hosted observations](observations.json) precede this repair.
Their record retains source revisions, digests and expiry times without
copying issue bodies, titles, model inputs or predictions.

- [Routing run 52049612283][routing] failed. Of 11 cases, rules handled
  two, five exceeded the character limit and four reached the model.
  Three of those four hit truncation at 512 tokens. Only one produced
  a valid candidate. Excluding those three would distort coverage.
- [GLiNER run 52052540185][gliner] produced 340 scores for 20 titles
  across 17 labels. The maximum was 0.7752. At the fixed 0.8 threshold
  it abstained on all 19 adjudicated development cases. Exact matches
  were 17 for rules and one for the model, an empty set. One case lacked
  a resolved reference. Keep the threshold and prohibit label writes.

## What changed

After the credentialed fetch ends, the pinned tokenizer measures complete
requests. The report retains over-budget cases separately from character
holds and model errors. Truncation at execution remains a failure.
A matching receipt binds cases, token counts, requests and model identity.
It cannot establish accuracy or independent adjudication.

The deterministic job uses the UTC audit day and the checked-out revision.
It records the historical A08 baseline separately. Review documents for
A01 and A03 must reproduce from the corresponding audits. Both the audit
and triage paths retain held and review reservations, including conflicts
between writers in one package.

## Verification and limits

The integrator ran 102 tests across the five changed modules. Rehearsing
the job commands locally on the reviewed source produced fourteen files.
Readback found 28 advisory findings and zero budget violations. The 61
A03 recorded findings remained visible. Rehearsal IDs were local controls.

Receive only a successful provider job for the expected workflow and
checkout. Compare repository ID, run ID, attempt and UTC audit day with
the provider and verify the downloaded directory on the matching source.

```sh
python scripts/assurance_receipts.py "$AUDIT_DIR" --verify \
  --repository-id "$GITHUB_REPOSITORY_ID" --run-id "$GITHUB_RUN_ID" \
  --run-attempt "$GITHUB_RUN_ATTEMPT" --audit-date "$AUDIT_DATE" \
  --source-revision "$GITHUB_SHA"
```

A failed job can still upload diagnostics. These checks leave the disabled
shared health workflow, external scores, independent routing evaluation
and label precision open. See the [review](review.json) for the source
inventory and attempts to disprove the result.

[routing]: https://github.com/edithatogo/rare-venomics/actions/runs/52049612283
[gliner]: https://github.com/edithatogo/rare-venomics/actions/runs/52052540185
