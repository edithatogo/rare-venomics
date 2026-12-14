# V02 source definitions, 15 December 2026

The Crotalus source review now distinguishes the two deposited count labels
and the paper's figure summaries. It narrows the measurement questions that
must be answered before another animal comparison. It does not yet establish
how the deposited rows produce those summaries.

The [assessment](assessment.json) records exact source identities, locations,
supported statements and unresolved mappings. The original
[source contract](../v02-crotalus-source-2026-12-13/source-contract.json) and
[paper assessment](../v02-crotalus-source-2026-12-13/paper-assessment.json)
remain the starting evidence for the nine source-reported adults.

## What the sources establish

The official [Scaffold 5 manual][manual] distinguishes three concepts:

- `Exclusive.unique.peptide.count`: distinct amino-acid sequences assigned to
  one protein or protein group, ignoring modification differences.
- `Exclusive.unique.spectrum.count`: exclusive spectra distinguished by
  sequence, charge state or modification. This differs from both peptide count
  and total spectral count.
- Percentage coverage: the fraction of the protein sequence detected.

These definitions come from Display Options on pages 148–149 and Appendix C on
page 270. They describe the vendor's terminology. The paper does not establish
that its deposited fields came unchanged from this version or display.

The [primary paper][paper], Figure 2 and the S2–S5 captions, describes
protein–specimen averages, individual-peptide counts and coverage restricted to
a specified protein domain. Its displayed coverage excludes shared/conserved
and undetected segments. That presentation is distinct from the manual's
general protein-coverage definition. The existing interpretation remains a
relative comparison of the same protein between specimens; counts do not
establish concentration or activity.

The committed parser's `PEPTIDE_HEADER` contains both count labels, coverage,
assignment and coordinate fields. The existing qualifier consumes identifiers
and geography only. A mixed header does not establish a unique row key or
whether a protein-level value repeats across peptide rows.

## What still needs a source definition

The primary paper and version 1 deposit descriptions do not settle:

1. The study's exact software version, report type and export transformations.
2. The row or feature key, repeated-value meaning and duplicate treatment.
3. Which count field produces each displayed average, with its denominator,
   shared-assignment rule and inclusion criteria.
4. How the deposited coverage field relates to the displayed domain coverage.
5. What an absent row, blank field, zero count or non-detection means.

These are separate questions. A vendor definition can clarify a label without
resolving the study's export mapping. Neither summing every row nor replacing
missing entries with zero is justified by the evidence reviewed here.

The next comparison needs a question-specific N0/N1 and a measurement contract
that answers the relevant questions above. Additional raw files are not a
prerequisite merely because they exist; their need depends on the selected
question. No new analysis is admitted by this source review.

## Source access and the wider stream

All three versioned Figshare metadata endpoints resolved. Their licence value,
name and URL remain null, separately from the owner's recorded
[current-use authority](../v02-owner-rights-2026-12-14.json). The peptide deposit
still lists only version 1. Its description and empty custom-field,
related-material and reference lists supply no additional field dictionary or
missing-value convention. The new live metadata observations do not replace
the original pinned receipts.

A bounded primary-metadata recheck found no correction that resolves the
[Morbakka reference, alias or date discrepancies][morbakka]. This is a negative
result within the checked sources, not proof that no explanation exists.
Crossmark's live status remains unverified. The assessment records the checked
endpoints and their limits.

The [previous foundation receipt](prior-foundation-receiving.json) binds PR272
to its installed-hook replay, protected checks and receiving main. Its package
is reconciled to received with this substantive increment. The current source
review belongs to `WP-V02-SOURCE-SEMANTICS-01`; the completed V02 milestones
retain their historical bounded scopes.

[manual]: https://cdn.proteomesoftware.net/user_guides/scaffold_5_user_guide.pdf
[paper]: https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0319316
[morbakka]: ../venomics-evidence-resolution-2026-12-12/morbakka/README.md
