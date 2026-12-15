# Badge and release readiness — 15 December 2026

This assessment binds repository revision
`0364ee3d7f768924a6b8fbb1e98eab3c7074ba6b`. It prepares evidence for the
existing A04/A06/A07 work. Current milestone readiness remains in
[Conductor](../../../conductor/dependencies.json).

## OpenSSF Best Practices assessment

The root [.bestpractices.json](../../../.bestpractices.json) contains proposed
answers for all **67** active Passing criteria in the official
[criteria definition][criteria] at `3f0d74b0cd6039bcee6cde39beb805de98a2e786`.
[The machine assessment](openssf-passing-assessment.json) records the scope,
source, requirement levels, applicability and justification for every answer.
Two policy answers originally bound the candidate contribution guide by
SHA-256. Its automated-test requirement is now in
[the received policy][received-policy] at
`2043a51896f6999103bee2c1982a0547680291d9`. A GitHub blob read-back matches
the candidate hash. The original source-bound inventory and candidate history
remain unchanged.

There are **37 proposed Met**, **4 Unmet**, **2 N/A** and **24 Unknown**
answers. These counts are not a badge score or a programme acceptance.
The [older nine-group CII report][older] remains unchanged; it covers a useful
subset of local controls, not the complete Passing questionnaire.

OpenSSF project [18196][openssf-project] is now registered, with its Passing
assessment in progress. The initial preparation claimed no registration.
The integrator's verified provider read-back on 15 December 2026 records
**61% progress**, **37 Met**, **4 Unmet**, **2 N/A** and **24 Unknown** across
all **67** criteria. These saved provider answers are a separate observation
from the candidate inventory above. A Passing badge has not been earned.
The [receiving review][provider-review] is the record for authenticated
provider observations.

BadgeApp can import the root JSON as proposed answers. Its official
[repository-import guidance][import] says unknown answers are ignored.
The reviewed answers have been saved. The `test_policy` and
`tests_documented_added` answers were initially held Unknown externally
pending receiving. Both are now saved Met, using the verified, immutable
source of the received contribution guide.

The missing releases, tags and published release notes are actual observed
gaps. The current release and tag collections were empty. The source
component manifests' `0.1.0` fields are not published repository versions.
The [release procedure](../../software-release.md) and
[Unreleased changelog](../../../CHANGELOG.md) prepare the next step.

Other unknowns require current execution or evidence: full build/coverage
results, complete issue-response samples, private reporting availability and
history, developer security knowledge, effective cryptographic settings and
finding resolution. Do not change them to Met merely because a workflow exists.

The source includes six C reference/test helpers. Python fuzzing receipts
do not demonstrate memory-safety instrumentation for those helpers.
The private reporting fallback in SECURITY.md does not establish that
GitHub's private reporting feature is enabled.

### Complete Passing answer inventory

The machine assessment and import file contain the source links and detailed
reasoning. Topic labels below are our summaries; the official criteria remain
authoritative.

| Official criterion | Proposed answer | Assessed topic |
| --- | --- | --- |
| `description_good` | Met | Purpose and scope |
| `interact` | Met | Obtain, discuss and contribute |
| `contribution` | Met | Contribution process |
| `contribution_requirements` | Met | Contribution requirements |
| `floss_license` | Met | Software licence |
| `floss_license_osi` | Met | Recognised software licence |
| `license_location` | Met | Published licence text |
| `documentation_basics` | Met | Usage documentation |
| `documentation_interface` | Met | Input and output documentation |
| `sites_https` | Met | HTTPS project locations |
| `discussion` | Met | Public discussion route |
| `english` | Met | English documentation and reports |
| `maintained` | Met | Current maintenance |
| `repo_public` | Met | Public source access |
| `repo_track` | Met | Attributed version history |
| `repo_interim` | Met | Reviewable intermediate versions |
| `repo_distributed` | Met | Distributed version control |
| `version_unique` | Unmet | Published version identities |
| `version_semver` | Unmet | Release numbering |
| `version_tags` | Unmet | Release tags |
| `release_notes` | Unmet | Published release notes |
| `release_notes_vulns` | N/A | Security fixes in release notes |
| `report_process` | Met | Issue submission process |
| `report_tracker` | Met | Issue tracking |
| `report_responses` | Unknown | Defect-response history |
| `enhancement_responses` | Unknown | Enhancement-response history |
| `report_archive` | Met | Searchable issue archive |
| `vulnerability_report_process` | Met | Security reporting instructions |
| `vulnerability_report_private` | Unknown | Available private reporting route |
| `vulnerability_report_response` | Unknown | Security-response history |
| `build` | Unknown | Observed working build |
| `build_common_tools` | Met | Standard build tools |
| `build_floss_tools` | Met | Open build toolchain |
| `test` | Met | Public automated tests |
| `test_invocation` | Met | Standard test invocation |
| `test_most` | Unknown | Breadth of test coverage |
| `test_continuous_integration` | Met | Continuous integration |
| `test_policy` | Met | Tests for new functionality |
| `tests_are_added` | Unknown | Observed test additions |
| `tests_documented_added` | Met | Documented new-test expectation |
| `warnings` | Met | Compiler and lint diagnostics |
| `warnings_fixed` | Unknown | Current diagnostic resolution |
| `warnings_strict` | Met | Strict diagnostic settings |
| `know_secure_design` | Unknown | Developer secure-design knowledge |
| `know_common_errors` | Unknown | Developer vulnerability knowledge |
| `crypto_published` | Met | Established cryptographic primitives |
| `crypto_call` | Met | Use of cryptographic libraries |
| `crypto_floss` | Met | Open cryptographic implementations |
| `crypto_keylength` | Unknown | Cryptographic parameter limits |
| `crypto_working` | Unknown | Algorithm and mode review |
| `crypto_weaknesses` | Unknown | Weak cryptographic dependencies |
| `crypto_pfs` | Unknown | Forward secrecy |
| `crypto_password_storage` | N/A | External-user password storage |
| `crypto_random` | Unknown | Key and nonce generation |
| `delivery_mitm` | Met | Protected delivery transport |
| `delivery_unsigned` | Unknown | Checksum retrieval security |
| `vulnerabilities_fixed_60_days` | Unknown | Age of known vulnerabilities |
| `vulnerabilities_critical_fixed` | Unknown | Critical vulnerability fixes |
| `no_leaked_credentials` | Unknown | Current credential-exposure evidence |
| `static_analysis` | Unknown | Pre-release static analysis |
| `static_analysis_common_vulnerabilities` | Met | Vulnerability-focused rules |
| `static_analysis_fixed` | Unknown | Static finding resolution |
| `static_analysis_often` | Met | Frequent static analysis |
| `dynamic_analysis` | Unknown | Pre-release dynamic analysis |
| `dynamic_analysis_unsafe` | Unknown | Memory-unsafe helper coverage |
| `dynamic_analysis_enable_assertions` | Met | Dynamic analysis assertions |
| `dynamic_analysis_fixed` | Unknown | Dynamic finding resolution |

## REUSE and release rights

The [licensing inventory](licensing-inventory.json) counts every tracked
entry and lists source, fixture, upstream and notice paths with their Git
blob identities. Remaining research and configuration groups are counted
and unassessed. These review partitions are not new licence assignments.
The [rights assessment](reuse-and-release-rights.md) identifies inherited
notices, unknown mappings and safe next actions.

No whole-repository REUSE result, API registration or compliance badge is
claimed. No imported material is assigned Apache-2.0 to make a linter pass.
The repository's original software licence and its source-specific research
rights remain distinct.

## Citation and numerical evidence

Use [CITATION.cff](../../../CITATION.cff) as the existing citation and Zenodo
metadata source. Zenodo accepts it directly. A second `.zenodo.json` is
unnecessary for the current fields and would override CFF during archiving.
Version, publication date and DOI must come from an actual reviewed release
and deposit.

A workflow badge for
[Native reference method qualification](../../../.github/workflows/native-reference.yml)
can accurately describe **Reference fixture checks**. It shows the selected
workflow's run status. It does not establish completion of every analysis,
all platforms, data admission, clinical validity or a release's entire
numerical contract. The workflow is path-filtered, so consult the run's source
revision and the applicable [T07 contract][t07] before extending its scope.

## Validation and receiving boundary

The integrator's baseline attempt could not install the pinned environment
because the workspace filesystem was full. The native hook attempt lacked
the required scanner paths. Those failures remain failures. Full hosted
current-base hook replay and required checks must precede receiving.

This contribution validates JSON shape, exact official criterion membership,
allowed statuses, required justification URLs and the file inventory.
It does not replace the repository's full verification command.
Actual checks and the independent review belong to the same work package;
no scientific milestone is promoted by this preparation.

[criteria]: https://github.com/ossf/best-practices-badge/blob/3f0d74b0cd6039bcee6cde39beb805de98a2e786/criteria/criteria.yml
[import]: https://github.com/ossf/best-practices-badge/blob/3f0d74b0cd6039bcee6cde39beb805de98a2e786/docs/bestpractices-json.md
[openssf-project]: https://www.bestpractices.dev/en/projects/18196/passing
[provider-review]: ../assurance-badges-2026-12-15/review.json
[received-policy]: https://github.com/edithatogo/rare-venomics/blob/2043a51896f6999103bee2c1982a0547680291d9/CONTRIBUTING.md
[older]: ../cii-renovate-readiness-2026-12-15/README.md
[t07]: ../../../conductor/tracks/t07-backend-qualification/selected-contract.md
