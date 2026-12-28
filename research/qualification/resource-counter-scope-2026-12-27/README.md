# Resource counters for diagnostic replay

The Python parent records CPU time, faults and file-system operation
counts through `RUSAGE_SELF`. On Linux, `/proc/self/io` can include the
storage counters of children collected by the caller. Adding both
observations can double count work. The [local comparison][data] shows
why the new receipt keeps them separate.

## Reading the fields

In Python profile version 2 the process ID must stay the same across the
two samples. The `own_process` fields contain CPU seconds, operation counts,
faults and Linux lifetime high-water RSS in KiB. The separate `storage_io`
fields contain deltas in bytes for the process and waited-for children.
Unavailable storage or RSS measurements are null. Cached reads may need
no storage read. These counters do not measure physical device traffic.

The [technical replay][replay] retains its version 1 aggregate envelope
and marks the resource schema as version 2. Each serial command records
its index, parent PID, direct child PID and actual return code when available.
Waited-child CPU time and block operations are interval differences.
The maximum RSS refers to the lifetime maximum among waited-for children.
Neither maximum identifies a process-tree peak or a stage peak.
Process IDs apply only within the observation. On interruption the
runner signals the process group and reaps the direct child.

A failed launch provides no child measurement. After the wait, the
runner stops its command timer and hashes each log from its original
file descriptor. Invalid measurements and log read errors prevent a
success claim and preserve an earlier command failure. If profiling
fails, the aggregate receipt retains the separate replay outcome.
A held comparison need not involve a Python exception. The [review][review]
covers interrupted, rejected and stale inputs.

## Reproducing the controls

Use the pinned Python environment from the development guide. From the
repository root, run the focused tests with invented inputs.

```sh
PYTHONPATH=scripts:scripts/tests python -m unittest \
  scripts/tests/test_performance_profile.py \
  scripts/tests/test_replay_technical_array_repair.py
```

In the Linux comparison, a new Python child wrote a zero-filled file,
flushed it with `fsync`, reported its PID and write count, and waited
for a signal over standard input. The parent sampled its counters
before launch, while the child waited and after collecting its exit.
The three temporary files were removed. These observations on one
host establish no throughput, parity, timing threshold or qualifying
observation day.

[data]: qualification.json
[review]: review.json
[replay]: ../../../scripts/tests/replay_technical_array_repair.py
