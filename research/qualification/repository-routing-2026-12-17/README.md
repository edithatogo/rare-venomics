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
