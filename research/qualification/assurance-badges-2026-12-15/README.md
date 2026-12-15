# Assurance and badge implementation — 15 December 2026

This is the bounded badge continuation of
[WP-ASSURANCE-01](../../../conductor/work-packages/WP-ASSURANCE-01.json).
The initial inspected source is
`0364ee3d7f768924a6b8fbb1e98eab3c7074ba6b`. The nonoverlapping T03 provenance
increment is received at `97eb655e0bbd1ce2da9b876cc3253922a46d6591` before
candidate integration. PR #305's nonoverlapping T06 changes are then received
at `cdc034eefbfb8074ae1a3685e4a87864e4205439` for the updated candidate.
Wider A01–A08 and scientific milestones remain open.

## Changes and evidence

| Change | Evidence and limit |
| --- | --- |
| FAIR HTTP observation and bounded retries | [Execution receipt](fair-qualification.json); 18 focused tests and six actual pinned-CLI regression scenarios. Missing recommendations remain advisory; swallowed HTTP failures invalidate the assessment. |
| Signed ALint v0.24.0 | [Native tool qualification](tool-qualification.md) and [pins](tool-qualification.json); unchanged bundled OSS/Actions rules, native finding severities and hosted positive/negative controls. |
| RepoHealth v0.5.3 | The same qualification retains checksum identity, complete-history input, raw findings, observation date and native failure controls. No score threshold or invented history is used. |
| Evidence-backed README badges | Existing CI/Codecov plus repository assurance, published Scorecard, original-code licence and CFF citation. [Scope and interpretation](../../software-assurance.md) are explicit. |
| Best Practices preparation | [Complete Passing assessment](../badge-readiness-2026-12-15/README.md) and native proposed-answer import. Neither is a registration or an awarded badge. |
| Citable release preparation | Consistent author ORCID, the native CFF metadata source, Unreleased changelog and [release procedure](../../software-release.md). Actual tag, release and DOI remain distinct receiving steps. |
| REUSE applicability | [Source-specific rights assessment](../badge-readiness-2026-12-15/reuse-and-release-rights.md); no blanket licence assignment or unexecuted compliance claim. |

The [prior receiving receipt](prior-receiving.json) preserves PR #299's actual
main-run outcomes, including its failed publisher run. Earlier retained FAIR
results remain historical; the original 1/5 run did not retain the HTTP status
needed to prove its exact cause. The new regression executes the actual pinned
upstream CLI and reproduces the swallowed-error path.

## Qualification boundary

The [baseline receipt](baseline.json) records an unsuccessful frozen-runtime
installation caused by filesystem capacity, before the full verifier could
run. Native-hook installation also lacked the explicit qualified scanner paths.
Those attempts are not passes. Focused tests use a compatible existing runtime;
the isolated FAIR runtime uses the unchanged hash-locked requirements.

The integrator independently replayed 25 FAIR/metadata unit tests successfully.
The complete candidate still needs the repository's actual hosted installed-hook
replay on the current-base merge tree, full Strict/privacy/dependency/Codecov,
applicable assurance execution and independent final-source review. API staging
does not satisfy those acceptance gates. Before delivery, verify the receiving
main tree and its actual workflow outcomes.

ALint and RepoHealth are added to the existing assurance workflow. Their initial
source review is not a claim of binary execution; preserve the real hosted
artifacts and any failed qualification attempts. The four existing server-required
contexts and the zero-required-human-approval policy stay as configured.

[Independent scoped reviews](review.json) record actual separate reviewers,
source hashes, attempted falsification and repaired findings. The conservative
Retry-After repair was independently replayed; unparsed dates stop retries.

## External outcomes

The public Scorecard API was read and returned 7.4 for the initial source.
Best Practices and Zenodo showed sign-in pages in the available browser session.
An authenticated maintainer session and actual provider receipts are still
needed for an entry submission or archival DOI. The full-source archival rights
review also remains incomplete. None of these account or rights conditions is
treated as evidence of completed scientific work.
