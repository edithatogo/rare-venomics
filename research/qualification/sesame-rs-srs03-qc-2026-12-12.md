# SRS-03: bounded Q (qualityMask) and C (inferInfiniumIChannel) stages

12 December 2026. Bounded CPU-only increment in the existing
[tools/sesame-rs](../../tools/sesame-rs/Cargo.toml) workspace, adding the
[meth-preprocess](../../tools/sesame-rs/crates/meth-preprocess/Cargo.toml)
member for SRS-03 (`Q` then `C`) under the
[SeSAMe.rs roadmap](../sesame-rs-roadmap.md) and
[workspace specification](../contracts/sesame-rs-workspace.md).

## Implemented scope

- **Workspace member with zero new external dependencies:** adds
  `crates/meth-preprocess` (`#![forbid(unsafe_code)]`, Apache-2.0) depending
  only on workspace crates `meth-types` and `meth-io`.
  `tools/sesame-rs/Cargo.lock` adds only the local `meth-preprocess` package
  entry; external dependencies remain unchanged with zero advisories.
- **Observation-preserving preprocessing state (`PreprocessedAssay`):**
  constructs `ValueOrigin::ObservedCorrected` state from an immutable
  `RawAssaySignals` while preserving the complete ordered probe universe, raw
  four-channel observations (`mg`, `mr`, `ug`, `ur`), original
  `manifest_channel`, per-cell `CellFlags`, and separate masked (`betas`) and
  unmasked (`unmasked_betas`) planes exposed via zero-copy `DenseRef` views.
- **Stage Q (`qualityMask`):** adds positional `apply_quality_mask(&[bool])`,
  named `apply_quality_mask_by_ids` (rejecting blank IDs and reporting
  unmatched mask IDs), and `union_mask_tracks` for combining multi-track masks
  such as the five recommended HM450/EPIC/EPICv2/MSA quality tracks. Masking is
  monotonic (`masked |= qmask`), adds `CellFlags::QC_HELD` without clearing
  prior `MEASURED` or `SIGNAL_MISSING` bits, sets masked betas to `NaN`, and
  leaves `unmasked_betas` and raw channel intensities intact.
- **Stage C (`inferInfiniumIChannel`):** adds `infer_infinium_i_channel` with
  `ChannelInferenceOptions { switch_failed, mask_failed }` (defaulting to
  `false, false` matching SeSAMe R and C). Operates only on active Type-I
  probes, resolves exact ties (`max(MR, UR) == max(MG, UG)`) to `Green`
  (`ifelse(red_max > grn_max, "R", "G")`), pools out-of-band intensities under
  the provisional channel assignment, computes the 95th percentile with
  `quantile_type7` (Hyndman & Fan Type 7), flags probes with missing channel
  alleles or `max(red_max, grn_max) < bg_max` with
  `CellFlags::FAILED_MEASUREMENT`, reverts failed probes to their prior channel
  when `switch_failed = false`, marks missing-channel probes unresolved
  (`active_channel = None`) when `switch_failed = true`, masks failed probes
  when `mask_failed = true`, and recomputes active in-band betas without
  overwriting raw `(mg, mr, ug, ur)` intensities or Q masks.

## Local verification (TDD RED then GREEN)

- **Independent R 4.5.0 mathematical oracle:** evaluated the exact published
  `inferInfiniumIChannel` and `quantile(..., 0.95, na.rm = TRUE)` equations on
  the synthetic seven-probe fixture across all four
  `(switch_failed, mask_failed)` combinations and Type-7 quantile edge cases
  (`bg_max = 1875` within `3e-12`, `oob_pool_len = 10`, `failed = 2`,
  exact channel counts and masks).
- **RED:** tests in `crates/meth-preprocess/tests/qc_stages.rs` failed to
  compile before `src/lib.rs` implementation.
- **GREEN:** on Rust 1.95.0 (`--locked --workspace --no-default-features`),
  `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`,
  `cargo test --all-targets` (debug and release: 29/29 passed across
  `meth-types`, `meth-io` and `meth-preprocess`, including replay against
  archived `pair_green.idat` and `pair_red.idat`), `cargo test --doc`,
  `cargo doc --no-deps` (`RUSTDOCFLAGS=-D warnings`),
  `cargo audit --file tools/sesame-rs/Cargo.lock --deny warnings` (zero
  advisories) and `cargo metadata --locked --no-default-features` all passed.
- **Python & repository checks:** `ruff check .`, `ruff format --check .`,
  `pyright`, `actionlint -shellcheck=`, `scripts/check_contracts.py`,
  `scripts/repo_context.py validate`, `tools/hf-release/tests` (124/124) and
  `scripts/tests` (665/666; 1 failure in `test_verify.py` solely because
  isolated `strictHooks.*` paths are not locally configured on this host) ran
  locally; `cargo-llvm-cov` is not installed locally so patch coverage and
  native-hook replay are verified in hosted `Strict CI`.

## Explicit boundaries and retained holds

- Synthetic and archived invented IDAT fixtures only; no real-array IDAT
  compatibility, HM450/EPIC annotation loading, D/P/B normalization stages,
  `faer`/Rayon/Arrow/Parquet integration, or scientific cohort admission is
  claimed.
- Existing `conductor/dependencies.json` milestone statuses and edges,
  default `limma-named-v1.json` consumer pin and full-scale numerical holds
  remain unchanged.
- Hosted native-hook replay, full `Strict CI`, branch-aware patch coverage and
  repository assurance checks on the exact PR candidate remain mandatory before
  merge.
