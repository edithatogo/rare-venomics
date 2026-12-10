# Consolidated A01–A08 assurance

This is the evidence index for **WP-ASSURANCE-01**, requested 11 December 2026.
One candidate integrates the remaining applicable controls, their independent
reviews, actual component checks and the existing trusted metadata release.
The [Conductor plan][plan] and dependency graph retain unresolved parent gates.
This index is not an additional readiness ledger.

## Received prerequisite

[PR #207][pr207] is merged at
`6074b9fb3fa28931b7521069782aab98ae49dde1`. Independent receiving verified all
eleven changed blobs and the exact candidate/main tree. All four required
app-bound candidate checks passed. The [receiving-main Strict run][strict207]
passed all 44 checks, with 487 harness tests and 115 publisher tests; five
explicit numerical-runtime skips remain identified. Both candidate and main
artifacts were downloaded, hashed and checked for archive integrity.

The [public receiving receipt](pr207-receiving.json) preserves these identities
without signed download URLs or raw logs. Its FAIR run failed HTTP 403 before
assessment; that failure is retained separately from actual local assessment.

## Evidence by control

### A01–A03: policy, supply chain and health

[Security assessment][security] maps all 24 current OSPS Level 1 controls to
evidence and unknowns. Official Security Insights v2.2.0 schema validation and
eight invalid fixtures were actually executed. The schema's original licence
is retained. [Independent review](review-supply-chain.json) reproduced the
mapping, source identities and validation. Central classification, Codecov
and FAIR opt-in are received; earlier contrary status text is corrected.

The existing six-tool health action, Scorecard, Zizmor and scoped Python SAST
remain the established controls. New read-only CodeQL jobs cover actions,
Python and Rust, using a checksum-verified official bundle. Central Grype
receives the actual resolved publisher runtime inventory. Their current
candidate executions and finding dispositions are required before receiving.
No default CodeQL setting, scan coverage or numerical Scorecard pass is inferred.
Optional alint qualification remains deferred after actual upstream failures.

### A04: research-software metadata

[FAIR/Hub assessment](fair-hub.md) records official CFF validation, pinned
CodeMeta expansion, ARDC question-level evidence and component-specific
pyOpenSci applicability. ARDC release-version policy remains unassessed:
immutable Git identity does not establish incremented software releases.

Exact-source howfairis 0.14.2 executed against received main and reported
**3/5**: repository, licence and citation true; registry and checklist false.
The upstream exit 1 is its missing-badge request, preserved in the raw evidence.
The [qualified capture](fair-cli-capture-qualification.json) distinguishes that
completed advisory result from partial output, network failure and timeout.
Ten capture tests cover that boundary, including retained launch failures.
Its isolated runtime
and build backend are hash-locked; publisher dependencies are unchanged.
No badge, DOI, external registry submission or certification is fabricated.

### A05: advanced verification

[Advanced verification](a05-advanced-verification.md) records seeded property,
metamorphic and recovery checks against existing production functions. Fourteen
property/accounting tests passed; eleven selected isolated faults were killed,
with zero survivors or execution errors. [Independent review][review-tests]
replayed these checks and verified the BH expectations against SciPy.
These are bounded synthetic checks, not exhaustive correctness or a live
provider outage. Existing numerical tolerances and scientific inputs are intact.

### A06: release assurance

The [release contract](a06-release-contract.md) uses the actual received
metadata manifest as its subject. The existing trusted publisher verifies its
immutable Hub bytes, preserves original release provenance, creates an
attestation and retains scan/resource evidence. A separate job with only read
permissions authenticates the fixed source, digest, signer, hosted builder and
producer run attempt. Actual positive and four negative controls remain part
of the receiving execution.

[Independent workflow review](workflow-review-final.json) accepted the source
after repairing the official bundle checksum, verifier credential separation
and original/current producer distinction. [Initial findings][workflow-first]
are preserved. This review does not claim an existing signature or a SLSA level.
The subject contains metadata and notices, not a released software executable;
its mixed source-specific rights remain explicit. A publisher runtime inventory
does not relicense source data or establish raw-archive malware clearance.

### A07: operational observations

[Operational analysis](operations.md) uses captured input only: 302 returned
main-push records select 269 runs in 14 workflow families over the fixed
14-day window. Independent review repaired completion ordering and window
censoring; [final replay](review-a07-final.json) matched the corrected output.
Timestamp bounds and recovery proxies are labelled explicitly. The retained
schedule response and moving artifact sample do not imply complete monitoring
or an account storage census. Existing central collection and schedules remain.

Renovate dashboard activity and shared-preset source are positive evidence,
but its effective provider configuration is still unverified. Dependabot is
retained pending that migration gate. No second scheduler or merge writer is
introduced. Actual new release resource measurements belong to its execution.

### A08: Hub metadata and coverage

The [readback receipt](fair-hub-input-readback.json) verifies 30 registered
releases: 171 downloaded SHA-256 and 78 LFS SHA-256 observations. Their 220
manifest entries represent 209 unique current payload paths, not participants
or independent cohorts. [Independent review](review-fair-hub.json) verified
the projection and guarded publication plan. Croissant loads all 30 metadata
records offline and rejects invalid columns. BioCroissant's inspected upstream
schema/validator is unimplemented; no extension conformance is claimed.

The provider reports 201 paths antivirus-safe and **eight unscanned**. Existing
selected archive validation is complementary structural evidence and does not
clear those whole objects. These are retained coverage gaps. The candidate
preserves source-specific rights and disabled Dataset Viewer; it introduces no
new model loader or scientific admission.

## Integration and receiving

All review repairs remain in this single work package. Current-base installed
hook replay, full Strict/privacy/dependency/Codecov and applicable assurance
jobs, independent final-head review, protected integration and main receiving
are required. Component success and predecessor CI do not substitute for them.
The metadata release must use the fixed `publication-plan.json` through the
existing `pipeline.py publish-inputs` route and current-main Strict gate.

Parallel acquisition PR #209 can change both the canonical release registry
and Hub card preimage. The exact guard must fail if that card has changed.
Any necessary refresh must receive the new immutable inventory, preserve the
new notices, regenerate metadata and undergo bounded revalidation and review.
Changing the guard alone would not be an acceptable reconciliation.

Account/access/recovery observations, review-thread enforcement at the last
readback, effective Renovate configuration and the eight unscanned originals
remain unresolved. They are distinct from the authorised hosted work awaiting
execution. Existing scientific and numerical scopes and the unsent Irukandji
access request are outside this package.

[plan]: ../../../conductor/tracks/t00-assurance/plan.md
[pr207]: https://github.com/edithatogo/rare-venomics/pull/207
[strict207]: https://github.com/edithatogo/rare-venomics/actions/runs/48642702776
[security]: ../../security-assurance.md
[review-tests]: review-a05-a07-original.json
[workflow-first]: review-workflow-original.json
