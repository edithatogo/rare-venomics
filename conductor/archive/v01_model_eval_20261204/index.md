# V01 — bounded model-evaluation preparation

This archive receives only the planning, synthetic evaluator, baseline and
offline run-identity increments delivered through
[PR #90](https://github.com/edithatogo/rare-venomics/pull/90).
The earlier intermediate merges #83 and #87 were not main reception.
The actual receiving-main commit is
`9048aa3e18d2bd662e609c3f8cb589f78955919b`, tree
`8b4cd56c1e2b7d0a88b880fcccb51b29e3a4150e`.

## Observed qualification

- Final PR head `377646f10f5ccbf533d4c6ea5091b48f5b01d2cd`,
  base `5079d5fa1bb81e1482a0954d567089231f6d8ef4`.
  [Strict PR
  run](https://github.com/edithatogo/rare-venomics/actions/runs/47316118564),
  artifact 15832912100, SHA-256
  `5d52c836d14e49af6485b5492d179207378416998f06bcf7d1dfdfad88e0a43a`.
  Actual native-hook replay passed on candidate
  `55e18167eccd5d56e7cb755bb873a674e5127a00` and the exact receiving tree.
  34/34 strict checks passed, 169 harness tests passed, 189/189 changed
  executable lines covered. Privacy, dependency and Codecov patch checks passed.
- [Receiving-main
  run](https://github.com/edithatogo/rare-venomics/actions/runs/47320975814),
  artifact 15834172209, SHA-256
  `0b2fd628725f22a91e9d9eede444dfcf2400d104a53f136d71c712a9cd69edc6`.
  Actual 34/34 strict checks, 169 tests and 189/189 patch coverage, matching
  PR source-content digest
  `0f48af9c467f7a24467737f4503f0c866c6f3eccc163ff83adbb80e85a342708`.
  Both ZIPs were actually downloaded, their SHA-256 values matched the
  provider metadata, member names were unique and CRC checks passed.
- Independent Codex review completed with no findings for
  `a6f094052817f5d5f4fc90223dac4c35889d983e`. The final PR head
  incorporated #91. The actual compare of these revisions lists exactly
  nine #91 workflow/verifier/Conductor paths and no changed model-evaluation
  code or plan; the #91 change had separate final-head review and acceptance.
  No separate final-head Codex review of #90 is claimed. Preserve the
  original import/coverage failures and corrected discovery receipt.

## Scope and handoff

The received [portfolio](../../../research/model-portfolio-2026-12-04.md)
and [V01 plan](../../tracks/v01-toxinology/plan.md) own subsequent work.
The existing scorer, literal/structured comparisons and strict JSON
output/run identity bind invented clinical examples; they are not
MedGemma inference, validated semantic extraction or clinical results.
V01.03a/b and the offline identity/output part of .03c are received as
technical preparation only. Reuse the existing run contract; no new
inference framework. Actual checkpoint artifacts, runtime, source use,
independent annotation, N0/N1 and official-device evidence remain held.
The 50-milestone graph retains all parent scientific statuses and the
rare-disease critical path. This bounded archive does not close V01.
