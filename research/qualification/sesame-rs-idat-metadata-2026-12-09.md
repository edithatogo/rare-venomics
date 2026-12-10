# SRS-01 — metadata fidelity after directory-order repair

9 December 2026. Follow the [existing reader
qualification](sesame-rs-idat-conformance-2026-12-09.md), [SeSAMe.rs
roadmap](../sesame-rs-roadmap.md) and [workspace
contract](../contracts/sesame-rs-workspace.md). The [observed directory-order
receipt](sesame-rs-idat-directory-order-receiving-2026-12-09.json) retains
actual independently checked #171 premerge outcomes. The exact tested tree is
now merged; actual receiving checks are separate. This increment is a narrow
test and experimental metadata patch, not production reader adoption.

## Test-first metadata decision

The existing independent corpus contains four ASCII Barcode lengths
127/128/255/256 and two five-field RunInfo records per metadata fixture. Pinned
C IDAT reader intentionally exposes numeric data only; do not label missing
metadata as a numerical mismatch or metadata acceptance. Observe exactly what
pinned R SeSAMe returns. Existing Cyanea exposes Barcode as a string and RunInfo
as a vector of two-string pairs. Its length helper reads one byte and uses lossy
UTF-8. This source observation predicts one exact Barcode out of four, three
mismatches. It does not yet establish actual metadata output. The five-field
records cannot be represented by the current pair API without a distinct
versioned contract.

The [Rust diagnostic](../../scripts/tests/srs01_cyanea_metadata.rs) checks all
numeric vectors against the same independent fixtures and emits exact
hex-encoded observed metadata, with full RunInfo explicitly unsupported. Execute
the same Barcode assertion on the count-first corrected exact source first
(expected exit 1, RED). Apply [the narrow length-prefix
patch](../../scripts/tests/srs01_cyanea_string_length.patch) only in the
existing isolated upstream checkout. Decode 7-bit continuation lengths with
checked bounds/arithmetic, retaining the existing lossy UTF-8 policy. Rebuild
with the same upstream lock and rerun (expected 4/4 exact, GREEN); compare the
actual TSV against independent manifest known answers. R
[readout](../../scripts/tests/srs01_r_metadata.R) separately distinguishes
absent, unsupported-shape and observed fields. Do not fabricate missing values
or silently infer metadata equivalence.

Recheck the ten valid plain numeric fixtures and all 120 directory orders after
the metadata patch. Preserve both actual failures and successes, exact
source/patch/binary identity, and field-level records. Do not claim malformed
metadata handling, invalid UTF-8 recovery, per-field bounds, five-field RunInfo,
gzip, channel pairing or real-array acceptance from four valid ASCII strings. No
new dependency or upstream repository write. A subsequent increment must address
metadata span validation, required/duplicate fields, complete RunInfo records,
and strict pairing/gzip; then implement the selected reader and shared borrowed
Rust data contract. No new scientific dependency or method gate change.

## Execution state

Local Rust and R unavailable; actual native RED/GREEN and R readout pending
hosted execution. No local native tests claimed. The existing [scoped native
diagnostic](../../.github/workflows/srs01-reader-diagnostics.yml) reuses exact
source and provider pins; the four prior known-answer metadata fixtures are not
regenerated with new values. Maintain existing locked build, native-hook,
Strict, coverage, independent review and receiving checks. All data invented; no
model, GPU/TPU, human data, scientific admission or publication.
