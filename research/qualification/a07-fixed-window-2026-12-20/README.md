# A07 fixed evaluation window

Prepared 20 December 2026 for [WP-A07-FIXED-WINDOW-01][package].
The consumer is the existing A07 rate-versus-Markov retrospective comparator.
The [temporal plan][plan] owns its interval, availability and interpretation
contract. No learned model is introduced.

## Why this extension is needed

The accepted 70% split changes when a larger snapshot adds later commit groups.
That can change the earlier comparison and purged history. The opt-in explicit
window fixes this demonstrated comparison problem while retaining the original
mode and golden arithmetic.

The software accepts explicit start and end timestamps together, with timezone
information and start < end <= snapshot capture time. It validates every row,
then removes post-end creations before grouping. Predictions use [start, end);
eligible result labels must be observable by the end. Historical predecessors
still require an update strictly before each prediction time.

A post-end sibling of an existing commit cannot change its earlier group.
Cancelled, retried and incomplete pre-end rows still establish group timing
before outcome selection. Unknown late results are excluded from scores and
history. Source changes to retained historical rows remain a separate analysis.

## Hosted replay

Use the existing frozen runtime within an ephemeral GitHub-hosted runner.
The original public metadata fixture is a software regression input. Its dates
and outcomes were already inspected; this example is not a preregistration.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/a07_temporal_baseline.py \
  --snapshot \
  research/qualification/assurance-2026-12-11/operations-input.json \
  --expected-sha256 \
  d2c738b643a0c98df7eaba323b925f8a740c1331f4adb939db2823d6d09ee711 \
  --source-revision "$GITHUB_SHA" \
  --evaluation-start 2026-12-07T21:00:50Z \
  --evaluation-end 2026-12-10T20:38:55Z \
  --output "$RUNNER_TEMP/a07-fixed-window.json"
```

The end includes result updates at the endpoint but excludes newly created
runs at that endpoint. Omitting both flags keeps the legacy 70% mode.
Omitting one, using a naive timestamp or selecting an unobserved end fails
closed. Source/input/code identities and input-overwrite protection remain.

## Acceptance and evidence

The existing Strict CI test discovery executes the added cases. Required
negative controls cover post-end additions, post-end siblings, delayed labels,
equal timestamps, whole-group purging, cold starts, incomplete configurations,
unobserved windows, malformed out-of-window rows and honest null scores.

Before implementation, current main
`d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a` passed full Strict CI
[50522831169][baseline]: all 44 checks, including the 17 existing temporal
tests. The [baseline receiving record][receiving] binds the prior PR372
native-hook artifact, receiving main and unchanged delivered blobs.
The unrelated historical publisher failure and prior local failures are
preserved; no blanket all-workflows-passed claim is made.

Independent [source review][review] found no material issues in the code,
tests or documentation. The review records exact blobs and independently
reconstructed arithmetic; it is separate from Python execution evidence.

This preparation record does not claim that the new source has passed
qualification. Preserve actual candidate review, native-hook, hosted checks,
provider coverage and receiving observations in its associated PR and CI
evidence. The exact current-base tree must pass before merge; verify receiving
main afterward. Routine receiving observations do not require another PR.

## Interpretation and ownership

Outputs are advisory JSON. Fixed dates are caller-selected retrospective
controls; they do not establish prospective utility, complete attempt history,
independent incidents, causal retry effects or a qualified neural world model.

The original baseline package is reconciled as received in this substantive
continuation. The new package owns only its comparator/test/plan extension and
dated evidence. The shared Assurance collector and routing work retain their
owners. T05 paired-data and T06 predictive-consumer holds remain unchanged.
Use only free standard public CPU execution and USD 0 external-service cost.

[package]: ../../../conductor/work-packages/WP-A07-FIXED-WINDOW-01.json
[plan]: ../../../conductor/tracks/t00-assurance/temporal-evaluation.md
[receiving]: ../a07-temporal-baseline-2026-12-17/receiving-2026-12-20.json
[baseline]: https://github.com/edithatogo/rare-venomics/actions/runs/50522831169
[review]: review.json

## 21 December: remaining repository-health repair

The preparation statements above describe the original candidate. Later
[qualification and receiving observations][continuation] retain their exact
sources and supersede the earlier queued execution status.

PR451 merged the reviewed implementation. Its final PR Strict run and later
main baseline each passed all 44 checks and all 26 temporal tests. The exact
merge's receiving Strict run was cancelled before execution, and its tree
differed from the pre-merge native-hook candidate. The record preserves these
distinctions; later integration testing does not rewrite the earlier evidence.

The original universal-health job failed on an 81-character table row in the
temporal plan. That row remained unchanged on the inspected main. This repair
shortens only its label to "History availability"; the strict availability
rule is unchanged. No lint exclusion or implementation change is introduced.

The existing work package stays active for this concrete qualification repair.
The repository-assurance workflow was also observed as manually disabled.
Require its actual authorized execution and universal-health success, alongside
the other current-base gates, before acceptance.
Keep subsequent receiving observations with the follow-up PR, and reconcile
this package with the next substantive increment.

[continuation]: continuation-2026-12-21.json
