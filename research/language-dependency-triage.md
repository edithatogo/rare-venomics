# Language preference and dependency selection

**Owner preference, 22 November 2026: Rust > Julia > Python > R.** Apply this
order among implementations that meet the actual scientific, reproducibility,
platform and licence requirements. The authorised initial increment includes
context setup and the existing fork baseline, not new statistical implementation
or clinical analysis.

The [dated candidate audit](rust-candidate-audit.md) records primary sources,
observed limitations and the work needed for promising replacements. The active
CpG-model candidate is the owner's **MassDynamics-derived [limma-core
fork](https://github.com/edithatogo/limma-rust)** at audited base
`ba41fb6bbf6e3f2524bd44f5be017c827d5c4aaa`, not the historically reviewed
sinmojito implementation. See [the current source
audit](https://github.com/edithatogo/limma-rust/blob/main/conductor/evidence/source-audit-2026-11-22.md).

Its initial cloud debug replay passed **104 tests** against committed mixed
synthetic/proteomics references
([receipt](https://github.com/edithatogo/limma-rust/blob/main/conductor/evidence/cloud-corpus-replay-2026-11-22.json)).
Fresh independent R generation, methylation consumer acceptance and actual
official local-runner evidence remain pending. Candidates are admitted only for
the named contract that has passed; this initial result is not blanket
scientific qualification.

[T07](../conductor/tracks/t07-backend-qualification/spec.md) qualifies the
selected method **before the consuming analysis**, including a selected
reference method. Optional ports remain independent branches. The
[Rust additions roadmap](rust-port-roadmap.md) prioritises validation and small
extensions rather than a new ecosystem.

## How the hierarchy changes decisions

1. **A new stage:** choose an existing suitable Rust implementation first. A
   Rust choice does not require a speed claim or a pre-existing bottleneck.
   Reuse a CLI or narrow library; do not create an engine to satisfy a language
   preference.
2. **An existing qualified stage:** compare its replacement on identical inputs
   and scientific contracts. Correctness is mandatory; portability, simpler
   deployment, maintainability or reduced runtime/memory can justify the move.
   With otherwise suitable choices and comparable cost, prefer Rust. Do not
   require a performance win as the only legitimate reason, and do not accept a
   material regression without a reason.
3. **A missing Rust capability:** first consider a small upstream contribution
   or existing supported interface. If that becomes a new statistical-method
   development programme, use the next suitable language. New scientific-method
   implementation remains outside the initial increment.
4. **The reference is separate from routine execution:** R/Bioconductor can
   remain an isolated scientific oracle after a Rust stage is selected.
   Retaining an oracle does not make R the preferred production language.
   Replace and remove obsolete routine dependencies only after consumer
   acceptance.
5. **Record interface and engine separately:** Python Polars uses a Rust engine;
   BridgeStan uses Stan/C++; SeSAMe2 is C. A wrapper does not change the
   numerical implementation's language. Established C/C++/Fortran engines and a
   justified specialist language are permitted exceptions when they reduce work
   or provide needed science.

## Proposed choices, conditional on a real consumer

1. Stage: Typed tables and joins

   Preferred candidate / route: Rust Polars with Arrow/Parquet

   Fallback and unresolved work: DataFusion CLI for a SQL-only consumer; retain
   a simple existing DuckDB query when replacement adds needless work. Choose
   one engine for a stage

2. Stage: HPO similarity and disease associations

   Preferred candidate / route: Rust `hpo`; Semsimian only for a needed richer
   score

   Fallback and unresolved work: Preserve source annotations. Semsimian supports
   weighted/negated terms, but its current nonoptional PyO3 needs native-build
   qualification

3. Stage: General ontology graph loading

   Preferred candidate / route: Rust `ontolius` if needed

   Fallback and unresolved work: Qualify the exact MONDO release; its documented
   tested list does not establish MONDO support. Do not add alongside `hpo`
   without a separate need

4. Stage: Genomic interval operations

   Preferred candidate / route: Rust `bedrs` or existing `gia` CLI

   Fallback and unresolved work: Coordinate/build/strand tests; `grangers` only
   if broader annotation functions repay extra dependency and conversion cost

5. Stage: Differential CpG models

   Preferred candidate / route: **First numerical candidate: owner's
   MassDynamics-derived `limma-core`**

   Fallback and unresolved work: Initial 104-test replay passed; fresh R,
   consumer and local-runner gates remain. Pinned R limma is oracle/fallback; no
   raw processing, DMR or missMethyl substitution is implied

6. Stage: Raw Illumina arrays

   Preferred candidate / route: No qualified complete Rust pipeline found in
   this review

   Fallback and unresolved work: R minfi/SeSAMe reference; **SeSAMe2 C CLI** is
   a targeted exception candidate with numerical and licence gates

7. Stage: Array DMR inference and probe-aware pathway testing

   Preferred candidate / route: Keep exact validated method until a suitable
   replacement is qualified

   Fallback and unresolved work: No verified complete Rust equivalent to the
   chosen DMR workflow or missMethyl found; a t-test, interval merge or generic
   enrichment is insufficient

8. Stage: Bulk RNA counts, later T05

   Preferred candidate / route: Assess Rust `rsdeseq2` for a DESeq2 estimand;
   use a separately qualified route if the selected method is limma-voom

   Fallback and unresolved work: The owner's fork has not established voom or
   general weighted-fitting support. DESeq2 and voom are distinct methods;
   retain their canonical references

9. Stage: Networks

   Preferred candidate / route: `petgraph`; add `rustworkx-core` only for a
   missing algorithm

   Fallback and unresolved work: `leiden-rs` for a qualified community
   objective; `graphrs` is an alternative integrated stack, not an extra
   mandatory graph representation

10. Stage: Hierarchical inference

    Preferred candidate / route: Assess `nuts-rs` with an existing
    density/gradient route

    Fallback and unresolved work: Julia Turing is the practical fallback when
    Rust would require substantial model infrastructure. BridgeStan is a
    C++-backed option; no new sampler

11. Stage: Deterministic kinetics

    Preferred candidate / route: Assess Rust `diffsol` for an identified ODE/DAE

    Fallback and unresolved work: Julia Catalyst/SciML for reaction
    construction, inference and unsupported semantics. A solver does not
    discover kinetics from methylation

12. Stage: Stochastic models

    Preferred candidate / route: `rebop` for well-mixed reaction jumps;
    `differential-equations` for a specified SDE

    Fallback and unresolved work: Match the mathematical process and validate
    distributions/convergence against Julia/analytic references

13. Stage: GPU/tensors

    Preferred candidate / route: Existing Burn operators first; CubeCL only for
    a missing kernel

    Fallback and unresolved work: CPU float64 reference. Candle is an
    alternative if it fits an existing model better. No GPU work solely because
    hardware is available

14. Stage: Specialist multi-omics

    Preferred candidate / route: Prefer a qualified Rust/Julia method if it
    implements the required model

    Fallback and unresolved work: Python `mofapy2` is a legitimate direct
    interface to MOFA's Python core when that model is needed; generic Rust
    PCA/NMF is not a MOFA replacement

15. Stage: Ranked gene expression GSEA

    Preferred candidate / route: Native `rsfgsea` CPU classic mode, if required

    Fallback and unresolved work: Qualify against fgsea; decor is a different
    scoring/null choice. Neither replaces array probe-bias correction

Primary sources and version-specific limitations are in the
[audit](rust-candidate-audit.md). Arrow IPC/Parquet [file
contracts](interoperability.md) and [backend
qualification](backend-replacement-policy.md) remain the integration mechanism.
Do not add all candidates or a universal plugin framework.

Read the [focused methylation audit](methylation-backend-audit.md) before
accepting the actual fork or SeSAMe2: interface correctness and production
exports matter as much as kernels. The current fork has neither faer nor statrs;
the earlier existing-dependency recommendations apply only to the historical
sinmojito implementation. A new numerical dependency needs a concrete benefit,
all-caller/reference checks, MSRV/features/build-cost review and rollback.
Preserve R LINPACK rank/pivot semantics and specialised stable tails until an
equivalent is demonstrated.

**No mandatory Python runtime:** retain an isolated optional route for mofapy2,
a genuinely needed PyMC/nutpie model, or methylprep/methylcheck capabilities.
Methylprep already provides Parquet output; don't recreate its exporter.
Existing native CLIs take precedence when scientifically equivalent. R remains
an isolated oracle and narrow fallback for missing validated domain methods, not
an all-purpose orchestrator. Data/Python policy tooling from other repositories
is not a reason to embed those runtimes into the atlas core.

## Review and upstream work

At N0/N1 and N2/N3, record retain / replace / remove / defer against the current
method, source revision, required capability and total cost. Distinguish
**integration/validation**, **a bounded missing feature**, and **a new method or
major rewrite**. Prefer submitting a reproducible fixture or narrow fix upstream
when later authorised; do not silently maintain a fork. Document provenance and
licence obligations before copying or translating source.

The
[central scientific-native
standard](https://github.com/edithatogo/repository-standards/blob/main/docs/scientific-native.md)
already requires exact-source, security, numerical, consumer and resource
evidence. Its
[FAIR
guidance](https://github.com/edithatogo/repository-standards/blob/main/docs/fair-research-software-standard.md)
already supports Ponytail reuse. No estate-wide plugin installation, template
replacement or compulsory language migration is warranted. Research-specific
candidate decisions belong here; reusable evidence may later justify an opt-in
central proposal.

## 9 December 2026 — optional accelerator capability and execution decisions

Source capability is not an installed dependency, observed device, numerical
acceptance, or scientific admission. Preserve the existing CPU reference, Rust >
Julia > Python > R preference among suitable methods, source rights and the
selected scientific contract. The
[observed CPU baseline](qualification/accelerator-cpu-baseline-2026-12-09.json)
profiles actual hosted steps and records missing memory/kernel measurements as
null. The [optional execution profiles](experiments/execution-profiles.json) are
declarative candidates only, not scheduler or activation configuration. Central
[Colab
preflight](https://github.com/edithatogo/repository-standards/blob/main/docs/optional-colab-qualification.md)
and the existing #160 adoption remain authoritative for the operational route.

1. Existing dependency or reviewed candidate: Actual catalogue / HF publisher

   Accelerator classification: CPU / network / storage; no useful tensor
   acceleration

   Decision and consuming condition: Retain exact dependencies and integrity;
   reduce redundant requests in existing T09 owner lane.

2. Existing dependency or reviewed candidate: limma-core at
   `1526c2722b4fa43adb7d263f9b56a3b65a01c2b1`

   Accelerator classification: CPU only in pinned core; optional batched FP64
   extension candidate

   Decision and consuming condition: T07: profile fit, parsing, R oracle,
   moderation/BH separately; group identical design/missingness factorizations
   first. Consider
   [cuSOLVERDx](https://docs.nvidia.com/cuda/cusolverdx/0.5.0/index.html) or
   another qualified batched QR/BLAS kernel only if an actual bottleneck;
   preserve rank, named output, near-zero, nonfinite and full-family contracts.
   No TPU precision substitution.

3. Existing dependency or reviewed candidate: SeSAMe2 / Pylluminator / Mepylome
   / methylprep family

   Accelerator classification: CPU-first; targeted vector/tensor extension only
   a candidate

   Decision and consuming condition: Profile per-sample decode, masks, detection
   and correction separately. Prefer independent sample concurrency or high RAM
   if measured. Never infer pOOBAH, NOOB, QCDPB or masking equivalence from GPU
   arithmetic.

4. Existing dependency or reviewed candidate: Bismark / external aligner /
   Modkit / RADMeth

   Accelerator classification: CPU-first at reviewed routes; no accepted GPU/TPU
   backend

   Decision and consuming condition: Use existing processed coverage when
   adequate. Only evaluate a supported aligner/kernel after actual throughput
   evidence and matching scientific semantics; no speculative port.

5. Existing dependency or reviewed candidate: MethylAid / missMethyl / named R
   reference

   Accelerator classification: CPU reference/fallback

   Decision and consuming condition: Retain exact independently qualified sample
   QC and probe-bias-aware inference. Generic enrichment or a GPU runtime is not
   a substitute.

6. Existing dependency or reviewed candidate: Polars GPU / cuDF

   Accelerator classification: Documented Python Lazy CUDA route, not Rust
   catalogue acceleration

   Decision and consuming condition: Conditional large Silver table query; exact
   null/order/type semantics, detect CPU fallback. No mandatory dataframe
   dependency. [Source](https://docs.pola.rs/user-guide/gpu-support/).

7. Existing dependency or reviewed candidate: rsfgsea at
   `c422ddb205585bd88c23c5ee82644c5572aac2d4`

   Accelerator classification: Experimental hybrid WebGPU simple screening; CPU
   multilevel refinement

   Decision and consuming condition: T05 genuine preranked classic GSEA only;
   CPU first, qualify GPU separately with same ranks, family and RNG. Not
   missMethyl, decor or a new null.
   [Source](https://github.com/deminden/rsfgsea/tree/c422ddb205585bd88c23c5ee82644c5572aac2d4).

8. Existing dependency or reviewed candidate: MOFA / mofapy2

   Accelerator classification: Documented CuPy CUDA mode

   Decision and consuming condition: T05 optional same-model comparison if
   admitted multiple views and actual resource need; compare held-out
   predictions, factor/subspace agreement and uncertainty, not raw factor sign.
   [Source](https://biofam.github.io/MOFA2/gpu_training.html).

9. Existing dependency or reviewed candidate: scvi-tools

   Accelerator classification: CUDA and documented TPU/XLA installation options;
   selected model support unqualified

   Decision and consuming condition: Eligible donor-aware single-cell consumer
   only; exact checkpoint and split, CPU/GPU baseline, explicit TPU device
   proof. [Source](https://docs.scvi-tools.org/en/stable/installation.html).

10. Existing dependency or reviewed candidate: Burn / CubeCL; Candle

    Accelerator classification: Existing GPU-capable Rust tensor alternatives;
    native TPU support not established

    Decision and consuming condition: Reuse supported operators for an actual
    model. Select one; no compulsory tensor layer, custom kernel or speculative
    port. [Burn](https://burn.dev/docs/burn/);
    [Candle](https://github.com/huggingface/candle).

11. Existing dependency or reviewed candidate: nuts-rs / Turing; optional
    NumPyro/JAX

    Accelerator classification: CPU reference; JAX documented CUDA/TPU route

    Decision and consuming condition: T04 same-model candidate only, exact
    density/gradient, priors, calibration and ESS/MCSE. No sampler rewrite.
    [Source](https://docs.jax.dev/en/latest/installation.html).

12. Existing dependency or reviewed candidate: Reactant / Lux

    Accelerator classification: Documented MLIR/XLA CPU/GPU/TPU and Enzyme AD;
    no runtime acceptance here

    Decision and consuming condition: T04 analytic normal-normal density is
    first concrete CPU compiler consumer; Lux only for independently justified
    predictor arm, not a requirement for the scalar model.
    [Source](https://enzymead.github.io/Reactant.jl/stable/).

13. Existing dependency or reviewed candidate: DiffEqGPU

    Accelerator classification: Documented GPU ensemble route; TPU not
    established

    Decision and consuming condition: Conditional T06 permitted human
    host-response mathematical model only when identifiable and separately
    admitted; use same equations, precision, event/convergence/uncertainty
    contract. No toxin optimisation or experimental perturbation.
    [Source](https://docs.sciml.ai/DiffEqGPU/stable/).

14. Existing dependency or reviewed candidate: MethylGPT, CpGPT, scVI, Borzoi
    and eligible MedGemma comparators

    Accelerator classification: Existing model GPU candidates; actual TPU
    support model/runtime-specific

    Decision and consuming condition: Retain exact checkpoint, provenance,
    overlap, splits, output rights and data eligibility; CPU baseline where
    practical, CUDA then TPU only when supported. No training/clinical claims or
    arbitrary new models.

15. Existing dependency or reviewed candidate: Released local AlphaGenome
    research implementation

    Accelerator classification: Documented JAX accelerator candidate, not proof
    of local AG2 availability

    Decision and consuming condition: Existing benign human rare-disease
    regulatory comparator only, separate source/output terms and actual device.
    [Source](https://github.com/google-deepmind/alphagenome_research).

No new dependency selected or installed. Profile real consumer first, prefer CPU
reuse or high-RAM only when justified, qualify optional alternatives in isolated
locked environments. Preserve numerical failures and all applicable source,
ethics, independent-reference, N1 and receiving gates. Record hardware/precision
as an experiment factor only when an actual scientifically unchanged comparison
is ready. Do not add an accelerator dependency to the mandatory publisher,
catalogue or Strict CI environment.

## 9 December — SeSAMe.rs shared numerical backbone

Owner selects faer CPU mathematical views and meth-* crate boundaries. See
[workspace design](contracts/sesame-rs-workspace.md) and [five-stage
architecture](methylation-system-architecture.md). This replaces earlier
illustrative array-view choices, not limma's pinned LINPACK/rank semantics.
Arrow/Parquet at I/O boundary; optional Zarr when demonstrated. Pure-Rust CPU
closure requires resolved build/link/feature review, not default-features=false
alone. Isolate optional meth-bayes, meth-ml CUDA/Python/PJRT, lightweight C ABI
and separately licensed direct limma link; default CLI excludes those optional
routes. CPU-only array preprocessing supersedes earlier raw-stage accelerator
proposals; a separately needed long-read basecaller is an external specialist
runtime. Profile before numerical/kernel changes. Version lines in proposed
manifests are not locked/qualified dependencies.
