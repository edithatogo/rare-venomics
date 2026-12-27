# T07 evaluator update, restoration and receiving

27 December 2026. [Qualification evidence](qualification.json) records the
provider attempts, checkout revisions, artifact and member-inventory digests,
preservation objects and the actual evaluator trial. The [review](review.json)
covers the implementation. The [window record](window.json) is an interim
readout of the independent consumer.

## What the earlier runs established

The [first increment](../../../conductor/archive/t07_performance_rust_increment1_20261219/receiving.json)
and [second increment](../../../conductor/archive/t07_performance_rust_qualification_20261220/receiving.json)
record the original receiving commits, including PRs 424, 427 and 438.
MethylAid transport covers a named HM450 technical input. The complete
SeSAMe stage comparisons cover the retained EPIC and EPICv2 fixtures.
The allocation experiment on an invented 100,000-locus transport reduced
allocated bytes from 71,798,717 to 21,295,626 and retained 36 exact outputs.
Elapsed-time significance remains unestablished.

* At PR 443's main commit, native QC run 50599410223 preserved the original
  eight-invocation inconclusive canary, native run and screen comparison.
  Both transport positions restored native bytes and went through the
  consumer. The two positions come from **one** original input. No sample
  or default was admitted. PR Strict passed. Main Strict 50599410245 was
  cancelled and remains recorded as such.
* Runs 50599410143 and 52051986268 on the receiving commits of PRs 443
  and 501 each supplied four compiler and architecture artifacts plus a
  full-family diagnostic. Rust 1.95.0 and 1.100.1 on x86-64 and AArch64
  each passed 130 all-feature, 125 default, 125 no-default and three
  transport tests. Both allocation comparisons retained all 36 outputs.
* Both complete mathematical comparisons covered 15,995 terms and 8,997
  empty sets with zero failed observations. The independent fixture check
  leaves **117 GO and three Reactome native probability differences**.
  Keep the native implementation and the original tolerances. This does
  not establish broad method compatibility or a scientific result.

## Preserved originals

The three successful publications have immutable revisions in
[the public atlas](https://huggingface.co/datasets/edithatogo/rare-omics-atlas).
The readback covered every listed object independently by byte count and
SHA-256, then checked the ZIP members for corruption. Match the exact path
under the recorded revision. The totals exclude any local unpacked copies.

| Publication run | Objects | Original archives |
| --- | ---: | ---: |
| 50487989228 | 25 | 8 |
| 50564217935 | 4 | 1 |
| 52054815259 | 13 | 1 |

All 42 objects total 12,267,502 bytes. The last batch includes the reviewed
137-member native-reference ZIP (artifact 17315793746, 9,739,595 bytes) and
its separate attribution material. This was read-only verification. It
adds no upload or approval for subsequent observations.

## Requalifying the evaluator

The central policy gate on 17dd98be passed all three jobs. Comparing the
six pinned files with 613422dc identified one substantive change in
`scripts/performance_measurement.py`. The new stage coverage contract can
reject an omitted or zero-work stage. The other five files match.

The [trial pin](../../../conductor/performance-harness-trial.json) applies
only in the [rehearsal](../../../scripts/tests/performance_update.py).
Use the existing native QC job to produce and authenticate its synthetic
input. Run the accepted, trial and restored evaluations on the same sealed
observations. Require identical observation and decision digests, a real
stage check in the trial and rejection of both invalid controls. Preserve
the original canary and all available phase results on failure. A missing
receipt is a hold.

The local historical replay used the original attempt of 50502417641,
artifact 17315891712. All three evaluations agreed. Both controls failed
as intended. The replay contributes **zero** measurements. Only this
evaluator and its named consumer have been exercised here. Production
pins, collectors, numerical gates and the independent consumer stay fixed.
Receive the new hosted canary and replay it separately on the PR merge
tree and receiving main before crediting those runs.

## Why the scheduled gate remains open

Read through 10:18:56 UTC on 27 December from
[limma-rust](https://github.com/edithatogo/limma-rust). Keep the first
scheduled attempt on each date, including the failed anchor on 20 December.
The interval runs through 2 January with assessment on 3 January 2027 at
13:17 Australia/Brisbane. The rule requires six comparable blocks in each
runtime stratum, at least ten qualifying days and the original stability
and failure checks.

* The first two aggregation jobs failed with HTTP 403. A failure receipt
  cannot supply a missing anchor closure. On 22–24 December the workflows
  succeeded but the largest common runtime group contained three, two and
  three blocks respectively. CPU models varied on all eight dates and
  kernels on six. On 25 and 26 December an HTTP 503 left one block missing
  each day. The [27 December run][day-eight] succeeded after the source
  change. All six blocks returned. Only two shared a runtime, and the
  remaining four each had a different runtime.
* The later push at af940bcb after the consumer change has its own source.
  The push and any retries earn no date. The inventory retains nine
  aggregate or failure artifacts and 52 individual blocks. Re-evaluation
  of recorded data matched 416 block evaluations covering 3,328 recorded
  invocations and 160 aggregate groups, including the push. No command
  from these archives was executed.
* Zero of eight observed dates qualify. Even six more perfect dates
  cannot reach ten. Preserve the fixed window and its final assessment.
  A future attempt needs a separately approved prospective window, one
  stable source and reproducible environment, verified aggregate access,
  bounded failure handling and a feasibility check for six comparable
  runners. Keep all attempts and the independent-block requirement.
  Do not pool unlike hardware or select a new anchor retrospectively.

[day-eight]: https://github.com/edithatogo/limma-rust/actions/runs/52093564482

The review changes neither the independent repository nor its schedule.
Neither the preservation checks nor this update establish a speedup,
scientific admission or release maturity.
