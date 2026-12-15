# A06 — release artifact and recovery contract

This contribution defines the exact consumer boundary for the consolidated
assurance release. Actual attestation and signature verification remain pending
until the trusted publisher executes on receiving main. A configuration file,
local fixture or generated statement is not evidence that a signature exists.

## Real subject and current producer

Use the reviewed **2026-12-11-assurance-metadata** release
manifest as the actual subject only after the existing trusted
`publish-hf.yml` route publishes or verifies that exact manifest
at its immutable Hub revision. Its metadata release
contains the bounded card replacement and cleared inventory/metadata artifacts.
Do not fabricate a software binary or attest an arbitrary checkout directory.
Do not change the scientific pipeline merely to obtain a fresh output artifact.

Bind the subject's bytes and SHA-256 to the reviewed Git manifest and the
successful publication receipt's matching `remote_objects` entry. Require the
expected Hub path, exact size, source revision and successful immutable
read-back. Preserve the original producer/source if an existing release is
reused; a new signature cannot rewrite its provenance or imply a new build.
Retain the validated original provenance bytes and their digest. Record the
original release source separately from the current verification/attestation
source, together with the publication disposition and producer run/attempt.

The ordinary hosted pipeline can instead emit `skip.json` when a prior output
is valid. That is not a new `output-manifest.json`; never manufacture or label
an absent artifact as attested. The metadata release is independent of that
scientific output reuse decision.

## Reuse and immutable identities

Central revision
`57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf` owns the qualified verifier and
bounded subprocess helper:

- `scripts/attested_evidence.py`, Git blob
  `1ca3ff9d8112a141f48c1bf1482facc8fc47373c`, 8,337 bytes.
- `scripts/bounded_process.py`, Git blob
  `920ce8ee81d9bd5c15dbb5fa73e95926884c48eb`, 2,291 bytes.

Reuse the central verifier through its exact clean checkout. Keep the existing
pipeline evidence-validator checkout and pin separate; upgrading that unrelated
validator is not required to add attestation verification.

The central workflow selects
`actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8`
(v4.2.2), whose action delegates to immutable
`actions/attest@508db95dd578ae2727ebd6217d5ba78e4fbda05d`
(v4.2.1). The central generic workflow itself is not directly suitable here:
it checks out a caller path without receiving the already-built release
artifact. Place the pinned action at the actual artifact boundary in the
existing trusted publisher.

The necessary attestation permission belongs only to that trusted main-branch
producer job. Use a separate verifier job with only contents, actions and
attestations read permissions, with no OIDC or write permission. Keep untrusted
PR jobs read-only and preserve the existing current-main Strict gate, OIDC
publisher identity and fixed target. No second upload path, token or scheduler
is introduced.

## Independent verification requirements

The central command authenticates the actual subject using the installed GitHub
CLI. It does not implement cryptography locally. Record the observed CLI
version and use the expected context from the reviewed source and workflow
run, rather than trusting a subject's claims:

```sh
python3 "$ASSURANCE_STANDARDS/scripts/attested_evidence.py" "$MANIFEST" \
  --sha256 "$REVIEWED_MANIFEST_SHA256" \
  --producer-repository edithatogo/rare-venomics \
  --producer-revision "$SOURCE_REVISION" \
  --workflow publish-hf.yml \
  --run-id "$GITHUB_RUN_ID" --run-attempt "$PRODUCER_ATTEMPT"
```

Capture `PRODUCER_ATTEMPT` as an output of the successful producer job. The
read-only verifier receives the single exact same-run artifact whose name binds
the source, run and producer attempt. A retry of only the verifier must retain
that producer attempt; its own `GITHUB_RUN_ATTEMPT` may have advanced. Name the
producer and verifier evidence artifacts with their respective attempts so
earlier failed or successful evidence remains distinct.

Its native verification enforces the source repository, exact source and signer
revision, main ref, signer workflow, GitHub OIDC issuer, SLSA v1 predicate,
SHA-256, GitHub-hosted runner and exact run invocation. The expected artifact
digest must come from the reviewed release, not from the attestation alone.
Retain the signature bundle, checksums, original provenance and matching
publication receipt in the producer evidence artifact. Preserve the native
verification result and rejection controls in the separate read-only verifier
artifact, bound to the same source and producer run/attempt.

On actual signed bytes, reject a substituted artifact, incorrect source
revision, incorrect signer workflow and incorrect run invocation. Unavailable
CLI/network/API capability, missing signature, nonzero verification or timeout
remain failures. Generated signatures are not accepted without the real
positive verification. These controls do not claim an overall SLSA level,
scientific validity or source-data authorship.

## Recovery and historical failures

[PR #167](https://github.com/edithatogo/rare-venomics/pull/167) remains received
at `0a32b39d2474e3acdb7472eaafa92268e22e698a`. Its 8 December HTTP 429 repair
reduced redundant immutable checks; it did not convert a failed publication
into a success. Preserve its source-bound receipts and the original rate-limit
failure. Actual provider observations belong to their exact revision/run.

The [A05 recovery exercise](a05-advanced-verification.md) actually executes the
existing parent guard, post-commit failure, exact immutable retry and mismatch
rejection against an invented offline transport. It performs no live rollback.
For a real correction, preserve existing immutable release objects and publish
a separately reviewed successor; never rewrite a historical release to make
verification pass. A card notice may change only through the existing bounded
preimage guard and explicit reviewed manifest.

Grype scans the applicable resolved runtime/software inventory through the
central action. It does not interpret a metadata-only manifest as a package
SBOM or certify raw biological archives as malware-free. Retain actual scan
coverage, database identity, findings and operational failures with the release
evidence; do not conflate signed provenance with a clean vulnerability result.

## Authoritative sources inspected

- [Central attestation verifier][verifier] and [binding contract][binding].
- [Central supply-chain workflow][producer] and [Grype action][grype].
- [Exact upstream attestation action][action].

[verifier]:
  https://github.com/edithatogo/repository-standards/blob/57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf/scripts/attested_evidence.py
[binding]:
  https://github.com/edithatogo/repository-standards/blob/57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf/conductor/tracks/frontier_04_verification_harness_20261113/attestation-binding.md
[producer]:
  https://github.com/edithatogo/repository-standards/blob/57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf/.github/workflows/supply-chain-evidence.yml
[grype]:
  https://github.com/edithatogo/repository-standards/blob/57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf/.github/actions/grype-scan/action.yml
[action]:
  https://github.com/actions/attest-build-provenance/blob/4d101475d8b20a2381f78447822ac1eab6504dd8/action.yml
