# Bronze archive verification

25 December 2026 · WP-T08-MEDALLION-CONTRACTS-01 · T09.complete_dataset_backup

## How it runs

The [trusted publisher](../../../.github/workflows/publish-hf.yml) already runs
on pushes to main, at minute 17 every six hours UTC and through the
`hosted-pipeline` dispatch. It waits for Strict CI on that revision.
The publisher remains the sole writer to `edithatogo/rare-omics-atlas`. It
checks the reviewed inputs at the destination, adds eligible missing files
and verifies them at immutable revisions. Reused releases retain their own
pins. No change to the schedule, OIDC resource, reviewer authority, source
list, rights, search or consumers is part of this increment.

After the immutable inventory, [the reconciler](../../../scripts/bronze_reconcile.py)
checks the local receipts without a network request. Look in the
**Bronze archive** section of the job summary and the artifact named
`bronze-reconciliation-<commit>-<run>-<attempt>`. It contains only
`input-publication.json`, `inventory.json` and
`bronze-reconciliation.json` when all three exist. Retention is requested
for 90 days. Durable data stays at the reviewed Hub revisions. The early
artifact remains available if later processing fails. The existing
14-day pipeline artifact provides a second copy of the available evidence.

Reconciliation and early evidence upload both run after a failed transfer
when the environment is ready. Each has an independent outcome. The final
gate fails for a failed or skipped reconciliation or artifact upload after
allowing independent work to finish. A missing receipt produces a held report
whenever the receipt directory is writable. The summary and final status do
not turn a failed transfer into a success.

## Reading the evidence

- `registered_status` covers the current input plan. A release earns credit
  only if publication and inventory both pass. The top-level `status` also
  requires consistent source registers. Held releases include the failing
  stage and a bounded disposition. Duplicate rows cannot win by order.
- The top-level totals include supporting metadata and releases used across
  layers. The `bronze` object counts only manifest paths under `bronze/`.
  Repeated entries at the same immutable revision and path count once.
  Conflicting sizes or hashes there invalidate the evidence. A path reused at
  two revisions counts twice. Generated transfer controls are verified
  separately from the manifest-entry denominator.
- `publication_start_revision` precedes transfers. Each release retains the
  publication or reuse revision separately from its inventory revision.
  A new addition cannot be read back at its unchanged parent. Earlier
  provenance reused during a repair depends on the publisher's immutable
  parent validation. Reconciliation does not reconstruct historical bytes
  or infer ancestry between arbitrary Hub commits.
- `coverage` reconciles the current dispositions, rights pointers, fixed
  register and reviewed reference pins. These populations overlap.
  An additional link is a link to a verified release. It gives no independent
  evidence that all files from that source are present. The additional
  register has no separately frozen size. Unknown totals stay null.
  Rights holds, conditional links, partial inventories and metadata-only
  records stay visible. Only an independently reviewed change to the
  relevant authority can resolve them. No private readback was performed.
- `whole_archive_complete` and `scientific_admission` stay false. Transfer
  success cannot close the parent milestone.

## Receiving checks

[Replay evidence](replay.json) records the exact GitHub artifact digests,
source revisions, receipt hashes and aggregate results. The pre-integration run
[51739791095](https://github.com/edithatogo/rare-venomics/actions/runs/51739791095)
verified 48 input releases. Under `bronze/`, 35 releases contained 325
entries at 320 paths, representing 323 immutable objects and 51,244,843,538
bytes. Four of 18 fixed sources had partial coverage, 13 awaited inventory and
one had a rights hold. All 18 whole-source totals remained unknown.
The base advanced through PR 472 with the same Bronze input and registry
hashes. The receiving run must still be checked on its own revision.
[50469859169](https://github.com/edithatogo/rare-venomics/actions/runs/50469859169)
also exercised a new publication. For that earlier run only the unchanged
release contract was replayed. Its backup register differed from the base.

The separate scheduled [public planning receiver](../rd-hub-retention-2026-12-20/README.md)
failed bundle validation on
[51737574808](https://github.com/edithatogo/rare-venomics/actions/runs/51737574808).
[PR 472](https://github.com/edithatogo/rare-venomics/pull/472) repaired the
receiver's handling of canonical run identifiers before this integration.
That repair is part of the base. The Bronze change leaves that receiver and
its public planning selection unchanged.

For a fresh hosted run, verify the GitHub artifact digest and the exact main
commit and attempt before comparing receipts. The two publisher receipts
bind the source and plan. GitHub supplies the run and attempt identity.
To reproduce the report in a clean checkout of that same revision, place
copies of just the two supporting receipts in an empty temporary directory
outside the checkout. Keep the original artifact intact.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/bronze_reconcile.py --receipts "$RECEIPTS" \
  --source-revision "$SOURCE_REVISION" --run-id "$RUN_ID" --run-attempt "$RUN_ATTEMPT"
```

A held result exits with status 1. Compare the source, manifest and receipt
digests, the named release and its publication and inventory stages. Keep
the failed attempt. Use the same trusted route for a retry after the cause
is resolved. No local source acquisition or manual Hub writes are required.

## Review and limits

Three independent read-only agent contexts reviewed the engineering changes.
R02 checked denominators and conflicting evidence. R05 checked publisher
integration and failure isolation. R06 checked revision identity and duplicate
accounting. The first review found that a metadata pointer could refer to
an unrelated release, contradictory evidence could pass, and an early artifact
failure could suppress independent work. Each affected reviewer verified
the repair. The [panel receipt](review.json) retains the findings, other
corrections, tests and exact implementation hashes.

Synthetic tests and replay of earlier hosted receipts establish verifier
behavior. Receiving the implementation requires the installed hook, current
protected checks, tree comparison and the new main run. Keep those observations
with the PR and Actions run. Search, source decisions, clinical interpretation,
novelty, analysis and device acceptance are outside this engineering review.
