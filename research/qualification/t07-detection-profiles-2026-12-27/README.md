# Receiving the synthetic detection profiles

The existing [performance job][job] compares the same two executables on
10,000 and 100,000 invented loci, with 64 controls. The [receiver][reader]
now checks each of the 16 GNU time logs, including four warmups. It matches
the exact command, size, iteration, arm, input and baseline output hashes.
It requires success and retains wall time in centiseconds and the Linux
maximum resident set size in KiB. It measures the timeout wrapper and child
including startup and file I/O. This does not give a simultaneous process
tree peak or isolate the numerical kernel.

## What was observed

The receiving check matched [run 50599410143][first] and
[run 52051986268][second] to their provider artifact identities. The
[record](qualification.json) includes the log digests, individual
observations, source inventory digests, controls and allocation counts.
Both source lists matched their respective Git trees. Both runs used
the same example binaries, compiler, protocol and six distinct input and
reference files. Each recorded 36 successful export comparisons. The
reference is the earlier transport implementation. Scientific validation
remains separate.

Each pair of columns reports the baseline (B) and candidate (C) at
10,000 or 100,000 loci, respectively.

| Run | libc revision | 10,000 B | 10,000 C | 100,000 B | 100,000 C |
| --- | --- | --- | --- | --- | --- |
| [50599410143][first] | 2.39-0ubuntu8.13 | 0, 0, 0 | 0, 0, 0 | 8, 8, 8 | 4, 3, 3 |
| [52051986268][second] | 2.39-0ubuntu8.14 | 1, 1, 1 | 0, 0, 0 | 11, 11, 11 | 5, 5, 5 |

The table gives individual wall-time readings in centiseconds after warmup.
The complete logs include 12 zero displays. Nine occur after warmup. They
indicate the limit of the display. Do not infer zero work or compute a
speed ratio. The logs identify the planned command order only. The two
software environments differ and the physical independence of the hosts is
unknown.

The separate 100,000-locus DHAT measurements agreed in both runs. Total
allocation fell from 71,798,717 to 21,295,626 bytes. Block count fell from
1,200,413 to 145. Heap at the global peak fell from 29,249,632 to 11,454,752
bytes. The receiver reproduced each counter from the original profiles and
verified the allocation and copy controls. These diagnostic runs do not
supply elapsed-time observations.

## Recounting every output

The [workload record](workload.json) freezes the synthetic lane and
records the local controls. The original receipt used a constant for the
number of comparisons. The new job checks the original build digests and
both installed executables before and after the comparison. It also
requires both dependency locks to match the frozen lock.

After the last measurement, the reader expects three input files and
two exports in each of 20 directories. The 16 uninstrumented groups
include four warmups. Callgrind adds two groups and DHAT adds two.
The first baseline pair at each size provides four reference files.
All 40 exports must have their expected digests, leaving 36 comparisons
with those references. The independent check reads each file up to
16 MiB plus one byte to detect an overrun. No scratch file is uploaded.
The receipt retains relative names, byte counts and digests.

For receiving, verify the checkout, build records, source lists, all 43
file records, both locks, the original comparisons and all 16 time logs.
Missing, extra, aliased or changed outputs fail the check. A missing
receipt cannot count as a pass. An allocation regression still writes
the unsuccessful result before exit. The available job diagnostics have
14-day retention.

The [follow-up review](workload-review.json) covers the corrected boundary
tests and executable checks. These are checks on the final files. They
cannot independently establish execution order, uninterrupted custody,
a faster method or scientific validity. Timing, memory and disk budgets
for other workloads remain open.

## Boundaries

The initial [review](review.json) covered 19 tests and 54 changed lines
in the log reader. The follow-up suite passed all 26 [profile tests][tests],
including seven file inventory controls. Across the four implementation
files, all 96 targeted tests passed with 257 changed lines covered.

The replay adds no new measurements. A new hosted job must preserve the
original files, the source-bound receipt and the complete comparisons.
A malformed timing record prevents receipt generation. The job retains
diagnostics on failure. Keep further process profiling, cohort costs,
independent timing replicates and any default change open.

[job]: ../../../.github/workflows/performance-rust-qualification.yml
[reader]: ../../../scripts/performance_profile.py
[tests]: ../../../scripts/tests/test_performance_profile.py
[first]: https://github.com/edithatogo/rare-venomics/actions/runs/50599410143
[second]: https://github.com/edithatogo/rare-venomics/actions/runs/52051986268
