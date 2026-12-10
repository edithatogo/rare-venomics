# T07 — receive the full native HM450 technical QC export

5 December 2026; starting main `2ee264fe9891730b30703ff68e2991f44d17ed75`.
Refs [issue #15](https://github.com/edithatogo/rare-venomics/issues/15),
[PR #55 receiving evidence](t07-native-named-receiving-2026-11-29.json),
[the selected native
method](../../conductor/tracks/t07-backend-qualification/selected-contract.md)
and [the same-platform-first decision](t02-replication-route-2026-12-05.md).

## Bounded implementation

Reuse the already accepted native SeSAMe 1.28.1 QC export and fixed
HM450 denominator instead of implementing another raw IDAT reader,
mask engine or normalization method. The new
[receiver](../../scripts/native_qc_receive.py) uses the existing
qualify_preprocessing.beta_value/checked_file and qualify_limma.require
helpers. It checks both named legacy/corrected fields from the actual
seven-column compressed export, checks complete fixed-denominator
membership (canonical CpG IDs, sorted unique denominator, all export
IDs unique), rejects invalid numeric/mask tokens and nonmissing masked
beta, and conserves the original eligible gain/loss accounting. The
two materialized input pins are checked before and after parsing;
the declared inputs must remain stable. Receipt counts must match
the independently supplied native count oracle exactly. It does not
infer the oracle's provenance from a successful comparison, authenticate
an untrusted filesystem, independently recalculate native pOOBAH/noob
or claim to verify every possible production QC reason. The full raw
bead/processing-mask attribution and underlying unmasked beta remain
owned by the native source contract.

The candidate 95% rule is an integer comparison against the same
fixed denominator; even a passing candidate fraction cannot set
sample-policy or scientific admission true. No actual cohort, IDAT
processing, clinical M-value matrix, design fit or inference.

## Actual input receipt

Downloaded the previously admitted unrelated technical and synthetic
artifact 15303996739 from
[receiving run
46244370477](https://github.com/edithatogo/rare-venomics/actions/runs/46244370477)
on `1a91b6568cdc63edfc27141c61b5e72d21571413`. Actual archive
39441568 bytes and SHA-256
`393dfe4d6574e3c15cc04600f24ba49edbf745ad58fd571c83b1bf9b6a0aaeaf`
match its provider metadata; 88 unique members and all ZIP CRCs passed
independent checking. Only the existing unrelated technical QC
members were consumed, not a patient or disease cohort.

1. Exact member: technical-cohort-qc-denominator.txt

   Bytes: 4498626

   SHA-256: `1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366`

2. Exact member: technical-control-correction-probes.tsv.gz

   Bytes: 14101677

   SHA-256: `44d41359cfe6fceecb017348938e9e184987ace798b8dd9b59a2756d5aa5b728`

3. Exact member: technical-cohort-qc-denominator.tsv (independent native
   summary)

   Bytes: 459

   SHA-256: `4e30431224757ad09e91f88001d2ae8f4af76edcd11eb89bd4b8c4ce7fab35eb`

4. Exact member: technical-control-correction-summary.tsv (independent native
   summary)

   Bytes: 668

   SHA-256: `b48efb70611335d70b2d5bafece61daf196ffd355642bbcafb83ad8731b072ce`

| Native independent count | Received result |
| --- | ---: |
| Full manifest rows | 486427 |
| Fixed denominator | 408966 |
| Legacy valid | 366308 |
| Corrected valid | 366397 |
| Gained | 89 |
| Lost | 0 |

Actual isolated Python 3.13.5 full-sized receiver replay: 2.967 s,
215650304-byte process peak RSS. Final formatting-only source changes
and deterministic test gzip fixtures were retested. The final exact
workflow inline Python was parsed from its YAML, compiled and executed
against the same downloaded archive using the four required fields
reconstructed from the existing native receipt: all six counts match,
2.693 s and 216047616-byte peak RSS (Linux development container).
No actual GitHub runner identity is inferred from this local result.
The corrected fraction is 0.8959106625000611, the original 95% candidate
does not pass; the sample/control policy remains unaccepted.

## Actual local tests and hosted acceptance

Initial discovery of the six focused new tests failed because the
receiving module was absent. After implementation and final formatting,
all six tests passed under standard unittest discovery with PYTHONPATH
unset, 44/44 statements and 4/4 branch outcomes in the complete new
receiver (Python 3.13.5, coverage.py 7.13.3). The isolated local
development directory used exact extracted require/digest and
checked_file/beta_value helper definitions from repository blobs
`54a99aa0acad4b2f64b67961b6bc43b7a6146b5f` and
`1a5e14d83f3e20355a29f4cfa949c45ed5de7065`; not a full repository
checkout or pinned-toolchain result. Network DNS, native R, Rust and
Ruff were unavailable locally. The candidate's exact locally tested
Git blobs are `4269d23afef71ab63420ca7d9cc104d25f4fac80`
(receiver), `831d155f0e44bdcb06bb17e3c3dddb7fc33bed93` (tests),
and `6dc9db5e2ad0d265419037a2e8bd6e25e39a02e6` (workflow).
Negative fixtures cover stale pins, empty/malformed/reordered/duplicate
denominator, incomplete/duplicate/malformed export, incorrect schema,
out-of-range/nonfinite values, unknown mask, nonmissing masked beta
and wrong independent counts. Permuting export rows preserves counts;
a synthetic threshold pass still grants no admission.

The [bounded replay
workflow](../../.github/workflows/native-qc-export-replay.yml)
uses the existing read-only authenticated artifact-download pattern,
free standard Ubuntu runner and pinned uv/Python. Its fixed artifact
expires **13 December 2026 at 09:08:57 UTC**. This is a bounded
qualification lane, not an evergreen prerequisite; only its own file
changes trigger PR/main execution, plus explicit manual main runs.
Do not add the expiring archive to strict CI or branch protection.
After expiry, if an actual new receiving qualification is required,
obtain the next independently qualified native source/export receipt
and review new pins; do not silently substitute another archive.
Only two exact named members are materialized temporarily, and only
the aggregate JSON receipt is uploaded. No new R execution, model
download, clinical-data handling, paid runner or source publication.
Actual new-head hosted replay, native-hook/full strict/privacy/
dependency/provider and independent review, then receiving-main
evidence, remain required.

## Remaining production boundary

This removes the uncertainty about ingesting a full-sized existing
technical QC export and checking its fixed denominator. It does not
qualify the raw-cohort preprocessing/export path, full-sized multi-sample
M/design exchange, chosen clinical QC threshold/control ranges,
biological independence, covariate admission, institutional decision
or N1. Next reuse the native method and the existing named consumer
only for a concrete justified technical input/output contract, with
approved inputs and independent evidence. No clinical source admission
and no scientific status change. T06 remains deferred.

## 5 December — bounded receiving completed

[PR #102](https://github.com/edithatogo/rare-venomics/pull/102) merged at
`f275332226d85166a696ba4b3316353183d5f45a`, exact tree
`5f96ecb0a77b6a92ee9156611fb775ae8332ceac`. The actual
[main strict run
47503269695](https://github.com/edithatogo/rare-venomics/actions/runs/47503269695)
artifact 15925742879 (258516 bytes, SHA-256
`bd5a6a34368ce99954fed1691d77a8cfed2698f395f022a39a8e4509162250b8`)
was downloaded and independently verified: 50 unique CRC-valid members,
34/34 full strict checks, 186 harness tests, 44/44 changed executable
lines and clean main. The [receiving workload run
47503269685](https://github.com/edithatogo/rare-venomics/actions/runs/47503269685)
artifact 15925591475 (704 bytes, SHA-256
`7fbd6c26f03e5bf833b094bf4d374892f15c75a83b30869c5b7fc0a8c64bd8d1`)
has one CRC-valid JSON member at the exact receiving revision;
all six counts and original archive/member hashes reproduced,
1.921 s, 149626880-byte peak process RSS, Python 3.15.2.
Close the bounded independent technical QC file-receiving increment,
not raw-cohort preprocessing or the sample policy. The original
95% candidate remains unmet. The finite-life archive replay is not
an evergreen CI prerequisite. See the [accepted combined
archive](../../conductor/archive/t07_qc_named_scale_20261205/index.md).
