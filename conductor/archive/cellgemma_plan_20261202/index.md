# CellGemma / T06 planning increment — accepted

**Scope:** the three-file planning increment in
[PR #78](https://github.com/edithatogo/rare-venomics/pull/78), accepted on
2 December 2026 (Australia/Brisbane). The [T06
parent](../../tracks/t06-toxin/index.md)
remains scientifically held. This archive does not retrospectively qualify the
separate source-manifest continuation or a future model run.

## Received decision

The [plan](../../../research/cellgemma-t06-plan-2026-12-02.md) retains CellGemma
as
a conditional human expression candidate, with conventional baselines and at
most
one task-matched alternative. It separates the original T06 genotype/mechanistic
requirements from a possible V01 clinical host-injury question. A clinical or
protein-only question skips the CellGemma/quantisation batches. The official
4-bit demo is not treated as an accuracy benchmark or an ordinary hosted-CI
task.
No runtime, workflow, model weight, molecular data or scientific result was
added.

## Observed acceptance evidence

1. Boundary: Base and implementation

   Exact receipt: Base `f51059a5787a5366d27c50a47d0755ed11fc2e49`; head
   `709a0d563aef25531597fd1b48695be83e73d299`; three documentation paths only.

2. Boundary: Independent review

   Exact receipt: Separate read-only source, model/runtime and repository-fit
   reviews completed; their proposed branching, ownership and adaptation
   clarifications were applied. The Amazon Q exact-head review/check found no
   blocking content defect. The plan digest was independently recomputed; its
   64-character length disproved the bot's non-blocking 63-character
   observation.

3. Boundary: PR checks

   Exact receipt: [Strict CI
   46728315283](https://github.com/edithatogo/rare-venomics/actions/runs/46728315283):
   all 34 strict checks passed with zero exit codes in 190.763 seconds;
   privacy/secrets, dependency review and Codecov/patch passed.

4. Boundary: Actual native hook

   Exact receipt: Merge candidate `ab37a1ed1c447cdc99445994867c24b386aad531`;
   replay commit `c2aad010dc15b0db57e3506b441ac7c6839a1cb7`; hook passed on tree
   `49bd609223fa6836b651c1953891ffc19e2f8ec9`. The strict receipt's base
   revision and exactly three staged paths are bound to that tree by the hook
   JSON.

5. Boundary: PR artifact integrity

   Exact receipt: Artifact 15530774551, 258,180 bytes, SHA-256
   `efd355679d85f30c2fd81f6a8a431c33d4a8523acb772be76d13f27aa113c7b9`.
   Downloaded bytes, digest, ZIP CRC and actual hook/strict JSON were checked.

6. Boundary: Receiving main

   Exact receipt: Merge `e2e63531c89cbf5c7344703c12ea8cee85401f3b` has the same
   tested tree. [Strict CI
   46760660261](https://github.com/edithatogo/rare-venomics/actions/runs/46760660261)
   passed. Its exact-revision receipt has no dirty paths, 34 passed zero-exit
   checks, no failed checks and 230.42 seconds elapsed; completed 2026-12-01
   22:40:32 UTC.

7. Boundary: Receiving artifact integrity

   Exact receipt: Artifact 15547907391, 256,254 bytes, SHA-256
   `576bf7ec298c74cb6b201f9d2b3cbdd9b68a51bb16c0fc8fd1d09b2baf056726`.
   Downloaded bytes, digest, ZIP CRC and clean exact-revision strict receipt
   checked.

The [PR body](https://github.com/edithatogo/rare-venomics/pull/78) retains the
review and receiving qualification. The ruleset's required current-base checks
were used without bypass, weakened gates or an added human-approval requirement.
Both strict receipts use Python 3.15.2 and explicitly leave owner-device
acceptance false.

## Remaining work and ownership

The bounded planning increment is complete. The
[three-source
continuation](../../tracks/t06-toxin/feasibility.md#2-december-continuation--three-priority-source-manifests)
has its own metadata receipt and requires separate receiving checks. V01 owns
any eventual clinical
analysis; T06 keeps the conditional host-susceptibility question; T02/V01
priorities
and other owners' PRs are unchanged. No T06 scientific milestone, N1 freeze,
institutional determination, device qualification or model benchmark is
completed
by either the planning document or this archive reconciliation.
