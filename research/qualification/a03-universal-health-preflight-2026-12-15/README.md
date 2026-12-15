# A03 Universal Health Offline Preflight Qualification

Work package: `WP-A03-UNIVERSAL-HEALTH-PREFLIGHT-01` (`A03.universal_health`).
Source revision: `9c37b75adde32431664aa82a349d778319daf04e` (`9c37b75a`).
Audit date: `2026-12-15`.
Promotion state: `promotes_a03: false`, `promotes_milestones: false`.

## Artifacts

- [receipt.json](receipt.json): full repository preflight audit.
- [review.json](review.json): SHA-256 bound deterministic review.

## Audit Summary

| Metric | Value |
| --- | ---: |
| Tracked entries inspected | 2594 |
| Mutable text files scanned | 2342 |
| JSON files scanned | 1228 |
| Mutable Markdown files scanned | 402 |
| Workflow YAML files scanned | 36 |
| Skipped immutable releases | 247 |
| Skipped immutable Markdown | 58 |
| Skipped .gitattributes -text | 3 |
| Skipped binary or gzip | 1 |
| Skipped symlinks or gitlinks | 1 |
| Recorded findings | 34 |

## Findings by Code

| Finding Code | Count |
| --- | ---: |
| `crlf_line_ending` | 11 |
| `invalid_utf8` | 1 |
| `json_syntax_error` | 2 |
| `missing_eof_newline` | 20 |

## Recorded Findings

Real mutable findings observed on `main` are preserved verbatim in
[receipt.json](receipt.json) and [review.json](review.json):

- `crlf_line_ending` (1 file(s)):
  `research/analyses/venomics-clinical-completion-2026-12-13/`
- `crlf_line_ending` (1 file(s)):
  `input_log2.csv` (see `receipt.json`)
- `crlf_line_ending` (4 file(s)):
  `research/qualification/venomics-curation-2026-12-11/t06/source-projections/`
- `crlf_line_ending` (1 file(s)):
  `research/qualification/venomics-curation-2026-12-11/v01/`
- `crlf_line_ending` (4 file(s)):
  `research/qualification/venomics-curation-2026-12-11/v02/`
- `invalid_utf8` (1 file(s)):
  `research/qualification/venomics-curation-2026-12-11/v01/`
- `json_syntax_error` (2 file(s)):
  `research/qualification/t02-regional-pathway-inference-2026-12-14/`
- `missing_eof_newline`:
  `conductor/work-packages/WP-T02-REGIONAL-PATHWAY-01.json:59`
- `missing_eof_newline` (1 file(s)):
  `research/analyses/irukandji-clinical-information-2026-12-13/`
- `missing_eof_newline` (1 file(s)):
  `metadata.json` (see `receipt.json`)
- `missing_eof_newline` (1 file(s)):
  `coverage.json` (see `receipt.json`)
- `missing_eof_newline` (10 file(s)):
  `research/qualification/t02-regional-covariance-2026-12-13/snapshots/`
- `missing_eof_newline` (4 file(s)):
  `research/qualification/t06-clinpgx-portfolio-2026-12-13/snapshots/`
- `missing_eof_newline`:
  `research/qualification/v01-agent-review-2026-12-13/patch-coverage.json:1`
- `missing_eof_newline` (1 file(s)):
  `research/qualification/venom-source-contracts-2026-12-13/`

## Repository Config Exemptions

Exemptions are loaded directly from repository config files:

- `research/releases/**`: immutable release subtree.
- `.github/health-immutable-markdown.json`: SHA-256-verified
  immutable Markdown files.
- `.gitattributes` `-text` rules: binary patterns and frozen
  provider artifacts.

Applied `.gitattributes` `-text` file exemptions:

- `original-accompanying-metadata.txt` (see `receipt.json`)
- `research/qualification/v01-issue30-2026-12-12/original-conversion-readme.txt`
- `GSE334138-raw-images.pdf` (see `receipt.json`)

## Reproduction

```sh
python3 scripts/a03_universal_health_preflight.py audit-repo \
  --repo-root . \
  --out-dir research/qualification/a03-universal-health-preflight-2026-12-15 \
  --overwrite
```

## Scope and Non-Goals

- Offline deterministic preflight; modifies no existing files on `main`.
- Does not promote `A03.universal_health` or any milestone.
- Hosted CI and `repository-assurance.yml` gates remain separate.
