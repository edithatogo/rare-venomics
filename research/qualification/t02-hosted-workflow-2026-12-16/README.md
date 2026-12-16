# T02 Hosted Workflow Qualification

Date: 16 December 2026.
Work package: `WP-T02-REGIONAL-PATHWAY-01`.
Protocol SHA-256: `86911df6`
(`86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417`).
Promotion state: `promotes_t02_results: false`.

## Scope

This lane adds the hosted GitHub Actions workflow and empirical/qualification
runner for T02 regional Brown DMR and CAMERA pathway inference without
promoting `T02.results`. Independent receiving remains required before any
milestone promotion.

## Exclusive Deliverables

- `scripts/t02_regional_pathway_runner.py`: pure stdlib Python 3.11+ CLI with
  `qualify` and `execute-admitted` subcommands.
- `scripts/tests/test_t02_regional_pathway_runner.py`: offline unit test suite
  covering discovery-only parameter locking and fail-closed negative controls.
- `.github/workflows/t02-regional-pathway.yml`: hardened, SHA-pinned hosted
  workflow supporting `qualify` and `admitted-empirical` dispatch modes.
- `research/qualification/t02-hosted-workflow-2026-12-16/README.md`: this
  qualification summary.

## Execution Modes

- `qualify`: runs T02 method freeze and synthetic calibration into fresh
  `freeze/` and `calibration/` directories, verifies strict RFC 8259 JSON
  without `NaN` or `Infinity` tokens, records SHA-256 digests for every
  emitted file, and writes `qualification-receipt.json`.
- `execute-admitted`: verifies bundle SHA-256, explicit admission flag,
  frozen CpG protocol digest, discovery `GSE97362` (`11+11`) and replication
  `GSE116300` (`9+9`) counts, and finite inputs before execution.

## Discovery-Only Parameter Locking

Empirical AR(1) `rho` and CAMERA mean inter-gene correlation are estimated
strictly from `GSE97362` discovery inputs, clamped to `[0.0, 0.99]`, and
frozen in `frozen-discovery-config.json` before `GSE116300` replication data
is inspected. Brown DMR (`bin_probes_to_regions`, `brown_region_test`) and
CAMERA (`camera_competitive_test`) with full-family Benjamini-Hochberg FDR
then run separately on each cohort, followed by `transfer-receipt.json` and
`execution-manifest.json`.
