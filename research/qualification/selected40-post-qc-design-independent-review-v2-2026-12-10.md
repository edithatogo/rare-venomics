# Actual post-QC design: independent receiving

**10 December 2026, Australia/Brisbane. Received for technical design readiness; N1 is not frozen.**

The exact actual private receipt `105f6ced47d41053d0739b3d37d0ec7697a146c5604eaf0a37ac6b04c04193cb` agrees with an independent source rejoin and numerical audit. Both study primary designs are ready for the next technical receiving step. All 40 assay decisions were already frozen as retain; none was changed after viewing the source or design consequences.

## What was actually checked

One actual independent reviewer context, `/root/design_review`, performed the biostatistical and source/code checks separately from the root execution. The reviewer had earlier reconstructed the source manifest and performed assay-only adjudication; this is not full blinding. The new source/covariate access was explicitly authorized only after the assay decisions were frozen.

All five retained original source files match their exact SHA-256 pins. A line-based GEO parser independently checks all 279 source assay identities, the exact selected 40 source roles, recorded sex, chip, array position and original IDAT URLs against the manifest. The selected declarations and all source/integrity/QC/adjudication links match. No person identity or new variant classification was inferred.

The reviewer independently built six full categorical design matrices and 120 leave-one-assay-out matrices. NumPy 2.3.5 SVD, with an absolute rank tolerance of 1e-10, checks rank; projection of the case unit vector onto the design row space checks estimability. This is independent arithmetic from the producer's rational elimination. Observed factor levels were rebuilt for each omission, consistent with the prospective design rule. Every reported field matches.

| Study | Model | Cases / controls | Rank / columns | Residual df | Ready LOO |
| --- | --- | --- | --- | --- | --- |
| GSE97362 | primary | 11 / 11 | 7 / 7 | 15 | 22 / 22 |
| GSE97362 | array_row | 11 / 11 | 12 / 12 | 10 | 22 / 22 |
| GSE97362 | array_row_column | 11 / 11 | 13 / 13 | 9 | 22 / 22 |
| GSE116300 | primary | 9 / 9 | 6 / 6 | 12 | 18 / 18 |
| GSE116300 | array_row | 9 / 9 | 11 / 11 | 7 | 17 / 18 |
| GSE116300 | array_row_column | 9 / 9 | 12 / 12 | 6 | 17 / 18 |

The replication position sensitivities each have a single leave-one-assay-out case-estimability failure. This confirms the recorded fragility; it does not justify deleting an assay or changing covariates. The primary sex/chip design remains ready in every single-omission check. These are algebraic design diagnostics, not biological effect estimates or a practical-effect acceptance threshold.

## Boundaries and next work

Source-reported separate recruitment is the accepted evidence tier; person/specimen/family identities and genetic relatedness remain unknown where unavailable. Full rank does not remove age, cell-composition, recruitment, variant-mixture or laboratory confounding. The strongest alternative remains that a future measured association could reflect those factors. The current-use institutional determination is already received and is not requested again.

The actual producing script has SHA-256 `c867516c5b13435e9212b4bd5c280c679c8b98439fb0c8fdf8332749ddcfa799`. The reviewed production M helper changes the script identity while retaining its design logic. The actual design receipt must therefore be refreshed on the integrated source before the no-fit M assembly run; this receipt remains historical evidence.

Actual M exchange, feature-specific validity/rank, the selected inference boundary, final admission and prospective N1 freeze remain separate. This review opened no M values, fitted no effects and did not inspect replication outcomes. No optional EPIC arm, extra port or new blanket human approval is required by this receiving step.

## Evidence and retained failure

The private detailed receiving record preserves every reconstructed matrix and omission; its SHA-256 is `3a849ff18ab81c84fa7fc18e5a4a5385c2a0373f41e6157fe2151beca7f8a8e6`. The producer persists only a summary receipt, so no claim is made that producer matrix files existed. The independent audit initially stopped on an overly narrow filename-prefix regex; the reviewer corrected that parser and retained the failed attempt. No original input, producer, scientific rule or assay decision changed.

The paired JSON contains exact inputs, reviewer/runtime identities, six design summaries, adversarial checks and unresolved boundaries. The private record remains outside public Git because it contains source/covariate joins and opaque assay-level detail.
