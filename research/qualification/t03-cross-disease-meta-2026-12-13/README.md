# T03 Cross-Disease Common-Loci Meta-Analysis Calibration

Status: `synthetic_method_qualification_only; does not promote T03.results`.

## Scope and fail-closed invariants

- Pure stdlib Python synthetic method calibration only.
- Does not use real patient cohorts or promote `T03.results`.
- Rejects shared declared `control_group_id` values across studies.
- Distinct IDs do not establish biological independence.
- Enforces unique `(study_id, probe_id)` pairs without imputation.
- Fails closed on empty inputs, length mismatches, or invalid SEs.
- Rejects nonfinite arithmetic and exhausted PM iterations.
- HKSJ is the modified q >= 1 variance adjustment and t statistic only.
- No t-distribution inference or real-cohort admission is provided.

## Common-loci intersection audit (synthetic)

- Union loci across 4 synthetic studies: 5
- Exact common loci (no imputation): 3

| Study ID | Control Group | Measured | Common | Excluded | Missing |
| --- | --- | ---: | ---: | ---: | ---: |
| SYN_SOTOS | CTRL_SYN_SOTOS | 4 | 3 | 1 | 1 |
| SYN_WEAVER | CTRL_SYN_WEAVER | 4 | 3 | 1 | 1 |
| SYN_KABUKI | CTRL_SYN_KABUKI | 4 | 3 | 1 | 1 |
| SYN_ADNP | CTRL_SYN_ADNP | 4 | 3 | 1 | 1 |

## Calibration scenarios (FE, DL, PM, HKSJ, LOSO, sign)

| Scenario | FE est | DL tau2 | PM tau2 | HKSJ q(DL) | Concordance |
| --- | ---: | ---: | ---: | ---: | ---: |
| homogeneous_zero_tau2 | 0.4080 | 0.0000 | 0.0000 | 1.0000 | 1.00 (++++) |
| heterogeneous_concordant | 0.4425 | 0.0797 | 0.0900 | 1.1114 | 1.00 (++++) |
| divergent_mixed_signs | 0.0445 | 0.1479 | 0.1505 | 1.0161 | 0.50 (-+-+) |

## Common-loci meta summary

| Probe ID | FE est | PM est | PM tau2 | I2 | Pattern |
| --- | ---: | ---: | ---: | ---: | --- |
| cg_syn_01 | 0.4080 | 0.4080 | 0.000000 | 0.0000 | ++++ |
| cg_syn_02 | 0.4425 | 0.4821 | 0.089957 | 0.8805 | ++++ |
| cg_syn_03 | 0.0445 | 0.0725 | 0.150522 | 0.9191 | -+-+ |

## Regeneration

```sh
python3 scripts/t03_cross_disease_meta_harness.py
```
