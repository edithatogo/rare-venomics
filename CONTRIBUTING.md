# Contributing to Rare Venomics

Read the [README](README.md), [agent instructions](AGENTS.md), selected
[Conductor track](conductor/tracks.md) and [current policy][policy]. Check open
issues, pull requests and [path ownership][packages] before implementation.
The [shared contribution guide][shared] applies with these repository-specific
commands and boundaries.
Follow the adopted [code of conduct](CODE_OF_CONDUCT.md) in project spaces.

## Prepare a change

Group compatible code, tests and documentation into a coherent work package
with one receiving boundary and integrator. Record the objective, existing
milestones, writer paths, exclusions and acceptance evidence. Keep review
repairs in that candidate. Use isolated worktrees or disjoint paths when several
contributors work concurrently. Preserve other contributors' changes and
historical evidence.

Before a substantial change, explain its problem and proposed acceptance in the
relevant issue. Small corrections can use a focused PR. Submit ordinary bugs
and usage questions through [issues][issues]; include the exact revision,
expected behaviour, actual behaviour and a minimal invented example. Follow
[SECURITY.md](SECURITY.md) for suspected vulnerabilities.

## Set up and verify

Follow the complete [CI and native-hook contract][ci] for pinned tools,
isolated privacy tooling and hook installation. From a complete checkout:

```sh
uv sync --project tools/hf-release --frozen --python 3.15.2
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/bootstrap.py
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

Run the baseline before code changes and verify the complete candidate
afterward. Install and use the native commit hook as documented; API staging
requires an actual hosted installed-hook replay on the current-base merge
tree. A missing tool, failure, stale receipt or skipped check is not a pass.
Keep meaningful regression tests, full numerical families and existing
coverage thresholds. New major functionality must include automated tests that
exercise that functionality. Changes to existing behaviour must retain or add
meaningful regression coverage. Use exact locks and retain command outcomes in
the PR.

Protected integration needs current required checks, independent candidate
review and receiving-main verification. This is a sole-maintainer project;
no second human approver or CODEOWNERS approval is introduced by this guide.

## Data and research boundaries

Use invented or appropriately licensed fixtures. Never commit credentials,
participant records, identifying clinical narratives or restricted payloads.
Source-specific licences and institutional conditions remain distinct from the
Apache-2.0 code licence. Preserve frozen protocols, failed attempts, null
results and independent reference contracts. Engineering checks cannot admit a
scientific analysis or establish clinical validity.

Publication uses the existing reviewed manifests and trusted publisher. A code
contribution does not create authority for new data release, paid execution,
experimental perturbation, journal submission or third-party communication.

[policy]: conductor/policy/current.md
[packages]: conductor/work-packages.json
[ci]: research/ci-plan.md
[shared]: https://github.com/edithatogo/.github/blob/main/CONTRIBUTING.md
[issues]: https://github.com/edithatogo/rare-venomics/issues
