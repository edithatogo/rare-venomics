# Repository routing continuation — 17 December 2026

This is a bounded engineering continuation of WP-ASSURANCE-01 under existing
A07/A05 responsibilities. Its parent is the deterministic observer received
through PR #367 at `667667dccb4d8f0466f816364540aaa9dd173aba`.

## Scope and authority

The candidate adds a finite route catalogue, rules-first preparation of bounded
public issue/PR inputs, an isolated pinned CPU adapter and controlled shadow
reports. A07's manual `routing-shadow` mode is restricted to trusted `main`
in the public repository. It has read-only permissions and no label, comment,
issue-closure, merge, workflow-dispatch or readiness writer.

The baseline is BGE-small with explicit ONNX CPU inference and CLS pooling.
Its cosine scores are uncalibrated. Arch Q4 is an inactive comparator; no Arch
runtime or licence-use qualification is claimed. Other semantic components
may consume a validated route later, but this increment does not automatically
chain agents, rank scientific readiness or grant actions from issue prose.

## Interfaces

```sh
python scripts/triage_route_evaluation.py prepare \
  --root . --source-revision COMMIT_SHA \
  --issues TEMP/issues.json --output-dir TEMP/prepared

uv sync --project tools/triage-routing --frozen --python 3.12.16
tools/triage-routing/.venv/bin/python scripts/triage_route_model.py \
  --requests TEMP/prepared/requests.json \
  --routes conductor/triage-routes.json --models conductor/triage-models.json \
  --output TEMP/predictions.json --cache-dir TEMP/model-cache

python scripts/triage_route_evaluation.py report \
  --cases TEMP/prepared/cases.json --predictions TEMP/predictions.json \
  --output-dir TEMP/report
```

`TEMP` and `COMMIT_SHA` are placeholders. The workflow uses actual
runner-temporary paths and the checked-out immutable Git revision. The case
manifest and predictions bind the route policy and exact text hashes. Raw
title/body requests are ephemeral and excluded from reports and uploads.
Only unresolved eligible cases enter inference. Missing, malformed, truncated,
ambiguous and stale observations remain distinct from valid candidates.
Existing observer labels and Conductor states retain their own contracts.

## Acceptance matrix

- **Software behavior**
  Evidence required: Tests, types/lint/coverage, native-hook and hosted gates
  Boundary: Exact candidate results required before receiving
- **Native CPU execution**
  Evidence required: Source/model/runtime receipt from standard public GitHub
  runner
  Boundary: Not established by mocked tests
- **Routing accuracy**
  Evidence required: Independently annotated real cases, frozen grouped split,
  predeclared thresholds, paired comparison
  Boundary: Incomplete
- **Automatic advisory labels**
  Evidence required: Accepted accuracy plus fresh-input/allowlist/idempotency
  writer qualification
  Boundary: Incomplete; no writer supplied
- **Scientific or A07 completion**
  Evidence required: Existing canonical admissions and wider assurance evidence
  Boundary: Not supplied

## Evaluation follow-through

Freeze eligible real snapshots with IDs, timestamps, hashes and work-package
or issue-family groups. Independently adjudicate expected routes before viewing
predictions; retain disagreements and unsupported cases. Separate development
and held-out groups, keeping expected labels unavailable to inference.
Report deterministic coverage, model performance on unresolved cases, per-route
confusion/error counts, missingness/abstention and measured CPU resources.
Include every eligible case in its denominator. An unlabelled live run can
establish execution, not accuracy or benefit.

The small open-issue inventory cannot establish supervised performance.
Historical PRs and package families may supply relevant examples, subject to
source review and split independence. Synthetic tests remain software controls
and are never renamed as real data.

## Verification provenance

The initial pre-change deep verification ran at observer head
`543315ea9301c46a44371f154f4f2eee1b636953` and failed with absent native
Rust/scanner/hook and pinned context-engine tooling. Python types and publisher
tests passed in that run; its full gate did not pass. The original executor
exhausted disk space during privacy-tool bootstrap and was replaced. Later
transport interruptions were also observed. No successful native replay or
model execution is inferred from those attempts.

The evaluator's focused run before the second interruption passed 24 tests
and reported 100% coverage over 298 statements and 106 branches. These are
historical local results, not qualification of reconstructed or later source
bytes. Subsequent evidence must identify the actual current candidate and
environment. API staging, if used, remains subject to the repository's
exact-tree installed-hook replay and complete hosted acceptance.

Independent engineering review applies the R05/R06 portions of panel-v2.
Unrelated scientific roles are not applicable to this metadata-only increment.
Preserve findings, repairs, failures and unknown reviewer-model build details.
Keep WP-ASSURANCE-01 and wider A01–A08 work open.

## Retained candidate and review

See [candidate.json](candidate.json), [review.md](review.md) and
[review.json](review.json) for source identities, actual focused checks,
independent failure controls, repaired findings and incomplete acceptance.

## 20 December — live execution and frozen-reference comparison

The [continuation intake](continuation-2026-12-20.json) records the first actual
trusted-main routing run, 50564906620. Runtime installation, audit and input
preparation passed, but model initialization failed before any embedding call.
All ten cases remain represented: three deterministic routes, four unavailable
model residuals and three truncation holds. The original failed run is retained.

Source review found tokenizer calls absent from the pinned 1.0 API. The
continuation reuses the existing dense encoder's specification/compile pattern,
keeps token truncation explicit and adds finite diagnostic reasons without
provider messages or source text. Model/runtime identities and resource limits
are unchanged. Actual repaired-source execution remains a separate gate.

The same evaluator now accepts a frozen reference through `evaluate`, with
exact case/policy binding, family/time splits and explicit annotation provenance.
See the [reference protocol](evaluation-protocol.md). It compares rules on all
cases, the model only on eligible residuals and combined outcomes, retaining
missing predictions, unresolved annotations and undefined rates. Its reports
cannot authenticate independence or enable labels.

The pre-change full Strict receipt on main d4fe6e4 passed all 44 checks.
Those results qualify the baseline only. The integrated continuation requires
its own independent review, native-hook replay, full hosted checks and
receiving observations. The independent real-case benchmark and separate
advisory label writer remain incomplete.
