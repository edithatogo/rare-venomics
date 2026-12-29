# Reference enrichment stage measurements

## Scope

EN-01 calls for separate timings. The [original generator][original] and
[independent exporter][export] already supply the reference and EN-02
intermediates. Their results, code and selection rules stay fixed. A scan
of the tracked R callers also found the separate [known-truth
experiment][known]. It uses invented sets and the same weighted mapping
options. It remains a different test.

Use the [existing contract][contract] and [method notices][notice]. The
installed missMethyl 1.44.0 methods are `gometh` with collection GO and
`gsameth` with the human Reactome v98 lists. Both use the tested HM450
annotation subset, all features, prior probabilities, equivalent probes
and fractional counts with plotting off. Keep minfi 1.56.0, the hg19
annotation 0.6.1, GO.db and org.Hs.eg.db 3.22.0, and limma 3.66.0.
BiasedUrn 2.0.12 stays in the external R runtime. The two diagnostic
scripts follow the GPL-2.0-only crate terms. No method or dependency
moves to the Rust binary.

## Baseline

For PR 524 ([PR][first] and [main][second]) and PR 540 ([PR][third]
and [main][fourth]), the four 128-row R sampling reports do not separately
show the probability weighting function (PWF) and
multiple-testing adjustment. Absence from those reports says nothing
about how long either operation takes.

The two runs for [PR 540][prior] returned the same ten pinned exchange
tables, including 2,082,433 set membership rows. Both mapped 3,134 of
4,000 annotated probes. Of those mapped, 2,852 had one native gene and
282 had more than one. The other 866 stayed in the inventory. The 200
selected probes include 30 without a native mapping. The 3,454 pairs
give 2,906 genes and 180 selected genes.

| Collection | All sets | Tested | No eligible gene | Raw p above one |
| --- | ---: | ---: | ---: | ---: |
| GO | 22,131 | 13,817 | 8,314 | 4,253 |
| Reactome | 2,861 | 2,178 | 683 | 692 |

## Procedure

The [existing hosted job][workflow] first checks both original statuses.
Run the [controls][tests] on invented values. Then run the [profiler][driver]
once in a fresh R process in the same pinned container with a 180-second
limit. Both scripts are mounted read-only. Use the original synthetic
probe list, independent exchange directory and a new output file.
Require the exact universe and all ten exchange hashes before timing.
Neither the historical generator nor the exporter reads the new file.

Record ten rows in `enrichment-stage-times.tsv`. Each row gives the
operation, item count, user and system CPU seconds and elapsed seconds
from `proc.time()`, plus the profiler and set-intermediate SHA-256
digests. Keep zero readings when an operation is below clock resolution.

1. Measure annotation load and subset together, native flattening, the
   inclusive `getMappedEntrezIDs` call and `.estimatePWF` separately.
   Check probe order, ordered pairs, gene selection, frequencies, equivalent
   weights and fitted values against the independent export. Mapping
   includes its own flattening call. Do not add these clocks together.
2. For each family, retain source order and omitted-set dispositions.
   For every tested term use the exported fractional count, size, draws
   and odds. Time the original upper-tail plus density calls together
   at default precision. Check both the audit sum and original raw
   result. The frozen exchange has no exact-zero fallback. Reject a
   changed exact-zero decision even for differences below the numerical
   tolerance. A control replaces a small positive value with zero.
3. Time complete-family BH on the original raw and the original received
   probabilities independently for each collection. Keep values above
   one in the diagnostic raw series. Require valid received probabilities,
   absolute agreement within `1e-12` and identical decisions at 0.05
   against each corresponding FDR column. Do not shrink or pool families.

A failed original, export, control, timeout or comparison fails the step.
The existing evidence upload retains failures. The two status fields
cover only the original generator and exporter. Inspect the job log
and container state for diagnostic failures. A failed step also prevents
the EN-07 native anchor from running. Independent batches cannot earn
receiving credit without that anchor. Verify both PR and main receipts
and their original checks before crediting this measurement.
The profile excludes the export and reading the tables. It establishes
neither speedup nor a selection of a new engine. Participant analyses,
new platforms, downstream shadow runs and scientific claims stay outside
this exercise.

[original]: ../../../scripts/tests/qualify_reference.R
[export]: ../../../scripts/tests/meth_enrichment_reference.R
[known]: ../../../scripts/tests/meth_enrichment_known_truth.R
[contract]: ../../contracts/meth-enrichment-reference-v1.json
[notice]: ../../../tools/sesame-rs/crates/meth-enrichment/NOTICE.md
[first]: https://github.com/edithatogo/rare-venomics/actions/runs/52144757996
[second]: https://github.com/edithatogo/rare-venomics/actions/runs/52150970522
[third]: https://github.com/edithatogo/rare-venomics/actions/runs/52329019039
[fourth]: https://github.com/edithatogo/rare-venomics/actions/runs/52338431344
[prior]: https://github.com/edithatogo/rare-venomics/pull/540
[workflow]: ../../../.github/workflows/performance-rust-qualification.yml
[tests]: ../../../tools/sesame-rs/crates/meth-enrichment/tests/test_stage_profile.R
[driver]: ../../../tools/sesame-rs/crates/meth-enrichment/tests/native_stage_profile.R

## Recover the five public reference inputs

The [first reference attempt][ref-failed] on the main commit for
PR 547 verified the two original channel files. The request for
`HM450.ordering.tsv.gz` then returned HTTP 503. The job retained
77 entries from earlier steps in artifact 18104282346. That upload
contains no complete enrichment reference. Never mix batches or
anchors from different attempts. Only a complete run can qualify.

All eight batches ran. The [receiving job][ref-incomplete] reported
incomplete execution without the original anchor. Its receipt retained
the planned 3,072 cases and 33,792 outcomes without inferring observed
counts. The first attempt used 10,392 summed job seconds. It produced
31 uploads with 468 entries and 58,048,940 stored bytes across 15 jobs.
Two jobs failed. Retain all results separately from the rerun.

Use the [shared reference opener][ref-open] in the
[pinned input reader][ref-reader]. Keep the five original names,
URLs, byte lengths and SHA-256 values. Verify the exact contract
bytes before taking any URL. Each input has a 120-second acceptance
deadline covering open, wait and read checks. The existing helper
permits up to two retries only when opening the response returns
503. Respect its single bounded Retry-After value or stop. Check
deadlines before and after each read. A buffered read may span many
successful socket reads and overrun the deadline. Reject late data.
The socket timeout limits inactivity. The job timeout is separate.

Verify the response URL, status, declared length if supplied, total
bytes and content digest. An interrupted read, a redirect, a bad
length or a changed digest aborts the set. After the fifth transfer,
use the [same module][ref-open] to reopen each staged file. Check
its path, size and digest against the original pin.
Expose the new directory only after all five checks succeed. Work
on a single disposable runner. The separate Reactome source receipt
and the job status must also succeed before starting the reference.

Ten [reader tests][ref-tests] and six existing transport tests
passed locally. A refused third file advanced only on a successful
retry. All failed body and identity checks left the destination
absent. Overwriting the first file with different bytes of the same
length or truncating it during the fifth transfer passed the earlier
reader. The repair rejected both and removed the staging area.
The isolated Linux trial received all five original objects
and independently verified 121,086,183 bytes without a retry.
It removed the temporary originals after verification. Confirm
the same file identities in both hosted jobs before giving credit.
Both event filters now cover the two contracts, reader and test,
and all three direct imports. The previous filters omitted the
module supplying the digest and acceptance checks.

[ref-failed]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172198/job/162170991354
[ref-incomplete]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172198/job/162192063736
[ref-reader]: ../../../scripts/qualify_reference_inputs.py
[ref-tests]: ../../../scripts/tests/test_qualify_reference_inputs.py
[ref-open]: ../../../scripts/qualify_preprocessing.py

## Separate EN-07 receiving check

The [frozen design][design] has one fixed simulation. The [receipts][receipt]
identify both PR and main runs for PR 545 and PR 546. These are
repeat checks of one experiment. Counting them as independent replications
would overstate precision. All seven derived files match byte for byte.
Of the 23 inputs, only the assembly record and metadata vary. Keep the
earlier incomplete, failed and cancelled runs in their original records.

The [Rust receiver][receiver] already checked range, ordering, declared
tail probabilities and the zero and all-event endpoints. It could still
accept an incorrect interior confidence limit. On the PR 546 exchange,
move the lower limit for 99 of 128 up by 0.001 or the upper limit down by
0.001 in separate copies. Both changes preserve the neighbouring order
and bracket the observed proportion. Recompute each input manifest.
The previous executable returned success for both, altering the risk
and primary reports. The repaired executable rejects each copy, leaves
inputs intact and creates no new report. On the untouched exchange it
reproduces all seven outputs exactly.

For an interior count k of n and supplied limits L and U, verify the two
Clopper–Pearson equations directly. The probability of at least k events
under Binomial(n, L) and that of at least n − k failures under
Binomial(n, 1 − U) must each equal the prescribed single tail within
`1e-12`. Keep the analytic endpoints. Reflect probabilities above one
half and normalise successive binomial weights. This is a check on the
supplied R lookup for n of 128 or 512 only. It neither fits new intervals
nor changes the [R experiment][known].

An independent calculation treated each parsed binary64 limit as the
exact fraction a/b. It summed integer binomial masses over the shorter
tail with denominator b raised to n, taking the exact complement when
needed. Compare against 1/280 for the seven simultaneous primary
intervals, 1/40 for pointwise intervals and 1/80 for each of the two
discordant proportions in a paired contrast. All 3,840 nontrivial
equations and 12 fixed endpoints passed across 1,926 rows. The largest
absolute tail error was below `2.67e-14`.

A separate temporary test compiled the exact checking functions with
Rust 1.95.0, 1.97.1 and 1.100.1 on Linux x86-64. For every nontrivial
limit, move it a quarter of the way towards the nearer of the empirical
proportion and the next limit in that direction. Use the proportion at
the edge. Each compiler accepted all original rows and rejected all
3,840 individual edits. These function tests supplement the two full
executable checks.

### Interruptions and existing reports

The receiver reads each exchange once in a single-writer scratch
directory. Save original inputs separately. Reassemble a fresh directory
from those inputs for a retry. Keep earlier attempts for inspection.

We verified the seven original report hashes, then repeated the original
command in place on Linux with a 2,048-byte file limit. The second run
stopped on SIGXFSZ. It left only 737 bytes of the results and 2,048 of
the request table, alongside the old receipt. This local test used a copy
of the PR 546 synthetic input. It does not describe a hosted failure.

The revised [receiver][receiver] refuses to overwrite any of the seven
outputs or their seven `.pending` files. File and directory conflicts at
each location preserved all existing bytes in 28 tests. The same
interruption left both fragments in pending files and no final receipt.
Reusing either a finished or interrupted exchange failed. Retrying with
fresh inputs matched all seven original hashes.

The receiver finishes writing all files, then moves the receipt last.
An interruption during these moves may expose a subset of complete
files. Reject an incomplete set. Check the command status, every report
and the input digests. A complete diagnostic receipt can accompany a
numerical failure. Keep all such evidence. These checks do not cover
concurrent writers or recovery after power loss.

The local upload selection test used the workflow summary step with
the original bounds. It accepted one complete set. It selected the
interrupted write and seven simulated incomplete move states for
retention while marking all eight failed. It withheld a directory,
a 65-entry case and a case over 256 MiB. These tests exercise selection
only. They do not establish a hosted upload of the failure fixtures.

The [receipt][receipt] separates the provider ZIP, the 23-input checksum
manifest and the local inventory. To reproduce the last digest, add the
checksum of `sha256sums.txt` itself to the 23 entries. Sort all 24 by
file name. Hash the ASCII lines of lowercase SHA-256, two spaces, file
name and LF, including the last LF. Exclude generated outputs.

### Statistical decision

An independent recount checked the four layouts, planned cases, eleven
sets, original raw and adjusted values, received and diagnostic family
adjustments, 522 risk rows and ten paired contrasts. All 3,072 cases
ran. Of 552 original zero-count results, 161 differed from one and 59
exceeded one. Preserve them all. Recompute the received series with the
existing qualified zero-count rule. All 101,376 adjusted values matched
within `1e-12` and their decisions matched their own recomputations.

| Prespecified check | Events | Cases | Simultaneous interval | Decision |
| --- | ---: | ---: | ---: | --- |
| Balanced null | 2 | 512 | 0.017–1.878% | Met |
| Density null | 6 | 512 | 0.281–3.128% | Met |
| Shared null | 1 | 512 | 0.001–1.515% | Met |
| Combined null, threshold | 2 | 512 | 0.017–1.878% | Met |
| Combined null, top | 2 | 512 | 0.017–1.878% | Met |
| Strong, threshold | 99 | 128 | 66.003–86.411% | Inconclusive |
| Strong, top | 126 | 128 | 92.654–99.932% | Met |

All null upper limits satisfy 7.5%. The strong threshold interval spans
the 80% power floor. Retain the **inconclusive** result. The weak target
counts were 36 and 62 of 128 for threshold and top selection. All weak
and paired comparisons remain descriptive. Do not select a rule after
seeing these results.

The secondary recurrence returned 30,702 raw and 28,324 adjusted values
that differed at binary64 precision. Differences exceeded the frozen
tolerance for 10,968 raw and 9,125 adjusted values. The two groups share
5,571 case and set combinations. None of the 14,522 distinct outcomes
outside tolerance changed an adjusted decision. Preserve the separate
120 native comparison discrepancies. Retain the native method and the
existing production, downstream, scientific and performance holds.

[design]: ../../../conductor/tracks/t07-backend-qualification/performance-and-rust-plan.md#27-december--bounded-probe-aware-known-truth-experiment
[receipt]: known-truth.json
[receiver]: ../../../tools/sesame-rs/crates/meth-enrichment/examples/qualify_enrichment/known_truth.rs

## Time spent on the eight known-truth batches

The [original ceilings][rank-ceilings] apply to each job. The table
sums job seconds across concurrent runners. These totals describe the
work scheduled by GitHub. They cannot predict elapsed workflow time.
The eight assigned jobs ran on at most four runners together. Every
job kept its 384 cases and 4,224 outcomes. The families and repeat
attempts provide no additional independent trials.

| Run | Event | All jobs | Batches | Install | Native | Other |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [52385234303][timing-52385234303] | 545 PR | 12,928 | 9,839 | 6,883.39 | 2,433.81 | 521.80 |
| [52393851600][timing-52393851600] | 545 Main | 12,270 | 9,386 | 6,597.66 | 2,274.99 | 513.35 |
| [52402793967][timing-52402793967] | 546 PR | 12,305 | 9,677 | 6,749.36 | 2,415.79 | 511.85 |
| [52409918332][timing-52409918332] | 546 Main | 13,332 | 10,585 | 7,272.71 | 2,777.70 | 534.59 |
| [52418007518][timing-52418007518] | 547 PR | 13,220 | 10,206 | 7,065.48 | 2,605.03 | 535.49 |
| [52425172198][timing-52425172198] | 547 Main | 12,919 | 10,018 | 6,992.52 | 2,510.78 | 514.70 |

Each row includes the Rust, foundations and applicable native QC jobs.
For PR 546 the QC workflow did not run. Its events contain 18 jobs.
The other events have 19 jobs. Across the 112 successful jobs the
eight batches were the largest group on every event. They used
76.1% to 79.4% of the summed time. Enrichment and profiling ranked
second. The earlier [failed transfer][rank-fail] remains separate.
That 35-second job did no comparison. Its successful retry counts once.

For PR 547 on main use only [attempt two][rank-repeat] of the performance
workflow. The first attempt stopped at the third reference input.
Its eight batch jobs ran, but the missing anchor prevented a complete
exchange. Keep the first attempt and its costs separate. No files or
job times from it enter the paired figures.

Installing the reference took 68.7% to 70.3% of batch time. Installation
took longer than the native command in all 48 batches. Read the
`runtime--install-resource.txt` and `runtime--batch-resource.txt`
members of each diagnostics archive with the [GNU time parser][rank-time].
Verify the commands, batch index, status, container and tool digest.
Subtract the two wall times from the GitHub job duration. The remainder
includes image handling, packaging, uploads and clock rounding. Individual
RSS maxima cannot give simultaneous VM memory use.

Each batch container was limited to two CPUs. The configuration
set two build jobs and one thread for OpenMP and each declared BLAS
runtime. Live thread counts were unobserved. All 259 package records
matched by name, version and build. Equal package lists cannot verify
cached binaries. An executable cache would need an independent identity
check and measurements of storage, transfer and rebuild costs. Retain
the clean installs. Adding analytical threads cannot remove those installs.

Keeping the same uploads and running two batches in one job would
exceed the 12 MiB limit. Even the smallest pair needed 14,388,210 bytes.
Each event checked all 28 pairings against 12,582,912 bytes. Dropping
repeated files would change the 25-file batch contract. Keep the eight
separate archives, their assignment and the existing thread limits.
The measurements support this layout decision only. No performance,
scientific or production approval follows.

[rank-ceilings]: ../resource-counter-scope-2026-12-27/hosted.md#bounds-for-the-next-execution-of-these-definitions
[rank-time]: ../../../scripts/performance_profile.py
[rank-repeat]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172198/attempts/2
[rank-fail]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162035669762
[timing-52385234303]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234303
[timing-52393851600]: https://github.com/edithatogo/rare-venomics/actions/runs/52393851600
[timing-52402793967]: https://github.com/edithatogo/rare-venomics/actions/runs/52402793967
[timing-52409918332]: https://github.com/edithatogo/rare-venomics/actions/runs/52409918332
[timing-52418007518]: https://github.com/edithatogo/rare-venomics/actions/runs/52418007518
[timing-52425172198]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172198

### Verify mapping, bias and adjustment in the reference exchange

The [PR job][map-job-pr] and [repeat on main][map-job-main] for PR 547
used the same tree. Attempt one on main stopped during input transfer.
Use only the complete second attempt there. Check both ZIPs, each with
154 members. The [exporter][export], [Rust reader][map-rust] and diagnostic
checks supplied 36 identical tables across the two successful runs.
The comparisons below describe one synthetic HM450 exchange.

| Event | Attempt | Run | Job | Artifact |
| --- | ---: | ---: | ---: | ---: |
| PR | 1 | 52418007518 | 162146657183 | 18102143268 |
| Main | 2 | 52425172198 | 162192726902 | 18108126893 |

For EN-03, reconstruct the probe and gene order before comparing any
probability. Account for all 4,000 tested probes, 200 selected probes,
3,454 pairs, 2,906 genes and 180 selected genes. Retain all 866 unmapped
probes, including 30 selected ones. Preserve 282 probes with multiple
genes. Recount the 2,082,433 source memberships and retain the 8,997
sets with no eligible gene and all 15,995 tested sets. The independent
check starts at the native flattened annotation. It cannot verify a
new annotation, platform, feature restriction or replicate policy.

For EN-04, calculate inverse association counts and gene weights as
fractions. Keep the native stable tie order. Sum the integer tricube
kernel over the selected positions in each window and divide by the
corresponding sum for all positions present. Check fitted weights and
set odds against the reference. The largest differences in equivalent
counts, fitted weights and odds were below 2.23e-16, 6.94e-17 and
1.56e-15 respectively. Reversing the tied order changed 2,257 weights
beyond tolerance. Retain the [short-series and undefined-odds
controls][map-controls] and the original domain limits.

For EN-05, take the exact rational value of each supplied binary64
odds parameter. Compare the [backward decimal bounds][map-bounds]
against a separate forward count. Start each urn with 2^384 units of
mass. Round down both successors at each draw. Retire paths as soon
as their outcome is determined. At most one unit per split is lost.
Successful mass bounds the answer below. The initial mass less failed
mass bounds it above. Divide by 2^384.

All 11,132 zero thresholds give one. The 4,863 positive thresholds
required 3,015,774 splits and lost at most 8,190 units per term. All
forward intervals lay inside the 80-digit bounds, which used
22,864,831 updates. Independent controls checked 560 small cases
at three grid sizes and ten exact central sums. The largest upper
bound on absolute error for the Rust recurrence was below 1.795e-15.
This result concerns the recorded mathematical inputs.

The native comparison still fails. At the unchanged absolute or
relative tolerance of 1e-12 the recurrence differed from 1,474
received results and 120 finest direct results. The latter include
117 GO and three Reactome terms. Preserve every result and keep the
native implementation.

For EN-06, check raw and received BH separately for each complete
family. Retain 4,253 GO and 692 Reactome raw probabilities above one
in the diagnostic series. Every adjusted value in the complete
exchange was one. Omitting zero-hit terms before adjustment changed
all 4,863 remaining adjusted values, despite leaving the decisions
unchanged. Forty altered-input checks rejected an incorrect result
or a changed record. These comparisons give no approval for custom
families, participant inference, a speed claim or a new default.

[map-job-pr]: https://github.com/edithatogo/rare-venomics/actions/runs/52418007518/job/162146657183
[map-job-main]: https://github.com/edithatogo/rare-venomics/actions/runs/52425172198/job/162192726902
[map-rust]: ../../../tools/sesame-rs/crates/meth-enrichment/README.md
[map-bounds]: ../../../tools/sesame-rs/crates/meth-enrichment/README.md#complete-family-outward-interval-evidence
[map-controls]: ../../../tools/sesame-rs/crates/meth-enrichment/tests/qualification.rs
