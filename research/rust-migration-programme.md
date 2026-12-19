# Rust migration programme and later library roadmap

**Owner-directed plan, 19 December 2026.** This is the implementation plan for
the P1 migration candidates and their qualification through sustained maturity.
It complements [performance engineering][performance], the [T07 execution
plan][execution], the existing [SeSAMe programme][sesame] and the
[replacement policy][replacement]. It does not claim that a planned crate,
benchmark, method or release already exists or has passed.

The inspection baseline is Rare-Venomics
`ed0815134a17836e741d0c92c06dd3ff6a9236ec`. Read current source, active work
packages and path ownership again before implementation. Current readiness is
recorded only in [Conductor dependencies][dependencies]. Task labels below are
planning references, not a second status register. In this document **P1 means
migration priority**; it does not rename the existing P1 clinical paper.

## 1. Decisions and scope

1. Finish and qualify the existing SeSAMe Rust stages and retain limma's
   existing numerical owner. Correctness work precedes promotion of an
   accelerated replacement. A passing performance benchmark cannot resolve a
   numerical or masking hold.
2. Plan **MethylAid-compatible numerical QC** and **missMethyl-compatible
   probe-aware enrichment** as the two P1 migrations. Port the actual runtime
   slice used by named consumers. A package name is not an instruction to copy
   all its plotting, interactive UI or unrelated statistical methods.
3. Establish baseline profiles before selecting optimisation work. An identified
   deployment benefit, such as an independently usable Rust QC stage, can
   justify a migration even if the original is fast; record that rationale
   separately from a speed claim. None of these new ports has a measured
   speedup at this planning boundary.
4. Reuse existing readers, typed axes, fixture generators, native comparators,
   serializers, receiving gates and the central performance harness. Retain an
   independently runnable R reference. Do not translate the independent audit
   harness into the same production core and then call it an oracle.
5. Keep a qualified native route available until its exact replacement has
   passed method, consumer, operational and scientific admission boundaries.
   Optional ports do not become prerequisites for unrelated scientific work.

- **Work:** SeSAMe numerical and masking repair **Existing owner / milestone:**
  T07; `T07.technical_preprocessing` **Target boundary:** Existing
  `meth-preprocess` stages and independently pinned R/C comparators

- **Work:** MethylAid-compatible QC **Existing owner / milestone:** T07;
  `T07.technical_preprocessing`, `T07.consumer_contract` **Target boundary:**
  Five numerical QC diagnostics and flags; independent native reference

- **Work:** missMethyl-compatible enrichment **Existing owner / milestone:**
  T07; `T07.consumer_contract` **Target boundary:** First `gometh` and `gsameth`
  runtime contracts already exercised by this repository

- **Work:** Release and continuing qualification **Existing owner / milestone:**
  T00/T07; `A05.advanced_verification`, `A07.operational_maturity` **Target
  boundary:** Supported platforms, consumers, update replay and rollback

- **Work:** Shared performance evidence **Existing owner / milestone:** T00;
  `T00.strict_code` and the existing assurance milestones **Target boundary:**
  Repository-standards-owned schema, runners, validation and adoption contract

The planning package is `WP-T07-PERFORMANCE-RUST-01`. It adds executable tasks
and acceptance criteria through the existing owner plans; it creates no new
canonical milestone/status ledger and changes no completed native method state.

The existing [native QC implementation][native-qc] and [reference
qualification][native-reference] are starting points, not disposable prototypes.
MethylAid's control-based detection estimator is different from pOOBAH.
missMethyl's probe-number and multi-gene corrections are different from ordinary
GSEA, hypergeometric enrichment and CAMERA. Preserve those distinctions.

## 2. Names, package boundaries and Rust conventions

Continue the owner's `meth-*` package family inside `tools/sesame-rs`. Preserve
the current `meth-types`, `meth-io` and `meth-preprocess` identities and the
separate `limma-core` owner. SeSAMe.rs remains the project label; it does not
require `-rs` in Cargo package names. New names describe capabilities.

- **Capability:** Sample QC **Planned Cargo package:** `meth-qc` **Rust
  crate/import name:** `meth_qc` **Creation rule:** Add when its first licensed,
  independently testable QC function is implemented

- **Capability:** Probe-aware enrichment **Planned Cargo package:**
  `meth-enrichment` **Rust crate/import name:** `meth_enrichment` **Creation
  rule:** Add with the first qualified mapping/numerical slice, after provenance
  disposition

- **Capability:** Existing preprocessing **Planned Cargo package:**
  `meth-preprocess` **Rust crate/import name:** `meth_preprocess` **Creation
  rule:** Extend existing modules; no second preprocessing crate

- **Capability:** Existing I/O and axes **Planned Cargo package:** `meth-io`,
  `meth-types` **Rust crate/import name:** `meth_io`, `meth_types` **Creation
  rule:** Reuse existing contracts; add only a required shared type

- **Capability:** Differential modelling **Planned Cargo package:** Existing
  `limma-core` **Rust crate/import name:** `limma_core` **Creation rule:**
  Extend its own LM tracks; retain separate-process integration until linking is
  cleared

These are internal proposed names, not a claim that crates.io names are
available or that publication is authorised. Keep `publish = false` until a
separate release decision. Do not create empty crates, new repositories,
duplicate wrappers or placeholder dependencies. If the first QC increment fits
the existing module and licence boundary, keep it there until a separate
package provides an actual consumer or distribution benefit; record one
canonical implementation.

Apply [Rust API naming][rust-naming] and [Cargo compatibility guidance][semver]:

- Use kebab-case package/directory names, snake_case imports/modules/functions,
  UpperCamelCase types/traits/variants and SCREAMING_SNAKE_CASE constants. Use
  `as_`, `to_` and `into_` according to borrowing, copying and ownership.
- Prefer checked constructors, typed errors and borrowed slices/views. Keep
  identifiers, genome builds, probability/status fields and axes explicit.
  Reject incompatible shape/order/identity rather than silently zipping or
  truncating arrays. Do not panic for malformed external input.
- Use workspace metadata and the existing edition/toolchain policy. Declare
  and test the supported Rust version. Lock executable/workspace dependency
  graphs and test the lowest supported dependency/toolchain combination when
  making a library compatibility claim.
- Keep CPU `f64` functionality small by default. Make actual optional
  integrations additive features, using meaningful names such as `serde` or
  `parallel`, with [Cargo feature closure][features] checked. No default
  Python, R, GPU or full dataframe runtime. Do not add mutually exclusive
  algorithm choices as features whose unification silently changes results;
  select numerical methods explicitly at runtime or through distinct APIs.
- Prefer existing stdlib and installed dependencies. Each new dependency needs
  an exact purpose, licence/features/MSRV review, build-size/resource evidence
  and all affected callers tested. A method-compatible native component may be
  retained when rewriting it would add unqualified code.
- Document units, missingness, errors, allocation/copy behaviour, determinism,
  thread budget and algorithm/version provenance. Keep scientific contract
  versions separate from Cargo SemVer. A numerical change may require new
  scientific qualification even when source-level APIs remain compatible.

### Provenance and licence prerequisite

The official [missMethyl metadata][missmethyl-package] declares GPL-2; the
[MethylAid metadata][methylaid-package] declares GPL (>= 2). The pinned
[MethylAid comparator record][qc-comparator] identifies the exact existing
1.44.0 source. The current Rust workspace's Apache-2.0 declaration cannot be
blindly applied to translated or copied upstream code. Nor does invoking a
component in another process settle all source or distribution obligations.

Before implementation, record source revisions, algorithm descriptions,
copyright/attribution, copied versus independently authored portions, upstream
dependency licences, annotation/data terms and the intended distribution.
Choose an explicitly compatible package and linking boundary. When that
disposition is unresolved, retain the existing external reference process and
hold the affected copied-source implementation. Keep unrelated accepted Rust
components and scientific work progressing. No new licence is selected by
this plan, and no third-party communication is authorised by it.

## 3. Common implementation and acceptance ladder

Each batch has a named consumer, predecessor, exact inputs, implementation,
executable check, independent review and receiving evidence. Use one coherent
work package for compatible changes and one integrator for overlapping paths.
Do not open a PR for every row. Extend existing scripts and fixtures before
introducing another harness.

- **Stage:** M0: contract and reuse **Required work and evidence:** Census
  actual callers; profile stage; freeze method/options, axes, failure domains,
  oracle and licence/provenance **Exit condition:** Named consumer, supported
  scope and acceptance tolerances fixed before inspecting candidate outcomes

- **Stage:** M1: minimal implementation **Required work and evidence:** Small
  independent known-answer cases; failing regression before each repair; typed
  implementation and stable export **Exit condition:** Intended slice works;
  unsupported cases fail explicitly; no production promotion

- **Stage:** M2: numerical qualification **Required work and evidence:** Fresh
  pinned native oracle, full intermediate outputs, decision boundaries, full
  families and complete failure accounting **Exit condition:** Every
  prespecified field and decision criterion passes for the claimed scope

- **Stage:** M3: robustness **Required work and evidence:** Property/metamorphic
  tests, bounded fuzzing, targeted mutation, resource bounds,
  missing/duplicate/error paths **Exit condition:** Demonstrated rejection and
  diagnostic behaviour; no false-green gate; no hidden unsupported domain

- **Stage:** M4: performance and portability **Required work and evidence:**
  Uninstrumented paired baselines; diagnostic profiles; supported
  compiler/OS/architecture matrix and reproducible build metadata **Exit
  condition:** Measured benefit or documented deployment benefit; no
  unacceptable resource/numerical regression

- **Stage:** M5: consumer rollout **Required work and evidence:** Shadow
  execution, exact output contract, fixed downstream replay, restart and
  rollback rehearsal **Exit condition:** Intended consumer receives the exact
  qualified revision; fallback remains available

- **Stage:** M6: sustained maturity **Required work and evidence:** Release
  candidate, documentation/API review, update requalification, drift detection,
  maintained regression corpus **Exit condition:** One complete
  update-and-rollback rehearsal and continued receiving evidence; residual
  limitations published

Stages are evidence gates, not automatic calendar deadlines. A tiny fixture
pass does not complete M2; M6 is not implied by a high test count. QC-07/QC-08
and EN-08 continue through the shared P09-P12 robustness, rollout and maturity
work; they are not prerequisites requiring M6 before P09 can start. Maintain the
existing strict verification, native hook replay, privacy and provider checks.
Use free standard public hosted execution for eligible synthetic/public
fixtures. Follow the hosted-only execution policy with zero local repository
or dataset
retention; approved storage and execution rules still apply.

The implementation batches register exact commands with the inherited harness.
After a crate exists, its baseline command includes:

```sh
cargo test --locked --manifest-path tools/sesame-rs/Cargo.toml --workspace
```

Add the existing `cargo fmt`, Clippy and repository verification commands,
feature/target tests and method-specific native workflows to the receipt.
This command template is planned execution, not an assertion of a test run.

## 4. P1-A: MethylAid-compatible numerical QC

**Consumer:** the current per-pair assay-only QC stage and its receiving
serializer. Scope is MU, OP, BS, HC and DP plus their exact flags. The
interactive Shiny application and diagnostic graphics remain out of scope.

The current [native function][native-qc] pins MethylAid 1.44.0, minfi 1.56.0
and its matching reference assets. Its thresholds are MU 10.50, OP 11.75,
BS 12.75, HC 13.25 and DP 0.95; `value <= threshold` flags equality. DP is
the fraction of all loci passing MethylAid's native detection test at P < 0.01,
not the fraction of the fixed 408,966-site analysis family passing pOOBAH.
Those values describe the current contract; they do not establish universal
clinical limits or approve a new population's sample policy.

- **Batch:** QC-01 **Concrete implementation task:** Inventory every caller of
  `atlas_qc_methylaid`; time input, native summary, detection, control
  transforms and serialization separately **Required validation / receipt:**
  Profile and call graph; raw/control/sample axes; exact version and fixture
  pins; bounded licence decision

- **Batch:** QC-02 **Concrete implementation task:** Extend the existing native
  comparator to export intermediate quantities needed by Rust **Required
  validation / receipt:** Raw medians, selected control membership, channel
  means/transforms, native detection inputs and denominator; independently
  runnable oracle

- **Batch:** QC-03 **Concrete implementation task:** Reuse `meth-io` and
  `meth-types` for paired arrays and canonical controls; implement MU/OP/BS/HC
  in the chosen package/module **Required validation / receipt:** HM450 known
  answers; singleton and multiple samples; zero/nonfinite/missing controls;
  wrong channel, duplicate address and axis mismatch rejection

- **Batch:** QC-04 **Concrete implementation task:** Implement the pinned
  negative-control median/MAD detection estimator and DP aggregation **Required
  validation / receipt:** Intermediate agreement; zero dispersion and extreme
  tails; absent loci retained; strict P < 0.01 boundary; exact denominator

- **Batch:** QC-05 **Concrete implementation task:** Reproduce the five scalar
  diagnostics and exact flag decisions through the current serializer **Required
  validation / receipt:** Every metric, threshold, identifier and flag;
  immediately below/equal/above thresholds; no use of disease labels

- **Batch:** QC-06 **Concrete implementation task:** Replay the approved
  technical corpus; extend one additional platform at a time only after its
  independent reference is fixed **Required validation / receipt:** Full family
  and control inventories; scalar errors plus exact decisions; explicit
  unsupported-platform results

- **Batch:** QC-07 **Concrete implementation task:** Optimise measured hotspots,
  run shadow receiving and qualify the complete runtime replacement **Required
  validation / receipt:** Same input/version/thread budget, cold/warm timings,
  process-tree resources, deterministic flags, consumer rollback

- **Batch:** QC-08 **Concrete implementation task:** Complete M3–M6 and document
  the supported scope **Required validation / receipt:**
  Fuzz/resource/API/portability/update evidence, dependency closure and
  preserved native reference

The existing singleton-axis repair only restores a missing name after checking
the full underlying address and sample identity. Do not generalise it into
silent relabelling. Where the Rust reader has not independently passed the
required raw/control contract, supply frozen reference arrays to isolate QC
arithmetic, then qualify the reader-to-QC chain separately.

Acceptance is exact for identifiers, membership, flags, denominator, null and
failure semantics. Freeze continuous-field tolerances before candidate
comparison and report the full error distribution and worst cases. A small
numeric error that crosses a flag boundary is a failed decision criterion.

## 5. P1-B: missMethyl-compatible probe-aware enrichment

**Consumer:** existing GO `gometh` and Reactome/custom-set `gsameth` receiving
contracts, using the complete tested CpG universe. Prioritise deterministic
mapping and its numerical method. `goregion` and `gsaregion` are extensions
only when a frozen region consumer requires them. SWAN, RUVm and DiffVar are
separate methods and are retained on the later roadmap.

The existing [reference generator][native-reference] pins missMethyl 1.44.0,
BiasedUrn 2.0.12 and named annotation snapshots. It already preserves native
raw probabilities and a narrowly qualified receiver for the exact zero-count
inclusive tail. Reuse that work. A new implementation must distinguish
compatibility with the pinned raw calculation from the accepted receiving
contract; matching an invalid raw probability is not production acceptance.

- **Batch:** EN-01 **Concrete implementation task:** Census `gometh`, `gsameth`
  and mapping callers; profile annotation loading/flattening, mapping, PWF
  fitting, tails and BH separately **Required validation / receipt:** Exact
  API/options/versions and consumer family; identify reuse before new numerical
  code

- **Batch:** EN-02 **Concrete implementation task:** Extend the independent R
  generator with compact intermediate fixtures and full-family outputs
  **Required validation / receipt:** Full CpG/gene/set membership,
  missing/unmapped counts, equivalent-probe and fractional counts, PWF, odds,
  raw p and received p/FDR

- **Batch:** EN-03 **Concrete implementation task:** Implement deterministic
  named mapping and set construction **Required validation / receipt:** Unmapped
  and multi-gene probes, duplicate policy, genomic-feature restrictions, EPICv2
  replicate identifiers, build/version mismatch and empty-set dispositions

- **Batch:** EN-04 **Concrete implementation task:** Implement or reuse the
  specified bias/PWF fitting and odds calculation **Required validation /
  receipt:** Independent intermediate reference, ties, singleton/constant bias,
  near-degenerate probabilities and declared undefined domains

- **Batch:** EN-05 **Concrete implementation task:** Qualify the required
  Wallenius inclusive tails and existing fractional-count coercion **Required
  validation / receipt:** Small independently enumerable urn cases; full tails
  and endpoints; high-precision spot references; probability domain and
  monotonicity where mathematically applicable

- **Batch:** EN-06 **Concrete implementation task:** Compose `gometh` and
  `gsameth` outputs and complete-family BH **Required validation / receipt:**
  All original and received fields; ordering/IDs; zero-count boundary; excluded
  sets retained with reason; complete GO and Reactome/custom family

- **Batch:** EN-07 **Concrete implementation task:** Run falsification
  simulations and frozen downstream comparisons **Required validation /
  receipt:** Null calibration and probe-number/multi-gene bias; strong/weak
  effects, overlapping sets, selection-rule sensitivity; prespecified Monte
  Carlo uncertainty

- **Batch:** EN-08 **Concrete implementation task:** Optimise, shadow the real
  consumer and finish M3–M6 **Required validation / receipt:** Measured
  stage/end-to-end results, controlled memory/threading, stable export,
  replayable update and rollback

### Numerical and scientific constraints

- Preserve `all.cpg` independently of `sig.cpg`, the annotation universe and
  the selected gene-set collection. Do not change the family after seeing
  results. Store excluded/unmapped dispositions rather than dropping records
  without accounting.
- Preserve the pinned probe-number correction, multi-gene correction, PWF
  settings, fractional membership and integer tail/coercion semantics. These
  are part of the method. A mathematically preferable alternative requires a
  separately named method and prospective evaluation.
- For the received zero-count boundary, retain raw values and diagnostics,
  require the existing bounded evidence, set the proven inclusive P(X >= 0)
  boundary to exactly one and recompute BH over the full family. The existing
  reference checks a 1e-12 bound. Do not substitute blanket probability
  clipping, omit failing pathways or relax tolerances to obtain a pass.
- Use an existing suitable numerical dependency only after it passes the exact
  tail contract. Generic Fisher hypergeometric, GSEA or CAMERA algorithms are
  not substitutes. A validated native dependency is preferable to an
  unqualified custom Wallenius implementation.
- Preserve genome build and annotation release. The current gene-mapping
  reference uses a particular hg19 annotation while other assay stages may
  use hg38; never infer coordinate equivalence from a CpG identifier alone.
- Statistical calibration needs independent known-truth cases as well as
  agreement with upstream. Set simulation size and acceptable error with
  Monte Carlo uncertainty before executing the candidate; report all seeded
  scenarios, including null failures and loss of power.

## 6. Existing SeSAMe and limma work stays at its owner

The [SeSAMe audit][parity-audit] retains full platform/stage comparisons and
separate reference versus Rust holds. The SeSAMe repair tasks in the
[T07 execution plan][execution] resolve the smallest concrete divergence first,
then replay the complete chain:

1. Freeze raw addresses, manifest ordering, channel inference, masks, bead
   counts, controls and all numerical options; distinguish the native C
   sorted-address assumption from a Rust D/P/B defect.
2. Compare each stage with the same accepted input, exporting the intermediate
   background/quantile/ECDF values necessary to locate the first divergence.
   Add a minimal independent regression before changing a shared function.
3. Preserve floating-point values and reference tie/threshold semantics.
   The existing synthetic integer-histogram ECDF experiment does not establish
   an equivalent replacement for fractional, corrected pOOBAH intensities.
4. Require exact identities, channel choices, masks and missingness; preserve
   the existing continuous tolerances and full denominators. Retain every
   failed original output and classify intentional method differences.
5. Replay raw/Q/C/D/P/B, actual beta/M export and fixed downstream inputs on
   every claimed platform. A local regression pass is not full real-array
   parity, and code acceptance does not admit a cohort.

For limma, profile and extend `edithatogo/limma-rust` under its existing LM
tracks. Candidate reuse of factorizations by effective observed-sample mask
must preserve rank/pivot rules; weighted designs require the complete effective
design, not mask identity alone. Retain global empirical-Bayes and BH families.
Do not route new QC/enrichment work through a third limma implementation or
replace independent reference scripts with the candidate library.

## 7. Robustness beyond ordinary unit tests

The aim is measurable robustness, not a claim of being at the frontier merely
because more tools run. Add each method below where it tests an actual failure
mode; use the central harness rather than a parallel framework.

- **Risk:** Shared oracle error **Required engineering evidence:** Independent R
  process; separately authored small mathematical cases; targeted high-precision
  or third-implementation triangulation for disputed tails

- **Risk:** Axis/membership corruption **Required engineering evidence:** Named
  round trips and alignment checks; permutation tests with exact inverse
  mapping; missing/duplicate/unknown/build mismatch cases

- **Risk:** False invariance **Required engineering evidence:** Only
  mathematically justified metamorphic properties; do not assume arbitrary
  intensity scaling, probe duplication or family partitioning leaves a method
  unchanged

- **Risk:** Decision boundary drift **Required engineering evidence:** Adjacent
  representable values around each threshold, exact equality, signed
  zero/nonfinite policy, subnormal/extreme-tail cases and exact categorical
  decisions

- **Risk:** Gate that always passes **Required engineering evidence:** Targeted
  mutation of threshold, mask, annotation identity, tail sign or family size
  must fail the relevant check; unsupported/missing profiler results remain
  unknown/held

- **Risk:** Parser and resource failure **Required engineering evidence:**
  Bounded fuzzing of owned input boundaries, malformed/truncated/oversized
  inputs, allocation limits and timeout/cancellation cleanup; retain reproducing
  seeds

- **Risk:** Unsafe/native integration **Required engineering evidence:** Default
  safe Rust; review each justified unsafe block; Miri/sanitizer checks for
  applicable owned paths and supported targets; FFI ownership/lifetime/ABI
  contract

- **Risk:** Concurrency drift **Required engineering evidence:** Fixed thread
  budgets, serial/parallel equivalence, deterministic reduction and output
  order; race tooling only where shared state exists; no nested oversubscription

- **Risk:** Misleading speedup **Required engineering evidence:** Same
  source/input/method/outputs, paired raw samples, profiler overhead separated,
  cold/warm/build/I/O accounting, no cherry-picked runs or unqualified hardware
  extrapolation

- **Risk:** Unreproducible release **Required engineering evidence:**
  Lock/source/toolchain/asset hashes, dependency and licence checks,
  SBOM/provenance through existing standards, documented feature closure and
  clean rebuild

- **Risk:** Broken receiving route **Required engineering evidence:** Existing
  consumer schema and complete-family replay, no hidden fallback, explicit error
  disposition, interruption/retry and rollback drill

- **Risk:** Unmaintained port **Required engineering evidence:** Named owner,
  upstream-change review, retained negative cases, update requalification,
  deprecation/API contract and a maintained native fallback

Use a tiered budget: fast deterministic method/contract tests on relevant PRs;
broader fuzz/property/mutation and cross-platform checks on scheduled or manual
eligible runs; full independent native and scale qualification on release
candidates and scientifically relevant changes. Missing free hardware is an
explicit untested support boundary. No paid runner or personal-machine fallback
is implied by a planned matrix entry.

A CPU SIMD, parallel, alternative allocator or future accelerator path is a
separate implementation variant with its own numerical/resource evidence. Do
not enable fast-math, float32, approximate ranks or reordered reductions merely
to improve a benchmark. A changed mask or statistical decision remains a
qualification failure even when mean numeric error is small.

## 8. Remaining libraries: explicit later roadmap

These are candidates for a named future need, not installed dependencies,
verified replacements or additional current implementation commitments. Recheck
current upstream maintenance, API, licensing, capability and exact source at
activation. The [candidate audit][candidate-audit] and [existing port
roadmap][port-roadmap] retain source-specific history.

- **Candidate / method:** BMIQ / wateRmelon **Disposition and activation
  trigger:** Existing SRS-11 plan; implement only for a frozen normalisation
  comparison **Required qualification:** Mixture fitting,
  convergence/initialisation, type-I/II mapping, boundary beta and scientific
  sensitivity; no arbitrary stacking with other normalisations

- **Candidate / method:** minfi functional normalisation **Disposition and
  activation trigger:** Existing SRS-12 plan; selected control-informed
  normalisation consumer **Required qualification:** Control construction, PCs,
  regression/quantile semantics, platform/sex handling and exact sample
  dependence

- **Candidate / method:** sva ComBat **Disposition and activation trigger:**
  Existing SRS-13 plan; estimable, prespecified batch-adjustment use **Required
  qualification:** Confounding rejection, parametric/nonparametric settings,
  singleton/degenerate batches, training-only fit and transport rules

- **Candidate / method:** missMethyl SWAN, RUVm, DiffVar **Disposition and
  activation trigger:** Separate later methods; do not imply package-wide parity
  from enrichment **Required qualification:** Method-specific reference,
  control/rank/variance assumptions and known-truth calibration

- **Candidate / method:** missMethyl `goregion` / `gsaregion` **Disposition and
  activation trigger:** Extend qualified enrichment only when a frozen region
  analysis requires it **Required qualification:** Coordinate/build convention,
  region-to-CpG membership, overlap/duplicate treatment and whole-family
  numerical agreement

- **Candidate / method:** DMRcate / bumphunter **Disposition and activation
  trigger:** Later only if the chosen scientific procedure requires them
  **Required qualification:** Smoothing/clustering/permutation/null model and
  family semantics; an interval merge or Brown combination is not an equivalent
  port

- **Candidate / method:** EpiDISH / cell composition **Disposition and
  activation trigger:** Later, if an admitted tissue/reference panel needs it
  **Required qualification:** Reference matrix provenance, constrained fitting,
  mixtures, unknown cell types, uncertainty and downstream confounding
  sensitivity

- **Candidate / method:** Polars / Arrow / Parquet; optional Zarr **Disposition
  and activation trigger:** Reuse existing Rust engines for a measured
  join/I/O/materialisation bottleneck **Required qualification:**
  Typed/null/axis round trips, projection/chunk semantics, bounded memory,
  copies and complete-family reconstruction; changing a Python wrapper alone may
  not help

- **Candidate / method:** bedrs / existing interval tools **Disposition and
  activation trigger:** Adopt a suitable library for an actual coordinate
  operation **Required qualification:** Half-open/closed conversion,
  strand/build conventions, missing sequence levels, overlap and duplicate
  cases; no wholesale GenomicRanges clone

- **Candidate / method:** hpo / Semsimian / ontolius **Disposition and
  activation trigger:** Reuse for a concrete phenotype/ontology consumer
  **Required qualification:** Source/relations/IC corpus,
  negation/onset/frequency and ambiguity; preserve unsupported semantics; verify
  native versus Python dependency closure

- **Candidate / method:** petgraph / rustworkx-core / existing Leiden
  **Disposition and activation trigger:** Reuse graph algorithms only when a
  defined model needs them **Required qualification:**
  Directed/signed/weighted/multiplex semantics, objective, seeds,
  disconnected/duplicate nodes and perturbation stability

- **Candidate / method:** rsfgsea **Disposition and activation trigger:**
  Existing-engine adoption for genuine preranked enrichment **Required
  qualification:** Frozen universe/ranks/ties/scoring/permutations, tails/FDR
  and leading edges; no substitution for missMethyl or CAMERA

- **Candidate / method:** rsdeseq2 and specialised count models **Disposition
  and activation trigger:** Existing-engine assessment for an admitted RNA-count
  consumer **Required qualification:** Size factors, dispersion/GLM/shrinkage,
  zeros/outliers, design and contrasts; no use as a continuous beta-value
  replacement

- **Candidate / method:** noodles / Rust-Bio / modkit **Disposition and
  activation trigger:** Reuse format/sequence/modified-base tools when the assay
  supplies those inputs **Required qualification:**
  Format/coordinate/modification and chemistry semantics, unsupported tags and
  independent caller comparison; not Illumina array preprocessing

- **Candidate / method:** Sage / mzdata / rustyms **Disposition and activation
  trigger:** Later assessment only if eligible raw proteomics becomes an actual
  workload **Required qualification:** Spectra/modifications/peptides/protein
  inference, target-decoy/FDR and known reference material; no claim these are
  current dependencies

- **Candidate / method:** nuts-rs / nutpie / existing PPL route **Disposition
  and activation trigger:** Prefer an existing engine for a specified T04 model
  **Required qualification:** Independent density and gradient checks,
  Jacobians, simulation-based calibration, diagnostics, posterior agreement
  within Monte Carlo error

- **Candidate / method:** diffsol / rebop / established solver **Disposition and
  activation trigger:** Later, for an identifiable quantitative model **Required
  qualification:** Conservation, positivity, stiffness/events/tolerance
  convergence or stochastic moment/distribution checks; methylation alone does
  not identify kinetics

- **Candidate / method:** num-dual / ad_trait; experimental Enzyme **Disposition
  and activation trigger:** Add only for an actual derivative workload
  **Required qualification:** Analytic/directional checks, transformed
  parameters, operation coverage, compiler/support limits and end-to-end cost

- **Candidate / method:** MOFA2 / mofapy2 **Disposition and activation
  trigger:** Retain specialist route where scientifically selected; no justified
  full Rust port yet **Required qualification:** Same latent model, missingness,
  objective, uncertainty and stability; PCA/NMF is not equivalent

- **Candidate / method:** Burn / Candle / CubeCL / other accelerator stack
  **Disposition and activation trigger:** Deferred until qualified CPU workload
  and measured opportunity exist **Required qualification:** Actual available
  free hardware, precision, transfer/setup/full time, convergence/decisions and
  deterministic fallback; choose one required stack

- **Candidate / method:** Own regional/meta-analysis numerical kernels
  **Disposition and activation trigger:** Profile-driven extension at existing
  owner, not a pre-emptive new library **Required qualification:** Prove
  production hotspot, preserve independent Python/R audit, fixed statistical
  family and known-truth checks

An inactive candidate has a clear activation condition and remains off the
critical path. At activation, choose reuse, a small upstream-compatible change,
a bounded port or continued specialist fallback. Record rejected alternatives
and why the selected option has less maintenance and qualification work.

## 9. Completion and reporting

Report each received increment with exact code, reference, input and output
identities; commands actually executed; stage/case denominators; maximum and
distributional numeric errors; exact decision mismatches; raw resource samples;
actual hardware/thread/precision; independent reviewer findings and retained
failures. Publish only eligible aggregate/synthetic receipts through the
existing approved route. No dataset transfer, package publication, clinical
deployment or new external message follows automatically from this plan.

The migration is mature only for its documented supported method and consumer.
Keep unsupported methods/platforms and any unresolved licence, numerical,
resource, actual-device or scientific conditions visible. Archive completed
bounded implementation; retain the parent method/scientific track while any
of its acceptance criteria remains open.

[performance]: performance-engineering.md
[execution]: ../conductor/tracks/t07-backend-qualification/performance-and-rust-plan.md
[dependencies]: ../conductor/dependencies.json
[sesame]: sesame-rs-roadmap.md
[replacement]: backend-replacement-policy.md
[native-qc]: ../scripts/native_cohort_qc.R
[native-reference]: ../scripts/tests/qualify_reference.R
[qc-comparator]: qualification/t07-methylaid-comparator-2026-12-05.md
[parity-audit]: qualification/t07-sesame-parity-audit-2026-12-15/README.md
[candidate-audit]: rust-candidate-audit.md
[port-roadmap]: rust-port-roadmap.md
[rust-naming]: https://rust-lang.github.io/api-guidelines/naming.html
[features]: https://doc.rust-lang.org/cargo/reference/features.html
[semver]: https://doc.rust-lang.org/cargo/reference/semver.html
[missmethyl-package]: https://bioconductor.org/packages/release/bioc/html/missMethyl.html
[methylaid-package]: https://bioconductor.org/packages/release/bioc/html/MethylAid.html

## 10. Implemented continuation and supported boundaries

The first received implementation and its failures are preserved in the
[T07 archive](../conductor/archive/t07_performance_rust_increment1_20261219/index.md).
The current continuation adds the following actual interfaces. Their complete
hosted qualification, integration and receiving outcomes are recorded in
[PR #427](https://github.com/edithatogo/rare-venomics/pull/427); acceptance applies
only to the explicitly verified scope:

- **`meth-qc`:** Native MethylAid negative-control median/MAD detection,
  Type I/II backgrounds, named loci and samples, existing IDAT/address/control
  adapters and five summary metrics. The reference closure fixes R 4.5.2,
  MethylAid 1.44.0, minfi 1.56.0, matrixStats 1.6.0 and HM450 manifest 0.4.0.
  Qualification compares every technical locus, preserves missing-value
  denominators and requires exact flags. Control channels follow the native
  Type/ExtendedType method; original annotation colours remain provenance.
- **`meth-enrichment`:** Probe/gene mapping, multi-gene and differential
  weights, tricube probability weighting, complete-family BH and native-tail
  receiving. Original missMethyl, limma and BiasedUrn references define the
  complete GO/Reactome families. The exact method, family and raw tails remain
  visible.
- **Diagnostic urn recurrence:** A bounded independent noncentral recurrence
  has analytic, enumeration, monotonicity, malformed-input and resource
  controls. A Rust replacement requires complete native-tail and decision
  parity. Receiving native tails does not qualify the recurrence to replace
  them.
- **`meth-preprocess`:** Previously received SeSAMe D/P/B, mask and beta
  repairs. Complete EPIC and EPICv2 C/R/Rust comparisons remain required after
  integration. Technical parity does not confer scientific admission.

The QC core remains GPL-2.0-or-later. Its optional IDAT feature combines
existing Apache components under the compatible GPL-3.0-or-later election;
the corresponding licence and NOTICE are explicit. The enrichment port is
GPL-2.0-only with exact source provenance. BiasedUrn's GPL-3 numerical source
is neither copied nor linked into it. The global licence audit has exact
named-component exceptions and rejects changed notices or unrelated GPL
packages. Historical publication and earlier audit sources stay immutable.

Rust package names use kebab-case (`meth-qc`, `meth-enrichment`), Rust
imports use snake_case, and public types use UpperCamelCase. The existing
workspace, compiler policy, `Result`-based errors, bounded resources,
documented feature boundaries and `unsafe_code = "forbid"` remain the
conventions. These workspace components are not automatically published to
crates.io or promoted to default analysis engines.

### Required receiving sequence

1. Run the full existing native-hook and Strict candidate gates, including
   the actual five-member workspace and unchanged dependency/coverage rules.
2. Receive full MethylAid loci and independent synthetic decision/NA/zero-MAD
   controls. Retain aggregate counts, maximum errors and all failure classes;
   remove transient technical matrices according to the existing rights policy.
3. Run original reference installation, technical, limma and enrichment
   stages. Export and compare the complete probe/gene/PWF/family exchange.
   Preserve nonzero raw tails; the previously qualified zero-DE boundary
   remains narrowly defined.
4. Qualify both supported compiler versions on both named architectures with
   all/default-disabled feature combinations, documentation and examples.
5. Independently review exact changed source, then verify protected
   integration, receiving-main checks and unchanged source identities.
6. Exercise inherited measurement in rare-venomics and limma-rust; verify
   durable original evidence and scoped preservation reports.
7. Complete the prospectively declared observation window and update/rollback
   exercise. Publish supported-domain release readiness only when its
   evidence is complete.

The later-library roadmap in section 8 remains active. Existing high-quality
format, graph, interval, optimisation and numerical engines are preferred when
their exact semantics fit. No additional whole-library rewrite is activated
without an actual consumer, a measured bottleneck and an independent oracle.
Unsupported array platforms, alternative enrichment methods, full-width
scientific consumers and actual-device qualification remain explicit holds.
