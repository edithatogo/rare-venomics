# Hosted timings and diagnostic budgets

[PR #524][pr] and its receiving push ran the same three workflow
definitions on the same tree. The [record](hosted.json) retains the source,
run, attempt, job and artifact IDs and the runner labels. The records cover
only MethylAid, rare-disease foundations and Rust performance qualification
at that revision. The historical reference acquisition job, external
limma runs and subsequent workflow versions sit outside this comparison.

## What the clocks measured

Each event had 19 jobs and 38 stored artifacts. Together the six runs
accounted for 25,825 job seconds and 153,081,807 stored bytes. Clock time
includes setup, downloads, execution and upload within each job. The sums
count overlapping jobs separately. They cannot estimate elapsed workflow
time, CPU time, billing or a speedup.

| Job | Jobs per event | PR seconds | Push seconds | Peak output bytes |
| --- | ---: | ---: | ---: | ---: |
| native-methylaid-qc | 1 | 297 | 306 | 42,577 |
| platform-references | 1 | 129 | 139 | 17,959 |
| synthetic-integration | 1 | 63 | 54 | 34,625 |
| sesame-repair-parity | 1 | 877 | 1,191 | 40,193 |
| rust-portability | 4 | 146 | 147 | 20,502 |
| en07-contracts | 1 | 19 | 22 | 2,669 |
| enrichment-and-profiles | 1 | 1,600 | 1,403 | 11,084,698 |
| known-truth-batches | 8 | 10,125 | 9,256 | 7,207,394 |
| known-truth-receiving | 1 | 22 | 29 | 7,630,819 |

For every job, subtract the start from the completion timestamp reported
by GitHub. The two matrix rows sum all their jobs in each event. The eight
known-truth batches ranged from 1,109 to 1,478 seconds on the PR and from
971 to 1,432 seconds on main. Both events used batch indices 0 through 7.
The assigned work varies by index. The four compiler and architecture
combinations also represent distinct configurations.

The final column takes the largest sum of stored artifact sizes for a
single job across both events. All 76 artifact IDs, digests and byte counts
match their respective job upload logs. Thirty-four uploads
used single files with archiving disabled. The others used the action's
archive format. These counts describe stored bytes. The initial count
used the upload logs. The stated expiry was 14 days after
creation to within three seconds. Expiry metadata does not establish
durable retention.

These clocks lack a whole-job CPU total, a simultaneous memory peak,
peak disk use, physical I/O, cache temperature and a complete breakdown
by method stage. The [detection comparison][detection] retains separate
command measurements. The [paired evaluations][evaluation] had zero
and one usable pairs. Both remain inconclusive. No observation day or
scientific acceptance follows from a successful upload.

## Independent download and comparison

The [byte inventory](verified-uploads.json) records a second check on
28 December. All 76 downloads matched the sizes and SHA-256 digests
in the job records. The 42 standard archives and 16 individually
uploaded ZIP files contained 1,356 members. All passed CRC checks. The
other 18 uploads were individual JSON files. Together the expanded files
and standalone JSON files occupied 398,484,670 bytes. These counts include
the same data in different jobs and omit any original working directories.

To reproduce an upload digest, follow its ID in [the job record](hosted.json)
and check the whole download first. For each member record its path, byte
count, SHA-256 and unsigned CRC-32 as `path`, `bytes`, `sha256` and `crc`.
Use the upload name and null CRC for a standalone JSON file. Sort the list
by path, encode the objects with sorted keys, ASCII JSON escapes, compact
separators and no trailing newline, then hash the bytes with SHA-256.
The offline tests bind those observations to the original job list.
They cannot establish that the provider still has the files.

### Fixed EN07 workload

Runs [52144757996][candidate] and [52150970522][main] tested the same
synthetic cases. The workload record fixes the source and lock identities,
container and receiving executable, seed, thread settings and file inventory.
The build settings describe the declared limits. They do not measure the
number of live threads. The inventory preserves expected file bytes and
hashes for this workload. It grants no acceptance to other inputs.

For each run, the reference and eight batch receipts matched their
provider IDs. In each batch, the upload receipt covered all 25 files.
The native `sha256sums.txt` covered the other 24.
Each batch had 17 shared files and eight specific to its assignment.
The 200 positions matched across runs. The existing receiver checked the
batches, their native environment and all eight assignments. Reconstructing
the four tables that vary by case in the frozen order reproduced all
3,072 case IDs and 33,792 set outcomes in the assembled files.
All 23 original result tables matched the [earlier record][prior-en07].
The four archived R function files also matched. None was executed.

Of 30 files in each derived directory, only three differed. The metadata
named a different checkout and run. The assembly record bound those
identities, the collection digest and the individual upload IDs. The
checksum list reflected the changes. The primary assessment remained
inconclusive. Both runs retained 14,522 numerical disagreements. These are
two receipts for one experiment. They add no independent trials, qualifying
days, backend approval or scientific admission.

[candidate]: https://github.com/edithatogo/rare-venomics/actions/runs/52144757996
[main]: https://github.com/edithatogo/rare-venomics/actions/runs/52150970522
[prior-en07]: ../t07-evaluator-rollback-2026-12-27/qualification.json

### Fixed synthetic integration

The same [inventory](verified-uploads.json) covers the synthetic integration
jobs in [the PR][foundation-pr] and [on main][foundation-main]. Their
35-file archives each expanded to 136,190 bytes. The review matched 44
selected files to both checkouts, including the local Python imports,
three Rust crate source directories, locks and the R syntax input. The
Git tree binds the rest of the repository. The fixtures use fixed inputs
without a sampling seed. Cargo and the native build each allow two jobs.
The number of active runtime threads was unobserved.

The typed exchange preserved 64 synthetic cells. Of these, 47 entered
analysis, eight contained held measurements and nine were missing. The
consumer rejected the complete input as expected. Repeating the fixed
selection reproduced each of the four eligible input files. The output
check covered 24 closed-form comparisons. The producer adjusted six
tested features. The receiver retained all eight in its Benjamini and
Hochberg correction, including two with no estimate. Independent empirical
Bayes validation is a separate test.

The mapping check reconstructed the four fixture inputs and compared the
saved C, R and Rust results. It retained one expected difference between
the first-row and first-finite rules. The native reference binaries were
unavailable. The statistical receiver verified 26 synthetic files and
reproduced the complete statistical receipt byte for byte. Two of five
regions, two of three pathways and two of five cross-study comparisons
had results. The other seven entries remained in their families.

Thirty files matched exactly. The five differences have separate records.

- The native build logs contained the same 338 lines in a different order.
- The two Cargo logs differed in order and build duration. Removing the
  single duration line from each and comparing sorted lines preserved all
  remaining messages, including duplicates.
- The exchange receipt recorded different run and source identities,
  start and end times and two log hashes. The mapping receipt recorded
  different run and source identities and a temporary compiler output path.

Rebuild the two member lists by combining the shared and run-specific
records. Map `size` to `bytes` and use the earlier encoding rules.
The tests compare both digests with the original download inventory.
They also check the archive and job identities, the feature counts,
the held results and the limits on interpretation. Repeating these inputs
adds no independent trial, qualifying date, method or speed claim.

[foundation-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52144758021
[foundation-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52150970644

## Bounds for the next execution of these definitions

Use only free standard public GitHub-hosted Linux runners and the pinned
public technical or synthetic inputs. Keep the existing matrix, toolchains,
thread limits and step timeouts. Run at most four known-truth batches at
once. Hold new workload variants until their own review.

The job limits below come from the pinned workflows. The RAM, working
disk and total stored output ceilings are prospective planning decisions
per job, including each individual matrix job. They leave room for small
validation jobs, larger compiles, reference containers and complete
diagnostic bundles. No earlier run can qualify against a later budget.
The clocks above cannot establish available memory or disk capacity.

| Job | Minutes | RAM GiB | Disk GiB | Stored MiB |
| --- | ---: | ---: | ---: | ---: |
| native-methylaid-qc | 45 | 12 | 10 | 2 |
| platform-references | 20 | 4 | 4 | 1 |
| synthetic-integration | 35 | 8 | 6 | 1 |
| sesame-repair-parity | 35 | 12 | 10 | 2 |
| rust-portability | 15 | 4 | 6 | 1 |
| en07-contracts | 10 | 2 | 2 | 1 |
| enrichment-and-profiles | 45 | 12 | 10 | 16 |
| known-truth-batches | 45 | 12 | 10 | 12 |
| known-truth-receiving | 20 | 8 | 6 | 12 |

Keep the 14-day artifact retention in every row. Apply the stricter of
the existing limits and the planning ceilings. The reference containers
require at least 6,144 MiB within 85 percent of available memory. Never
infer the job's peak from a container limit or the largest individual
child. Count all workload processes together, including setup and
collection. Count the high-water increase in occupied working storage
from before setup, including images, caches and scratch data. Report
measurement scope, sample intervals and gaps.

Before increasing a workload, check measured headroom. Stop the expansion
if the full workload cannot fit. On a timeout, exceeded ceiling, missing
counter, unavailable runner, changed hash, partial family or failed oracle,
preserve the affected attempt and withhold qualification. Keep the original
denominator and all failure evidence. Do not shrink the family or substitute
a paid runner. The planning ceilings add no enforcement to the workflows.
A later run needs its own measurements and separate receiving review.

## Original regressions

The record pins the original receipts by path, length and SHA-256.
Use all reported comparisons, including the ones that passed.

- The original SeSAMe comparison had six stages on each of EPIC
  (866,553 rows) and EPICv2 (937,690 rows). Fifteen of the 24 primary
  comparisons failed. Both EPIC pairs failed at every stage. The EPICv2
  Rust comparison failed at QCD, QCDP and QCDPB. Zero mask mismatches
  alone cannot establish numerical parity. The original receipt kept
  no per-probe values. Later repairs leave this regression input intact.
- The two synthetic limma families each had 408,966 rows. Of 9,815,184
  numerical comparisons, 20 t-statistics differed at 18 samples and 722
  at 22 samples. The latter oracle file changed. Of the 761 previous
  failures, 715 persisted and 46 dropped out. Seven were new. Keep both
  histories and the original tolerances. The six earlier preservation
  artifacts have distinct IDs from the two later exchange artifacts.

The [offline tests][tests] recount the observations and compare the
regression summaries with the pinned originals. They neither rerun the
original methods nor evaluate the external six-block limma requirement.

[pr]: https://github.com/edithatogo/rare-venomics/pull/524
[detection]: ../t07-detection-profiles-2026-12-27/README.md
[evaluation]: ../t07-evaluator-rollback-2026-12-27/receiving.json
[tests]: ../../../scripts/tests/test_performance_history.py
