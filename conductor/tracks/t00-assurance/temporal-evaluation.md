# A07 temporal evidence and compact dynamics evaluation

Owner direction: 17 December 2026. This bounded contribution belongs to
`A07.operational_maturity` and `A05.advanced_verification`. It does not update
milestone readiness. The [baseline package][p] is received. The
[fixed-window continuation][w] now owns the comparator, tests and this plan;
`WP-ASSURANCE-01` continues to own the live observer and scheduled workflow.

## Purpose and receiving boundary

Test whether observable workflow history contains useful predictive information
before considering a compact recurrent state-space model. Issue classification,
retrieval and reranking remain separate capabilities. This experiment predicts
the eventual outcome of an already specified workflow at the start of a commit's
workflow activity. It does not choose repairs or estimate their effects.

Reuse the existing A07 metadata auditor, strict JSON utilities, frozen Python
runtime and test discovery. A standard-library implementation is appropriate
for this small existing Python consumer; a port adds no measured benefit.
The new test module runs through existing Strict CI on free standard public
CPU runners. No additional schedule, hosted service or model download is needed.

The independent package is an ownership boundary: the active assurance package
and the advisory reranker candidate reserve their own operational paths. A
later scheduled integration must return to the assurance owner after review.

## Fixed first benchmark

Input: the immutable [captured run metadata][s], observed on
10 December 2026 at 20:38:55 UTC. The enclosing directory date does not make
these current observations. Retain its SHA-256 in the result.

| Contract | Rule |
| --- | --- |
| Unit | One completed first-attempt workflow run on a main push |
| Prediction time | Earliest creation time among all runs of the same commit |
| Outcome | Success = 0; failure or timed out = 1 |
| Exclusions | Reruns, censored and other non-decisive outcomes |
| Identity | Exact commit SHA and workflow path plus workflow ID |
| Availability | A prior result's update time is strictly before prediction |
| Split | Fixed 70% chronological commit-group warmup boundary |
| Purge | Entire groups crossing the warmup boundary |
| Baseline | Per-workflow Beta(1,1) smoothed failure frequency |
| Comparator | Beta(1,1) first-order outcome transition frequencies |
| Fallback | Rate baseline when no applicable transition is observable |
| Scores | Brier score and log loss on identical evaluation rows |

Choose the split from all structurally valid commit groups before filtering
outcomes. Same-commit sibling workflows share a prediction time and cannot
observe each other's outcomes. Equal-time updates are unavailable. Historical
transitions must use the predecessor available at that historical prediction,
not the final retrospective order of outcomes.

This is a **prequential backtest**: fixed rules may learn from earlier
evaluation outcomes after those outcomes become observable. It is not an
independent frozen test set. No hyperparameter selection is performed on the
evaluation period.

The source inventory and outcomes were inspected before this demonstrator's
rules were chosen. Its performance estimates are exploratory retrospective
results, not preregistered evidence. A later model-selection study needs the
separate untouched evaluation window described below.

The estimand is performance within the snapshot's completed, decisive,
unrepeated first-attempt subset. A result that was historically observable
can be absent because its run was later retried before capture. This is not
a reconstruction of every historical run or an online agent's information.
Appending records can also move the 70% cutoff and change purged history.
Changing the cohort or cutoff requires a new analysis; only the unchanged
cohort and split support the stated future-label invariance checks.

The snapshot has 302 rows and 183 commit groups. Excluding nine cancelled runs,
one skipped run and one latest rerun leaves 291 eligible first attempts.
The fixed cutoff is 7 December 2026 at 21:00:50 UTC. There are 143 warmup and
148 evaluation rows. All 16 evaluation failures occur in the newly appearing
repository-assurance workflow. Per-workflow support and cold starts must
accompany pooled scores; this dataset cannot establish reliable generalisation
across independent failure episodes or repositories.

## Acceptance of the bounded implementation

- Validate source identity, pagination, timestamps, attempts, commit identity
  and outcome semantics before scoring; reject malformed and non-finite input.
- Demonstrate unavailable-predecessor, same-time, same-commit and future-label
  invariance with negative tests. Test boundary purging, outcome-independent
  splitting, rerun exclusion and workflow-ID changes.
- Preserve exactly-once exclusion accounting, source ordering invariance,
  finite cold-start behavior, hand-calculated probabilities and empty-data
  insufficiency. No evaluated rows means null scores, not zero error.
- Report actual source/code hashes, protocol, support, prediction provenance,
  scores and measured execution cost. Keep unavailable resource measures null.
- Retain independent review, failed attempts and exact candidate verification.
  The native hook, hosted checks and receiving-main evidence remain required.

The [qualification record][q] contains actual execution and review
evidence. Engineering acceptance does not complete A07, admit a scientific
cohort or qualify a neural world model.

## 20 December continuation: explicit evaluation window

The [PR372 receiving record][r] verifies the original bounded implementation,
its actual native hook, full hosted checks and receiving main. The historical
local failures remain evidence. A07 and A05 remain in progress.

The existing comparator is the consumer for an optional explicit-window mode.
Its default 70% cutoff moves when later commit groups are appended. Fixed dates
allow the same historical interval to be compared across a larger capture
without changing the accepted default or adding a forecasting service.

Supply `--evaluation-start` and `--evaluation-end` together. Both need explicit
timezones and are normalized to UTC. Require start < end <= capture time.
Validate the whole snapshot first, including rows outside the analysis window.

| Boundary | Explicit-window rule |
| --- | --- |
| Group inputs | Only rows created before end contribute to commit groups |
| Prediction interval | Start inclusive; end exclusive |
| Warmup | Earlier groups, with the existing whole-group start-boundary purge |
| Label horizon | Completed decisive first-attempt labels updated by end |
| Later observations | Excluded from scoring and history with explicit reasons |
| Historical availability | Outcome update strictly before each prediction time |
| Empty support | Insufficient-data receipt and null scores |

Filtering post-end rows before grouping also protects an old commit from a
newly appended post-end sibling. Tests cover that counterexample separately
from appending unrelated future commits. Full capture counts and excluded rows
can change; invariance applies to the retained analysis cohort, predictions,
histories, transitions and scores.

Fixed dates do not prove preregistration or reconstruct historical observations.
The same retained rows must remain unchanged. A later capture can replace a
run with a new attempt, omit an earlier outcome or revise its update time.
Those changes need a new analysis and cannot be repaired by fixed dates.
Explicit-window outputs remain exploratory and prequential.

The [continuation qualification record][q2] defines its validation boundary.
Reuse existing Strict CI discovery and free standard public CPU runners.
No shared observer, routing workflow, collector or schedule changes belong
to this increment. Under the current hosted-only policy, examples execute
in an ephemeral GitHub runner; do not create or retain local checkouts/data.

## Conditional next increment

First improve the existing metadata collection if a real operational consumer
needs prospective forecasts. Preserve run attempts as separate events, workflow
and source versions, observation time, actual completion evidence and explicit
unknowns. Actions, costs and recovery labels need their own observed evidence.
An update timestamp alone supplies none of those quantities.

Freeze the target, observation window, evaluation horizon, exclusion rules,
independent episode grouping, calibration measures and decision criterion before
running a learned comparator. Keep a later untouched evaluation window separate
from development and record workflow changes and cold starts.

Only if simple baselines leave a useful, measurable gap should the owner select
one small GRU, state-space or RSSM comparator. Bound parameters, input history,
wall time and memory; pin code, weights and licence. Compare on the same
eligible rows against the retained simple methods, including uncertainty and
actual CPU cost. A toy training pass is execution evidence only. No model is
selected by this plan, and no neural dependency is added to the current package.

DreamerV3's small configurable RSSM is an architecture reference. Its policy
learning, reward objective and imagined rollouts are unnecessary for the
current observational question. DayDreamer and TD-MPC2 do not supply missing
operational action-outcome evidence. A smaller conventional temporal model may
be sufficient.

Keep the external service budget at USD 0. Only eligible public metadata or
synthetic fixtures may run on free standard public CPU runners. If the selected
experiment cannot fit, retain the hold; this plan authorises no paid or GPU
lane.

## Interpretation limits

All receipts preserve report-only execution, no GitHub writes and no automatic
milestone promotion. Forecast association does not estimate the benefit of a
retry or repair. Metadata update intervals are neither verified incident MTTR
nor queue time or CPU usage. Better pooled loss does not establish operational
benefit, biological validity or an autonomous remediation policy.

Scientific extensions remain in [T05][5] and [T06][6], with their own
question-specific admission and existing analysis controls.

[p]: ../../work-packages/WP-A07-TEMPORAL-BASELINE-01.json
[s]: ../../../research/qualification/assurance-2026-12-11/operations-input.json
[q]: ../../../research/qualification/a07-temporal-baseline-2026-12-17/README.md
[5]: ../t05-multiomics/world-model-evaluation.md
[6]: ../t06-toxin/dynamics-evaluation.md

[w]: ../../work-packages/WP-A07-FIXED-WINDOW-01.json
[r]: ../../../research/qualification/a07-temporal-baseline-2026-12-17/receiving-2026-12-20.json
[q2]: ../../../research/qualification/a07-fixed-window-2026-12-20/README.md
