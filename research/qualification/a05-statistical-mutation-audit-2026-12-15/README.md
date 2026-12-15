# A05 Statistical and Safety Invariant Mutation Audit

Base revision: `acff81187f583a468b25f25f383148b44ec2cdd0`.
Work package: `WP-A05-MUTATION-SUITE-02`.
Milestone: `A05.advanced_verification`.
Observed date: `2026-12-15`.

This qualification bundle records a deterministic, fail-closed in-memory
fault-seeding mutation audit across six production Wave 5-7 verification
harnesses. It preserves explicit non-promotion boundaries:
`promotes_a05` is `false`, `promotes_milestones` is `false`, and
`admits_real_cohorts` is `false`.

## Artifacts

- [receipt.json](receipt.json): isolated subprocess mutation audit receipt
  binding pre- and post-run SHA-256 digests of all six target modules.
- [review.json](review.json): offline self-verification record with file
  SHA-256 digests, branch coverage, and synthetic negative controls.
- [mutation harness](../../../scripts/a05_statistical_mutation_audit.py):
  pure Python 3.11+ standard-library in-memory mutation harness.
- [unit tests](../../../scripts/tests/test_a05_statistical_mutation_audit.py):
  offline unittest and branch-coverage suite.

## Mutation Kill Summary

Executed 12 targeted in-memory mutants across
6 Wave 5-7 modules in
3513.4 ms (12/12 killed, 0 survived,
0 errored, `all_bytes_unchanged: true`).

Target module keys:

- `a08`: `scripts/a08_biocroissant_validator.py`
- `t03`: `scripts/t03_shared_control_contrasts.py`
- `t04`: `scripts/t04_negative_transfer_guard.py`
- `t06`: `scripts/t06_complement_pgx_contract.py`
- `t07`: `scripts/t07_sesame_parity_audit.py`
- `v01_v02`: `scripts/v01_v02_concordance_audit.py`

| Mutant | Key | Status | Time (ms) |
| --- | --- | --- | ---: |
| `t03_bh_full_family_denominator` | `t03` | `killed` | 277.9 |
| `t03_student_t_ci_critical_value` | `t03` | `killed` | 305.7 |
| `t04_outcome_edge_exclusion_guard` | `t04` | `killed` | 276.6 |
| `t04_negative_transfer_rmse_threshold` | `t04` | `killed` | 292.4 |
| `t06_issue117_safety_scan_bypass` | `t06` | `killed` | 273.8 |
| `t06_excluded_unresolved_cpic_id_guard` | `t06` | `killed` | 269.9 |
| `a08_conflated_redistribution_rights_guard` | `a08` | `killed` | 283.3 |
| `a08_rights_separation_boolean_guard` | `a08` | `killed` | 275.7 |
| `v01_v02_iso3166_country_code_allowlist` | `v01_v02` | `killed` | 359.9 |
| `v01_v02_cross_source_discrepancy_guard` | `v01_v02` | `killed` | 282.0 |
| `t07_tolerance_envelope_breach_guard` | `t07` | `killed` | 278.0 |
| `t07_missing_probe_na_mismatch_guard` | `t07` | `killed` | 336.9 |

## Synthetic Negative Controls

All three fail-closed negative controls passed in isolated temporary
directories without modifying repository files:

- Surviving mutant detection: `survived: 1`, `all_killed: false`,
  non-zero exit code `1`.
- Invalid anchor counts: missing (`count == 0`) and ambiguous
  (`count == 2`) anchors rejected with `errored: 2`, `all_killed: false`.
- Strict `--overwrite` refusal: existing output files refused without
  `--overwrite` with original bytes preserved; `--overwrite` succeeds.

## Deterministic Reproduction

Run against a fresh output path (existing files are refused unless
`--overwrite` is passed):

```sh
python3 scripts/a05_statistical_mutation_audit.py run \
  --repo-root . \
  --source-revision acff81187f583a468b25f25f383148b44ec2cdd0 \
  --output /tmp/a05-statistical-mutation-receipt.json
python3 scripts/a05_statistical_mutation_audit.py verify-controls
```

## Honesty Boundary and Non-Goals

- Mutations are compiled strictly in child-process memory; production
  target files on disk are never written and are SHA-256 verified before
  and after every mutant.
- Targeted 12-mutant invariant coverage is not exhaustive AST mutation
  testing and executes no real cohorts or external APIs.
- `promotes_a05: false`, `promotes_milestones: false`, and
  `admits_real_cohorts: false`; `conductor/dependencies.json` and
  `conductor/tracks.md` remain untouched.
