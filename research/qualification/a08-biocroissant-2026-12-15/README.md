# A08 BioCroissant Metadata Validator Qualification

Work package: `WP-A08-BIOCROISSANT-01`.
Milestone: `A08.hub_assurance` (not promoted).
Base main commit: `2043a51896f6999103bee2c1982a0547680291d9`.
Recorded date: `2026-12-15`.

This bundle records offline qualification for the MLCommons Croissant 1.0
and BioCroissant metadata validator and biological-rights projection
checker. Validation runs offline with zero network calls and preserves
`admits_real_cohorts: false` and `promotes_a08: false`.

## Qualification Artifacts

- [receipt.json](receipt.json): deterministic qualification receipt with
  input SHA-256 bindings and negative-control outcomes.
- [review.json](review.json): qualification review binding code digests,
  branch coverage, strict typing, and explicit scope limits.

## Summary of Offline Checks

| Check | Mode | Result | Details |
| --- | --- | --- | --- |
| Repo release Croissant | core | passed | 34 rows, 8 fields |
| Repo release Croissant | strict | fail-closed | 7 expected gaps |
| BioCroissant projection | strict | passed | 3 dist, 2 recordSets |
| Synthetic BioCroissant | strict | passed | 3 dist, 1 recordSet |
| Negative fault suite | strict | passed | 9 of 9 rejected |

## Biological and Rights Boundaries

- Repository code is licensed under Apache-2.0, while external datasets
  retain source-specific redistribution rights.
- Any payload that applies Apache-2.0 as a blanket dataset license or
  sets `codeAndDataRightsSeparated` to false fails closed.
- BioCroissant biological fields require an `organism` object with a
  valid `NCBITaxon` identifier, an `assayType`, and a `protocolReference`.
- Setting `admits_real_cohorts` or `promotes_a08` to true fails closed.

## Deterministic Reproduction

Run the offline validator against a clean output file:

```sh
python3 scripts/a08_biocroissant_validator.py \
  --repo-root . \
  --source-sha 2043a51896f6999103bee2c1982a0547680291d9 \
  --output /tmp/a08-biocroissant-receipt.json
```

Run the unit test suite with warnings promoted to errors:

```sh
PYTHONWARNINGS=error python3 -m unittest \
  scripts/tests/test_a08_biocroissant_validator.py
```

## Scope and Non-Goals

- Does not modify `conductor/dependencies.json` or `conductor/tracks.md`.
- Does not publish artifacts to Hugging Face or claim upstream
  BioCroissant certification.
- Does not admit real patient cohorts or clinical observations.
