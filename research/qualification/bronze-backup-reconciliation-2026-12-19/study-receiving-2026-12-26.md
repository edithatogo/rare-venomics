# Bronze source review on 26 December 2026

[Issue 398](https://github.com/edithatogo/rare-venomics/issues/398) remains open.
The [source register](administrative-review-2026-12-26.json) accounts for 18
records against the [last verified release](registered-transfer-2026-12-25.md).
The seven partially archived sources have eight verified supplements. Ten
sources lack verified originals in the registered batch. A further source
remains on a rights hold. No complete source total follows from these counts.

## What the provider records establish

- The [two clinical publications](clinical-publication-review-2026-12-26.json)
  have one registered supplement each. Neither administrative review
  establishes the absence of separate data. The availability statement for
  PMC8473211 says “Not applicable”. Keep the whole-source totals unknown.
- All seven PRIDE project responses match the requested accession and declare
  CC0. Preserve the earlier [file listings](provider-listings-2026-12-25.json).
  The new project declarations supply context for their missing licence labels.
  They do not resolve file completeness or disclosure. The SEARCH hold,
  taxonomy discrepancy and separate human-data restrictions remain in force.
- MassIVE reports 19 and eight files on the two matched public records. The
  iProX lookup with the PXD identifier confirms the earlier count of 33 and
  its alias. The other iProX article confirms its project identifier only.
  A null provider accession, HTTP 401 or empty secondary search cannot establish
  that an inventory is empty.
- The [MetaboLights inventory](metabolights-current-2026-12-26.json) covers
  revision 2 of two public mouse studies. Both provider checksum catalogues
  and directory listings agree on 70 and 178 current paths. Exact lengths
  come from HTTP HEAD. The [independent review](metabolights-review-2026-12-26.json)
  accounts for the other 54 entries as administrative and historical. Paths
  with identical hashes still count separately. Both studies predate the CC0
  cutoff and cite the EMBL-EBI terms.
- [Four publisher records](mouse-supplement-review-2026-12-26.json) match the PMC
  declarations for the pharmacology study. Each version has CC BY 4.0 terms.
  Two secondary size declarations disagree. Keep that discrepancy visible and
  compare received bytes with the publisher and PMC declarations.

## Read-only checks on the current main branch

Use the existing manual workflows. Each check needs a trusted checkout. Only
the bounded receipt leaves the inspection step. No check here authorizes
publication or changes a scientific selection.

- Workflow and manual selection: Reusable Discovery Intake with
  `verify_public_study_files`
  - Required comparison: Four article files and 248 study files, each against
    its exact size and provider digest
  - Hold on failure: Preserve each failed entry. No count or digest
    substitution.

- Workflow and manual selection: T06 pharmacogenomic reference qualification
  with `inspect_cpic_export`
  - Required comparison: Response identity, two pinned byte hashes, 24 COPY
    sections and aggregate indicators
  - Hold on failure: No SQL execution, data values, replacement of prior
    selections or export upload.

- Workflow and manual selection: Publish to Hugging Face with
  `hosted-reference-check`
  - Required comparison: One later public
    [producer](https://github.com/edithatogo/rare-venomics/actions/runs/50624402656),
    two pinned members, resource inventory and notices
  - Hold on failure: Preserve the original archive identity and the two
    separate rights holds.

The study check uses 17 fixed groups, at most two in parallel. Each group
totals at most 4,000,000,000 bytes. Each object needs its own space and a
2,000,000,000-byte reserve. The job removes every temporary object before
starting the next one. Reconcile every locator hash against its exact batch,
run, attempt and checkout. A matching digest confirms byte identity. Marker
counts cannot grant disclosure permission. A successful run with opaque
containers still requires an applicable rights and disclosure decision.

The [CPIC evidence](cpic-rights-2026-12-26.json) distinguishes public curated
content from the full database distribution. The dated workbooks remain
verified. The SQL export remains excluded. The historical reference carrier
expired. Its [resource review](reference-provider-review-2026-12-26.json) and
[site history](reference-historical-site-review-2026-12-26.json) explain the
case change and the missing permission for the exact editions. A later ZIP
can confirm selected bytes. It cannot prove possession of the original ZIP.
