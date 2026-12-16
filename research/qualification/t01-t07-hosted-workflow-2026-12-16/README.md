# T01-T07 Hosted Qualification Workflow

Date: 16 December 2026.
Work package: `WP-T01-T07-HOSTED-QUALIFICATION-01`.
Promotion state: `promotes_t01_results: false`,
`promotes_t07_results: false`,
`promotes_scientific_milestone: false`.

## Scope

This qualification lane provides a deterministic pure-stdlib CLI runner and a
hardened, SHA-pinned GitHub Actions workflow covering the remaining offline
T01 and T07 qualification suites:

- T01 (`t01`): multi-disease intake and ontology crosswalk qualification
  (`t01_multidisease_intake.py`).
- T07 (`t07`): cross-backend summary parity (`t07_backend_parity_audit.py`),
  moderated inference parity (`t07_inference_parity_audit.py`), and SeSAMe
  parity plus SRS-09/SRS-10 accounting (`t07_sesame_parity_audit.py`).

## Exclusive Deliverables

- `scripts/t01_t07_qualification_runner.py`: pure Python 3.11+ stdlib CLI
  with `qualify` and `check-intake-manifest` subcommands.
- `scripts/tests/test_t01_t07_qualification_runner.py`: unit test suite
  covering real T01/T07 execution, authoritative stage outcome validation,
  caller-relative paths, strict RFC 8259 JSON, non-promotion enforcement,
  and cohort intake-manifest guardrails.
- `.github/workflows/t01-t07-qualification.yml`: hardened, SHA-pinned hosted
  workflow supporting `push`, `pull_request`, and `workflow_dispatch`.
- `research/qualification/t01-t07-hosted-workflow-2026-12-16/README.md`: this
  qualification summary.

## CLI Commands

Run all T01 and T07 offline qualification stages into a fresh directory:

```bash
PYTHONWARNINGS=error python3 scripts/t01_t07_qualification_runner.py \
  qualify --output-dir /tmp/t01-t07-out --suite all
```

Run a single track (`t01` or `t07`):

```bash
PYTHONWARNINGS=error python3 scripts/t01_t07_qualification_runner.py \
  qualify --output-dir /tmp/t01-out --suite t01
```

Check a candidate cohort intake manifest before hosted execution:

```bash
PYTHONWARNINGS=error python3 scripts/t01_t07_qualification_runner.py \
  check-intake-manifest \
  --manifest path/to/manifest.json \
  --expected-sha256 "<64-hex-sha256>" \
  --output-dir /tmp/t01-t07-manifest-check
```

## Non-Promotion Boundary

Every JSON artifact emitted under `qualify` is parsed with strict RFC 8259
JSON (`allow_nan=False`, rejecting `NaN`, `Infinity`, and `-Infinity`),
checked against stage-specific authoritative pass predicates
(`all_checks_passed`, `qualification_passed`, `audit_passed`, per-scenario
dispositions, review digests, and nested control groups), and recursively
scanned so every promotion flag is strictly `false`. The aggregated receipt
(`t01-t07-qualification-receipt.json`) records SHA-256 digests, byte sizes,
exit codes, and runtimes while fixing `promotes_t01_results: false`,
`promotes_t07_results: false`, and `promotes_scientific_milestone: false`.
Independent receiving remains required before any milestone promotion.

## Intake-Manifest Data-Rights and Shared-Control Guardrails

The `check-intake-manifest` subcommand fails closed and writes
`t01-t07-intake-manifest-receipt.json` on both acceptance and rejection:

- Resolves `--manifest` and `--output-dir` relative to caller CWD after
  rejecting symlinks and before any directory creation or subprocess call.
- Enforces a 64-character hexadecimal SHA-256 digest match on the manifest
  and strict RFC 8259 JSON parsing without non-finite numeric constants.
- Enforces a closed manifest and cohort schema with `schema_version: 1`, a
  64-character hexadecimal `protocol_sha256`, and unique `cohort_id` records.
- Enforces public-only data rights and an affirmative open SPDX license
  allowlist or reviewed `source_rights_decision`, rejecting `NOASSERTION`,
  `LicenseRef-NonRedistributable`, restricted, clinical, and private cohorts.
- Detects overlapping `control_sample_ids` across all distinct cohort pairs
  regardless of disease equality, records each pair in
  `shared_control_pairs`, and rejects unguarded overlaps unless an explicit
  covariance-aware guard (`shared_control_guard` plus method) is declared.
