# T02.06 E1 Epigenetic-Age and Blood-Cell Covariate Qualification

Scope: offline synthetic qualification only. This bundle verifies the
paired HM450-versus-EPIC technical concordance, epigenetic-age
acceleration, blood-cell composition balance, VIF collinearity, and
covariate residualization harness (`WP-T02-E1-COVARIATE-01`) mirroring
the GSE86829/GSE86831 paired-specimen schema on synthetic data only.

## Qualification summary

- Seed: 20261215.
- All synthetic checks passed: True.
- Promotes T02.results: False.
- Admits real cohorts: False.

### balanced_concordant_pass

| Measure | Result |
| --- | --- |
| Expected disposition | pass_covariate_adjusted |
| Observed disposition | pass_covariate_adjusted |
| Probe CCC (HM450 vs EPIC) | 0.9968 |
| Probe bias (EPIC - HM450) | 0.0062 |
| Probe MAD | 0.0340 |
| Probe 95% LoA | [-0.0806, 0.0930] |
| Epigenetic age CCC | 0.9993 |
| Case VIF | 1.4743 |
| Max VIF | 1.7296 |
| Max abs SMD | 0.8587 |
| Adjusted case effect | 0.9415 |
| Check passed | True |

### collinear_cell_age_overadjustment

| Measure | Result |
| --- | --- |
| Expected disposition | held_collinear_overadjustment |
| Observed disposition | held_collinear_overadjustment |
| Probe CCC (HM450 vs EPIC) | 0.9985 |
| Probe bias (EPIC - HM450) | 0.0187 |
| Probe MAD | 0.0310 |
| Probe 95% LoA | [-0.0462, 0.0836] |
| Epigenetic age CCC | 0.9991 |
| Case VIF | 68.9474 |
| Max VIF | 68.9474 |
| Max abs SMD | 9.1060 |
| Adjusted case effect | 1.1016 |
| Check passed | True |

### platform_bias_discordance

| Measure | Result |
| --- | --- |
| Expected disposition | held_platform_discordance |
| Observed disposition | held_platform_discordance |
| Probe CCC (HM450 vs EPIC) | 0.4553 |
| Probe bias (EPIC - HM450) | 0.7595 |
| Probe MAD | 0.7595 |
| Probe 95% LoA | [0.6456, 0.8734] |
| Epigenetic age CCC | 0.9995 |
| Case VIF | 1.1265 |
| Max VIF | 1.5389 |
| Max abs SMD | 0.5117 |
| Adjusted case effect | 0.8725 |
| Check passed | True |

### platform_noise_low_ccc_discordance

| Measure | Result |
| --- | --- |
| Expected disposition | held_platform_discordance |
| Observed disposition | held_platform_discordance |
| Probe CCC (HM450 vs EPIC) | 0.0568 |
| Probe bias (EPIC - HM450) | -0.1595 |
| Probe MAD | 0.6611 |
| Probe 95% LoA | [-1.8135, 1.4945] |
| Epigenetic age CCC | 0.9994 |
| Case VIF | 1.7142 |
| Max VIF | 2.1688 |
| Max abs SMD | 1.0387 |
| Adjusted case effect | 0.5076 |
| Check passed | True |

## Governance boundary

Synthetic scenarios qualify offline validation, concordance, and
collinearity-gating logic only. This qualification does not ingest
real GSE86829/GSE86831 archives, admit patient cohorts, or promote
`T02.results`.
