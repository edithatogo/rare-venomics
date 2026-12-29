# Checking the two release metadata files

A valid Croissant document can describe a different release. The
[offline exporter][exporter] now reads back both outputs after writing.
Its read-only mode reconstructs both files from the reviewed plan,
manifests and input receipt, then compares the bytes. The
[validation record][record] separates the external reader, repository
checks and historical source evidence.

## Checking an existing export

Run the reviewed exporter from its own checkout. The historical
revisions predate `--check`. Set `SOURCE_CHECKOUT` to the separate
directory containing the plan and registered manifests at the receipt's
source revision. Verify them and the inventory with the
[receiving procedure][existing]. Use absolute paths for these directories.
The exporter digest is `export_replay.script_sha256` in the record.

For a new export use `--out "$DESTINATION"`. To check that directory
later, run the following from the checkout with the reviewed exporter.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/assurance_metadata.py --root "$SOURCE_CHECKOUT" \
  --receipt "$ARCHIVE/inventory.json" --check "$DESTINATION"
```

The two modes are mutually exclusive. The directory must contain only
`release-inventory.json` and `croissant.json`. Keep notes and receipts
outside it. The check rejects a linked directory, a linked member, a
missing or extra entry and any byte difference, including line endings.
It leaves a failed export unchanged. Retain that directory and use a
fresh one for a new export. Zero exit status covers the local comparison
only. A caller still needs to authenticate the provider receipts.

## What the hosted inventories showed

The 17 archived inventories through [PR 544][pr] all carried a complete
inventory status. The first nine covered 51, 51, 53, 54, 56, 59, 62, 65
and 66 of 67 releases. Each had at least one unavailable member. None
produced an export. The eight complete inventories each produced a
pair that passed readback. All 16 other receipts failed against the
first complete pair, which remained unchanged.

The two original files from [run 52283698360, attempt 2][full] also
matched. The new checks rejected each of the 536 changed field values
in each file separately and in both together. Ten additional cases
covered empty or truncated files, trailing space, CRLF and an extra
field. This gives 1,618 rejected changes.

## Replaying the historical sources

The separate-directory run checked the plan and every registered
manifest from Git before each invocation. It covered the same 17
receipts and [four older inventories][older] with 30, 34, 51 and 51
releases. The four older pairs matched the recorded output hashes.
All four checks against the later 67-release plan failed.

The first count assumed one source revision per receipt. Two pairs of
runs shared a commit. The corrected count is 21 distinct inventories
from 19 revisions, with 1,305 manifest comparisons. Twelve exports
matched and nine stayed withheld. These include the 17 checks above.

## Independent reader

Use CPython 3.12.16 and the 37 [observed package versions][versions],
including `mlcroissant` 1.1.1, in an isolated environment. Keep network
transport disabled during the read. The reader loaded only inline records.
It made zero network requests and opened no study payloads.

| Document | Rows | Fields | Changed values | Strict BioCroissant |
| --- | ---: | ---: | ---: | --- |
| [34 releases][old] | 34 | 8 | 272 | Seven gaps |
| 67 releases from the full run | 67 | 8 | 536 | Seven gaps |
| [GSE299394 table identities][cell] | 3 | 3 | 9 | Passed |

For each document, construct `mlcroissant.Dataset(jsonld=document)`.
Read the single record set with `dataset.records(record_set=name)`.
Use `releases` for the inventories and `tables` for the cell-line record.
Compare the ordered records and `dataset.metadata.to_json()` separately
against the original inline data and the whole document. Compare JSON
types as well as values. For the recorded hashes, serialize UTF-8 JSON
with sorted keys, compact separators, ASCII escaping and no final LF.

Both comparisons matched for the original documents. Sort the pipeline entries
by release ID for the manifest join. The first attempt used execution order
and stopped on a mismatch. The registered order and source records
remain unchanged. The manifest URLs retain the [historical GitHub
alias][alias]. It still resolves to repository ID 1467227964.

The external reader rejected missing and extra columns in the first and
last row of each document. It accepted all 817 individual changes that
kept the field types. The separate source comparison rejected all 817.
For each integer, add one. For each SHA-1 or SHA-256 value, replace the
first hex digit with `a`, or `b` when it already begins with `a`. Append
`-changed` to other strings. Change one field at a time in file order.

All three documents lack the recommended publication date.
The two release inventories also retain a version warning. The pinned
dependency emitted a `ConjunctiveGraph` deprecation warning on each
load. Preserve those observations. The local strict extension is a
separate check. The mixed inventory cannot inherit the single
cell-line record's organism, assay, protocol or rights.

## Scope

This check changes no historical receipt, publisher input, release right,
participant restriction, performance gate or scientific decision. The
three table identities cover only the public engineered cell-line
projection. This is an offline interoperability check. A08 remains open.

[exporter]: ../../../scripts/assurance_metadata.py
[record]: external-validation-2026-12-28.json
[existing]: README.md
[older]: qualification.json
[pr]: https://github.com/edithatogo/rare-venomics/pull/544
[full]: https://github.com/edithatogo/rare-venomics/actions/runs/52283698360/attempts/2
[old]: ../../releases/2026-12-11-assurance-metadata/croissant.json
[cell]: cell-line-metadata.md
[versions]: ../assurance-2026-12-11/fair-hub-refresh34-croissant-validation.json
[alias]: ../pr200-main-publication-independent-receiving-2026-12-10.md#historical-repository-alias-and-retained-checker-attempt
