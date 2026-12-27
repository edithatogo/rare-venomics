# Bronze receiving on 25 December 2026

## What the last completed transfer proves

The [trusted main run](https://github.com/edithatogo/rare-venomics/actions/runs/51777934994)
verified all 49 registered input releases at their applicable immutable revisions.
Of 807 distinct objects across all input paths, 326 were under `bronze/`
(51,250,419,706 bytes). The [receiving record](bronze-receiving-2026-12-25.json)
retains the artifact digest and the [inventory revision](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/caeb045b86046164aea8dbaea16d6afbc7509180).
Reused inputs retain their own earlier revisions. Do not add the Bronze count
to the plan total.

The two prior reference releases each covered 15 of 16 diplotype workbooks.
The [provider receipt](cpic-storage-2026-12-25.json) qualifies the two dated
copies of record 1405723. The [new manifest](../../releases/2026-12-25-cpic-storage/manifest.json)
adds both files and an attribution notice without changing the earlier
scientific selections. Count the new files only after immutable readback.
The storage count covers this document type only.

## Check the separate database export

The CPIC source workflow has an optional `inspect_cpic_export` input on
manual runs from trusted `main`. The usual reference jobs also run. The
new step checks the excluded v1.61.0 URL against the pinned history
manifest. It bounds the transfer and decompression and checks a single
gzip stream, its checksum and aggregate dump markers. The job executes
no SQL and removes the temporary bytes.

The `cpic-export` receipt retains sizes, observed hashes and counts for
14 days. No independent provider hash is established. The workbook terms
do not clear this whole distribution. Neither the counts nor an absence
of contact markers establishes safe disclosure. The database remains
excluded pending separate rights, identity and content review.

## How to verify the next transfer

Use **Publish reviewed medallion release** on trusted `main` after successful
Strict CI for that commit. Choose one of the following targets.

- Target: `hosted-pipeline`
  - What the job checks: All registered inputs, including the two new
    reference files. Every release must have its own exact disposition. The
    ordinary workflow continues to run its existing downstream steps.

- Target: `hosted-archive`
  - What the job checks: Only the four approved preservation manifests
    covering eight original supplements. The publisher and inventory receive
    the same release IDs. No analysis or additional publication runs.

The manual archive target derives its selection from the checked-out
[coverage record](../envenomation-archive-2026-12-18/coverage-2026-12-25.json).
Each manifest is pinned, has no consumer and has at most 4 GB of originals.
The shared publisher reserves another 2 GB, writes serially, skips verified
matches and discards verified source cache. An empty selection is an error.

Download the job's `bronze-reconciliation` artifact. Keep the two input receipts
and the reconciliation file together. Match the workflow run, attempt,
Git revision and plan digest before interpreting the counts.

* `verification_scope` distinguishes a full plan from the four-release batch.
  `bronze.transfer_complete` requires successful publication and readback
  across the requested scope. A held transfer cannot count as complete.
* `coverage.fixed_sources` keeps intended file failures separate from the
  inventory state. A pending source with one failed intended transfer is
  `transfer_failed`. A pending source with all selected files verified
  remains `partially_archived`.
* `coverage.cpic_storage` reports both dates separately on full runs.
  `coverage.cpic` continues to describe the original 15-file selections.
* `coverage.outstanding` lists overlapping groups on full runs. Never sum
  them. The separate whole-source gate remains open until every required
  file, approval and private readback is accounted for. A successful job
  cannot grant scientific admission.

To check whole-source completeness separately, run this from the exact clean
source checkout with the immutable inventory from either target. An exit code
of 1 with a JSON report preserves the incomplete result. A validation error
also fails the command.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  tools/hf-release/envenomation_archive.py \
  --source-revision "$(git rev-parse HEAD)" \
  --inventory "$RECEIPTS/inventory.json"
```

## Remaining evidence

The [provider listings](provider-listings-2026-12-25.json) record seven primary
listings (241 file declarations), one run catalogue (25 runs and 50 file
declarations) and one historical announcement (33 declarations). These scopes
can overlap. They supply neither a full source denominator nor a licence.
The 18 fixed sources have eight archived supplements across seven records,
ten records still awaiting an inventory and one rights hold. All 18 full
file totals remain unknown. See [issue 398](https://github.com/edithatogo/rare-venomics/issues/398).

The [article listing review](article-listings-2026-12-25.json) covers every
fixed record. Twelve linked articles have 47 non-image media entries in PMC.
All eight earlier supplements match their registered source paths and sizes.
Six also have matching MD5 declarations in their manifests. The 39 other
entries include documents and spreadsheets. They have no transfer credit.
Of the 12 article listings, eight have the same declared sizes in BioStudies,
three returned HTTP 404 there and one disagrees on size. For the latter
(`MTBLS9306`), PMC lists 9,755,582 bytes and BioStudies lists 855,213 bytes.
Both lists contain four entries. Resolve the version and byte identities
before considering them for publication. The other six fixed records have
no matched PMC article in this review. A missing article link does not prove
that a provider lacks a deposit.

The [separate reference review](reference-members-review.json) still requires
source-specific permission for both named members. The original GitHub artifact
expired on 23 December. The prior private receipt documents preservation.
A fresh readback must match the original archive and both member hashes.
Keep private bytes and private locations out of public jobs and reports.

The [offline planning replay](catalogue-storage-receiving.json) records the
unchanged study definitions and 20 original file identities. The planning
profile accepts the historical control set or one complete, reviewed
amendment. It rejects mixed editions.

## Independent catalogue checks

The [publisher cross-check][pub-index] covered all 16 documented article
DOIs. Two records have no DOI in the source catalogue. Figshare returned
45 records for five articles. After excluding 18 figures, the remaining
27 records each listed one file.

- Comparison with PubMed Central: Same extension, size and declared MD5
  - Files: 22
  - Scope: Includes two previously qualified workbooks

- Comparison with PubMed Central: No matching declaration in the same article
  - Files: 3
  - Scope: Three additional XLS listings

- Comparison with PubMed Central: No comparable article listing
  - Files: 2
  - Scope: Both carry CC BY-NC 4.0 labels

For MTBLS9306, all four Figshare declarations agree with PubMed Central.
The BioStudies size discrepancy remains unresolved. Do not add these
overlapping counts to the transfer total. The 25 comparable files have
CC BY 4.0 labels. All new candidates still require content, disclosure,
identity and attribution checks.

The [ExperimentHub catalogue review][eh-index] matched both provider names
and source dates. The catalogue uses lowercase `mask` for EH7319. The
historical receipt uses `Mask`. Keep both spellings with their evidence.
Neither entry provides a source-specific redistribution grant.

[pub-index]: publisher-listing-overlap-2026-12-25.json
[eh-index]: reference-catalogue-review-2026-12-25.json
