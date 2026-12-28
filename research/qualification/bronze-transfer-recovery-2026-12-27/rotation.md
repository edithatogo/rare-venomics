# Giving later Bronze releases a turn

## Observed interruption

The [push][first] and [scheduled run][second] both used the same
67-release registration at `ed76a2ce`. Both jobs stopped during source
acquisition. Their publication receipts retained 54 and 58 rows. They
verified 53 and 54 releases respectively. The last receipt reached
MTBLS5430 group 07. Four preceding groups failed and nine later groups
had no saved row. A missing row leaves the attempted work unknown.

With the same starting order, an early slow transfer can hold up every
later approval. There are fourteen independently publishable groups.
The [source decisions][selection] still bind every original and notice.
The [measurements][record] distinguish actual observations, simulated
ordering and tests with invented receipts.

## How publication order works

[The existing publisher][publisher] uses the workflow run number to
choose a starting position. It first checks that all fourteen groups
are present, in publish mode, without consumers and with the reviewed
manifest digests. A shared cache or destination path with any other
selected release preserves the original order for the whole batch.
The inventory always uses the registered order.

1. Read the initial Hub revision as usual. An entry for the group's
   provenance file suggests that the group may already be present.
   The listing requires no additional request. It cannot verify a file.
2. Keep unrelated approvals and groups with that hint in their original
   relative order, ahead of the remaining groups. Recheck all of them
   through the normal immutable publication checks. An incomplete or
   stale listing can change priority. It cannot skip a release.
3. Start at five times the GitHub workflow run number modulo fourteen,
   counting from zero. Walk the groups once in circular order, omitting
   only those already placed first. Five and fourteen are coprime. This
   spaces consecutive starts five groups apart and covers every start
   position in fourteen consecutive workflow numbers.
4. Keep each manifest's file order, the two-reader limit, retry and
   disk budgets, serial commits, readback and cleanup unchanged.
   [Reconciliation][checks] matches the attempted rows by release ID
   against the original selection and its separate inventory.

A rerun uses the same workflow number. Other dispatches can consume
numbers, and a cancelled job may never reach the acquisition step.
The first pending group can repeat after filtering. Earlier work can
still exhaust the job budget. A complete cycle of starting positions
does not guarantee a complete archive.

## Verification limits

Reordering the existing publication rows at each of the fourteen
starting positions reproduced both held reconciliations. In a simulation
with one and five recorded group attempts, the two consecutive numbers
428 and 429 reached six distinct groups. The original jobs recorded
five distinct groups across the same six attempts. This comparison
fixes the number of attempts and assumes no listed group. It cannot
predict how many downloads will finish before the time limit.

The offline exercise used the real registered identities and synthetic
receipts. Every one of the 952 interrupted states remained held. Each
of the fourteen complete fixtures verified the same releases in registry
order. No stored bytes, new source rights, participant disclosure, method
qualification or scientific result follows from that exercise.

To repeat the interruption check from the repository root, run the
following with the frozen publisher environment. It makes no Hub calls.

```sh
PYTHONPATH=scripts:scripts/tests:tools/hf-release \
uv run --project tools/hf-release --frozen --python 3.15.2 python - <<'PY'
from test_bronze_reconcile import SOURCE, archive, fixtures, pipeline

plan = pipeline.read_plan(archive.ROOT, archive.CONFIG)
publication, inventory = fixtures(plan)
rows = {row["release_id"]: row for row in publication["releases"]}
for turn in range(1, 15):
    order = pipeline.publication_order(plan.releases, set(), str(turn))
    ordered = [rows[item.id] for item in order]
    full = dict(publication, releases=ordered)
    report = archive.reconcile(plan, SOURCE, full, inventory)
    assert report["status"] == "verified"
    for n in range(len(order) + 1):
        stopped = dict(full, status="failed", releases=ordered[:n])
        result = archive.reconcile(plan, SOURCE, stopped, inventory)
        assert result["status"] == "held"
        assert result["verified_releases"] == n
        assert result["missing_publication"] == sorted(x.id for x in order[n:])
PY
```

[first]: https://github.com/edithatogo/rare-venomics/actions/runs/52177450338
[second]: https://github.com/edithatogo/rare-venomics/actions/runs/52180481478
[selection]: ../metabolights-raw-publication-2026-12-27/README.md
[record]: rotation.json
[publisher]: ../../../tools/hf-release/pipeline.py
[checks]: ../../../scripts/bronze_reconcile.py
