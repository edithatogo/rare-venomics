# T03: Cross-disease methylation comparisons

- [Specification](spec.md)
- [Bounded implementation plan](plan.md)
- [Project tracks registry](../../tracks.md)

**Empirical status: `T03.results` remains planned** in
[dependencies.json](../../dependencies.json), gated on `T02.results` and
independent cohort admission. No empirical cross-disease inference has executed.

## Received offline qualification packages

Five non-promoting offline preparation and synthetic-guard work packages have
been received on `main`:

- `WP-NUMERICAL-SYNC-01` (PR #255) — cross-disease numerical synchronization.
- `WP-SYNTHETIC-GUARDS-01` (PR #268) — synthetic guard rails.
- `WP-T03-CROSS-DISEASE-INFERENCE-01` (PR #280; regression guards strengthened
  in PR #346 and PR #347) — cross-disease inference and ontology-ablation
  harness.
- `WP-T03-PROVENANCE-ADAPTER-01` (PR #306) — provenance adapter qualification.
- `WP-T03-SHARED-CONTROL-01` (PR #323) — shared-control overlap qualification.
- `WP-T03-T04-HOSTED-QUAL-01` (PR #357) — hosted T03/T04 qualification workflow
  and shared-control bundle admission checker.

None of these offline harnesses promotes `T03.results`.
