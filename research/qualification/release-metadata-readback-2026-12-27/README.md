# A08 release metadata readback

The offline exporter checks the supplied inventory against all registered
releases. A complete status alone used to let a receipt with missing or
changed object evidence through. The [verification record](qualification.json)
binds the two protected runs, historical inputs, projected hashes, control
results and separate provider observations. The [review](review.json)
covers the changed code and tests.

## What the exporter proves

Check the command, schema, immutable revisions and exact release set. Match
each typed input and ordered manifest entry. Require the existing Bronze
validator to match one verified remote observation per expected object and
generated manifest. Keep the legacy reuse exception for the single stage that
predates generated manifests. A release pinned to another revision keeps its
own pin. Reject contradictory failure fields and unsupported hashes, sizes or
verification methods.

The Croissant writer selects eight declared fields. Operator annotations stay
out of the rows. A change to an annotation or array order still changes the
parsed receipt digest in the inventory. An offline check cannot authenticate
a provider response or independently verify the separate provenance files.
It makes no claim about derived outputs, rights or scientific eligibility.

## Verification

Use a verified copy of the named Bronze reconciliation archive for each
recorded run. Check its GitHub workflow, main commit, attempt, conclusion
and archive digest. Compare the inventory and publication hashes to the
reconciliation. Use the registered plan and all 51 manifest files from
the corresponding source. The checked plans and manifests at both source
revisions were byte-identical.

Run the repaired exporter in the locked project environment with a new
output directory for each receipt.

```sh
python scripts/assurance_metadata.py --root . \
  --receipt "$ARCHIVE/inventory.json" --out "$DESTINATION"
```

For each run the 839 registered entries and 50 generated manifests gave
889 observations. These include repeated paths. Of the 51 releases, seven
are pinned for reuse. For every observation, remove the row, restore it,
change the first hex digit of the observed hash and restore it again. For
each release, separately replace schema version 1 with true and add a
contradictory failure type. Require rejection for all 1,880 trials per run.
Reverse both the release and remote arrays and add private test annotations.
The Croissant bytes must still match and the receipt digest must differ.

The older 30- and 34-release records also passed at their original source
revisions. The latter reproduced both files in the [reviewed metadata
release][old] byte for byte. The current metadata passes the repository's
Croissant core checks. Strict BioCroissant still reports seven gaps. The
[earlier offline projection][bio] demonstrated validator behavior with
fixture context. A mixed inventory cannot inherit a single organism, assay
or protocol from a fixture.

## Earlier provider observations

The 28 objects in the [14 December follow-up][prior] matched their
registered identities at the same Hub revision. Three expanded metadata
queries and 28 single-path checks yielded no aggregate scan disposition.
Keep the 26 queued and two safe observations as dated evidence and record
all 28 current observations as unknown. Do not infer a status from the
absence of a field. The other 245 objects were outside this recheck.

No object contents were downloaded for the scan recheck. These checks
produced no new Hub release and changed no cohort, scientific or
publication decision.

[old]: ../../releases/2026-12-11-assurance-metadata/README.md
[bio]: ../a08-biocroissant-2026-12-15/README.md
[prior]: ../assurance-continuity-2026-12-11/hub-scan-followup-2026-12-14.json

## Discovery inventory on 28 December 2026

The [scheduled run](https://github.com/edithatogo/rare-venomics/actions/runs/51063605079)
opened [PR #459](https://github.com/edithatogo/rare-venomics/pull/459).
The report in its three-file archive matched the only file changed on main.
That PR left the register at 41 publish entries and seven pinned reuses.
The [dated receipt](discovery-intake-2026-12-28.json) records the two jobs,
the upload, the PR and the merge tree.

The report from PR #493 listed 44 publish entries.
Five later runs produced identical reports and backup plans. The
[refreshed report](../../registries/discovery-intake-latest.json)
updates the coverage path and digest. It counts 60 publish entries and
seven pinned reuses. The publisher selects all 67 releases. Of these,
57 publish entries and all seven reuses have no analysis stage.
The 18 envenomation sources remain unresolved.
Seventeen are pending and one is on a rights hold.

Run the following command from the repository root.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/medallion_live_checks.py discovery-report
```

Compare the output with the report at the revision under review. The
scheduled intake job can propose an updated report when registrations
change. Pushes to main and the six-hour schedule trigger publication.
The publisher requires successful Strict CI and checks the current main
revision before transfer. Count a transfer only after checking the separate
publication and inventory receipts against the immutable Hub objects.

## What the automatic publisher retained through PR #535

The [transfer receipts](registered-transfers-2026-12-28.json) cover three
attempts against the same 67 registrations. Each publisher ran on protected
main after Strict CI passed. All three runs failed overall. The next run
recognised previously verified releases and retried outstanding work.

| Trigger | Registered releases | Bronze releases | Selected original paths |
| --- | ---: | ---: | ---: |
| [Push after #533][push-533] | 62/67 | 49/54 | 192/255 |
| [Schedule][scheduled-publisher] | 65/67 | 52/54 | 234/255 |
| [Push after #535][push-535] | 66/67 | 53/54 | 243/255 |

The last [inventory][inventory-535] verified 1,064 of 1,077 distinct objects.
Batch 12 of MTBLS5430 stopped on a provider disconnect after 13 attempts
on the last file. The temporary checks of the other 11 files in that batch
add no published paths. The 255 original paths identify 249 distinct
SHA-256 digests. They cover a subset of the 18 source inventories.
Even all 255 paths would leave broader coverage, private custody and
scientific eligibility to separate reviews.

To check each event, use its run ID, attempt and job ID. Match both GitHub
archive IDs and SHA-256 digests. Compare the publication, inventory and
Bronze reconciliation files in both archives. Reproduce the reconciliation
at the recorded source revision. Match the manifest entries and generated
manifests for each verified selection to their remote observations.
Keep the pinned revisions of reused releases.

For each verified selection, change one source, plan, manifest or inventory
identity at a time and remove a remote observation. For each remote object,
change its size, local hash, observed hash, status or path, or supply an
unsupported verification method. For each manifest entry, change the
size, hash and path separately. Restore the original after each check.
All 7,310 altered cases failed the comparison. The offline metadata
exporter also rejected all three incomplete inventories without emitting files.

[push-533]: https://github.com/edithatogo/rare-venomics/actions/runs/52233998644
[scheduled-publisher]: https://github.com/edithatogo/rare-venomics/actions/runs/52242115726
[push-535]: https://github.com/edithatogo/rare-venomics/actions/runs/52272413813
[inventory-535]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/be79c85ff37a3b9f49510fff0ff4cdee547ba327
