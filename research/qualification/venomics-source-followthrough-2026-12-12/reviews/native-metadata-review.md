# Independent native metadata finding review

Date: 12 December 2026, Australia/Brisbane.

**Decision:** accept a single semantic field rename to
`published_branch_revision`, retaining the complete unchanged public Git
revision. The original final-native failure remains failed. The actual
installed hook must run successfully on the complete repaired candidate.

This is an actual separate reviewer context, `verification_setup`, covering
R05 and R06 proportionately. The reviewer did not edit integration metadata,
scanner configuration, finding registries, exclusions or thresholds. Exact
commands and evidence identities are in the
[structured review](native-metadata-review.json).

## NATIVE-01: what the failed invocation observed

The final native attempt returned exit 1. The retained log identifies exactly
one Gitleaks `generic-api-key` finding in `integration.json`, line 15. The old
field name was `api_staged_commit`. No finding was admitted as a reviewed
nonsecret. Presidio separately reported zero blocking and five advisory
findings; its limitations and other advisories are not dismissed here.

Failed integration input SHA256, 2,421 bytes:

```text
3dd45aa1391e2d3c999f8dc571b7e3df919ab00f10c5bf85fb855888842f6612
```

The reviewer confirmed that the Git index and worktree contained these same
bytes. Failed native log SHA256, 2,238 bytes:

```text
8a6277703f406048afe3913df359cdba53a1c51a83fdf3305bb427976abe050a
```

Both original files are retained in the verification workspace. They are not
replaced by the subsequent fixture outcomes.

## Independent public-source verification

The reviewer made fresh unauthenticated HTTPS requests to the public GitHub
repository, Git commit and PR endpoints. All returned HTTP 200. The repository
is public. At observation, [PR 219][pr] identifies this exact head revision:

```text
2ff5fe08f1410e14f8f259c5283047efb538720d
```

The [immutable public commit][commit] has this tree:

```text
4b285a73f4bb29a31a2e90877dfe396906533fb7
```

Its parent is the current reviewed base. The local native commit
`61fac8e1abe784f30c7d13527ab62ec344f9e8ee` has that same tree, independently
checked with Git. The public branch commit was initially absent from local
objects; its identity was obtained from GitHub, not assumed from a local name.

The flagged value therefore has independently verified public Git provenance.
It is recorded as integration metadata and has no credential use, personal
name, contact detail or person-record content in the matched value. No actual
secret or personal identifier is evidenced by this specific match. That is a
bounded finding, not a declaration that every repository object is free of
sensitive content.

## NATIVE-02: minimum correction and adversarial checks

The proposed correction changes one quoted member name to describe the
published branch revision. It preserves the full existing revision and every
other JSON value. Reversing just the key rename in the parsed proposed JSON
reproduces the original object exactly. A repository reference search found
no executable consumer of the old field.

Rename-only proposed file SHA256, 2,429 bytes:

```text
1de47780febe108fc46003dace0f2149e4297f1555dc240797c8534b9461e891
```

The reviewer created isolated staged Git fixtures and ran the unchanged
central scanner pinned at
`57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf`, with Gitleaks 8.30.1:

- Original metadata: exit 1; the same one line-15 finding was reproduced.
- Rename-only metadata: exit 0; no finding or reviewed-nonsecret admission.
- Renamed metadata plus a newly generated synthetic credential control:
  exit 1; the control remained detected by the same generic rule.

The synthetic control is never an operational credential and stays outside
Git. No rule, scanner version, threshold, scope, exclusion, inline suppression
or finding allowlist changed. The positive control tests continued detection;
it does not authorize the publication of an actual secret.

The strongest alternative was that renaming could conceal a credential or
remove traceability. Independent public object/tree verification establishes
the nonsecret first. The exact value-preserving comparison and still-blocking
control then test the correction. A clean scan alone is not the reason for
acceptance.

## NATIVE-03: required receiving evidence

The isolated renamed fixture is not the complete candidate. This review does
not mark the original native attempt passed, does not claim a new native
commit, and provides no scanner waiver. The integrator must apply the reviewed
rename, preserve the original failure and rerun the actual installed hook on
the full staged candidate. Its exact source/tree and successful log evidence
are required before final native acceptance.

Any unrelated integration change remains outside this narrow correction.
Existing privacy advisories, original-source disclosure conditions and hosted
or publication gates retain their own review and execution requirements.

[pr]: https://github.com/edithatogo/rare-venomics/pull/219
[commit]: https://github.com/edithatogo/rare-venomics/commit/2ff5fe08f1410e14f8f259c5283047efb538720d
