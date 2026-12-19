# SeSAMe numerical and masking repair plan

Status: planned; diagnosis reviewed on 19 December 2026. No source repair,
new numerical qualification or performance measurement is claimed here.

Owner: `WP-T07-PERFORMANCE-RUST-01`, within the existing T07 technical
preprocessing and Rust qualification responsibilities. Keep implementation in
the existing `meth-preprocess`, `meth-io` and `meth-types` workspace members;
these repairs do not require another crate or repository.

## Scope and source identities

The current-source diagnosis uses rare-venomics main
`ed0815134a17836e741d0c92c06dd3ff6a9236ec`. The [Rust DPB
implementation][rust-dpb]
has blob `c2bd2e3e6a58dbb1518c6b46041c585e9491be69`.
The retained comparison uses the original reference identities and inputs in
its [frozen contract][contract] and [receipt][receipt]. Read those identities
again before execution; a later source revision requires its own receipt.

Reference functions inspected for this diagnosis are unchanged R SeSAMe at
`8b1fcfaed89b28e0def8b031a81611a0a770053c` and C SeSAMe at
`f6713747181764e0b7a97b64c3c0d52ab9d82703`. The [R adapter][r-adapter]
executes pinned source functions with an explicit annotation-cache adapter.
This is not evidence of a fully installed sesame/sesameData package.

The implementation gaps below are source observations. Their contribution to
each observed error count is a hypothesis until an isolated replay measures it.
Do not call the discrepancies floating-point noise or relax a tolerance.

## Retained evidence, not a new run

The existing [complete receipt][receipt] includes direct supplementary
`R_vs_Rust` comparisons. Reuse these; do not build another comparator.

- **Platform:** EPIC, 866,553 rows **Retained R versus Rust result:** raw/Q/QC
  exact; QCD onward held **Consequence:** Rust assembly is not the cause of the
  separate C missing-address defect

- **Platform:** EPIC **Retained R versus Rust result:** 6,628 mask differences
  at QCDP and QCDPB **Consequence:** Investigate D and P independently before
  end-to-end replay

- **Platform:** EPICv2, 937,690 rows **Retained R versus Rust result:** raw/Q/QC
  exact; QCD onward held **Consequence:** Preserve the passing early stages
  while repairing DPB

- **Platform:** EPICv2 **Retained R versus Rust result:** 1,361 mask differences
  at QCDP and QCDPB **Consequence:** Require zero unexplained mask differences
  before replacement

These counts describe the retained candidate, not a candidate produced by this
plan. The earlier [audit][audit] passing means that failures were faithfully
reported; it does not mean that Rust preprocessing passed numerical parity.

## Source-grounded discrepancy register

### D: dye-bias correction

The [pinned nonlinear R method][r-dye] builds original Type-I Green and Red
distributions, normalizes each to the other, and maps both channels to their
midpoints. It includes masked Type-I probes with the default `mask = TRUE`.
Type-II probes receive the fitted correction but do not fit the distributions.
Ties use mean ranks during quantile normalization and mean knots in `approx`;
the [C numerical characterization][c-numerics] records the former rule.
Extrapolation is additive above the support and proportional below it.

The inspected Rust method instead includes Type-II values in its fitting pools,
maps only Red onto Green, leaves Green unchanged, uses a different tie mapping,
and scales above the upper support. This is a different computation, with a
plausible explanation for the large continuous discrepancies beginning at QCD.

The reference also calculates RGdistort from Type-I total intensities and
masks Type-I Green probes if the value is missing or greater than 10.
The [QC definition][r-qc] and [total-intensity default][r-sesame] include masked
probes in that diagnostic. Rust currently lacks that D-stage mask behavior.
The linear method also differs: the reference scales both channels to the
mean unmasked in-band intensity, whereas Rust uses a Red-to-Green median ratio.
Qualify linear correction separately if it remains a supported capability.

Repair the complete declared D behavior together: pool membership, both maps,
ties, extrapolation, RGdistort masks, and degenerate-input outcomes. A midpoint
change alone must not be represented as a complete D repair.

### P: detection probabilities and masks

The [pinned pOOBAH method][r-detection] removes the platform background-mask
probes from OOB pools and, by default, appends negative-control signals. With
100 or fewer nonmissing background observations in either channel, that
channel uses the reference empirical prior `1:1000`.

Rust currently has no external background-mask input, does not include the
negative controls, and rejects some empty-pool cases instead of applying the
reference sparse-pool behavior. It already compares both channels and preserves
a present channel when the other is absent; retain those received repairs.

Make background exclusions and negative-control provenance explicit inputs to
the same shared pool construction used by P and B. A Q mask is not a substitute
for a background mask. Preserve literal probe IDs, order, pool multiplicities,
measured zeros, missing signals, and exact `p > threshold` masking semantics.
Do not replace floating-point corrected signals with an integer histogram.

### B: noob background correction

The [pinned noob method][r-background] uses the same declared background
selection and negative controls. It leaves the assay unchanged if either
background pool has fewer than 100 strictly positive values. For fitting, zeros
become one; background values at or above median plus ten IQR are excluded.
It uses MASS Huber location for background and foreground, fixed MAD scale,
and `alpha = max(foreground_location - background_location, 10)`.

Rust currently uses an untrimmed median/MAD background, a sigma floor of one,
and an arithmetic foreground mean. These are distinct estimators. Correct pool
construction before attributing residual errors to the norm-exp tail kernel.
Qualify Huber convergence, its stopping rule, summation, zero-MAD behavior,
and the final norm-exp calculation independently. Do not silently inherit the
[C zero-MAD fallback][c-numerics] where its documented R reference errors:
declare the compatibility boundary.

### Derived beta values and mask provenance

The [reference getBetas][r-sesame] applies
`max(M, 1) / max(M + U, 2)` at every stage. Rust's post-D/P/B
`refresh_derived_views` calls `corrected_beta`, which computes `M / (M + U)`
and returns NaN for `(0, 0)`. Low and zero intensities therefore remain a
separate source of value and missingness differences after a D correction.

Qualify the SeSAMe-derived view explicitly; preserve the generic helper's
public meaning if it serves other consumers. Keep beta and M-value definitions
separate. Add D mask provenance without relabeling it as a Q or
channel-inference
failure. Audit all readers of pre-detection masks, including the independent
DBP clone in [sample QC][rust-qc], and preserve rollback after failed stages.

### C reference: unsorted address lookup

The retained [technical review][technical-review] established a separate C
lookup defect: the reader preserves field-102 order while its lookup assumes
ascending addresses. It reported 23,646 false-missing EPIC probe rows; the
91,290 aggregate NA mismatches count disagreements across several fields and
must not be described as 91,290 unique probes.

Repair the lookup at its owner or carry a reviewed, pinned reference patch.
Test identical address/value pairs under sorted, reversed and shuffled axes,
including genuinely absent addresses and duplicate-address rejection. Preserve
original bytes and order; do not silently sort input files to make a comparison
pass. Keep original C failures and the supplemental R/Rust comparison intact.
An updated C reference requires a new identity and qualification receipt.

## Executable implementation sequence

Each item below needs a runnable command and retained result before completion.
Use the existing hosted verification and technical-array workflows; eligible
work runs on free standard public runners with declared resource limits.

- [ ] SR-01: Freeze a supplementary repair contract identifying source commits,
  original input and annotation hashes, supported options, stage order,
  complete expected rows, exact masks/channels/missingness and tolerances.
  Identify each intentional difference between C and R; neither is an
  infallible oracle for every degenerate input.
- [ ] SR-02: Extend the existing technical adapter with a bounded synthetic
  stage-input route. Feed the same frozen upstream signals to each D, P or B
  implementation independently. Do not allow errors in D to disguise P or B
  defects. Retain the independent R source and comparator outside Rust.
- [ ] SR-03: Repair complete D semantics and beta views, including RGdistort
  mask provenance and the QC consumers. Keep linear support separately named
  and held until its contract is met.
- [ ] SR-04: Add validated background-mask and control inputs; repair P with
  shared pool lineage and reference sparse-background behavior. Record pool
  membership/counts without publishing restricted probe-level observations.
- [ ] SR-05: Repair B pooling, capping and Huber estimation, then qualify the
  norm-exp kernel. Report convergence failure explicitly; never promote an
  arbitrary fallback as numerical equivalence.
- [ ] SR-06: Repair and independently qualify the C address lookup separately.
  Preserve the previously accepted R route and all original failed receipts.
- [ ] SR-07: Run complete six-stage EPIC and EPICv2 qualification against the
  frozen original families, plus the scoped HM450 and platform contracts already
  supported. Compare direct R/Rust as well as original and repaired C routes.
- [ ]  SR-08: Complete independent review, exact-tree strict CI and
      installed-hook
  replay, then receive the bounded method on main. Update technical readiness
  only from observed accepted evidence. Scientific and cohort admission remain
  separate; keep unsupported options held.
- [ ] SR-09: Establish uninstrumented performance baselines on the accepted
  implementation, then optimize with paired parity/performance regression
  checks. Do not benchmark the wrong method as the replacement target.

## Required validation matrix

- **Boundary:** D pools **Required falsification and known answers:** Type-II
  outliers cannot change fitted Type-I maps; masked Type-I probes participate
  under the default; both maps use original signals

- **Boundary:** D interpolation **Required falsification and known answers:**
  Equal/unequal pool lengths, nonlinear targets, repeated ties, exact knots,
  interior fractions, zero values, both extrapolation tails

- **Boundary:** D degeneracy **Required falsification and known answers:**
  Missing channel, all-zero support, one unique knot, absent signals, RGdistort
  missing/just below/exactly/just above 10

- **Boundary:** P pools **Required falsification and known answers:**
  Background-mask exclusion independent of Q; negative controls present/absent;
  repeated signals; 100 versus 101 observations

- **Boundary:** P decisions **Required falsification and known answers:** Both
  channels missing, one present, opposite-channel maximum, exact threshold and
  adjacent binary64 values, fractional corrected signals

- **Boundary:** B estimation **Required falsification and known answers:** 99
  versus 100 positive backgrounds, zeros, upper-cap equality, outliers, zero
  MAD, Huber stopping/convergence and alpha floor

- **Boundary:** B tails **Required falsification and known answers:** Ordinary
  and extreme normal-exp arguments, high-precision mathematical oracle versus
  frozen reference semantics, finite/NA status

- **Boundary:** Views/state **Required falsification and known answers:**
  `(0,0)` and near-floor betas, exact masks and mask reasons, preserved raw
  values, failed-stage rollback and retry equivalence

- **Boundary:** C lookup **Required falsification and known answers:** Address
  permutation invariance, genuinely missing addresses, duplicate rejection and
  unchanged original input hashes

- **Boundary:** Full export **Required falsification and known answers:**
  Complete IDs/order/rows/fields, every mask and missingness disagreement, no
  averaging or dropping failures

Use property and metamorphic checks where they express real invariants,
alongside
independent known answers. Add mutation tests that alter masks, remove a stage,
drop/reorder rows, substitute NA for zero, widen a tolerance or switch an
oracle.
All such corruptions must be rejected. Maintain f64 for the qualified numerical
contract; separately test any binary32 export against its own declared format.

## Acceptance and maturity

Keep the current contract's exact raw/Q/QC comparisons and later continuous
gate of absolute error at most `1e-12` **or** relative error at most `1e-12`.
Masks, channels, identities and missingness are discrete contracts; require
exact agreement within the supported scope. The receiving comparator must
retain denominators, paired finite/NA counts, maxima, and honest unknown
metrics.
Add RMS/ULP diagnostics as supplementary evidence, never replacement gates.

Progress from synthetic component conformance to complete technical arrays,
supported-platform qualification, parallel shadow use, and observed receiving
acceptance. Keep reference fallback, versioned capabilities, reproducible pins,
rollback, negative controls, public API error contracts and performance budgets
through maintenance. Follow existing Rust formatting, linting, unsafe-code,
dependency and release policies. Keep `publish = false` until the existing
release process authorizes distribution; public crate names are not reserved
by this plan. Recheck upstream fixes before writing a new implementation.

This document closes the diagnostic ambiguity and defines the repair work. It
does not close the SeSAMe discrepancy or claim that the planned checks ran.

[rust-dpb]: https://github.com/edithatogo/rare-venomics/blob/ed0815134a17836e741d0c92c06dd3ff6a9236ec/tools/sesame-rs/crates/meth-preprocess/src/dpb.rs
[rust-qc]: https://github.com/edithatogo/rare-venomics/blob/ed0815134a17836e741d0c92c06dd3ff6a9236ec/tools/sesame-rs/crates/meth-preprocess/src/qc.rs
[contract]: https://github.com/edithatogo/rare-venomics/blob/ed0815134a17836e741d0c92c06dd3ff6a9236ec/research/qualification/rare-disease-foundations-2026-12-14/technical-array-comparison/contract.json
[receipt]: https://github.com/edithatogo/rare-venomics/blob/ed0815134a17836e741d0c92c06dd3ff6a9236ec/research/qualification/rare-disease-foundations-2026-12-14/technical-array-comparison/receipt.json
[audit]: https://github.com/edithatogo/rare-venomics/blob/ed0815134a17836e741d0c92c06dd3ff6a9236ec/research/qualification/t07-sesame-parity-audit-2026-12-15/README.md
[technical-review]: https://github.com/edithatogo/rare-venomics/blob/ed0815134a17836e741d0c92c06dd3ff6a9236ec/research/qualification/rare-disease-foundations-2026-12-14/review-technical-comparison.json
[r-adapter]: https://github.com/edithatogo/rare-venomics/blob/ed0815134a17836e741d0c92c06dd3ff6a9236ec/scripts/tests/technical_array_reference.R
[r-dye]: https://github.com/zwdzwd/sesame/blob/8b1fcfaed89b28e0def8b031a81611a0a770053c/R/dye_bias.R
[r-detection]: https://github.com/zwdzwd/sesame/blob/8b1fcfaed89b28e0def8b031a81611a0a770053c/R/detection.R
[r-background]: https://github.com/zwdzwd/sesame/blob/8b1fcfaed89b28e0def8b031a81611a0a770053c/R/background.R
[r-qc]: https://github.com/zwdzwd/sesame/blob/8b1fcfaed89b28e0def8b031a81611a0a770053c/R/QC.R
[r-sesame]: https://github.com/zwdzwd/sesame/blob/8b1fcfaed89b28e0def8b031a81611a0a770053c/R/sesame.R
[c-numerics]: https://github.com/zhou-lab/sesame/blob/f6713747181764e0b7a97b64c3c0d52ab9d82703/src/numerics.c
