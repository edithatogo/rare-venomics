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
  mismatches (`PreprocessError::MaskLengthMismatch`), blank probe IDs
  (`PreprocessError::BlankProbeId`), repeated full source identifiers
  (`ContractError::DuplicateId`), or an unrepresentable finite sum
  (`PreprocessError::ReplicateSumOverflow`). Distinct suffixed probes under
  the same canonical locus remain valid replicates.

## Integration review and repairs

Independent source review of PR #254 at
`693b51868742741ab84131921e670c7697ef10b1` identified two defects:

- Summing two maximum finite values overflowed before division. MeanObserved
  now fails explicitly when the running sum is not representable. This is a
  numerical-range limit, not an invented biological threshold. It may reject
  a representable final mean when its intermediate sum is unrepresentable.
  FirstSource does not compute an unnecessary sum and retains the first finite
  observation even for those inputs.
- Repeated full probe IDs were counted as extra replicates. Full-ID uniqueness
  is now checked before grouping, using the existing duplicate-axis error.
  Tests distinguish repeated source IDs from valid shared locus prefixes.

The original review and regression counterexamples remain in the PR history.
The local full baseline failed because native Rust and scanner tools were
unavailable; it is not an acceptance receipt. The repaired candidate requires
the installed native-hook replay and complete current hosted checks.

## Boundaries

- `#![forbid(unsafe_code)]`; zero new dependencies in `Cargo.toml` or
  `Cargo.lock`.
- Acceptance uses deterministic known-answer tests (`tests/platform_srs08.rs`)
  and full workspace checks on Rust 1.95.0. Full real-IDAT EPIC/EPICv2 parity
  against C/R remains gated by downstream SRS-08 comparator runs.
