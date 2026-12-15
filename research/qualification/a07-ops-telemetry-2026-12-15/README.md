# A07 Operational Budget and Run-Snapshot Telemetry Audit

Base revision: `c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2`.
Work package: `WP-A07-OPS-TELEMETRY-01`.
Milestone: `A07.operational_maturity`.
Observed date: `2026-12-15`.

This qualification bundle records an offline workflow operational-budget
audit and captured GitHub Actions run-snapshot telemetry analysis. It
preserves the A07 honesty boundary: `promotes_a07` is `false`,
`admits_real_cohorts` is `false`, `timestamp_proxy_is_not_mttr` is `true`,
and `timestamp_proxy_is_not_queue_cpu` is `true`.

## Artifacts

- [receipt.json](receipt.json): deterministic audit receipt bound to base
  `main` and the captured 302-run Actions snapshot.
- [review.json](review.json): offline self-verification record with file
  SHA-256 digests, branch coverage, and negative controls.
- [a07_ops_telemetry_audit.py](../../../scripts/a07_ops_telemetry_audit.py):
  pure Python 3.11 standard-library auditor and CLI.

## Workflow Operational-Budget Summary

Audit over all 36 tracked workflow files (64 jobs total):

| Metric | Observed | Policy Limit | Violations |
| --- | ---: | ---: | ---: |
| Jobs with `timeout-minutes` | 63 | 120 min | 0 |
| Reusable workflow call jobs | 1 | n/a | 0 |
| Artifact upload steps | 53 | 90 days | 0 |
| Scheduled cron expressions | 4 | 0 UTC overlap | 0 |
| Workflows with concurrency | 16 / 36 | advisory | 20 |

Observed timeout range is 5 to 90 minutes. Artifact retention counts are
14 days (43 steps), 30 days (8 steps), and 90 days (2 steps). Runner
inventory covers 60 `ubuntu-24.04` jobs, 1 `ubuntu-latest` job
(`scorecard.yml`), 2 dynamic `self-hosted` jobs (`local-qualification.yml`
and `publish-hf.yml`), and 1 reusable workflow call
(`repository-assurance.yml`).

Scheduled UTC cron slots (zero collisions across workflows):

- `ci.yml`: `43 3 * * 1` (Monday 03:43 UTC)
- `publish-hf.yml`: `17 */6 * * *` (00:17, 06:17, 12:17, 18:17 UTC)
- `repository-assurance.yml`: `31 4 * * 1` (Monday 04:31 UTC)
- `scorecard.yml`: `23 19 * * 1` (Monday 19:23 UTC)

## Captured Run-Snapshot Telemetry Summary

Input: `operations-input.json` (302 main-push runs across 14 workflow
families; 271 success, 21 failure, 9 cancelled, 1 skipped).

| Workflow | Runs | Ok | Fail | p50 (s) | p95 (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ci.yml` | 183 | 169 | 5 | 310.0 | 727.0 |
| `repository-assurance.yml` | 24 | 8 | 16 | 42.0 | 50.0 |
| `scorecard.yml` | 24 | 24 | 0 | 45.5 | 52.0 |
| `publish-hf.yml` | 21 | 21 | 0 | 479.0 | 887.0 |
| `native-reference.yml` | 10 | 10 | 0 | 1411.5 | 1927.0 |

Recovery-interval proxies are observed in `ci.yml` (4 pairs; p50 13668.0s,
p95 52714.0s) and `repository-assurance.yml` (1 pair; 65794.0s). All
elapsed and recovery metrics are completion-timestamp upper bounds and
proxies, not runner CPU usage, billing, or incident-confirmed MTTR.

## Deterministic Reproduction

Run against a clean target path (existing output files are refused unless
`--overwrite` is passed):

```sh
SNAP=research/qualification/assurance-2026-12-11/operations-input.json
python3 scripts/a07_ops_telemetry_audit.py \
  --repo-root . \
  --snapshot "$SNAP" \
  --source-revision c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2 \
  --output /tmp/a07-ops-telemetry-receipt.json
```

## Honesty Boundary and Non-Goals

- Offline read-only audit; no live GitHub API calls or repository writes.
- `timestamp_proxy_is_not_mttr: true` and
  `timestamp_proxy_is_not_queue_cpu: true` are asserted in every receipt.
- `promotes_a07: false` and `admits_real_cohorts: false`; this work
  package does not alter `conductor/dependencies.json` or `tracks.md`.
