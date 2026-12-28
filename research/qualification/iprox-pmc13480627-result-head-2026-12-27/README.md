# Fixed PXD080530 result HEAD

This inactive increment prepares one header observation for the public iProX
result declaration associated with PMC13480627. It does not request an original
body or establish a byte identity. Hosted validation and the actual HEAD receipt
remain pending.

## Fixed scope

The existing complete PROXI contract binds PXD080530, IPX0018067000 and
IPX0018067004, its project projection and both declarations. This mode first
receives that metadata through the unchanged bounded metadata reader. Only a
matching received SEARCH declaration can reach the single fixed result HEAD. The
exact route and its opaque identifier are in `contract.json`.

The public UI displays three files, whereas PROXI declares two. The result's
rounded 6.79M display is not an exact byte count. The RAW ZIP's displayed size
above 16 GB remains held and receives no HEAD. The subproject XML has no
admitted locator and receives no request. The separately observed project
announcement does not replace that missing XML route.

## Existing transport and bounds

The mode reuses `head_iprox_object`, `iprox_header_observation`,
`receive_iprox_pmc_metadata` and the existing acquisition helper. The old
PXD040300 SEARCH oversize flag and conflict behavior remain unchanged. Only this
fixed result observation sets its prior display-oversize flag to false.

Metadata keeps its existing 1 MiB object cap, actual free-space check, 90-second
phase budget and 60-second real alarm. The later HEAD has a 10-second socket
timeout and a separate 10-second real alarm. Current-source checks and outer
cleanup remain outside those phase budgets. There is no claim of one combined
invocation alarm. The existing hosted job is limited to 15 minutes.

The HEAD uses identity encoding, no redirects, no retries and no GET fallback.
It never reads the original body. Receiving a declared size requires the exact
response URL, status 200, one positive signed-64-bit Content-Length, no transfer
encoding, identity content encoding and no HTML representation. Presence of an
ETag or checksum header is recorded only as a boolean. Its value is not retained
or interpreted as a verified original checksum.

## Receipt and holds

A successful header receipt records a provider-declared length and whether that
length is within the existing 4 GB release limit. An oversized result header can
be received while its size eligibility remains false. Neither outcome verifies
payload bytes, lifts disclosure holds or approves publication.

The receipt retains independent metadata, HEAD, source-before, source-after and
cleanup outcomes. Errors retain only safe exception types and numeric statuses.
Provider contacts, descriptions, original locators and header values are absent.
Only the existing aggregate receipt is uploaded; temporary metadata is removed.
Cleanup failure keeps the failed outcome and actual retention status.

The dated public nonhuman CC0 dataset observation remains the rights basis. The
article licence does not supply dataset rights. The provider/article instrument
discrepancy, RAW oversize hold and missing subproject XML remain explicit.
Scientific admission, publication and complete-backup flags stay false.

## Manual opt-in and receiving

The existing workflow adds the default-false
`inspect_iprox_pmc13480627_result_head` input after the TXT diagnostic selector.
There are 24 manual inputs. It is not exposed through the reusable-call inputs.
The metadata job still requires the fixed repository, a manual event, exact
current main before execution and one mutually exclusive fixed source mode.

The CLI flag is `--inspect-iprox-pmc13480627-result-head`. Source identity binds
the existing metadata sources plus this contract, source review and focused
test, for 18 recorded files. Current main is checked again after observation.

Nineteen synthetic regression cases are authored for hosted execution. They
cover the real bounded metadata downloader and existing HEAD helper with fake
responses, invalid headers and response routes, unchanged old SEARCH behavior,
real phase alarms, independent failures, cleanup, path ownership and default-off
routing. No tests, metadata request, HEAD or original request were executed
during preparation.

After source integration and hosted gates, an actual current-main HEAD may
supply the exact declared result length. A later separately reviewed original
qualification must still establish its actual bytes and SHA-256, inspect
applicable notices and disclosure indicators, and receive any publication
decision. This source increment supplies none of those outcomes.
