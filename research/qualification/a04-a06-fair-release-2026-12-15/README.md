# A04/A06 FAIR Software and Release-Manifest Audit

Work package: `WP-A04-A06-FAIR-RELEASE-01`.
Milestones: `A04.fair_research_software`, `A06.release_assurance`.
Base revision: `2043a51896f6999103bee2c1982a0547680291d9`.
Assessment date: `2026-12-15`.

This qualification bundle records an offline, read-only audit of software
metadata consistency, SPDX license header coverage, and release manifests
under `research/releases/**`. No milestone promotion, cohort admission, or
external DOI fabrication occurs.

## Artifacts

- [receipt.json](receipt.json): deterministic audit receipt with
  `promotes_a04: false`, `promotes_a06: false`, and
  `admits_real_cohorts: false`.
- [review.json](review.json): verification summary, negative-control
  record, and exact file SHA-256 digests.

## Metadata Consistency Summary

- Expected code license: `Apache-2.0` across all five manifests.
- Checked files: `CITATION.cff`, `codemeta.json`,
  `tools/hf-release/pyproject.toml`, `tools/catalogue/Cargo.toml`, and
  `tools/sesame-rs/Cargo.toml` (plus all 3 workspace member crates).
- Repository URL: `https://github.com/edithatogo/rare-venomics`.
- Software title and name: `Rare Venomics`.
- DOI non-fabrication check: passed (`0` DOIs declared prior to archival
  release).
- Rights boundary check: passed (`README.md` separates code license from
  dataset rights and `research/dataset-rights.md` is present).

## SPDX and License File Audit

- Root `LICENSE`: present, Apache License Version 2.0 (`11358` bytes).
- Root `NOTICE`: absent (`exists: false`, reported honestly).
- Root `LICENSES/` directory: absent (`exists: false`, reported honestly).
- `scripts/*.py` SPDX headers: `1` /
  `97` files
  (`1.0309%`).
- `tools/**/*.rs` SPDX headers: `0` /
  `36` files
  (`0.0000%`).
- Full SPDX header compliance is not claimed (`false`).

## Release Manifest Verification

| Metric | Count |
| --- | ---: |
| Manifest files checked | 51 |
| Valid JSON manifests | 51 |
| Invalid manifests | 0 |
| Total manifest entries | 824 |
| Verified local entries (size and SHA-256) | 551 |
| Local integrity mismatches | 0 |
| Missing local references | 0 |
| External or remote entries | 273 |

External or remote entry breakdown:

- Remote source URL or cache entries: 259
- Retained CI artifact entries: 12
- External upstream source entries: 2

## Deterministic Reproduction

```sh
python3 scripts/a04_a06_fair_release_audit.py \
  --repo-root . \
  --source-revision 2043a51896f6999103bee2c1982a0547680291d9 \
  --output /tmp/a04-a06-receipt.json \
  --check
```

## Scope and Non-Goals

- Read-only verification only; does not modify `research/releases/**`.
- Does not modify `conductor/dependencies.json`, `conductor/tracks.md`,
  or `.github/workflows/**`.
- Does not promote `A04.fair_research_software` or
  `A06.release_assurance`.
- Does not verify external Hub or upstream URLs over the network.
