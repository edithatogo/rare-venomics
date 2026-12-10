# Strict development and CI contract

Updated 23 November 2026. This is the repository's implementation of the
applicable central standards, not a second policy authority. Code verification,
hosted provider acceptance, official owner-device qualification and scientific
admission remain separate outcomes.

## One command from the outset

Prerequisites are Git, the official rustup installation and uv **0.13.13**. From
a complete checkout, first prepare the pinned external privacy tooling and
install the native hook as described below. The deep-history check uses those
same three clone-local tooling paths, including for standalone verification.
Then run:

```sh
uv sync --project tools/hf-release --frozen --python 3.15.2
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/bootstrap.py
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

Run verification before new implementation to expose the baseline, and after the
bounded change. Missing tools, mismatched versions, unavailable advisory
services, failed commands and absent generated coverage are failures. The
default command is strict; there is no permissive profile. `--deep` adds a full
reachable-history secret scan, including changes introduced by merge commits,
and rejects a shallow checkout. It does not replace the central privacy guard.
History findings use the pinned central scanner's exact reviewed-nonsecret
registry. Counts distinguish detected, individually reviewed and still-blocking
findings; native logs retain hashed paths. The current-source default-rule scan
is unchanged, and staged findings remain ineligible for that history admission.

The bootstrap pins Rust **1.95.0**, cargo-llvm-cov **0.8.7**, cargo-audit
**0.23.0**, Gitleaks **8.30.1** and actionlint **1.7.12**. Native release
checksum manifests are themselves SHA-256 pinned; only the verified expected
binary is extracted. Development-only Python dependencies are locked in the
existing publisher project: Ruff **0.15.13**, Pyright **1.1.409**, coverage
**7.17.4** and pip-audit **2.10.1**. These are verification tools; the Rust
catalogue gains no runtime dependencies.

The template's 90% changed-line coverage gate also runs locally through pinned
`diff-cover` **11.0.4**, using real Python and Rust Cobertura reports,
`--branch-coverage`, and untracked source files. A touched line with an untested
branch counts as uncovered even if another branch executed. This uses the
existing tool's support and preserves the original reports for Codecov. It
compares with `origin/main` by default; `--base REF` or `VERIFY_BASE` selects
and records the exact review base. Hosted pull requests use their base SHA,
pushes use their previous SHA, and trusted main/manual runs use `HEAD^`. A
missing base or report fails; no unknown baseline is converted to a pass.
Project-wide regression comparison remains a separate Codecov provider result.

The single command checks:

- Rust formatting, all-target/all-feature Clippy with warnings denied, locked
  debug and release tests, doctests and rustdoc with warnings denied.
- Python formatting and linting; strict Pyright on production code and
  verification scripts; real publisher and harness regression tests. Python
  syntax targets the existing 3.11 minimum, while the executed development
  runtime is pinned to 3.15.2.
- Workflow syntax, local documentation links, JSON parsing and the Conductor
  dependency graph.
- The actual pinned limma synthetic exporter and atlas receiving contract,
  including named axes, complete families, uncertainty, missingness and
  independent R reference comparisons. See [repository
  integration](repository-integration.md).
- Full claimed production-source Rust/Python coverage. Tests are excluded from
  the coverage denominator; untested production paths remain included.
- RustSec advisories, Python advisories, a Python CycloneDX SBOM and a locked
  Rust dependency inventory. A Cargo metadata inventory is not itself an SBOM;
  the hosted lane additionally generates SPDX with the established SBOM action.
- Current-source Gitleaks scanning, including untracked nonignored changes;
  `--deep` additionally scans reachable Git history. Upstream default rules are
  explicit; inherited configuration, local ignore files and inline allow
  comments cannot waive this gate. Symlinks are identified in source hashes and
  are not followed by the snapshot scanner.

Receipts and individual safe command logs are written under ignored
`artifacts/verification/`. A receipt records the source commit, dirty paths,
current source-content digest, platform, tool versions, exact commands, exit
codes and durations. Source changes during verification invalidate the result.
Missing resource measurements are null. Reusing an output directory clears
generated results before the new run; an interrupted/initialising receipt is not
success.

## Hosted and official-device lanes

`Strict CI` runs on public pull requests, main pushes, merge groups, weekly
schedules and manual dispatch. Its Ubuntu job uses the same strict command. It
has bounded concurrency/timeouts, disabled persisted checkout credentials and
immutable action pins. Coverage upload uses Codecov OIDC and fails on upload
error. The template coverage policy is unchanged: project target `auto` with
**1%** threshold, patch target **90%**. A generated report does not prove upload
or provider acceptance; preserve those separate statuses in the receiving
receipt.

**Canonical Codecov repository (26 November 2026):**
[edithatogo/rare-venomics](https://app.codecov.io/gh/edithatogo/rare-venomics),
GitHub repository ID 1467227964 (unchanged by rename). GitHub Actions OIDC
already uses the current repository identity; do not use the dashboard URL as
the upload endpoint or substitute the former slug. If Codecov returns
`Repository not found`, synchronise the GitHub account/repository and enable the
renamed repository in Codecov, verifying the GitHub App has access. Rerun the
failed strict job after registration; require real provider acceptance on the
current base and candidate, preserving the local measurement, native-hook and
prior failure receipts. No coverage waiver, upload-error suppression, new token
or change to the thresholds is authorised by this documentation.

A separate read-only PR dependency-review job uses the official action pinned at
`bbc44d14a204704ccc493733616cd1e93a0321ec` and blocks low-or-higher known
vulnerabilities across runtime, development and unknown scopes. It posts no PR
comments and makes no invented licence-policy choice. The local Cargo.lock audit
and audit of the installed, frozen Python developer environment remain active
alongside this diff review. The Python result applies to the qualified
platform/environment; it does not claim to audit every alternate platform or
extra recorded in the multi-platform lockfile.

The separate `privacy-and-secrets` job calls the reviewed central
Presidio/Gitleaks action at `57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf`. It
preserves the standard's commit-range/full-history semantics, value-free
findings and reported coverage gaps. Current-source Gitleaks is an additional
local check, not a replacement for Presidio. The native pre-commit hook below
additionally runs that central guard on the actual staged candidate. The 24
November hosted replay uses the existing full strict hook in an ephemeral
checkout on pull requests, stages the exact current-base merge tree and creates
a local Git commit with the hook installed, then proves the replay tree equals
the candidate tree and restores the candidate revision. No GitHub write token or
remote push is used. The ordinary non-PR strict command and separate central
hosted privacy/dependency/provider checks remain; the native-hook replay receipt
and logs must actually pass for the exact tree before merge. This is not
official owner-device acceptance.

The external scanner setup runs before both PR hook replay and the non-PR
strict command, so push, merge-group, scheduled and manual routes receive the
same pinned tooling. The native `history-secrets` check validates that external
checkout and invokes its full-history entry. Missing, dirty or differently
pinned tooling and scanner errors remain failures. No local allowlist or
replacement detection policy is introduced.

The 10 December 2026 pin receives central PR #408 at immutable main
`57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf`. Its eight exact reviewed nonsecret
receipt-label identities apply only to historical findings. The default
current-source scan and actual staged candidate remain strict; the published
receipt projections must be clean independently. Original proof bytes and
failed gate receipts remain retained.

## Install the native pre-commit hook

Prepare the central scanner checkout and isolated environment using its [pinned
local
guidance](https://github.com/edithatogo/repository-standards/blob/57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf/privacy/local-hooks.md).
Set `PRIVACY_CHECKOUT`, `PRIVACY_PYTHON` and `GITLEAKS_BIN` to their absolute
paths outside this repository, then install:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/hooks.py install \
  --privacy-root "$PRIVACY_CHECKOUT" \
  --privacy-python "$PRIVACY_PYTHON" \
  --gitleaks "$GITLEAKS_BIN"
git config --local --get core.hooksPath
```

The expected hook path is `.githooks`. Installation verifies the exact central
commit, clean source, isolated Python 3.15.2 environment, Gitleaks 8.30.1 and
executable wrapper; it preserves conflicting existing hooks. Stage every
intended source change before committing. The hook rejects a candidate that
differs from the working tree, runs central staged privacy scanning and the full
strict verifier, then checks that the source/index/HEAD have not changed.
Missing tooling, scanner failure or verification failure blocks the commit. No
cached success or permissive profile is used.

Actual installation is clone-local; another clone must run this command. The
[integration document](repository-integration.md#native-pre-commit-enforcement)
explains alternate-index handling and the separate server-side enforcement
boundary.

## Other execution lanes

`Official local qualification` remains manual and accepts only this repository's
reviewed main revision. It invokes the same harness on the selected macOS ARM64,
Windows x64 or Linux x64 official runner and preserves the actual outcome. Each
native command has its return code checked by Python, so a later PowerShell
command cannot hide an earlier failure. No runner has been registered or
activated by this increment, and no cloud result closes `T00.local_runner`.

The publication workflow stays separately authorised and source-bound.
Verification has no Hub write token and never runs a real upload. The
publisher's malformed-manifest failure handling is tested to preserve source
files. Its historical metadata verifier separately pins the original reviewed
publisher and the current reviewed implementation, without relabelling
historical release bytes.

The [HM450 raw/Q qualification](preprocessing-qualification.md) adds mandatory
checker/oracle regression coverage to this same strict code command. Its actual
public-fixture production run is a separate explicit acceptance command
requiring
the pinned C checkout, compiler and array assets. Re-run it before accepting a
change to that contract, checker, reference or selected upstream source; missing
inputs or upstream skips never count as method acceptance. Keeping this POSIX
candidate build separate preserves the existing cross-platform Atlas code gates
and avoids claiming an unsupported native Windows preprocessing route.

The [HM450 QC/p-value qualifier](qc-qualification.md) follows that same split.
Its preserved v1 comparison fails on documented semantic mismatches. The
[explicit native v2 successor](native-qc-qualification.md) passes its complete
technical boundary and additionally runs the focused real-C regression and
actual raw/Q preservation checks. Ordinary CI tests both versioned receiving
paths, exact source/annotation binding and failure preservation. A technical
pass does not accept the broader scientific or owner-device route.

## Central standards and template reconciliation

1. Source:
   [repository-standards](https://github.com/edithatogo/repository-standards/tree/2efdbd988064f6857795b9fa9ed4e1d08d18791d)

   Inspected revision: `2efdbd988064f6857795b9fa9ed4e1d08d18791d`

   Applied decision: Rechecked 23 November: registry maintenance since
   `a3cc8dcc` changes one entry and its evidence; the other 167 entries and
   applicable templates/coverage policy are unchanged. The separate older
   scanner gap is corrected below.

2. Source:
   [template-solo-rust](https://github.com/edithatogo/template-solo-rust/tree/1c96169526b3ae5845c22d1fae19aeec5c5f35f9)

   Inspected revision: `1c96169526b3ae5845c22d1fae19aeec5c5f35f9`

   Applied decision: Rechecked 23 November: the only change since inspected
   `d592464` advances its reusable central workflow pin to `e642522`; Rust
   quality/coverage and the single-maintainer model remain unchanged

3. Source:
   [template-solo-data](https://github.com/edithatogo/template-solo-data/tree/a4b2b2aa06cba3bc875ca34f806074d2f4f7ebb3)

   Inspected revision: `a4b2b2aa06cba3bc875ca34f806074d2f4f7ebb3`

   Applied decision: Data boundary, Python coverage and published-artifact
   provenance

The central reusable Rust job assumes a root Cargo manifest and floating stable
Rust. This repository instead has a catalogue subproject and a previously
qualified 1.95.0 toolchain; a thin local caller is therefore justified. The
strict Python choice is a local implementation decision, not a claim that
central policy mandates a particular type checker. Existing account community
defaults should be inherited where GitHub supports inheritance. Preserve
existing Renovate onboarding PR #1 rather than introduce another dependency bot.

### Merge-history secret-scan reconciliation

The native v2 increment also reviewed central main
`0be4668d17ac3b6d902d4354bd01f420c7c29272` and the same relevant Rust/data
templates.
Its later central delta is Limma-specific nonidentifier review and a registry
size-cap adjustment. Atlas needs no new exception or policy change and retains
its already qualified `2efdbd` hook/action pin. The carried C licence contact is
an advisory under the existing repository profile, not a suppressed identifier.

T07c also corrects a pre-existing coverage gap between Atlas's former central
scanner pin `b30b07bcdaa6aebad2c6a57a4d0adc3616dabfe4` and the currently
reviewed
central scanner. The native history scan now explicitly passes
`--all --full-history --diff-merges=first-parent --no-ext-diff --no-textconv`.
The hosted privacy action and installed native hook share the new exact central
pin. The action/runtime/install/lock/licence blobs inspected at the old and new
pins are unchanged; the scanner has the relevant merge-history correction.
This is separate from the latest registry-maintenance change.

A real Git/Gitleaks regression creates a disposable merge-only fictional canary,
removes it in the next commit and verifies that a clean final snapshot cannot
hide it. The old selector misses the canary; the production strict verifier now
fails `history-secrets` with exactly one redacted finding. The test checks that
no
canary value is logged. It preserves all existing secret rules and waiver
prohibitions. The [dated receipt](qualification/t07-qc-2026-11-23.md) records
the
actual red/green regression, native installation and full candidate checks.

## Outstanding dispositions

1. Item: Atlas code licence

   Disposition and receiving owner: **Resolved for project code.** The owner
   selected Apache-2.0 and
   [PR #146](https://github.com/edithatogo/rare-venomics/pull/146)
   received [LICENSE](../LICENSE). Source-specific datasets and third-party
   components retain their own terms. The earlier unresolved status is
   historical.

2. Item: Hosted execution/provider receipt

   Disposition and receiving owner: Received at
   `412cc2720072bbf91b7c35e1e1256e3decd7d389`: strict, privacy,
   dependency-review, SPDX/upload and Codecov patch 95.30% succeeded.
   [Acceptance](qualification/strict-ci-2026-11-22.md#accepted-hosted-increment).
   Every subsequent candidate still needs its actual checks. A first
   project-regression baseline/result is not inferred from patch success.

3. Item: Stable required-check enforcement

   Disposition and receiving owner: **Received 29 November 2026, 18:30
   Australia/Brisbane.** Active [ruleset
   28329335](https://github.com/edithatogo/rare-venomics/rules/28329335) targets
   only `refs/heads/main` and requires pull requests and strict current-base
   checks, with zero required approving reviews and no bypass actors. Required
   `strict-verification`, `privacy-and-secrets` and `dependency-review` are
   bound to integration 15368; `codecov/patch` to 254. Deletion and
   non-fast-forward updates are blocked. Independent API read-back reports main
   protected; empty classic-protection fields do not negate the ruleset. [Dated
   evidence](qualification/strict-ci-2026-11-22.md#29-november--required-merge-check-enforcement).
   Project-regression baseline and official-device gates remain separate.

4. Item: Official device qualification

   Disposition and receiving owner: **Still open.** On 29 November 2026 at 18:34
   Australia/Brisbane, the authorised [repository runner
   settings](https://github.com/edithatogo/rare-venomics/settings/actions/runners)
   observation reported no configured runners. The trusted device operator must
   register the official runner, run the existing manual workflow on the
   selected device and retain its revision-bound receipt.

5. Item: Published scientific releases

   Disposition and receiving owner: Remain behind existing
   source/data/method/N1/device gates; add release provenance/checksums for a
   real release, not speculative packaging.

Keep T00/T01/T07 scientific parents open. Ready source-contract and synthetic
method work can continue while external prerequisites remain unavailable. No
blanket coverage waivers, statistical tolerance changes, package ports, GPU
framework, managed lakehouse or alternative orchestrator is introduced by this
CI increment.

### 4 December toolchain reconciliation

The strict verifier and the hosted and official-device installation pins advance
together. Retain the exact version check and failure propagation test. The
independent molecular-source and one-shot publication workflows retain their
previous reviewed pins: do not change their activation paths as incidental
maintenance. See [PR #67
failure](https://github.com/edithatogo/rare-venomics/actions/runs/47180922153/job/144519644027)
and [lockfile
prerequisite #84](https://github.com/edithatogo/rare-venomics/pull/84). The
upgrade requires actual current-base hook, full Strict CI and provider
acceptance; no owner-device acceptance is implied.

### 4 December — conservative change-aware PR verification (candidate)

Measured the actual prior model-portfolio receipt (artifact 15811052847,
run 47271184294): 184.245 s in the strict command, including 30.257 s
for the standalone Rust debug tests and 67.301 s for release tests. This
suggests approximately 98 s less strict-command work for eligible changes;
actual elapsed and total runner savings remain unmeasured.

The same installed native hook and strict verifier retain all mandatory
security, dependency, coverage, contract, Python, Clippy, doctest, rustdoc
and numerical checks. Only direct-to-main hosted PR replay may select
planning-only scope. Git must show a nonempty diff comprising solely added
or modified regular Markdown files under conductor/ or research/, excluding
research/releases/. Untracked files, deletion/rename, file-mode/type changes,
JSON, scripts, workflows, dependencies, code or unknown paths are not eligible.
The Rust tests still run under instrumented debug coverage with all targets
and features; the separate ordinary debug and release runs are supplemental
for this scope and recorded as not applicable, never as executed passes.
All stacked PRs, main/merge-group/schedule/manual runs and local hooks keep
full verification. A Git error fails closed. No cached test result, fabricated
coverage, rule change, publication trigger or gate waiver is introduced.

The focused real-Git selector tests passed in the development container
(Python 3.13.5, 17/17 statements and 8/8 branches); pinned strict integration,
review and an actual planning-only hosted canary are still required. This
candidate itself changes executable/CI files and must run the full suite.

Follow-up scope review: the installed wrapper calls scripts/hooks.py, whose
VERIFY_COMMAND invokes verify.py with a Git-isolated environment retaining
VERIFY_PLANNING_PR and GITHUB_* values. The separate non-PR step is correctly
skipped to avoid a duplicate strict run. Added a real-commit hook-fixture
regression for that forwarding path; it awaits full hosted qualification.
A new local real-Git red case showed that a staged, absent submodule could be
missed by a working-tree-only comparison. The successor checks unstaged and
staged index diffs separately and explicitly includes submodules. Four local
selector tests now pass, 20/20 statements and 10/10 branches. Exact selector
and test Git blobs `60e775d27f4b856fb72ac33b5bbbebbc88d19fff` and
`f85fb216daffc70e9a67048c074da540ff6d4139`. The full verifier/hook suite and
actual planning-only hosted timing remain pending; no scope promotion yet.

Latest full-scope candidate (run 47295810940, artifact 15823052764,
SHA-256 `9b27641360e2ca12d1a74176dc0077a4a85e5533b3718de055c5ee27c4550ff1`):
160 harness tests passed; changed-code coverage 100% (28/28); the only failed
strict check was `python-format` on three files. The native-hook receipt was
not successful. This successor fixes the reported formatting; retain the
historical failure and require fresh full checks before integration. A real
planning-only direct-main canary is not yet executed.

### 4 December — accepted full-scope implementation and first planning-only canary

[PR #91](https://github.com/edithatogo/rare-venomics/pull/91) merged into
main at `5079d5fa1bb81e1482a0954d567089231f6d8ef4`, exact tree
`62d988a092daaf0f9445cd39acdab0caa39af518`. The actual PR hook
receipt in artifact 15831018090 and receiving-main artifact 15831649980
were downloaded and checked against the provider SHA-256 digests, with
unique ZIP members and passing CRC checks. The PR and receiving main each
passed 34/34 strict checks, 160 harness tests and 29/29 changed executable
lines; required PR privacy, dependency and Codecov checks passed. The
[receiving-main
run](https://github.com/edithatogo/rare-venomics/actions/runs/47315815136)
passed. The exact PR tree equals the receiving tree. The independent
review covered final head `5fe1c7c7daa7748d912c07cb1b9602b9767555ed`.
Retain the earlier formatting failure; it is superseded, not erased.

1. Verified artifact: 15831018090 (PR #91)

   SHA-256: `4b76aa70cf29de4d2ca78331547b6cb418a6059ba46b4042865c05f1fa1312b1`

   Strict command elapsed: 191.172 s

2. Verified artifact: 15831649980 (receiving #91)

   SHA-256: `084c727c20c60cf1b5ca1fd216388deac3155e84794f21f911f0359ada1df84f`

   Strict command elapsed: 216.669 s

3. Verified artifact: 15832912100 (PR #90)

   SHA-256: `5d52c836d14e49af6485b5492d179207378416998f06bcf7d1dfdfad88e0a43a`

   Strict command elapsed: 176.533 s

4. Verified artifact: 15834172209 (receiving #90)

   SHA-256: `0b2fd628725f22a91e9d9eede444dfcf2400d104a53f136d71c712a9cd69edc6`

   Strict command elapsed: 192.244 s

All four artifacts were actually read and record full scope, no
not-applicable checks, no failed checks. The current main receipt
`9048aa3e18d2bd662e609c3f8cb589f78955919b` passes 169 harness
tests and 189/189 changed executable lines for the model evaluator.
See the [bounded model-evaluation
archive](../conductor/archive/v01_model_eval_20261204/index.md).

The present receiving-record PR is deliberately the first real
planning-only canary: direct to main, regular Markdown changes in
conductor/ and research/ only, no release documentation or executable
changes. It records actual accepted work, not an empty test PR.
Acceptance requires actual native-hook replay, exact base/tree identity,
`verification_scope=planning-docs-pr`, precisely the two supplemental
Rust modes reported not applicable, all 32 remaining strict checks
successful, real coverage reports and unchanged required privacy,
dependency and Codecov checks. Preserve actual measured duration and
compare to the previous documentation-only full run (184.245 s); also
report variation across the four full runs above. Report strict-command
and end-to-end job durations separately. Do not infer a speedup by
subtracting durations from a different run, or mark the canary complete
before observing its receipt. Any unexpected scope, check count, failure
or provider gap holds scope expansion. A later Python-only or cache
optimisation must have its own dependency/measurement evidence; no
additional test omission is introduced here.

### 5 December — observed planning-only qualification and hosted bootstrap candidate

[PR #92](https://github.com/edithatogo/rare-venomics/pull/92) passed its
first actual planning-only canary and merged into main
`6fcb3d3fb89d38043128268eb20344af29679759`. Independently inspected
[run
47345245905](https://github.com/edithatogo/rare-venomics/actions/runs/47345245905)
artifact 15848052259, SHA-256
`5268dbfde971ee1f66e12b2ffd0764b00f6d0f5317226e44f5731774996061a8`:
50 unique members, CRC clean, exact hook base
`9048aa3e18d2bd662e609c3f8cb589f78955919b` and tested/received tree
`9cd28708b0fe33831602bfd811e5f40062bc9e37`, actual native hook passed.
Receipt records planning-docs-pr, only rust-test-debug and
rust-test-release not applicable, all 32 applicable checks passed,
privacy/dependency and Codecov successful. No changed executable lines
in the canary; genuine coverage reports were produced. Exact-head
independent review completed without findings. No scientific acceptance.

Strict command 160.650 s versus earlier full documentation-only
184.245 s (23.595 s or 12.8% lower in this comparison; not a controlled
benchmark). Actual runner-log span 537.328 s and native bootstrap step
340.989 s, versus #90 435.865/229.748 s and #91 483.895/263.667 s.
Tool provisioning represented 63.5% of the canary job-log span; overall
runner time was not reduced by the scope change. Do not claim the
earlier projected 98 s saving was realised. Preserve full main-push
verification; receiving-main run 47460939108 was still running at
inspection.

T00.11: avoid repeatedly compiling the two pinned Cargo tools in the
existing hosted Ubuntu x86_64 job by opting into the reviewed official
release archives. No cache service, new dependency, tool version change,
scanner bypass or additional test exclusions. Default bootstrap and
official-device workflows retain the previous locked source build.
The existing Rust toolchain/components and native scanner installation
continue unchanged. The verifier still checks each required tool version
and runs the actual Rust audit, coverage, contract and security checks.

Provider metadata inspected 5 December:

1. Tool: cargo-llvm-cov 0.8.7

   Exact publisher archive: [GNU Linux x86_64
   release](https://github.com/taiki-e/cargo-llvm-cov/releases/tag/v0.8.7)

   Bytes: 1758106

   Archive SHA-256:
   `9a75fe29538d3800b3da57f6f6efb64cba5c720a257bf0cb8b51f39d495a9168`

2. Tool: cargo-audit 0.23.0

   Exact publisher archive: [RustSec
   release](https://github.com/rustsec/rustsec/releases/tag/cargo-audit/v0.23.0)

   Bytes: 6407948

   Archive SHA-256:
   `b77993532b253fcbf550996d7716465ec3d734d4e74e7f87bfb65a19add0fb59`

The llvm-cov release is immutable, with an upstream attestation route;
RustSec release metadata reports immutable=false. Pin exact bytes in
reviewed source in both cases. No independent signature/attestation
verification of these downloads is claimed. The RustSec release workflow
and package binstall metadata specify the named nested archive member.
Use existing SHA-256 verification and exact regular tar member reader;
reject wrong size, digest, missing/nonregular members and stale version
pins; stage the single executable and atomically replace its Cargo bin
destination. No archive path extraction or cache restore. Unavailable
or changed release bytes fail the job rather than silently changing route.
Downloaded archive size is checked after reading, consistent with the
existing downloader. Other architectures do not opt into this lane.

Focused isolated development tests on Python 3.13.5: initial missing
implementation failed; then six tests passed, 27/27 changed executable
statements and 12/12 changed branch outcomes covered. Actual tested blobs
`1d97b1e36dc73293df4ff9fc798e6461a39f88fb` and
`4694c86497c1ebd50ba4f5ee23dac549ce126b03`. Whole bootstrap module
coverage in this isolated run was 73%, not full suite coverage. The
existing native and harness tests remain part of full qualification.
The local container could not download the release asset, lacks the
pinned Rust/Python/lint toolchain, and did not run the actual binaries.
This is a candidate, not measured hosted speedup or a verified
official-device install. Require actual new-head full native hook,
34/34 strict checks, both successful archive installations, real
coverage and dependency/privacy/provider acceptance and independent
review. Compare the actual new bootstrap duration and complete runner
log span to the recorded baselines before further optimisation.

### 5 December — observed bootstrap qualification

\#92 receiving-main run
[47460939108](https://github.com/edithatogo/rare-venomics/actions/runs/47460939108)
passed 34/34 full checks and 169 harness tests on clean main
`6fcb3d3fb89d38043128268eb20344af29679759`. Artifact 15906833785,
SHA-256 `2b527b73777df32777a64c4a6f72c80deb6c130bd521086d589a41fc69648a1b`,
50 unique CRC-valid members, source-content hash matches its accepted
planning-only candidate. Full command 180.924 s. T00.10 bounded
qualification is received.

\#93 [actual PR
run](https://github.com/edithatogo/rare-venomics/actions/runs/47461614593)
artifact 15908225627, 260046 bytes, SHA-256
`d67aae8d37b6b1ab7458725ea919f5fe2c0bb9d4eca43ce2a323088f29254aef`,
52 unique CRC-valid members, actual hook on base 6fcb3d3f and
candidate 469d17d764ea017299c6241c679f1b56b12723f0. Tested tree
`b5647ae560cb3ba6b1365bb2073792b71c731c04` exactly matches
received main `82783853e2fa97c79efe06300aa17f5a523093ae`.
34/34 full strict checks, 175 harness tests and 27/27 patch lines
passed, both verified upstream archives installed and exact tool
versions observed. Privacy/dependency, independent review and actual
Codecov patch passed before merging; upload success alone was not
treated as provider acceptance. All required gates retained.

Observed provisioning log span 12.114 s (prior 229.748, 263.667
and 340.989 s; 94.7–96.4% lower in these historical comparisons).
Full strict command 240.806 s and total runner log span 286.280 s;
previous full PR log spans 435.865 and 483.895 s. These are not
controlled benchmarks and the full strict command was slower than
the prior runs. Do not infer queue/billing duration or additional
test-reduction benefit. #93 receiving-main strict run
[47462734670](https://github.com/edithatogo/rare-venomics/actions/runs/47462734670)
was still in progress when preparing this candidate; receive its
actual receipt before archiving T00.11. No new test exclusions,
security waiver or device acceptance.

### 5 December — T00.11 receiving-main qualification

[Receiving-main run
47462734670](https://github.com/edithatogo/rare-venomics/actions/runs/47462734670)
at `82783853e2fa97c79efe06300aa17f5a523093ae` passed 34/34 strict
checks, full scope, 175 harness tests and 27/27 changed executable
lines with no dirty paths. Downloaded artifact 15908481705, 258094 bytes,
SHA-256 `8a45be2e9f5155ff1abd5fb439a9e81264b54f26a455c2e4928194dcc08a9fe3`,
50 unique CRC-valid members. Source-content hash
`caa674066ebabae62273b497d20c858e306a9310523a7dc9899d4b454b12a9ed`
matches the earlier actual #93 hook receipt. Full strict command
273.058 s, privacy passed. T00.11 bounded hosted optimisation is
received; default local compilation unchanged and official-device
and scientific gates remain separate. No further test reduction or
cache work justified without measured consumer need. Return to the
research critical path.

### 7 December — coordinated strict-verifier and runner repair

The history-secrets failure on main 47809738270 and #114 run 47809791695
was traced by the metadata-only Gitleaks diagnostic in #143 to the original
unmerged molecular Silver test fixture. Preserve all failed runs. Re-author
that fixture with a distinct existing synthetic observation identifier;
no credential was present, and no scanner rule, ignore configuration or scan
range changed. The diagnostic emits only rule, commit, line and hashed path.

Renovate #131's Strict CI 47809843641 also failed the uv-version gate because
four workflows installed 0.13.13 while verify.py required 0.13.12. Receive its
exact five workflow changes together with the verifier, positive and old-version
negative fixtures, and current prerequisite documentation. Retain the strict
exact-version check. Original specialised jobs passed; fresh current-base
specialised and strict checks are required on the combined candidate.

### 7 December — actual coordinated repair integration

\#143 merged at `3e3d37ef7c7ba8347c86306da9dff06d97730472`; actual
receiving tree `16ca526e7f88d6becfcaf7f9341b260fee65e784` equals the
tested tree. The final candidate passed all 14 applicable required and
specialised checks and independent exact-head review with no findings.
Downloaded premerge artifact 16058818278 contained 52 unique CRC-valid
members, 266890 bytes, SHA-256
`2b38daded34bec6d5474bcbdc34573c65b3f88959469bd95f388e63a4b806e1a`.
Its actual installed-hook replay binds the same tree; full strict
qualification passed 34 checks, 264 harness tests and 3/3 changed
executable lines, with a recorded strict-command duration of 177.053 s.
This is observed qualification, not a controlled performance benchmark.

The [engineering receiving
archive](../conductor/archive/engineering_receiving_20261207/index.md)
links the separate successful [receiving-main
run](https://github.com/edithatogo/rare-venomics/actions/runs/47820334000)
and retains earlier diagnostic/version failures. Downloaded receiving artifact
16059204211: 264919 bytes, SHA-256
`9c87b27b6c1aa1e0c71caa540041afe56529ed1a360f587a0770d78944f93d6f`,
50 unique CRC-valid members. Clean exact main passed all 34 checks and
264 harness tests, with no failed or omitted checks. Its source-content
digest matches the qualified hook candidate. Strict command 254.476 s.
The triggered historical-reference and native-QC main workflows also passed. The
fixture correction
above was a completed one-off action on an unmerged branch; do not repeat
it or reinterpret it as a general history-rewrite permission. Full history
scanning, redaction, exact uv 0.13.13 verification and source/provider
requirements remain intact. No scientific, institutional or owner-device
acceptance follows from this repair.

## 9 December — first SeSAMe.rs workspace receiving candidate

The new independent tools/sesame-rs workspace currently contains only
dependency-free meth-types. The same strict command and installed hook run
mandatory locked CPU-only workspace format, Clippy, debug/release tests,
doctests/docs, cargo-audit and dependency inventory. Catalogue checks and
existing planning scope are unchanged; the new small workspace is tested even on
planning-only candidates. Separate genuine sesame-rust-lcov.info and
sesame-rust-coverage.xml are generated, cleared on initialization, required
nonempty, included in provider and unchanged 90% patch-coverage checks. No
conditional skip if manifest or reports are missing; verify regression fixtures
check both failure propagation and stale-report removal. Future optional feature
routes require separate exact qualification, not blanket all-features builds.
Native build/coverage not yet observed for this candidate.

Actual first hosted candidate Strict 48219150190 artifact 16245027481 (208041 B,
SHA256 `f23dbc19c6f6798bacba45f0ced9454b09d04004ebc01741d9e666e137f58ef9`, 62
unique CRC-valid members) passed 41/44 checks. All six meth-types
debug/release/coverage tests passed, actual Clippy/docs/doctests/audit/metadata
and both genuine new reports passed; 60/60 lines covered in the new Rust report,
actual diff-cover 72/72 changed executable lines. The overall gate failed Rust
test formatting, one overlong Python verifier call and the existing real
diff-cover regression fixture's missing third report (two subtest failures in
330 harness tests). Preserve this failed receipt. Correct exact formatting and
add a distinct third covered source/report to the test fixture, not a gate
waiver; real three-report partial-branch failure remains required. Fresh
exact-head native hook, complete Strict and receiving verification still
required.
