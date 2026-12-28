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

## Verification of the two 51-release inventories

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
release][old] byte for byte. The 51-release metadata passes the repository's
Croissant core checks. Strict BioCroissant still reports seven gaps. The
[earlier offline projection][bio] demonstrated validator behavior with
fixture context. A mixed inventory cannot inherit a single organism, assay
or protocol from a fixture.

## Provider observations on 28 December 2026

The [14 December record][prior] covers 28 of the 273 historical paths.
A recheck on 27 December matched those 28 identities and recorded unknown
aggregate status for each. The new responses differ from the earlier
responses for all 28 identical single-path requests. Keep both dates.

The [transfer receipts](registered-transfers-2026-12-28.json) record 90
metadata requests with 1,418 observations on 28 December. These include
the 28 single-path repeats. The two inventories overlap.

| Inventory | Safe | Queued | Unscanned | Final safe | Final unscanned |
| --- | ---: | ---: | ---: | ---: | ---: |
| Historical 273 | 263 | 2 | 8 | 265 | 8 |
| Registered 1,077 | 1,067 | 2 | 8 | 1,069 | 8 |

For each inventory, the ten outstanding objects were checked individually
and together. Both queued objects in each set subsequently returned safe.
The same eight unscanned objects account for 37,262,508,976 bytes in each
inventory. Their paths, object IDs, lengths and LFS digests match. The
status on each row is the provider's aggregate observation. The checks
downloaded no payloads and grant no collection-wide clearance.

To repeat the metadata check, use the ordered inputs and one-based
positions in `provider_metadata`. Send the listed paths in order as
repeated `paths` fields followed by `expand=true` in a form-encoded POST
to the pinned Hub endpoint. Verify each Git object ID and size, plus
the LFS SHA-256 where present. Record `securityFileStatus.status` and
retain an absent aggregate as unknown. An antivirus result alone cannot
supply that field. Status may change even at the same commit.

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

## How the publisher recovered the registered releases

The [transfer receipts](registered-transfers-2026-12-28.json) track the
same 67 registrations across four runs on protected main. The first
three runs failed overall. The [first attempt after #536][stopped]
was cancelled before any step ran. The [retry][push-536] passed the
[Strict CI gate][strict-536] on the same commit and completed the queue.

| Trigger | Registered releases | Bronze releases | Selected original paths |
| --- | ---: | ---: | ---: |
| [Push after #533][push-533] | 62/67 | 49/54 | 192/255 |
| [Schedule][scheduled-publisher] | 65/67 | 52/54 | 234/255 |
| [Push after #535][push-535] | 66/67 | 53/54 | 243/255 |
| [Push after #536, attempt 2][push-536] | 67/67 | 54/54 | 255/255 |

The [inventory after #535][inventory-535] verified 1,064 of 1,077 distinct
objects. A disconnect stopped MTBLS5430 batch 12 after 13 attempts on
its final file. The other 11 temporary files earned no publication credit.
The retry after #536 published all 12 originals together, verified 59
existing releases and reused seven pinned releases. The
[register][inventory-536] contains 1,079 entries and 1,077 distinct objects
at their recorded revisions. Bronze accounts for 580 entries and 578
distinct objects.

The [archive-only run][archive-536] checked the same 21 reviewed releases
at a [later revision][archive-inventory]. It acquired no new originals
from upstream sources. Hub verification used download hashes for 23
originals and LFS hashes for 232.
All 304 observations matched by release, path, size, digest and verification
method across the two runs. The 255 original paths represent 249 distinct
digests. The other observations cover 28 supporting entries and 21
generated manifests. Coverage of the 18 source inventories, private
custody and scientific eligibility remain open.

### Reproduce the comparison

Match each job and both archive IDs and digests. Compare the publication,
inventory and Bronze reconciliation files in both archives. Reproduce the
reconciliation at the recorded commit, run and attempt. Use the registered
scope for the four runs and the archive scope for the separate dispatch.
Keep the pinned revisions of reused releases.

For each verified selection, change one source, plan, manifest or inventory
identity at a time and remove a remote observation. For each remote object,
change its size, local hash, observed hash, status or path, or supply an
unsupported verification method. For each manifest entry, change the
size, hash and path separately. Restore the original after each check.
The comparisons rejected 10,088 changes across the registered runs and
2,778 in the archive-only run.

### Offline metadata

Use the same exporter command with the 67 manifests from commit
`4a1e87d8bd6e6b68d7d1714ed17f603f511aea0d`. Match the script and
validator to their recorded digests before running the checks.

The exporter rejected the three incomplete inventories without writing
files. On the complete register it checked 1,145 observations including
66 generated manifests. It wrote 67 rows with eight fields. The receipt
records both the SHA-256 of the input file and the digest of its parsed
JSON. The exporter rejected 67 invalid schema versions, 67 contradictory
failure fields, 1,145 missing observations and 1,145 altered hashes.

The exporter also refused the smaller archive inventory as a full
register. Substituting any one of its 21 release rows into the earlier
full inventory failed because the revisions differ. The unchanged full
receipt reproduced the same export.

The repository's Croissant core check passed with version optional.
Strict BioCroissant still reports seven gaps. These concern the version,
organism, assay, protocol reference, rights boundary and two admission
flags. No fixture data filled those gaps. The export stayed offline.

[push-533]: https://github.com/edithatogo/rare-venomics/actions/runs/52233998644
[scheduled-publisher]: https://github.com/edithatogo/rare-venomics/actions/runs/52242115726
[push-535]: https://github.com/edithatogo/rare-venomics/actions/runs/52272413813
[inventory-535]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/be79c85ff37a3b9f49510fff0ff4cdee547ba327
[stopped]: https://github.com/edithatogo/rare-venomics/actions/runs/52283698360/attempts/1
[push-536]: https://github.com/edithatogo/rare-venomics/actions/runs/52283698360/attempts/2
[strict-536]: https://github.com/edithatogo/rare-venomics/actions/runs/52283698242/attempts/2
[inventory-536]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/9f4ad4969ff7fa439ae1d94575aabf010e6ad29e
[archive-536]: https://github.com/edithatogo/rare-venomics/actions/runs/52294017629
[archive-inventory]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/cf3ec8ddaadc8183d82584f8dfda91ad47a08b9c
