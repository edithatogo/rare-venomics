# T04 SBC, PPC, and Analytic Gradient Qualification

Scope: offline synthetic qualification for T04.04 and T04.08 only.
This bundle verifies exact normal-normal hierarchical log-densities,
log-Jacobian transforms (tau = exp(eta)), analytic gradients against
4th-order centered finite differences, simulation-based calibration
(SBC), and posterior predictive checks (PPC).

## Qualification Summary

- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes T04.results: False.
- Admits real cohorts: False.
- Input SHA-256:
  `1c891553a243d8020ad9126dcc6b21ab4a3ffffb5dcdb35915942d2eacb304aa`

### well_calibrated_normal_normal

| Measure | Result |
| --- | --- |
| Expected | admitted_offline_qualified |
| Observed | admitted_offline_qualified |
| Gradient max abs err | 3.151e-10 |
| Gradient max rel err | 1.167e-10 |
| Gradient status | gradient_verified |
| SBC min chi2 p | 2.0773e-01 |
| SBC max KS D | 0.0950 |
| SBC status | sbc_calibrated |
| PPC var ratio | 0.9905 |
| PPC chi2 ratio | 1.0560 |
| PPC tail p (var) | 0.4925 |
| PPC status | ppc_calibrated |
| Check passed | True |

### missing_jacobian_negative_control

| Measure | Result |
| --- | --- |
| Expected | held_negative_control_detected |
| Observed | held_negative_control_detected |
| Gradient max abs err | 1.000e+00 |
| Gradient max rel err | 7.595e-01 |
| Gradient status | held_gradient_mismatch |
| SBC min chi2 p | 1.3942e-32 |
| SBC max KS D | 0.3100 |
| SBC status | sbc_miscalibrated_flagged |
| PPC var ratio | 1.0317 |
| PPC chi2 ratio | 1.0550 |
| PPC tail p (var) | 0.4000 |
| PPC status | ppc_calibrated |
| Check passed | True |

### under_dispersed_collapsed_tau_negative_control

| Measure | Result |
| --- | --- |
| Expected | held_negative_control_detected |
| Observed | held_negative_control_detected |
| Gradient max abs err | 3.151e-10 |
| Gradient max rel err | 1.167e-10 |
| Gradient status | gradient_verified |
| SBC min chi2 p | 0.0000e+00 |
| SBC max KS D | 0.9750 |
| SBC status | sbc_miscalibrated_flagged |
| PPC var ratio | 41.0798 |
| PPC chi2 ratio | 41.7195 |
| PPC tail p (var) | 0.0000 |
| PPC status | ppc_misspecified_flagged |
| Check passed | True |

### location_biased_unscaled_se_negative_control

| Measure | Result |
| --- | --- |
| Expected | held_negative_control_detected |
| Observed | held_negative_control_detected |
| Gradient max abs err | 3.151e-10 |
| Gradient max rel err | 1.167e-10 |
| Gradient status | gradient_verified |
| SBC min chi2 p | 0.0000e+00 |
| SBC max KS D | 0.9850 |
| SBC status | sbc_miscalibrated_flagged |
| PPC var ratio | 0.9988 |
| PPC chi2 ratio | 165.9497 |
| PPC tail p (var) | 0.5250 |
| PPC status | ppc_misspecified_flagged |
| Check passed | True |

## Governance Boundary

Synthetic scenarios qualify offline inference and gradient checks
only. This bundle does not admit real cohorts, activate E5 on
patient data, or promote T04.results.
