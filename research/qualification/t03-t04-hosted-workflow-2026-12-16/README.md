# T03-T04 Hosted Qualification Workflow

Date: 16 December 2026.
Work package: `WP-T03-T04-HOSTED-QUALIFICATION-01`.
Promotion state: `promotes_t03_results: false`,
`promotes_t04_results: false`,
`promotes_scientific_milestone: false`.

## Scope

This qualification lane adds a deterministic pure-stdlib CLI runner and a
hardened, SHA-pinned GitHub Actions workflow covering the T03 and T04 offline
method-qualification suites:

- T03 (`t03`): cross-disease inference (`t03_cross_disease_inference.py`),
  cohort provenance adapter (`t03_provenance_adapter.py`), and shared-control
  joint contrasts (`t03_shared_control_contrasts.py`).
- T04 (`t04`): hierarchical calibration (`t04_hierarchical_calibration.py`),
  incremental refit sensitivity (`t04_incremental_refit_sensitivity.py`),
  negative-transfer guard (`t04_negative_transfer_guard.py`), SBC gradient
  audit (`t04_sbc_gradient_audit.py`), and derivative/HMC audit
  (`t04_derivative_hmc_audit.py`).

## Exclusive Deliverables

- `scripts/t03_t04_qualification_runner.py`: pure Python 3.11+ stdlib CLI
  with `qualify` and `admitted-bundle-check` subcommands.
- `scripts/tests/test_t03_t04_qualification_runner.py`: offline unit test
  suite covering qualification execution, numerical outcome assertions,
  strict JSON parsing, non-promotion enforcement, and admitted-bundle
  guardrails.
- `.github/workflows/t03-t04-qualification.yml`: hardened, SHA-pinned hosted
  workflow supporting `push`, `pull_request`, and `workflow_dispatch`.
- `research/qualification/t03-t04-hosted-workflow-2026-12-16/README.md`: this
  qualification summary.

## CLI Commands

Run all T03 and T04 offline qualification stages into a fresh directory:

```bash
PYTHONWARNINGS=error python3 scripts/t03_t04_qualification_runner.py \
  qualify --output-dir /tmp/t03-t04-out --suite all
```

Run a single track (`t03` or `t04`):

```bash
PYTHONWARNINGS=error python3 scripts/t03_t04_qualification_runner.py \
  qualify --output-dir /tmp/t03-out --suite t03
```

Verify a candidate public cohort bundle manifest before downstream execution:

```bash
PYTHONWARNINGS=error python3 scripts/t03_t04_qualification_runner.py \
  admitted-bundle-check \
  --manifest path/to/manifest.json \
  --expected-sha256 "<64-hex-sha256>" \
  --output-dir /tmp/t03-t04-bundle-check
```

## Non-Promotion Boundary

Every stage artifact emitted under `qualify` is parsed as strict RFC 8259
JSON (`allow_nan=False`, rejecting `NaN`, `Infinity`, and `-Infinity`),
audited for stage-specific numerical and invariant pass predicates (including
`all_checks_passed`, per-regime `refit_invariance_passed`, and negative-
transfer trap checks), and recursively checked so any promotion flag must be
strictly `false`. The aggregated receipt
(`t03-t04-qualification-receipt.json`) records SHA-256 digests, byte sizes,
exit codes, and runtimes while fixing `promotes_t03_results: false`,
`promotes_t04_results: false`, and `promotes_scientific_milestone: false`.
Independent receiving remains required before any milestone promotion.

## Data-Rights and Shared-Control Guardrails

The `admitted-bundle-check` subcommand fails closed and writes
`t03-t04-admitted-bundle-receipt.json` on both acceptance and rejection:

- Enforces a 64-character hexadecimal SHA-256 digest match on the manifest.
- Enforces strict RFC 8259 JSON parsing without non-finite numeric constants.
- Enforces public-only data rights across manifest and cohort fields,
  rejecting restricted, controlled, clinical, private, or dbGaP/EGA entries.
- Requires a non-empty `protocol_hash` and a non-empty `cohorts` list with
  unique `cohort_id`, `platform`, and `tissue` metadata.
- Detects overlapping `control_sample_ids` across all distinct cohort pairs
  (including same-disease cohorts), records every pair in
  `shared_control_pairs`, and rejects unguarded shared controls unless an
  explicit covariance-aware shared-control guard is set.
