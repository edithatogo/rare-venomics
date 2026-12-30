# Fixed MTBLS9306 ZIP member comparison

**30 December 2026.** Both individual ZIP comparisons have now passed.
The [combined check](#registered-originals-on-30-december-2026) relates
all twelve members to the two Bronze releases. Both containers remain
at source. The earlier timeout remains in the record.

## Original design from 27 December 2026

The sections through “Validation and later preservation” record the
original design and the evidence available on 27 December. The dated
updates below give the later limits and hosted outcomes.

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

## 30 December 2026 — one slow transfer

The [two receipts](../t09-source-integration-2026-12-27/zip-receipts-2026-12-30.json)
come from separate selections on protected main at
`15df16c9e436e53606a44d3060df40a452472abe`. Both jobs used the previous
recovery policy. The runner reported cleanup in both cases.

| Selection | Run | Result |
| --- | --- | --- |
| ZIP 0 | [52661947332](https://github.com/edithatogo/rare-venomics/actions/runs/52661947332) | The 1,500-second limit stopped the transfer at 367,001,600 of 414,341,787 bytes. No checksum or member credit. |
| ZIP 1 | [52665641438](https://github.com/edithatogo/rare-venomics/actions/runs/52665641438) | The checksum matched for all 380,219,237 bytes in 499.548 seconds. Six regular members totalling 534,526,484 bytes matched six existing locations. |

ZIP 0 recorded 365,953,024 bytes before cleanup at 1,501.231 seconds. The
reader counted the final 1 MiB chunk before testing the deadline and
stopped before writing it. At the observed rate the transfer would have
taken about 1,695 seconds. The rate is an estimate from one partial read.

The [new policy](transfer-window-2026-12-30.json) allows 2,400 seconds
across the initial request and at most two retries for the individual
`0` selection only. The operation alarm allows 2,700 seconds. That leaves
600 seconds of the existing 55-minute job for other steps and cleanup.
The earlier policy still applies to ZIP 1, both jobs under `all` and
a local run without the matching individual selection. There is no
change to URLs, sizes, range handling, redirects, expansion limits,
checksums, disk reserve, cleanup or the default-off selector.

The first offline reader expected 14 source files. Its assertion failed
because the earlier recovery policy and its evidence raised the count to
16. Both reviews checked all 16 hashes against the original revision.
They also checked the elapsed time, the partial write, the two prior
screening records and explicit nested holds. The comparison preserves
JSON types, including the distinction between false and zero.

After protected receiving, check ZIP 0 alone. Keep all other study inputs
off. Check the new policy and receipt hashes, job, artifact, cleanup and
member results before recording an outcome. Retain every earlier failure.
If the new window expires, stop and record the remaining source hold.
No container was retained. These checks do not approve disclosure,
publication, full deposit preservation or scientific use.

## Registered originals on 30 December 2026

[Run 52686244540](https://github.com/edithatogo/rare-venomics/actions/runs/52686244540)
selected ZIP 0 alone. The first request transferred zero bytes. The second
verified 414,341,787 bytes. Six regular members matched, totalling
576,293,713 expanded bytes. The job reported cleanup after 1,209.513
seconds. That was within the previous limit, so this run cannot isolate
the effect of the longer window.

The [inventory](https://github.com/edithatogo/rare-venomics/actions/runs/52680369311)
verified the two registered RAW releases before this comparison. The
[combined record](../t09-source-integration-2026-12-27/study-bronze-2026-12-30.json)
connects each member to its reviewed location by byte count and SHA-256.
The location digest in each release identifies the source URL. The Hub
path is checked separately.

| Release | Original locations | Matched locations |
| --- | ---: | ---: |
| [First](../../releases/2026-12-27-mtbls9306-raw-originals/manifest.json) | 35 | 11 |
| [Remaining](../../releases/2026-12-27-mtbls9306-raw-remaining/manifest.json) | 25 | 1 |

The 60 locations represent 54 distinct contents. Fifty occur once,
two occur twice and two occur three times. Keep every location in the
release. The inventory compared 60 stored LFS digests and downloaded
two metadata records. It found both releases already published.

The ZIPs contained 12 distinct matching files with 1,110,820,197 expanded
bytes. Each matched one registered location. These are existing originals.
Both ZIP containers and both
[investigation files](../metabolights-investigation-diagnostics-2026-12-27/README.md)
remain outside the releases. Complete deposit backup, disclosure
permission and scientific admission remain open.
