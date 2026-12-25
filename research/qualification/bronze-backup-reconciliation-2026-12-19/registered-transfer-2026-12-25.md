# Bronze readback on 2026-12-25

[The publisher][full] verified all 50 registered input releases at
[the receiving commit][main]. This checks the selected files. All 18
complete source inventories remain open in [issue 398][issue].

| Scope | Releases | Distinct files | Verified bytes |
| --- | ---: | ---: | ---: |
| All registered inputs | 50 | 810 | 51,270,182,366 |
| Under `bronze/` | 37 | 328 | 51,250,430,579 |
| Supplements in the [separate run][batch] | 4 | 8 | 8,194,697 |

The last two rows are subsets. Each immutable revision and path counts
once within each run. The 330 Bronze entries include two repeats.
Seven reused releases keep their pinned revisions. The [record][record]
includes both artifact digests and the replay results. All 16 paths from
the four preservation manifests, including the eight original files,
matched the full run.

## What changed

Two dated CPIC® diplotype workbooks added 10,873 Bronze bytes. Both
workbooks and their notice matched the [pinned release][release].
Storage now covers 32 of 32 workbooks across the two dates. Each
scientific selection retains its 15 original files.

All 807 objects from the [previous inventory][prior] retained their
release membership, path, size and SHA-256. The publisher verified
756 at a newer revision and 51 at their original revisions. The
807 objects span 794 paths because some paths have multiple versions.

The [discovery report][discovery] reproduced the 43 publication checks,
seven reused releases and 18 unresolved records. The [planning replay][rd]
verified its original 61-member artifact against the historical producer.
That evidence adds no files to the input totals.

## Open items

Seven records have partial copies. Ten still need an inventory and one
has a rights hold. Across the linked articles, 39 non-image entries remain
unqualified. Neither those entries nor separate repository counts provide
a complete source total. The independent completeness check exited 1 for
both transfer scopes, as expected while the inventory is open.

The [provider checks][providers] found 93 and 209 visible file links in
two public directories. The earlier secondary index had 70 paths for the
first source. The versions and scope may differ, so the difference does
not establish a missing file count. A third index returned 404, 503
and 404. The MassIVE catalogue declares eight files without
establishing their individual identities.
These observations add no transfer credit.

The optional [database check][sql] measured the CPIC export without
executing SQL. The [aggregate receipt][sqlproof] records 3,862,754 bytes
and 63 definition markers. The hashes describe the observed bytes.
The [CPIC terms][terms] cover curated content and refer database users
to a [separate policy][usage]. A grant covering the complete export and
its disclosure review remain unresolved. The database stays excluded.

The two private reference members still need current readback and
source-specific redistribution terms. The earlier preservation record
and [catalogue review][reference] remain in force. No study, clinical use
or additional transfer is approved by this receipt.

[main]: https://github.com/edithatogo/rare-venomics/commit/724309d67c29c946fa95f82836003403cd5ab09e
[issue]: https://github.com/edithatogo/rare-venomics/issues/398
[prior]: https://github.com/edithatogo/rare-venomics/actions/runs/51777934994
[full]: https://github.com/edithatogo/rare-venomics/actions/runs/51808123291
[batch]: https://github.com/edithatogo/rare-venomics/actions/runs/51811530651
[record]: registered-transfer-2026-12-25.json
[release]: https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/61a4959110edae93f7a4a7ed8d7df2645934a2db/releases/2026-12-25-cpic-storage
[discovery]: https://github.com/edithatogo/rare-venomics/actions/runs/51808151455
[rd]: https://github.com/edithatogo/rare-venomics/actions/runs/51812522189
[providers]: public-directory-counts-2026-12-25.json
[sql]: https://github.com/edithatogo/rare-venomics/actions/runs/51808172263
[sqlproof]: cpic-export-observation-2026-12-25.json
[reference]: reference-catalogue-review-2026-12-25.json
[terms]: https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/LICENSE.md
[usage]: https://www.clinpgx.org/page/dataUsagePolicy
