# A07 advisory reranker pilot

## Scope and receiving boundary

The 17 December 2026 owner direction authorises implementation of a bounded
repository-triage pilot. [WP-A07-ADVISORY-RERANKER-01][package] binds it to
`A07.operational_maturity` without changing that milestone's recorded status.
This package has its own optional read-only inference runtime and receiving
boundary. The already received [A07 hosted telemetry package][telemetry]
continues to own workflow-health auditing and deterministic run-state triage.

The pilot ranks existing work-package context, informational label candidates
and prior CI-failure context for public issues and PRs. The default baseline
uses deterministic metadata/identifier/path rules and lexical retrieval.
Optional MiniLM inference runs on CPU and produces advisory comparisons.
It does not become a prerequisite for scientific jobs, required repository
checks or the existing publisher. [Current policy][policy] and
[Conductor dependencies][dependencies] remain authoritative.

Implementation, local qualification, hosted execution, protected receiving and
task effectiveness are separate claims. The acceptance checklist below does
not assert that any unrecorded command or model run succeeded.

## Why this repository needs a bounded pilot

The dated GitHub inspection found five actual issues: three open and two
closed. All five and the sampled 30 recent PRs had no labels. That small
issue history cannot establish repository-specific classification accuracy.
The [Renovate dashboard][dashboard] already has explicit bot provenance.
Other issues expose the GitHub App submission route, which is not proof of
content authorship. Explicit metadata should be used before a text model.

[Issue 15][issue15] preserves a long historical body below a current-status
header. Older non-admission statements are not the current state of its
selected scope. The input contract therefore requires a bounded `current_text`
field prepared from identified current material. The CLI does not invent a
summary by silently truncating an entire historical body. Ambiguous selection
needs review; a caller's selection is not independent validation.

Related work also differs from duplicate work. [PR 282][pr282] was redundant
because its tree matched main with zero changed files. [PR 277][pr277] touched
frozen evidence despite a cosmetic description. Exact Git and immutable-path
checks own those decisions. Semantic similarity can retrieve relevant context,
but it cannot supply the missing evidence or grant execution authority.

## Input and output contract

- Inputs contain only eligible public issue/PR metadata, reviewed current text,
  bounded paths and source identities. Optional source URL and
  observation/update timestamps remain available for review. Caller-supplied
  metadata is not authenticated by its digest.
- Explicit origin, work-package/track references and path matches are separate
  rule observations. Unknown origin remains unknown. A submission through an
  App and declared agent authorship are different observations.
- Candidate descriptions come from the current package inventory and the
  reviewed [candidate catalogue][catalogue]. Labels are informational proposals;
  the existing action label `Amazon Q development agent` is not an output
  permission. Multiple topics may be relevant to one item.
- Received packages remain historical context. Only active reservations confer
  current path ownership. The `precedent` catalogue entries are maintained
  runbook descriptions, not proof of a particular incident's successful repair.
- Requests bind the snapshot, catalogue and package inventory using
  `input_sha256`, `catalogue_sha256`, `packages_sha256` and `request_sha256`.
  Canonical hashing uses the declared `canonical-json-utf8-v1` encoding.
- A supplied score receipt must bind the same request, identify the exact model
  revision/backend and contain complete, unique, finite item/candidate pairs.
  The separate runtime evidence records configuration and installed
  dependencies.
- Outputs preserve lexical and optional model rankings by candidate kind,
  identify uncalibrated scores and record abstention from automatic decisions.
  `advisory_only`, `no_action` and `scores_are_probabilities=false` make the
  non-executing boundary explicit.
- The core reads supplied files and existing package records, and writes the
  requested output file. It makes no network call or GitHub mutation.

## Offline interface

The core interface prepares a request independently of model availability:

```sh
python scripts/advisory_triage.py prepare \
  --snapshot snapshot.json \
  --catalogue conductor/triage-candidates.json \
  --repo-root . \
  --output request.json \
  --top-k 5

python scripts/advisory_triage.py finish \
  --request request.json \
  --output advisory.json
```

The optional runtime consumes the prepared request. Once an actual bound
score receipt exists, `finish --scores scores.json` preserves model rankings
beside the same lexical baseline. Missing or failed inference is recorded as
unavailable; lexical output is not a model-execution receipt. The
[optional runtime][runtime] owns its exact invocation and immutable dependency,
model and configuration records.

## Hosted execution and model boundary

The [advisory workflow][workflow] uses free standard `ubuntu-24.04` execution
for eligible public metadata, with bounded runtime/input sizes, read-only
permissions and advisory summary/JSON artifacts. It does not write labels,
comments, assignees, approvals, issue state, branches or readiness records.
Untrusted issue content remains data; it is not shell, model-loading code or an
instruction to execute repository actions.

It runs the committed development cases on relevant PR/push changes and manual
dispatch. It does not collect or triage live newly opened issues. The received
[observer PR][observer] owns live metadata observation. This package's
[Conductor plan][plan] uses disjoint paths and leaves that observer's workflow
and T00 assurance navigation intact. Its candidate labels use the observer's
controlled vocabulary.

The initial optional model is `cross-encoder/ms-marco-MiniLM-L6-v2`, using
immutable publisher assets and a locked ONNX CPU runtime. Model/runtime files
are isolated under `tools/triage-reranker/`; scientific lockfiles and execution
environments do not acquire these dependencies. Pin model assets and runtime
configuration before execution, preserve failure receipts and measure actual
load/inference resource use. No GPU, paid/larger runner or external model API
is part of this pilot. Suitability on public CPU runners is a design choice,
not an unmeasured throughput or accuracy claim.

## Received foundation and dense adapter

The original Phase 1 increment was accepted in PR #368, with an identical
tested and receiving tree and 44 successful Strict checks on each route.
The [receiving reconciliation][receiving] preserves that historical result,
the received dense pilot from PR #371 and current-base observations. The
package stays active for its adapter and independent task-evaluation phases.

The opt-in dense adapter uses the existing full-corpus retrieval core before
the current per-kind shortlist. The current snapshot, including provenance,
paths and references, is bound into its query identity. Catalogue and package
bytes are reconstructed at receipt consumption. Stale or incomplete embeddings
cannot be applied to another current request.

Known Renovate cases remain deterministic-only. Empty or entirely skipped
work produces an explicit no-model-required result, without invented vectors.
Explicit package/reference, active-path and track matches retain precedence.
Dense scores and reciprocal-rank fusion never become calibrated probabilities.

The existing development workflow now retains four distinct comparisons:

- Original lexical candidate selection, with lexical ordering.
- Original lexical candidate selection, with the existing MiniLM reranker.
- Dense/lexical hybrid selection, with lexical ordering of those candidates.
- Dense/lexical hybrid selection, with the same reranker from its offline cache.

The hybrid lexical result is conditional on the hybrid shortlist. It is not a
replacement measurement of the original baseline. The default standalone
prepare/finish interface retains its original behavior when dense input is
absent. No live collector, scheduled writer, model asset or runtime lock
changes.

For a reviewed development snapshot, use the existing encoder as follows:

```sh
python scripts/advisory_triage.py dense-inputs \
  --snapshot snapshot.json --catalogue conductor/triage-candidates.json \
  --repo-root . --corpus-output corpus.json --queries-output queries.json

python scripts/dense_encoder.py \
  --corpus corpus.json --queries queries.json --model bge-small \
  --cache-dir model-cache --output embeddings.json

python scripts/advisory_triage.py prepare \
  --snapshot snapshot.json --catalogue conductor/triage-candidates.json \
  --repo-root . --dense-embeddings embeddings.json --output hybrid-request.json
```

Run the encoder in the existing optional hash-locked environment. The core
continues to require no optional model dependency. The explicit
`development_advisory_snapshots` scope separates these synthetic advisory
cases from the original package-derived dense benchmark. Both are development
work; independent real-task quality, calibration and label writes remain held.

The integrated candidate still requires its own actual hosted model execution,
installed-hook replay, full protected checks, independent source review and
receiving-main observation. Historical pilot success is not a pass for the new
adapter. Later routine receiving observations belong in the PR/CI record.

## Qualification phases

### Phase 1: deterministic foundation and development comparison

- [x] Validate public snapshot and candidate schemas, bounded current-text
  selection, source identities and deterministic rule priority.
- [x] Exercise malformed, duplicate, nonfinite, mismatched and unavailable
  inputs; verify that no GitHub write or automatic action is produced.
- [x] Run [offline development cases][cases] against the same lexical baseline
  and, where actually available, the immutable MiniLM runtime.
- [x] Retain exact input/request/model/configuration identities, all failures,
  actual commands, candidate rankings and measured execution resources.
- [x] Obtain independent source review and the existing exact-current-base
  native-hook, hosted checks and receiving-main evidence.

Development examples and synthetic regressions qualify implementation
behaviour. They do not supply held-out real-task performance, calibrated
probabilities, measured maintainer benefit or completed A07 assurance.

The eighteen development fixtures include five catalogue path patterns,
explicit package routing, bot/App provenance, an action-label request and an
unrelated request. Every case has ranking or no-action contract expectations.
Negative expectations retain false suggestions; semantic ranking misses do not
fail CI, whereas a failed deterministic contract does. In the original
baseline, `--top-k 10` admits all seven label candidates; package and runbook
retrieval requires lexical or explicit-rule evidence. The optional dense path
also permits candidates retrieved through their embeddings.

### Phase 2: independently adjudicated real-task evaluation

This phase remains future work. Collect eligible real PR/issue/CI tasks with
independent adjudication of relevant packages, labels and precedents. Preserve
ambiguous and none-of-the-candidates outcomes. Group linked PRs, work packages
and repeated failure families together, then hold out later groups to reduce
train/test leakage. Do not tune thresholds on the held-out set.

Compare deterministic rules plus lexical retrieval with MiniLM and a separately
selected, publisher-verified ModernBERT reranker on the same candidate sets.
Measure candidate recall, top-k ranking quality, false suggestions, abstention
coverage and CPU/memory/cold-start costs. Report uncertainty and small-stratum
limits. Keep the lexical baseline if the model supplies no demonstrated gain.

### Phase 3: calibration and optional informational labels

This phase remains deferred until Phase 2 supports it. Fit per-label decision
rules using a separate calibration partition, evaluate on the held-out tasks
and define measured precision/coverage trade-offs. Raw reranker scores and
score margins are not probabilities or permissions.

Any later informational-label writer requires its own reviewed allowlist,
fresh issue-state binding, idempotence, provenance and maintainer override.
Preserve existing human labels and abstain on insufficient evidence. Model
recommendations never authorize agent dispatch, merging, readiness promotion,
scientific admission or full issue closure. These action paths remain outside
this package, including when a proposed topic label has a high score.

## Recorded evidence and remaining checks

[qualification.json](qualification.json) records forty passing focused tests,
the independent 47-assertion development replay and the lexical results.
[review.json](review.json) records eight repaired findings and actual
independent engineering review. Source hashes bind these observations;
none is a model
accuracy or scientific acceptance claim.

The full local baseline exhausted workspace disk during Rust coverage. A later
local model comparison terminated with SIGKILL before producing scores. Both
failures are retained; the precise cause of SIGKILL is unverified. The workspace
recovered with the source intact. The final hosted CPU comparison and repository
gates must supply their own current-candidate evidence.

The integrator must record these outcomes separately:

- Actual deterministic/lexical regression and development-comparison outcomes.
- Actual immutable model execution or the precise unavailable/failed state.
- Exact-source independent review and repair outcomes.
- Current-base native-hook and hosted check receipts, without gate waivers.
- Receiving commit/tree, changed-blob verification and receiving-main checks.

Do not fill these gaps with proposed scores, estimated runtime, simulated
review, successful unrelated CI or an assumed model download. Preserve
`A07.operational_maturity`, scientific milestones, the generated track index
and the received telemetry package without status changes from this pilot.

[package]: ../../../conductor/work-packages/WP-A07-ADVISORY-RERANKER-01.json
[telemetry]: ../../../conductor/work-packages/WP-A07-HOSTED-TELEMETRY-01.json
[policy]: ../../../conductor/policy/current.md
[dependencies]: ../../../conductor/dependencies.json
[catalogue]: ../../../conductor/triage-candidates.json
[runtime]: ../../../tools/triage-reranker/README.md
[workflow]: ../../../.github/workflows/advisory-triage.yml
[cases]: cases.json
[dashboard]: https://github.com/edithatogo/rare-venomics/issues/18
[issue15]: https://github.com/edithatogo/rare-venomics/issues/15
[pr282]: https://github.com/edithatogo/rare-venomics/pull/282
[pr277]: https://github.com/edithatogo/rare-venomics/pull/277
[observer]: https://github.com/edithatogo/rare-venomics/pull/367
[plan]: ../../../conductor/tracks/t00-advisory-reranker/plan.md

[receiving]: receiving.json

## Independent adapter source review

The [structured review](dense-adapter-review.json) records two actual separate
read-only agent contexts. Each reviewer excluded the files they authored.
The review binds exact Git blobs and preserves attempted counterexamples,
scope limits and the strongest alternative explanation for apparent benefit.

| Finding | Repair |
| --- | --- |
| TEST-PAIR-01 | Isolate hybrid-only pair overflow with fresh inputs. |
| DOC-GATE-01 | Wrap the observed overlong prose line. |
| DOC-OWNER-02 | Date historical ownership and name current continuations. |
| DOC-SCOPE-03 | Scope the lexical prerequisite to the original baseline. |

All four source findings were repaired and independently re-reviewed.
The source review leaves actual candidate execution and receiving acceptance
held. Static inspection is not a test run. Preserve its original disposition
and record later outcomes in the PR/CI evidence record.
