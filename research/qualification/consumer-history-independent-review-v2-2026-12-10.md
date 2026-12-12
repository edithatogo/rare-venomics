# Consumer history-scanner independent review

## Decision and exact scope

Accepted for integration qualification, with no material source finding,
against six-file patch
`d71bc7109e72100599fc3e555ad4f8841973c771a8ce250f39d1dccb43ebb88b`.

The consumer base is
`46f250de85e37b5834226ada1bef36b2eca0f317`. The adopted central main revision is
`57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf`. All six file digests and Git blobs
match the frozen author manifest and their exact base objects.

This is one actual independent context, separate from the patch author.
It covers the proposed source, inherited trust and rejection boundaries,
workflow setup, log projection and retained execution evidence. Final
integrated hosted checks and the actual native hook remain separate.

## Boundary review

The consumer adds a history entry point that validates the existing external
tool checkout and invokes its pinned full-history scanner. The central
scanner retains the complete reachable-history and merge-diff semantics and
owns the exact historical nonsecret classification.

The existing consumer trust, installation and staged-check function bodies
are unchanged as Python ASTs. The default-rule current-source scan block is
byte-identical. No local allowlist, rule exclusion or staged admission is
introduced. The central pin is the same in the hook, setup command and
separate privacy action.

Setup now precedes both the PR hook replay and every non-PR Strict CI route.
Workflow permissions are unchanged. Manual official-device qualification
still needs its configured external tooling; this increment neither activates
nor qualifies that separate route.

The adapter projects only the expected summary fields and hashes paths.
It does not print raw paths, matches, unexpected fields or scanner stderr.
Missing, dirty or differently pinned tooling, scanner errors, malformed
summaries and timeouts retain failure outcomes.

## Evidence actually received

|Retained result|Observed outcome|
|---|---|
|Focused history, hook and verification suite|33 tests, passed|
|Final exact-source harness|443 tests, passed; 5 existing skips|
|Publisher suite|114 tests, passed|
|Changed executable hook lines|43 of 43 covered|
|Actual historical findings|8 detected, 8 reviewed, 0 blocking|
|Full local Strict before|48 checks, 33 failed|
|Full local Strict after|48 checks, 32 failed|

The sole repaired Strict check is `history-secrets`. The original proof
source snapshot still fails its source scan in this isolated proposal, and
unavailable native tools and reports remain failed. The root's separately
prepared publication projections and integrated hosted run must establish
their own current-source and staged outcomes.

The real merge-only synthetic canary test calls the qualified wrapper and
retains the negative control without merge-diff traversal. Retained tests
also cover safe log projection, exact invocation arguments, unreviewed
findings, error responses, missing tooling and unchanged workflow ordering.
No tests or scanners were rerun by this independent reviewer.

## Limits

The Python changed-line result is not a complete mixed-language gate.
No official device, scientific admission or dataset permission is inferred
from this engineering change. No cohort data, scientific outputs or outcome
values were inspected.

The paired JSON and source receiving record bind all six source files,
the exact patch, actual receipts and limitations. Consumer merge acceptance
requires its actual integrated current-base checks and native-hook receipt.
