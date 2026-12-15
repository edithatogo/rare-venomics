# T07.04 Moderated Linear-Model Inference Parity (2026-12-15)

## Scope and Governance Boundary

This directory holds the offline qualification evidence for
**WP-T07-INFERENCE-PARITY-01**, implementing a pure-Python standard-library
`T07.04` moderated linear-model (`limma` `lmFit` + `eBayes` + full-family BH)
inference parity harness bound to base `main` commit
`acff81187f583a468b25f25f383148b44ec2cdd0`.

- `promotes_t07`: `false`
- `promotes_milestones`: `false`
- `admits_real_cohorts`: `false`
- `qualification_passed`: `true`

This work package introduces zero third-party dependencies, leaves all
existing files on `main` untouched, and does not modify
`conductor/dependencies.json`, `conductor/tracks.md`, or
`research/releases/**`.

## Reference Engine and Parity Comparator

The pure-Python reference engine implements:

- Full-rank design validation and per-probe OLS via column-pivoted
  Householder QR, holding probes with `df_g <= 0` or rank-deficient
  observed design submatrices.
- Smyth (2004) `limma::fitFDist` empirical-Bayes prior estimation
  (`d0`, `s0^2`) using pure-Python `digamma`, `trigamma`, `tetragamma`,
  and safeguarded Newton-bisection `inv_trigamma`, handling both finite
  `d0` and the exact `d0 = inf` boundary (`s2_post = s0^2`).
- Exact two-sided Student-t p-values via regularized incomplete beta
  for finite `df_total = d0 + df_g` and `erfc(|t|/sqrt(2))` when
  `df_total = inf`.
- Full-family Benjamini-Hochberg FDR retaining held/missing probes in
  `N_family` so missing probes never shrink the multiplicity denominator.
- Fail-closed parity comparator enforcing `feature_id` bijection,
  active/held status invariance, finite active values, prior error
  bounds, Spearman and top-K rank concordance, and `alpha = 0.05`
  rejection-set Jaccard overlap.

## Offline Qualification Results (`seed = 20261215`)

### Positive Controls (4/4 Passed)

- `exact_parity_heterogeneous_prior`: finite prior `d0 = 4.988154`,
  `s0^2 = 0.109872` across 56 active and 4 held probes (14 BH rejections
  at `alpha = 0.05`); `0.0` errors, Spearman `1.0`, top-10 `1.0`,
  Jaccard `1.0` (`parity_qualified`).
- `small_perturbation_within_tolerance`: bounded drift (`max_abs_logfc`
  and `max_abs_s2_post` = `1e-12`; `max_abs_t`, `max_abs_p`, `max_abs_q`,
  `d0_rel_error`, `s0_sq_rel_error` = `1e-11`) stays `parity_qualified`.
- `homogeneous_constant_variance_infinite_d0`: hits exact `d0 = inf`
  boundary (`s0^2 = 0.25`, 40 active probes, 8 BH rejections) with `0.0`
  deviation across all metrics (`parity_qualified`).
- `held_missing_probes_bh_denominator_retention`: verifies 4 held probes
  (`insufficient_residual_df` and `rank_deficient_observed_design`) stay
  in `bh_denominator = 60` (`n_active = 56`, `n_total = 60`).

### Negative Controls (7/7 Rejected Fail-Closed)

- `logfc_drift_breach`: `+1e-3` logFC shift rejected (`max_abs_logfc`).
- `unmoderated_t_stat_drift`: ordinary t-stat (`max_abs_t = 1.3555`,
  `max_abs_s2_post = 0.1454`) rejected.
- `shrunk_bh_denominator_omitting_held_probes`: `bh_denominator = 56`
  vs `60` (`max_abs_q = 0.06528`) rejected.
- `rank_deficient_design`: collinear design rejected (`rank=3 < p=4`).
- `silent_held_to_active_coercion`: rejected (`status_mismatch`).
- `duplicate_feature_id`: rejected (`duplicate_feature_id`).
- `mismatched_feature_id`: rejected (`feature_id_mismatch`).

## Artifacts and Verification

- Harness CLI: `scripts/t07_inference_parity_audit.py`
- Unit tests: `scripts/tests/test_t07_inference_parity_audit.py`
  (18 tests passing under `PYTHONWARNINGS=error`, 100.00% branch
  coverage across 871 statements and 304 branches).
- Machine receipt: [receipt.json](receipt.json)
- Structured review: [review.json](review.json)

Reproduce the deterministic receipt locally:

```bash
OUT=research/qualification/t07-inference-parity-2026-12-15
PYTHONWARNINGS=error python3 scripts/t07_inference_parity_audit.py \
  qualify --out-dir "$OUT" --overwrite
```
