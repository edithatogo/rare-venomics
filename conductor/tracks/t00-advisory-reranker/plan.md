# Advisory reranker delivery plan

This plan belongs to [WP-A07-ADVISORY-RERANKER-01][package] and the existing
`A07.operational_maturity` milestone. Checkboxes record this bounded delivery;
[dependencies.json][dependencies] remains the sole readiness record.

## Phase 1: bounded implementation and development comparison

- [ ] Receive strict snapshot validation and deterministic metadata, identifier
  and active-path matching; retain historical packages as contextual matches.
- [ ] Receive reviewed label/runbook descriptions and lexical retrieval.
- [ ] Receive an isolated, immutable MiniLM ONNX CPU runtime and its full
  hash-locked dependencies, with complete request/score binding.
- [ ] Compare the same candidates on declared development cases, including
  negative cases, explicit package routing, source provenance and no-action
  contracts. Record actual resource use and truncation.
- [ ] Resolve independent engineering findings; pass native-hook replay,
  current hosted checks and receiving-main verification.

Source is implemented in the candidate. These acceptance boxes stay open
until their corresponding integrated execution evidence is observed. Earlier
local tests do not qualify subsequently changed source.

The workflow runs committed synthetic cases on relevant PR/push changes and
manual dispatch. It does not process newly opened live issues. The standalone
CLI accepts separately reviewed current-text snapshots for future evaluation.

## Phase 2: real-task qualification

- [ ] Assemble eligible historical issue, PR and CI cases; independently
  adjudicate relevant packages, labels and contexts, retaining ambiguity.
- [ ] Freeze grouped, temporal development/calibration/held-out splits.
- [ ] Compare rules/lexical retrieval and MiniLM; qualify a ModernBERT
  comparator separately if the added cost is justified.
- [ ] Measure retrieval recall, ranking quality, false suggestions, abstention,
  maintainer corrections and CPU resources with explicit denominators.
- [ ] Decide whether the model adds enough value to retain.

Synthetic controls qualify contracts. They cannot complete this phase.
Current repository issue counts are too small for a broad issue-classification
accuracy claim. Prefer existing observer/context components for real inputs.

## Phase 3: optional informational labels

- [ ] Proceed only after independently held-out results and per-label
  calibration support the intended precision/coverage trade-off.
- [ ] Qualify a narrow writer with allowlist, current-version checks,
  idempotence and maintainer override.
- [ ] Reconcile the same label vocabulary with the observer's policy.

This package creates no label writer. Model scores grant no authority to
dispatch agents, execute playbooks, close issues, merge, change readiness or
admit scientific data. Existing deterministic policy remains authoritative.

[package]: ../../work-packages/WP-A07-ADVISORY-RERANKER-01.json
[dependencies]: ../../dependencies.json
