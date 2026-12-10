# T06 — N1 preparation and synthetic qualification

Accepted in [PR #81](https://github.com/edithatogo/rare-venomics/pull/81) at
receiving commit `4126bb274c64bb4373b01d4e07c10581cc890fd5`, tree
`03bfd4efa26437f575314152d584cf25418b8dad`. This archives **preparation only**,
not the active T06 parent or a scientific result.

- [Final PR strict
  verification](https://github.com/edithatogo/rare-venomics/actions/runs/46825032137):
  34 checks and actual native hook passed; required privacy/dependency checks
  and 95.60% provider patch coverage passed. Artifact 15577599241.
- [Receiving-main strict
  verification](https://github.com/edithatogo/rare-venomics/actions/runs/46826648367):
  34 checks passed; no dirty paths. Artifact 15579210497.
- [Receiving-main synthetic
  qualification](https://github.com/edithatogo/rare-venomics/actions/runs/46826648250):
  R 4.5.2, positive assertions and 40 rejection cases passed. Artifact
  15578640042.

These are retained observations from the accepted PR (including actual artifact
inspection), not a newly executed replay. See the PR for exact hashes and the
[preparation
receipt](../../../research/qualification/t06-n1-preparation-2026-12-02.json) for
local failures and the reviewed interruption fix.

Ponytail decision: reuse the existing implementation and trusted manual
workflow; no new dependencies, workflows or model runtime. The [active T06
plan](../../tracks/t06-toxin/plan.md) owns the remaining execution and
governance status. N1 freeze, owner-device qualification and scientific
admission remain open.
