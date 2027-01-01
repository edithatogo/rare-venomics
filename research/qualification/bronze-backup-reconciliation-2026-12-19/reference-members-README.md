# Exact native reference member retention

The adapter at tools/hf-release/reference_evidence.py implements the bounded
retention route for two unchanged members of artifact 16289190101. It reuses
the existing artifact downloader, archive validator, publisher payload builder,
guarded Hub commit and immutable remote verification. It is not registered in
the scheduled publisher and does not create another workflow or scheduler.

## Current disposition

The exact manifest and separate independent source review are
reference-members.json and reference-members-review.json. This resource-level
review refines the earlier conditional candidate disposition in
reference-member-retention-review.json without rewriting its historical evidence.
Both selected files
remain held for public redistribution. The fixed reference fields are
participant-independent, but source-specific terms for HM450.address v1.13.1
and KYCG.HM450.Mask.20220123 have not been established. Installed package
licences and the later 20240513 mask record do not close that dependency.

The [19 December receipt](https://github.com/edithatogo/rare-venomics/issues/15#issuecomment-7860722137)
records a readback from private storage. GitHub artifact 16289190101 expired
on 23 December. [Two checks](reference-comparison-2026-12-26.json) of a
different carrier matched both members. Neither check read the retained ZIP.

The [January 2022 package guidance][license] covers redistribution of package
code. The [Hub guidance from that edition][hub] explains where providers keep
the data. Neither document grants redistribution of the EH7317 and EH7319
resources used here. Both public holds remain in force.

[license]: https://github.com/Bioconductor/pkgrevdocs/blob/2dae5c1fe7c2f6377b588dde14e60351a81a5abb/description-file.Rmd#L61-L79
[hub]: https://github.com/Bioconductor/pkgrevdocs/blob/2dae5c1fe7c2f6377b588dde14e60351a81a5abb/non-software-packages.Rmd#L23-L30

## Private readback

Use only an approved private environment with a clean, reviewed checkout
and the frozen dependencies already installed. Keep the original ZIP and
the receipt outside the checkout. Set `OWNER_ZIP` to the retained file and
`PRIVATE_DIR` to a private directory. Use fresh paths for the work directory
and receipt. Keep shell tracing disabled and private paths out of public logs.

~~~sh
umask 077
uv run --offline --frozen --project tools/hf-release --python 3.15.2 \
  python tools/hf-release/reference_evidence.py \
  --source-revision "$(git rev-parse HEAD)" \
  --private-readback "${OWNER_ZIP:?}" \
  --work "${PRIVATE_DIR:?}/readback-work" \
  --receipt "${PRIVATE_DIR:?}/readback.json"
~~~

The adapter reads the original in place, verifies its 53,089,906 bytes and
SHA-256 before and after inspection, checks all 102 ZIP entries and CRCs,
and verifies both selected members against [their pins](reference-members.json).
It removes the temporary extracts. An altered ZIP fails even when the two
members still match. The command has no download, credential or upload step
and rejects CI, comparison and upload modes.

Keep the receipt private. A successful `private_readback_verified` receipt
records the check time and byte identities. Evidence of custody comes from
the private storage record. The hosted reconciliation leaves private readback
unknown and counts both members separately from the public rights decision.
Review the storage record and the receipt together. Neither conveys transfer
credit or scientific approval.

## Original 88-member archive

Artifact 15303996739 from [run 46244370477][run] has a separate
[historical identity][original-receipt].
Use the same private storage and checkout precautions. Set `ORIGINAL_ZIP` to
the retained 39,441,568-byte file. This mode checks the pinned SHA-256 twice,
validates all 88 entries and their CRCs, and extracts nothing.

~~~sh
umask 077
uv run --offline --frozen --project tools/hf-release --python 3.15.2 \
  python tools/hf-release/reference_evidence.py \
  --source-revision "$(git rev-parse HEAD)" \
  --private-original-readback "${ORIGINAL_ZIP:?}" \
  --work "${PRIVATE_DIR:?}/original-work" \
  --receipt "${PRIVATE_DIR:?}/original-readback.json"
~~~

Keep the `private_original_readback_verified` receipt with the dated storage
record. It identifies the archive and verification time and omits paths,
member names and values. It grants no transfer, release or scientific credit.
Each archive needs its own readback. The 19 December receipt applies only to
the 102-member archive.

[run]: https://github.com/edithatogo/rare-venomics/actions/runs/46244370477
[original-receipt]: ../native-carrier-replay-2026-12-27/qualification.json

## Hosted qualification

Use an approved free standard GitHub-hosted Linux runner for the source-bound
checkout. The adapter verifies repository identity, source HEAD, tracked clean
inputs, exact successful producer run and attempt, provider metadata, archive
size/SHA-256, ZIP member safety and expanded-size limits. It extracts only the
two fixed files, verifies their exact hashes, validates fixed field and row
contracts, and captures bounded reference resource EHIDs and serialized hashes.

The 512 MiB expanded archive and 256 MiB individual-member limits are safety
caps, not observed measurements of the carrier. The support tables each have
a 64 KiB limit. Only the two selected members are extracted into the external
disposable work directory. That directory, the private carrier and all extracted
payloads are deleted
after success or failure. Receipts contain metadata and sanitized failure
types. Run the command with fresh paths outside the checkout:

~~~sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python tools/hf-release/reference_evidence.py \
  --source-revision "$GITHUB_SHA" \
  --work "$RUNNER_TEMP/reference-members-work" \
  --receipt "$RUNNER_TEMP/reference-members-receipt.json"
~~~

This command performs byte qualification, not public retention. The current
rights-hold review causes --upload to fail before Hub API construction or
artifact download. A future source-specific independent review must bind the
updated exact manifest and notice and satisfy every review check. Public
upload additionally requires the existing publish-hf.yml main context,
current-main Strict success, source revalidation, the existing scoped identity
and a guarded-parent commit followed by immutable remote byte verification.
Do not add an alternate upload or credential path.

## Required receiving evidence

The tests use invented payloads and mock network calls. They cover exact
selection, source/review binding, held-upload rejection, private carrier
exclusion, cleanup, immutable remote replay, source drift and changed/schema
failure cases. The real contract test verifies the actual manifest and held
review. Run the focused suite on the approved hosted receiving candidate:

~~~sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python -m unittest discover -s tools/hf-release/tests \
  -p test_reference_evidence.py -v
~~~

The existing Strict verifier automatically discovers this test module in its
publisher suite. Full current-base native-hook replay, Strict and protected
receiving checks remain required. Neither source inspection nor the synthetic
suite is an executed acquisition, numerical replay, scientific admission,
clinical qualification, completed Bronze backup or successful public release.
