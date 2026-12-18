# Routing engineering review

The separate reviewer agent inspected the exact code at
`3c2dd9c40e83ca63f8e7864a238632d2bb6d1e58`. The
[machine-readable review](review.json) records source identities, observations,
actual checks, failures, attempted falsifications and remaining holds.

## Findings

The reviewer found a material reporting defect: a nonzero report exit stopped
the shell before summary and model-receipt preservation. The frozen workflow
captures that status, retains available controlled evidence, then returns the
original failure. The reviewer inspected this repair in the final delta.

No remaining blocking finding was identified in the bounded advisory code.
The final delta confirms the isolated frozen no-build runtime, pre-inference
installed-runtime audit, read-only scopes and manual trusted-main public-runner
restriction. Model tests use mocks; those tests do not qualify native inference.

## Actual independent checks

The reviewer reran all 24 evaluator tests on Python 3.12.16 and checked the
23-package lock offline. Three injected-backend controls verified exception
nondisclosure, invalid text-hash rejection before model loading and held
truncated reference output. The final combined replay attempt failed before
dispatch with HTTP 502; static final-delta review is not represented as a
successful exact-commit execution.

One reviewer agent simulated R05/R06 engineering roles. The session declared
GPT-6 Astra Pro, but its actual build/version and model diversity were not
independently exposed. This is not a human expert panel. Scientific R01–R04
checks are not applicable to this metadata-only increment and are not counted
as passed.

## Remaining holds

Native ONNX output compatibility and measured CPU resources require an actual
permitted hosted run with at least one model call. Independent annotations,
grouped holdouts and route-specific acceptance criteria are still required for
accuracy and calibrated abstention. Live issue freshness is not rechecked;
snapshot/input mismatches alone are rejected.

The strongest competing explanation is that nearest-cosine ranking looks
plausible while adding little beyond the existing deterministic rules.
Successful synthetic tests or an unlabelled observation cannot settle that.
Automatic advisory labels, scientific promotion and wider A07 completion
remain outside this accepted code-design boundary.

The [candidate record](candidate.json) separates these claims from current-base
native-hook, hosted and receiving gates. This review waives none of those gates.
