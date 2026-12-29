# Strict development and CI contract

Reconciled against executable sources on 10 December 2026. Central standards
owns shared policy. Code, provider, device and scientific acceptance remain
separate. [History](../conductor/policy/history/README.md) preserves earlier
decisions and receipts; it is not current setup guidance.

## One command from the outset

Prerequisites: Git, official rustup, uv **0.13.15** and a complete checkout.
First prepare the pinned external privacy tooling and
[install the native hook](#install-the-native-pre-commit-hook). Deep-history
verification uses the same three clone-local tooling paths, including when run
standalone. Run a baseline before code changes and verify the complete candidate
afterward:

```sh
uv sync --project tools/hf-release --frozen --python 3.15.2
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/bootstrap.py
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

[Bootstrap](../scripts/bootstrap.py) installs pinned Rust/Cargo/native tools and
the central engine from [its source lock](../conductor/context-engine.json).
Revision, file, size and SHA-256 must match.
[The adapter](../scripts/repo_context.py)
rechecks cached `.tools/work-package-engine/` or explicit offline bytes; no new
writer, scheduler or readiness authority follows.

Hosted Linux x86_64 uses `scripts/bootstrap.py --hosted-prebuilt`: pinned Cargo
archives with size/digest/member/version checks. Other routes retain locked
source compilation. Native checksum manifests/binaries are pinned; unavailable
or changed tools fail.

| Tool | Current pin | Source |
| --- | --- | --- |
| Development Python / uv | 3.15.2 / 0.13.15 | [Verifier](../scripts/verify.py), [CI](../.github/workflows/ci.yml), [hook](../scripts/hooks.py) |
| Rust | 1.95.0 | [Bootstrap](../scripts/bootstrap.py), [toolchain](../rust-toolchain.toml) |
| cargo-llvm-cov / cargo-audit | 0.8.7 / 0.23.0 | Bootstrap |
| Gitleaks / actionlint | 8.30.1 / kjanat 1.17.1 | Bootstrap |
| Ruff / Pyright | 0.15.13 / 1.1.414 | [Python project](../tools/hf-release/pyproject.toml) and frozen lock |
| coverage / diff-cover | 7.18.0 / 11.0.5 | Python project and frozen lock |
| pip-audit | 2.10.1 | Python project and frozen lock |

The hook additionally verifies isolated Gitleaks.

Python syntax/type checks target 3.11; execution uses 3.15.2. Update setup,
locks and executable version checks together.

## Required verification and receipts

[The verifier](../scripts/verify.py) fails on missing tools, wrong versions,
unavailable advisory services, command failures or absent reports. No permissive
profile exists. Its required checks cover:

- Catalogue Rust formatting, all-target/all-feature Clippy, locked debug/release
  tests, doctests/docs and warnings-as-errors.
- The separate SeSAMe Rust workspace's locked CPU route with no
  default features:
  formatting, Clippy, debug/release tests, doctests/docs, coverage, audit and
  dependency inventory, including during planning-only checks.
- Python lint/format, strict Pyright, actual harness/publisher regressions and
  the pinned limma synthetic receiving contract, retaining axes, complete
  families, uncertainty, missingness and numerical-reference requirements.
- Workflow syntax, local links, JSON, Conductor graph/package validation,
  evidence integrity and generated tracks consistency through
  [the contract checker](../scripts/check_contracts.py).
- Genuine Python and both Rust coverage reports; RustSec/frozen-environment
  Python audits; Python CycloneDX and locked Rust inventories. Hosted SPDX is
  additional; a Cargo inventory alone is not an SBOM.
- Current-source Gitleaks over tracked and nonignored untracked files. `--deep`
  rejects shallow history and includes reachable merge changes with external
  diff/text conversion disabled.

The [harness runner](../scripts/run_harness_tests.py) partitions flat unittest
discovery by file name before import. The four ranges start at the first
file, `test_f`, `test_m` and `test_r`. When a range is empty or a package
can supply a discovery hook, one process discovers the shared suite.
The frozen `test_t06_toxicology_reference_audit` and
`test_v02_molecular_reference` modules always run in separate processes.

The separate `publisher-tests` check uses the same runner with
`--publisher`. A single large module accounts for much of its runtime,
so four workers divide the ordered unittest cases by position. Each
worker discovers the suite independently. The parent rejects different
case lists. Imports and class fixtures may run once per worker. The
offline tests require no publication service.

Each check uses at most four workers. Each writes a private coverage file and
separate output streams. The parent collects every result in group order
and merges coverage before the next suite appends its results. Workers
share a 1,170-second deadline within the existing 1,200-second check.
A timeout, missing coverage, discovery error or failed worker fails
the corresponding check. Each worker records completion only after
unittest reports success and accounts for every assigned case. An
early exit with code zero fails without this record.
All groups are submitted. A group still
queued at the deadline fails even if it had no time to run. The timeout
stops the direct worker. It does not guarantee cleanup of processes
started by a test. The runner preserves stdout, stderr and
`PYTHONWARNINGS=error`. Isolation prevents
legacy finalizers from contaminating another module's captured stderr. It does
not repair frozen response cleanup or suppress its remaining resource warnings.
Publisher checks, release pins and privacy assertions remain unchanged.

Gitleaks defaults cannot be waived by config, ignores or inline comments.
Hash symlinks without following them; snapshot scans exclude their targets.
Retain redacted diagnostics and the separate central Presidio/Gitleaks guard.

The native `history-secrets` check invokes `scripts/hooks.py scan-history`,
which
validates the configured external checkout and isolated tools before calling the
pinned central scanner's full-history entry. Missing, dirty, differently pinned
or invalid tooling, scanner errors and invalid summaries remain failures. The
central scanner's exact reviewed-nonsecret registry governs historical findings;
counts distinguish detected, individually reviewed and still-blocking findings,
while native logs retain hashed paths. No local allowlist or replacement
detection policy is introduced.

Ignored `artifacts/verification/` receipts bind revision, source-content digest,
dirty paths, coverage base, platform/toolchain, actual commands, exit codes,
scope and elapsed time. Required coverage, SBOM and limma outputs must be
nonempty. Source changes invalidate verification. Each attempt clears prior
generated outputs; interrupted receipts/cached passes are not success. Missing
resource measurements stay null. Retain failures and recheck changed bytes.

## Coverage and comparison base

The local patch gate uses Python/catalogue/SeSAMe Cobertura reports,
`--include-untracked`, `--branch-coverage` and **90%** minimum. A touched line
with an uncovered branch remains uncovered. Include production sources and
exclude test files; retain genuine reports for provider upload.

Default base is `origin/main`; `--base REF` or `VERIFY_BASE` records an exact
commit. CI selects PR base, merge-group base, previous push commit, then `HEAD^`
as fallback. Missing base/report fails. [Codecov](../codecov.yml) requires patch
**90%** and project `auto` with **1%** threshold. Project regression and
provider acceptance remain distinct from local measurement or successful upload.

[Planning scope](../scripts/verify_scope.py) applies only to a direct-main PR
with added/modified regular Markdown in `conductor/` or `research/`, excluding
`research/releases/`. Unstaged/untracked files, deletions, renames, nonregular
modes, submodules, code, other paths and unknown/stacked scope get full
checking.
Only catalogue supplemental debug/release modes may be not applicable;
instrumented catalogue coverage and every other gate still run. Non-PR runs
remain full. Record scope and actual timings before proposing any expansion.

## Hosted and official-device lanes

[Strict CI](../.github/workflows/ci.yml) handles PRs, main pushes, merge groups,
weekly schedules and manual dispatch on Ubuntu 24.04, with
immutable action pins,
full history, no persisted credentials and cancellation of superseded runs in
the same concurrency group. The strict job has a 45-minute limit; dependency
review/privacy use separate bounded jobs. Permissions are read-only except
strict-job OIDC for Codecov.

The external scanner setup runs after bootstrap and before both PR hook replay
and non-PR strict verification. Push, merge-group, scheduled and manual routes
receive the same pinned tooling.

On PRs, an ephemeral hosted checkout creates an actual local commit through the
installed native hook on the exact current-base merge tree. It verifies base
ancestry and tree equality, preserves replay evidence and
restores the candidate.
API staging alone is not acceptance. The replay uses no remote push or GitHub
write token. The ordinary strict step runs only on non-PR events, avoiding a
second full invocation inside the PR job.

Independent dependency review blocks low-or-higher known vulnerabilities in
runtime/development/unknown scopes without posting comments. Local Cargo and
frozen Python audits remain; Python results cover their actual installed
environment. The separate privacy job and native hook share central revision
`8008037eb6c2d96091d7aa3c693f09c28ca1b516`, preserving commit-range/full-history
semantics, value-free findings and coverage-gap reporting. Received
[central PR #566](https://github.com/edithatogo/repository-standards/pull/566)
adds an exact historical review of a public Git provenance identifier in an
existing source-intake branch. Independent reconstruction of the signed Git
object proves the identifier's role; public visibility alone is insufficient.
Received [central PR #570](
  https://github.com/edithatogo/repository-standards/pull/570
) also binds one exact public source checksum introduced in a separate
catalogue receipt. Independent recomputation verifies the original source
blob, while changed coordinates, staged copies and unreviewed neighbours
remain rejected. Those earlier increments left the scanner implementations,
action, installation script and runtime locks unchanged at their receiving
revisions. No source-intake file was included by those tooling updates.

The 20 December adoption follows [central PR #618](
  https://github.com/edithatogo/repository-standards/pull/618
) for one independently verified public upstream source revision in this
repository's routing receipt. Its native source replay must confirm the exact
original finding, while changed coordinates, staged copies, temporary merges
and unreviewed neighbours remain blocking. Original failed runs and source
bytes remain retained.

The received privacy installer uses an isolated **CPython 3.15.1** environment,
including its version-bound Presidio wheels and source-pinned PyYAML 6.0.4.
The canonical verification driver, publisher tools and their frozen commands
remain on Python **3.15.2**. The hook passes the separately configured privacy
interpreter to the scanner. The 20 December registry limit was 232 KiB.
Gitleaks 8.30.1, the isolated installer and the existing runtime pins remain
unchanged for the current adoption.

The [27 December producer](https://github.com/edithatogo/repository-standards/pull/709)
binds two occurrences of one public BioStudies study identifier in an
immutable commit. The [qualification record](qualification/biostudies-producer-receiving-2026-12-27/producer.json)
identifies its tested tree, receiving commit, source tests and prior failure.
The 257,056-byte registry retains the prior 368 reviews within the shared
256 KiB limit. The separate central merge-copy mechanism requires an
explicitly reviewed source, unchanged complete file and verified ancestry.
Neither BioStudies occurrence has that permission. The native tests reject
changed coordinates, a partial review, a separate merge and staged copies.
The shared scanner also reports blocking rows before advisory rows.
Full current, staged, range and history checks remain mandatory. This change
confers no dataset approval or publication authority.

Earlier exact reviews from central PR #408, [PR #442](
  https://github.com/edithatogo/repository-standards/pull/442
) and its [PR #445 fixture repair](
  https://github.com/edithatogo/repository-standards/pull/445
) remain preserved. Exact historical reviews do not by themselves admit staged
matches or another commit, path, line, rule or value. Current-source and actual
staged-candidate scans remain strict; any additional unreviewed finding blocks.
Original proof bytes and failed gate receipts remain preserved. The consumer
adopts the privacy scanner only; unrelated central capabilities retain their
own qualification and acceptance boundaries.

Codecov OIDC upload failures propagate. Use the canonical
[rare-venomics repository](https://app.codecov.io/gh/edithatogo/rare-venomics),
GitHub ID 1467227964. Resolve registration/App errors and requalify without
waivers, new tokens or suppression. Workflow artifacts last 14 days; preserve
durable evidence for longer-lived claims.

## Install the native pre-commit hook

Install in every working clone before implementation commits. Prepare the clean
pinned central scanner and isolated runtime using
[its guidance](https://github.com/edithatogo/repository-standards/blob/8008037eb6c2d96091d7aa3c693f09c28ca1b516/privacy/local-hooks.md).
Set all three absolute paths outside this repository:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/hooks.py install \
  --privacy-root "$PRIVACY_CHECKOUT" \
  --privacy-python "$PRIVACY_PYTHON" \
  --gitleaks "$GITLEAKS_BIN"
git config --local --get core.hooksPath
```

Expected path: `.githooks`. Installation checks the clean pinned checkout,
isolated CPython 3.15.1, Gitleaks 8.30.1 and executable wrapper, preserving
conflicting hooks for integration. Stage the complete candidate:
partial staging,
untracked candidates and abnormal index entries are rejected. The hook scans
the actual staged tree, runs strict verification and proves index/HEAD/worktree
unchanged. Failures block the commit; no bypass or cached-success substitution.
[Integration guidance](repository-integration.md#native-pre-commit-enforcement)
retains alternate-index handling and the separate server-side boundary.

## Receiving and other execution lanes

Use the existing protected PR route with current-base `strict-verification`,
`privacy-and-secrets`, `dependency-review`, `codecov/patch`, applicable
specialised
checks and independent exact-candidate review. Preserve zero mandatory approving
human reviews. [Ruleset evidence][ruleset-evidence]
records historical enforcement; re-observe actual checks/settings at
integration.
Verify changed blobs and receiving-main execution before claiming delivery.
Merged status, generated reports and earlier successful sources are
insufficient.

Follow [hosted-first policy](local-development.md): free standard hosted runners
for eligible work; actual official-device qualification only for its documented
workload-specific condition. Keep restricted human data out of public jobs and
untrusted PR code off personal machines. Code receipts do not clear source
rights, institutional, method, N1 or scientific gates. Current readiness remains
in [Conductor](../conductor/dependencies.json).

Publication remains source-bound through reviewed manifests and the trusted
publisher; verification grants no Hub upload authority. Preserve the actual
reference/fixture commands, pinned upstream sources and output requirements in
[raw/Q](preprocessing-qualification.md), [QC/p-value](qc-qualification.md) and
[native QC](native-qc-qualification.md). Requalify affected method changes;
missing inputs/upstream skips never count as acceptance. Code tests cannot
qualify an unsupported platform or private scientific production run.

## Central standards and template reconciliation

Preserve central policy, inherited defaults, Renovate and one Conductor.
Subprojects/exact pins justify the local caller. Apache-2.0 code does not grant
dataset/third-party rights. Earlier inspected revisions and receipts remain in
[the original contract](../conductor/policy/history/2026-12-10-ci-plan.md.txt).

## Historical receiving references

These headings preserve existing links to matching sections in the unchanged
original contract. [The history index](../conductor/policy/history/README.md)
provides the pinned GitHub rendering and source/digest. Old receipts do
not
attest today's changed bytes or instruct repetition of completed repairs.

### 4 December — conservative change-aware PR verification (candidate)

[Historical scope candidate and failures][hist-4dec-scope].

### 4 December — accepted full-scope implementation and first planning-only canary

[Historical receiving and canary criteria][hist-4dec-receiving].

### 5 December — observed planning-only qualification and hosted bootstrap candidate

[Historical planning result and bootstrap candidate][hist-5dec-planning].

### 5 December — observed bootstrap qualification

[Historical bootstrap qualification][hist-5dec-bootstrap].

### 5 December — T00.11 receiving-main qualification

[Historical T00.11 receiving evidence][hist-5dec-t0011].

### 7 December — coordinated strict-verifier and runner repair

[Historical diagnostic/version failures][hist-7dec-diag].

### 7 December — actual coordinated repair integration

[Historical repaired candidate and receiving outcomes][hist-7dec-repair].

[hist-4dec-scope]: ../conductor/policy/history/2026-12-10-ci-plan.md.txt
[hist-4dec-receiving]: ../conductor/policy/history/2026-12-10-ci-plan.md.txt
[hist-5dec-planning]: ../conductor/policy/history/2026-12-10-ci-plan.md.txt
[hist-5dec-bootstrap]: ../conductor/policy/history/2026-12-10-ci-plan.md.txt
[hist-5dec-t0011]: ../conductor/policy/history/2026-12-10-ci-plan.md.txt
[hist-7dec-diag]: ../conductor/policy/history/2026-12-10-ci-plan.md.txt
[hist-7dec-repair]: ../conductor/policy/history/2026-12-10-ci-plan.md.txt
[ruleset-evidence]:
  qualification/strict-ci-2026-11-22.md#29-november--required-merge-check-enforcement
