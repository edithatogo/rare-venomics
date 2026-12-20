# Advisory real-task reference protocol

This protocol belongs to [WP-A07-ADVISORY-RERANKER-01][package].
The [comparison adapter][adapter] describes agreement with supplied judgments.
It does not authenticate annotations, establish a historical test set, calibrate
a score or authorize labels. The original deterministic/lexical path remains
the baseline and existing [delivery phases][plan] remain open.

## Eligible inputs and annotation

Use reviewed public issue, PR or workflow-failure snapshots from the existing
observer/context components. Preserve exact current text and source identifiers,
including source URL, update time and observation time. Do not reconstruct the
text that existed at original triage from today's issue body. Keep restricted
clinical, participant and private-repository payloads outside this workflow.

Freeze the complete candidate catalogue and the package-source inventory used
by all compared requests. Annotators examine that complete inventory, including
candidates absent from a method's shortlist. For each case, record a separate
judgment for `label`, `package` and `precedent`:

| Status | Meaning | Relevant identifiers |
| --- | --- | --- |
| `positive` | Complete relevant set in the inventory | Nonempty, unique, correct kind |
| `none` | The complete inventory was reviewed and no candidate is relevant | Empty |
| `unresolved` | Review is incomplete, ambiguous or not adjudicated | Empty |

An omitted candidate in an exhaustive positive judgment is treated as
irrelevant. Use `unresolved` when exhaustive assessment is not justified.
An empty development expectation or unjudged retrieval example is not
automatically a negative reference. Retain disagreements and reasons in the
review record; do not turn missing annotations into `none`.

Record the actual annotation method (`agent_review`, `human_review`,
`mixed_review` or `synthetic_control`) and these Boolean declarations:
`independent_review_claimed`, `human_review_claimed`,
`candidate_predictions_seen`, `baseline_code_seen` and
`implementation_participation`. These are declarations, not authentication.
A separate agent in the same model family is not human adjudication.
The evaluator always retains unverified independence and source-authentication
flags, even when a declaration claims independent or human review.

## Freeze, grouping and temporal boundary

Predeclare the protocol version, complete case cohort, candidate inventory,
method order, top-k, family identifiers and development/calibration cutoffs
before examining candidate predictions. Preserve the source, reference, protocol
bytes and resulting report together through the existing evidence-retention
route. A supplied hash or timestamp alone does not prove a prior freeze.

The reference must cover every request case exactly once. Each record binds
`item_id` to `case_sha256`, the canonical digest of its id, kind, query,
source and deterministic rules. Different selection methods may supply different
shortlists, but must preserve this case identity and the common input digest.

All times use UTC `YYYY-MM-DDTHH:MM:SSZ` and must satisfy
`updated_at <= observed_at <= frozen_at`. The cutoffs satisfy
`development_end < calibration_end <= frozen_at`. Assignment is:

- `development`: update time at or before the development cutoff.
- `calibration`: later than development and at or before calibration cutoff.
- `held_out`: later than the calibration cutoff.

Linked tasks, repeated failures and related issue/PR records share a
`family_id`; a family cannot cross partitions. Resolve a crossing family in
the predeclared sampling protocol and retain its exclusion rationale, rather
than silently dropping a case or moving it after seeing results.
Prediction-exposed references cannot contain a `held_out` record.

These partitions use snapshot update time. They do not establish original-triage
chronology or an independently held-out benchmark. `calibration` is a partition
name; this adapter fits no threshold and performs no probability calibration.
Empty cohorts and empty partitions remain visible with zero support and null
unsupported means.

## Comparison bundle

The offline, standard-library CLI accepts one bounded JSON bundle:

```sh
python scripts/advisory_reference_evaluation.py \
  --input comparison.json --output evaluation.json
```

The output must be a new, separate nonsymlink path. The CLI refuses to overwrite
inputs or an existing output. Use the existing free standard public Actions
runner for repository execution and preserve partial execution failures.

The bundle has exactly `schema_version: 1`, `reference`, `inventory`,
`methods` and `top_k`. The existing 4 MiB input, 32-case, candidate and
score-pair bounds apply. There are one to four methods and top-k is 1 to 10.

The inventory contains `schema_version: 1`, the complete original
`catalogue` and complete request `package_sources`. Each available request
must bind that catalogue digest and the same package-source list. The adapter
also checks shortlisted catalogue descriptions against the supplied catalogue.
Package-source hashes identify supplied raw bytes; this comparison does not
fetch or authenticate those bytes.

Each method contains `id`, `ordering` (`lexical` or `model`),
`request`, `score_receipt` and `unavailable_reason`. The first method is the
paired baseline. At least one validated request establishes the common cohort.
For the original-versus-hybrid comparison, retain the four distinct methods:
original lexical, original reranked, hybrid-selected lexical and hybrid reranked.
Hybrid-selected lexical ordering is conditional on that method's shortlist.

A missing request is null and requires a bounded reason and null receipt.
A model method with nonempty work and no receipt also requires a reason.
Available methods have a null reason. Missing requests or scores produce null
rankings, not successful empty predictions. Empty shortlists and deterministic
bypasses are recorded separately. A complete receipt must pass the existing
request-bound score validation; no score becomes a probability.

The reference contains `schema_version: 1`,
`scope: "advisory_snapshot_reference"`, `input_sha256`,
`inventory_sha256`, `protocol_sha256`, `frozen_at`,
`temporal_cutoffs`, `provenance` and `records`. Each record contains
`item_id`, `case_sha256`, `family_id`, `split` and the three
`judgments`. Each judgment has `status` and `relevant_ids`.

Use the existing canonical JSON encoding for input, inventory, case, request,
receipt, reference and evaluation digests. `protocol_sha256` identifies the
exact UTF-8 protocol file bytes; retain those bytes for independent checking.
The adapter validates its digest syntax and records it without fetching the
protocol or asserting that the supplied protocol was previously frozen.

## Reading the report

Reports retain per-case results, overall results and each temporal partition,
with case/family counts and separate positive, none and unresolved support.
They also retain source URLs/times, method selection scope, request/receipt
identities, missingness and the declared provenance.

- Shortlist recall measures the fraction of judged relevant candidates retrieved
  before ordering. Ranking cannot recover a candidate outside that shortlist.
- Hit at one, hit at k, recall at k and reciprocal rank measure the resulting
  ordering. Means use all positive reference cases; unavailable results count
  as zero observed hits, with their missing counts reported alongside.
- False suggestions at k are counted only for adjudicated cases. Read them with
  the evaluated-case count; unresolved or unavailable cases contribute no
  fabricated success. Explicit negative cases distinguish nonempty, empty and
  missing rankings.
- Paired comparisons use reciprocal rank for positive cases and an empty
  ranking for explicit negatives. They report improved, regressed, unchanged,
  unresolved and missing cases separately. Missingness is not a measured
  regression. These counts do not replace every top-k metric.

The report's `evaluation_sha256` covers its canonical body without that field.
It excludes raw query text, but remains derived evidence requiring the same
source eligibility review. The supplied package digests and current-text
snapshots do not establish authenticated historical provenance.

## Acceptance and next phase

Synthetic tests establish contract behavior only. A real-task result requires
the actual reviewed cohort, complete inventory, preserved protocol and
annotations, independent review, executed method receipts and current-base
hosted acceptance. Resource cost, maintainer corrections and a calibrated
precision/coverage decision require additional evidence; this adapter measures
none of them.

All independence, freeze, held-out performance, calibration, resource,
model-execution, label-activation and scientific-acceptance flags remain false.
The existing unconditional no-action policy is not a measured abstention
classifier. No label writer, agent dispatch, closure or Conductor readiness
change is introduced. Keep the package and parent milestone active until their
respective acceptance boundaries are actually satisfied.

[package]: ../../../conductor/work-packages/WP-A07-ADVISORY-RERANKER-01.json
[plan]: ../../../conductor/tracks/t00-advisory-reranker/plan.md
[adapter]: ../../../scripts/advisory_reference_evaluation.py
