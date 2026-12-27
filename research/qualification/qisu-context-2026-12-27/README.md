# Queensland aggregate injury source review

[Issue 461](https://github.com/edithatogo/rare-venomics/issues/461)
identifies one small candidate for the existing T09 public intake.
`QISU-INJURY-1999-2013` remains one of the 40
[catalogue records](../../../conductor/tracks/t08-graphrag-factorial/public-source-census-2026-12-23.json).
It contributes nothing to the separate fixed 18-source archive count.

## Scope of the earlier evidence

The [receipt](qualification.json) preserves two independently verified
runs of the four linked public-context jobs. In each run, all eight files
matched the chain from normalization through the source summary,
aggregate replay and synthesis manifest. Runs
[51345559527](https://github.com/edithatogo/rare-venomics/actions/runs/51345559527)
and [51430523869](https://github.com/edithatogo/rare-venomics/actions/runs/51430523869)
had different trees. Only the second matched the PR #460 merge tree.
Both had identical population and SEIFA Parquet files, 340 rows apiece.
They were never joined to each other or to individual records. The
evidence does not qualify Queensland data.

## How to check the new source

Use the existing [V01 public-source workflow](../../../.github/workflows/v01-public-source.yml)
on protected main, with `source=qisu`. The default remains the separate
PubMed replay. The Queensland option accepts no URLs or credentials.
Only the protected manual job checks the fixed public metadata and
eligible workbook bytes. Review [the exact code](../../../scripts/qisu_public_source.py)
and [the two reviewers' findings](review.json) before interpreting it.

The two CKAN observations identify one version 1.0 resource. The
[portal listing][listing] records Queensland Health and Creative Commons
Attribution 3.0. The review requires the package and resource declarations
to agree with that public workbook. Inconsistent declared terms halt
workbook requests. Even a match leaves embedded notices, attribution and
redistribution eligibility subject to review.

Issue 461 describes a historical archive of 13,167 bytes on 8 March
2022. The listed identifier has no established algorithm. The
[ordinary provider object][original] and [historical portal cache][cache]
have separate outcomes. Absence of a current cache declaration leaves
only the historical reference. A conflicting declaration prevents cache
retrieval. Never replace a missing original with a cache. Matching length
alone cannot establish the edition.

Verify the successful protected run, source SHA, workflow, run attempt
and uploaded archive digest before reading `qisu-review.json`. Check
each request and its status. Byte equality is recorded independently
of parsing. Inspecting a refused or unreadable source can complete the
review job with a hold. No failed job can supply accepted evidence.

## What can leave the runner

The job retains a bounded JSON receipt only. The inventory gives each
member an ordinal, byte length and SHA-256. Sheets refer to member
ordinals. Cells retain coordinates and controlled type or label classes.
No workbook, cell values, free text, formulas or personal identifiers are
uploaded. Formulas are never evaluated. A stored cell is distinct from a
missing address. Possible suppression tokens are unresolved. A small
set of lexical markers cannot prove units, license coverage, absence of
notices or completeness of age strata.

This is a structure check, with publication and scientific admission off.
Confirm the participating emergency departments, January 1999 through
December 2013 period, nature-of-injury rows, seven age groups and all-ages
margins against the reviewed source before any typed projection. Resolve
definitions, suppression, units, duplicate presentations and source rights
independently. Do not infer statewide coverage, unique patients, incidence
or a compatible 2021 Census denominator.

Run the offline controls without provider access.

```sh
PYTHONPATH=scripts:scripts/tests:tools/hf-release python -m unittest \
  scripts/tests/test_qisu_public_source.py \
  scripts/tests/test_acquisition_batch.py \
  scripts/tests/test_lysosomal_workbook_structure.py \
  scripts/tests/test_lysosomal_workbook_design.py \
  scripts/tests/test_a02_supply_chain_audit.py
```

[listing]: https://www.data.qld.gov.au/dataset/injury-presentations-from-queensland-injury-surveillance-unit/resource/0bb0a37b-dd5f-4a00-9c74-c40946b27953
[original]: https://www.health.qld.gov.au/__data/assets/excel_doc/0027/437832/injury-presentations-report-99to13.xlsx
[cache]: https://www.data.qld.gov.au/dataset/cff87ca5-be36-4284-b4ae-bb08176d61e3/resource/0bb0a37b-dd5f-4a00-9c74-c40946b27953/archive/injury-presentations-report-99to13.xlsx
