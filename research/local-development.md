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

## Optional credential-free Colab preflight (8 December 2026)

Owner-directed adoption of the central [optional Colab
preflight](https://github.com/edithatogo/repository-standards/blob/e741eac136357241582eb059de755d9da7ea64b4/.github/workflows/colab-qualification-preflight.yml)
from [PR #389](https://github.com/edithatogo/repository-standards/pull/389). The
central workflow is manual, not reusable via workflow_call; the [local consumer
copy](../.github/workflows/colab-qualification-preflight.yml) changes only the
repository guard (stable repository ID and current slug) and uses the
already-pinned repository-local harden-runner action. Retain the central exact
Liquid qualification source and three fixed credential-free fake-boundary
suites; no fork edits or new client implementation.

Disabled by default. After exact-head hosted source checks, independent review
and receiving-main acceptance, an owner may explicitly set the Actions
repository variable `COLAB_PREFLIGHT_ENABLED=true` and dispatch **Optional Colab
qualification preflight** on main. Only first attempts, serialized; no PR or
scheduled trigger, Google credential, provider call, runtime allocation, quota
expenditure, new package installation or scientific inputs. Remove the variable
to disable. The checkout SHA and observed Python version are printed by the
inherited workflow. Successful execution qualifies only this credential-free
contract replay; it does not install or qualify the live google-colab-cli,
actual accelerator, cohort preprocessing or any scientific result.

A real Colab consumer requires separate review of the maintained client/API and
hash-locked dependencies, exact protected source, least-privilege credentials,
an independently enforceable no-expenditure or explicitly authorized spend
policy, serial allocation and exact owned-runtime teardown/read-back. Do not
invoke the Liquid fork's live campaign from this repository, pass private cohort
manifests or patient data to Colab, alter publication workflows, or replace
eligible hosted/local scientific execution on the basis of this preflight.
Follow the central [adoption and live hold
contract](https://github.com/edithatogo/repository-standards/blob/e741eac136357241582eb059de755d9da7ea64b4/docs/optional-colab-qualification.md).
No live preflight execution or consumer admission is claimed at source staging.
