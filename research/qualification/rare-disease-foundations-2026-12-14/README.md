# Rare Disease engineering foundations — 14 December 2026

`WP-RD-FOUNDATIONS-01` implements the remaining bounded engineering package
against main `cac228deb8557f4e65753d14de4d4e887ace5fbe`. Its scope is public
reference metadata, explicit observed-value contracts and invented synthetic
execution. The package adds no participant data or scientific result and
does not change a dependency milestone, N1/N2 decision or default limma pin.

Receiving was reconciled to
`1e4f22b0f345c881f647d3d41ab703749da4258f` after assurance PR #265 landed.
Its six changed paths do not overlap this package's implementation. The
assurance metadata and dependency update are preserved from current main.
Subsequent T06 reference reconciliation PR #266 was received at
`47d4c0125a817125714b87be985022516a77442c`. Its four documentation paths
also do not overlap this package. The recorded local hook receipt binds the
prior current-base candidate; the authorised API staging route requires a
fresh hosted installed-hook replay on the final PR merge tree.

## Implemented boundaries

- **EPIC/EPICv2 references.** Ten pinned objects; complete positional census,
  raw-ID lineage and conflict accounting. Remaining: Opaque mask bits/rows and
  real-array C/R/Rust parity.
- **SRS-09 observed M.** Checked borrowed views, direct QCDPB bridge, named
  CSV and full status companion. Remaining: Declared provenance is not proof
  of measurement; weighted and production interfaces are unqualified.
- **SRS-09 execution.** Actual separate Rust processes at unchanged limma
  pin; closed-form ordinary-statistic oracle. Remaining: Consumer requires
  positive residual df for every selected row.
- **SRS-10 mapping.** Exact source/target axes, explicit dispositions,
  replicate policy and source lineage. Remaining: Real source/build mapping
  and C/R comparator acceptance.
- **T02 foundations.** Frozen five-region and three-pathway synthetic
  receivers using existing Brown/CAMERA/BH code. Remaining: Real
  estimand/calibration, covariance and cohort admission.
- **T03 foundations.** FE/DL/PM and leave-one-study-out receiving with full
  families and ordinary SE. Remaining: Shared-control joint contrasts and
  scientific E4.
- **Optional factor core.** Exact artifact bytes and bounded
  structural/domain scan. Remaining: Model runtime, orthogonality and
  independent scientific benchmark.

## Platform reference qualification

The [contract][platform-contract] pins all ten EPIC B5 and EPICv2 A2 objects
at InfiniumAnnotation commit
`678acbeddfb746c1ddfa24c5c1ca9f5197a61ee2`. The driver verifies byte counts,
SHA-256 and Git blob identity before parsing. The acquisition and gzip
readers have explicit object, line, row, decompression and deadline bounds.

The [repaired actual receipt](platform-receipt.json) records these totals:

| Measure | EPIC B5 | EPICv2 A2 |
| --- | ---: | ---: |
| Full probe rows | 866,553 | 937,690 |
| Recognized CpG rows | 862,927 | 933,252 |
| Distinct CpG groups | 862,927 | 926,858 |
| Replicated groups | 0 | 5,222 |
| Additional replicate rows | 0 | 6,394 |

All 718,960 common groups are retained: 718,830 share a unique anchor and
channel; 110 have replicate conflicts; ten have different coordinates; six
have different strands; one has a different channel; and three occupy an
anchor shared with another CpG group. EPIC-only and EPICv2-only counts are
143,967 and 207,898 respectively. The comparison includes every explicit
hg38 contig and mapQ category, unlike the separate historical autosomal
HM450/EPIC census. It does not define a measured-array analysis universe.

Full probe identifiers remain literal in parsing and ordered lineage
hashes. Replicate groups do not acquire a chosen representative. Both mask
files and their virtual-offset indices are pinned and checked structurally;
the 24 EPIC and 25 EPICv2 tracks remain opaque. Mask bits, mask row counts and
provider `M_general` exclusions are not recomputed. The receipt therefore
states `passed_reference_structure_only`, with mask semantics, real-array
parity and scientific admission false. Raw reference files were temporary
and were removed. The [initial receipt](platform-initial-receipt.json)
preserves the earlier driver observation before Git-blob enforcement.

## Observed M and measured-locus contracts

`ObservedValuesRef` retains borrowed original values, flags, exact axes and
units. Latent/imputed values, infinities, contradictory missingness and
out-of-range beta values reject. A held finite measurement remains visible
in the source plane; its analysis value becomes missing. The direct
`PreprocessedAssay::observed_m_value_view` bridge uses unmasked M-values and
unaltered flags, including finite channel-failed observations.

`NamedLimmaInput` requires M scale, matching sample and coefficient order,
finite design/contrast values and no weights. The separate-process CSV
writers preserve full identities, roundtrip FP64 and a mandatory status
companion. The upstream synthetic consumer does not read that companion;
the receiver must retain it.

`MappingPlan` receives a complete explicit mapping declaration, never an
inferred suffix/coordinate conversion. It preserves target order, source
membership, ambiguity, protected holds and source-status unions.
`FirstSource` and `MeanObserved` are different declared policies. A mean is
an observed aggregate, with source lineage and contributing counts; it is
not an individual raw cell. Wholly unobserved common targets stay in the
declared family. Overflow rejects rather than becoming a missing result.

## Actual pinned-source interoperability

The unchanged limma source is
`c08c53943a7acb9c6a1152df8d79e27cffe7199b`. The original eight-feature
attempt [failed](integration-first-attempt.json), with its
[actual log](integration-first-attempt.log) retained. The producer requires
positive residual degrees of freedom for every feature, so the wholly held
and absent rows cannot enter that interface.

The [final driver receipt](integration-receipt.json) records three actual
process calls: the Rust typed fixture exporter, the expected full-fixture
rejection, and a fixed six-feature consumer demonstration. The original
eight-feature input and all 64 statuses are preserved under
[integration-artifacts](integration-artifacts/input/cell_status.csv).
There are 47 analysed values, eight finite held measurements and nine
missing cells. A source-bound selection receipt identifies the six chosen
teaching rows and two held rows before the fit. This is not a production
feature-selection algorithm.

Independent two-group arithmetic checks all six estimates, ordinary SEs,
unscaled SE factors and residual df: 24 numerical comparisons. The effects
are 0, 0.5, -1, 1.75, 0.35 and 0.8. Ordinary SE-squared values are 1/60,
1/120, 1/30, 5/96, 1/48 and 49/1500. The final feature has one missing case
observation and five residual df; the others have six.

Producer `adj_p_value` is independently checked as BH over six rows.
The separate receiving BH result uses all eight declared features, with
two null held records. Neither replaces the other. A reviewer demonstrated
that the earlier validator accepted a BH8 substitution as BH6; the final
validator and regression test reject that substitution. All numerical
tolerances and the existing independent-R eBayes gate remain unchanged.

## Regional/pathway and cross-study receiving

The [statistical note](statistical-receiving.md) and
[actual receipt](statistical-receipt.json) describe the frozen fixture.
Existing native receiving, Brown, CAMERA, BH, FE, DL, PM and leave-one-out
implementations supply the arithmetic. This package adds no statistical
engine. It retains five regions (two tested, three held) and three pathways
(two tested, one held), including all multiplicity denominators.

The receiver checks all 24 native synthetic sample declarations and
rejects shared declared people, families, samples or controls. Unknown or
shared covariance requires a separately qualified joint contrast. Ordinary
SE is the explicit meta-analysis input; moderated quantities remain separate.
Synthetic identity declarations do not establish real biological
independence, a genuine outcome-blind freeze or a real genome build.

## Optional factor-core artifact

The [static inspection receipt](integration-core.json) closes the earlier
byte-access gap for the pinned MethylGPT v1.1.2 `core.npz`: 302,218,214 bytes,
SHA-256
`ed23dcb65b03a3f195f4ca4b1b82a7262e7cb0358f4e20291a3e5ef0560c48c1`.
The existing bounded inspector checked four uncompressed NPY members:
49,156 means, a 49,156 by 1,536 factor matrix, 1,536 positive eigenvalues
and one positive variance scalar. It checked types, shapes, finite values
and declared parameter domains without pickle or a model runtime. The
temporary binary was removed and was not redistributed. Orthogonality,
model execution, checkpoint/runtime acceptance and scientific use remain
unqualified by this check.

## Review and verification

Independent agent contexts reviewed work they did not author:
[Rust assay/bioinformatics](review-rust.json),
[statistical receiving](review-statistics.json), and
[platform plus integration](review-platform-and-integration.json).
These are recorded automated reviews, not human peer review. Each retains
source hashes, attempted counterexamples, findings and limitations. The
integrator's [verification record](integration-verification.json) binds
targeted and repository-wide execution evidence. The
[panel index](review-panel.json) preserves the decision and remaining gates.

The new workflow uses pinned actions, read-only permissions and standard
Ubuntu runners. It retains public aggregate references and synthetic
evidence only. The full strict/native-hook and remote provider results are
recorded separately from workload and scientific acceptance.

For a new local interchange run from the repository root:

```bash
tools/hf-release/.venv/bin/python scripts/qualify_rare_disease_foundations.py \
  --output artifacts/verification/rare-disease-foundations/new-exchange
```

For a new reference census:

```bash
tools/hf-release/.venv/bin/python scripts/epic_reference.py \
  --output artifacts/verification/rare-disease-platform/new-receipt.json
```

Use the prescribed Python 3.15.2 and Rust 1.95.0 toolchain. The interchange
driver refuses an existing output directory. Paths in the actual integration
receipt's artifact map resolve relative to `integration-artifacts/` here.

[platform-contract]: ../../contracts/epic-platform-reference-v1.json
