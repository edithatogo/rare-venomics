# How to read a Bronze transfer summary

A location is one path at its source. Several locations can contain the
same bytes. Count each selected path once, even if another path has the
same digest. A source-linked file remains outside the transfer. A selected
file without a verified transfer stays in the denominator.

## Two failed runs and a cancellation

The [first run][first] and [second run][second] each verified 51 of 67
registered releases. Both inventory receipts had all 67 rows, including
16 unavailable releases. Replaying the reconciler at each run's source
revision reproduced the corresponding report byte for byte.

| Scope | Locations | Selected | Verified | Unverified | Linked only |
| --- | ---: | ---: | ---: | ---: | ---: |
| Study files | 248 | 244 | 20 | 224 | 4 |
| Article attachments | 4 | 3 | 3 | 0 | 1 |
| Total | 252 | 247 | 23 | 224 | 5 |

Eight earlier originals sit outside this census. They bring the fixed
selection to 255 original paths, of which 31 were verified in each run.
The same 21 releases included 28 supporting entries, of which 12 were
verified. This calculation uses the registered run. Only a separate
archive receipt can establish the outcome of an archive-only run.

The [cancelled run][cancelled] lacked the publication receipt. Its
summary shows a hold without release counts. Each later attempt needs
its own evidence. These historical cases grant no transfer credit.

## Partial recovery

The [next registered run][recovery] verified 53 of 67 releases. Its
publication report covered 54 releases. One failed and 13 had no
publication entry. The inventory had 67 rows, including all 14 unavailable
releases. The job failed and the registered transfer remained on hold.

INT-02 matched both newly verified releases to their earlier manifests.
They added 60 originals and two supporting entries. The fixed selection
now had seven verified releases, 91 of 255 originals and 14 of 28 supporting
entries. The 91 originals comprise 80 study files, three article attachments
and the eight earlier paths. The study count leaves 164 unverified
selections and four links to source. R04-05 and R06-12 accounted for all
164 unverified originals. Nine belonged to the failed release and 155
to the 13 releases without publication entries. The same groups account
for one and 13 unverified supporting entries, respectively.

The report reproduced byte for byte. R06-13 checked 899 verified path
and revision pairs. Of those, 533 matched Git objects and 238 matched
large-file pointers.
For 128 more, the independent check confirmed the path and size and
relied on the hosted checksum. This run covered the registered plan only.

R06-14 distinguished the two checks. The tests omitted inventory rows
to simulate nine, 37 and 164 missing originals in each scope. A separate
replay checked the shortened publication report and full inventory from
the registered run.

## Review and regression tests

The [review record][review] binds the code, example reports and independent
agent findings. R04 checked the counts. R06 checked scope and provenance.

- R04-01 and R06-01 found that the plan still described the 26 December
  selection. The [later decision][decision] adds 224 paths in 16 releases.
  Five locations remain linked at source.
- R04-02, R06-03 and R06-06 checked two competing counts. Adding the old
  and current study selections would yield 264 paths out of 248. Counting
  only unique contents would lose six paths. The summary replaces the
  earlier deposit totals and counts article attachments separately.
- R04-03, R06-02 and R06-04 keep the two failures, the cancellation,
  all 18 unknown source totals and both private reference holds open.
- R06-05 found no change outside the summary function in the reconciler.
  The new tests failed on the earlier output. The first repair passed 43
  reconciliation tests, including a replay with sorted JSON keys.
- R06-07 requires one writer for the implementation and tests. The T08
  and T09 package records document ownership and current evidence digests.

## Earlier reports

R04-04 and R06-08 checked the 27 reports with source counts. Of those,
16 predated the selection review.
The first repair failed on [one of these reports][earlier]. The revised
summary omits claims about checks that a report lacks. All 44 tests then
passed. Replaying 31 retained attempts across 30 runs reproduced the
dated and expanded counts, including two five-release archive attempts.
Four reports with missing evidence supplied no counts.

R06-09 and R06-10 checked the reporting boundaries. Of 25 reports with
reference evidence, 21 included a comparison with another carrier. None
verified private storage. The [first][other1] and [second][other2] cases
of a verified transfer inside a failed job retain both outcomes.
R06-11 calls for a fresh ownership and file check on the receiving base.

Run the focused tests from the repository root in the locked environment.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -B -m unittest scripts/tests/test_bronze_reconcile.py
```

[recovery]: https://github.com/edithatogo/rare-venomics/actions/runs/52177450338/attempts/1
[earlier]: https://github.com/edithatogo/rare-venomics/actions/runs/51924200565/attempts/1
[other1]: https://github.com/edithatogo/rare-venomics/actions/runs/51930184276
[other2]: https://github.com/edithatogo/rare-venomics/actions/runs/52016937870
[first]: https://github.com/edithatogo/rare-venomics/actions/runs/52141100796/attempts/1
[second]: https://github.com/edithatogo/rare-venomics/actions/runs/52150970534/attempts/1
[cancelled]: https://github.com/edithatogo/rare-venomics/actions/runs/52164473928/attempts/1
[review]: selection-accounting.json
[decision]: https://github.com/edithatogo/rare-venomics/blob/ed76a2ce8d48ab40eb02d20b98e887f3a88356a1/research/qualification/metabolights-raw-publication-2026-12-27/README.md#fixed-selection
