# T07: private M/design receiving

Observed 10 December 2026, Australia/Brisbane. This increment implements the
production input boundary needed after cohort adjudication and design review.
It validates private inputs and reports feature-family readiness without fitting
disease effects. Scientific admission and N1 remain separate.

## Behavior and reuse

The receiver binds the selected manifest, original QC producer, every serialized
assay output, independent assay decisions, the actual design receipt and the
qualified coordinate reference. It copies literal M/NA values for every one of
the 408,966 named features into separate study bundles with opaque sample axes.
It reuses the existing categorical design and native family arithmetic.

The original synthetic reader and inference entry remain synthetic-only. The
explicit private candidate entry performs validation only, and a direct fit
guard rejects private axes before limma. Existing complete-case, missingness,
rank and residual-degree rules are unchanged. There is no imputation, new sample
retention threshold, numerical tolerance change or automatic cohort admission.

This is the smallest shared input capability for the T02 consumer. V01 clinical
events and V02 animal evidence do not consume HM450 matrices, so no generic
cross-stream analytical framework is introduced. Optional Rust qualification
does not become a prerequisite for the established R route.

## Observed qualification

The [machine-readable receipt](t07-private-m-receiver-2026-12-10.json) binds all
six source/test blobs, current checks and the earlier fixed-width qualification.
The [independent source review](t07-private-m-receiver-2026-12-10/independent-source-review.md)
accepts these exact source bytes for integration, subject to the existing hosted
and native-hook gates.

- Current-base focused Python checks passed: 12 receiving tests and 14 design
  tests under Python 3.15.2.
- The complete native regression passed under R 4.5.2 and limma 3.66.0, including
  the private fit guard, 20 permutations, 18 invalid-file cases and ten mutated
  studies. Its [summary](t07-private-m-receiver-2026-12-10/native-summary.tsv),
  [source identities](t07-private-m-receiver-2026-12-10/native-source-hashes.tsv)
  and [execution log](t07-private-m-receiver-2026-12-10/native-tests.log) are retained.
- Both local full Strict attempts failed the same 35 checks out of 48. Missing
  Rust and scanner tools prevent full local qualification. Python lint, format
  and strict types passed; the 400-test harness had one missing-Gitleaks failure.
- Local hook installation exited 2 because its required external scanner paths
  were unavailable. No local commit or hook bypass was attempted. The authorised
  API-staging route requires the actual hosted installed-hook replay.

The first native invocation lacked the test CLI arguments and exited 1. The
correct invocation passed; this operational failure remains in the receipt.
Earlier source qualification exercised 408,966 features and eight invented
samples, preserving all 40 NA tokens and all rows. That execution was an
engineering fixture and is not evidence of selected-cohort acceptance.

## Receiving and next scientific boundary

Require the exact current-base native-hook tree and applicable hosted checks
before merge, then verify receiving main. A later source-bound design receipt
must name the refactored design receiver hash. Preserve the same independently
frozen assay decisions when recreating that receipt.

Only after actual adjudication, design readiness and private matrix receiving
can a separately qualified production inference entry consume the admitted
cohort and frozen N1. No actual cohort matrix or disease effect is included in
this increment. T01, T07 and T02 scientific parents remain open.
