# T05.05 N2 Incremental Information Qualification

Scope: offline synthetic qualification only. This bundle verifies
whether E6 multi-omic predictors add statistically and practically
independent out-of-fold information beyond frozen E4/E5 baseline
predictions under strict family/participant-grouped holdouts.

## Qualification Summary

- Work package: `WP-T05-N2-INCREMENTAL-INFO-01`
- Seed: `20261215`
- All scenario checks passed: `True`
- All leakage guard checks passed: `True`
- All checks passed: `True`
- Promotes T05 results: `False`
- Admits real cohorts: `False`
- Synthetic only: `True`

## Synthetic Verification Scenarios

### `orthogonal_true_signal`

- Expected verdict: `admit_incremental_e6`
- Observed verdict: `admit_incremental_e6`
- Check passed: `True`
- Delta log-likelihood: `+0.1206` (95% CI `[+0.0218, +0.2147]`)
- Log-likelihood perm p (one-sided): `0.005997`
- Delta Brier: `+0.0546`
- Calibration slope (base -> aug): `0.87` -> `0.89`
- Calibration ECE (base -> aug): `0.143` -> `0.086`

### `collinear_redundant_e6`

- Expected verdict: `held_no_incremental_information`
- Observed verdict: `held_no_incremental_information`
- Check passed: `True`
- Delta log-likelihood: `-0.0002` (95% CI `[-0.0131, +0.0114]`)
- Log-likelihood perm p (one-sided): `0.5257`
- Delta Brier: `+0.0003`
- Calibration slope (base -> aug): `1.03` -> `0.98`
- Calibration ECE (base -> aug): `0.075` -> `0.067`

### `pure_noise_e6`

- Expected verdict: `held_no_incremental_information`
- Observed verdict: `held_no_incremental_information`
- Check passed: `True`
- Delta log-likelihood: `-0.0011` (95% CI `[-0.0080, +0.0055]`)
- Log-likelihood perm p (one-sided): `0.6172`
- Delta Brier: `-0.0004`
- Calibration slope (base -> aug): `1.07` -> `1.06`
- Calibration ECE (base -> aug): `0.104` -> `0.069`

### `overconfident_miscalibrated_e6`

- Expected verdict: `rejected_calibration_degradation`
- Observed verdict: `rejected_calibration_degradation`
- Check passed: `True`
- Delta log-likelihood: `-0.2712` (95% CI `[-0.4542, -0.1042]`)
- Log-likelihood perm p (one-sided): `0.9985`
- Delta Brier: `-0.0434`
- Calibration slope (base -> aug): `0.90` -> `0.30`
- Calibration ECE (base -> aug): `0.099` -> `0.219`

## Leakage and Schema Guard Controls

All controls expect verdict `invalid_leakage_or_schema`.

| Control | Observed Verdict | Fail Closed | Passed |
| --- | --- | --- | --- |
| family_straddles_folds | invalid_leakage_or_schema | True | True |
| duplicate_subject_in_fold | invalid_leakage_or_schema | True | True |
| mismatched_fold_alignment | invalid_leakage_or_schema | True | True |
| non_finite_probability | invalid_leakage_or_schema | True | True |

## Governance Boundary

Synthetic scenarios qualify offline statistical and leakage-guard
logic only. This receipt does not ingest real cohorts, admit
patient data, promote `T05.results`, or authorize publication or
escalation claims.
