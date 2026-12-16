# A07 advisory reranker

The owner authorised this bounded implementation on 17 December 2026.
[The work package][package] owns an optional CPU retrieval experiment under
the existing `A07.operational_maturity` milestone. Its [plan](plan.md) keeps
implementation, real-task evaluation and possible future labels separate.

This directory uses separate paths from the existing T00 assurance
navigation files and [observer PR 367][observer]. That observer owns live
metadata collection and deterministic operational reporting. This package
accepts supplied snapshots and runs development comparisons; it introduces
no second live collector, scheduler or readiness resolver.

- [Qualification and limitations][qualification]
- [Runtime and commands][runtime]
- [Candidate catalogue][catalogue]
- [Existing dependency graph][dependencies]

[package]: ../../work-packages/WP-A07-ADVISORY-RERANKER-01.json
[qualification]: ../../../research/qualification/advisory-reranker-2026-12-17/README.md
[runtime]: ../../../tools/triage-reranker/README.md
[catalogue]: ../../triage-candidates.json
[dependencies]: ../../dependencies.json
[observer]: https://github.com/edithatogo/rare-venomics/pull/367
