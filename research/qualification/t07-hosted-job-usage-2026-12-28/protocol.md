# Hosted resource observations for T07

## Decision and scope

Keep the [original job ceilings][budgets] and [frozen workloads][inputs].
GitHub supplies elapsed job times and stored artifact bytes. The
[command counters][process] cover individual programs and waited children.
Neither record supplies simultaneous use during builds, container
execution and uploads. The new [sampler][reader] uses only Python's
standard library and aggregate Linux counters on an existing runner.
The three workflows keep the original jobs, inputs, methods, upload
names, retention, concurrency and job timeouts.

| Workflow | Job definitions | Jobs per event |
| --- | ---: | ---: |
| [Foundations][foundation] | 3 | 3 |
| [MethylAid][qc] | 1 | 1 |
| [Rust performance][rust] | 5 | 15 |

The last row includes four portability jobs and eight prespecified
batches. Keep all 19 jobs per event and every attempt, including jobs
with missing observations. The two hosted events share a workload.
They give no extra statistical trials or limma observation days.

## Retaining all 48 receiving files

The [earlier PR][prior-pr] stored 14,584,466 bytes for the final EN07
job. The [main run][prior-main] stored 14,584,289 bytes. Both exceeded
12 MiB. Preserve both observations. A successful numerical comparison
does not resolve the storage limit.

After a successful summary, use the hosted image's XZ utility to make
three lossless copies. Keep the original TSVs in place. Use one thread,
preset six and CRC64. Decompress and compare every byte before selecting
the copies for upload. Start packing only inside the original
890-second evaluation window. With two minutes for packing and a
three-minute upload target, the 20-minute job has ten seconds of
nominal slack. Setup, handoffs and the final sample take time too.
The job can still time out. Keep any failure or missing observation.
If packing fails or starts late, attempt to retain all originals.

| Source TSV under the artifact root | Stored suffix |
| --- | --- |
| `en07-derived/truth-genes.tsv` | `.tsv.xz` |
| `en07-derived/rust-known-truth-native-request.tsv` | `.tsv.xz` |
| `en07-bounds/comparisons.tsv` | `.tsv.xz` |

Verify the outer ZIP against the provider digest and size. Require a
single copy of each table. For a successful packed run, remove only the
final `.xz` suffix when reconstructing the original names. Read each
stream with an expansion limit and verify its uncompressed length and
SHA-256 before applying the original table and comparison checks.
Retain all 45 other files. Read older archives with their original
layout. Never accept a partial set as a successful handoff.

The local rehearsal used the exact two hosted ZIPs. Both the packed
view and the failure fallback recovered all 48 original file names
and SHA-256 values per run. Packing and comparison took 30.9 and
32.1 seconds locally. With ZIP deflate level six the projected sizes
were 11,630,725 and 11,630,535 bytes. Use the provider's actual stored
bytes on the next runs. These projections grant no budget acceptance.

[prior-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52329019039
[prior-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52338431344

## Reading a job

The collector starts after checkout and before installing or building
workload tools. The last step asks for a final read after the original
uploads, including after a failed step when GitHub still allows it.
The measurement includes unrelated guest activity, the observer and
processes that run concurrently, including container work. The initial
job setup and checkout, the final log write, post-job cleanup and host
activity outside the VM are outside this interval. The receiving job
still reserves its deadline before checkout. Retain the full GitHub job
clock separately. A failed sampler start fails the job and can skip
later steps that require success. Keep that attempt as a failure.

Find exactly one `T07_RESOURCE_V1` line in the final log step. Bind the
provider job ID, runner, matrix assignment and conclusion independently
using the jobs API. Match the checkout, run ID, attempt, job key and
script hash. Bind the batch number for each of the eight disjoint jobs.
Bind the architecture and compiler version for the four portability
jobs. Other jobs use the fixed value `single`. Treat a receipt from
another matrix member as a mismatch even when the run IDs agree.
Reject a repeated JSON field at any depth and a memory counter that
cannot represent an integral number of KiB.
Check that the recorded UTC interval covers the measured steps and fits
the job times, accounting for timestamp resolution. The sampler also
records a monotonic interval in nanoseconds.

- Divide the change in busy ticks by ticks per second for guest CPU
  seconds. Sum user, nice, system, hardware interrupt and software
  interrupt time over all CPUs. Omit idle, I/O wait and steal time.
- Read sectors from whole devices with a kernel device link. Convert
  the sector deltas to bytes using 512 bytes per sector. Exclude
  partitions and loop devices. These are guest block counters.
- The memory estimate is total minus available memory in the guest.
  Convert the kernel values from KiB to bytes. Retain the highest
  observed estimate, including the runner's baseline.
- Compute occupied bytes on the root filesystem from total blocks
  minus free blocks times fragment size. Retain the largest observed
  increase from the first sample. Check the workspace, home, temporary
  paths, tool cache and default Docker directory share that device.
  Withhold disk coverage when this cannot be established.

Each scheduled read follows a two-second wait. The final read has no
scheduled wait. It may still take longer than any earlier read. Check
the ordered gaps before summarising. All gaps must be positive and
each scheduled gap must span at least the full wait.

For the stored summary, let N be the sample count, G the largest gap
and T the elapsed monotonic time, both in integer nanoseconds. With
two samples the only gap is the final one, so T must equal G. With
three or more samples, G must cover at least two seconds. The minimum
T is G plus two seconds for each of the other N minus three scheduled
waits and one nanosecond for the final gap. The maximum T is G times
the number of gaps. The summary alone cannot establish the order of
the individual gaps or coverage of the hosted steps.

The gap flag is set only when the largest gap exceeds four seconds.
Shorter spikes can also escape sampling. File deletion can offset writes
on the same volume. A guest memory estimate cannot establish a process RSS peak.
Neither sampled maximum certifies the absence of a higher peak.

## Failure and acceptance

Preserve missing logs, timeouts, held workloads, gaps, changed sources
and failed checks. Reject a partial interval, counter rollback, device
change, invalid units, stale identity or unexpected fields. Compare
CPU fields and each device's read and write counts before summing.
Require sector-aligned byte counts. The interval cannot exceed the
number of sample gaps times the longest observed gap. The logs
contain only public job identities and aggregate numbers. The observer
does not read input data, command lines or individual process records.
It neither changes the benchmark family nor creates a performance gate.

The [tests][tests] use invented counters. A separate rehearsal ran all
19 job instances across separate processes against
invented Linux files, including a final change to CPU and storage
counters. That checks handoff only. Require current protected PR and
main jobs, all original comparisons, logs and upload identities before
reviewing headroom. A missing measurement leaves qualification open.
Do not increase the workload on a failed or incomplete budget check.

[budgets]: ../resource-counter-scope-2026-12-27/hosted.md
[inputs]: ../../contracts/performance-workloads-v1.json
[process]: ../../../scripts/performance_profile.py
[reader]: ../../../scripts/qualification_resources.py
[tests]: ../../../scripts/tests/test_qualification_resources.py
[foundation]: ../../../.github/workflows/rare-disease-foundations.yml
[qc]: ../../../.github/workflows/native-methylaid-qc.yml
[rust]: ../../../.github/workflows/performance-rust-qualification.yml
