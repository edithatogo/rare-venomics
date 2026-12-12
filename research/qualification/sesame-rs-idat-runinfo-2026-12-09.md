# SRS-01 — full RunInfo representation

9 December 2026. Follow [SeSAMe.rs reader
conformance](sesame-rs-idat-conformance-2026-12-09.md), [metadata
qualification](sesame-rs-idat-metadata-2026-12-09.md) and the [shared workspace
contract](../contracts/sesame-rs-workspace.md). #175 first shared-data member
passes actual premerge tests and merged, with
[receipt](sesame-rs-meth-types-premerge-2026-12-09.json). Its actual receiving
evidence is separate.

## Observed gap and bounded decision

The #174 actual receiving metadata readout exposes two legacy pairs per invented
fixture: (t1, scan), (p1, c1). The independent [illuminaio reader at
ee4950a9](https://github.com/HenrikBengtsson/illuminaio/blob/ee4950a9d30d6687f394eae61c3c552554678404/R/readIDAT_nonenc.R)
defines five columns: RunTime, BlockType, BlockPars, BlockCode, CodeVersion. The
original fixture records (two rows of five strings) are independent known
answers. The actual R SeSAMe does not expose those fields on the fixtures; C
remains numeric-only. Cyanea exact pin is
5d39b14357064efcfb918b1192e2f26d28b81ece, Apache-2.0 licence at blob
8fe78a63bc1ca0b2b88c370eeed1d85341eb370f. Preserve upstream licence and existing
legacy readout rather than silently relabel the pairs as complete records.

The [test-only comparator](../../scripts/tests/srs01_cyanea_runinfo.rs) is
authored before the correction. The already observed legacy mismatch is the RED
evidence; the new native comparator has not run locally. [Isolated source
patch](../../scripts/tests/srs01_cyanea_runinfo.patch) adds an optional
five-string record vector alongside the legacy field, reads from the actual
RunInfo field span and existing checked continuation-length decoder,
distinguishes absent versus present-empty, and rejects incomplete/ambiguous
record parsing. This is not general IDAT validation. Retain lossy UTF-8
behaviour of the prior helper; only ASCII known answers qualified. No assertion
about valid trailing padding or full metadata policy. The existing legacy pair
values are retained, never treated as complete records. This small duplication
is an experimental compatibility bridge, not a commitment to repeat metadata
parsing in the final meth-io implementation.

The existing [native diagnostic
workflow](../../.github/workflows/srs01-reader-diagnostics.yml) preserves the
before result, creates a new invented zero-record fixture without changing the
original corpus, applies the exact patch only after verifying the prior
two-patch source identity, executes full-record, empty/absent and numeric known
answers, and rechecks all ten valid plain inputs, all 120 directory orders and
prior Barcode/legacy outputs. Exact input, source, patch and output receipts are
retained. No new runtime dependency, actual upstream write or scientific
acceptance. Local Rust unavailable; require actual native result, all existing
Strict/provider checks and independent review. Do not claim full RunInfo
acceptance before native execution; general field validation, invalid UTF-8,
gzip, pairing, real-array and production meth-io remain separate.

## Remaining order

Use this evidence to decide the narrowest reuse boundary for meth-io, then
qualify required fields and paired identity, gzip and an eligible unrelated
real-array comparator. Keep the checked shared data member separate; add faer
only with a reviewed resolved dependency closure and pointer/value tests. No new
statistical solver, dependency graph or clinical admission.
