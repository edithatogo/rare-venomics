# SRS-02b: observed raw-signal and raw-beta boundary

12 December 2026. Bounded CPU-only increment in the existing
[tools/sesame-rs](../../tools/sesame-rs/Cargo.toml) workspace, extending
`meth-types` and `meth-io` toward the SRS-02 contract in the
[SeSAMe.rs roadmap](../sesame-rs-roadmap.md) and
[workspace specification](../contracts/sesame-rs-workspace.md).

## Implemented scope

- **`meth-types` status and provenance primitives:** adds `CellFlags(u32)` with
  ten independent versioned status bits (`MEASURED`, `QC_HELD`,
  `SIGNAL_MISSING`, `PROBE_ABSENT`, `MAPPING_AMBIGUOUS`,
  `SUSPECTED_STRUCTURAL_LOSS`, `FAILED_MEASUREMENT`,
  `DERIVED_NORMALIZATION`, `LATENT_POSTERIOR`, `IMPUTED_PREDICTION`),
  `CellFlags::try_from_bits` rejecting unknown bits with
  `ContractError::InvalidFlags`, and `ValueOrigin` keeping observed raw,
  observed corrected, normalized, posterior and imputed planes distinct.
- **`meth-io` SRS-02 raw-signal assembly:** links `meth-io` to the local
  workspace `meth-types` crate (zero new external crate dependencies;
  `Cargo.lock` adds only the workspace path edge). Adds `ProbeChannel`
  (`Green`, `Red`, `TypeII`), `ProbeSpec`, validated ordered `ProbeManifest`
  (rejecting empty manifests, blank or duplicate probe IDs, zero bead
  addresses and Type II rows carrying an `m_address`), `raw_beta`,
  `RawProbeSignal`, `RawAssaySignals` and `extract_raw_signals`.
- **Pinned mathematical and observation invariants:** `raw_beta` computes
  `max(M, 1) / max(M + U, 2)` in `f64` using `u32` addition (matching
  `scripts/tests/preprocessing_reference.py`, avoiding `u16` overflow and
  returning `NaN` when either allele is missing). Type I probes retain
  out-of-band intensities from the opposite colour channel alongside in-band
  intensities and bead counts. Low bead counts (`beads < min_beads`) set
  `CellFlags::QC_HELD` without overwriting observed intensities or raw betas;
  missing addresses retain `SIGNAL_MISSING`; platform absence requires
  independent evidence that this bounded manifest does not contain. Zero-copy
  `DenseRef<f64>` and `DenseRef<CellFlags>` views share validated `AxesRef`.

## Local verification (TDD RED then GREEN)

- **RED:** new tests in `crates/meth-types/tests/named_views.rs` and
  `crates/meth-io/tests/raw_signals.rs` failed to compile before
  implementation (unresolved `CellFlags`, `ValueOrigin`, `InvalidFlags` and
  `meth_io` signal exports).
- **GREEN:** on Rust 1.95.0 (`--locked --workspace --no-default-features`),
  `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`,
  `cargo test --all-targets` (debug and release: 22/22 passed across
  `meth-types` and `meth-io`, including replay against archived
  `pair_green.idat` and `pair_red.idat`), `cargo test --doc`,
  `cargo doc --no-deps` (`RUSTDOCFLAGS=-D warnings`),
  `cargo audit --file tools/sesame-rs/Cargo.lock --deny warnings` (8 crates,
  zero advisories) and `cargo metadata --locked --no-default-features` all
  passed.

## Explicit boundaries and retained holds

- Synthetic and archived invented IDAT fixtures only; no real-array IDAT
  compatibility, HM450/EPIC annotation loading, QCDPB normalization,
  imputation, `faer` or Arrow/Parquet integration, or scientific cohort
  admission is claimed.
- Existing `conductor/dependencies.json` milestone statuses and edges,
  default `limma-named-v1.json` consumer pin and full-scale numerical holds
  remain unchanged.
- Hosted native-hook replay, full `Strict CI`, coverage and repository
  assurance checks on the exact PR candidate remain mandatory before merge.

## Independent receiving repair, 12 December

A separate reviewer identified that missing signal lookups were assigning
`PROBE_ABSENT` without platform evidence, including a fixture with an observed
M signal and missing U. The receiver now emits `SIGNAL_MISSING` alone for that
unknown cause. The independent `QC_HELD` flag and all observed intensities,
bead counts, out-of-band values and missing raw betas are retained.

A regression covers observed-M/missing-U, observed-U/missing-M, an unreceived
Type II address and an unknown mapping. Existing low-bead tests also require
missingness and QC status without an inferred platform-absence flag. The
`PROBE_ABSENT` bit remains available for a future evidence-backed consumer.

The original head's hosted installed-hook artifact passed all 44 checks and
100% patch coverage. This supplied the actual pre-change baseline. The repair
was independently reviewed; the local Rust test attempt could not start
because Cargo is unavailable in the current executor. No local Rust pass or
RED execution is claimed. The authorised API-staged repair requires fresh
installed-hook replay and all hosted checks at its exact head before merge,
then separate receiving-main verification. Actual receipts remain with PR225.
