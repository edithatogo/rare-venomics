# Readback checks for the public GSE299394 release

The [original qualification](README.md#query-and-verify-the-public-release)
records the checks available at the time. This update describes the
[revised verifier](receive.py) and [offline tests](test_receive.py).
Keep each historical receipt with the checkout that produced it.

## Check the technical records

Before the workflow uploads the plan, the verifier compares its
methylation entry with the pinned publication receipt. It checks all
eight object identities and requires a four-byte HTTP 206 response
with the expected range. DuckDB reads up to 18 sample records to
detect extra rows.
Exactly 17 must match, in any row order. The nine fields and types,
uppercase accession, full source digest, distinct file-local IDs, GPL21145
and verified header-key status must agree with the source contract.
Tissue, condition and batch remain null.

Column 1 is the probe key. In one-based positions, the 17 ordered pairs
run from `[2, 19]` through `[18, 35]`. Each ID suffix identifies the first
position. Swapping two second positions preserves the count and all 34
column numbers. The grouped query alone cannot detect this error. The
reader checks every stored pair. Replaying the original conversion is
needed to compare the pairs with the source headers and values.
These are technical relationships within a file. They establish no
participant identities or biological linkage.

## Keep the readback evidence separate

The reader uses four revision-pinned `hf://` addresses. It repeats the
publisher's grouped query on three tables through a separate client.
It checks the fourth address separately, comparing the full 50-row
index with the reviewed file metadata.

Earlier runs checked only the sample count, dataset and source keys
in the sample step. The original full-byte readback remains separate.
This note adds no release, participant data, access rights or
scientific admission.
