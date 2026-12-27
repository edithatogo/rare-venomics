# Public input checks for hosted qualification

## What a receipt means

The four manifest checks now emit version 2. The qualification suites keep
their existing version 1 outputs. Historical reports remain unchanged.

| Profile | Manifest command | Eligibility field |
| --- | --- | --- |
| T01 and T07 | `check-intake-manifest` | `admitted_for_hosted_execution` |
| T03 and T04 | `admitted-bundle-check` | `admitted_for_execution` |
| T05, V01 and V02 | `check-manifest` | `admitted_for_hosted_execution` |
| T06 PGx | `admitted-aggregate-check` | `admitted_for_hosted_execution` |

Supply an already reviewed public file and its independently recorded
SHA-256. Read the exact checkout, repository, run, attempt, job conclusion
and artifact digest from the provider. Require a successful job, the
matching package and mode, matching file digest, a true eligibility field
and no violations. A failed job may retain diagnostics. Input checks
neither establish source rights nor perform an analysis.

No input path, disease label, cohort name or control ID belongs in these
receipts. Pair indices refer to zero-based positions in the approved input.
They retain the overlap count and a same-disease comparison. Ontology IDs
take precedence when both are supplied. Otherwise labels are compared
after normalizing case and whitespace. Missing labels fail validation.
A guard identifies a declared method. The downstream comparison still
needs evidence of executed covariance adjustment and biological independence.

Each profile rejects duplicate JSON keys, non-finite numbers, type
confusion and incomplete required rights declarations. An explicitly
scoped source list must cover its tracks. Provenance may be a public
citation or a closed object containing a source reference. For PGx the
minimal aggregate contract stays valid. Any supplied safety block must
satisfy the complete applicable contract. No patient-level input is eligible.

## Reproducing the checks

The [synthetic receipt](synthetic.json) binds all 30 decisions, with six
positive controls and 24 expected holds. The two guarded overlap
controls prove declaration handling only. The receipt also records the
six prior workflow and test digests at their original Git revision.
The [review](review.json) identifies the exact isolated implementation.

```sh
PYTHONPATH=scripts:tools/hf-release python -m unittest \
  scripts/tests/test_qualification_manifest.py \
  scripts/tests/test_t01_t07_qualification_runner.py \
  scripts/tests/test_t03_t04_qualification_runner.py \
  scripts/tests/test_t05_v01_v02_qualification_runner.py \
  scripts/tests/test_t06_pgx_qualification_runner.py \
  scripts/tests/test_t05_multiomics_reconcile.py \
  scripts/tests/test_http_fetcher_lifecycle.py \
  scripts/tests/test_modular_workflows.py
```

All 127 tests passed. Changed-line and branch coverage measured 367
changes with none missed. The synthetic pairing responses exercise two
cohorts, five reference terms and one pathway. They provide no new evidence
about real cohorts.

## Public metadata refresh

Use the existing T05, V01 and V02 workflow on protected main with mode
`public-metadata`, suite `t05` and both manifest inputs empty. Push and
pull-request events run offline checks. The read-only refresh uses four
fixed GEO endpoints, five OLS terms and one human Reactome pathway. The
only outputs are a pairing summary, ontology references, provenance and
a short README. No source bodies or subject-level identifiers are retained.

Check each HTTP result, endpoint and digest against the expected inventory.
The receiver rejects unexpected terminal URLs and inconsistent declared
lengths. A client can follow a redirect before rejecting its response.
Without a declared length, independent source totals are still needed to
assess completeness. A reference term cannot define an inference family.
Keep the [T05 pairing limits](../../../conductor/tracks/t05-multiomics/plan.md)
and the separate protocol, privacy and release gates in force.

## Fixture correction on PR #503

CodeQL check 160976492975 identified a URL substring comparison in the
offline test at `a9f7e1c9fcba5abcc3a9e8cf1287885f163a7e0b`. The
original hosted Strict run 52061803866 passed 44 checks. That result
does not resolve the separate CodeQL finding.

The corrected fixtures dispatch on the exact HTTPS authority and path
for the three fixed services. A new test rejects an unrelated host or
service path. Only the test module changed among the reviewed sources.
Its corrected SHA-256 is
`b2890d9ea2eeb30dbdff5968c2bf2eab324ec3a0e4f7116abac1051a9899ac6f`.
R06 independently checked that digest and confirmed the earlier success
and failure cases still target GEO, OLS4 and Reactome. The original review
and synthetic receipt above retain their first identities. Repeating all
30 decisions and the pairing simulation reproduced the receipt byte for
byte. The updated focused suite passed 128 tests with all 367 measured
changes covered. The replacement candidate needs fresh hosted checks.
