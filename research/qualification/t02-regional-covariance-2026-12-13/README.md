# T02 regional covariance calibration and KMT2D reference

Date: 13 December 2026 (Australia/Brisbane). Scope: Brown AR(1)
covariance calibration across 3-, 5-, and 10-probe 1 kb bins plus live
UniProtKB, OLS4, and Reactome reference identities for KMT2D/COMPASS.
Does not promote `T02.results` or fit clinical data.

## Calibration highlights

| Probes | AR(1) rho | Var ratio (Brown/Indep) | Effective df |
| ---: | ---: | ---: | ---: |
| 3 | 0.0 | 1.0 | 6.0 |
| 3 | 0.85 | 2.557423 | 2.346112 |
| 5 | 0.0 | 1.0 | 10.0 |
| 5 | 0.85 | 3.788385 | 2.639647 |
| 10 | 0.0 | 1.0 | 20.0 |
| 10 | 0.85 | 5.915222 | 3.381107 |

- Reviewed COMPASS genes anchored: 6.
- OLS4 ontology terms frozen: 3.
- Reactome KMT2D pathways indexed: 5.
- SHA-256-pinned HTTP requests & content-addressed snapshots logged: 10.
