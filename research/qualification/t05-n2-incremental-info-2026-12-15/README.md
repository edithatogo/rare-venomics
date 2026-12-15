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

|| Scenario | Expected | Observed | \u0394LL | \u0394Br | p(LL) | Slope | ECE | Pass ||
|| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- ||
|| orthogonal_true_signal | admit_inc_e6 | admit_inc_e6 | +0.1206 | +0.0546 | 0.003998 | 0.87\u21920.89 | 0.143\u21920.086 | True ||
|| collinear_redundant_e6 | held_no_inc_info | held_no_inc_info | -0.0002 | +0.0003 | 0.4183 | 1.03\u21920.98 | 0.075\u21920.067 | True ||
|| pure_noise_e6 | held_no_inc_info | held_no_inc_info | -0.0011 | -0.0004 | 0.5552 | 1.07\u21921.06 | 0.104\u21920.069 | True ||
|| overconfident_miscalibrated_e6 | rejected_cal_degrad | rejected_cal_degrad | -0.2712 | -0.0434 | 0.9975 | 0.90\u21920.30 | 0.099\u21920.219 | True ||

*Key:*
- `admit_inc_e6` = admit_incremental_e6
- `held_no_inc_info` = held_no_incremental_information
- `rejected_cal_degrad` = rejected_calibration_degradation
- \u0394LL = log-likelihood delta
- \u0394Br = Brier delta
- \u2192 = transition

## Leakage and Schema Guard Controls

|| Control | Expected | Observed | FC | Pass ||
|| --- | --- | --- | --- | --- ||
|| family_straddles_folds | invalid_leakage | invalid_leakage | True | True ||
|| duplicate_subject_in_fold | invalid_leakage | invalid_leakage | True | True ||
|| mismatched_fold_alignment | invalid_leakage | invalid_leakage | True | True ||
|| non_finite_probability | invalid_leakage | invalid_leakage | True | True ||

*FC = fail-closed; `invalid_leakage` = `invalid_leakage_or_schema`.*

## Governance Boundary

Synthetic scenarios qualify offline statistical and leakage-guard
logic only. This receipt does not ingest real cohorts, admit
patient data, promote `T05.results`, or authorize publication or
escalation claims.
