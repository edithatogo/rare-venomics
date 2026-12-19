# Performance engineering programme

Owner direction: 19 December 2026, Australia/Brisbane.
This is the implementation and acceptance plan, not a measured speedup or
a declaration that the harness is already deployed. Execute through the
[Conductor work plan][work-plan]. Preserve current scientific admission,
the independent numerical references and the qualified fallback.

## Outcome and ownership

Make runtime, memory, allocations, copying, I/O and scaling observable from
whole workflow to hot kernel. Optimise measured constraints while retaining
the exact scientific method, full output families and traceable failure states.
A Rust implementation is not accepted merely because it is fast or compiles.

[Repository-standards F04][central-f04] owns the shared performance receipt,
comparison policy, producer validation and inheritance contract. Reuse its
[paired performance evaluator][paired] and current maintenance workflow.
Rare-venomics owns method-specific workloads, source rights, statistical
acceptance, numerical references and the consumer adapter. Limma performance
changes belong in the existing limma owner repository.

Use the existing Conductor, CI, publisher and evidence registry. No additional
scheduler, benchmark service, credential, paid runner or dependency collection
is needed. Only install a diagnostic tool when its assigned measurement needs
it; pin and qualify that tool before accepting its output.

## Requirements

- **Priority:** Must **Requirement:** Frozen workload, source, toolchain, build,
  resource and method identities **Acceptance evidence:** Reproducible receipt
  and exact output verification

- **Priority:** Must **Requirement:** Separate correctness, profiling and
  uninstrumented timing **Acceptance evidence:** Three explicit outcomes; no
  profiler time used as a speed claim

- **Priority:** Must **Requirement:** End-to-end and named-stage CPU, elapsed
  time, memory and I/O **Acceptance evidence:** Actual measurements or explicit
  unavailable values with scope and units

- **Priority:** Must **Requirement:** Independent references, full families and
  decision boundaries **Acceptance evidence:** Unchanged tolerances, zero lost
  masks/rows and retained failed cases

- **Priority:** Must **Requirement:** Paired base/head measurements and
  calibrated noise **Acceptance evidence:** Raw repetitions, order, variance and
  central evaluator output

- **Priority:** Must **Requirement:** Bounded, free standard public hosted
  execution **Acceptance evidence:** Time, RAM, storage, parallelism and
  artifact limits; no paid fallback

- **Priority:** Must **Requirement:** Reusable central harness with pinned
  consumer adoption **Acceptance evidence:** Two consumer receipts before
  general rollout; no copied second engine

- **Priority:** Must **Requirement:** Systematic Rust APIs, names, licensing and
  release controls **Acceptance evidence:** Package/feature matrix, source
  provenance and release checklist

- **Priority:** Should **Requirement:** Stack, allocation, cache and thread
  diagnostics **Acceptance evidence:** Selected profiler capability observed on
  actual runner

- **Priority:** Should **Requirement:** Cross-platform, compiler and feature
  qualification **Acceptance evidence:** Explicit supported matrix and held
  unsupported combinations

- **Priority:** Should **Requirement:** Algorithm, layout, batching and
  concurrency experiments **Acceptance evidence:** Whole-workload improvement
  with unchanged semantic outputs

- **Priority:** Could **Requirement:** SIMD, PGO, LTO and alternative allocator
  trials **Acceptance evidence:** Separate measured candidates; portable
  fallback retained

- **Priority:** Later **Requirement:** GPU, distributed compute and new
  numerical methods **Acceptance evidence:** A real eligible consumer, measured
  ceiling and independent contract

## Observed starting point

The inspected default branch is `ed0815134a17836e741d0c92c06dd3ff6a9236ec`.
Existing R/native jobs and Python launchers record some elapsed times and
process RSS. These are useful baselines, but do not constitute complete
call-stack, allocation, I/O or stage attribution. The existing
[SeSAMe roadmap][sesame-roadmap] records the same limitation.

The full Strict CI run [50435991455][baseline] passed on that exact source.
This is engineering baseline evidence, not a new performance experiment.
The held [SeSAMe stage comparison][parity] and [limma full-scale
exchange][limma]
remain independent numerical requirements. No speedup is measured by this
planning increment.

The retained integer ECDF experiment is only a synthetic algorithm example.
Its integer-only histogram result is not a SeSAMe, Rust or GPU speed claim.
Dye-corrected intensities can be fractional. Never quantise them to reuse that
experiment without a separately justified method and equivalence contract.

## Measurement architecture

```mermaid
flowchart TD
  A["Frozen workload and method contract"] --> B["Independent correctness"]
  B --> C["Diagnostic profile"]
  B --> D["Uninstrumented paired runs"]
  C --> E["Small measured optimisation"]
  D --> E
  E --> B
  D --> F["Central receipt and comparison"]
  F --> G["Consumer review and bounded release"]
```

### Tool assignments

- **Layer:** Workflow and process **First choice:** Existing phase timers, GNU
  time, runner/cgroup counters where available **Purpose and limit:** Explicit
  process-tree versus single-process scope; retain unknowns

- **Layer:** Python **First choice:** Existing cProfile; Scalene when
  native/Python/memory attribution is needed **Purpose and limit:** Python
  orchestration only; profile spawned R/Rust processes directly

- **Layer:** R **First choice:** Rprof and memory profiling; native profiler for
  compiled calls **Purpose and limit:** State CPU versus elapsed sampling;
  record GC and symbol availability

- **Layer:** Native Rust/C **First choice:** perf where permitted, or samply on
  supported runner **Purpose and limit:** Call stacks, thread activity and
  optional hardware counters; missing permissions remain unavailable

- **Layer:** Rust hot kernel **First choice:** Criterion from its current
  maintained project **Purpose and limit:** Warm-up, repetitions, throughput,
  compiler barriers and input size; no end-to-end claim from a microbenchmark

- **Layer:** CLI comparison **First choice:** Existing paired producer or
  hyperfine adapter **Purpose and limit:** Paired same-runner repetitions;
  exclude setup only when the question permits

- **Layer:** Heap investigations **First choice:** Existing allocator counters;
  dhat/heaptrack only when needed **Purpose and limit:** Allocation
  count/lifetime and copying; separate diagnostic builds

- **Layer:** Deterministic CI cost **First choice:** Callgrind-compatible
  instruction measurement if a timing noise problem remains **Purpose and
  limit:** Instruction count is not elapsed time and does not model every
  hardware effect

[Scalene][scalene], [Criterion][criterion], [samply][samply],
[Rprof][rprof] and [hyperfine][hyperfine] have different measurement boundaries.
Do not install all of them in every job. Run the smallest relevant adapter.
No AI profiler optimisation endpoint or paid model is part of this plan.

### Stage boundaries

Instrument acquisition/cache, compressed read, IDAT parse, manifest join,
raw extraction, Q, C, D, P, B, derived beta/M views, QC, mapping, design,
matrix export/import, fit, empirical Bayes, multiple testing, enrichment and
artifact serialization separately. Add optional source intake/Parquet/graph
and simulation stages only for their actual consumers.

Record elapsed and CPU time separately. Assign a stable stage identifier and
parent process/run identifier. Sum only non-overlapping work intervals;
parallel stage durations do not sum to wall time. A whole-process high-water
RSS cannot be attributed to one stage. Maximum child RSS is not simultaneous
process-tree RSS. Never sum each child's all-time peak and call it a tree peak.

Memory receipts must state observed bytes, collector, sample interval,
measurement scope and sampling limitations. Distinguish peak resident memory,
peak virtual memory, allocator/live bytes, allocation volume and bytes copied.
For cgroups record whether memory.current/memory.peak include file cache and
children. Missing permissions or counters are null, not zero or success.

### Receipt and reproducibility

Use the central contract and link method-specific protocol/parameter payloads
through its existing reference fields. Do not add undeclared top-level fields
to the closed envelope or fork its schema. Every observation binds:

- Repository, immutable base/head/tree, source digest and clean/dirty state.
- Workload ID, generator/source version, exact input and oracle hashes,
  dimensions, seed, sample/probe identities and complete family size.
- Command argv, exit status, timeout/OOM/interruption, start/end, stage and
  parent run, tool versions and raw output artifact digests.
- OS/architecture/runner image, CPU and available instruction sets, RAM,
  quotas, CPU/thread budget, affinity if available and runtime libraries.
- Compiler/toolchain, lockfile, features, profile, target, flags, allocator,
  BLAS implementation/threading and reproducibility settings.
- Cache state, cold/warm definitions, setup/compile/network inclusion,
  repetition/order, collector overhead and uncertainty.
- Numerical/mask result, complete output denominators and independent oracle
  result, separately from the timing comparison.
- Artifact sizes, storage/retention and source-specific disclosure conditions.

Do not put raw clinical inputs, secrets, unrestricted environment dumps or
unredacted private command arguments in public receipts. Logs and profiles can
contain source paths and data; validate their disclosure before preserving.
Public benchmark inputs are synthetic or specifically eligible public technical
data. All execution is in approved hosted workflows; no local dataset retention.

A frozen definition can legitimately share one run ID across new attempts.
Require unique attempt/observation identities and reject duplicate
(run ID, attempt ID, block, arm, iteration) observations. Also reject swapped
base/head labels, missing or truncated raw measurements, unsupported schema
versions, nonfinite/negative timings, changed workload hashes, mixed thread
counts, partial families and stale pass receipts.
Record infrastructure failure separately from method failure and regression.

## Workload ladder

- **Workload:** Tiny synthetic **Required coverage:** Zero, missing, ties,
  extreme tails, empty controls, duplicate IDs, reordered addresses, boundary
  thresholds **Decision:** Known answers and error/rollback semantics

- **Workload:** Kernel scale **Required coverage:** Geometric sizes and
  missingness masks, balanced and skewed signals **Decision:** Complexity,
  allocation and cache behaviour

- **Workload:** Complete synthetic matrix **Required coverage:** Existing
  408,966-feature n18/n22 families and appropriately bounded n40 extensions
  **Decision:** Whole-family limma exchange and memory ceiling

- **Workload:** Technical arrays **Required coverage:** Existing eligible
  EPIC/EPICv2 GM12878 inputs, then separately qualified HM450 scope
  **Decision:** All six stages and all probes; no cohort admission

- **Workload:** End-to-end native consumer **Required coverage:** Existing fixed
  input/export/reference route **Decision:** Workflow wall/CPU/memory/I/O and
  output equality

- **Workload:** P1 QC/enrichment **Required coverage:** Frozen MethylAid
  controls and missMethyl universe/annotation/edge cases **Decision:**
  Numerical, flag, tail and family preservation

- **Workload:** Stress and portability **Required coverage:** Resource limits,
  interrupted writes, multiple thread counts, supported OS/architectures
  **Decision:** Bounded failure, repeatability and supported matrix

- **Workload:** Later domain consumers **Required coverage:** Actual regional,
  simulation, tabular or graph workloads **Decision:** Activate only from an
  observed need

Full-resolution scale experiments use bounded batches within free runner
resources. A memory hold is recorded honestly. A smaller experiment can
qualify its own size only; it cannot silently replace the intended full case.
Complete empirical Bayes and BH families remain intact when chunks are used.

## Experimental discipline

1. Freeze the question, inputs, outputs, workload sizes, repetitions, noise
   policy, material effect and correctness criteria before running candidates.
2. Build base and candidate using the same declared environment. Separate
   dependency download, build and cache population from compute measurements
   unless cold-start cost is the intended outcome.
3. Interleave or pre-randomise base/head order on the same runner instance.
   Pin equal thread budgets and avoid simultaneous competing benchmark jobs.
4. Preserve all repetitions, failures and outliers with reasons. Calibrate
   dispersion across sessions before selecting a regression threshold.
   Distinguish within-session repeats from independent runner sessions.
5. Report effect sizes, distributions and uncertainty. Reuse the central
   paired evaluator and its declared sign-test policy. Do not label
   nonsignificance as equivalence or cherry-pick the fastest repetition.
6. Correct for multiplicity or use a predeclared primary workload when
   testing many optimisations. Replay on held-out inputs to limit overfitting.
7. Re-run the complete correctness family, then repeat the uninstrumented
   benchmark. Record negative results and revert ineffective complexity.
8. Baseline refresh requires a reviewed source/workload/environment change.
   Never rebaseline solely to hide a regression.

A provisional ten-percent budget is not an established SLO. Set actual
thresholds from the consumer's resource need and measured variability.
Initially results are advisory; hard gates require repeatable sensitivity to
a deliberately introduced regression and acceptable false-positive behaviour.
A measurement gate cannot override a numerical or scientific gate.

## Optimisation sequence

### First: remove measured avoidable work

Audit repeated parse/decompression, manifest rebuilds, buffer copies and
materialised beta/M/weight matrices. Reuse immutable annotations by content
hash. Borrow validated compatible buffers. Avoid allocating all-ones weights
or optional derived matrices. Keep cache invalidation source-bound.

Use batch operations and contiguous access appropriate to actual algorithms.
Arrow buffers can be shared only where layout, validity and lifetime match;
separate chunks, compressed Parquet and Zarr decoding are not magically
zero-copy. Keep dense numerical matrices dense where that fits the method.
The Silver/GraphRAG programme retains its existing medallion prerequisites.

### Then: algorithm and numerical kernel work

For limma, first profile the actual pinned owner implementation. A candidate
experiment groups features with identical effective design/missingness and
reuses factorisation, with a bounded cache. A missingness mask alone is
insufficient when weights or covariates differ. Preserve rank, pivot,
estimability, residual degrees of freedom and full empirical Bayes/BH families.
Do not replace the independent R oracle with the production Rust method.

For SeSAMe, execute the [parity repair plan][sesame-repair] before accepting
optimisations. Then examine sorted floating-point ECDF lookup, buffer reuse,
per-channel passes and independently safe sample parallelism. Keep threshold
inequalities, tie rules, correction order, masking reasons and beta floors.

Profile enrichment mapping versus probability-weight fitting and tail
evaluation before choosing a kernel to port. A different enrichment method
is not a faster implementation of the same scientific contract.

### Finally: hardware and build choices

Measure bounded sample/feature parallelism and one explicit thread budget.
Avoid nested Rayon/BLAS/OpenMP oversubscription. Diagnose memory bandwidth,
cache misses, branch behaviour and false sharing before changing layout.
Test serial and parallel numerical/decision reproducibility independently.

Consider SIMD, alternative allocators, LTO and PGO only after profiling.
Require target-feature detection, a portable path, representative training
workloads, an untouched evaluation corpus and whole-workload evidence.
Default to safe Rust and f64. Unsafe code, reduced precision or changed
floating-point evaluation needs a separately reviewed necessity and proof
obligation; a speed target never authorises it.

## Harness engineering and automation

- **Tier:** PR **Trigger and scope:** Existing strict checks; small
  deterministic semantic and performance-smoke workloads **Required output:**
  Invalid receipt/family and gross resource regressions detected

- **Tier:** Scheduled bounded **Trigger and scope:** Selected representative
  paired workloads on free standard public runners **Required output:** Raw
  repeats, trends and advisory comparisons

- **Tier:** Release or manual qualification **Trigger and scope:** Full
  qualified matrix, supported environments and adverse cases **Required
  output:** Independent exact-source acceptance and rollback evidence

- **Tier:** Diagnostic **Trigger and scope:** Explicit selected hotspot
  investigation **Required output:** Profiles retained separately from benchmark
  evidence

Reuse existing workflow concurrency, timeouts, permissions, immutable action
pins and cancellation. Keep credential-bearing publication separate from
read-only tests. No PR-provided commands, model suggestions or artifact text
may choose arbitrary executables. A missing profiler leaves that observation
unavailable and does not relax existing security or scientific checks.

Test the harness itself with deliberately slow/allocating fixtures, child
processes, failing exits, timeout/OOM simulations where safely feasible,
truncated receipts and mismatched inputs. Demonstrate each claimed detector
can fail for its intended defect. Use fault injection and selected mutation
testing on validators; coverage alone is insufficient.

Reuse existing A02/A05/A06/A07 supply-chain, fuzzing, mutation, release and
operational assurance. Extend evidence only for a concrete new interface.
Check supported feature combinations, no-default-features, MSRV/current
toolchain, release/debug, docs/examples, cross-architecture and deterministic
seed handling. Miri/sanitizers apply where relevant; no synthetic success for
unsupported environments.

## Inheritance and maturity

F04 first publishes the versioned contract and qualifies the existing paired
evaluator's integration. The consumer records an immutable central commit,
file digest/size and supported schema. It validates downloaded bytes through
the existing pinned-component pattern, preserving offline verification of
already approved bytes. Do not depend on a moving main branch.

Qualify rare-venomics and one existing second consumer such as limma-rust.
The second consumer must actually execute the shared protocol; two copies of
one report do not demonstrate portability. Then use the existing standards
rollout/drift workflow to propose reviewed pin upgrades. Consumer-specific
method gates cannot be overwritten by central defaults.

Production maturity requires reproducible independent replay, complete
supported-platform results, no unexplained decision/mask discrepancies,
validated resource envelopes, actionable documentation, backward-compatible
schema/API changes, release provenance and an exercised rollback.
A release candidate stays optional until each named consumer accepts it.
Retain the qualified reference fallback and earlier failures.

## Implementation links

- [Executable Conductor sequence][work-plan].
- [P1 Rust migration and later library roadmap][migration].
- [Source-grounded SeSAMe repair tasks][sesame-repair].
- [Existing Rust workspace contract][workspace].
- [Current CI and source gates][ci].
- [Current scientific/backend replacement policy][replacement].

[work-plan]: ../conductor/tracks/t07-backend-qualification/performance-and-rust-plan.md
[central-f04]: https://github.com/edithatogo/repository-standards/blob/51d0fb2f5931f3a8b2e637b5e85223b9266ad8cd/docs/language-maintenance-assurance.md
[paired]: https://github.com/edithatogo/repository-standards/blob/51d0fb2f5931f3a8b2e637b5e85223b9266ad8cd/scripts/paired_performance_budget.py
[baseline]: https://github.com/edithatogo/rare-venomics/actions/runs/50435991455
[sesame-roadmap]: sesame-rs-roadmap.md
[parity]: qualification/t07-sesame-parity-audit-2026-12-15/README.md
[limma]: qualification/pr188-follow-on-2026-12-12/full-exchange-receiving.json
[sesame-repair]: sesame-parity-repair-plan.md
[migration]: rust-migration-programme.md
[workspace]: contracts/sesame-rs-workspace.md
[ci]: ci-plan.md
[replacement]: backend-replacement-policy.md
[scalene]: https://github.com/plasma-umass/scalene
[criterion]: https://github.com/criterion-rs/criterion.rs
[samply]: https://github.com/mstange/samply
[rprof]: https://stat.ethz.ch/R-manual/R-devel/library/utils/html/Rprof.html
[hyperfine]: https://github.com/sharkdp/hyperfine

The coordinated central planning candidate is
[repository-standards PR #584][central-candidate]. Its source acceptance and
later executable consumer inheritance are separate gates.

[central-candidate]: https://github.com/edithatogo/repository-standards/pull/584

## 19 December continuation: executable diagnostic coverage

The received first increment is preserved in
[its source-bound archive](../conductor/archive/t07_performance_rust_increment1_20261219/index.md).
The continuation uses
[one frozen workload contract](contracts/performance-workloads-v1.json)
and the existing T07 work package. Source integration, actual hosted results,
receiving on main, durable publication and elapsed observation are separate
acceptance steps.

- **Python:** cProfile records function costs for complete technical-array
  orchestration and comparisons. The receipt records process CPU, I/O counters
  and lifetime peak RSS. Tracemalloc runs on the bounded invented positive
  control; allocation tracing stays off during full-array replay to preserve
  its memory envelope.
- **R:** Rprof samples the original technical-array and enrichment methods.
  Bounded function and heap summaries retain sampled time and positive heap
  changes. These heap samples are not process RSS or complete allocation
  ownership.
- **Rust and native code:** Callgrind and DHAT record instructions, allocation
  lifetime and copies for the unchanged enrichment APIs and invented
  10,000/100,000-locus QC inputs. A separate 32 MiB allocation control checks
  that collection is working. Instrumented time is diagnostic.
- **Shared measurement:** The received central collector, evaluator and
  authoritative envelope verifier retain raw attempts, execution order,
  output hashes, limits and failures.
- **Independent consumer:** Six separately assigned limma-rust runner blocks
  exercise complete and missing R fixtures, with fixed slowdown, wrong-output
  and skipped-work controls. Each job supplies one matched pair;
  repetitions within a job do not add independent runner blocks. Distinct
  provider assignments do not attest physical or statistical independence.

Scalene remains an available Python investigation option. This continuation
implements cProfile, tracemalloc, Rprof, Callgrind and DHAT; it does not claim
Scalene execution. Native and R coverage is necessary because Python-only
profiling cannot explain the complete numerical pipeline.

The new qualification lane records Rust 1.95.0 and 1.100.1, x86-64 and Arm64,
all features and no default features, Clippy, rustdoc and the declared formatter.
Each actual attempt must succeed before that cell is qualified. Existing
Strict CI, installed-hook replay, native numerical comparisons and privacy
gates remain independent requirements. Public standard hosted runners and
bounded jobs retain the zero-spend constraint.

The central verifier is received from an immutable six-file closure, including
the authoritative schema and hash-locked isolated validator dependency. A
verification report must match the complete canonical envelope, its run ID and
attempt ID. It reports exactly what it checked: local bytes at read time.
The publisher must freeze and upload those bytes; local validation alone
does not authenticate a producer, prove atomic multi-file snapshots or
establish durable retention.

Durable preservation uses the existing Hugging Face publisher and existing
dataset. The reviewed plan pins provider repository/workflow/run/attempt,
source, compressed artifact hash and size, and exact member inventory.
Original ZIPs and original claims remain unchanged. A separate preservation
report records re-verification and immutable Hub readback; it cannot rewrite
what ran in an earlier attempt.

### Performance decisions and continued observation

A profile identifies a candidate change; accept it only after repeating the
uninstrumented paired protocol and the complete scientific comparison.
Retain a change only if its supported workload improves without new numerical,
masking, memory or portability failures. Record negative outcomes and restore
the accepted producer pin when a candidate regresses.

The second consumer defines a prospective 14-day observation window with at
least ten distinct observed days and at most fourteen scheduled cohorts.
Same-day retries cannot manufacture elapsed maturity. Hardware strata remain
separate. Missing, noisy, stale or drifted evidence prevents promotion.
A compiler or shared-producer update requires a new source-bound receiving
cycle, with the previous qualified fallback available. This window remains
open until the actual dated evidence meets the frozen requirements.

The residual work is now evidence-driven: receive the integrated candidate;
inspect actual profiles; qualify a justified optimisation; retain the complete
second-consumer cohort through the trusted publisher; observe the declared
window; and independently review supported-domain release readiness.

### First observed native diagnostic targets

The native stages of
[run 50468413564](https://github.com/edithatogo/rare-venomics/actions/runs/50468413564)
executed on candidate `20067d8aec1bc525642f85a0a4e890e935d07159`.
Artifact `17301977424` is 236,131 bytes with SHA-256
`6af006349df426c8bdb6d8a76524b66e478e0b1033459e0b3d742ffb0450bb31`.
The complete job failed later because the R image lacked GNU time; that
failure remains recorded. The following observations concern only its
completed native diagnostic stages and invented workloads.

| Workload | Instructions | Diagnostic target |
| --- | ---: | --- |
| Enrichment, 1,024 CpGs | 18,237,315 | Probe mapping: 50.25% inclusive |
| Detection, 10,000 loci | 83,290,902 | Table parsing: 38.58% inclusive |
| Detection, 100,000 loci | 812,834,132 | Parsing: 39.58%; writing: 26.95% |

Callgrind percentages are inclusive of child calls; overlapping categories
must not be added as independent costs. These measurements identify work
inside these commands, not an R-versus-Rust performance comparison.

At 100,000 loci, DHAT observed 71,798,779 total allocated bytes over 1,200,413
heap blocks. Total allocation is not live memory or peak RSS. Enrichment
allocated 907,077 bytes over 12,697 heap blocks and copied 219,918 bytes.
The independent positive control observed at least its declared 32 MiB
allocation and 16 MiB copy, and output comparisons passed under each profiler.

The first optimisation candidates are fewer per-field allocations in the
fixture transport, buffered output, and reuse of deterministic probe/gene
indices. Preserve the existing numerical order and independent reference.
Compare a frozen baseline with the proposed change using complete output
identities and the uninstrumented paired protocol before accepting it.
These observations do not activate a new whole-library port or establish a
production bottleneck.


### Received second-consumer artifacts and final integration

[Limma PR #11](https://github.com/edithatogo/limma-rust/pull/11)
merged at `d4d1d13652f5ba7f93117f4b11cb1ec9929d4974`, with the same
qualified tree `39596e200dbea8f96aeda788f7aae10955dd58ed`.
Its actual push/main
[performance run 50473098799](https://github.com/edithatogo/limma-rust/actions/runs/50473098799)
completed all six blocks and provider-cohort verification. All seven original
archives were checked for exact size, digest and ZIP integrity. The six blocks
contain 48 source/run/attempt-bound research envelopes with matching canonical
worker-verification digests. The three runtime strata contain three, two and
one runner blocks; all 24 comparisons remain inconclusive at the frozen minimum
of six. The push run is not a scheduled observation day or a speedup claim.

The [reviewed preservation plan](experiments/performance-evidence.json) retains
the original rare-venomics canary unchanged and adds only those seven actual
main-receiving artifacts. Durable retention requires the existing publisher's
successful immutable byte readback; including an artifact in the plan is not
that outcome. Current-source qualification, integration and receiving results
are recorded in [rare-venomics PR #427](https://github.com/edithatogo/rare-venomics/pull/427).

Repeated current-main and formatter updates interrupted the original R
reference installation before numerical comparison. The P1 workflow now lets
its bounded current attempt finish when the branch advances, retaining the
45-minute job limit and its existing step/resource budgets. Each final source
still requires its own complete numerical and strict qualification. Interrupted
attempts remain interrupted evidence, and the prospective observation window
retains its original dates and acceptance conditions.
