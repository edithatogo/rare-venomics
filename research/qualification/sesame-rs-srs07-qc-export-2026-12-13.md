# SeSAMe.rs SRS-07 QC, export, and QCDPB pipeline qualification

Date: 13 December 2026 (Australia/Brisbane). Bounded CPU-only extension of
`tools/sesame-rs/crates/meth-preprocess` implementing SRS-07 sample QC
(`sesame-hm450-qc-v2`), independent `bisConversionControl` (GCT),
deterministic `.10g` / `binary32 .6g` formatters, `.cg` and `CellFlags` binary
exchange, `LimmaMValueExchange`, and the chained `PreprocessedAssay::run_qcdpb`
entrypoint.

## Implemented scope

- **Sample QC (`src/qc.rs`):** `compute_sample_qc` and
  `compute_sample_qc_with_pre_mask` implement `sesame-hm450-qc-v2` semantics
  from `research/native-qc-semantics.md`. Absent-signal `pOOBAH` failures
  (`p == 1.0`) are finite detection failures included in `frac_dt*`
  denominators and excluded from `num_dtna` / `frac_dtna`; `frac_dt_masked`
  uses the pre-detection mask; beta QC metrics run on an independent
  `D -> B -> P` (`dyeBiasNL` -> `noob(15.0)` -> `pOOBAH`) clone without
  mutating the main assay; empty denominators preserve `f64::NAN`.
- **Independent GCT (`bis_conversion_control`):** intersects `ext_c_ids` and
  `ext_t_ids` against raw Type-I Red (`ProbeChannel::Red`) probes, ignores
  probe masks, omits missing `mg`/`ug` green values per mean, and returns
  `f64::NAN` on empty pools or zero denominator.
- **Deterministic serializers (`src/qc.rs`, `src/export.rs`):**
  `format_qc_sig10` and `format_pval_f32` implement `.10g` and
  `binary32 -> .6g` formatting with `"NA"` for non-finite inputs. Little-endian
  `.cg` (`f32`/`f64`) and `CellFlags` serializers/deserializers fail closed with
  `PreprocessError::InvalidExportBytes` on byte-length mismatch and
  `PreprocessError::Contract(ContractError::InvalidFlags)` on undefined bits.
- **Downstream exchange & pipeline (`src/export.rs`, `src/lib.rs`):**
  `LimmaMValueExchange` exposes zero-copy `DenseRef<'a, f64>`, `AxesRef<'a>`,
  `&'a [CellFlags]`, and `ValueOrigin` for single-sample `limma-rust` intake.
  `PreprocessedAssay::run_qcdpb` executes optional `Q -> C -> D -> P -> QC -> B`
  and emits `QcdpbPipelineReport`.

## Boundaries

- `#![forbid(unsafe_code)]`; zero new dependencies in `Cargo.toml` or
  `Cargo.lock`.
- Qualified on deterministic synthetic IDAT fixtures
  (`tests/qc_export_srs07.rs`) and full workspace checks on Rust 1.95.0; full
  real-IDAT parity against C/R remains gated by downstream SRS-07/SRS-08
  comparator runs.
