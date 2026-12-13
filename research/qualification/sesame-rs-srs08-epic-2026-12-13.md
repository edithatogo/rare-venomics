# SeSAMe.rs SRS-08 EPIC and EPICv2 replicate collapse qualification

Date: 13 December 2026 (Australia/Brisbane). Bounded CPU-only extension of
`tools/sesame-rs/crates/meth-preprocess` implementing SRS-08 platform
identifiers (`ArrayPlatform`), EPICv2 replicate suffix parsing
(`parse_epicv2_prefix`), and deterministic replicate collapse
(`collapse_replicates`).

## Implemented scope

- **Platform enumeration (`src/platform.rs`):** `ArrayPlatform` defines
  `Hm450`, `Epic`, and `EpicV2`, with `as_str` (`"HM450"`, `"EPIC"`,
  `"EPICv2"`) and `has_replicate_probes`.
- **EPICv2 suffix parsing (`parse_epicv2_prefix`):** Separates canonical
  locus prefixes from standard Illumina EPICv2 replicate suffixes matching
  `[TB][CO][0-9]+` after `_` while preserving non-replicate and un-suffixed
  probe identifiers intact.
- **Replicate collapse (`collapse_replicates`):** Groups replicates by
  canonical locus prefix in deterministic first-seen order under
  `ReplicateCollapseRule::FirstSource` or
  `ReplicateCollapseRule::MeanObserved`. Reports `CollapseAuditSummary`
  (`input_probes`, `canonical_loci`, `duplicate_groups`, `unmeasured_loci`,
  `conflicting_channel_groups`), preserves `f64::NAN` for loci with no finite
  observation without synthetic imputation, and fails closed on length
  mismatches (`PreprocessError::MaskLengthMismatch`) or blank probe IDs
  (`PreprocessError::BlankProbeId`).

## Boundaries

- `#![forbid(unsafe_code)]`; zero new dependencies in `Cargo.toml` or
  `Cargo.lock`.
- Qualified on deterministic known-answer tests (`tests/platform_srs08.rs`) and
  full workspace checks on Rust 1.95.0; full real-IDAT EPIC/EPICv2 parity
  against C/R remains gated by downstream SRS-08 comparator runs.
