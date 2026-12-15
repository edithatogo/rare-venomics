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

- **FAIR HTTP observation and bounded retries:**
  [Execution receipt](fair-qualification.json); 18 focused tests and six actual
  pinned-CLI regression scenarios. Missing recommendations remain advisory;
  swallowed HTTP failures invalidate the assessment.
- **Signed ALint v0.24.0:**
  [Native tool qualification](tool-qualification.md) and
  [pins](tool-qualification.json); unchanged bundled OSS/Actions rules, native
  finding severities and hosted positive/negative controls.
- **RepoHealth v0.5.3:** The same qualification retains checksum identity,
  complete-history input, raw findings, observation date and native failure
  controls. No score threshold or invented history is used.
- **Evidence-backed README badges:** Existing CI/Codecov plus repository
  assurance, published Scorecard, original-code licence and CFF citation.
  [Scope and interpretation](../../software-assurance.md) are explicit.
- **Best Practices:** Project [18196][best-practices] is registered and in
  progress. The [complete assessment][passing-assessment] and native answer
  import retain unknowns; Passing has not been achieved.
- **Citable release preparation:** Consistent author ORCID, the native CFF
  metadata source, Unreleased changelog and
  [release procedure](../../software-release.md). Actual tag, release and DOI
  remain distinct receiving steps.
- **REUSE applicability:**
  [Source-specific rights assessment](../badge-readiness-2026-12-15/reuse-and-release-rights.md);
  no blanket licence assignment or unexecuted compliance claim.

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

ALint and RepoHealth run in the existing assurance workflow. Candidate
`bbcf3e099733722de3732042646d776b6af43e3e` passed both tools' native controls:
ALint retained 13 informational notes; RepoHealth reported an advisory 72/100
across 2,508 files. The repaired FAIR capture completed at 3/5 with actual
HTTP status observations. Strict passed 43 of 44 checks, then the Markdown
repairs were received in the next candidate. The subsequent current-base
candidate `67b7143061daae0c629b9c654d832688d1af76c6` passed all 44 native
checks, all nine assurance jobs and all four required provider checks.

PR #316 was merged as `2043a51896f6999103bee2c1982a0547680291d9`. Its entire
tree and all 29 changed blobs match the qualified candidate. The receiving
ALint, RepoHealth and Universal health jobs passed on that main source.
RepoHealth's main report covers 2,518 files and remains 72/100; ALint retains
the same 13 notes. The [review receipt](review.json) records these observations
and failed attempts. The later registration evidence requires fresh checks.
The existing four required contexts and zero required human approvals remain.

[Independent scoped reviews](review.json) record actual separate reviewers,
source hashes, attempted falsification and repaired findings. The conservative
Retry-After repair was independently replayed; unparsed dates stop retries.

## External outcomes

The public Scorecard API was read and returned 7.4 for the initial source.
The owner subsequently signed in to both external services. Best Practices
project [18196][best-practices] was created and its assessment remains in
progress. Its saved assessment shows 61%, with 37 Met, four Unmet, two N/A and
24 Unknown answers across all 67 criteria.

Zenodo initially stalled at GitHub authorization. The owner approved the
requested public-repository scope and completed authorization. A fresh native
repository sync succeeded, and repository 1467227964 was enabled. Reloading
its [preservation settings][zenodo-settings] confirmed ON and that the first
release is still awaited. No release or DOI was created. The full-source
archival rights review and actual release/DOI remain incomplete; the
[release guide](../../software-release.md) governs that separate step.

[best-practices]: https://www.bestpractices.dev/en/projects/18196/passing
[passing-assessment]: ../badge-readiness-2026-12-15/README.md
[zenodo-settings]: https://zenodo.org/account/settings/vcs/github/repository/1467227964
