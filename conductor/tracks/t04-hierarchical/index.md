# T04: Hierarchical cross-disease inference

- [Specification](spec.md)
- [Bounded implementation plan](plan.md)
- [Project tracks registry](../../tracks.md)

**Empirical status: `T04.results` remains conditional** in
[dependencies.json](../../dependencies.json), gated on `T03.results`. No
empirical hierarchical cross-disease model has been fitted to real cohorts.

## Received offline calibration and verification packages

Five non-promoting offline calibration and guard work packages have been
received on `main`:

- `WP-T04-HIERARCHICAL-CALIBRATION-01` (PR #288; LOSO regional-pooling guards
  strengthened in PR #346 and PR #347) — hierarchical calibration harness.
- `WP-T04-INCREMENTAL-REFIT-01` (PR #296) — incremental refit harness.
- `WP-T04-SBC-GRADIENT-01` (PR #310) — simulation-based calibration gradients.
- `WP-T04-NEG-TRANSFER-GUARD-01` (PR #325) — negative-transfer guard suite.
- `WP-T04-DERIVATIVE-HMC-AUDIT-01` (PR #339) — derivative and HMC diagnostics.
- `WP-T03-T04-HOSTED-QUAL-01` (PR #357) — hosted T03/T04 qualification workflow
  and numerical-invariant runner.

None of these synthetic harnesses promotes `T04.results`.
