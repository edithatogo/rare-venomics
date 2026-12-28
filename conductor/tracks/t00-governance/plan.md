# T00 — execution record and remaining prerequisites

The [11 December reconciliation][t00-t01-receiving] records current
core completion, actual assurance receiving and conditional host/device
holds. Earlier dated observations below remain historical.

- [x] **T00.01:** Confirm repository identity, inspect the real main clone and
  applicable standards.
- [x] **T00.02a:** Initialise Conductor at
  6e8f9a860bcdd6a2c423473c12e745200688c633; complete project context and verify
  all expected setup files.
- [ ] **T00.02b:** If automatic host integration is required, observe its actual
  activation. The source plugin is installed; no Gemini CLI extension activation
  is claimed.
- [x] **T00.03:** Apply applicable central standards and shared defaults without
  a duplicate policy/template tree.
- [x] **T00.04:** Record source/software/data rights distinctions; keep raw
  human files outside Git.
- [x] **T00.05:** Adopt stage contracts and qualify the selected backend before
  its consumer; optional ports remain off the critical path.
- [x] **T00.06:** Record the institutional ethics/exemption route. The owner's
  8 December confirmation is received for current use; materially different
  uses retain their own assessment. Earlier unrecorded-determination holds
  remain historical.
- [x] **T00.07:** Link N0–N3 to the structured literature map and create the
  authorised weekly watch.
- [ ] **T00.08:** Conditional fallback when a selected workload requires the
  official owner-device runner. Register it and observe a trusted
  revision-bound job if activated. The manual workflow exists. On 29
  November 2026 at 18:34 Australia/Brisbane, the authorised [repository runner
  settings](https://github.com/edithatogo/rare-venomics/settings/actions/runners)
  observation reported no configured runners. Registration and an actual trusted
  device run remain pending.

## Strict verification increment

This bounded increment follows T00.03. It precedes new code changes and does not
depend on T00.08. Its implementation owner is the current CI integrator; T00.08
remains owned by the trusted device operator.

- [x] **T00.09a — one strict entry point:** Inspect
  `tools/catalogue/Cargo.toml`, its lockfile, `tools/hf-release/pyproject.toml`,
  `uv.lock`, all `.github/workflows/` and the pinned central standards/template
  sources. Implement `scripts/verify.py` using the existing tools, with strict
  checks enabled by default and a nonzero result for required checks that fail
  or cannot run. Add only configuration needed to run those checks; retain an
  explicit standards disposition for requirements not yet satisfied.
- [x] **T00.09b — local/hosted parity:** Run
  `uv run --project tools/hf-release --frozen --python 3.15.2 python
  scripts/verify.py`
  before and after changes. Default strict checks include debug/release tests,
  docs, lint, dependency audit and coverage; `--deep` additionally requires a
  complete clone to scan reachable Git history. Hosted PR jobs must invoke the
  same command on isolated hosted runners and retain the applicable central
  Presidio/Gitleaks gate. The manual official-device workflow must invoke the
  strict command on trusted main; no automatic public-PR routing to a personal
  machine. Capture source/tree, tool versions, command, exit status and check
  counts in the generated receipt.
- [x] **T00.09c — receive exact evidence:** Record implemented checks, actual
  results, unresolved standards gaps and artifact/run links in
  `research/qualification/strict-ci-2026-11-22.md`. Keep generated bulk logs
  under ignored `artifacts/verification/`. Review this exact change, then update
  these checkboxes only from the resulting receipt. Hosted success requires an
  observed run at the reviewed commit; a configured workflow is insufficient.

- [x] **T00.09d — require the observed merge checks:** Active repository ruleset
  `28329335` now requires `strict-verification`, `privacy-and-secrets`,
  `dependency-review` and `codecov/patch` on main, with their observed app
  identities, current-base checks, pull requests and zero required approving
  reviews. The [29 November receiving
  evidence](../../../research/qualification/strict-ci-2026-11-22.md#29-november--required-merge-check-enforcement)
  records the actual settings change and independent API read-back.
  Project-regression baseline and official-device acceptance remain separate.

**Pass:** all required checks for the claimed scope execute successfully without
weakening warning, coverage, dependency, secret or numerical gates.
**Fail/hold:** missing tool, nonzero check, waived failure, missing provenance,
or a required check merely configured. A passed cloud command closes only the
code increment, not T00.08 or an institutional/scientific milestone.

## Official-device batch (T00.08)

Input: reviewed main SHA, a registered official runner on the selected
OS/architecture and the required pinned tools. Invoke the existing
`local-qualification.yml` manual workflow on main and select the real target.
Record the workflow/source SHA, job/run URL, runner/OS/architecture, tools, all
strict results and unavailable resource measurements. Pass only after the
observed job finishes successfully on that machine. No current registration or
successful device run is implied.

If access is unavailable, retain `T00.local_runner = blocked_external` and
continue the independent T01 source and T07 synthetic contract batches. Optional
host auto-activation in T00.02b is not a reason to halt those batches.

## Receiving record

Owner/integrator: ChatGPT with Ponytail review. Repository context milestone
complete; overall T00 remains **in progress** because actual host/device
prerequisites are not passed. See [setup
receipt](../../../research/qualification/setup-receipt.md) and [dependency
registry](../../dependencies.json).

T01 source discovery and the fork's isolated existing-corpus replay require the
completed context milestone, not completion of an unrelated live-device
activation. Clinical analysis remains gated by its applicable operating and
institutional prerequisites.

### Received code increment

The corrected strict cloud Linux candidate passed **33/33 checks**: 11 Rust
tests in debug, release and instrumented modes; 41 publisher/metadata tests; 14
harness tests; strict lint/types/docs/workflow checks; advisory and secret
gates; and **488/510 changed executable lines fully covered including branches
(95.69%, minimum 90%)**. The initial hosted run exposed a separate Codecov
failure, which is retained alongside the resulting regression and correction in
the [receiving record](../../../research/qualification/strict-ci-2026-11-22.md).
T00.strict_code and T00.hosted_ci are complete for the accepted code at
`412cc2720072bbf91b7c35e1e1256e3decd7d389`: all hosted jobs and Codecov patch
95.30% passed. The existing official-device milestone and required server
enforcement remain separate. No parent scientific track is archived.

### 29 November — required server checks received

At 18:30 Australia/Brisbane, the authorised administrator created
[main-required-checks](https://github.com/edithatogo/rare-venomics/rules/28329335).
Independent ruleset and branch API read-back confirmed the exact
`refs/heads/main` target, active enforcement, no bypass actors and
`current_user_can_bypass: never`; main was protected at
`9d8457554285c7a21a9b3227f40b3dadc826e98b`. The [coordination
receipt](https://github.com/edithatogo/rare-venomics/issues/15#issuecomment-7253155692)
and detailed receiving evidence above supersede the earlier server-enforcement
hold.

Reuse decision: this existing T00 merge gate serves Rare Disease, Clinical
Toxinology and Comparative Venomics once at their shared repository boundary.
T00.08 and each stream's scientific admission remain open; this setting does not
complete the T00 parent.

The later 18:34 Australia/Brisbane settings observation confirmed an empty
repository runner roster. The [dated receiving
record](../../../research/qualification/strict-ci-2026-11-22.md#29-november--required-merge-check-enforcement)
also retains the separate absence of Actions secrets and V01 publication
credential hold. No runner was registered and no workflow was dispatched.

### 4 December — separate side-effectful Renovate updates (candidate)

Failed grouped PR #67 is closed as superseded; #84 and #85 passed the
native-hook and all 34 strict checks but protected stack integration is
separate. The shared Renovate preset groups GitHub Actions and allows
selected patch/pin/digest updates to automerge. This is unsuitable for the
two specific workflow paths whose PR/main callbacks can process source
material or activate a previously reviewed one-shot publication. The local
exception in `renovate.json` groups these paths separately, requests
Dependency Dashboard approval before creating their update PRs, and disables
automerge for these two path groups only. Security and ordinary dependency
updates remain enabled; no CI, scanner, coverage or required-check policy
is weakened. Approval of a dependency update is not approval of scientific
processing or publication. Do not approve an update until its execution
side effects and scope have been separately resolved.

Configuration was checked for JSON syntax, distinct group names, exact
file paths, retained inherited preset and the documented option names in
[Renovate's configuration
source](https://github.com/renovatebot/renovate/blob/main/lib/config/options/index.ts).
Actual Renovate config-validator and observed bot behavior remain unqualified;
no bot has been dispatched. This is a proposed bounded recurrence guard,
not evidence of integration or an activation change. The actual coupled
uv-version and Rust dependency repairs remain owned by #84/#85.

### T00.10 — change-aware verification and receiving discipline (candidate)

Owner direction 4 December: optimise unnecessary testing and PR delivery.
The [CI
contract](../../../research/ci-plan.md#4-december--conservative-change-aware-pr-verification-candidate)
records the measured prior timing and narrowly scoped supplementary Rust-mode
selection; the
[workflow](../../workflow.md#pr-delivery-and-test-scope-4-december)
records the main-first receiving strategy. No required check, coverage,
security, scientific or device gate is removed. The current candidate must
pass full strict checks and independent review; a subsequent planning-only
canary must demonstrate actual selection, all remaining required checks,
provider acceptance and timing. Until then no realised hosted speedup or
completed optimisation claim. Main-first reception and verified receiving-main
runs remain mandatory. The separate model portfolio/evaluator receiving
increment is PR #90; it does not depend on this optimisation.

### 4 December — T00.10 receiving and scope canary

The full-scope implementation is integrated and qualified by PR #91 and
its passing receiving-main run. The [receiving record and canary
criteria](../../../research/ci-plan.md#4-december--accepted-full-scope-implementation-and-first-planning-only-canary)
bind the verified artifacts and tested trees. Main-first receiving now
has an actual successful example: #90 was received directly to main
after #91, not into an intermediate branch. T00.10's implementation
is received; its measured planning-only acceptance remains open.
Use this documentation-only receiving increment as the first canary.
Do not add additional test exclusions or tool caches until the actual
receipt establishes the intended scope and observed duration. T00.08
and all existing device, governance and scientific requirements remain
unchanged.

### 5 December — T00.10 canary and T00.11 trusted tool provisioning

The #92 planning-only PR is merged with exact tested tree and the actual
32/32 applicable native-hook checks, two documented omissions and
all provider/security gates passed. See the
[dated CI
evidence](../../../research/ci-plan.md#5-december--observed-planning-only-qualification-and-hosted-bootstrap-candidate).
Full receiving-main verification remains required. The observed strict
command improvement was 12.8% in a single historical comparison, while
the end-to-end runner log span increased. Native tool installation is
the larger remaining cost; do not broaden selective testing on these
measurements alone.

T00.11 candidate: use the two official, checksum-pinned prebuilt
Cargo tool archives only in the existing hosted Ubuntu x86_64 lane.
Reuse the existing bootstrap/verifier and archive reader. Retain default
locked source compilation for owner devices; all existing checks and
pins unchanged. Actual downloads, exact executable version and full
strict/native-hook/provider checks, review, receiving main and
comparative timings are the exit criteria. No unverified executable
cache or new scientific/owner-device acceptance. Next V01.03c runtime
remains gated on actual approved device and model access.

### 5 December — T00.10 received; T00.11 implementation merged

The [observed bootstrap
qualification](../../../research/ci-plan.md#5-december--observed-bootstrap-qualification)
records #92 receiving-main full verification and #93's actual
native-hook, exact-tree, review and provider acceptance. T00.10
bounded scope canary and receiving are complete. #93 is merged
with its verified release-binary provisioning: 12.114 s versus
229.748–340.989 s historical bootstrap durations. Receiving-main
strict run 47462734670 is pending at preparation; do not close
T00.11 until actual receiving verification. No additional test
omissions or executable-cache service. Keep T00 parent and
official-device/scientific gates open.

### 5 December — T00.11 receiving complete

The [receiving-main
qualification](../../../research/ci-plan.md#5-december--t0011-receiving-main-qualification)
records actual 34/34 strict checks, 175 harness tests, full patch
coverage, matching source-content hash and clean main after #93.
T00.10 and T00.11 bounded engineering increments are accepted;
do not close the parent T00 or official-device gate. Further CI
optimisation is deferred in favour of the actual research consumers.

### 7 December — homepage and historical branch maintenance received

The [observed completion
receipt](../../../research/qualification/merged-branch-maintenance-2026-11-24.md#7-december--observed-homepage-and-branch-cleanup-completion)
records #144's exact tested/received tree, successful receiving-main CI,
and actual trusted-main deletion of all 44 approved historical branches.
A fresh complete remote listing confirmed all 44 absent and ten other
refs retained at that checkpoint. The README's 45 relative links resolve
against the receiving tree. This bounded maintenance increment is complete;
the T00 parent and conditional official-device milestone remain open.

The separate [coordinated verifier/toolchain
repair](../../../research/ci-plan.md#7-december--coordinated-strict-verifier-and-runner-repair)
in #143 retains the original diagnostic and version-mismatch failures.
The refresh onto this green main preserves the eight prior payload blobs;
only this completion record and the linked maintenance receipt are added.
Fresh actual current-base hook, strict/privacy/dependency/provider checks,
applicable specialised jobs and independent exact-head review are required
before receiving that repair. Prior-base passes are historical evidence.

### 7 December — coordinated verifier and toolchain integration

\#143 is integrated at `3e3d37ef7c7ba8347c86306da9dff06d97730472`,
with exact tested tree `16ca526e7f88d6becfcaf7f9341b260fee65e784`.
The [engineering archive](../../archive/engineering_receiving_20261207/index.md)
records its actual native-hook, required and specialised PR checks,
independent review and separate receiving-main outcome. The
[CI
receipt](../../../research/ci-plan.md#7-december--actual-coordinated-repair-integration)
preserves the qualification artifact and original failures. The one-off
unmerged fixture correction is historical, not an instruction to rewrite
history again. No scanner rule, version gate, approval policy or scientific
requirement is weakened; the T00 parent remains open.

### 7 December — dated acceptance and remaining ownership

The [engineering
review](../../../research/qualification/engineering-acceptance-2026-12-07.md)
retains local results and failure evidence separately from the integrating PR's
full current-head/hook and receiving checks. The repository owner selected
[Apache 2.0](../../../LICENSE) for original project code on 7 December; source
data and third-party terms remain separate. Hosted-first execution and
workload-specific fallback rules remain in force; T00 parent/device and
scientific acceptance are not closed by these local software results.

### 7 December — acquisition, evidence retention and orchestration

- [x] Receive the bounded T00/T08 catalogue refresh and retain the native
  orchestration decision. [Receiving evidence][catalogue-continuity] covers
  the final candidate and main, the 29-accession release, the separate
  35-accession preservation step and two first-time archive publications.
- [ ] Verify fresh private custody of the original 88-member archive in
  the [evidence plan][acquisition-plan]. Separately, resolve the outstanding
  terms for the two reference members in the replacement carrier. These
  tasks grant no source or scientific admission.

[catalogue-continuity]: ../../../research/qualification/release-metadata-readback-2026-12-27/catalogue-continuity.md
[acquisition-plan]: ../../../research/acquisition-orchestration-2026-12-07.md

## 9 December — bounded repository/Hub maturity programme

The owner authorised [A01–A08](../t00-assurance/index.md). Keep T00 strict,
current-base and privacy enforcement unchanged. Security, repository-health,
open-science and Hub assurance results are distinct from scientific admission,
device acceptance and actual release. Use the existing central standards and T09
publisher; do not create a second scheduler or write path.

[t00-t01-receiving]: ../../../research/qualification/t00-t01-reconciliation-2026-12-11.md

## 18 December — modular workflows, snapshots and registry decoupling

- [x] Receive the reusable workflow spine, versioned snapshots and
  declarative registries. The [dependency graph](../../dependencies.json)
  records the completed scope of T00.modular_workflows. The trusted
  publisher and protected consumers retain their separate boundaries.
- [x] Resolve the package limit through the [shared engine][lifecycle].
  It counts at most 100 unfinished and 1,000 total records. Received
  packages keep their original evidence paths. Packages under review or
  on hold keep their writer reservations.

The [GraphRAG and factorial track][t08-graphrag-gov] retains its own
data, analysis and receiving requirements.

[lifecycle]: ../../workflow.md#18-december--modular-workflows-registries-and-snapshots
[t08-graphrag-gov]: ../t08-graphrag-factorial/index.md
