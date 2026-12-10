# Local development and hardware

**Updated 5 December 2026 — owner direction: hosted first.** Use free standard
GitHub-hosted runners in this public repository unless the intended workload
genuinely requires another route. The earlier 22 November blanket owner-device
requirement is superseded. A local-device exception uses the official runner
from [actions/runner](https://github.com/actions/runner), not an emulator. An
actual run of the intended workload and revision is always required; code,
infrastructure, owner-device and scientific acceptance remain distinct.

## Default free hosted route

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
manual and credential-free. The owner-directed resource extension now pins
`edithatogo/liquid-finetune@1ad7c7795cf367d88acd0b0da1cd6d98d1f10126`, the merged
source from [producer PR #12](https://github.com/edithatogo/liquid-finetune/pull/12).
Its reviewed tree is `326b3ca8953c04b0b3198b2591e29e258cb2efc8`.

The producer's 97 credential-free tests passed: 53 protected-command, 18 public
lifecycle, 18 resource-contract and eight exact-source CPU qualification tests.
Its [PR CPU qualification](https://github.com/edithatogo/liquid-finetune/actions/runs/48649824530)
and [pre-commit checks](https://github.com/edithatogo/liquid-finetune/actions/runs/48649824517)
passed. The separate [receiving CPU run](https://github.com/edithatogo/liquid-finetune/actions/runs/48650450596)
also passed all 97 focused tests, 316 existing regressions and the native CPU
controls. The focused source tests use simulated provider boundaries; actual
Colab observations are recorded separately below.
The consumer adds `test_colab_resources.py` to its three existing fixed suites.

### Consumer scope and acceptance

The objective is to receive the producer's resource-discovery and measurement
contracts through the existing manual preflight. Existing milestone references
are `T00.context`, `T00.strict_code` and `T00.hosted_ci`; no readiness state or
scientific admission changes. The root integrator owns five changed paths:
`.github/workflows/colab-qualification-preflight.yml`, this document,
`conductor/work-packages.json`, the [resource evidence](qualification/colab-resources-2026-12-11.json),
and the [prior-package receiving receipt](qualification/venomics-source-expansion-2026-12-11/receiving-reconciliation-2026-12-11.json).
The serial Conductor update closes only the completed PR #209 acquisition and
immutable-preservation boundary and registers `WP-COLAB-RESOURCE-01` for review.
All 69 milestone states are retained. Scientific protocols, publisher,
acquisition code and the dependency graph remain outside this change. The
producer retains its own integration boundary and protected credentials.

Source-integration acceptance requires independent review, the actual
installed-hook/current-base hosted checks, exact changed-blob read-back and
receiving-main verification. Record those outcomes in this consumer's PR/CI
evidence. `WP-COLAB-RESOURCE-01` remains in review until the additional actual
main-only manual preflight succeeds. Its execution receipt is distinct from
local replay or PR checks. This source-preparation snapshot claims no live
consumer workflow execution or scientific workload.

### Unchanged manual controls

The workflow requires an explicit repository opt-in. For this owner-authorised
implementation, `COLAB_PREFLIGHT_ENABLED=true` was saved and verified in GitHub.
After source integration, dispatch **Optional Colab qualification preflight**
on main to complete the package execution requirement. The stable repository
ID/current slug, main-only dispatch,
first-attempt check, serial concurrency, eight-minute timeout, action pins and
sanitized test environment are preserved. Remove the variable to disable.
There is no PR or scheduled trigger, Google credential, provider call, runtime
allocation, quota expenditure, package installation or scientific input in this
consumer. The exact source SHA and observed Python version are printed.

Successful execution qualifies only the four credential-free contract suites.
It does not install or qualify the live CLI, accelerator, cohort preprocessing
or any scientific result. The actual allocator remains at its existing producer;
this repository adds no second client, credential store, allocator or scheduler.

### Separately qualified resource use

The [pinned producer instructions](https://github.com/edithatogo/liquid-finetune/blob/1ad7c7795cf367d88acd0b0da1cd6d98d1f10126/fork-qualification/README.md#resource-discovery-and-measurement-11-december-2026)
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

### Workload qualification still required

High-memory CPU is the first measured candidate for the existing R/limma work.
Moving an admitted scientific job requires its exact pinned environment,
input/output and numerical contract to be qualified on the observed host.
Preserve each complete empirical-Bayes/multiple-testing family and all source,
institutional and N1 conditions. This preflight does not send private cohort
manifests or patient data to Colab or replace the existing eligible
hosted/local scientific route. The exact R 4.5.2, limma 3.66.0 and jsonlite
2.0.0 environment still needs a qualified daemon-free installation on Colab.
The next bounded engineering checks are the existing 16-feature invented
cohort test and then the complete 408,966-feature by 22-sample invented
named-consumer test. Resource measurement alone does not establish their
numerical results.

The central [adoption contract](https://github.com/edithatogo/repository-standards/blob/e741eac136357241582eb059de755d9da7ea64b4/docs/optional-colab-qualification.md)
and the applicable local scientific/source gates remain separate from the
producer's bounded resource qualification.
