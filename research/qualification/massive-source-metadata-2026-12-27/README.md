# Fixed MassIVE metadata receiving

This is an inactive preparation for the existing public
source metadata job. Its implementation and synthetic tests have been
authored for GitHub Actions. No original file, HEAD response or new hosted
metadata artifact is claimed by this contribution.

## Fixed source selection

The contract binds the two public file-table pages linked from the reviewed
MassIVE projects. It preserves the existing individual project CC0 notices,
the nonhuman catalogue classifications and all 27 opaque file identities
from the 26 December review.

- PXD057613 / MSV000096324: eight files, 5,597,237,231 declared bytes.
  Seven files total 971,411,510 bytes within the existing per-release bound.
  The 4,625,825,721-byte RAW ZIP remains over the 4,000,000,000-byte bound.
- PMC9503785 / MSV000089455: nineteen files, 42,309,205,527 declared bytes.
  These comprise eighteen RAW files and a separate parameter XML companion.
  All individual objects remain below the existing per-release bound.

The public renderer exposes ordinary HTTPS links only for objects at or
below 104,857,600 bytes. Six links in the first table and one in the second
have exact pinned route hashes. Twenty larger rows have no HTTPS route in
that renderer. The receiver leaves those route values null. It does not
rewrite the public FTP roots or infer an alternative download endpoint.

The fixed parser reads the literal JSON metadata and compares every opaque
identifier, collection, declared size, filename hash and route hash.
Provider display order and last-use dates are not stable file identities;
the receipt sorts the validated rows by opaque identifier. Native checksum
values and algorithms remain null because neither received schema declares
them. Source terms do not establish file disclosure, original-byte identity,
biological independence or scientific admission.

## Existing workflow and bounds

The new manual selector is `inspect_massive_source_metadata`, default false,
on `reusable-discovery-intake.yml`. It reuses the existing
`proteomexchange-source-metadata` job and its receipt upload. The job remains
manual, read-only, restricted to this repository and the exact current main
checkout, and limited to fifteen minutes. Announcement, iProX HEAD and
MassIVE metadata selectors are mutually exclusive within that job.

The CLI selector is `--inspect-massive-file-metadata`. It has no source URL,
accession, original-file or publication argument.

Only the two fixed HTML metadata URLs are requested. Each response has a
2 MiB cap, a sixty-second alarm covering acquisition and parsing, and zero
retries. The two-page processing budget is 150 seconds. Existing source
validation before and after this processing is separate from that budget.
The receiver checks a 2 GB disk reserve plus one response budget, processes
one page at a time and deletes each metadata file before continuing.
Its outer cleanup removes the temporary work directory before writing the
bounded receipt. The previous alarm handler is restored.

The parser uses the standard HTML and JSON readers. Embedded JavaScript is
never executed. It validates the exact public heading, FTP identity,
literal schema, row membership and pinned route-rendering text. Duplicate
fields, missing declarations, altered routes and new checksum fields produce
a held observation requiring review. Error receipts retain fixed failure
types and numeric transport observations without raw labels or body text.

## Receiving evidence and remaining limits

The preparation used public browser DOM metadata. Its projection hashes
are explicitly distinct from an HTTP response-body identity. A future hosted
run will retain the actual size and SHA256 of each received metadata body,
its source-map identity, per-page outcome, request count and cleanup result.

The two pages have independent outcomes. A failed or timed-out first page
does not grant it credit or prevent a second bounded observation. A changed
current-main check prevents aggregate acceptance even when both page
observations were retained. An existing receipt is never overwritten.

All original requests, HEAD requests, original bytes read and publication
credit remain zero. Original transport qualification, per-file disclosure,
full deposit preservation and scientific admission remain false. The
4,625,825,721-byte hold is unchanged.

## Integration and validation

This contribution is staged without a branch or workflow update. Root owns
serial integration of the small shared-workflow change with the separately
prepared PRIDE selectors. It must retain the current received source and
all historical receipts, qualify the resulting source maps where required,
reserve this evidence directory in Conductor, and obtain fresh hosted gates.

The existing 48 source-reader tests and all eighteen earlier helper function
bodies are preserved. Twenty-three new synthetic cases cover the real
acquisition helper, parser and receipt boundaries. Their current status is
authored, not executed. The source review records the exact immutable file
identities and the separate independent decision.

The manual-input limit was checked against the official GitHub workflow
syntax documentation. This source adds the fourteenth dispatch input,
within the currently documented maximum of twenty-five:

<https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onworkflow_dispatchinputs>
