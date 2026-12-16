# Independent workflow review — 11 December 2026

## Decision

Accept the exact two reviewed workflow sources for the consolidated package.
No source-level blocking finding remains in this review scope. The review
does not establish successful hosted CodeQL/Grype execution, publication,
attestation, verification canaries, final PR-head approval or
receiving-main completion.

The reviewer was a separately scoped agent and did not author either workflow.
The reviewer authored the A05 tests and A06 proposal; this report is not an
independent approval of those authored contributions. Scientific admission is
outside the scope. No repository or remote resource was changed by this review.

## Exact source binding

- `.github/workflows/publish-hf.yml`
  SHA-256: `f0f9d6aac3afaefcfbf76cde0e2eaf3bd185b6c25266e51e62110987e4cbd2b9`
- `.github/workflows/repository-assurance.yml`
  SHA-256: `75165a8fd7bdc7b5168d2af2be192685f42efab971e4255ee05352de582308a8`

## Findings and repair verification

- **A02-CODEQL-BUNDLE-01, resolved:** the executable archive now requires the
  official 696,152,722-byte size and SHA-256 before the pinned action receives
  its local tarball. The official action supports that input.
- **A06-VERIFIER-CREDENTIAL-01, resolved:** independent verification moved to a
  separate hosted job with contents/actions/attestations read only. It has no
  OIDC or write permission. It receives the successful producer's exact named
  artifact, then uses fixed expected manifest/source/workflow/run context and
  the preserved producer attempt. Both evidence artifact names include attempts.
- **A06-ORIGINAL-PRODUCER-01, resolved:** the producer retains
validated original provenance bytes and their digest. Original
release source and current verification/attestation source are
separate fields; an exact retry does not rewrite immutable release
history or imply a newly built release.

The initial dissent is preserved in `workflow-review-initial.json`; the earlier
CodeQL finding remains in `codeql-review-initial.json`. The machine-readable
final receipt contains their digests, the inspected upstream references and
all source observations and limitations.

## Native command contract review

The official [gh run download manual][gh-run-download] confirms explicit
run/name selection and single-artifact extraction directly
under the requested directory, matching the following manifest path.

The official [gh attestation verify manual][gh-attestation-verify] confirms
repository/certificate identity checks, source/signer options, hosted
builder rejection policy and the verified JSON certificate structure consumed
by the pinned central adapter. The workflow uses online lookup, not a supplied
trust root. The expected digest comes from reviewed source. The central adapter
uses the verified certificate run invocation, not caller-controlled predicate
claims. These are inspected command contracts, not executed signature tests.

## Acceptance limits

Actual matrix results, extraction/query coverage, runtime inventory/Grype
coverage, publication/readback, signature, positive and four negative controls
remain to be received on exact hosted revisions. Current provider CodeQL default
settings remain a separate observation. Grype of the installed publisher runtime
does not clear raw-archive malware coverage gaps or establish scientific
accuracy. The bounded offline recovery test is not a live rollback. Existing
PR167/HTTP429 history and original immutable objects remain preserved.

The reviewer did not obtain a working local actionlint invocation;
the integrator reported its own actionlint pass. No independent
lint success is claimed.

[gh-run-download]: https://cli.github.com/manual/gh_run_download
[gh-attestation-verify]: https://cli.github.com/manual/gh_attestation_verify
