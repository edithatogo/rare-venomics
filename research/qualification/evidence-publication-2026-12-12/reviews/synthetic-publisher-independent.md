# Independent synthetic evidence publisher review

## Decision

Accept the frozen helper, its single workflow step and the bounded synthetic
preservation contract. No author repair is required. Full candidate receiving
and actual immutable Hugging Face publication remain separate required gates.
The numerical criterion remains failed: 761 relative-t failures for 22 samples
and 20 for 18 samples. Production and scientific acceptance remain false.

This is an actual independent agent review by `/root/venom_scope` of code
written by `/root/verification_setup`. One reviewer covered proportional R05,
R06 and R04 perspectives; this is not external human peer review. The separate
four-stream metadata release is outside this review.

## Exact candidate and actual work

The base is `85c2ffd6813320e1e331358db0dfab1ea88cf8bb`. Exact file identities,
commands, private evidence hashes and granular findings are in the
[structured review](synthetic-publisher-independent.json).

All 13 author controls passed when independently replayed. The required
`actionlint` 1.7.12 also passed. Removing exactly the new preservation step
makes the parsed workflow equal to received main. The shared publisher,
pipeline, dependency files and Strict gate remain byte-identical.

Seven additional check groups used tiny invented publication/negative fixtures
and the actual retained originals. The publication simulations exercised the
existing prepare, commit, immutable verification and provenance functions;
only API transport and acquisition were replaced by inert fixture adapters.
No live mutation, original ZIP download or R/Rust fit was performed.

## Findings

- **R06-01: source identity accepted.** Fresh public GitHub metadata agrees
  with all six fixed artifact IDs, run/head identities, sizes, digests and
  expiry state. Their 177,704,739 retained bytes, outer inventories and CRCs
  match. The revised head and measured merge remain separate identities.
- **R05-02: bounded archive handling accepted.** Downloads have exact byte
  and time bounds. Hashes precede ZIP inspection. No archive contents are
  extracted or executed. Duplicate, traversing and symlink fixtures reject.
- **R06-03: source and credential boundary preserved.** Existing current-main
  Strict and scoped OIDC conditions remain unchanged. Independent guard cases
  reject the wrong context and stale local or remote source.
- **R05-04: publication guards accepted.** An occupied partial release, a
  post-prepare payload change and a concurrent Hub-parent change all reject
  without a successful write. Exact complete replay performs no fresh write
  and retains the original publication provenance.
- **R04-05: numerical hold preserved.** The public projection changes only
  declared labels and distribution metadata. All selected source-acceptance
  fields and original disposition bytes remain exact. Both 408,966-row,
  12-field families retain the 761/20 failures and false acceptance flags.
- **R06-06: delivery still requires receiving.** This local review does not
  establish the integrated native/Strict/privacy/provider result, publication
  from current main or complete immutable Hub read-back.

## Adversarial interpretation and limits

The strongest plausible error is treating complete preservation and a green
execution job as corrected numerical behavior, or substituting the publication
revision for the measured PR revision. The exact source/receipt comparisons and
failed acceptance flags reject those interpretations for this release.

The fresh API checks cover the six selected artifacts; they are not an
exhaustive repository inventory. The ZIPs were rehashed from retained originals,
not freshly downloaded. API mutation and parent-race tests used an in-memory
transport, so actual OIDC/publication remains unobserved here. Numerical values
were checked for exact preservation; the full arithmetic receiving run was not
repeated. A Python duplicate-name warning came from the deliberately malformed
ZIP control and did not indicate a source-artifact failure.
