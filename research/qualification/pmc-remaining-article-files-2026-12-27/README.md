# Four fixed article-file groups

This inactive qualifier prepares byte and document-indicator receipts for
34 previously listing-only article attachments, totalling 12,037,762
declared bytes. It does not register an archive, publish a file or admit
scientific results. The frozen article listing and all earlier
qualification, receiving and publication records remain unchanged.

The four version-1 groups are:

- Group a0: PXD021060 / PMC7993602.1; 13 originals, 4,861,567 bytes.
  The retained extension counts are 12 DOCX files and one ZIP.
- Group a1: PXD056368 / PMC13240240.1; 14 originals, 2,446,463 bytes.
  All 14 are XLSX files.
- Group a2: PXD066016 / PMC13740374.1; four originals, 3,281,638 bytes.
  The retained extension counts are one DOCX and three XLSX files.
- Group a3: PMC13480627.1; three originals, 1,448,094 bytes.
  The retained extension counts are one PDF and two XLSX files.

These are article media groups. Core article XML, text, core PDF and
images are checked as declarations but are not downloaded. Repository
accession originals and the separate iProX/MassIVE modes are outside this
selection.

## Source and rights checks

The fixed contract is joined to the exact retained article listing and
nonhuman catalogue. The source IDs, PMCID, DOI, version, CC BY declaration,
previously qualified count, metadata identity, historical listing
identity, image/media counts, extension counts and declared byte totals
must match before metadata transfer.

For the selected group, the receiver requests the one fixed article JSON
and the complete ListObjectsV2 listing for that exact version directory.
The article JSON must match the retained SHA-256 before JSON parsing or
any original selection. The listing is a new response: it is measured and
joined by complete membership, rather than compared with the older,
broader-prefix listing hash.

The parser requires matching identity, CC BY, open status, non-manuscript
status and non-retracted status. Duplicate JSON keys and nonfinite values
are rejected. Listing prefix, bucket, count, unique keys and complete,
untruncated pagination must match. Core and media declarations form an
exact one-to-one closure with the listing; unknown extra objects, missing
objects and duplicate declarations stop selection.

NLM's public bucket documentation specifies the explicit MD5 query value
on declared object URLs and the same-key HTTPS representation. Only that
mapping is used. The ETag is retained as uninterpreted listing metadata.
It is never treated as an MD5 declaration or a content-integrity result.

Source-only preparation used the retained metadata hashes and official
documentation. It did not receive the four original HTTP JSON bodies
again, obtain a new wire-level identity or request an attachment. Future
Actions receipts will record the actual metadata response sizes and
SHA-256 values.

The article-level CC BY basis and registered nonhuman classification
permit this bounded qualification. Each file still needs a specific
rights, notice and disclosure decision before redistribution through the
existing publisher. Zero administrative indicators do not constitute
disclosure clearance.

## Existing implementation and bounds

The mode extends the existing study reader. Its earlier study plan,
recovery, measurement, document checks and fixed ZIP-member functions are
unchanged. It calls the existing acquisition helper; the three historical
PMC supplement adapters and all existing transfer implementations remain
unchanged.

The new batch identity uses the existing nonredirecting, nonresumable
transport path. Originals have a declared size and explicit provider MD5;
the receiver computes a fresh SHA-256 after transfer. No Range request,
FTP conversion, redirect following or arbitrary URL input is added.

The fixed limits are:

- Article JSON: 512 KiB; complete version listing: 1 MiB.
- Shared metadata wall budget: 60 seconds; no metadata retry.
- Each original: at most 10,000,000 bytes and 180 seconds, with at most
  one retry under the existing helper's retry rules.
- Overall qualification budget: 900 seconds from invocation, including
  source selection. The original budget is reduced by elapsed time.
- Whole-group release bound: 4,000,000,000 bytes.
- Temporary free-space reserve: 2,000,000,000 bytes.
- ZIP inspection: at most 1,024 members and 128 MiB expanded bytes.
- Existing workflow job ceiling: 55 minutes; at most two groups run
  concurrently; one group's failure does not cancel the others.

The timer is restored after work. Cleanup and bounded final source checks
still run after a timeout so that the failure can be retained. A short
read, failed checksum, transport deadline, source change or cleanup
failure remains an incomplete result. A retry allowance is a maximum,
not a promise that every kind of failure is retried.

## Document indicators and receipts

DOCX and XLSX processing reuses the existing bounded container and
administrative-indicator checks. Counts cover contact-like markers,
notices, local paths, external relationships and related structural
indicators. No cell values, document text, email addresses or raw
filenames are emitted.

The selected ZIP is streamed member by member to check byte bounds and
CRC without extraction. Member names, comments and contents are not
cleared for release; comment and extra-field byte counts remain explicit.
A PDF remains opaque and is not decoded.

Receipts preserve the exact source revision, run and attempt; before and
after hashes of the implementation, workflow, contract and frozen inputs;
the actual Git tree; metadata response identities; provider MD5 and size;
opaque file/locator/name identifiers; individual transfer attempts;
observed SHA-256 and document indicators; elapsed time; and cleanup.

Every selected file begins as unattempted. An attempted failure stays
separate from a verified file. Exhausting the group budget leaves later
files explicitly unattempted. Byte success may survive a later document
or source check failure as an individual observation, while the aggregate
remains incomplete. Partial observations do not receive publication or
scientific credit.

The receipt contains no original payloads. Both metadata and originals
are removed before artifact upload. Final current-main and source-hash
checks must pass for an aggregate verified result.

## Manual selection and integration

The existing workflow_dispatch input qualify_remaining_article_files
defaults to disabled. Its only enabled choices are all and 0 through 3.
The existing public-study-check job maps these to a0 through a3. Selecting
the article mode alongside either old study mode or the ZIP-member mode
is rejected before the script runs.

The workflow contains 21 manual inputs at this boundary, within the
official GitHub limit of 25. workflow_call and the seven other jobs are
unchanged. The shared workflow must be received serially with the
separately reviewed iProX and later MassIVE contributions.

This contribution contains 25 new ordinary synthetic test cases. They
cover the real fixed contract join, complete declaration selection,
metadata failures, explicit MD5, bounded containers, actual short
alarms, source drift, cleanup and the existing no-Range transport.
Two earlier workflow expectations are updated to the complete new
condition and matrix; all prior study and ZIP cases remain.

The tests are authored for hosted validation. No test, workflow,
metadata acquisition or original transfer was executed during preparation.
Root retains branch integration, hosted gates and any manual dispatch.
Actual qualification receipts need independent receiving before a
separate file review and existing-publisher manifest can be considered.

## Primary documentation

- NLM PMC open-data bucket:
  <https://pmc-oa-opendata.s3.amazonaws.com/README.txt>.
- GitHub workflow dispatch inputs:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onworkflow_dispatchinputs>.
