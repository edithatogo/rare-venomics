# Local development and hardware

**Updated 5 December 2026 — owner direction: hosted first.** Use free standard
GitHub-hosted runners in this public repository unless the intended workload
genuinely requires another route. The earlier 22 November blanket owner-device
requirement is superseded. A local-device exception uses the official runner
from [actions/runner](https://github.com/actions/runner), not an emulator. An
actual run of the intended workload and revision is always required; code,
infrastructure, owner-device and scientific acceptance remain distinct.

## Default free hosted route

The [Nextflow qualification guide](../tools/nextflow/README.md) explains how
to run the two synthetic table checks on GitHub Actions, compare outputs
with the direct commands and verify restart after a failure. This optional
job uses a separate read-only environment.

The [GitHub-hosted runner
reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners),
[Actions limits](https://docs.github.com/en/actions/reference/limits) and
[billing
policy](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
checked 5 December list standard public Ubuntu x64/ARM64 and Windows x64/ARM64
at 4 CPUs, 16 GB RAM and 14 GB SSD; standard ARM64 macOS at 3 CPUs and 7 GB RAM,
and Intel macOS at 4 CPUs and 14 GB RAM. Standard jobs have a six-hour execution
limit. Larger/GPU runners are billed even for public repositories; do not use
them without separate authorisation. These are provider specifications, not
measured usable resources. Check actual disk, peak memory and elapsed time;
account for environment installation and input/output overhead.

1. Workload: CI, unit/integration tests, security and provider checks

   Default disposition: Existing free hosted Strict CI, with current-base hook
   and receiving evidence

2. Workload: Public metadata/reference-only work and invented-data technical
   qualification

   Default disposition: Free standard hosted runner where inputs and outputs are
   eligible; reuse existing qualified workflows

3. Workload: Generic model-output contracts and benign synthetic model smoke
   tests

   Default disposition: Hosted CPU first when model terms/access, exact artifact
   inventory, runtime and actual resource budget permit; no restricted inputs,
   unreviewed model download or scientific execution

4. Workload: Governed human-level data, restricted clinical narratives,
   credentials or local-only material

   Default disposition: Keep out of public hosted jobs; use the appropriate
   approved secure environment, or hold if unavailable

5. Workload: Work that exceeds actual CPU, RAM, disk, time, accelerator or
   target-device constraints

   Default disposition: Consider batching/checkpointing or supported smaller
   workloads where scientifically equivalent, then use documented approved
   fallback if required

Choose the smallest existing eligible route. Record source/rights and output
disclosure decision separately from compute feasibility, exact
revision/tool/model/input identities, actual commands, outcomes and resource
evidence. Do not send gated credentials to PR code, upload weights or restricted
data as public artifacts, use a cache as proof of provenance, or bypass
data/scientific admission. No blanket authorisation of new downloads, public
uploads, clinical analysis, paid compute or previously deferred experiments. Do
not reroute existing molecular-source or publication workflows incidentally.
Public aggregate/source-linked outputs still require the established release
decision. Where the free route cannot be qualified, document the concrete
blocker and keep only the affected milestone held.

### Model reference feasibility (metadata only)

The pinned original MedGemma 4B repository listing totals approximately 8.64 GB,
including 8.60 GB of Safetensors files; MedGemma 1.5 4B is similar, and the
MedGemma 2 E4B listing totals approximately 16.02 GB. See [issue #30 metadata
receipt](https://github.com/edithatogo/rare-venomics/issues/30#issuecomment-7429998965).
A standard Ubuntu CPU runner is a candidate for the original model's eligible
benign synthetic smoke test, not proof of full-precision fit. Disk, runtime
installation, CPU operator support, peak memory and duration must actually pass;
standard runners lack a dedicated GPU. The uncompressed MedGemma 2 E4B listing
alone exceeds the stated 14 GB disk budget; do not assume it can run unchanged
on that lane. Quantisation, offload or another representation is a separate
comparison, not the frozen reference. Existing gated model access and use terms,
source/benchmark eligibility and N0/N1 requirements remain in force. No weights
or model execution are authorised or observed by this policy change.

## Hardware record

Purchase/configuration correspondence was privately inspected on 22 November
2026. Only relevant machine specifications are recorded here; no invoices, email
identifiers, personal addresses, order identifiers or payment details are
published. These are historical configuration records, not live hardware
detection or benchmark results.

1. Machine: 14-inch MacBook Pro

   Evidence-supported configuration: Apple M1 Max; 10-core CPU, 24-core GPU; 32
   GB unified memory; 512 GB SSD

   Proposed role: Interactive work, small/cohort-level CPU analyses, Apple ARM64
   compatibility and numerical checks

2. Machine: Desktop workstation

   Evidence-supported configuration: Intel Core i9-14900K, 24 cores / 32
   threads; 128 GB DDR5; NVIDIA GeForce RTX 4060 with 8 GB VRAM; 4 TB Samsung
   990 PRO NVMe; additional 500 GB NVMe for Linux; Windows 11 Pro and configured
   Linux dual boot

   Proposed role: Main CPU/memory-intensive matrix processing and resampling;
   Windows x64 and separately Linux x64 qualification; CUDA only for a justified
   supported workload

The invoice identifies **RTX 4060**, resolving the earlier ambiguous “4600”. Do
not copy every vendor description as a verified hardware specification; the live
GPU/driver, OS, installed RAM, free disk and effective memory settings must be
recorded when an actual run begins. The desktop's two boot environments are not
two independent machines.

For scale, an illustrative 850,000-probe × 200-sample float64 matrix contains
**1.36 GB of numeric values** (850,000 × 200 × 8 bytes), before IDs, masks,
copies, intensities and model workspace. One 850,000 × 62 matrix is about 422
MB. These arithmetic examples are not measured peak memory. Use cohort-wise
processing and record actual peak RSS and disk use. The 128 GB workstation
offers useful headroom; the M1's 32 GB is sufficient to investigate modest
cohorts with a measured memory plan. Its 512 GB disk makes unnecessary duplicate
raw archives particularly unattractive.

Keep CPU float64 as the numerical reference. GPU memory is not extra CPU RAM,
Apple Metal does not provide double precision in the same way as CPU code, and
GPU hardware alone does not justify a GPU implementation. No job has been
benchmarked on either device in this review.

## Conditional official local runner policy

Use the official [self-hosted runner
reference](https://docs.github.com/en/actions/reference/runners/self-hosted-runners),
[installation
guidance](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners)
and [security
guidance](https://docs.github.com/en/actions/reference/security/secure-use).
These are fallback lanes, not prerequisites of eligible hosted work:

1. Lane: Mac CPU

   Required host identity / intended labels: official runner, macOS ARM64;
   standard labels self-hosted/macOS/ARM64 plus a project-specific local label

   Acceptance: Pinned-source build and relevant float64 numerical/consumer
   checks

2. Lane: Windows CPU

   Required host identity / intended labels: official runner, Windows x64;
   self-hosted/Windows/X64 plus project label

   Acceptance: Native toolchain and scientific contract checks; WSL/Linux
   results do not prove Windows acceptance

3. Lane: Linux CPU

   Required host identity / intended labels: official runner on a supported
   Linux x64 environment; self-hosted/Linux/X64 plus project label

   Acceptance: Linux-specific CLI/build qualification, especially C or
   compiler-dependent components

4. Lane: NVIDIA

   Required host identity / intended labels: Same qualified desktop environment
   plus a verified custom GPU label

   Acceptance: Only after driver/device/runtime capability and the exact
   CPU-versus-GPU numerical comparison pass

These are intended labels, not claims of existing registrations. GitHub's
documented supported OS/version matrix must be checked against the installed
system; the Linux dual-boot record alone does not prove a supported
distribution/version.

For this public repository, **do not automatically run untrusted pull-request
code on either personal workstation**. Use maintained/trusted revisions and an
explicitly invoked local qualification workflow, a dedicated account or isolated
environment, least-privilege tokens, time/resource limits and a clean working
directory. Do not expose patient files, credentials, home directories or private
evidence in workspaces, caches or uploaded logs. GitHub specifically warns that
untrusted jobs can persistently compromise self-hosted runners; labels and
ephemeral registration alone do not sandbox arbitrary code.

Use separate caches keyed by OS/architecture/toolchain and relevant
dependency/source state. A runner receipt records exact source and workflow SHA,
runner release/OS/architecture, toolchain/dependencies, input hashes, commands,
run URL/job, outcome, timing, peak memory and unavailable measurements. A source
review, shell invocation in this cloud workspace, configured YAML or queued job
is not a local-runner success.

For eligible workloads the existing central
[Rust reusable
workflow](https://github.com/edithatogo/repository-standards/blob/main/.github/workflows/rust-ci.yml)
currently selects a hosted Ubuntu runner. Use the hosted lane by default; where
an actual owner device must be qualified, use the separate official local
workflow. Retain any applicable hosted release/security gates; local development
qualification and hosted release attestation have different purposes.

**Current status:** the actual limma-rust fork now has a
[manual official self-hosted
workflow](https://github.com/edithatogo/limma-rust/blob/main/.github/workflows/local-qualification.yml)
for existing formatting, clippy and corpus checks. Its
[setup
receipt](https://github.com/edithatogo/limma-rust/blob/main/conductor/evidence/local-workflow-setup-2026-11-22.md)
names labels and prerequisites. No owner device, runner registration, service
activation or local job was observed. The 104-test cloud Linux replay is
separately recorded and does not close this gate. The atlas now also has real
manual catalogue/publisher qualification and source-bound publication workflows;
their static checks and observed cloud execution are recorded separately from
future owner-device runs. Neither requires untrusted public-PR execution.

## Optional credential-free Colab preflight (11 December 2026)

This consumer originated with the central [optional Colab
preflight](https://github.com/edithatogo/repository-standards/blob/e741eac136357241582eb059de755d9da7ea64b4/.github/workflows/colab-qualification-preflight.yml)
in [PR #389](https://github.com/edithatogo/repository-standards/pull/389). The
[local workflow](../.github/workflows/colab-qualification-preflight.yml) remains
manual and credential-free. The R extension pins
`edithatogo/liquid-finetune@0c7653ba757720dff7d7f375595aca2d3798fa60`, merged by
[producer PR #13](https://github.com/edithatogo/liquid-finetune/pull/13), with
tree `d2141a44106113e58c282bd350325df575fb7df2`. Its six focused suites cover
53 protected-command, 21 public-lifecycle, 18 resource-contract, 15 environment,
30 R-workload and eight exact-source CPU tests: 145 tests in total.
The [PR CPU qualification](https://github.com/edithatogo/liquid-finetune/actions/runs/48674325079)
and [pre-commit checks](https://github.com/edithatogo/liquid-finetune/actions/runs/48674325159)
passed. The separate [producer receiving-push run](https://github.com/edithatogo/liquid-finetune/actions/runs/48675037383)
also passed both mandatory CPU jobs on the merged source, including a fresh
native R serial qualification. The separate [protected Colab execution](https://github.com/edithatogo/liquid-finetune/actions/runs/48675665494)
passed the exact environment, complete families, actual two-worker test,
checkpoint controls and verified cleanup. The consumer adds
`test_colab_r_environment.py` and `test_colab_r_qualification.py` to the four
existing fixed suites; these credential-free tests simulate provider and
installation boundaries.

### Previous resource preflight received

[Consumer PR #210](https://github.com/edithatogo/rare-venomics/pull/210) received
the earlier producer source `1ad7c7795cf367d88acd0b0da1cd6d98d1f10126` on main
at `d09702ba4de6bfa8e853c80622bd8f31a471a50e`. Its separate
[receiving-main Strict run](https://github.com/edithatogo/rare-venomics/actions/runs/48656332413)
passed all 44 checks. The actual main-only
[manual preflight](https://github.com/edithatogo/rare-venomics/actions/runs/48657879293)
then executed all four suites, with 97 tests passing on Python 3.12.16 in its
first attempt. This closes the earlier resource package's execution boundary;
this substantive package reconciles it as received in Conductor. The
[dated resource evidence](qualification/colab-resources-2026-12-11.json) remains
unchanged as the original preparation snapshot. The later receiving and manual
outcomes are reconciled in the new [R qualification evidence](qualification/colab-r-qualification-2026-12-11.json).
Those earlier passes do not qualify the new producer source or six-suite loop.

### R consumer scope and acceptance

The objective is to receive the fixed R environment and workload contracts
through the existing manual preflight, while recording actual runtime
qualification separately. Existing milestone references are `T00.context`,
`T00.strict_code` and `T00.hosted_ci`. Root integrates the contribution; the
environment contributor prepared the workflow, this document and the new R
evidence file in an isolated consumer worktree, then released all three paths
to root. Root is the sole current writer of those paths and the serial package
register. Scientific protocols, numerical
consumer code, acquisition, publisher and milestone readiness stay outside this
contribution.

`WP-COLAB-R-01` is registered for review in this four-file candidate, refreshed
onto [PR #212](https://github.com/edithatogo/rare-venomics/pull/212)'s merge
`0e2170c1ff0547c3e3ca1aaec64c1c3d4f03711a`. The R evidence records the exact
source and receiving checks for this base. The earlier assurance-to-designs
handoff and its completed metadata increment remain in the unchanged
[PR212 handoff receipt](qualification/venomics-designs-2026-12-11/integration-handoff-2026-12-11.json).

Only `conductor/work-packages.json` transfers serially from
`WP-VENOMICS-DESIGNS-01` to this R package. The designs package retains review
status, every other reservation and its scientific conditions. The received
`WP-ASSURANCE-01` entry is preserved exactly, including its acceptance and
receiving references, active status and unresolved wider scope. PR #188's
numerical paths and all 34 non-register PR212 paths remain unchanged. The
previous direct assurance-to-R proposal is retained as superseded history.

Source-integration acceptance requires independent review, an actual installed
native-hook replay on the current-base candidate, all required hosted checks,
exact changed-blob read-back and receiving-main verification. The new actual
main-only manual preflight must then execute all six suites at the new immutable
pin. New consumer acceptance remains explicitly pending in the R evidence.
Local tests, the previous 97-test manual run and a source merge cannot replace
those results.

### Unchanged manual controls

The workflow requires an explicit repository opt-in. For this owner-authorised
implementation, `COLAB_PREFLIGHT_ENABLED=true` was saved and verified in GitHub.
After source integration, dispatch **Optional Colab qualification preflight**
on main to complete the new consumer execution requirement. The stable repository
ID/current slug, main-only dispatch,
first-attempt check, serial concurrency, eight-minute timeout, action pins and
sanitized test environment are preserved. Remove the variable to disable.
There is no PR or scheduled trigger, Google credential, provider call, runtime
allocation, quota expenditure, package installation or scientific input in this
consumer. The exact source SHA and observed Python version are printed.

Successful execution qualifies only the six credential-free contract suites.
It does not install or qualify the live CLI, accelerator, cohort preprocessing
or any scientific result. The actual allocator remains at its existing producer;
this repository adds no second client, credential store, allocator or scheduler.

### Separately qualified resource use

The [pinned producer instructions](https://github.com/edithatogo/liquid-finetune/blob/0c7653ba757720dff7d7f375595aca2d3798fa60/fork-qualification/README.md#resource-discovery-and-measurement-11-december-2026)
describe read-only `resource-discovery` and explicit standard/high-memory
resource requests. They retain protected authorization, one owned runtime,
eligible exact shapes, bounded execution, no automatic fallback/retry and
verified cleanup. Their five-CU rate estimate is not a provider-enforced billing
cap. A plan name or API eligibility alone does not guarantee available capacity.
TPU resource modes measure host resources, not TPU HBM or numerical support.

### Observed account resources

The [source-bound evidence](qualification/colab-resources-2026-12-11.json)
preserves the full sanitized discovery and resource reports, artifact hashes,
source commits, actual run IDs, refusals and cleanup outcomes.

| Request | Actual result | Evidence |
| --- | --- | --- |
| Read-only discovery | Ten eligible profiles; H100 explicitly ineligible. The API subscription class is `PRO`, which does not distinguish the Google One Ultra tiers. | [Discovery run](https://github.com/edithatogo/liquid-finetune/actions/runs/48650524191) |
| High-memory CPU | Eight effective CPUs, 50.99 GiB RAM, 225.83 GiB total disk. Observed account rate 0.26 CU/hour. Measurement passed; owned runtime released and both inventories verified empty. | [CPU run](https://github.com/edithatogo/liquid-finetune/actions/runs/48651177139) |
| G4 standard | Eligible, but the one allocation request was refused with RPC 9 / `NO_RUNTIMES`. No runtime remained. | [G4 run](https://github.com/edithatogo/liquid-finetune/actions/runs/48651777135) |
| A100 high-memory | Eligible, but the one allocation request was refused with RPC 9 / `NO_RUNTIMES`. No runtime remained. | [A100 run](https://github.com/edithatogo/liquid-finetune/actions/runs/48652394281) |

The refusals do not identify whether capacity, quota or another account policy
caused the result. The recorded zero net account debit is not proof of zero
billed cost. The observed rate is not a guaranteed per-runtime tariff. Maximum
provider concurrency remains unknown; this implementation allows one owned
runtime at a time and performs no automatic retry or hardware substitution.
The request file was returned to authentication-only mode after the probes.
The [final authentication run](https://github.com/edithatogo/liquid-finetune/actions/runs/48653300963)
passed with zero active runtimes and empty public inventory.

### Qualified R environment and workload

The producer now supplies a daemon-free bootstrap for exact R 4.5.2, limma
3.66.0, jsonlite 2.0.0 and statmod 1.5.2. It reuses the unchanged 111-package
environment lock and pins the size and SHA256 of all 115 downloaded archives,
including micromamba and the three R source packages. Packages install offline
after byte verification; the native entry checks the exact versions and isolated
library. The environment deadline is 420 seconds. The protected R request keeps
one owned runtime, a 780-second remote limit, a 900-second probe and a 30-minute
job envelope. Its five-CU monitored estimate covers the whole job envelope and
cleanup, and remains an observed rate estimate rather than a provider billing
cap.

The fixed source manifest pins nine unchanged public consumer/test files at
`rare-venomics@d09702ba4de6bfa8e853c80622bd8f31a471a50e`. The stages are the
existing 16-feature invented cohort test, the complete 408,966-feature by
22-sample named-consumer test, and two concurrent independent copies of that
full-size test after a fresh memory-headroom check. Each R process has one
BLAS/OpenMP thread. Complete primary and sensitivity families contain 388,717
and 396,817 features; moderation and BH adjustment remain within each complete
family.

| Actual execution | Total seconds | Peak R-process RSS, bytes |
| --- | ---: | ---: |
| Local clean bootstrap | 171.034 | — |
| Local 16-feature test | 7.843 | 96,522,240 |
| Local serial full-size test | 100.686 | 998,797,312 |
| Producer PR fresh serial | 103.461 | 966,500,352 |
| Producer receiving fresh serial | 89.886 | 964,923,392 |
| Protected high-memory Colab R | 211.486 | See measurements below |

The local development helper install verified 324,091,280 download bytes and
all four exact versions, followed by checks of later guards. It was not a
Colab execution. The local 16-feature synthetic test used that existing
environment and passed 58 rejection checks. The local full-size serial test
retained the whole primary and sensitivity families; it did not qualify a pair.

The producer PR ran on standard hosted CPU with the exact reviewed tree. Its
bootstrap, small test and full-size test took 29.425, 5.216 and 67.844 seconds.
The receiving execution ran on the immutable merged source; its corresponding
stages took 25.646, 4.213 and 58.725 seconds. Completed-stage replay and tamper
rejection passed. Each hosted execution qualified one worker.

The protected Colab execution used an actual high-memory CPU host. Its
bootstrap, small test and serial full-size test took 31.258, 3.912 and 86.291
seconds; two full-size tests together took 88.881 seconds. Two workers
qualified, all four completed checkpoints replayed without rerunning R, and
tamper rejection and both inventory cleanup boundaries passed.

The [R evidence](qualification/colab-r-qualification-2026-12-11.json) records
exact measurements, hashes, retained failures and their source boundaries.
Local serial effect differences were at most `1.33226762955019e-15`; residual
degrees of freedom, BH values and confidence-interval comparisons matched their
reference checks exactly. The hosted serial preflight qualifies one worker.
Independent empirical-Bayes oracle qualification remains outside these
synthetic executions.
The local pair was not run because fresh usable memory after the required
reserve was below 4 GiB; the resource hold remains recorded.
The [actual Colab run](https://github.com/edithatogo/liquid-finetune/actions/runs/48675665494)
used eight effective CPUs and 50.99 GiB RAM. The serial R process peaked at
1,000,300,544 bytes; the two workers overlapped for 87.375 seconds and their
summed RSS, sampled every 0.1 seconds, peaked at 1,851,564,032 bytes (1.72 GiB).
This sampled process measurement is distinct from whole-VM memory use. The
observed pair completed in 88.881 seconds, compared with 86.291 seconds for
one serial job: about 1.94 times the throughput in this single comparison.
It is not a repeated performance estimate or a provider concurrency maximum.

The qualified initial configuration is two independent full-family workers,
with one BLAS/OpenMP/MKL thread each. Admission preserves the larger of 2 GiB
and 20% of effective RAM as reserve, then requires two workers' worth of the
larger of 2 GiB and twice the fresh serial R-process peak RSS. On this host the
reserve was 10.20 GiB. Fresh CPU, memory and disk checks remain mandatory;
worker counts above two have not been qualified.

All three Colab full-size tests preserved the same complete families and input
hashes. Maximum effect error was `1.77635683940025e-15`, ordinary-SE error
`2.22044604925031e-16` and p-value arithmetic error `4.44089209850063e-16`;
residual-df, BH and confidence-interval errors were zero. Completed-stage
checkpoints bind fixed commands, helpers, lock, source, environment, thread
settings and retained output bytes. All four checkpoints replayed with zero R
processes and rejected actual output tampering. Partial empirical-Bayes/BH
resume and durable recovery after loss of an ephemeral runtime remain
unqualified.

The single owned runtime was released and both public and legacy inventories
were verified empty. The observed account rate was 0.26 CU/hour; its estimate
over the complete 30-minute envelope was 0.13 CU, not a measured final debit.
The rounded account debit observed in the log was 0.01 CU; billing finality is
not established by that observation. The request was returned to
authentication-only mode after the successful run. The [final authentication
run](https://github.com/edithatogo/liquid-finetune/actions/runs/48676780378)
passed on the unchanged accepted source tree, with zero active runtimes,
empty public inventory and idle account usage.

High-memory CPU remains the first measured Colab candidate for this R/limma
work. Moving an admitted scientific job still requires its exact environment,
input/output and numerical contract on the observed host. Preserve all source,
institutional and frozen N1 conditions. This engineering qualification uses
invented inputs; it does not send private cohort manifests or patient data to
Colab, admit a scientific analysis or replace the existing eligible hosted/local
route. Maximum provider concurrency and acceptance of scientific workloads on
Colab remain unestablished.

The central [adoption contract](https://github.com/edithatogo/repository-standards/blob/e741eac136357241582eb059de755d9da7ea64b4/docs/optional-colab-qualification.md)
and the applicable local scientific/source gates remain separate from the
producer's bounded resource qualification.
