# T05, V01, and V02 Hosted Qualification Workflow

Date: 16 December 2026.
Work package: `WP-T05-V01-V02-HOSTED-QUALIFICATION-01`.
Base revision: `1d522fd257af9602996a8298ee73da4034fbba69`.
Promotion state: `promotes_t05_results: false`, `promotes_v01_results: false`,
`promotes_v02_results: false`, `promotes_scientific_milestone: false`.

## Scope

This lane provides a deterministic hosted GitHub Actions workflow and pure
Python 3.11+ standard-library runner covering the T05, V01, and V02 offline
qualification suites without promoting any scientific milestone or admitting
private clinical records.

## Exclusive Deliverables

- `scripts/t05_v01_v02_qualification_runner.py`: pure stdlib CLI implementing
  the `qualify` and `check-manifest` subcommands under strict RFC 8259 JSON
  serialization and parsing.
- `scripts/tests/test_t05_v01_v02_qualification_runner.py`: unit test suite
  covering happy paths, fail-closed subprocess errors, non-finite JSON
  rejection, promotion-flag guards, and manifest data-rights checks.
- `.github/workflows/t05-v01-v02-qualification.yml`: hardened, SHA-pinned
  GitHub Actions workflow supporting `push`, `pull_request`, and
  `workflow_dispatch` execution with `umask 077` and `PYTHONWARNINGS=error`.
- `research/qualification/t05-v01-v02-hosted-workflow-2026-12-16/README.md`:
  this qualification summary.

## Qualification Stages

Suite `t05` executes four deterministic offline stages:

- `t05_cross_modal_baselines` (`scripts/t05_cross_modal_baselines.py`)
- `t05_regulatory_structure_eval` (`scripts/t05_regulatory_structure_eval.py`)
- `t05_e6_escalation_gate` (`scripts/t05_e6_escalation_gate.py`)
- `t05_n2_incremental_info` (`scripts/t05_n2_incremental_info.py`)

Suite `v01_v02` executes five deterministic offline stages:

- `v01_extraction_successor_gate` (`scripts/v01_extraction_successor_gate.py`)
- `v01_therapeutic_evidence_synthesis`
  (`scripts/v01_therapeutic_evidence_synthesis.py`)
- `v01_v02_concordance_audit` (`scripts/v01_v02_concordance_audit.py`)
- `v01_source_metadata_audit` (`scripts/v01_source_metadata_audit.py`)
- `v02_irukandji_feasibility` (`scripts/v02_irukandji_feasibility.py`)

Suite `all` runs all nine stages sequentially in isolated subprocesses, checks
strict RFC 8259 JSON parsing on every emitted JSON artifact, verifies that
every `promotes_*` boolean field is `false`, records SHA-256 digests and byte
sizes, and writes `t05-v01-v02-qualification-receipt.json`.

## Manifest Gate

The `check-manifest` subcommand enforces SHA-256 verification, strict RFC 8259
JSON parsing, explicit `t05`/`v01`/`v02` track scope, public-only data rights
(rejecting private clinical narratives, patient-level records, and restricted
human data), and explicit source license and provenance metadata before writing
`t05-v01-v02-manifest-receipt.json`.
