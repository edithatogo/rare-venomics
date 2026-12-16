# Security and supply-chain assurance

This is the A01–A03 contribution to the consolidated A01–A08 work package.
The [machine assessment][assessment] binds the observed source, provider
settings, exact schema and qualification outcomes. This assessment is not a
security certification. Its initial repository observation is
`97cdfe1d05c004f2b516219c934961b84e823315`; receiving the integrated candidate
requires its own current checks and review.

The [16 December follow-through][followthrough] records later provider settings,
scanner runs and candidate changes. The [crypto and memory evidence][memory]
adds source-bound TLS review and actual native memory diagnostics. Historical
observations below retain their original source scope; later evidence does not
retroactively qualify an earlier tree.

## Control ownership and observed coverage

Central [repository standards][central] classifies this repository as a public
data pipeline with the high-risk supply-chain profile. Its registry identifies
GitHub repository ID `1467227964`, verified Codecov OIDC uploads and the
explicit FAIR request. The profile keeps zero mandatory human approvals.

The observed [main ruleset][ruleset] blocks deletion and non-fast-forward
updates, requires a PR and four app-bound checks, and requires the current base.
Its bypass list is empty. The four checks are `strict-verification`,
`privacy-and-secrets`, `dependency-review` and `codecov/patch`.
Review-thread resolution was **not enforced** at the recorded observation.
A documented procedure or a green run does not change that setting.

The observed main runs passed [Strict CI][strict],
[repository assurance][health]
and [Scorecard][scorecard]. Main's dependency-review job was skipped because
that comparison belongs to PRs; the skip is not a dependency-review pass.
The current-base candidate needs the actual PR comparison and Codecov result.

Universal health runs the existing six-tool central action. Workflow security
uses Zizmor with strict workflow collection and actionlint with ShellCheck in
the existing verification routes. The Python OpenGrep pilot scans the publisher
component, not all Python, Rust or R code. Its two exact reviewed findings
remain visible in the [finding disposition][opengrep]. A successful scoped
result is not proof of complete repository SAST coverage. Scorecard values are
diagnostic and have no arbitrary numeric acceptance threshold.

## OSPS Level 1 evidence map

The [OpenSSF baseline][osps] is version **2026.08.28**. Its 24 Level 1 controls
are mapped individually in the machine assessment. The following dispositions
refer to the observed source and candidate documentation; they do not infer
unavailable account or provider settings.

- **AC-01.01:** MFA enforcement is unobserved. No recovery codes, personal
  account settings or access tokens were requested or inspected.
- **AC-02.01:** collaborator permission assignment is unobserved. The
  sole-maintainer profile does not prove effective access grants.
- **AC-03.01 and AC-03.02:** the active PR rule, empty bypass list, deletion
  prohibition and strict status checks provide observed enforcement evidence.
- **BR-01.01:** fixed workflow consumers and validated inputs are implemented;
  current workflow-security and strict receipts provide bounded evidence.
- **BR-01.03:** untrusted PR checks use hosted execution and read-only
  repository access; publication credentials remain restricted to trusted main.
  Codecov OIDC is explicitly scoped and is not a general write credential.
- **BR-03.01 and BR-03.02:** official code and data distribution uses GitHub and
  Hugging Face over HTTPS. This does not establish archival permanence.
- **BR-07.01:** staged, source and history secret/privacy gates are implemented
  with exact reviewed historical dispositions and explicit coverage limits.
- **DO-01.01:** README, catalogue and publisher guides cover the current public
  tools; private scientific execution has its separate admission instructions.
- **DO-02.01:** the contribution guide gives the ordinary defect reporting path;
  security reports follow the separate security policy.
- **GV-02.01 and GV-03.01:** public issues and PRs support discussion, and the
  local contribution guide supplies scope, commands and acceptance conditions.
- **LE-02.01 and LE-03.01:** original code carries the Apache-2.0 licence in the
  root LICENSE. Imported code and research data retain separate rights.
- **LE-02.02 and LE-03.02:** released software assets require an actual asset
  inventory and licence receipt. Source licensing alone cannot clear these
  release conditions; use the A06 release-subject evidence.
- **QA-01.01 and QA-01.02:** the canonical public repository and retained Git
  history provide readable source and change attribution.
- **QA-02.01:** both Cargo workspaces and the publisher Python environment have
  declared, locked dependencies; reference R runtime pins remain separate.
- **QA-04.01:** the integration guide, crosswalk and Security Insights file
  identify the code repository, separate limma fork and shared owners.
- **QA-05.01:** the bounded tracked-file inventory found no generated executable
  binary. The executable native-hook wrapper is source text. The external
  Conductor gitlink is separately pinned and was not recursively inspected.
- **QA-05.02:** the only detected tracked binary was the retained Hub
  screenshot, visually reviewed as readable historical publication evidence. This
  is not a malware scan or review of external submodule contents.
- **VM-02.01:** the authenticated owner UI was checked on 16 December 2026 and
  confirmed private vulnerability reporting enabled. SECURITY.md now links to
  the verified private reporting form. Secret scanning, push protection and
  the dependency graph were also enabled; Dependabot alerts were enabled and
  read back during this follow-through. No private report content was read and
  no historical response-time claim follows from those settings.

Higher levels are assessed only where relevant to actual releases and the
sole-maintainer model. No blanket Level 1 conformity claim follows while account
controls and applicable released-asset conditions lack evidence.

## Security Insights and scanner applicability

[security-insights.yml](../security-insights.yml) uses official **v2.2.0**,
resolved to commit `701ac2a02ef17fc8b316f5df685428773c51372a`.
The exact released CUE schema is retained with its licence and source digest.
The upstream main branch contains unreleased changes, so it is not the schema
authority for this file. Actual CUE validation and deliberately invalid cases
are recorded in the machine assessment. Validation checks document structure;
it does not establish the truth or independence of its declarations.

[CodeQL][codeql] now has actual Python, Rust and GitHub Actions runs. The digest-verified
artifacts from [run 49654392862][current-health] on
`acff81187f583a468b25f25f383148b44ec2cdd0` contain seven Python findings and no
Rust or Actions findings. The Python findings concern URL-substring dispatch
in two offline test mocks. A parsed-host correction passed hostile-host tests,
but full verification rejected it because both test files are pinned immutable
payloads in historical releases. Their exact original bytes are preserved.
The seven findings remain visible with their native severity and source-bound
offline-fixture disposition; no production exploit was established and no
alert is claimed cleared. The [static analysis baseline][static-baseline]
retains the native findings and individual
OpenGrep/Qodana applicability reviews. R scientific semantics still require
their specialist tests. A successful job does not mean every diagnostic is
resolved or that provider alert state was independently verified.

[ALint][alint] is implemented with the qualified 0.24.0 tool and a retained
native report. At the same observed source it reported 13 notes: two missing
governance documents and eleven formatting notes on preserved evidence or
upstream source. The candidate addresses the governance gaps; native rerun
remains required. Those preserved-byte findings are not silently reformatted
or suppressed. RepoHealth 0.5.3 also ran its 36 checks and reported 72/B-.
That diagnostic score has no newly imposed acceptance threshold. See the
follow-through record for exact versions, artifacts and source identities.

## Cryptographic configuration and native memory diagnostics

The [source audit][memory] traces the catalogue's locked reqwest/Rustls/AWS-LC
route and the publisher's installed Python/OpenSSL and Hugging Face HTTP
route. It verifies the Rust crate archives against the committed Cargo lock
checksums. The inspected TLS defaults verify certificates and hostnames,
provide TLS 1.2/1.3 and forward-secret key exchange, and delegate key/nonce
randomness to their cryptographic libraries. The actual Python 3.15.2 context
used OpenSSL 3.5.10, minimum TLS 1.2, security level 2 and required peer
certificates. These are configuration and source observations; they do not
claim measured negotiation with every remote endpoint or FIPS certification.

Full payload SHA-256 and size checks remain mandatory. Git-format SHA-1 and
optional provider MD5 values are compatibility identities marked
`usedforsecurity=False`, with individual native scanner dispositions retained.
They do not replace the stronger payload check. Publisher/acquisition URLs
use verified HTTPS and reject redirects. The general catalogue and Hub clients
retain their library redirect behavior, so the audit does not assert an
enforced HTTPS-only policy for every possible redirect. Runtime trust-root
configuration remains an explicit trusted input.

Five unchanged C helpers have actually executed under AddressSanitizer and
UndefinedBehaviorSanitizer in the local Linux qualification. They cover the
complete EPIC/EPICv2 reference census, the frozen 22-cell mapping fixture,
the 24-case invented IDAT corpus, the existing 512-probe QC regression, and
all six technical-array stages on both frozen public GM12878 cell-line inputs.
All fourteen technical output hashes match the historical C execution.
The four pre-existing malformed IDAT accepts remain visible; neither reader
qualification nor scientific admission is promoted by a clean memory run.

Separate intentional ASan and UBSan defects fail, their safe controls pass,
and an actual ASan shadow-memory startup failure is retained as a failure.
Explicit sanitizer mode replaces only the incompatible virtual-address cap
with an ASan physical-memory bound and retains other process limits. Ordinary
routes keep their previous limits. The sixth helper, the R/BLAS state probe,
has instrumentation wired into its existing pinned hosted job; no local R
runtime was available, so its actual supported hosted execution remains a
hold. LeakSanitizer failed in the ptrace environment and is explicitly outside
this qualification. These diagnostics provide bounded memory-access evidence,
not complete memory-safety, leak, third-party-library or scientific assurance.

## Dependency and release policy

Keep exact language locks, immutable action references and the existing frozen
RustSec, pip-audit and PR dependency review. Known findings retain their
individual applicability, source and disposition; absence of a fixed upgrade
does not make a finding disappear. Tool or service failure is an error, not an
empty result. Historical optional-backend findings do not alter the qualified
R scientific contract.

Renovate migration requires a first successful run demonstrating the effective
inherited configuration. A dashboard, config-validator pass or copied preset
alone does not supply that observation. Keep Dependabot until the receiving
evidence clears the existing central removal gate. Use A07 for the actual bot
observation and measured operational window; do not add another scheduler.

The [central Grype action][grype] accepts a resolved CycloneDX/SPDX inventory or
an immutable image digest. It records database and source identity and fails on
operational errors. Advisory findings remain findings; they are not clean
scans. Apply the action to a genuine built release subject under A06 rather
than labelling a Cargo dependency inventory an SBOM. Verify the published
subject's digest, source revision and trusted producer independently.

## Owner recovery procedure

The owner retains the GitHub account recovery route and provider-managed MFA
recovery materials outside this repository. Their availability has not been
tested here, and no secret recovery information belongs in public evidence.

For an ordinary CI or repository failure:

1. Record the failing revision, check, run attempt and bounded error. Preserve
   the failed receipt and distinguish a provider outage or rate limit from a
   source defect.
2. Recover from the last received Git revision in a clean checkout. Restore
   pinned tooling and use the existing verification command; do not reuse an
   unrelated cached success.
3. Prepare a repair or revert through a PR and the same protected checks.
   Resolve review findings and verify the actual receiving-main tree.
4. For a release problem, retain immutable old objects, suspend the affected
   promotion, and issue a new reviewed manifest or correction. Read back exact
   bytes at the pinned provider revision before resuming its consumer.
5. If account access or a required provider setting is unavailable, use the
   provider's owner recovery/support route. Record the affected hold; do not
   disable protections, expose credentials or imply a successful recovery drill.

This establishes the procedure without claiming that account recovery, provider
settings changes or a live destructive recovery exercise occurred.

[assessment]: qualification/assurance-2026-12-11/supply-chain-assessment.json
[followthrough]: qualification/assurance-followthrough-2026-12-16/qualification.json
[memory]: qualification/assurance-followthrough-2026-12-16/crypto-memory-evidence.json
[static-baseline]: qualification/assurance-followthrough-2026-12-16/static-analysis-baseline.json
[current-health]: https://github.com/edithatogo/rare-venomics/actions/runs/49654392862
[central]: https://github.com/edithatogo/repository-standards/tree/57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf
[ruleset]: https://github.com/edithatogo/rare-venomics/rules/28329335
[strict]: https://github.com/edithatogo/rare-venomics/actions/runs/48640245893
[health]: https://github.com/edithatogo/rare-venomics/actions/runs/48640246531
[scorecard]: https://github.com/edithatogo/rare-venomics/actions/runs/48640245837
[opengrep]: ../.github/opengrep-reviewed-findings.json
[osps]: https://github.com/ossf/security-baseline/blob/4fde524604151efa4f5bbe5a08e49e866d2c7af9/docs/versions/2026-08-28.md
[codeql]: https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configure-code-scanning
[alint]: https://alint.org/docs/getting-started/installation/
[grype]: https://github.com/edithatogo/repository-standards/blob/57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf/.github/actions/grype-scan/action.yml
