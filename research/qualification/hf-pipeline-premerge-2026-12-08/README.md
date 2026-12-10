# Initial pipeline qualification findings — 8 December 2026

The first [PR #149
candidate](https://github.com/edithatogo/rare-venomics/commit/be70d2223bf6b74b7c68f5c0c27479079f6e2dc2)
was not accepted for merge. This directory preserves its actual failure evidence
before the corrected candidate receives fresh qualification.

## Hosted workflow error

[Strict CI run
47856487359](https://github.com/edithatogo/rare-venomics/actions/runs/47856487359)
passed 33 of 34 full checks and 300 repository harness tests. The installed
native-hook replay correctly failed because `runner.temp` is unavailable in a
job-level environment expression. The publisher workflow now initializes its
work directory from `RUNNER_TEMP` inside the successful current-source gate,
exports it for that step and persists it through `GITHUB_ENV` for later steps.
No verification check or threshold was removed.

The original artifact was independently downloaded, checked against its size
and SHA-256, and found to contain 50 unique CRC-valid members. The exact
[Strict receipt](initial-strict-receipt.json), [workflow
diagnostic](initial-workflow-lint.log)
and [artifact identity](initial-failure.json) remain available here. Dirty
paths in the receipt are the actual staged candidate on its current base
during the attempted native commit; they do not establish a completed replay.

## Independent result-binding review

An independent [offline probe](initial-decision-binding-probe.json) modified
three retained records while rebuilding their hashes: receipt source revision,
execution status and engineering decision. The initial publication validator
accepted those internally hashed records despite a retained all-held result.
This was an evidence-validation defect, not an observed incorrect production
result. The probe uses the existing 151-cell software fixture and a central
renderer test double; the committed production plan contains 166 cells.

The correction binds execution and engineering decisions to the actual validated
counts and the receipt to its source, analysis and attempt identities. Coherent
hashes alone do not establish those semantic relationships. Its regressions,
independent review and new hosted checks must pass before integration.

These findings do not represent new source acquisition, Hugging Face
publication,
scientific analysis or scientific admission. Preserve this initial failed
qualification alongside the eventual receiving receipt.
