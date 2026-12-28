# Diagnostic controls for the synthetic workloads

The checks below exercise the six P03 controls. They qualify the checks on
these inputs only. No timing budget, supported runtime, faster implementation
or scientific result follows from these observations.

## Reproducing the detection outputs

The local replay built the baseline at `66feb3bd` and the candidate at
`a1a0c9cc` with Rust 1.95.0, the frozen Cargo locks, release debug level one
and the existing IDAT feature. The generator from the [original job][job]
supplied both input sizes. The replay repeated 16 baseline and candidate
commands and produced the four additional output pairs directly. None of
the 20 local commands collected timing or heap measurements.

The [local record][local] matched the two Cargo locks, all 43 scratch file
sizes and hashes, and all 36 comparisons in the [hosted receipt][hosted].
The 43 files comprise three inputs and 20 output pairs. The two reference
pairs establish the comparison baseline.

## Checking the allocation decision

The replay used the pinned receipt writer. Only the path to the
reconstructed workload changed. The original timing logs retained their
runner paths. The DHAT profiles, compiler records and source identities in
that receipt describe the earlier hosted execution. The local binaries have
their own digests. A byte match on the receipt does not establish binary
identity.

The [controls][allocation] used temporary copies. With the baseline heap
profile in both arms the three deltas were zero and the comparison passed.
Each test then increased a single candidate counter by one, starting
from equal profiles. Allocated bytes, allocated blocks and global peak bytes
each caused a regression exit with a saved failure receipt. These are
input perturbations to the reader. They measure no new allocation.

Omitting the last timing log, removing a candidate pass and changing one byte
in each of four separate outputs all stopped receipt creation. The four
changes covered an ordinary candidate, a reference, a profile slot and a
heap slot. Replaying the unchanged inputs before and after the controls
reproduced the original allocation receipt byte for byte.

## Checking the latency decisions

The [comparison checks][latency] reuse the [original window][window].
The replay verified all 52 ZIP identities and applied the pinned evaluator
to each fixture and mode separately. Two fixtures per block give 104
evaluations per mode. The original control adds 100 milliseconds, and the
declared budget is five percent.

| Synthetic mode | Usable pairs | Observation |
| --- | ---: | --- |
| No change | 103 of 104 | All usable pairs fell below the budget. |
| Deliberate delay | 103 of 104 | All usable pairs exceeded the budget. |
| Wrong output | 0 of 104 | All 416 candidate invocations mismatched. |
| Skipped work | 0 of 104 | All 416 candidate invocations mismatched. |

Spread exclusions affected two different complete-fixture records. The
normal control lost block 5 in run 50781419656. The delayed control lost
block 3 in run 51303768379. Only 102 positions were usable in both modes.
Each mismatch count includes 104 warmups.

Each of the 416 evaluations contained eight observations. Each test removed
one observation from a fresh local copy. The evaluator rejected all 3,328
omissions as incomplete. It reproduced the original decision for each
unmodified record.

Every individual evaluation remained inconclusive. Fixture repetitions
cannot supply six comparable runner blocks. The eight scheduled dates,
one diagnostic push, failed attempts and runtime differences retain their
original dispositions. This exercise contributes zero qualifying days.

## Independent checks

R06 independently matched the 43 file records and reconstructed the four
allocation receipt digests. R04 independently checked the 52 ZIPs, six
evaluator pins, spread exclusions and omission rule. Both reproduced the
equal and increased allocation decisions from the original baseline.
These were read-only reviews of the evidence and code. The integrator ran
the local commands and the omission tests. The original hosted allocation
and timing records retain their own provenance.

[job]: https://github.com/edithatogo/rare-venomics/actions/runs/52150970522
[local]: reproduced.json
[hosted]: ../t07-detection-profiles-2026-12-27/receiving.json
[allocation]: controls.json
[latency]: comparison-controls.json
[window]: ../t07-evaluator-rollback-2026-12-27/window.json
