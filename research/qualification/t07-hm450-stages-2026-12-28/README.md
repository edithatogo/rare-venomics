# Six-stage check for the HM450 technical pair

The comparison uses the single unrelated public reference pair already in the
[raw/Q contract](../../contracts/sesame-hm450-raw-q-v1.json). The pair is a
technical fixture. It cannot qualify a cohort, a production export, a device,
a performance target or a change of default. No participant inputs enter this
check.

## Fixed inputs and independent controls

The [stage supplement](../../contracts/sesame-hm450-stages-v1.json) adds five
annotation Git blob identities and two mask-table hashes to the raw/Q pins.
All seven input files retain their original SHA-256 and byte limits. The
expected internal barcode is the slide prefix in the pinned sample name.
Both channels must declare that same barcode. Keep all 486,427 ordered probes,
including controls and probes missing an address.

The prior [reference comparison](../t07-reference-2026-11-23/reference-evidence.json)
found zero mask bit differences across 24 tracks. The expected table hashes
were derived independently of the C decoder from the public R mask listed in
[the reference assets](../t07-reference-2026-11-23/reference-r-assets.json).
No R mask download is needed during replay. To reproduce the two hashes in a
temporary workspace, use the following procedure.

1. Verify the mask RDS, compressed ordering and mask index with the listed
   byte counts and SHA-256 values. Read the RDS as a named collection of
   probe ID sets using the reader versions in the supplement. Check for
   duplicates before converting each vector to a set.
2. Match the track names and order to the compressed-mask index. Reject any
   unknown IDs. Hash the unique probe IDs from the ordering file, each with
   a trailing LF. Require the original ordered hash and row count.
3. Write ASCII tab-separated rows in that order. The full header starts
   with `Probe_ID` and lists all 24 track names. Each row contains its probe
   ID and one `1` or `0` for membership in each track. The second table has
   columns `Probe_ID` and `Q`. Its bit is the union of the five Q tracks.
   Use LF after every line, including the last. This gives 28,720,594 and
   6,344,478 bytes respectively, with 29,504 set Q bits. Compare both hashes
   and lengths. Retain only the aggregate checks.

## Hosted comparison

The existing [foundations job](../../../.github/workflows/rare-disease-foundations.yml)
runs the original EPIC pair first. A separate invocation with `--hm450`
uses the same native builds and serial R library, a fresh scratch directory
and its own receipt. Both invocations share the 35-minute job limit.
The mask decoder must reproduce both frozen tables before any comparison.
The public technical files and per-probe results stay in runner temporary
storage. The new comparison is in `hm450/receipt.json`.

Compare C with R, C with Rust and R with Rust after each of raw, Q, QC, QCD,
QCDP and QCDPB. Preserve the prior exact-stage rules, absolute or relative
tolerance of 1e-12 elsewhere, exact ordered IDs, channels, missingness, masks
and all five numeric fields. Require complete coverage of all 18 files and
90 field summaries. The independent R reference requires two missing raw
values in each signal and beta column, 29,506 missing Q betas and 79,947
missing final betas. A changed reference, failed producer, omitted row or
mismatch cannot pass. A numerical pass alone grants no method approval.

Local checks use invented producer outcomes to distinguish failure, a
disagreement of one final beta, reference drift and a passing comparison.
The actual method decision requires independent review and receipt on the
protected pull request and its receiving commit. All previous failed runs
and the separate production, scientific and performance decisions stand.

## Pinned R source recovery

The [first PR 545 job][download-failed] stopped on HTTP 503 while
retrieving R sources. No source hash inventory or numerical comparison
was produced. The [retry][download-retry] passed with the same inputs.

The setup step now uses the [existing transfer checks][transfer] for
the same ten R scripts and the serial preprocessCore archive. Keep the
[manifest][sources], intake digest and exact source identities. The
archive still uses its direct GWDG mirror. Each source retains its
120-second wall limit across up to three attempts. Transient errors
allow one and then two seconds of backoff when time remains. A timer
also interrupts a stalled read. A Retry-After header stops the transfer.
Wrong content, a changed route or failed cleanup stops the run. Keep
the original HTTP status if closing the response also fails.

Inspect `source-transfers.json` for individual attempts. The log records
the fixed source URL, lengths, digests and failure categories. It
excludes response bodies. Require all eleven final identities in
`source-hashes.json` before building the serial library. After a
successful download step, verify them again even if a later step fails.
An incomplete transfer cannot start the comparison.

A local replay ran the workflow download and post-check scripts. All
eleven files matched 234,599 bytes in total. The post-check rejected a
one-byte change and both empty and shortened hash inventories. Both
steps read the same pinned list. Tests also rejected extra or duplicate
entries. Separate offline tests of the download step retained three
HTTP 503 attempts. A provider hold, HTTP 404 and a changed file each
stopped on the first attempt. Incomplete runs produced no final source
inventory. A local test shortened the deadline to two seconds and
stalled a read after twelve bytes. The timer interrupted it after
2.001 seconds. The test confirmed that the partial file was removed,
the attempt was logged and the prior signal handler was restored.
These checks give no credit for hosted numerical agreement.

[download-failed]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162035669762
[download-retry]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162038182559
[transfer]: ../../../scripts/tests/replay_technical_array_repair.py
[sources]: ../t07-reference-2026-11-23/reference-sources.json

## Review and limits

The independent methods reviewer checked the earlier missing counts and
the six-stage adapter calls. Rust receives the R-selected background list.
Agreement on these shared inputs cannot validate background selection
independently. Both the observed barcode and the full hosted run must still
be verified. The assurance reviewer checked all four package records and
flagged a gap in the two workflow filters. A source-manifest-only change
now triggers both events. The regression test rejected both earlier lists.
Further review found two setup faults. A reset during cleanup could
hide an HTTP error. The post-check could also accept a partial list.
Regression tests now exercise both cases, including an explicit hold
and HTTP 404 followed by a reset. No scientific, release or performance
decision follows from these checks.

## Hosted baseline before the HM450 check

[PR 545](https://github.com/edithatogo/rare-venomics/pull/545) added the
[host observer][observer]. Both events used tree `d3b675ecd596d8dedebdbbad0beb7aa8e7b993c3`.
GitHub checked out `a3ee63639c210ec8685a5558570c8010cdbcda63` for the pull request.
Protected main received `e6126fa911759a4f5007f4b313301ca869478b8b`.

The first [EPIC job][source-failure] stopped after 35 seconds. Its R
source request returned HTTP 503. The identity check then lacked
`source-hashes.json`. The job recorded 15 observations and a 10,428-byte
diagnostic archive. It ran no comparison. Keep that failed attempt
separate from the paired results below.

The [retry][source-retry] used the same checkout and pinned inputs.
The platform and integration jobs retained their first results. They
count once each. The retry adds no observation day.

[source-failure]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162035669762
[source-retry]: https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162038182559

The six runs supplied 38 successful jobs and 76 uploads. Match each
`T07_RESOURCE_V1` entry to the job, matrix member, checkout, run,
attempt and script digest. Use the [original ceilings][ceilings] for
each individual job. Sum all uploaded bytes in the job, including the
comparison receipts. Repeated loads give no extra independent trials.

| Run | Job | s | RAM GiB | Disk GiB | Total MiB | Samples | Max gap s | Flags |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| PR | [en07-contracts](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035668769) | 21 | 1.11 | 0.35 | 0.00 | 9 | 2.00 | none |
| PR | [enrichment-and-profiles](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893566) | 1505 | 8.63 | 8.78 | 10.57 | 749 | 2.00 | none |
| PR | [known-truth-batches (0)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893997) | 1121 | 4.42 | 7.55 | 6.87 | 556 | 2.00 | none |
| PR | [known-truth-batches (1)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893788) | 1127 | 4.33 | 7.55 | 6.86 | 560 | 2.00 | none |
| PR | [known-truth-batches (2)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893936) | 1424 | 4.37 | 7.55 | 6.87 | 711 | 2.00 | none |
| PR | [known-truth-batches (3)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893782) | 1052 | 4.48 | 7.55 | 6.87 | 521 | 2.00 | none |
| PR | [known-truth-batches (4)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893880) | 1352 | 4.38 | 7.55 | 6.87 | 673 | 2.00 | none |
| PR | [known-truth-batches (5)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893912) | 1415 | 4.56 | 7.55 | 6.87 | 705 | 2.00 | none |
| PR | [known-truth-batches (6)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893859) | 1047 | 4.44 | 7.56 | 6.86 | 522 | 2.00 | none |
| PR | [known-truth-batches (7)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035893908) | 1301 | 4.52 | 7.55 | 6.87 | 649 | 2.00 | none |
| PR | [known-truth-receiving](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162062051938) | 150 | 1.47 | 0.79 | 11.04 | 73 | 2.00 | none |
| PR | [native-methylaid-qc](https://github.com/edithatogo/rare-venomics/actions/runs/52385234347/job/162035667899) | 345 | 2.62 | 6.32 | 0.04 | 171 | 2.00 | none |
| PR | [platform-references](https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162035669194) | 170 | 1.83 | 1.99 | 0.02 | 83 | 2.00 | none |
| PR | [rust-portability (ubuntu-24.04, 1.100.1)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035668652) | 35 | 1.52 | 1.20 | 0.02 | 16 | 2.00 | none |
| PR | [rust-portability (ubuntu-24.04, 1.95.0)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035668835) | 40 | 1.37 | 1.59 | 0.02 | 16 | 2.00 | none |
| PR | [rust-portability (ubuntu-24.04-arm, 1.100.1)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035668759) | 35 | 1.61 | 1.11 | 0.02 | 16 | 2.00 | none |
| PR | [rust-portability (ubuntu-24.04-arm, 1.95.0)](https://github.com/edithatogo/rare-venomics/actions/runs/52385234303/job/162035668240) | 43 | 1.64 | 1.52 | 0.02 | 21 | 2.00 | none |
| PR | [sesame-repair-parity](https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162038182559) | 681 | 2.05 | 4.17 | 0.04 | 337 | 2.00 | none |
| PR | [synthetic-integration](https://github.com/edithatogo/rare-venomics/actions/runs/52385234613/job/162035669607) | 64 | 1.62 | 3.22 | 0.03 | 29 | 2.00 | none |
| main | [en07-contracts](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162064921761) | 21 | 1.05 | 0.35 | 0.00 | 9 | 2.00 | none |
| main | [enrichment-and-profiles](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135434) | 1365 | 8.65 | 8.78 | 10.57 | 681 | 2.00 | none |
| main | [known-truth-batches (0)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135564) | 1236 | 4.37 | 7.55 | 6.87 | 614 | 2.00 | none |
| main | [known-truth-batches (1)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135644) | 1104 | 4.52 | 7.55 | 6.86 | 551 | 2.00 | none |
| main | [known-truth-batches (2)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135652) | 1170 | 4.53 | 7.55 | 6.87 | 582 | 2.00 | none |
| main | [known-truth-batches (3)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135651) | 1220 | 4.43 | 7.55 | 6.87 | 607 | 2.00 | none |
| main | [known-truth-batches (4)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135597) | 1106 | 4.35 | 7.55 | 6.87 | 551 | 2.00 | none |
| main | [known-truth-batches (5)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135670) | 1237 | 4.48 | 7.55 | 6.87 | 617 | 2.00 | none |
| main | [known-truth-batches (6)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135618) | 1136 | 4.55 | 7.55 | 6.86 | 564 | 2.00 | none |
| main | [known-truth-batches (7)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162065135641) | 1177 | 4.81 | 7.55 | 6.87 | 586 | 2.00 | none |
| main | [known-truth-receiving](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162087354507) | 133 | 1.43 | 0.79 | 11.04 | 63 | 2.00 | none |
| main | [native-methylaid-qc](https://github.com/edithatogo/rare-venomics/actions/runs/52393851523/job/162064922451) | 305 | 2.69 | 6.32 | 0.04 | 149 | 2.00 | none |
| main | [platform-references](https://github.com/edithatogo/rare-venomics/actions/runs/52393851486/job/162064921465) | 132 | 1.79 | 1.99 | 0.02 | 63 | 2.00 | none |
| main | [rust-portability (ubuntu-24.04, 1.100.1)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162064922352) | 35 | 1.46 | 1.20 | 0.02 | 15 | 2.00 | none |
| main | [rust-portability (ubuntu-24.04, 1.95.0)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162064922147) | 34 | 1.49 | 1.59 | 0.02 | 16 | 2.00 | none |
| main | [rust-portability (ubuntu-24.04-arm, 1.100.1)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162064922291) | 31 | 1.62 | 1.11 | 0.02 | 14 | 2.00 | none |
| main | [rust-portability (ubuntu-24.04-arm, 1.95.0)](https://github.com/edithatogo/rare-venomics/actions/runs/52393851600/job/162064922240) | 40 | 1.63 | 1.52 | 0.02 | 20 | 2.00 | none |
| main | [sesame-repair-parity](https://github.com/edithatogo/rare-venomics/actions/runs/52393851486/job/162064922021) | 719 | 2.05 | 4.17 | 0.04 | 355 | 2.00 | none |
| main | [synthetic-integration](https://github.com/edithatogo/rare-venomics/actions/runs/52393851486/job/162064921948) | 69 | 1.81 | 3.22 | 0.03 | 32 | 2.00 | none |

The GitHub clock covers the job. The other time series start after
checkout and continue through upload. RAM is estimated use of the VM.
Disk is sampled growth in occupied root storage. The observer targets
two seconds. Gaps above four seconds or an unverified storage location
leave the affected resource observation open. Shorter peaks can escape
sampling. Flags use exact counts before rounding.

The EN07 receiving uploads used 11,580,740 bytes on the PR and
11,580,569 on main. The ceiling was 12,582,912 bytes.
The earlier oversized archives remain in the [protocol][observer].

The two EPIC jobs used 681 and 719 seconds out of 2,100.
These are observations of the original stages. Check all limits
again on the separate HM450 invocation. No performance decision
or general workload increase follows from these measurements.

[ceilings]: ../resource-counter-scope-2026-12-27/hosted.md#bounds-for-the-next-execution-of-these-definitions
[observer]: ../t07-hosted-job-usage-2026-12-28/protocol.md

## EPIC baseline from PR 540

Before this HM450 extension, the [resource accounting change][p06-change]
ran the EPIC and EPICv2 comparison on tree `758bac0edba41ebccb65eac0637f0d58fea35a86`.
The PR checkout was `66e10d3af58d5d50269775c3a7b5985495bff24f`. Main received
`e2fc0e2e2cb3463f63ad60640ef7339d361c3a92`. Both succeeded on attempt 1.

| Run | Archive ID | SHA-256 of the aggregate archive |
| --- | --- | --- |
| [pull_request](https://github.com/edithatogo/rare-venomics/actions/runs/52329019189) | `18064363890` | `1dad9b12a66b04de2da3c2019027b993cca62dc7155ee56e265bb3e45f0fee2c` |
| [push](https://github.com/edithatogo/rare-venomics/actions/runs/52338431359) | `18067404722` | `3128c9eac5561da827b8133439e272870702a47041f35e17f3fa4981f8358eef` |

The [frozen baseline][p06-profile] comes from runs 52144758021 and
52150970644. Each new receipt matched all 36 stage file identities
(2,697,612,316 bytes), the command outputs and the 180 field summaries
across 162,381,870 numeric comparisons. Recounting each field gave the
same 139,092,804 finite pairs and 23,289,066 pairs with both values
missing. All 64,952,748 channel and mask checks passed. The digest over the fixed
technical fields in each receipt was
`6b9f86d77f5532cbdd08a4c6c20de73101a08b0f84b454750fcf659579e0ae42`.
The review used the aggregate receipts and retained no probe values.

The [receiver protocol][p06-protocol] binds the original and changed
implementations. Schema 2 distinguishes process and waited child
measurements. Instrumentation was active during comparison. These two
checks establish output agreement only. The four unstable timing blocks,
earlier failures, independent timing requirement and rollout holds stand.
The HM450 results require their own review.

[p06-change]: https://github.com/edithatogo/rare-venomics/pull/540
[p06-profile]: ../resource-counter-scope-2026-12-27/receiver-profile.json
[p06-protocol]: ../resource-counter-scope-2026-12-27/receiver-protocol.json
