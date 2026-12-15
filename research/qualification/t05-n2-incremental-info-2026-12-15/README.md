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

| Scenario | Expected | Observed | Delta LL | Delta Brier | Perm p (LL) | Slope (B->A) | ECE (B->A) | Passed |
| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |
| orthogonal_true_signal | admit_incremental_e6 | admit_incremental_e6 | +0.1206 | +0.0546 | 0.003998 | 0.87->0.89 | 0.143->0.086 | True |
| collinear_redundant_e6 | held_no_incremental_information | held_no_incremental_information | -0.0002 | +0.0003 | 0.4183 | 1.03->0.98 | 0.075->0.067 | True |
| pure_noise_e6 | held_no_incremental_information | held_no_incremental_information | -0.0011 | -0.0004 | 0.5552 | 1.07->1.06 | 0.104->0.069 | True |
| overconfident_miscalibrated_e6 | rejected_calibration_degradation | rejected_calibration_degradation | -0.2712 | -0.0434 | 0.9975 | 0.90->0.30 | 0.099->0.219 | True |

## Leakage and Schema Guard Controls

| Control | Expected Verdict | Observed Verdict | Fail Closed | Passed |
| --- | --- | --- | --- | --- |
| family_straddles_folds | invalid_leakage_or_schema | invalid_leakage_or_schema | True | True |
| duplicate_subject_in_fold | invalid_leakage_or_schema | invalid_leakage_or_schema | True | True |
| mismatched_fold_alignment | invalid_leakage_or_schema | invalid_leakage_or_schema | True | True |
| non_finite_probability | invalid_leakage_or_schema | invalid_leakage_or_schema | True | True |

## Governance Boundary

Synthetic scenarios qualify offline statistical and leakage-guard
logic only. This receipt does not ingest real cohorts, admit
patient data, promote `T05.results`, or authorize publication or
escalation claims.
