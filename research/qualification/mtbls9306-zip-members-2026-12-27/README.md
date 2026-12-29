# Fixed MTBLS9306 ZIP member comparison

This inactive source increment compares regular members of two already
measured public ZIPs with the sixty reviewed MTBLS9306 RAW locator identities.
It uses the existing hosted study job, extracts no member to disk and does
not decode instrument data.

## Exact scope

- Index 0: 414,341,787 original bytes; SHA256:
  `85d6ace55ea19de9312b97cd0b35f053647b1ec47250797341f264be898365c0`.
- Index 1: 380,219,237 original bytes; SHA256:
  `4adbbecae1efc48028c0d959a19f0c075ca6a3b102fb4f891f2764d5bb5fddbe`.

The contract retains actual per-file run, attempt, job and artifact identities,
including the second ZIP's previous receipt. Per-file verification does not
imply that every containing workflow run succeeded.

Each prior directory observation has six ZIP32 entries and zero encrypted,
unsafe-path, nested-archive, notice-name or email-name indicators. No member
hashes were received. Six entries do not establish six regular RAW files.

The two accepted RAW reviews cover sixty locators, 54 distinct size/SHA256
pairs and 5,588,731,771 bytes. Every alias is retained. The source loader joins
all sixty reviews to provider identities, actual measurements and per-file
receipts before requesting a ZIP. Terms remain EMBL-EBI Terms of Use with
attribution and notices, not CC0. Opaque nonhuman instrument contents remain
unparsed; no absence of embedded personal fields is asserted.

## Existing bounded path

`scripts/bronze_study_check.py` keeps its ordinary planning and recovery paths.
`measure()` gains optional numeric transfer observations; its default download
call is unchanged. The existing acquisition helper is not modified.

For one fixed ZIP, the new mode checks the current-main hosted context and
pinned evidence, receives the original, verifies its exact size and both prior
and provider SHA256, and repeats the directory check. It then streams regular
members to EOF with declared-size and ZIP CRC checks, computing SHA256 in
bounded chunks. Only the fixed RAW size/SHA256 pairs can provide a match.

Each member is limited to 109,778,300 bytes. Each ZIP has at most six entries
and 658,669,800 expanded bytes. Existing 480-second, two-retry study transport
remains. A real 900-second wall alarm covers download, original hashing and
member processing; its exception cannot become an ordinary transport retry.
Source validation is separate. The previous alarm handler is restored.

The 2,000,000,000-byte free-space reserve and 4,000,000,000-byte release bound
remain. One original occupies each temporary workspace. No RAW is downloaded.

## Selection and receipts

The default-off `review_mtbls9306_zip_members` input accepts `disabled`, `all`,
`0` or `1`, mapping only to batches `z0` and `z1` in `public-study-check`.
The existing two-job parallel limit, independent outcomes, read-only token,
current-main restriction and 55-minute ceiling remain. ZIP selection conflicts
with old verify/retry study selectors; disabled selection preserves the old
batch/recovery matrix. All other inputs and jobs in the parent union remain.

Receipts contain opaque member identities, measured sizes and hashes, every
matching RAW alias, source bindings, directory/file counts, transfer accounting
and cleanup outcomes. Names and contents are not emitted. Directories receive
no RAW credit. Comments and extra-field byte counts are separate observations;
comments are not claimed to have been reviewed.

An unmatched member retains its identity and no RAW match. Failed or incomplete
original identity prevents member comparison. Cleanup or current-main failure
prevents aggregate acceptance while retaining actual observations.

## Validation and later preservation

Thirteen ordinary functional cases are authored, not executed. All 29 existing
cases remain; only two exact workflow assertions change for the new selector.
Existing shared discovery, formatting, lint and production type checks apply.
No runner, dependency or gate changes are introduced. Independent source review
and fresh hosted validation are required on the final integrated candidate.

No hosted member receipt, actual member hash, publication or scientific
admission is claimed. Complete matches can support a separate bounded review
of the two unchanged ZIPs, including actual container findings. They do not
automatically approve container metadata or publish an original.

The two ZIPs add 794,561,024 bytes before attribution material, not twelve new
independent study objects. The contact-text hold still prevents complete
deposit preservation. Root owns serial integration, Conductor reservations and
receiving. Historical RAW reviews, manifests and measurements remain unchanged.

## Time limits after the 29 December checks

The [receipts](../t09-source-integration-2026-12-27/study-checks-2026-12-29.md)
retain all four failures under the original 480-second transfer budget and
900-second alarm. The [recovery policy](recovery-policy-2026-12-29.json)
pins that contract and the received evidence. For these two ZIP selectors
alone, it allows 1,500 seconds across the initial transfer and at most two
retries. The 1,800-second wall alarm still covers transfer, verification and
member processing inside the existing 55-minute job.

The receipt binds both documents and records the effective limits. The
requested offset and accepted write offset distinguish a resumed prefix
from a complete replacement. A null write offset means that the client
did not select a write position for the response. A byte
or time overrun has a fixed reason, with the rejected chunk counted as
received before the write. No URL, redirect, archive size, expansion,
checksum, cleanup or release rule changes. Keep the selectors disabled by
default. Check one original at a time from a clean workspace on protected main.
