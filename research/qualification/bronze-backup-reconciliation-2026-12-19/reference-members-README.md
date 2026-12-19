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

The existing owner-controlled private archive receipt records preservation of
the replacement carrier and exact member identities. No private locator is
published here. The GitHub acquisition source expires on
2026-12-23T13:16:03Z. The adapter has no arbitrary replacement URL, private
Library credential, regenerated-byte fallback or whole-archive publication.
An expired source produces a failed receipt; an already published exact release
can instead be verified at an immutable Hub revision without downloading the
expired carrier.

## Qualification behavior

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
