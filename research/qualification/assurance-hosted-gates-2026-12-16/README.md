# Hosted Deterministic Assurance Gates and REUSE 3.3 Mapping

Assessment date: `2026-12-16`.
Base revision: `d37d0b7833d8c04c1845bbcf178d19f9666ca5dd`.
Scope: Hosted GitHub Actions execution of deterministic assurance gates
(`A01`-`A08`) and machine-readable REUSE 3.3 / SPDX per-file rights mapping
(`A04`/`A06`).

This bundle records offline deterministic qualification artifacts only. It
does not promote any assurance or empirical milestone (`promotes_a04_a06:
false`), does not alter `software-release-manifest.json`, and does not admit
real scientific cohorts.

## Deliverables

- [LICENSES/Apache-2.0.txt][apache-copy]: byte-identical copy of the root
  [LICENSE][root-license] text.
- [REUSE.toml][reuse-toml]: REUSE Specification v3.3 (`version = 1`) per-file
  rights mapping separating `Apache-2.0` project software from external and
  source-specific data rights.
- [scripts/a04_reuse_spdx_audit.py][reuse-audit]: pure-stdlib REUSE 3.3 /
  SPDX auditor and synthetic control harness.
- [scripts/tests/test_a04_reuse_spdx_audit.py][reuse-tests]: unit test suite
  covering positive and negative rights-mapping controls.
- [.github/workflows/assurance-deterministic-gates.yml][hosted-wf]: pinned
  hosted workflow running `A01`-`A08`, work-package receiving, and curated
  release tree checks with 14-day receipt retention.

## Code Versus Data Rights Separation

`REUSE.toml` aligns with [source-archive-rights.md][source-rights] and
[software-release-manifest.json][release-manifest]:

- Project software, scripts, tests, tools, workflows, and Conductor governance
  documents map to `Apache-2.0` (`Rare Venomics contributors`).
- `research/registries/hgnc-gene-references.json` maps to `CC0-1.0` with
  retained HGNC attribution (`RRID:SCR_002827`).
- `research/registries/initial-disease-crosswalk.tsv` maps to `CC-BY-4.0` for
  MONDO-derived fields with HPO aggregate count notices preserved.
- `research/releases/**` and `research/qualification/**` map to
  `LicenseRef-SourceSpecific` so per-release and third-party notices are never
  conflated with `Apache-2.0` software rights.

## Hosted Workflow Security and Gates

The hosted workflow runs on `ubuntu-24.04` with `timeout-minutes: 20`,
`permissions: { contents: read }`, top-level `concurrency`, and commit-pinned
actions (`step-security/harden-runner`, `actions/checkout` with
`persist-credentials: false` and `submodules: false`, `astral-sh/setup-uv`
with `enable-cache: false`, and `actions/upload-artifact` with
`retention-days: 14`).

Executed checks:

- `scripts/work_package_receiving_audit.py --check`
- `scripts/a01_registry_policy_audit.py audit-repo`
- `scripts/a02_supply_chain_audit.py`
- `scripts/a03_universal_health_preflight.py audit-repo` plus assertion that
  `unpinned_finding_count == 0` and zero workflow findings exist
- `scripts/a04_a06_fair_release_audit.py --check`
- `scripts/a04_reuse_spdx_audit.py audit-repo --check` and `verify-controls`
- `scripts/a05_statistical_mutation_audit.py verify-controls`
- `scripts/a07_ops_telemetry_audit.py`
- `scripts/a08_biocroissant_validator.py`
- `scripts/software_release.py check-tree`

## Deterministic Reproduction

```sh
python3 scripts/a04_reuse_spdx_audit.py audit-repo \
  --repo-root . \
  --output /tmp/a04_reuse.json \
  --check
python3 scripts/a04_reuse_spdx_audit.py verify-controls
```

## Coordination Note on Existing Snapshot Tests

Lane 3 exclusively owns the six files listed above and does not edit existing
test files. Two pre-existing repository-root snapshot assertions outside Lane
3 (`scripts/tests/test_a02_supply_chain_audit.py` expecting `36` workflows
and `scripts/tests/test_a04_a06_fair_release_audit.py` expecting `LICENSES/`
absent) reflect the pre-Lane-3 tree and should be updated during coordinated
integration.

[apache-copy]: ../../../LICENSES/Apache-2.0.txt
[root-license]: ../../../LICENSE
[reuse-toml]: ../../../REUSE.toml
[reuse-audit]: ../../../scripts/a04_reuse_spdx_audit.py
[reuse-tests]: ../../../scripts/tests/test_a04_reuse_spdx_audit.py
[hosted-wf]: ../../../.github/workflows/assurance-deterministic-gates.yml
[source-rights]: ../assurance-followthrough-2026-12-16/source-archive-rights.md
[release-manifest]: ../../../software-release-manifest.json
