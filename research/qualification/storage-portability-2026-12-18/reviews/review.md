# Independent portability review

18 December 2026. Source checkpoint
`65522a0eff70d2c639aee93b93cb1ee1c3f1025d`, tree
`340596fe7f0448b5d3878ce4e1502a1a0f0cdce6`.

**Accept the bounded local synthetic export qualification. Repository delivery
remains contingent on the actual native-hook, hosted and receiving-main gates.**

Two independent agent contexts inspected source and evidence. They did not
implement the harness or rerun its experiments. The root integrator executed the
recorded checks; the implementation contributor is not counted as a reviewer.
Exact source and evidence identities, roles, findings and limitations are in
[review.json](review.json).

## R05: implementation and execution

`/root/storage_replay_review` inspected the exact harness and pinned Iceberg
projection behavior, then independently inspected the actual results. All four
native fixtures, eight relocated states and 17 expected rejection controls pass.
The reviewer recomputed eight manifest/source bindings and all 16 payload
size/digest pairs. All eight additional PyArrow-only outputs match the first
reader outputs.

The participant-edit control preserves eligible identities and recomputes file
and manifest hashes, but fails the complete-row check. Physical-schema checks
precede conversion; null/string QC and a null-typed annotation are rejected.
Every control has the intended terminal error and empty success output.

Original and current states both select 200 assays, but their complete rows and
ordered identifiers differ. The evolved Parquet source is its separate
annotation file. The Iceberg original read projects its recorded schema; the
current read retains the schema-only annotation change. These distinctions are
implemented explicitly.

## R06: governance and preservation

`/root/medallion_audit` independently checked the current-main ownership,
unchanged-baseline failures, documentation and evidence bindings. All 28 prior
storage evidence entries and six prior acceptance criteria remain unchanged.
All 27 files in the original qualification folder are byte-identical. The
package count stays at 100.

Exactly two metadata reservations transfer serially. RD retains its active
status, other reservations and unresolved scope. Canonical milestones,
production code and dependencies, publisher, workflows and spelling controls
remain unchanged. The failed local baseline remains a failure.

## Interpretation boundary

The evidence supports ordinary-file readback of the invented assay/QC states in
the observed runtime. The logical export schemas do not preserve arbitrary
native types, Iceberg field IDs or entire catalogues. Native paths were
temporarily renamed and restored. Catalogue reconstruction, expiry retention,
crash durability, distributed writers, molecular arrays, performance superiority
and scientific admission remain outside this qualification.

R01-R04 scientific evaluations are not applicable to this engineering increment;
they are not reported as passes. The source-checkpoint delivery hold is resolved
only by later actual receiving evidence, not by this local review.
