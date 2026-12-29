# Advisory repository decision support

Owner-directed continuation, 17 December 2026 (Australia/Brisbane), within
[WP-ASSURANCE-01][package]. Existing `A07.operational_maturity` owns the
operational component and `A05.advanced_verification` its applicable
qualification. The [assurance plan][plan] records the receiving sequence.
This document defines scope and acceptance; it is not an execution receipt.

## Purpose and canonical inputs

Reduce repeated interpretation of issue, PR, work-package and workflow evidence.
Reuse [the delivery workflow][delivery], [effective policy][policy] and the
[central context adapter][context]. The [dependency graph][dependencies]
remains the sole mutable milestone-readiness record. The package manifest
retains ownership and acceptance boundaries.

The phase-1 observer uses `repo_context.run_engine(root, "ready")` and
`load_manifest`, retaining validation and the pinned central engine's result.
It binds exact source, policy and context hashes instead of implementing a
second readiness resolver. Its local policy is
`conductor/triage-policy.json`; its implementation is
`scripts/triage_observer.py`, with focused offline tests in
`scripts/tests/test_triage_observer.py`.

## Five capability areas

### 1. Current issue scope and blockers

Assemble source-bound issue identifiers, current canonical status and related
work packages. Preserve dated supersession, missing evidence and scope limits.
Later semantic evaluation may produce a current-scope digest with supporting
evidence. It must distinguish historical holds from applicable current holds
and cannot invent a prerequisite or infer an accepted transition.

### 2. PR scope, claims and advisory labels

Map explicit package identifiers and bounded metadata to controlled categories.
Keep a proposed classification separate from an applied label. Later semantic
evaluation can assess whether a description matches the proposed change, such
as a formatting claim that changes document meaning. A text classification
does not establish rights, scientific validity, approval or merge readiness.

### 3. Receiving reconciliation and overlapping work

Reuse the central context result and existing work-package validation for
ownership, recorded status and evidence references. Later semantic comparison
may suggest related work or missing receiving evidence. Verify any proposed
transition against exact source and receiving records through the existing
reviewed Conductor route. An absent first-page PR is not a closed package.

### 4. CI failure grouping and routing

Reuse [A07 workflow telemetry][telemetry] and observed current-main push runs.
Preserve failed, cancelled, skipped, in-progress and unavailable outcomes.
Phase 1 reports observed states and controlled categories; it supplies no
log-based root-cause diagnosis. Later evaluated interpretation may group
incidents or suggest an owner. Actual workflow conclusions and existing retry
policy determine execution; a successful run alone does not prove publication
or scientific acceptance.

### 5. Observed automation identity

Use GitHub actor, application and event metadata or explicit package provenance
where available. Unknown origin remains unknown. Do not infer human or AI
authorship from prose. Keep known automation identity separate from an
assessment of the work's meaning or quality.

## Phase 1: deterministic observation

The initial candidate has `model_calls: 0` and `writes_performed: false`.
These fields describe execution mode, not model quality or scientific status.
The observer does not invoke a semantic model, apply labels or change GitHub
state. It provides bounded inputs and a rule baseline for later evaluation.

Use the first 100 open issues/PRs ordered by most recently updated, and
current-main push workflow runs. An edited old issue can enter this sample;
the sample still cannot guarantee event coverage during concurrent updates.
Record observation time, source identity, acquisition bounds and any
truncation or unknown completeness. Absence from this sample cannot establish
closure, inactivity or complete repository health. An unavailable API remains
unavailable; it is not an empty successful census.

`reported_page_complete` describes the supplied page, not a verified repository
inventory. The observer cannot establish acquisition provenance from a JSON
file. Its freshness and provenance fields remain unverified. Local dirty-tree
receipts bind the enumerated machine-readable inputs and observer bytes; their
committed tree does not bind every modified context document. Clean hosted
checkout identity supplies the full source binding for hosted observations.

The A07 summary counts open issues and pull requests on the supplied page.
It shows each direct prerequisite's recorded status beside its identifier.
Only the central engine supplies the readiness column. A missing prerequisite
identifier stops the report.

The run table links to the observed attempt so a later retry cannot change
the destination. The JSON retains the run URL and adds `attempt_url`.
Outcome counts cover matching main pushes only. The report separates runs
excluded by the filters from records missing from the supplied page.
Contradictory states count as unknown.

In the separate manual `triage-snapshot` report, `conclusion_counts` breaks
down completed runs. The existing green health rates include neutral and
skipped conclusions. Use the success count for successful runs alone.
Repeated run IDs are invalid. The active failure window includes its exact
cutoff and uses the elapsed time before rounding the displayed age.

Public output contains only controlled identifiers and categories, canonical
statuses, counts and hashes. Raw issue titles, bodies, comments and logs must
not enter public artifacts or console output. Metadata is input data, not new
instructions or executable code. No private cohort inputs, credentials or
private source narratives belong in this observer.

Reuse `.github/workflows/a07-operational-telemetry.yml`, its existing schedule
and manual entry point, and bounded issue events. PR jobs run offline tests.
Keep the workflow and policy on trusted source; reading an issue does not grant
its author control over code, permissions, labels or downstream execution.

Acceptance requires meaningful malformed, stale, incomplete and failure cases,
including no raw-text disclosure and zero writes. Record actual tests and
hosted outcomes with source identities. Synthetic controls qualify the contract;
they do not establish classification accuracy on real repository activity.

## Phase 2: real-case shadow model evaluation

Development execution is recorded in the GLiNER and routing qualification
records. Independent real-case qualification remains incomplete.
Select a pinned model only after confirming its licence, source and suitability.
Use free standard public GitHub-hosted CPU runners with a USD 0 service budget.
Paid APIs, larger or GPU runners and new paid storage are outside this scope.
Bound downloads, runtime, memory and retained artifacts; stop before a billed
service. Record resource measurements rather than assumed savings.

Freeze an adjudicated set of eligible real issue/PR and workflow examples with
explicit expected decisions and source references. The small issue inventory
alone cannot establish useful supervised performance. Include related PR and
work-package cases where they answer the intended decision task. Group splits
by issue/work package and time so repeated histories do not leak between sets.
Retain disagreement, unknowns and reasons for abstention.

Compare the candidate with the deterministic baseline on the five capability
areas. Report per-category precision and recall, abstention coverage,
unsupported claims, stale-status errors, missed overlaps, routing errors and
resources.
Check synthetic-versus-empirical distinctions and attempts to infer authority
or scientific acceptance. An aggregate accuracy figure cannot conceal these
errors. Set decision-specific acceptance criteria before the held-out run and
retain all outcomes, including a decision to keep the rule baseline.

Record model revision and weight digest, policy/prompt version, evaluation
snapshot hashes, actual commands, results and independent review. Model output
remains advisory in this phase; a shadow run performs no GitHub writes.

### Bounded routing preparation — 17 December 2026

The routing continuation implements the software needed for a manual shadow
observation. It does not complete the real-case comparison described above.
The received phase-1 observer and its 17 advisory-label contract remain the
deterministic metadata baseline. A separate `conductor/triage-routes.json`
defines seven primary routes: dependency maintenance, CI diagnostics, package
resolution, source/provenance review, scientific-method review, documentation
and `other`. A route describes the review queue; it is never an executable
workflow name, an authority decision or proof of scientific acceptance.

`scripts/triage_route_evaluation.py prepare` reads a bounded public GitHub
issue/PR snapshot. Clear rule matches are observed first. Only unresolved,
eligible inputs enter the ephemeral model request file. Ambiguous or truncated
input retains its disposition; unsupported input is not silently counted as a
successful classification. Cases and predictions bind the source revision,
route policy and exact text hashes. `report` rejects stale or malformed
predictions and produces controlled JSON and Markdown without source prose.

`scripts/triage_route_model.py` loads the pinned BGE-small ONNX model on CPU
from `conductor/triage-models.json`. Its dedicated locked runtime lives in
`tools/triage-routing/`; it does not add inference dependencies to the trusted
publisher. Weight and tokenizer bytes are verified before use, with explicit
CPU execution, bounded threads, input tokens and case counts. CLS embeddings
are normalised and compared with the route descriptions. The resulting cosine
similarities are uncalibrated scores. A top candidate is an observation, not an
accepted or calibrated route decision. `other` and failure remain visible.

Arch-Router-1.5B Q4 is recorded as an inactive comparator with an immutable
revision and upstream weight digest. Its runtime and licence-use qualification
remain outstanding. This continuation does not execute Arch or install a
routing gateway. An additional model should be admitted only if a paired,
grouped real-case comparison shows a useful improvement over the rules and
small CPU baseline within the same resource budget.

The existing A07 workflow has a manual `routing-shadow` mode on trusted `main`
in the public repository. It uses the free standard Ubuntu CPU runner and
read-only permissions, with a 15-minute job limit, a 420-second model-process
limit and a 4 GiB virtual-memory ceiling. Ordinary PRs run offline contract
tests; issue events and the existing schedule do not start the model. Only
controlled reports and model execution receipts are retained for 14 days.
Raw title/body inputs and model-cache files stay in the runner's temporary
directory and are never uploaded. A failed native process retains a failed
step even when the report records its missing predictions.

Before interpreting accuracy, freeze independent real-case annotations and
work-package/issue-family split membership, keep expected labels out of model
inputs, and predeclare route-specific acceptance criteria. The runtime smoke
result, synthetic software tests and an unlabelled live observation cannot
replace that evidence. The [routing qualification record][routing-qualification]
separates those incomplete outcomes from software verification.

## Phase 3: additive advisory labels

This phase remains planned until applicable real-case evaluation and writer
qualification are accepted. A deterministic applier validates proposed labels
against a finite advisory allowlist and current input identity. Model output
cannot select a tool, arbitrary label or GitHub action.

Test freshness, idempotency, bounded writes, preservation of owner labels and
manual corrections, and refusal of invalid, unsupported or stale decisions.
Add only permitted advisory labels. Record proposed labels, actual application
results and abstentions separately. Do not remove owner labels or treat a model
confidence score as proof that the decision is calibrated.

Exclude execution/control labels, including `Amazon Q development agent`.
This writer cannot close issues, approve or merge PRs, dispatch workflows,
promote milestones, waive checks or change scientific/source admission.
Automatic issue closure requires the separate native consumer contract.

## Central lifecycle and receiving boundaries

At revision `6464bcf72b2af6f1dd012899fea166ada92e4079`, the central
[native lifecycle profile][central-lifecycle] records `execution_enabled: true`
and `closure_enabled: true` for `edithatogo/repository-standards` and its
repository-specific native contract. Those flags do not enable a native
rare-venomics closure contract.

Separately, central [issue triage][central-triage] accepts synthetic snapshots
and produces recommendations without write or closure authority. The
[decision-model CPU probe][central-model-probe] is a synthetic experiment.
These two components retain their synthetic-only scope; that description does
not apply to the whole native lifecycle. This observer widens neither scope
and does not use a synthetic decision to close a real issue.

Receive the bounded candidate using the existing exact-current-base native
hook, Strict, privacy, dependency, coverage and applicable hosted checks.
Independent review must inspect the integrated source and actual evidence;
retain failures, repairs and dissent. Verify changed blobs and receiving-main
execution before claiming delivery.

Keep deterministic implementation, semantic evaluation, label application and
operational observation as separate evidenced outcomes. Acceptance of one
phase does not imply the next, close WP-ASSURANCE-01, complete A07 or promote a
scientific milestone. Use existing PR/Actions evidence and the work-package
record; no second readiness ledger, publisher or scheduled controller is added.

[package]: ../conductor/work-packages/WP-ASSURANCE-01.json
[plan]: ../conductor/tracks/t00-assurance/plan.md
[delivery]: ../conductor/workflow.md
[policy]: ../conductor/policy/current.md
[context]: ../scripts/repo_context.py
[dependencies]: ../conductor/dependencies.json
[telemetry]: ../scripts/a07_workflow_health_monitor.py
[central-lifecycle]: https://github.com/edithatogo/repository-standards/blob/6464bcf72b2af6f1dd012899fea166ada92e4079/profiles/issue-lifecycle.json
[central-triage]: https://github.com/edithatogo/repository-standards/blob/6464bcf72b2af6f1dd012899fea166ada92e4079/scripts/issue_triage.py
[routing-qualification]: qualification/repository-routing-2026-12-17/README.md
[central-model-probe]: https://github.com/edithatogo/repository-standards/blob/6464bcf72b2af6f1dd012899fea166ada92e4079/scripts/decision_cpu_probe.py

## 20 December — diagnostic and evaluation continuation

The observer visibility repair is received: the exact-source A07 report from
[run 49920252948][observer-received] contains three issues and seven PRs, and
[Strict 49920252611][observer-strict] passed all 44 checks. Its former queued
status is historical. These observations establish the bounded observer, not
model quality or automatic labels.

The GLiNER development comparison executed successfully but abstained on all
19 scored titles. Its runtime had discarded below-threshold classification
scores. The diagnostic continuation retains the complete validated score vector
while the adapter keeps the existing 0.8 advisory threshold. It does not tune
that threshold on the exposed development reference.

The first live routing attempt, [run 50564906620][routing-first-live], failed
before route embedding. It retained all ten cases, including unavailable and
truncated outcomes. The pinned tokenizer API and controlled runtime diagnostics
require qualification on the current candidate; a failed run is not model
execution or useful routing.

Extend the existing route evaluator with a source-bound reference comparison.
The [evaluation protocol][routing-evaluation-protocol] separates rules on the
whole cohort, model inference on the prespecified residual cases and combined
outcomes. Group and time validation checks declarations; independent review
must establish the underlying annotations and their provenance. Missing model
predictions, unresolved references and zero-support routes remain visible.
Neither a reference file nor a successful evaluator authenticates independence.

Seven-route evaluation cannot qualify the distinct 17-label task. Keep label
application disabled until its applicable independent reference, correction
burden and narrow writer controls are accepted. Current-scope summaries, PR
claim checking, semantic overlap and CI log interpretation retain their own
grounded evaluation. Optional retrieval models remain conditional on measured
benefit.

[observer-received]: https://github.com/edithatogo/rare-venomics/actions/runs/49920252948
[observer-strict]: https://github.com/edithatogo/rare-venomics/actions/runs/49920252611
[routing-first-live]: https://github.com/edithatogo/rare-venomics/actions/runs/50564906620
[routing-evaluation-protocol]: qualification/repository-routing-2026-12-17/evaluation-protocol.md
