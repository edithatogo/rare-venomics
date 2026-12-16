# T06 PGx Hosted Workflow Qualification

Date: 16 December 2026.
Promotion state: `promotes_t06_results: false`,
`promotes_scientific_milestone: false`.
Safety governance: Issue #117 hard prohibitions enforced on all modes.

## Scope and Disjoint Ownership

This lane adds a hosted GitHub Actions workflow and deterministic pure-stdlib
Python 3.11+ CLI runner covering five disjoint T06 PGx qualification scripts:

- `scripts/t06_pgx_replay_qc.py` (`replay_qc` suite)
- `scripts/t06_complement_pgx_contract.py` (`contracts` suite)
- `scripts/t06_genotype_toxin_contract.py` (`contracts` suite)
- `scripts/t06_kinetic_identifiability.py` (`identifiability` suite)
- `scripts/t06_susceptibility_feasibility.py` (`identifiability` suite)

This lane is 100% disjoint from open PR #352. It does not touch, reference, or
execute `scripts/t06_toxicology_reference_audit.py` or any file under
`research/qualification/t06-vit-and-toxicology-reference-2026-12-13/`.

## Exclusive Deliverables

- `scripts/t06_pgx_qualification_runner.py`: pure-stdlib Python 3.11+ CLI with
  `qualify` and `admitted-aggregate-check` subcommands.
- `scripts/tests/test_t06_pgx_qualification_runner.py`: offline unit tests
  verifying all suites, strict RFC 8259 JSON handling, failure modes, and
  Issue #117 hard rejections.
- `.github/workflows/t06-pgx-qualification.yml`: SHA-pinned, hardened GitHub
  Actions workflow supporting `push`, `pull_request`, and `workflow_dispatch`.
- `research/qualification/t06-pgx-hosted-workflow-2026-12-16/README.md`: this
  qualification summary.

## Execution Modes

- `qualify`: runs the selected suite (`all`, `replay_qc`, `contracts`, or
  `identifiability`) into isolated stage subdirectories, validates strict
  RFC 8259 JSON across all emitted JSON files (rejecting `NaN`, `Infinity`,
  and `-Infinity`), verifies each stage's authoritative pass flags
  (`all_checks_passed`, `all_controls_passed`, `audit_passed`, `all_passed`,
  `passed`), asserts all `promotes_*` flags are `false`, verifies Issue #117
  safety posture, records SHA-256 digests and byte lengths, and emits
  `t06-pgx-qualification-receipt.json`.
- `admitted-aggregate-check`: verifies the expected 64-character SHA-256 hex
  digest, strict RFC 8259 JSON structure, and a closed aggregate manifest
  allowlist backed by `t06_genotype_toxin_contract.enforce_issue117_safety_gate`
  before emitting `t06-pgx-admitted-aggregate-receipt.json`.

## Issue #117 Safety Prohibitions

Every receipt records and enforces the following safety posture:

- `personal_genotype_upload_prohibited: true`: rejects any non-aggregate
  `record_level`, any field outside the closed aggregate allowlist (including
  `people` or per-person diplotypes), and any individual, patient, or personal
  genotype markers.
- `clinical_advice_prohibited: true`: rejects any clinical dosing,
  prescribing, or diagnostic recommendation flags, fields, or scope strings.
- `toxin_activity_prediction_prohibited: true`: rejects any toxin activity,
  binding, or potency prediction and generative-design flags, fields, or scope
  strings.
- Non-public or restricted human access classes are rejected fail-closed; only
  `public` and `public_aggregate` access classes are eligible for admission.
