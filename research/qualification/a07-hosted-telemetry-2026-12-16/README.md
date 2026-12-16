# A07 Hosted Operational Telemetry Monitor

Assessment date: `2026-12-16`.
Work package: `WP-A07-HOSTED-TELEMETRY-01`.
Milestone: `A07.operational_maturity`.

This bundle delivers a pure-stdlib workflow-health and operational
telemetry monitor CLI together with a hardened GitHub Actions workflow.
It preserves the strict non-promotion boundary: `promotes_a07` is
`false` and `promotes_scientific_milestone` is `false`.

## Deliverables

- [scripts/a07_workflow_health_monitor.py][monitor-cli]: pure Python
  3.11+ stdlib CLI implementing `audit-workflows` and `triage-snapshot`.
- [scripts/tests/test_a07_workflow_health_monitor.py][monitor-tests]:
  offline unit test suite with strict branch coverage.
- [.github/workflows/a07-operational-telemetry.yml][hosted-wf]: hosted
  workflow triggered on workflow/script changes, weekly Monday 04:30
  UTC schedule, and manual `workflow_dispatch`.

## Static Workflow Security and Hygiene Audit

The `audit-workflows` subcommand inspects every `.github/workflows/*.yml`
file and executes [scripts/a07_ops_telemetry_audit.py][a07-audit] in an
isolated subprocess when present:

- Hard violations (fail `--check`): external `uses:` references not
  pinned to a 40-character lowercase hex commit SHA, missing top-level
  `permissions:` or `permissions: write-all`, and direct unsafe
  `${{ inputs.* }}` or pull-request title/body/head-ref interpolation
  inside `run:` shell blocks.
- Advisory gaps (recorded without false-failing legacy compliant
  workflows): jobs without `step-security/harden-runner`,
  `actions/checkout` steps without `persist-credentials: false`, and
  bounded static-literal `inputs.*` ternaries inside `run:` blocks.
- Authoritative budget gate: parses the emitted A07 telemetry receipt
  strictly (RFC 8259, rejecting `NaN` and `Infinity`) and asserts zero
  budget, timeout, retention, and cron UTC collisions alongside intact
  honesty flags even if the subprocess exits with status 0.

## Deterministic Run-Snapshot Triage

The `triage-snapshot` subcommand verifies a 64-hex SHA-256 digest and
strict RFC 8259 JSON payload containing `reference_utc` and `workflows`
entries, then classifies every workflow into `green`, `never_run`,
`stale_failure` (older than `--stale-days`, default 2),
`active_failure`, or `in_progress`. Fleet health rates and receipts are
written to `a07-snapshot-triage-receipt.json`; passing
`--fail-on-active-failure` exits non-zero if any active failure exists.

## Deterministic Reproduction

```sh
PYTHONWARNINGS=error python3 scripts/a07_workflow_health_monitor.py \
  audit-workflows \
  --repo-root . \
  --output-dir /tmp/a07-workflow-health-out \
  --check
```

[monitor-cli]: ../../../scripts/a07_workflow_health_monitor.py
[monitor-tests]: ../../../scripts/tests/test_a07_workflow_health_monitor.py
[hosted-wf]: ../../../.github/workflows/a07-operational-telemetry.yml
[a07-audit]: ../../../scripts/a07_ops_telemetry_audit.py
