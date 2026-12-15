# T02 regional/pathway synthetic calibration

Date: 15 December 2026.
Scope: `synthetic_method_calibration_only`.
Reference CpG protocol: `86911df6d17efa33...` (86911df6).
Reference CpG completion: `ac79f9c9486bad98...`.
No clinical data is read or fitted here; synthetic fixtures
for calibration only.
Does not promote T02.results. Scientific regional/pathway execution is held.
The CpG reference hashes do not supply regional/pathway admission.

## Regional (Brown DMR) summary

- Total regions: 229
- Tested (>=3 probes): 6
- Held (insufficient probes): 223
- BH tested family size: 229
- BH significant (q <= 0.05): 5

## Pathway (CAMERA) summary

- Total pathways: 50
- Tested (>=3 genes): 50
- Held (insufficient genes): 0
- BH tested family size: 50
- BH significant (q <= 0.05): 0

## Replication transfer

- Regions with replication: 6
- Pathways with replication: 50
- Region direction agreement: 0/0
- Regional direction is unavailable: Brown statistics are unsigned.
- Pathway direction agreement: 28/50

## Falsification summary

- Checks passed: 16/16 (all_passed=True).
- Missing/masked probes stay explicit without imputation.
- Full-family BH retains failed regions/pathways with explicit status.
- Brown and CAMERA conservatism vs naive verified on correlated controls.
