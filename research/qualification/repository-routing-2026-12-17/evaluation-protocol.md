# Frozen routing reference protocol — 20 December 2026

This protocol belongs to WP-ASSURANCE-01 and the existing A07/A05 decision
support continuation. It defines evaluation of seven review routes on current
open issue/PR snapshots. It supplies neither an annotated cohort nor permission
to apply the separate 17 advisory labels.

## Purpose and reuse decision

Use the existing `triage_route_evaluation.py` case manifest and prediction
validator. The `evaluate` command compares declared annotations with the
rules, the model on prespecified residual cases, and the combined outcome.
No new collector, model dependency, scheduler or readiness registry is needed.

The central issue-label writer has useful additive-write patterns, but its
taxonomy, PR exclusion and report projection do not match this consumer.
Its synthetic binary decision benchmarks cannot establish empirical quality
for these seven routes. Keep later label-writer qualification separate.

## Freeze before comparison

1. Identify the intended decision task and exact route policy. Use only public
   repository metadata eligible for this observer; keep raw title/body text
   ephemeral on the hosted runner.
2. Retain the exact source revision, bounded acquisition identity and the
   prepared cases manifest. The case manifest's canonical SHA-256 and policy
   hash bind the reference. Each case also binds its full source-input hash,
   model-input hash and exact snapshot `updated_at`.
3. Assign issue/work-package families from their actual relationships before
   seeing candidate predictions. Do not split a continuing discussion into
   independent examples. Retain ambiguous family membership as a review hold.
4. Declare development and calibration time cutoffs before comparison. A
   family may occupy only one split. If a family spans proposed boundaries,
   revise the cohort and freeze it again before inference; do not silently
   delete an inconvenient member.
5. Obtain separate annotations against the route definitions and source
   evidence. Retain original decisions, disagreement and the adjudication
   record. Disclose agent versus human review, implementation participation,
   baseline-code exposure and prediction exposure.
6. Freeze the reference and its digest before evaluating the candidate.
   Keep expected routes out of inference requests. Independently review the
   actual source and annotation history; a JSON declaration is not proof of
   independence or of when a freeze occurred.

This command preserves the live collector's closed-item exclusion. Current
snapshot timestamps do not reconstruct original triage-time text. Historical
closed PR replay needs its own explicitly reviewed input contract; changing
closed records to open is not permitted.

## Reference contract

Top-level keys are exact: `schema_version`, `repository`, `repository_id`,
`scope`, `cases_sha256`, `policy_sha256`, `frozen_at`,
`temporal_cutoffs`, `provenance`, and `records`. The version is 1,
the repository is `edithatogo/rare-venomics` with ID 1467227964, and the
scope is `current_open_issue_pr_snapshot`.

`temporal_cutoffs` contains `development_end` and `calibration_end`.
Times use UTC `YYYY-MM-DDTHH:MM:SSZ`, with development before calibration
and calibration no later than the declared freeze. Every source case appears
exactly once; omitted, repeated and additional cases are rejected.

| Record field | Requirement |
| --- | --- |
| `case_id` | Exact issue/PR identifier in the validated case manifest |
| `input_sha256` | Exact model-input identity from that case |
| `source_input_sha256` | Exact full-source-input identity from that case |
| `updated_at` | Exact current snapshot timestamp |
| `family_id` | Bounded controlled identifier for a reviewed related family |
| `split` | `development`, `calibration` or `held_out` |
| `annotation_status` | `adjudicated` or `unresolved` |
| `expected_route` | One configured route, or null only when unresolved |

Split membership follows the exact snapshot timestamp: development includes
its cutoff; calibration includes its later cutoff; later cases are held out.
No case may postdate the declared freeze, and no family may cross splits.
This validates the supplied grouping, not whether unobserved related cases
exist outside the bounded snapshot.

`provenance.annotation_method` is `agent_review`, `human_review`,
`mixed_review` or `synthetic_control`. Its remaining exact keys are Boolean:
`independent_review_claimed`, `human_review_claimed`,
`candidate_predictions_seen`, `baseline_code_seen`, and
`implementation_participation`. A held-out reference that declares exposure
to candidate predictions is rejected. Other declarations remain visible for
independent review; none becomes a verified qualification flag.

## Execute and interpret

Run on the existing free standard public hosted route:

```sh
python scripts/triage_route_evaluation.py evaluate \
  --cases TEMP/prepared/cases.json \
  --predictions TEMP/predictions.json \
  --reference REVIEWED_REFERENCE.json \
  --output-dir TEMP/evaluation
```

The names above are placeholders for the actual bound inputs and a separate
output directory. The command writes `routing-evaluation.json` and
`routing-evaluation.md`. Invalid references fail closed; existing missing,
failed, stale or malformed prediction outcomes retain a nonzero exit.
A report can preserve those failures without accepting the model.

| Comparison | Denominator and interpretation |
| --- | --- |
| Rules/all | Every observed eligible reference case |
| Model/residual | Only the prespecified cases marked eligible for inference |
| Combined/all | The whole cohort, including unavailable or held outcomes |
| Per-route precision/recall | Adjudicated references, with explicit counts |
| Unresolved references | Retained in cohort and confusion accounting |
| Zero-support routes | Undefined rates remain null, never perfect accuracy |
| Other | An abstention, even if it matches an expected other annotation |

Inspect the full cohort and each split, confusion/error counts, family counts,
paired improvement/regression and coverage. Do not count rule-resolved cases
as model successes or remove failed model calls from its denominator.
Agreement with declared annotations is not verified ground truth.

## Decision criteria and remaining evidence

Before a real qualification run, independently approve a task-specific
acceptance record with the intended labels/routes, error costs, minimum
independent-family support, uncertainty method, precision/coverage trade-off,
and maximum correction burden. Freeze those numeric criteria before viewing
held-out results. This engineering increment does not invent support or fit
thresholds to the exposed development cases.

A useful routing candidate must improve relevant residual-case decisions over
the rules at an acceptable false-suggestion burden, remain within the existing
CPU/resource budget and retain safe abstention. Measure actual resource use in
the model execution receipt; this reference evaluator does not measure it.
Unsupported routes and insufficiently supported categories stay unqualified.

Do not reuse routing agreement to activate a label writer. The distinct label
task requires its own per-label reference, calibration and error analysis,
followed by current-input binding, allowlist, bounded additive writes,
idempotency and preservation of maintainer corrections. Scientific admission,
issue closure, workflow dispatch and merge authority remain excluded.

The evaluation report always marks freeze verification, independence,
held-out performance, model execution and resources as unverified. It reports
no labels applied, writes or status transitions. Independent source-bound
receipts may establish separate outcomes through the existing Conductor
workflow; no Boolean in the supplied reference grants that authority.

## Retained evidence

The [continuation intake](continuation-2026-12-20.json) preserves the passed
pre-change Strict baseline, received observer repair, failed first live route,
and exposed GLiNER development comparison. New source tests, independent review,
native-hook replay, hosted model execution and receiving checks belong to the
same substantive candidate and PR. The broader Assurance package remains open.
