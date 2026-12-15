# OpenSSF CII Passing Readiness and Renovate Issue #18 Triage

Source revision: `bfde13e176695a85700e91f2eff1b77a02d8c4e6` (`bfde13e17669`).
Audit scope: `git_commit_tree`.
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

| Criterion | Status | Files |
| --- | --- | --- |
| `license_osi` | `evidenced_locally` | 5 |
| `security_policy` | `evidenced_locally` | 2 |
| `contributing_guide` | `evidenced_locally` | 3 |
| `automated_test_suite` | `evidenced_locally` | 2 |
| `static_analysis_sast` | `evidenced_locally` | 4 |
| `dependency_pinning` | `evidenced_locally` | 3 |
| `public_version_control` | `evidenced_locally` | 3 |
| `external_cii_badge_registration` | `manual_owner_action_required` | 0 |
| `maintainer_mfa_verification` | `manual_owner_action_required` | 1 |

Evidence paths and SHA-256 digests are in
`cii-best-practices-evidence.json`.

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

Legend: Type (`os`=runner, `py`=Python major, `tool`=minor/patch,
`ci`=action); Action (`safe`=safe minor, `stage`=staged major test,
`hold`=pinned contract).

| Branch (`renovate/*`) | Change | Type | Action |
| --- | --- | --- | --- |
| reviewed-molecular-source-workflow | 0.13.9->0.13.15 | ci | hold |
| backoff-2.x | 1.11.1->2 | py | hold |
| click-8.x | 7.1.2->8 | py | hold |
| diff-cover-12.x | 11.0.5->12 | py | stage |
| major-github-actions | 24.04->26 | os | stage |
| major-reviewed-molecular-source-workflow | 24.04->26 | os | hold |
| major-reviewed-v01-publication-workflow | 24.04->26 | os | hold |
| urllib3-2.x | 2.8.0->2.8.1 | tool | safe |
| github-actions | 4.39.6->4.39.7 | ci | hold |
| docutils-0.x | 0.16->0.23.1 | py | hold |
| idna-3.x | 3.21->3.22 | tool | safe |
| ruamel.yaml-0.x | 0.16.13->0.19.1 | py | hold |
| ruff-0.x | 0.15.13->0.17.7 | tool | safe |
| voluptuous-0.x | 0.11.7->0.16.0 | py | hold |
| rust-1.x | 1.95.0->1.100.1 | tool | hold |
| huggingface-hub-2.x | 2.4.0->2.7.0 | tool | safe |

Full package names, source files, and policy triggers are in
`renovate-triage.json`.

## Deterministic Reproduction

Run against a clean target directory (existing files are refused):

```sh
python3 scripts/cii_renovate_readiness.py \
  --out-dir /tmp/cii-renovate-check \
  --source-revision bfde13e176695a85700e91f2eff1b77a02d8c4e6
```

## Scope and Non-Goals

- Offline audit only; does not claim an active bestpractices.dev badge.
- External badge registration and GitHub account MFA stay explicit
  `manual_owner_action_required` items.
- Does not promote `A04` or `A07` in `conductor/dependencies.json`.
