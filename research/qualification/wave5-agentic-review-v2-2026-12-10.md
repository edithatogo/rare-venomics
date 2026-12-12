# Wave5 source preservation and disk preflight — agentic review v2

**10 December 2026, Australia/Brisbane.** Bounded implementation and source
review accepted on the exact file identities below. **Only Wave5 is intended for
activation.** Actual publication and existing final-candidate hosted gates
remain pending.

## Actual reviewers and candidate binding

`/root/capability_audit` prepared the four-original source/rights/resource
review, implemented the guard in an isolated checkout, and ran its tests. It is
not independent of its own implementation. `/root/design_review` independently
inspected the source proposals, code and contracts, identified the NOTICE
destination defect, and independently reran the five focused tests. Relevant R05
bioinformatics and R06 reproducibility/governance checks are combined in these
two real contexts. No separate specialist, model family or third red-team
reviewer is implied. The JSON retains the actual independent messages and their
attribution.

The implementation tests used base `985cd311cbeca72ede592275b3ede97a5ab07803`.
Read-only integration inspection found the same exact implementation on base
`1e5a69bf63b6ec3cd36975b0fcd0a9a714f59e65`. A final Wave5 candidate commit does
not yet exist at this cutoff; the JSON deliberately leaves `candidate_revision`
null and binds inspected bytes instead.

1. File: pipeline.py

   Git blob: `479123cc19013a2948d8745bf45b1cb73f12f765`

   SHA-256: `4d07db35868e4705cfa4cde78b62bce3a50b51301c5826b4e4a3931aed60090f`

2. File: test_pipeline.py

   Git blob: `ee7d05a9eef021191e55813f45a38dc445fa9ad1`

   SHA-256: `010831163571283feccafacfea734cc2e830e8bde54c09d280eb54b631a66ce4`

## Findings and actual validation

1. Finding: W5-R05-01: reject insufficient source budget before download

   Outcome: Resolved. Validate cache paths, count remotely missing uncached
   sources once, measure the data-root volume and require source bytes plus
   2,000,000,000 bytes before any fetch.

2. Finding: W5-R05-02: cache/failure/read-back contracts

   Outcome: Resolved. Warm/no-fetch/remote paths are preserved; no cleanup
   added. Dry-run and failed-publication caches remain. Post-publication
   measurement failure preserves actual verified publication.

3. Finding: W5-R06-01: source scope and activation

   Outcome: Bounded check complete. Four originals reviewed, one Wave5 TAR
   selected; no new general permission request. Registration does not claim
   executed transfer or scientific admission.

4. Finding: W5-R06-02: NOTICE destination

   Outcome: Resolved. Independent reviewer found the relative link broke at the
   Hub path. Canonical GitHub link repaired; all three notice/manifest pins
   independently rechecked.

5. Finding: W5-R05-03: existing mandatory verification

   Outcome: Held. Final hosted Strict, installed hooks/provider checks and
   receiving-main still need actual results.

6. Finding: W5-R06-03: actual Wave5 publication

   Outcome: Held. No new source transfer, immutable Hub revision or production
   disk measurement claimed here.

7. Finding: W5-SCI-NA: scientific admission/inference

   Outcome: Not applicable to this engineering increment; no scientific gate
   counted as passed.

Five focused tests were run before implementation: one failure and three errors
reproduced the absent behavior. All five passed after repair. Final frozen
Python 3.15.2 publisher suite: **103/103 passed**. Pyright: **0 errors/0
warnings**; Ruff lint/format, contracts and Python advisories passed.
Python-only changed-code diff coverage reports **23/23 lines, 100%**, with the
branch-coverage option. The independent reviewer reran the five tests, all
passing in 0.030s, and found no blocking code defect.

Full local Strict was attempted before and after; both fail the same 35 check
names and exit codes. Required Rust/scanner executables are absent; one of 387
harness tests requires gitleaks, the Limma contract cannot invoke cargo, and
full patch coverage lacks Rust XML. Native-hook installation lacks required
privacy/scanner arguments. These failures remain recorded in
`disk-budget-qualification.json`; no local full-Strict or installed-hook pass is
claimed. Root also actually attempted full Strict on the integrated Wave5
worktree: **48 checks, 13 passed, 35 failed**, with exactly the same
failed-check/exit-code pairs. Its retained receipt SHA-256 is
`e03f40899f5a5224d29b399b2d1ad237ca79136acb780675692746caf85d8925`. This attempt
preceded two final V01 reason-only edits and this review pair; it is not a final
hosted-candidate pass.

## Intended scope and exact release pins

1. Release: Wave5, GSE269416 TAR

   Source bytes: 4,478,484,480

   Manifest SHA-256:
   `7c43a2934248eacb255aaebb42432e26c257a5458996380f1d4a50661ed93fb2`

   Disposition: Activate now through existing protected route. Minimum uncached
   source free space 6,478,484,480 bytes.

2. Release: Wave6, GSE132181 TAR

   Source bytes: 5,923,256,320

   Manifest SHA-256:
   `6fdd60823dfd1c3e4d822d9fe8315b165f57e5061135676f27fc14314dff7012`

   Disposition: Proposal only; receive actual Wave5 publication first.

3. Release: Wave7, GSE132181 numerical pair

   Source bytes: 5,812,694,831

   Manifest SHA-256:
   `9160eff702b36691cb21a15b6decfa23c9036c5d11d59a3f2f42c68e7158030e`

   Disposition: Proposal only; receive actual Wave6 publication first; later
   exact two-URL allowlist change.

The common source review SHA-256 is
`1c95ba86ea4e2cf8627cd7a19f34b3dd875b1e71f6cb2c02c461593d3b0c70c4`. Current
local registry inspection finds 23 inputs and 23 registered releases, only Wave5
newly registered, with the original 29-row dataset denominator intact and
`consumer_stages` empty. Source notices, mixed-tissue/repeat caveats and all
scientific holds remain. Read-only final reconciliation independently verified
that the V01 extraction hold and clinical-source reason now acknowledge the
received current-use institutional determination while retaining real
event-byte/access, source-specific authority, clinical-QC,
independent-annotation and method/N1 needs. No status or requires field changed.

## Adversarial challenge and decision

Actual challenges tested whole-release accounting at one byte below the reserve
boundary; cache retention on dry-run/failure; and an after-publication
disk-measurement error. Independent destination inspection also falsified the
original NOTICE-link assumption and verified its repair. No dedicated third
red-team context was run.

The strongest remaining alternative is that a real job can still exhaust disk
because SDK/cache overhead or concurrent use exceeds the reserve. Mocked budget
tests do not measure peak SDK storage, and HEAD lengths do not replace the next
full-byte source verification. No bulk capacity stress test, new native cohort
analysis or actual Wave5 publication was performed by this review.

**Decision:** integrate the exact reviewed guard and activate Wave5 only,
subject to existing mandatory verification. Retain the actual publisher source
hashes, measured space, immutable Hub revision and read-back before activating
Wave6. Do not promote registration or engineering success into scientific
admission, N1 freeze or a full-acquisition completion claim.

The paired JSON indexes the source review, final proposals, exact code, actual
review messages, final local registry blobs, the root integrated Strict attempt
and the existing `disk-budget-qualification.json` evidence supplement. Retain
that supplement once if copying the review into the repository; final hosted
artifacts remain separate receiving evidence.
