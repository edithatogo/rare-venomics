# SRS-01 — first executable invented IDAT conformance corpus

9 December 2026. First bounded implementation/qualification increment under
[SeSAMe.rs](../sesame-rs-roadmap.md) and the [direct comparator
plan](sesame-rs-comparators-2026-12-09.json). This is a test-only fixture
generator and independent byte-level known-answer tests, not a new parser, Rust
crate, native comparator run, or scientific acceptance. Use existing Strict
harness discovery. No new runtime or test dependency, real arrays, source
redistribution, or new scientific milestone.

## Exact scope

- 24 deliberately tiny invented IDAT v3 objects, 11 numeric-accept cases (three
  ordered addresses per file), 13 defensive-policy reject cases; 3270 total
  generated payload bytes including one gzip member.
- Integer edge values (including 0 and uint16 max), directory permutation while
  physical count-field order stays first, plain/gzip equality, metadata lengths
  127/128/255/256 and two five-field RunInfo records.
- Actual wire mutations: malformed magic/header/version, missing SD, duplicate
  mean field, negative/past-end/header offsets, overlapping fields, truncated
  beads, zero or implausibly large count, duplicate address. These are
  prospective SeSAMe.rs validation requirements, not assertions that every
  predecessor rejects them.
- Three explicit paired-file cases (correct pair, same addresses in different
  order, wrong addresses). Individual numeric-file validity does not confer
  paired identity. Never silently re-order the proposed default contract.
- A new output directory only, deterministic case manifest, SHA-256 and byte
  counts, no overwrite, no fabricated measured rows for malformed inputs. All
  identifiers and measurements invented.

The generator uses independently selected integer known answers and documented
binary layout from [C reader at
f6713747](https://github.com/zhou-lab/sesame/blob/f6713747181764e0b7a97b64c3c0d52ab9d82703/src/idat.c)
and [illuminaio reference at
ee4950a9](https://github.com/HenrikBengtsson/illuminaio/blob/ee4950a9d30d6687f394eae61c3c552554678404/R/readIDAT_nonenc.R).
No source copied. C public API intentionally skips metadata; numeric agreement
and full metadata agreement are different tests. The prior [Cyanea source
audit](rust-backend-search-2026-11-22.md) pin
5d39b14357064efcfb918b1192e2f26d28b81ece remains a reuse candidate: directory
order, invalid offsets, mandatory arrays, variable-length strings and RunInfo
findings are not yet executed failures. Reuse it before writing a new reader.
Use actual C idat-dump and R readIDAT known-answer comparison next, then
unmodified pinned Cyanea with a minimal test-only Rust adapter. Run malformed
cases with bounded process resource/time limits; do not expose an unbounded
allocation challenge to R. Report native error, crash, timeout, unsupported
metadata, accepted incomplete output, wrong result, and unexpected acceptance
separately; preserve exact full rows and no implicit fallback. No raw-array
GPU/TPU.

## Actual development evidence

Test-first: written independent byte-level test file before generator. Actual
first local unittest discovery exited nonzero with ModuleNotFoundError (module
absent). Implemented fixture generator; five focused tests passed. Added
independent negative wire-mutation assertions and deterministic fixed-mtime,
stored-compression gzip fixture; final six tests passed in 0.007 s using Python
3.13.5. Actual local commands from an isolated directory:

```sh
python -m unittest discover -s scripts/tests -p test_idat_conformance_cases.py \
  -v
python scripts/tests/idat_conformance_cases.py /path/to/new-corpus
```

The final local generated manifest SHA-256 is
08822ce72111b455886b2f4885e705a669e8350cd881f7e4e6c7a21ce0095f45 (local
Python/gzip environment; do not assume compressed bytes across arbitrary library
versions). Generator exact Git blob 23b97e414fd7fe826531434a20c580a7b8fa3e6e /
SHA-256 09c2ac08b201a9d0ec33e734f433dfe8c409751acfec9f7ae5e3c723095d9235; test
exact Git blob 5cd44c4ef63a763016de64558259cf46b69ae0a4 / SHA-256
6360ff4393db78bd392e8bccb19c7deb277c26db2325d4cf00068a8158651abc. Six tests
cover numeric rows, metadata boundaries, explicit rejection dispositions,
independently checked malformed wire bytes, pair identity differences,
deterministic manifest and no-overwrite. Reuse these immutable inputs for later
direct native comparisons.

Local pinned full checkout/toolchain, Ruff, Rust, and R are unavailable;
registry DNS unresolved and no connected Desktop Commander device. No actual
Rust/FFI/faer/Arrow build, native C or R reader comparison, real IDAT, weighted
fit, accelerator, clinical QC, or scientific admission is claimed. Hosted
exact-head Strict/native-hook/privacy/dependency/Codecov and independent review
required before receiving this bounded fixture increment; actual reader
conformance separate. First native contract and storage/workspace work remain
open, no new dependency or new solver. T07 retains the existing comparator
sequence, T01/T09 source/rights and preservation, limma LM02 producer. No
changes to other writers' branches, existing graph, workflow or publisher.
Retain future cleared outputs via existing trusted publication route only after
exact manifest review.

## 9 December — actual local C numeric diagnostic and repeatable hosted comparisons

The independently regenerated 24-fixture corpus matches the prior manifest
SHA-256 exactly. The exact upstream C idat.c and util.c blobs were independently
checked against the pinned Git revision, then compiled locally without modifying
either translation unit, using minimal local declarations matching the public
numeric ABI (not the complete upstream header build). Actual GCC
14.2.0/C11/O2/zlib 1.3.1, Python 3.13.5, bounded local child processes. The
[normalized actual receipt](sesame-rs-idat-local-c-2026-12-09.json) records
source, adapter/test and corpus identities and all case dispositions: 11/11
valid numeric inputs and 33 exact ordered rows matched, 9/13 prospective
malformed-policy cases rejected, four accepted despite the stricter proposed
validation policy. This is a defensive format-contract diagnostic on invented
data, not a finding of exploitability, a native parser acceptance, a performance
benchmark or biological evidence. Individual files do not establish pair
identity or metadata fidelity. No third-party source copied into Git.

Added the independently exercised [comparison
driver](../../scripts/tests/idat_reader_compare.py), [six diagnostic
tests](../../scripts/tests/test_idat_reader_compare.py), and [C API
adapter](../../scripts/tests/srs01_c_dump.c). Actual local TDD first missing
module RED then six GREEN; extra incomplete-output status test RED then final
six GREEN, 0.733 s. Repeat actual C diagnostic matches initial result; launch
failure, process signal, timeout, incomplete output, mismatch and prospective
unexpected acceptance are distinct. Hashes and observed status retained; no real
data or unbounded input. The new [scoped hosted
workflow](../../.github/workflows/srs01-reader-diagnostics.yml) stages exact
upstream C public headers/reader build and separate pinned R and Cyanea positive
numeric comparisons; R avoids malformed inputs, Cyanea limits to valid
uncompressed files, skips explicit. R uses already selected isolated
Bioconductor image and exact package versions; Cyanea uses its unmodified pinned
source and lock with a test-only adapter, no dependency installed into Atlas.
All three lanes use the same pinned Python fixture generator and bounded
outputs; compare actual corpus hashes across lanes. Local R/Rust/Docker
unavailable; no hosted outcomes claimed before actual run. No full metadata/pair
comparison or Rust parser acceptance yet. Existing active #161 remains separate
QCDPB owner. Fresh exact-head hook, full Strict, provider checks, independent
review and actual specialized evidence before receiving.

The refreshed fixture-only Strict 48182955624 failed only rust-advisories: the
existing three Serde 1.0.229 lock entries were yanked after earlier
qualification. Preserved actual failed ZIP 16228730945 SHA256
7b8cb229775d2cad9ae4877e69c7501b64374798d4536be6dfe03da78490e154. All other 33
checks including harness passed. Separate #173 repairs the lock without
weakening the gate. Do not merge this candidate until dependency repair receives
and this exact base/head is requalified. No science gate changed.

## 9 December — hosted three-way receiving diagnostic

Bounded directory-order repair.

The [normalized independently rechecked
receipt](sesame-rs-idat-hosted-2026-12-09.json) records actual run 48185347857
at candidate f73df3be22ca46b343adfb1872b4472030237663. All three archives
matched provider size/SHA256, unique member names and CRC; all 24 fixture bytes
and executed output/stderr hashes were checked against their own receipts.
Shared exact manifest SHA256
08822ce72111b455886b2f4885e705a669e8350cd881f7e4e6c7a21ce0095f45. C with actual
upstream headers and R each match 11/11 valid numeric fixtures. C reproduces
9/13 strict malformed-policy rejections and four acceptances. R executes no
malformed cases. Cyanea with its unmodified exact source and lock matches 9/10
valid plain fixtures; the reversed directory rejects with "no intensity data
found". Its gzip and malformed cases are explicitly unrun. No metadata, actual
channel pairing, real array, full preprocessing or scientific acceptance.

The actual defect is count-dependent numeric fields processed before field 1000.
Reuse the smallest isolated correction: stable sort of the existing directory
offsets to process the count before dependent arrays. No source bytes or sample
order are changed. The
[patch](../../scripts/tests/srs01_cyanea_directory_order.patch) is applied only
to an isolated pinned upstream checkout, after recording the unmodified outcome.
Existing upstream licence remains applicable; no new upstream fork or dependency
adoption. The [independent permutation
driver](../../scripts/tests/idat_directory_matrix.py) enumerates all 5! = 120
directory orders of the same invented five-field payload and uses the existing
bounded comparison driver. Test-first missing-module RED and two local
independent known-answer tests GREEN (Python 3.13.5); exact local source/test
blobs recorded. Before correction must reproduce the full reversal rejection and
retain every actual case outcome. After correction must match all 120 and all
ten original valid plain fixtures. The native repair has not yet run. Metadata
semantics, required-field/offset/duplicate policy, gzip and actual channel
pairing remain separate validation work. This is not qualification of a
production reader or a claim of a security vulnerability.

Strict 48185347594 actually failed python-format and existing Serde yanks; all
328 harness and 90 publisher tests passed. Preserve failed ZIP 16229197437 and
exact source/diagnostic hashes. #173 received current main
d94bda0db910832768560defd40606841495f954 with actual locked audit and receiving
48193189210; refresh from that exact base, preserve original candidate ancestry
and fixture/test bytes, split the long manifest-digest expression without
changing its inputs. Fresh full installed-hook/Strict/provider, exact-head
review and specialized actual before/after evidence required. No data admission
or new numerical core.
