# T04.08 Derivative, Hessian, and Leapfrog HMC Audit

Scope: offline synthetic qualification for T04.08 only. This receipt
verifies analytic vs. hyperdual AD vs. finite-difference gradients
and Hessians, centered/non-centered log-Jacobian equivalence,
symplectic Leapfrog time-reversibility, O(eps^2) energy scaling,
and centered vs. non-centered Neal's funnel geometry.

## Qualification Summary

- Work package: `WP-T04-DERIVATIVE-HMC-AUDIT-01`.
- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes T04.results: False.
- Admits real cohorts: False.
- Input SHA-256:
  `43fdf6becad98d8acf7d9e9235a02ce7d398154352a82eb925f8350dd0ae6e7d`

## Derivative, Hessian, and Symplectic Audits

| Check | Centered | Non-Centered | Passed |
| --- | --- | --- | --- |
| AD grad max abs err | 1.110e-15 | 4.441e-16 | True |
| AD Hessian max abs err | 1.776e-15 | 2.842e-14 | True |
| FD grad max abs err | 3.846e-10 | 1.816e-09 | True |
| FD Hessian max abs err | 7.177e-06 | 9.032e-06 | True |
| Leapfrog reversibility err | 4.441e-16 | 1.416e-15 | True |
| O(eps^2) fitted order | 1.9998 | 2.0116 | True |
| O(eps^2) asymptotic order | 2.0000 | 2.0006 | True |

Centered vs. non-centered log-Jacobian parity max abs error:
`3.553e-15` (passed: True).

## Neal's Funnel Regime Diagnostics

### low_information_neals_funnel

- Expected winner: `non_centered`.
- Observed winner: `non_centered`.
- Regime passed: True.

| Metric | Centered | Non-Centered |
| --- | --- | --- |
| Acceptance rate | 0.7601 | 0.9908 |
| Divergences | 25/200 | 0/200 |
| Overflow aborts | 9 | 0 |
| Max abs Delta H | 2.516e+45 | 1.328e-01 |
| Min eta reached | -1.674 | -12.372 |
| Reversibility err | 1.110e-16 | 6.939e-18 |
| Grad max abs err | 2.035e-11 | 3.625e-11 |
| Hessian max abs err | 9.172e-07 | 1.147e-06 |
| Derivative audit passed | True | True |

### high_information_data_dominated

- Expected winner: `centered`.
- Observed winner: `centered`.
- Regime passed: True.

| Metric | Centered | Non-Centered |
| --- | --- | --- |
| Acceptance rate | 0.9109 | 0.0004 |
| Divergences | 0/200 | 199/200 |
| Overflow aborts | 0 | 1 |
| Max abs Delta H | 7.985e-01 | 1.000e+12 |
| Min eta reached | -0.426 | 0.200 |
| Reversibility err | 0.000e+00 | 0.000e+00 |
| Grad max abs err | 5.800e-12 | 4.737e-12 |
| Hessian max abs err | 1.157e-07 | 1.104e-05 |
| Derivative audit passed | True | True |

## Governance Boundary

Synthetic scenarios qualify offline T04.08 derivative, Hessian,
and Leapfrog HMC geometry checks only. This bundle does not
admit real cohorts, activate E5 on patient data, or promote
T04.results.
