# Irukandji clinical information and complete eAtlas literal inventory

This package completes the clinical information resource for the received eAtlas
source: a primary clinical evidence matrix, a semantic codebook for all 51
fields, and two actual agent reviews with adjudication of every distinct
nonblank value in 17 clinical/narrative fields. It connects the new inventory to
the accepted all-source report/care audit and the earlier frozen sweating
comparison. The broader scientific stream remains open for different questions.

The output is a source-documentation resource. The 1,013 selected rows are not
1,013 confirmed Irukandji patients or independently verified events. Private
source-row profiles preserve clinical literals, source relationships and
uncertainty without assigning person/event identities. Public files contain
cleared aggregates, methods, code, bibliographic metadata and review receipts.

## Read the completed resource

- [Clinical evidence matrix](clinical-evidence-matrix.md): 13 clinical domains,
  primary studies, overlap, selected investigation denominators and current
  Queensland clinical-documentation context.
- [Full semantic codebook](semantic-codebook.md) and its
  [machine-readable table](semantic-codebook.csv): all 51 actual headers and
  five dictionary aliases; new literal review is explicitly limited to 17 fields.
- [Field availability](field-availability.json),
  [reviewed aggregate results](reviewed-summary.json) and
  [domain record coverage](domain-record-coverage.csv).
- [Annotation/adjudication provenance](annotation-summary.json) and
  [private-profile integration receipt](integration-receipt.json).
- [Frozen descriptive protocol](protocol.json) and [freeze](audit-freeze.json),
  with initial protocol and review failures preserved beside repaired versions.
- [Earlier source/report/care results][prior-care] and
  [earlier structured/deterministic comparison][prior-sweating], unchanged.
- [Source attribution and conditions](source-notice.md).

## Complete source coverage

The pinned expanded source contains 1,081 records. Source classification selects
all 1,013 sting records and excludes 61 specimen and seven salp rows. Every
selected record remains in the denominator. The 17 declared fields contain
17,221 cells: 2,985 nonblank and 14,236 blank. Blank cells are not clinical
negatives. Case, punctuation and exterior whitespace in nonblank values are
preserved; exact duplicate field/value pairs are reviewed once without implying
that their occurrences describe the same patient or event.

There are 757 distinct nonblank field/value units: 399 from the 15 other selected
fields and 358 from the two comment fields. All were reviewed by both first-pass
agents. The comments comprise 884 cells on 761 source rows; 252 source rows have
neither comment populated. This is broader than the earlier sweating selection,
which selected comments only when the structured sweating field was blank.

| Source field | Nonblank cells | Blank cells | Distinct reviewed values |
| --- | ---: | ---: | ---: |
| TIME_TO_ONSET | 54 | 959 | 36 |
| PATIENT_CONDITION | 123 | 890 | 58 |
| BLOOD_PRESSURE | 47 | 966 | 40 |
| NAUSEA_VOMITING | 46 | 967 | 30 |
| PAIN | 4 | 1009 | 4 |
| SWEATING | 18 | 995 | 14 |
| TREATMENT | 54 | 959 | 49 |
| DISCHARGED | 33 | 980 | 24 |
| ONGOING_SYMPTOMS | 9 | 1004 | 9 |
| STING_SITE_BODY | 342 | 671 | 31 |
| VISIBLE_STING | 57 | 956 | 52 |
| NUMBER_STINGS | 213 | 800 | 6 |
| PPE_WORN | 68 | 945 | 34 |
| NEMATO_SAMPLES | 56 | 957 | 8 |
| SPECIES_NAME | 977 | 36 | 4 |
| EVENT_COMMENTS | 562 | 451 | 161 |
| PATIENT_COMMENTS | 322 | 691 | 197 |

A populated field is not proof that its header describes its content. The
codebook and literal review retain off-header symptoms, treatment, disposition,
source context, uncertain values and explicit unknowns. The remaining 34 fields
retain exact original values and the previous source/care review; this increment
does not newly normalize or phenotype them.

## Actual annotation and adjudication

Two separate agent sessions read the complete same packet without the other
session's decisions. Their original batch outputs, self-audit amendments,
execution/read records and final first-pass files remain private and preserved.
There were **51 initial cell-status disagreements** and **204 semantic-signature
disagreements** among 757 units: 706 status agreements and 553 full-signature
agreements. Notes and prose rationales are excluded from that signature; domain,
assertion, scope, subject, temporality and exact evidence spans are included.
These are agreement observations, not accuracy estimates.

The adjudicator read every source literal, resolved every disagreement, checked
all safety-critical labels, all context/exclusion/unknown decisions, and the
prespecified every-twentieth remaining same-label sample. The initial root pass
recorded 564 explicit unit adjudications or confirmations; the remaining 193
same-label noncritical decisions were retained. Independent review then tested
specific source interpretations and the aggregate/profile joins. Original root
reference versions and subsequent amendments remain available.

The final inventory contains **594 domain-bearing units**,
**158 source-context units**, **4 unresolvable
units** and **1 explicit unknown**, with **983 domain assertions**.
The schema calls a unit with any domain assertion `clinical_content`; this also
includes qualified environmental specimens or group/reference statements. It
does not mean the literal is an affirmed fact about an individual patient.

The final decisions differ from first pass A on
166 units and from first pass B on
59 units. Shared first-pass decisions also required
correction. Agreement therefore did not replace source review. Full private
amendment logs identify affected units and reasons; no individual labels or
source values are published.

## Information present outside expected fields

The table describes source rows containing labelled comment literals. The first
column of counts includes every retained assertion and scope. The second counts
only affirmative cell-level source statements. The third additionally requires
that no affirmative statement in the same domain occurs in any of the other 15
selected fields on that row. It is a descriptive comparison of reviewed source
wording, performed after exposure to the corpus.

| Domain | Rows with comment-domain wording | Rows with affirmative cell statements | Of those, no matching affirmative domain in other selected fields |
| --- | ---: | ---: | ---: |
| pain | 99 | 67 | 57 |
| sweating | 6 | 6 | 2 |
| treatment | 164 | 21 | 18 |
| disposition | 183 | 39 | 37 |
| ongoing outcome | 29 | 24 | 17 |

These columns are not incremental patient diagnoses, prevalence, clinical
benefit, or the accuracy of a new extractor. A statement may be copied across
rows or belong to a report with several cases. Record unions are computed from
the private occurrence map; counts across fields or domains must not be summed
as unique people. The complete 22-domain table and assertion/scope breakdowns
are supplied in the aggregate files.

Interpretation deliberately preserves several distinctions:

- A medication name alone remains uncertain for administration. An explicit
  response is a reported observation, not proof of causal treatment benefit.
- A contemporaneous stable descriptor does not establish later recovery.
  Discharge, observation, admission and persistent symptoms remain distinct.
- Numeric blood pressure, onset and duration strings remain unparsed. No units,
  threshold, age adjustment or clinical severity are invented.
- A source animal label is an attribution, not a verified species diagnosis.
  The `syndrome_assertion` domain also contains alternative or unspecified
  diagnostic wording; it is not a confirmed Irukandji case count.
- Ordinary clothing does not automatically establish protective equipment.
  Equipment state at a later swim is not automatically its state at a sting.
- Scope and timing are inferred only from the literal under review. Historical,
  group, reference-only, hypothetical and other-person statements remain
  separately qualified. No occurrence-specific patient truth is propagated
  from a repeated literal.

## Reports, care pathways and the earlier comparison

The private integration preserves all 51 original fields for all 1,013 rows,
checks one-to-one source-key equality with the corrected prior care ledger,
and verifies exact full-field agreement with that ledger. It also preserves
all 861 old nominated documents and their 840 supplied-report associations
through the original document-to-source bridge. The 269 source rows without an
old sweating document remain explicit, without invented mapping entries.
The old `evaluation` partition stays nested in that historical mapping; it does
not label this new inventory a held-out evaluation.

The accepted [source-care audit][prior-care] established 284 supplied
citation/message identities and 92 shared-report groups. It retained possible
overlap without merging people/events. Nineteen earliest documented care stages
and 31 ordered location/transport/care relations were supported within the
released descriptions. **No record establishes first actual reporter or first
actual care**, and the available source does not provide a complete unique
patient/event denominator. The new profile view preserves those exact limits.

The prior [frozen sweating comparison][prior-sweating] evaluated 861 nominated
documents. Its structured arm missed two reference annotations. The fixed
lexical arm recovered both, with zero observed false assertions among those two
issued outputs and 859 abstentions. Those results remain unchanged. Correct-empty
agreement is not recovered information, and two supported outputs cannot
validate clinical deployment or general model performance. The broader new
inventory supplies a reviewed documentation resource; it is not a retrospectively
relabelled replacement benchmark.

## Freeze, reproducibility and measured limits

The new protocol and 757-unit packet were frozen at 12:14:17 UTC on 13 December
2026 before these two new annotation passes. The corpus had already been seen
in earlier work. This is explicitly a **post-exposure descriptive audit**, with
one conservative corpus-level possible-overlap group and no new predictive
train/test split, confidence interval, hypothesis test or prevalence estimate.
Earlier N1/N2 files, predictions and reference labels remain immutable.

The helper `scripts/v01_clinical_inventory.py` verifies exact source and frozen
input hashes, complete inventories, typed assertions, exact evidence spans,
blank denominators and occurrence links. Its aggregate output excludes raw
values, identifiers and per-unit labels. Mechanical repairs after packet
preparation reproduced all three frozen preparation outputs byte-for-byte;
they did not alter selection or create a new unexposed evaluation.

Two first-pass agent wall intervals were 668.279 and 907.908 seconds, including
tool activity, reading and serialization. The intervals overlap; they must not
be added as workflow time. Root and independent review have their own retained
receipts. Per-unit time and clinician workload were not measured. Reviewers
share a model family; provider-authenticated isolation and independent errors
are not established. No independent clinical validation is claimed.

The nine focused tests cover source drift, malformed/incomplete inventories,
typed spans and labels, occurrence tampering, and public-only summaries. The
focused helper run covered all 133 statements and 60 branches. Independent
invented probes exposed two receiving defects before repair; the repaired
implementation passed all 22 probes. Actual local baseline/full verification
failures due to unavailable native tools remain recorded. Protected integration
requires the repository's actual current-base installed-hook replay, hosted
checks and receiving-main evidence; local focused checks do not substitute for
those gates. Publication uses the existing trusted publisher and exact public
manifest, followed by immutable read-back.

## Novelty and explicit completion boundary

The clinical literature already describes the principal manifestations,
complications and documentation limitations. The [primary-source matrix][matrix]
retains study overlap and selected denominators, and distinguishes observational
associations from treatment trials. This work establishes no first-ever symptom,
new biological mechanism, treatment benefit or population risk estimate.

Its potential research contribution is the exact source-version reconciliation,
full declared-field inventory, preserved disagreements and uncertainty, and
reproducible measurement of information present outside expected fields. That
contribution can be developed as an information-quality/methods report with its
finite-source and agent-reference limitations clearly stated.

The requested work is complete for the received source when this package's
reviewed results, protected merge and publication receipts have been received.
Original workbook properties, the separate 1,268-record release crosswalk,
complete notification/encounter histories and verified person/event linkage
remain unavailable source evidence. Their absence is an explicit feasibility
disposition, not permission to infer missing identities or care sequence.
Optional new clinical/model studies require their own admissible sources and
prospective evaluation. The separate 14-pair venom study is unchanged by this
Irukandji completion package.

[prior-care]: https://github.com/edithatogo/rare-venomics/blob/7dd6983a219db76a18d033113f6c8ce637b3a156/research/analyses/venomics-clinical-completion-2026-12-13/source-care-results.md
[prior-sweating]: https://github.com/edithatogo/rare-venomics/blob/7dd6983a219db76a18d033113f6c8ce637b3a156/research/analyses/venomics-clinical-completion-2026-12-13/clinical-results.md
[matrix]: clinical-evidence-matrix.md
