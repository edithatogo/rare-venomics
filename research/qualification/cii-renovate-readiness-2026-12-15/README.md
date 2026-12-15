# OpenSSF CII Passing Readiness and Renovate Issue #18 Triage

Source revision: `cfa0545563ccb7e4b7f879c43976345f5e0e5516` (`cfa0545563cc`).
Observed date: `2026-12-15`.

This bundle records read-only offline repository evidence for Tracks
`A04.fair_research_software` and `A07.operational_maturity` under
`WP-A04-CII-READINESS-01`. No external API state, hosted CI run, or
account MFA control is fabricated or marked passed.

## Artifacts

- [cii-best-practices-evidence.json](cii-best-practices-evidence.json):
  OpenSSF Best Practices (CII) Passing-badge offline evidence matrix.
- [renovate-triage.json](renovate-triage.json):
  deterministic Renovate Issue #18 dependency risk triage.

## OpenSSF CII Passing Evidence Summary

- Total criteria evaluated: 9
- Evidenced locally: 7
- Gaps detected locally: 0
- Manual owner actions required: 2

| Criterion | Status | Evidence Paths |
| --- | --- | --- |
| `license_osi` | `evidenced_locally` | `LICENSE`, `CITATION.cff`, `codemeta.json`, `tools/hf-release/pyproject.toml`, `security-insights.yml` |
| `security_policy` | `evidenced_locally` | `SECURITY.md`, `security-insights.yml` |
| `contributing_guide` | `evidenced_locally` | `CONTRIBUTING.md`, `AGENTS.md`, `security-insights.yml` |
| `automated_test_suite` | `evidenced_locally` | `.github/workflows/ci.yml`, `pyproject.toml` |
| `static_analysis_sast` | `evidenced_locally` | `pyproject.toml`, `.github/workflows/ci.yml`, `.github/workflows/repository-assurance.yml`, `.github/workflows/scorecard.yml` |
| `dependency_pinning` | `evidenced_locally` | `tools/hf-release/pyproject.toml`, `.github/workflows/ci.yml`, `.github/workflows/repository-assurance.yml` |
| `public_version_control` | `evidenced_locally` | `CITATION.cff`, `codemeta.json`, `security-insights.yml` |
| `external_cii_badge_registration` | `manual_owner_action_required` | None (external) |
| `maintainer_mfa_verification` | `manual_owner_action_required` | `security-insights.yml` |

## Renovate Issue #18 Dependency Risk Triage

- Total updates triaged: 16
- Python floors checked: root `py311` /
  `3.11`, hf-release
  `>=3.11`.
- Categories: `major_os_runner=3`,
  `major_python_dep=6`,
  `minor_patch_tool=5`,
  `pinned_ci_action=2`.
- Dispositions: `safe_minor_candidate=4`,
  `staged_major_test_required=2`,
  `held_pinned_contract=10`.

| Branch | Package | Current | Target | Category | Disposition |
| --- | --- | --- | --- | --- | --- |
| `renovate/reviewed-molecular-source-workflow` | `astral-sh/uv` | `0.13.9` | `0.13.15` | `pinned_ci_action` | `held_pinned_contract` |
| `renovate/backoff-2.x` | `backoff` | `1.11.1` | `2` | `major_python_dep` | `held_pinned_contract` |
| `renovate/click-8.x` | `click` | `7.1.2` | `8` | `major_python_dep` | `held_pinned_contract` |
| `renovate/diff-cover-12.x` | `diff-cover` | `11.0.5` | `12` | `major_python_dep` | `staged_major_test_required` |
| `renovate/major-github-actions` | `ubuntu` | `24.04` | `26` | `major_os_runner` | `staged_major_test_required` |
| `renovate/major-reviewed-molecular-source-workflow` | `ubuntu` | `24.04` | `26` | `major_os_runner` | `held_pinned_contract` |
| `renovate/major-reviewed-v01-publication-workflow` | `ubuntu` | `24.04` | `26` | `major_os_runner` | `held_pinned_contract` |
| `renovate/urllib3-2.x` | `urllib3` | `2.8.0` | `2.8.1` | `minor_patch_tool` | `safe_minor_candidate` |
| `renovate/github-actions` | `github/codeql-action` | `4.39.6@819595899d1cfe1cc8699600736abce75d59edb3` | `4.39.7` | `pinned_ci_action` | `held_pinned_contract` |
| `renovate/docutils-0.x` | `docutils` | `0.16` | `0.23.1` | `major_python_dep` | `held_pinned_contract` |
| `renovate/idna-3.x` | `idna` | `3.21` | `3.22` | `minor_patch_tool` | `safe_minor_candidate` |
| `renovate/ruamel.yaml-0.x` | `ruamel.yaml` | `0.16.13` | `0.19.1` | `major_python_dep` | `held_pinned_contract` |
| `renovate/ruff-0.x` | `ruff` | `0.15.13` | `0.17.7` | `minor_patch_tool` | `safe_minor_candidate` |
| `renovate/voluptuous-0.x` | `voluptuous` | `0.11.7` | `0.16.0` | `major_python_dep` | `held_pinned_contract` |
| `renovate/rust-1.x` | `rust` | `1.95.0` | `1.100.1` | `minor_patch_tool` | `held_pinned_contract` |
| `renovate/huggingface-hub-2.x` | `huggingface-hub` | `2.4.0` | `2.7.0` | `minor_patch_tool` | `safe_minor_candidate` |

## Deterministic Reproduction

Run against a clean target directory (existing files are refused):

```sh
python3 scripts/cii_renovate_readiness.py \
  --out-dir /tmp/cii-renovate-check \
  --source-revision cfa0545563ccb7e4b7f879c43976345f5e0e5516
```

## Scope and Non-Goals

- Offline audit only; does not claim an active bestpractices.dev badge.
- External badge registration and GitHub account MFA stay explicit
  `manual_owner_action_required` items.
- Does not promote `A04` or `A07` in `conductor/dependencies.json`.
