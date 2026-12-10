# V02 provenance and clinical-source reconciliation

Reviewed 29 November 2026 against main
`e088820af532323e63fcc16d3dae43d98256ee39`.
The source review is complete. Independent candidate review and integration
checks are recorded by the integrating PR; this receipt does not claim they
have already passed.

## Decision and consumer

Correct the curated provenance and retain the hold on the proposed Irukandji
species or life-stage comparison. The consumer is V01 clinical question 4:
V02 supplies animal evidence, while V01 owns clinical observations, N1 and the
single results receipt. These source refinements do not establish eligible
comparator groups or freeze N1.

## Animal provenance correction

Our earlier register incorrectly attributed the Alatina larval pool to the
female used for adult tissue sampling. The original
[Methods](https://link.springer.com/article/10.1186/s12864-016-2944-3)
describe four tissues from one female, planulae from different females and an
additional morphological voucher, USNM 1248604. A shared BioSample voucher
literal cannot establish same-individual identity or parentage.

The current register corrects both the biological-unit description and the
transcriptome-to-specimens relationship, using its existing `defined_group`
category. The documented reuse in PRJNA263637 / SAMN03418513 remains. The five
retained voucher literals remain faithful to the supplied metadata; independent
animal counts remain unknown and biological replication was not reported.

The [published
erratum](https://link.springer.com/article/10.1186/s12864-016-3305-y)
corrects rhodopsin-family GPCR/opsin annotation and the associated gene tree.
It does not correct specimen provenance. Future annotation use must include it.

Source locations: Methods, **Specimen vouchers** and **Differential expression
estimates and analyses**; **Availability of data and materials**; the erratum.
Attribution: Lewis Ames C, Ryan JF, Bely AE, Cartwright P and Collins AG,
*BMC Genomics* 17:650 and 17:980 (2016). This receipt paraphrases their work and
identifies the change to our interpretation. Both articles use
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the stated CC0 data
waiver retains its article-specific scope.

## Clinical identification and denominators

The [dated V01
refinement](../literature/2026-11-29-v01-identification-refinement.json)
adds full-source review to two existing PMID records. It preserves the earlier
abstract-only reconciliation.

1. Source: [Thaikruea 2020, PMID
   32604451](https://pubmed.ncbi.nlm.nih.gov/32604451/)

   Qualified source distinction: Genus-level Morbakka identification in a subset
   of reported cases; case-specific identification coverage is incomplete.

   Consequence: No justified join to the separate M. virulenta genome or a
   named-species comparator.

2. Source: [Thaikruea 2023, PMID
   37251904](https://pubmed.ncbi.nlm.nih.gov/37251904/)

   Qualified source distinction: Broad tentacle groups and multiple pain
   descriptions per case; other endpoints use their own denominators.

   Consequence: Pain-expression counts cannot be treated as independent
   patients.

The dated JSON records source locations, reported units, retrieval limitations
and rights. Possible overlap between the Thai reports remains unresolved.
No underlying patient dataset was acquired or analysed.

The official [Morbakka BioProject
page](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA494059)
continues to list GCA_003991215.1 with SAMN10219777. That catalogue relationship
does not identify the animals responsible for the Thai clinical observations.
No new assembly-response bytes or molecular-file qualification are claimed.

## Historical and amended identities

The original [PR #53
matrix](https://github.com/edithatogo/rare-venomics/blob/e9c5d86ca9fa2862ea6818e02198dc86f776f5e0/research/registries/v02-source-feasibility.json)
is retained in Git history. Its exact accepted revision is
`e9c5d86ca9fa2862ea6818e02198dc86f776f5e0`; the source matrix, original profile
and execution results in the [earlier
receipt](v02-source-feasibility-2026-11-29.json)
now explicitly refer to that historical version. Its original relationship
label is preserved as a historical result, with this correction linked
separately.

1. Curated artifact: Original matrix at accepted PR #53

   UTF-8 bytes: 22,202

   Identity: SHA-256
   `636f9d9016305b9579edf3ec9bf8887755481d966cae8df558298f4d607edd81`; Git blob
   `b4ac1f7432c132b30779656d33c0bedc02bc3d68`

2. Curated artifact: [Amended current
   matrix](../registries/v02-source-feasibility.json)

   UTF-8 bytes: 23,534

   Identity: Git blob `fc8ab9da416cd58c5da5d72a71b2fac56089f69d`

3. Curated artifact: [Clinical identification
   refinement](../literature/2026-11-29-v01-identification-refinement.json)

   UTF-8 bytes: 5,689

   Identity: Git blob `59443567eabe7c7bd2aa6fd2f3fafc2336b95e73`

Git blob identifiers above bind the newly staged UTF-8 content. They are not
source-response SHA-256 receipts. The four original response hashes and the
6,459-byte metadata projection remain unchanged. No article full text is
republished.

## Checks and integration boundary

The in-memory staging check parsed the changed JSON, resolved the two PMIDs to
the existing V01 reconciliation and checked local documentation targets against
the base tree plus the candidate files. The amended register has nine unique
sources, twenty relationships and three `defined_group` relationships. All
admission flags remain false; independent-animal and participant totals remain
unknown. The original forty-four milestone objects are untouched.

Baseline main passed [Strict CI
46261780572](https://github.com/edithatogo/rare-venomics/actions/runs/46261780572).
The local executor is unavailable, so no new local execution or raw-response
replay is claimed. The existing PR workflow must run the actual installed
native hook on the exact current-base merge tree, followed by its hosted
privacy, dependency and coverage checks. Independent source/content review is
separate from those software checks. The integrating PR records the observed
candidate, tree, results and receiving-main outcome.

Ponytail decision: correct the curated evidence through the existing register
and receipt conventions. The offline projector already preserves the source
literals and does not infer parentage. Its code and tests remain unchanged.
The README and source notes retain the earlier Authentext technical, academic
and reasoning editing approach: direct claims, explicit uncertainty and
traceable sources.

## Remaining scientific work

`V02.source_feasibility` remains complete for its accepted bounded increment.
`V02.animal_evidence` remains pending and `V02.results` remains planned.
Selected
artifact identity, biological units, source-use conditions, clinical linkage,
method qualification and applicable institutional/device evidence retain their
own requirements. A species comparison needs credible event-linked exposure
groups and compatible outcomes; paired genomic or venom measurements are
required only where the chosen question uses them.

This reconciliation supports source selection. It does not constitute a
systematic review, causal result, model evaluation or independent study count.
