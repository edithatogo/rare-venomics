# T07 SeSAMe Parity and Tolerance-Envelope Audit (2026-12-15)

## Scope and Governance Boundary

This directory holds the offline, read-only parity audit evidence for
**WP-T07-SESAME-PARITY-AUDIT-01**, a companion verification package to
**WP-RD-NATIVE-PARITY-01** under milestone `T07.technical_preprocessing`.
All checks are bound to base `main` commit
`2043a51896f6999103bee2c1982a0547680291d9`.

- `promotes_t07`: `false`
- `admits_real_cohorts`: `false`
- `rust_replacement_authorized`: `false`
- `audit_passed`: `true`

This package does not modify retained qualification artifacts,
`conductor/dependencies.json`, `conductor/tracks.md`, workflows, or
`tools/sesame-rs`. It audits frozen tolerances, anti-masking rules,
SRS-09 residual degrees-of-freedom guards, and SRS-10 mapping
disposition accounting.

## Retained Technical-Array Audit Summary

Auditing the retained `WP-RD-NATIVE-PARITY-01` technical-array contract
and receipt confirms complete six-stage coverage (`raw`, `Q`, `QC`,
`QCD`, `QCDP`, `QCDPB`) across both platforms with zero hidden failures
and honest `held` qualification status:

- Frozen tolerances: exact equality on `raw`, `Q`, `QC`; tolerant gate
  `abs <= 1e-12` or `rel <= 1e-12` on `QCD`, `QCDP`, `QCDPB`.
- `EPIC` (866,553 rows): `C_vs_R` and `C_vs_Rust` are honestly held at
  all six stages (91,290 NA mismatches at `raw`; 53 channel mismatches
  from `QC` onward; >3.1M over-tolerance entries from `QCD` onward).
- `EPICv2` (937,690 rows): `C_vs_R` passes all six stages (`0.0` error
  on `raw`/`Q`/`QC`; `over_tolerance = 0`, `max_abs = 4.547e-12`,
  `max_rel <= 5.332e-15` on `QCD`/`QCDP`/`QCDPB`). `C_vs_Rust` passes
  `raw`/`Q`/`QC` exactly and is honestly held on `QCD` (3,717,008
  over-tolerance), `QCDP` (4,605,985 over-tolerance; 1,361 mask
  mismatches), and `QCDPB` (4,607,704 over-tolerance; 1,361 mask
  mismatches).
- Retained receipts omit RMS columns; the auditor preserves `null`
  for retained RMS fields rather than fabricating estimates and
  computes both max and RMS deviations on synthetic stage fixtures.

## SRS-09, SRS-10, and Negative-Control Fault Injections

- **SRS-09 (`df > 0`)**: Verified on retained `statistical-receipt.json`
  (7 region-arm entries: 4 tested with `min_tested_residual_df = 6.0`,
  3 held) and on negative-control fixtures rejecting `df <= 0` and
  design-rank mismatches.
- **SRS-10 (mapping disposition accounting)**: Verified on retained
  `platform-receipt.json` (718,960 common CpG groups conserving all 7
  disposition buckets; `EPIC` 862,927 and `EPICv2` 926,858 totals
  conserved) and `mapping-comparison/receipt.json` (6 targets: 5
  measured collapse groups, 1 unmeasured target, 1 legacy divergence).
- **Synthetic six-stage fixture**: `raw`, `Q`, and `QC` pass (`0.0` max
  and RMS error); `QCD`, `QCDP`, and `QCDPB` are honestly held with
  recorded max and RMS absolute/relative deviations.
- **Negative controls (6/6 rejected)**: hidden tolerance breach masked
  as passed/qualified, silently dropped stage, zero matched probes,
  unqualified Rust stage claiming C/R replacement, SRS-09 `df <= 0`,
  and SRS-10 disposition-total mismatch.

## Artifacts and Verification

- Auditor CLI: `scripts/t07_sesame_parity_audit.py`
- Unit test suite: `scripts/tests/test_t07_sesame_parity_audit.py`
  (14 tests passing under `PYTHONWARNINGS=error`, 99.61% branch
  coverage across 536 statements and 228 branches).
- Machine receipt: [receipt.json](receipt.json)
- Structured review: [review.json](review.json)

Reproduce the deterministic receipt locally:

```bash
OUT=research/qualification/t07-sesame-parity-audit-2026-12-15/receipt.json
PYTHONWARNINGS=error python3 scripts/t07_sesame_parity_audit.py \
  --repo-root . --output "$OUT" --overwrite
```
