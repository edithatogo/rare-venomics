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

## Reference Engine, Native Oracle, and Parity Comparator

The pure-Python engine and comparator implement:

- Full-rank design validation and per-probe OLS via column-pivoted
  Householder QR, holding probes with `df_g <= 0` or rank-deficient
  observed design submatrices before empirical-Bayes moderation.
- Smyth (2004) `limma::fitFDist` empirical-Bayes prior estimation
  (`d0`, `s0^2`) using pure-Python `digamma`, `trigamma`, `tetragamma`,
  and safeguarded Newton-bisection `inv_trigamma`, handling both finite
  `d0` and the exact `d0 = inf` boundary (`s2_post = s0^2`).
- Exact `limma::eBayes` pooled degrees-of-freedom cap
  `df_total = min(df_residual + d0, df_pooled)` in both finite-`d0` and
  infinite-`d0` regimes, paired with exact two-sided Student-t p-values.
- Full-family Benjamini-Hochberg FDR retaining held/missing probes in
  `N_family` so missing probes never shrink the multiplicity denominator.
- Independent SHA-256-pinned native R 4.5.3 / `limma` 3.68.5 oracle
  fixtures (`limma_reference_fixtures.json`) generated via
  `limma::lmFit` + `limma::contrasts.fit` +
  `limma::eBayes(trend=FALSE, robust=FALSE, legacy=TRUE)`.
- Fail-closed parity comparator enforcing `feature_id` bijection,
  active/held status invariance, required presence and valid numeric
  domains on all 9 active inference fields (`df_residual`, `logfc`,
  `stdev_unscaled`, `s2_residual`, `s2_post`, `df_total`, `t_stat`,
  `p_value`, `q_bh`), null-metric + `hold_reason` checks on held rows,
  prior error bounds, Spearman/top-K concordance, and `alpha = 0.05`
  rejection-set Jaccard overlap.

## Offline Qualification Results (`seed = 20261215`)

### Positive Controls (4/4 Passed)

- `native_limma_parity_heterogeneous_prior`: Python engine vs pinned
  native R 4.5.3 / `limma` 3.68.5 oracle on finite prior
  `d0 = 4.988154`, `s0^2 = 0.109872`, `df_pooled = 1106` across 56
  active and 4 held probes (14 BH rejections at `alpha = 0.05`);
  `max_abs_logfc = 4.44e-16`, `max_abs_df_total = 7.11e-15`,
  `max_abs_t = 7.11e-15`, `max_abs_p = 3.75e-15`,
  `max_abs_q = 9.38e-15`, Spearman `1.0`, top-10 `1.0`, Jaccard `1.0`.
- `native_limma_parity_homogeneous_infinite_d0`: Python engine vs
  pinned native R 4.5.3 / `limma` 3.68.5 oracle at exact `d0 = inf`
  (`s0^2 = 0.25`, 40 active probes, `df_total = df_pooled = 800`, 8 BH
  rejections, probe 1 `p = 3.464930e-05`); `max_abs_df_total = 0.0`,
  `max_abs_logfc = 3.33e-16`, `max_abs_t = 2.22e-15`,
  `max_abs_p = 1.85e-13`, `max_abs_q = 6.99e-15`, Spearman `1.0`,
  top-10 `1.0`, Jaccard `1.0`.
- `comparator_control_small_perturbation_within_tolerance`: comparator
  perturbation control verifying bounded drift (`1e-12` to `1e-10`)
  remains `parity_qualified`.
- `held_missing_probes_bh_denominator_retention`: verifies 4 held
  probes (`insufficient_residual_df`, `rank_deficient_observed_design`)
  stay in `bh_denominator = 60` (`n_active = 56`, `n_total = 60`).

### Negative Controls (9/9 Rejected Fail-Closed)

- `logfc_drift_breach`: `+1e-3` logFC shift rejected (`max_abs_logfc`).
- `unmoderated_t_stat_drift`: ordinary t-stat rejected
  (`max_abs_t`, `max_abs_s2_post`, `max_abs_df_total`).
- `shrunk_bh_denominator_omitting_held_probes`: `bh_denominator = 56`
  vs `60` rejected (`bh_denominator`, `max_abs_q`).
- `rank_deficient_design`: collinear design rejected (`rank=3 < p=4`).
- `silent_held_to_active_coercion`: rejected (`status_mismatch`).
- `duplicate_feature_id`: rejected (`duplicate_feature_id`).
- `mismatched_feature_id`: rejected (`feature_id_mismatch`).
- `corrupt_uncertainty_and_df_fields`: corrupt `df_total = -1`,
  `df_residual = null`, `s2_residual = -1`, `stdev_unscaled = null`
  rejected (`non_positive_df_total`, `non_finite_active_value`,
  `negative_s2_residual`).
- `uncapped_infinite_df_total_drift`: uncapped `df_total = "inf"`
  normal-tail drift rejected against native `limma` oracle.

## Artifacts and Verification

- Harness CLI: `scripts/t07_inference_parity_audit.py`
- Unit tests: `scripts/tests/test_t07_inference_parity_audit.py`
  (21 tests passing under `PYTHONWARNINGS=error`, 100.00% branch
  coverage across 989 statements and 344 branches).
- Pinned native oracle: [limma_reference_fixtures.json](
  limma_reference_fixtures.json)
- Machine receipt: [receipt.json](receipt.json)
- Structured review: [review.json](review.json)

Reproduce the deterministic receipt locally:

```bash
OUT=research/qualification/t07-inference-parity-2026-12-15
PYTHONWARNINGS=error python3 scripts/t07_inference_parity_audit.py \
  qualify --out-dir "$OUT" --overwrite
```
