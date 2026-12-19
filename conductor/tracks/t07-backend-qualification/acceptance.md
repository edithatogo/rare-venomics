# T07 — selected backend acceptance

**Updated 15 December 2026 Australia/Brisbane.** This acceptance record
documents the backend selection decision for the T07 milestone
`T07.selected_backend`. It does not create or amend scientific admission,
protocol freeze, or execution authorisation.

## Decision

| Stage | Status | Evidence |
| --- | --- | --- |
| Native R reference route (SeSAMe 1.28.1, limma 3.66.0, missMethyl 1.44.0, BiasedUrn 2.0.12, GO.db/org.Hs.eg.db 3.22.0, minfi 1.56.0, HM450 hg19 annotation 0.6.1) | **Selected** | [Native reference candidate](selected-contract.md#native-reference-candidate), [PR #17 receiving](https://github.com/edithatogo/rare-omics-atlas/pull/17), [PR #23/24 corrected control route](https://github.com/edithatogo/rare-omics-atlas/pull/24), [PR #27 regional acceptance](https://github.com/edithatogo/rare-venomics/pull/27), [PR #55 full reference and named-consumer receiving](https://github.com/edithatogo/rare-venomics/pull/55), [private selected40 QC execution](https://github.com/edithatogo/rare-venomics/blob/main/research/qualification/t01-selected40-qc-execution-2026-12-10.json), [canonical history](https://github.com/edithatogo/rare-venomics/blob/main/research/qualification/canonical-kabuki-admission-discovery-history-receiving-2026-12-10.json) |
| Rust limma-rust route (LM00–LM03) | **Held** | [Full-exchange receiving](https://github.com/edithatogo/rare-venomics/blob/main/research/qualification/pr188-follow-on-2026-12-12/full-exchange-receiving.json) (722 n22 / 20 n18 relative-t failures), [synthetic qualification](https://github.com/edithatogo/rare-venomics/blob/main/scripts/qualify_limma.py), [WP-LIMMA-FOLLOWON-01](https://github.com/edithatogo/rare-venomics/blob/main/conductor/work-packages/WP-LIMMA-FOLLOWON-01.json), [WP-LIMMA-PIN-REPAIR-01](https://github.com/edithatogo/rare-venomics/blob/main/conductor/work-packages/WP-LIMMA-PIN-REPAIR-01.json) |
| Rust optional branches (LM04–LM05) | **Not started** | [Dependencies conditional_rust_route](https://github.com/edithatogo/rare-venomics/blob/main/conductor/dependencies.json) |
| SeSAMe.rs SRS-02/SRS-03 (tools/sesame-rs) | **Held** | [WP-T07-SESAME-SRS02-01](https://github.com/edithatogo/rare-venomics/blob/main/conductor/work-packages/WP-T07-SESAME-SRS02-01.json), [WP-T07-SESAME-SRS03-01](https://github.com/edithatogo/rare-venomics/blob/main/conductor/work-packages/WP-T07-SESAME-SRS03-01.json), [DPB atomic](https://github.com/edithatogo/rare-venomics/blob/main/conductor/archive/t07_dpb_atomic_20261219/work-package.json) |

## Rationale

The native R reference route is the only backend with:

- Completed selected40 QC on the qualified private runtime (40 assays,
  zero failed QC attempts); later interrupted and failed downstream attempts
  remain in the source-bound history and completion receipts
- Independent receiving of all preprocessing (QCDPB), inference (limma),
  enrichment (missMethyl, Reactome v98), and annotation stages
- Original first-CpG acceptance at source `7007811e` under protocol
  `86911df6`; the separately received [resumption][cpg-completion] at
  `fc490de0` retains its own source and runtime binding
- Independent arithmetic verification of all 12 discovery/replication
  inference cells and three E3 summaries
- Actual revision-bound execution evidence on both free standard hosted
  runners (native reference workflows) and the documented approved private
  route (selected40)

The Rust limma-rust route (LM00–LM03) has completed synthetic qualification
for the named v1 contract (`limma-named-contrasts-v1` at
`c08c53943a7acb9c6a1152df8d79e27cffe7199b`) but the full-scale numerical
compatibility exchange on 408,966-feature HM450 matrices retains 722 n22 and
20 n18 relative-t failures (maximum absolute delta ~7e-11 in t-statistic)
attributable to OpenBLAS/LAPACK dispatch differences. Per the
[rust_fallback][rust-fallback] declaration, the qualified reference route does
not depend on completion of the optional Rust route.

The SeSAMe.rs workspace (SRS-02 raw signals, SRS-03 Q/C preprocessing, DPB
atomic rollback) is synthetically qualified on invented fixtures only;
real-array IDAT compatibility, D/P/B normalisation stages, and scientific
cohort admission remain unqualified and held.

## Feeding T02/T03

Only the **selected native R reference route** is authorised for the qualified
first-CpG route. The held Rust route and SeSAMe.rs stages are not admitted for
scientific consumption. Downstream regional/pathway inference (`T02.results`)
and cross-disease contrasts (`T03`) receive no automatic acceptance from this
first-CpG backend selection and remain conditional on separate estimand
freezes, cohort admission, and covariance/inter-gene correlation qualification
under `WP-T02-REGIONAL-PATHWAY-01` and `T03`.

## Execution route compliance

- Native reference qualification: free standard GitHub-hosted runners
  (native-reference.yml, native-qc-export-replay.yml,
  native-method-qualification.yml)
- Private selected40 QC: documented qualified private runtime; official
  owner-device acceptance remains a separate unobserved route
- No restricted human-level data processed on public hosted runners

## Evidence links

- Full-exchange receiving (Rust):
  `research/qualification/pr188-follow-on-2026-12-12/full-exchange-receiving.json`
- Native reference candidate:
  `research/qualification/t07-native-reference-candidate.md`
- Canonical Kabuki admission history:
  `research/qualification/canonical-kabuki-admission-discovery-history-receiving-2026-12-10.json`
- Selected40 QC execution:
  `research/qualification/t01-selected40-qc-execution-2026-12-10.json`
- Selected40 primary M independent review:
  `research/qualification/selected40-primary-m-independent-review-v2-2026-12-10.json`
- Protocol freeze (SHA-256 `86911df6...`):
  `research/qualification/first-science-2026-12-10/protocol.md`
- N1 search receipt:
  `research/qualification/first-science-2026-12-10/n1-search-2026-12-10.json`
- Synthetic Rust qualification script:
  `scripts/qualify_limma.py`
- Synthetic SeSAMe.rs SRS-02 qualification:
  `research/qualification/sesame-rs-srs02-signals-2026-12-12.md`
- Synthetic SeSAMe.rs SRS-03 qualification:
  `research/qualification/sesame-rs-srs03-qc-2026-12-12.md`

## Limitations

- This acceptance covers first-CpG backend selection only. Scientific admission
  of cohorts, regional/pathway results (`T02.results`), cross-disease contrasts
  (`T03`), and replication remain separate gates.
- The held Rust route may be revisited if a demonstrated consumer blocker
  requires it; no mandatory porting queue exists.
- SeSAMe.rs real-array compatibility, QCDPB normalisation, and production
  ingestion are not qualified.
- Official owner-device acceptance for the private selected40 workload
  remains an unobserved separate route; it is not a prerequisite for this
  backend selection.

## Recorded milestone scope

The [dependency registry][rust-fallback] remains authoritative. This record
makes no milestone transition:

- `T07.selected_backend` is already **complete** for the accepted first-CpG
  route, including its separately received source-bound resumption.
- `T02.results` remains **in_progress** for regional/pathway and wider P1
  scope. Regional/pathway readiness still requires separate estimand freezes
  and covariance/inter-gene correlation qualification on the admitted cohort.
- `T03.results` remains **planned**, with its own cross-disease admission
  and N1 conditions.

[rust-fallback]: https://github.com/edithatogo/rare-venomics/blob/main/conductor/dependencies.json
[cpg-completion]: ../../../research/qualification/kabuki-cpg-completion-2026-12-10.json
