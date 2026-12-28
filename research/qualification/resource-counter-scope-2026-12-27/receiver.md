# Technical array receiver measurements

The Python receiver compares three files for each of six stages on
two public cell-line arrays. Runs [52144758021][pr] and [52150970644][push]
used the same original code and input identities. Each reported 36 stage
files totalling 2,697,612,316 bytes. All file identities and comparison
summaries matched across the two archives. The [profile record][profile]
retains the seven inputs per platform used for this replay. It does not
verify the separate `quality` or `all_tracks` standalone inputs. This
review used only the aggregate receipts and downloaded no arrays.

## Where the time went

| Instrumented seconds | PR | Main |
| --- | ---: | ---: |
| Replay | 817.94 | 1121.28 |
| Twelve stage comparisons | 655.08 | 915.13 |
| Row parsing, cumulative | 263.97 | 369.77 |
| Numeric comparison, cumulative | 225.00 | 322.51 |
| Numeric comparison, self | 155.56 | 216.49 |

Parsing and numeric comparison occur inside the stage comparisons.
The last row excludes calls made by the comparison function and had
the highest self time among the 256 retained entries in each run.
The small record writer appeared in the retained PR sample alone. The
main record leaves its call count unknown. The full 180 field summaries
remain available in both runs. Profile timing includes instrumentation.
The original storage counters can include work by waited-for children.

Each run covered 162,381,870 numeric comparisons. Of these, 23,289,066
had two missing values. In 100 nonempty summaries both error maxima were
zero. These account for at least 89,519,290 equal finite pairs. A further
24 summaries were entirely missing. The other 56 contain nonzero errors,
so their exact number of ties is unknown.

## One change to the receiver

The receiver still parses every row, checks every identity and evaluates
every pair. It now increments the missing counters only on paths with
missing values. Equal finite pairs still increment the denominator and
paired count. When zero error passes the existing rule they leave both
maxima and the failure counts unchanged. Signed zero, earlier overflows,
nonstandard limits and all unequal cases retain their original behavior.
The change needs no cached data or new threads.

The comparison with the original used 2,577 value pairs under 18 settings,
both independently and after every prefix. All 92,772 state and record
checks matched. The inputs included missing values on either side, both
signs of zero, subnormal and maximum floats, tolerance boundaries and
subtraction overflow. The [review][review] records the independent checks.

## One local block per invented workload

The [protocol][plan] fixed the source digests, all 12 input files, every
expected output, the inherited collector and the decision rule before
timing. The [measurements][bench] retain the 80 wall times in execution
order, including the first two warmup commands per case. The first arm
alternates after each pair. Each timed median uses nine observations.
Each command includes Python startup, parsing all three 40,000-row files,
comparison and output capture. Setup and fixture creation are separate.

| Fixture | Original median ms | Candidate median ms | Arms over 20% spread |
| --- | ---: | ---: | --- |
| Equal | 602.05 | 453.22 | Candidate |
| Mixed | 603.82 | 453.93 | Candidate |
| Unequal | 726.88 | 687.69 | Original |
| Missing | 513.74 | 489.90 | Both |

Every output matched the expected bytes. Only the equal fixture had all
pairs passing. The other three intentionally contain disagreements.
The medians meet the rule for continuing to hosted comparison. Every block
was unstable by the preset range divided by median. The four separate
evaluations remain inconclusive, with zero usable pairs. Do not pool the
workloads, count them as independent hosts or infer a speedup.

## Repeating the checks

Use the pinned Python from the [development guide][guide] and a fresh
scratch directory. Run the [fixture][driver] once in `prepare` mode for
each of `equal`, `mixed`, `unequal` and `missing`, then run `compare` in
both source trees. For this example, place the same fixture at the same path
in the baseline checkout. Set `baseline` to its absolute
path and run the following commands from the candidate checkout.

```sh
scratch=$(mktemp -d)
fixture=research/qualification/resource-counter-scope-2026-12-27/receiver-fixture.py
python -I -B "$fixture" prepare equal "$scratch"
(cd "$baseline" && python -I -B "$fixture" compare equal "$scratch") | sha256sum
python -I -B "$fixture" compare equal "$scratch" | sha256sum
```

The pinned [collector][pin] used the original fixture. Removing just
`: receiver.Record` on the two dictionary declarations reconstructs it.
The current annotated fixture reproduced all 12 input hashes and all
eight complete outputs separately. The [history tests][tests] recompute
the schedule, medians, spreads and aggregate counts. They establish no
provider retention or new timing. New hosted comparisons must preserve
the entire stage family on both the PR and main. Scientific admission,
production status and performance approval remain unchanged.

[pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52144758021
[push]: https://github.com/edithatogo/rare-venomics/actions/runs/52150970644
[profile]: receiver-profile.json
[plan]: receiver-protocol.json
[bench]: receiver-bench.json
[review]: receiver-review.json
[driver]: receiver-fixture.py
[tests]: ../../../scripts/tests/test_performance_history.py
[pin]: ../../../conductor/performance-harness.json
[guide]: ../../local-development.md
