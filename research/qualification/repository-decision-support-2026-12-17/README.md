# Repository decision support: bounded qualification

Date: 17 December 2026 (Australia/Brisbane).
Package: `WP-ASSURANCE-01`; existing A05/A07 scope.
Baseline: `a615dee9ec0462b770a2552c9fd1f093f53414d6`.

The [operating contract][contract] defines the five recommended capabilities
and the separate observation, model-evaluation and label-application stages.
This candidate implements the deterministic observation stage. It does not
report a model trial, classification accuracy or scientific acceptance.

## Implemented boundary

The stdlib observer projects public issue/PR metadata and exact-revision main
push runs into controlled identifiers and proposed labels. It uses the existing
pinned Conductor engine for validation and prerequisite readiness. The canonical
DAG, scientific states and package lifecycle remain owned by Conductor.

The existing A07 workflow supplies bounded GET snapshots and publishes only
controlled reports. Standard `ubuntu-24.04` execution, read permissions,
immutable action pins, a ten-minute job timeout and fourteen-day artifact
retention apply. Offline PR tests are separate from trusted main observation.

Issue samples are ordered by most recent update and limited to 100 entries.
Run samples are limited to 100 and filtered to the exact main/push revision.
Incomplete collections, unknown states and unverified provider freshness stay
explicit. No raw title, body, comment, arbitrary label or workflow log is
published by the observer. Existing control labels are outside its allowlist.

## Baseline and verification

The mandatory full verifier ran before edits on the exact baseline above.
It failed: the fresh clone initially lacked native Rust/scanner tooling, the
pinned context cache and its installed privacy hook. The limma checkout also
encountered the executor's certificate configuration. These failures are
retained; they are not reclassified as passing code gates.

The context engine was installed at its existing lock. The pinned native tools
and isolated central privacy environment were then installed, and the native
hook was installed through `scripts/hooks.py install`. The certificate route
uses the executor's existing trust bundle; verification is not disabled.

Qualification includes strict input boundaries, metadata versus prose identity,
track identifier boundaries, stale/foreign CI exclusion, contradictory CI state,
pagination limits, output disclosure controls and unchanged canonical state.
The [candidate evidence][evidence] records actual commands, outcomes, independent
review findings and implementation hashes. It does not substitute for the
current PR's hosted checks or receiving-main execution.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

For the hosted candidate, the existing Strict workflow must replay the actual
installed hook on the exact current-base merge tree. The PR and Actions records
own that evidence. After merge, verify changed blobs and actual receiving runs;
do not infer receiving from a local result or the baseline's green main CI.

## Remaining acceptance

Real-case semantic comparison and additive label application remain planned.
They require the staged criteria in the operating contract, including grouped
evaluation, an explicit rules comparison, bounded USD 0 CPU execution and
separately tested label-writing behaviour. A report cannot activate a writer.

This bounded delivery leaves `WP-ASSURANCE-01` active and preserves A07's broader
operational-history requirements. No scientific milestone or dependency edge
changes, and no automatic issue-closure contract is added.

[contract]: ../../repository-decision-support.md
[evidence]: candidate.json
