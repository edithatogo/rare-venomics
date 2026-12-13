# PGx held-source interpretation and frozen comparison

Date: 13 December 2026, Australia/Brisbane. This increment completes the
source-interpretation review of all 36 previously held PGxCorpus relations and
all 31 associated source notes. It preserves the authors' original annotations,
the earlier partial benchmark, both new first passes, disagreements and the
third agent's final decisions. Ten relations remain explicitly unresolved.

The output is a new agent interpretation of supplied text. It does not replace
the authors' reference or establish human agreement, ADR eligibility, clinical
accuracy or prescribing utility. The 26 resolved interpretations are evaluated
separately from the original 2,835 author-reference relations.

## Scope and source

[PGxCorpus][paper] already provides sentence-level pharmacogenomic entities,
relationships, modality annotations and human annotation procedures. The
original pinned source contains 945 sentence documents, 911 PMIDs and 2,871
relations. The earlier fixed-baseline benchmark held nine complete documents
because of noncanonical notes, leaving these 36 relations for source review.

The selected nine documents correspond to nine PMIDs, not nine patients.
They are an incomplete-record subset, not a representative validation sample.
No new records were selected using their predictions or the new labels.
The original source commit is
`067513c1ed0ad55c28e62aef5a5bc14b6945595e` in the [authors' repository][source].
The complete source licence is retained in [LICENSE-PGxCorpus.txt].

The [protocol](protocol.json), [procedure freeze](procedure-freeze.json),
[prospective review](prospective-review.json) and its
[blank-cell correction](prospective-review-blank-cell-addendum.json) preceded
the first passes. The correction preserves the original count: 288 blank
review cells included 72 label cells and 216 other cells. It does not imply
360 distinct blank cells.

## Annotation and adjudication

Two actual separate agent contexts read the same unchanged source sentences,
annotation files and original guidelines. Neither read the other review or
stored predictions. A third context reviewed all relations and notes with
both completed first passes. The original initial files are unchanged; the
private adjudication embeds their complete decisions and rationales alongside
the final decision, uncertainty and source evidence.

| Interpretation | First A | First B | Adjudicated |
| --- | ---: | ---: | ---: |
| Affirmed | 11 | 12 | 12 |
| Negated | 9 | 9 | 9 |
| Hypothetical | 8 | 6 | 5 |
| Hypothetical negated | 0 | 0 | 0 |
| Unresolved | 8 | 9 | 10 |
| Total | 36 | 36 | 36 |

The initial labels agreed on 32/36 relations. All four disagreements remain
visible; adjudication changed three A decisions and one B decision. None of
the initially agreed decisions changed. These are actual agent decisions,
with common model-family and procedural-blinding limitations; they are not
independent human annotations.

Source notes are a separate evidence layer. All 12 canonical notes retain
their literal labels: four negated, six hypothetical and two hypothetical
negated. All 19 noncanonical notes retain a null documented label. A plausible
reading never converts an undocumented code into an author correction.

The two literal hypothetical-negated notes remain intact even though the
corresponding supplied relation predicates remain unresolved under the new
sentence interpretation. The final reference therefore has no resolved
hypothetical-negated row. The private decisions retain this difference and
the guideline's ambiguous study-context illustration.

Unresolved decisions concern supplied argument, predicate, type or negation
scope: association versus an asserted influence; exposure versus treatment;
chemical target versus clearance phenotype; and driver-status or response
statements that do not establish the specified response-influence relation.
All ten exclusions and their individual reasons remain in the private ledger.
Aggregate counts are in [adjudication-summary.json].

## Evaluation and error interpretation

The final reference, accepted source review, accepted code review and all
required inputs are bound by the separate evaluation freeze before scoring.
The scorer also requires that freeze's externally supplied SHA-256. Exact
document, relation and PMID inventories are checked against pinned sources.

Two unchanged predictions were saved before gold was read in the original
benchmark: always affirmed and fixed sentence cues. The latter assigns a
sentence-wide modality using fixed negation and hypothetical expressions;
it does not resolve the scope of separate relations within a sentence.
This increment reads those saved predictions and reuses the exact original
summary function. It never reruns, trains or tunes a classifier.

Every resolved selected relation contributes to both methods. Unresolved
relations remain in the selected inventory but outside the scored
denominator. The full result retains both four-by-four confusion matrices,
class precision/recall/F1, accuracy, incorrect affirmation among nonaffirmed
references, equal-weight accuracy by contributing PMID and all selected
relation-type strata. Undefined denominators remain null.

There are no population intervals, significance tests or pooled estimates
combining this agent reference with the original author-reference benchmark.
A disagreement measures inconsistency with this new interpretation, not a
clinically established error. The adverse-word subset and broader clinical
ADR gate remain unvalidated.

## Measured comparison

| Metric on the resolved subset | Always affirmed | Fixed cues |
| --- | ---: | ---: |
| Correct relation interpretations | 12/26 (46.15%) | 23/26 (88.46%) |
| Incorrect affirmation among nonaffirmed | 14/14 (100%) | 2/14 (14.29%) |
| Mean accuracy over eight contributing PMIDs | 37.50% | 75.00% |

The fixed cues agree with 11/12 affirmed, 9/9 negated and 3/5 hypothetical
reference interpretations. They incorrectly affirm two hypothetical
relations and label one affirmed relation as hypothetical. There are no
resolved hypothetical-negated examples, so that class cannot be evaluated.
Neither fixed baseline has an abstention class. The ten unresolved reference
rows are exclusions from scoring, not successful model abstentions.

These results describe this selected subset against a new agent reference.
They cannot replace or be pooled with the earlier 2,835-relation result,
where cue accuracy was 65.71% versus 71.08% always affirmed. Reference,
selection and contributing documents differ; no general improvement claim
follows. The complete results are in [results.json], and the exact execution
is recorded in [execution.json]. Independent reconstruction passed 992 metric
scalar comparisons across 16 complete confusion matrices, 224 ratio objects
and 16 PMID summaries. The [numerical review](result-review.json) and
[N2 assessment](N2.json) retain the full scope and limits.

## Reproduction and evidence

Use [score.py] with the privately retained source/evidence directory, the
exact evaluation freeze and its recorded SHA-256. The required original
summary function and predictions are included in that private evidence.
The runtime is the repository's frozen Python environment; this narrow
continuation reuses the already qualified Python summary implementation.
The scorer creates a new private directory with restricted permissions and
refuses a Git worktree, linked destination or existing output directory.

The initial scorer review found four controls requiring repair: complete
freeze coverage, private output handling, explicit reviewer-field projection,
and document/PMID consistency. The original [review](scorer-code-review.json)
is retained; the [final review](scorer-code-review-final.json) accepted all
four repairs after 21 focused synthetic guard checks. These checks are
engineering evidence, separate from reference and numerical acceptance.

Declared agent wall times are retained for both first passes and adjudication.
They overlap and are not human effort measurements. Precise model revisions
and authenticated provider execution identifiers were unavailable and remain
null. The hashes and timestamps are private-workspace records, not a public
preregistration. The adjudicator's earlier exposure to the original procedure and
aggregate performance is disclosed; stored row predictions remained unseen.

## Novelty and limits

The [dated prior-art assessment](N0.json) identifies this as a bounded
source-quality and reproducibility continuation. The corpus and modality
task already exist. No unique biological mechanism, clinical prediction
advance or standalone paper claim follows from this review.

T06's clinical benchmark remains conditional. The increment supplies a
complete audit trail and separately labelled agent reference; external human
validation, clinical ADR eligibility and linked susceptibility evidence
retain their own requirements. Other venom and host-response results are
unchanged by this work.

Only aggregate methods, findings, source identities and review evidence are
selected for public GitHub/Hugging Face preservation. Source sentences,
annotation-note payloads, row identities, detailed labels and prediction
rows remain in the private evidence archive. The existing trusted publisher
owns the separate [release](../../releases/2026-12-13-pgx-source-adjudication/).

[paper]: https://doi.org/10.1038/s41597-019-0342-9
[source]: https://github.com/practikpharma/PGxCorpus/tree/067513c1ed0ad55c28e62aef5a5bc14b6945595e
[LICENSE-PGxCorpus.txt]: LICENSE-PGxCorpus.txt
[adjudication-summary.json]: adjudication-summary.json
[score.py]: score.py

[results.json]: results.json
[execution.json]: execution.json
