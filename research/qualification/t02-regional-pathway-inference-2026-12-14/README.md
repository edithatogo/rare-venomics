# T02 Regional/Pathway Inference Framework

Date: 14 December 2026.
Scope: Method definition freeze only.
Requires admitted cohorts and protocol 86911df6 before execution.
Does not promote T02.results without receiving evidence.

## Regional (DMR) Method

- Brown correlated Fisher combined p-value
- AR(1) covariance with frozen rho = 0.5
- 1000 bp max gap, min 3 probes, no imputation
- Full-family BH multiplicity control (alpha = 0.05)

## Pathway Method

- CAMERA VIF-adjusted competitive test
- Frozen mean inter-gene correlation = 0.1
- Full-family BH multiplicity control (alpha = 0.05)

## Next Steps

1. Obtain cohort admission for regional/pathway scope
2. Estimate real covariance/inter-gene correlation from discovery data
3. Execute on admitted GSE97362 11+11 and GSE116300 9+9
4. Receive independent replication effects
