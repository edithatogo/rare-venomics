# eAtlas clinical documentation: actual reference and extraction result

The fixed lexical extractor recovered **two explicit sweating annotations in
two source records** whose structured `SWEATING` fields were blank. Both occur
in `PATIENT_COMMENTS`. The structured-only arm supplies no annotations in this
deliberately selected blank-field stratum. The result is a source-documentation
finding, not an estimate of symptom prevalence, clinical correctness or the
number of people with Irukandji syndrome.

## Complete selection and coverage

The [frozen specification](clinical-specification.json) selects every exact
source-classified sting record with a literally blank structured field and
retains each nonblank event/patient comment unchanged. Selection does not use
symptom keywords. The expanded CSV has 1,081 records, including 1,013 sting,
61 specimen and seven salp records. Source-classified sting records are not a
confirmed Irukandji cohort.

| Coverage step | Count |
| --- | ---: |
| Source-classified sting records | 1,013 |
| Populated structured sweating field | 18 |
| Eligible blank structured field | 995 |
| Eligible records with selected comments | 744 |
| Eligible records without selected comments | 251 |
| Nominated and scored documents | 861 |
| Records with both fields | 117 |
| Excluded, pending or ambiguous final documents | 0 |

The 1,013 entries are source rows, not verified people or events. The 18
populated structured fields are outside this blank-field nomination; they are
not recoded as negative. The 995 eligible records form the complete
prespecified record denominator. Of these, 744 have at least one unchanged
nominated field and 251 have no text to evaluate but remain in coverage.
The 861 documents comprise 556 event comments and 305 patient comments. Both
fields from each of the 117 records stay together in the dependence block.
Zero excluded, pending or ambiguous final documents is the actual adjudicated
result, not assumed completeness.

The addition yield is 2/744 records with text (0.27%) or 2/995 eligible
blank-field records (0.20%). At the document level it is 2/861 (0.23%). These
are finite-source yields with different denominators; none is population
incidence. The 251 no-text records were not silently dropped from the
record-level denominator.

## Initial labels, adjudication and provenance

Two separate agent sessions reviewed all 861 unchanged documents using the
same prospective instructions and synthetic examples. Each returned two
evidence labels and 859 `no_nominated_fact` labels. There were zero initial
status, span or attribute disagreements. A separate adjudication session
reviewed the returns and source, retained nine groups of same-label concerns
with explicit resolutions, and changed no final labels. Original returns,
reasons, drafts, exclusions, execution records and final forms remain private
and immutable. See the aggregate [annotation summary](annotation-summary.json).

The first intake attempt rejected a richer mapping schema before producing a
reference. The original mapping reviewer then completed the existing strict
form. Independent review verified the projection: 820 documents retain one
report ID; nine with multiple report associations and 32 unresolved documents
have a null single-ID field. All report associations remain in the richer
private ledger. The adjudicator rebound the corrected form without changing
labels, selection or grouping. No validation rule was relaxed, and both
adjudication versions remain available.

The [successful intake receipt](clinical-reference-intake.json) proves the
mechanical completeness, identities, exact source spans and schema checks of
the exported agent reference. Actual prompts and logs were separately checked
for consistency. These facts do not authenticate provider-level session
isolation or establish independent errors. All reviewers used the same exposed
model family; exact model revision and provider run ID were unavailable and
remain null. The reference explicitly retains `clinical_accuracy_validated:
false` and `human_workload_estimated: false`.

## Freeze, dependence and comparison

The [N1 receipt](clinical-n1.json) was frozen at 00:00:47.497097 UTC on
13 December 2026, before the first real extraction run at 00:01:15.032912 UTC.
It binds the complete packet, accepted mapping, adjudication-derived reference,
specification, implementation and helper hashes, prospective method review and
metric interpretation. The original provisional flags in the specification
are preserved as historical preparation state; the N1 and subsequent review
receipts provide the later acceptance evidence.

Development used invented examples only. Every eligible real document was
evaluated with the predeclared rules; there was no real-source tuning. Reviewed
report groups, exact repeats and possible overlaps are retained privately, but
all real documents remain in **one conservative possible-overlap block**. This
is a finite-source audit, not an independent held-out validation set. No
confidence interval or p-value is reported; leave-one-block uncertainty is
unestimable with one block.

The deterministic rule searches the five prespecified lexical forms in their
lower, title and upper case forms. Exactly one word-boundary match produces a
present/current/patient assertion; otherwise it abstains. It does not interpret
context. The supplemented and lexical arms are identical here because every
selected structured field is blank; they are not two independent tests.

## Complete reference-relative results

| Metric | Structured only | Fixed lexical | Structured plus lexical |
| --- | ---: | ---: | ---: |
| Exact true-positive annotations | 0 | 2 | 2 |
| Exact false-positive annotations | 0 | 0 | 0 |
| Reference annotations missed | 2 | 0 | 0 |
| Omitted outputs | 861 | 0 | 0 |
| Explicit abstentions | 0 | 859 | 859 |
| Correct-empty agreement | 0 | 859 | 859 |
| Span/assertion/time/subject errors | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |
| Precision against agent reference | Undefined | 1.0 | 1.0 |
| Recall against agent reference | 0.0 | 1.0 | 1.0 |
| F1 against agent reference | 0.0 | 1.0 | 1.0 |

All 556 event-comment documents have no nominated fact in this reference.
Their precision, recall and F1 are undefined. Patient comments contain two
reference facts and 303 correct-empty abstentions. No absent, historical,
other-subject or uncertain reference class is represented, so this corpus
does not test sensitivity to those clinical distinctions.

The paired scorer reports 861 candidate-only exact agreements and an agreement
delta of 1.0 because explicit null differs from omitted output. **Only two
annotations are recovered information.** The other 859 are correct-empty
agreement, not recovered symptoms or clinical benefit. Reporting a 100%
information gain from that paired score would be incorrect.

Exact-reference false positives and semantic unsupported assertions are
different quantities. The separate [semantic and numerical review](clinical-result-review.json)
audits every non-null assertion from the full 861-document prediction
inventory, including any excluded documents, against source context. Its
support/unsupported-assertion/unsupported-time/unsupported-subject/unresolvable
counts accompany the unchanged [executed result](clinical-results.json): two
supported assertions, zero unsupported assertions, zero unsupported temporal or
subject attributes, and zero unresolvable issued assertions. The independent
review also reconstructs all metrics and verifies 40 source, inventory, hash,
chronology and calculation checks.
An exact-span mismatch would not automatically make an assertion unsupported.
Zero observed errors on two issued assertions would not validate deployment.

## Observed effort and interpretation

First-pass A reported 179 seconds and first-pass B 159 seconds. The final
adjudication reported 1,682.085 seconds cumulatively, explicitly including
waiting, idle time and the serialization amendment; its earlier 1,188.392-second
receipt is a nested interval and must not be added again. Per-document times
were not measured and remain null. Source-care and independent review effort
is reported in their own retained receipts. Parallel or overlapping agent
durations are not an end-to-end workflow stopwatch.

The fixed extraction and private prediction write took 0.0658 seconds in the
observed run. This does not include annotation, source review, adjudication,
tool preparation or reporting. It is not a clinician-effort estimate, a
cost-effectiveness result or evidence of human workload saved.

The result justifies a narrow conclusion: these released comments contain two
additional nominated sweating annotations that the prespecified lexical rule
recovers. It does not support a model ranking, a new Irukandji phenotype or
clinical implementation. Further model comparisons remain conditional on a
separately qualified source and reference with a useful range of documented
assertion, temporal and subject classes.
