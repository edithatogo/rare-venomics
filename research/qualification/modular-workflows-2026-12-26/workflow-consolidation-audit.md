# GitHub Workflows Consolidation Audit (26 Dec 2026)

Audit of all 60 pre-consolidation files under `.github/workflows/` at
`d566ee6423b7634897b23cbae07444288db9d25e` and the post-consolidation layout
of 61 workflow files after adding [reusable-python-qualification.yml][reusable].
WP ownership classifications carry forward unchanged from
`6fd9cca998ceb7980f2213c3b24b3c8580ebc39f`; the 6 consolidated workflows did
not change between `6fd9cca` and `a97322e7`.

[reusable]: ../../../.github/workflows/reusable-python-qualification.yml

## Summary Counts

| Primary Category | Pre-Consolidation |
| --- | ---: |
| `active_or_review_wp_owned` | 18 |
| `manual_or_specialized_scientific_lane` | 18 |
| `python_qualification_consolidation_target` | 6 |
| `reusable_module` | 7 |
| `security_assurance_or_ci_lane` | 8 |
| `trusted_publisher_or_write_lane` | 3 |
| **Total** | **60** |

Post-consolidation workflow file count: **61** (adding
`reusable-python-qualification.yml`).

## Orthogonal Properties

| Property | Pre | Post |
| --- | ---: | ---: |
| Workflow files | 60 | 61 |
| Reusable defs (`workflow_call`) | 7 | 8 |
| Reusable callers (`uses:` job) | 5 | 11 |
| Write permissions (workflow/job) | 6 | 6 |
| Secret references | 2 | 2 |
| Scheduled triggers | 8 | 8 |
| Active WP-owned | 32 | 32 |
| Review WP-owned | 1 | 1 |
| Unowned (no active/review WP) | 27 | 28 |

## Consolidation Scope

Six unowned read-only Python qualification workflows are consolidated as thin
callers of `reusable-python-qualification.yml` using the immutable self-repo
reference `$/.github/workflows/reusable-python-qualification.yml`:

- `t01-t07-qualification.yml` (20m, cancel=false, PYTHONPATH=scripts)
- `t03-t04-qualification.yml` (30m, cancel=false, bundle_path mapped)
- `t05-v01-v02-qualification.yml` (30m, cancel=false, no PYTHONPATH)
- `t06-pgx-qualification.yml` (20m, cancel=true, `python` command)
- `t02-selected40-bundle-check.yml` (15m, cancel=false, round-trip)
- `t01-lysosomal-metadata-search.yml` (20m, no setup-python, if-guard)

The reusable module pins:

- `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (`v7.0.1`)
- `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (`v7.1.0`)
- `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9` (`v7.0.2`)

## Edge Cases and Integration Gates

- `actionlint 1.7.12` rejects `$/.github/workflows/` calls without explicit
  path entries in `.github/actionlint.yaml` (both `.github/workflows/` and
  `./.github/workflows/` spellings).
- `scripts/a07_ops_telemetry_audit.py` requires a literal integer job
  `timeout-minutes`; `reusable-python-qualification.yml` sets job-level
  `timeout-minutes: 30` and enforces each caller's exact cap (`15`, `20`,
  `30`) inside metadata validation and the execution step.
- `scripts/tests/test_t01_t07_qualification_runner.py` parses `push.paths` and
  `pull_request.paths` in `t01-t07-qualification.yml` line by line.
- `repository-assurance.yml` is `disabled_manually` on GitHub (updated
  `2026-12-20T07:15:03Z`); do not assume health passes.
- `prune-merged-20261124.yml` retains `contents: write` on push.
- Five pre-existing workflows call reusable workflows: `publish-hf.yml`,
  `medallion-graphrag-orchestrator.yml`, `a07-operational-telemetry.yml`,
  `merge-conflict-reconcile.yml`, and `repository-assurance.yml`. With the 6
  consolidated callers, 11 workflows now call reusable modules.
- Companion structured inventory:
  [workflow-consolidation-audit.json](workflow-consolidation-audit.json).

## All 60 Pre-Consolidation Workflows by Category

### `active_or_review_wp_owned` (18)

- `advisory-triage.yml` [active-wp]
- `colab-qualification-preflight.yml` [active-wp]
- `dense-retrieval.yml` [active-wp]
- `document-intake-qualification.yml` [review-wp]
- `historical-platform-reference.yml` [active-wp]
- `local-qualification.yml` [active-wp]
- `model-reference-replay.yml` [active-wp]
- `native-method-qualification.yml` [active-wp]
- `native-methylaid-qc.yml` [active-wp]
- `native-qc-export-replay.yml` [active-wp]
- `native-reference.yml` [active-wp]
- `performance-rust-qualification.yml` [active-wp]
- `rare-disease-foundations.yml` [active-wp]
- `rare-disease-orchestration.yml` [active-wp]
- `sesame-rs-exchange-qualification.yml` [active-wp]
- `srs01-reader-diagnostics.yml` [active-wp]
- `t02-regional-pathway.yml` [active-wp]
- `t06-cpic-source.yml` [active-wp]

### `manual_or_specialized_scientific_lane` (18)

- `bronze-ancillary-review.yml`
- `bronze-methylation-intake.yml`
- `bronze-platform-reference-check.yml`
- `colab-compute-dispatch.yml`
- `molecular-source.yml`
- `native-named-scale.yml`
- `nextflow-qualification.yml`
- `publish-v01-public-metadata.yml`
- `t01-cellosaurus-reference.yml`
- `t01-lysosomal-design-reconciliation.yml`
- `t01-lysosomal-primary-screen.yml`
- `t01-lysosomal-project-preflight.yml`
- `t01-lysosomal-source-followup.yml`
- `t01-lysosomal-workbook-structure.yml`
- `t06-benchmark.yml`
- `v01-public-source.yml`
- `venomics-first-results.yml`
- `venomics-vit-results.yml`

### `python_qualification_consolidation_target` (6)

- `t01-lysosomal-metadata-search.yml`
- `t01-t07-qualification.yml`
- `t02-selected40-bundle-check.yml`
- `t03-t04-qualification.yml`
- `t05-v01-v02-qualification.yml`
- `t06-pgx-qualification.yml`

### `reusable_module` (7)

- `a07-gliner-shadow.yml` [reusable-def, active-wp]
- `catalogue-source-refresh.yml` [reusable-def, active-wp]
- `public-context-qualification.yml` [reusable-def, active-wp]
- `reusable-analysis-tranche.yml` [reusable-def, active-wp]
- `reusable-discovery-intake.yml` [reusable-def, active-wp]
- `reusable-graphrag-build.yml` [reusable-def, active-wp]
- `reusable-silver-normalize.yml` [reusable-def, active-wp]

Added in this consolidation:

- `reusable-python-qualification.yml` [reusable-def]

### `security_assurance_or_ci_lane` (8)

- `a05-fuzz-and-mutation.yml`
- `a07-operational-telemetry.yml` [caller, active-wp]
- `assurance-deterministic-gates.yml` [active-wp]
- `ci.yml` [write, active-wp]
- `fair-software.yml` [active-wp]
- `merge-conflict-reconcile.yml` [caller]
- `repository-assurance.yml` [caller, write, active-wp]
- `scorecard.yml` [write, active-wp]

### `trusted_publisher_or_write_lane` (3)

- `medallion-graphrag-orchestrator.yml` [caller, write, active-wp]
- `prune-merged-20261124.yml` [write]
- `publish-hf.yml` [caller, write, active-wp]

## Review Notes

- Corrected secret-reference count from 3 to 2: `ci.yml` mentions
  `privacy-and-secrets` only as a job name/action path, not a secret.
- Ownership counts above preserve the `6fd9cca9` baseline; Package 2
  reserves `reusable-python-qualification.yml` and the 6 callers under
  `WP-T08-MEDALLION-CONTRACTS-01`.
