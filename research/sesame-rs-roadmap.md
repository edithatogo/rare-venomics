# SeSAMe.rs — incremental CPU preprocessing and optional downstream acceleration

**Owner direction, 9 December 2026; design and comparator roadmap, not
implementation acceptance.** Use the project name **SeSAMe.rs**; Cargo package
names use the conventional lower-case kebab-case spelling. This direction
supersedes the earlier raw-stage GPU/TPU suggestions in [Rust port
roadmap](rust-port-roadmap.md). Keep QCDPB, IDAT decoding, annotation/mask
selection, sample QC and preprocessing export on multicore CPU with measured
SIMD/algorithmic improvements. Accelerator candidates belong only to eligible,
compute-bound downstream EWAS, uncertainty-model inference or ML evaluation. No
accelerator prerequisite for the existing Kabuki scientific critical path. No
new repository, crate, dependency, licence, paid compute, live Colab session,
method or scientific admission is declared here. Receive through T07 and
existing source/method/publication owners; do not create a second readiness
graph.

## Scientific invariant: never replace the observation silently

The primary analysis is the versioned observed-only preprocessing chain with
explicit masks, not an imputed or latent estimate. Preserve exact original IDAT
bytes in eligible Bronze, channel/address/bead/SD/intensity and control
observations, full source probe IDs (including replicate suffixes),
manifest/annotation and genomic assembly/strand/coordinate/chemistry identity,
biological-unit/assay distinction and original probe design. Corrected signals,
beta, log2 methylation odds (M-value), per-stage missingness and reason bits,
detection probability, and sample-level fallback/status must be separate from
raw observations. Keep uncorrected and corrected methylated/unmethylated
intensities available for audit; distinguish intensity M from statistical
M-value. Record lineage for every transformation and preserve original ordered
universe, even when a derived view excludes a row.

Separately encode: measured, measured-but-QC-held, signal missing, probe absent
from platform, mapping ambiguous, suspected structural loss, failed measurement,
derived normalization, latent posterior and imputed prediction. Do not collapse
these into zero or a single undifferentiated NA. Flags may coexist. Low total
signal alone does not diagnose a deletion or rare epivariant; require
independent genomic, technical or repeat evidence for a biological
interpretation. Retain control/QC evidence and prior exclusion decisions. Treat
suspected single-locus anomalies, extreme effects and structural losses as
protected observations/holds before ML. No outcome-dependent mask changes, no
forced filling of structurally absent loci, no overwriting observed cells, no
replacement of original measurements by normalized or latent values. Imputation
is a labelled, opt-in sensitivity arm, never a prerequisite for primary
analysis. Document uncertain biology rather than promising perfect anomaly
detection.

## Phase 1 — Core parity, I/O and incremental migration

### P1A. Source, ABI and comparative test harness first

Pin the existing C SeSAMe2 source f6713747181764e0b7a97b64c3c0d52ab9d82703 and
YAME gitlink e1e7b38e9f3b67981a78b1116e7312864677d69d; preserve actual
historical R sesame 1.28.1/sesameData 1.28.0 mask lineage and prior runs. The [C
public
header](https://github.com/zhou-lab/sesame/blob/f6713747181764e0b7a97b64c3c0d52ab9d82703/include/sesame.h)
exposes discrete preprocessing calls and a pipeline dispatcher. Start by using C
and R as direct independent-process references, then a small optional
C-compatible Rust static-library ABI where ownership/licence permit. Replace one
stage at a time in a reviewed C test/fork adapter. Do not change the upstream
default or replace all methods in one PR. Keep exact reference C and R
executables and separately selectable modes for all experiments. A Rust caller
can also call the existing C ABI through a restricted sys boundary; neither
direction establishes a native implementation or removes the original licence.

ABI: explicit version, fixed-width types for public status/lengths where
appropriate, stable documented C representations, borrowed read-only contiguous
buffers and caller-owned results or opaque handles with matching allocator/free,
validated dimensions/overflow/null/alignment/non-overlap, exact ordered
IDs/annotation outside unsafe kernels. Do not expose Vec, Rust enum/string
layout or unwinding across C. Fail closed, preserve status/missingness, stage
outputs before committing them on success, explicit backend and unsupported
status rather than silent fallback. Audit only the minimal unsafe boundary; test
malformed/truncated data, length mismatches, aliasing, ownership and error
cases, repeated/threaded calls, and sanitizer/FFI layout checks. A stable
replacement symbol is introduced only when the first actual kernel needs it.

Licensing: [C
licence](https://github.com/zhou-lab/sesame/blob/f6713747181764e0b7a97b64c3c0d52ab9d82703/LICENSE)
and YAME include academic/nonprofit research terms and commercial transfer
inquiry; do not assume unrestricted BSD or that a wrapper/translation changes
permission. [Bioconductor sesame package
metadata](https://bioconductor.org/packages/release/bioc/html/sesame.html)
declares MIT + file LICENSE, while the inspected C README describes the R
distribution differently. Verify exact R source/release and dependency rights,
including preprocessCore, parser provenance and annotation/manufacturer terms,
before copying/translation, selecting an independent implementation licence or
public distribution. Use independently specified published methods and eligible
fixtures; no copied C/R source in this plan. Verify naming/attribution and
licensing for the eventual public SeSAMe.rs workspace and its interoperability
with the GPL-3.0-or-later limma fork. No assumption that linking is permissible.

The [finite comparator
plan](qualification/sesame-rs-comparators-2026-12-09.json) is planning data, not
an executable or completed test. Each batch builds a C and R reference adapter
on the exact same eligible source bytes, axes, preprocessing state, options and
masks. Reuse C tests/pipeline_dump.c, run_golden.sh, compare_qcdpb.R and
existing Atlas native receivers; use R readIDATpair, prepSesame and getBetas
with frozen versioned arguments. Explicitly compare raw, Q, QC, QCD, QCDP and
QCDPB states, and each isolated step from a shared predecessor state, then
compare entire chained outputs and actual storage/export readback. Here QC in a
prefix means sequential Q then C, not sample QC summary. Record detection values
at the P step (before B); an alternate pneg export is not a different masking
method. Direct comparator rows must identify per-engine capability, source
revision, reference input/manifest hashes, actual full output and
failure/unsupported status. Do not treat an unsupported feature as pass.
Preserve both the C-versus-R native annotation comparison and a
matched-manifest/mask/parameter comparison; independently adjudicate
discrepancies (including deliberate documented divergence and precision). Never
choose one engine as truth merely because Rust agrees. Maintain old thresholds
and failed records; an alternative numerical policy is a prospectively versioned
contract, not a hidden tolerance. Use corrected R control semantics as a
separately pinned version/diagnostic; no backdated acceptance. Current T07
matched-mask result shows 34 validity and 22 detection differences resolve on
one unrelated technical fixture, while continuous values still differ; the new
core is not allowed to conceal that.

### P1B. Stage-wise CPU implementation and replacement order

1. Batch: SRS-01

   Scope: Exact IDAT parse and red/green channel pairing; malformed/gzip
   fixtures, safe offsets and fields; assess existing Cyanea/idat-rs before
   writing another reader

   Direct C reference: sesame_idat_read and golden parser

   Direct R reference: readIDATpair and independent decoded field reader

2. Batch: SRS-02

   Scope: Manifest/index/mask/control/replicate identity, signal arrays, raw
   betas; retain original full probe universe

   Direct C reference: sesame_sigdf_from_idats, sesame_get_betas, mask functions

   Direct R reference: raw SigDF/getBetas with exact annotation

3. Batch: SRS-03

   Scope: Q then C, exact flags and colour changes, missing channel and ties

   Direct C reference: sesame_prep_quality_mask, sesame_prep_infer_channel

   Direct R reference: qualityMask, inferInfiniumIChannel

4. Batch: SRS-04

   Scope: D, nonlinear quantile mapping and interpolation; tails, ties, failed
   channel/dye status

   Direct C reference: sesame_prep_dye_bias_nl

   Direct R reference: dyeBiasNL

5. Batch: SRS-05

   Scope: P, independent right-inclusive ECDF counts, background pool, prior
   fallback, pOOBAH mask decisions

   Direct C reference: sesame_poobah_pvals, sesame_prep_poobah

   Direct R reference: pOOBAH with version-specific detection output and mask

6. Batch: SRS-06

   Scope: B, Huber/normexp, robust tail arithmetic, small pools and zero-MAD
   fallback, offset; beta/M conversion

   Direct C reference: sesame_prep_noob, sesame_get_betas and signal outputs

   Direct R reference: noob/getBetas and agreed scale transformation

7. Batch: SRS-07

   Scope: Full fixed QCDPB, sample QC, raw/corrected intensity, mask/status,
   detection and named export; ABI replacements one stage at a time

   Direct C reference: sesame_pipeline, sesame_qc_calc and actual CLI
   .cg/.idx/QC readback

   Direct R reference: prepSesame/openSesame/getBetas and sesameQC

8. Batch: SRS-08

   Scope: EPIC/EPICv2 separately after HM450, actual replicates/manifest
   lineage; compatible export and fixed limma end-to-end replay

   Direct C reference: platform-specific C driver

   Direct R reference: platform-specific R recipe

No raw GPU/TPU. Start scalar safe FP64; compare bounded Rayon sample workers
against C --threads and R BiocParallel with the same actual thread allocation.
Use struct-of-arrays, bounded reusable scratch and vectorised contiguous
independent operations, runtime-gated SIMD or compiler autovectorisation; no
unsafe SIMD/fast-math/FMA reassociation by default. Profile sorting,
quantile/ECDF, robust fitting, correction, read/decompression and write
separately. The previous [integer ECDF
experiment](qualification/sesame-accelerator-feasibility-2026-12-09/receipt.json)
is useful synthetic algorithm evidence, not a measurement of corrected
floating-point pOOBAH or C/Rust throughput. Its exact threshold-boundary results
remain historical; fixed integer histograms must not quantize corrected
real-valued inputs. Preserve raw threshold semantics, mask and error behaviour.
Use checked bounded memory and deterministic output ordering across thread
counts; no sorting/branching offload.

### P1C. I/O, shared memory and file compatibility

Choose one native numeric representation: versioned named matrix view, FP64
column-major buffers (features x samples, columns contiguous), explicit
dimensions/strides, ordered immutable feature and sample dictionaries,
missingness/status sidecar and lifetime. Match the existing limma-core
NamedMatrix borrowed slice contract, not a new dataframe requirement in the
numerical core. Expose aligned borrowed slices or shared Arrow buffers when
layout permits; use an adapter to gather/transpose chunked or differently
laid-out columns explicitly and measure copy bytes. Arrow validity bitmap and
floating NaN semantics are distinct; map to the chosen consumer without losing
reason bits. Use typed views and shared buffer ownership rather than forcing
faer, ndarray and Arrow all into each crate. Matrix kernels can borrow the same
buffers through a chosen adapter; the statistical core stays independent of
storage. Do not assume separate Arrow column chunks form one contiguous slice.

Use Arrow IPC for portable typed interchange and in-process buffer sharing;
Parquet for compressed immutable cohort/source/assay tables, projected reads and
batched scan; optional Zarr via zarrs only if a real dense random/chunked-access
workload warrants it. See [Arrow
ScalarBuffer](https://arrow.apache.org/rust/arrow/buffer/struct.ScalarBuffer.html),
[Parquet Rust](https://arrow.apache.org/rust/parquet/index.html),
[zarrs](https://docs.rs/zarrs/latest/zarrs/). Parquet/Zarr codecs require decode
and may require allocation; zero-copy is a property of compatible in-memory
views, not a promise of zero disk IO, decompression, transposition or
host/device transfers. Keep IDAT originals, avoid redundant full dense temporary
matrices; preserve versioned axis and per-block manifests/hash,
sample-independent preprocessing batches and bounded streaming. Benchmark
per-sample, per-feature and blocked access; determine chunk geometry from actual
consumers. Global empirical Bayes, FDR and cohort normalization require complete
intended family/statistics; never treat storage partition as independent
analysis. Retain C/YAME .cg/.idx import/export with positional order, original
float32/rounded export semantics and explicit high-precision candidate. Compare
internal FP64 and actual production readback separately.

## Phase 2 — Modular normalization, harmonization and limma integration

Optional method stages are explicit versioned analysis alternatives with own
inputs/domain/reference and frozen order; never automatically stack BMIQ,
funnorm, ComBat and QCDPB. Keep original observed-only baseline. Separate
single-array correction, cohort-learned transformation, deterministic probe
mapping, downstream design adjustment and statistical inference. Reuse existing
reference implementations until direct method comparators pass.

1. Batch: SRS-09

   Method and purpose: Typed observed M-value, complete
   sample/feature/design/contrast exchange and unweighted named limma v1
   integration

   Direct comparator(s) and rare-signal gates: Fixed identical inputs to R limma
   and pinned limma-core; compare estimates, ordinary/moderated SE,
   rank/pivot/df, posterior variance, t/p/CI, full-family BH/nonfinite
   dispositions. Keep reference gate and existing near-zero failure.

2. Batch: SRS-10

   Method and purpose: mLiftOver-style mapping, replicate collapsing and common
   measured loci

   Direct comparator(s) and rare-signal gates: C mLiftOver and R
   mLiftOver/betasCollapseToPfx, same source/target/version/options. Preserve
   original full probe and many-to-one mapping, distinguish first-source from
   mean/other collapse, report losses/conflicts/duplicates/unmeasured targets;
   compare same rule only. No synthetic target observations.

3. Batch: SRS-11

   Method and purpose: BMIQ type-II distribution adjustment

   Direct comparator(s) and rare-signal gates: R wateRmelon::BMIQ on identical
   inputs, pinned fit/seed/state and options; no C equivalence unless supported.
   Assess fit convergence, ties, extreme/single-locus effect preservation and
   original/derived separately.

4. Batch: SRS-12

   Method and purpose: Functional normalization (funnorm)

   Direct comparator(s) and rare-signal gates: R minfi::preprocessFunnorm, raw
   channels/control probes and its own background/dye options; separate
   alternative pipeline, not silently after QCDPB. Preserve control covariate
   fit, grouping/sex policy, held-out application/limits.

5. Batch: SRS-13

   Method and purpose: ComBat batch harmonization

   Direct comparator(s) and rare-signal gates: R sva::ComBat with same
   covariates, batch, priors/variant and missingness policy; include
   design-based adjustment as simpler comparison. Reject non-identifiable
   disease/batch confounding; train-only parameters or explicit transductive
   experiment, no holdout leakage. Confirm retention of known rare
   effects/biological variance.

C SeSAMe2 already has mLiftOver and collapse functionality; other optional
methods may only have an R comparator. Record not-supported rather than pretend
the predecessors implement all extensions. [C
documentation](https://zhou-lab.github.io/sesame/), [BMIQ
original](https://doi.org/10.1093/bioinformatics/bts680), [minfi
vignette](https://bioconductor.org/packages/release/bioc/vignettes/minfi/inst/doc/minfi.html),
[sva](https://bioconductor.org/packages/release/bioc/html/sva.html). For
cross-platform analysis prefer independent within-study effects on common
measured loci, then meta-analysis/transportability, over imputation or
normalization that invents shared observations. Match biological units and
account for paired/shared controls. If batch is inseparable from biology, no
algorithm identifies the difference by itself. Freeze transforms, fit
populations, feature universe and analysis splits before evaluation.

### limma-rust: optional CPU and later downstream accelerator improvement

Source inspection at limma-core 1526c2722b4fa43adb7d263f9b56a3b65a01c2b1: fit.rs
lm_series uses a shared QR for the all-finite matrix. Otherwise the current
branch refits each feature on its finite observations; even a single missing
observation selects that branch. First qualify phase timings (decode, parse,
gather, row means, QR, application, residuals, contrasts, moderation, BH,
export); profile and consider exact grouping by observed sample mask, bounded
factorization/covariance reuse with original LINPACK limited pivot/rank
behaviour, column-major blocked multiple RHS operations and CPU parallelism. For
many distinct masks bound cache or use ordinary path. Per-observation weights
can change the effective design and cannot share a factorization solely by
missingness. Preserve ordering, near-zero/nonestimable semantics and v1
reference; existing LM02 near-zero qualification owner (#9 in limma-rust)
retains that work. If performance then warrants it, consider optional FP64 CUDA
batched Q application/triangular solves/matmul on eligible large EWAS with
CPU-derived rank/pivots and independently qualified residuals/covariance. No
generic QR/pseudoinverse replacement, normal-equation shortcut or
reduced-precision inference on faith. Global empirical Bayes and BH remain once
per complete contrast; transfer/compile and full-run cost count. Keep existing
default pure Rust CPU crate and own producer/receiver qualification. TPU
feasibility only for downstream operations with explicit precision, actual
device support and separate acceptance; may use a narrow XLA execution adapter.
If not equivalent or worthwhile, retain CPU.

## Phase 3 — Bayesian uncertainty and optional GPU/ML

### SRS-14: uncertainty model as research, not a drop-in pOOBAH replacement

Use the same immutable raw/control observations and deterministic QCDPB
comparator. Design a measurement model for corrected or raw
methylated/unmethylated fluorescence as appropriate, with dye gains, background,
total target intensity, probe/design efficiency, measurement variance and a
bounded latent methylation fraction. One illustrative mean structure (not fixed
likelihood): expected channel signal = background + dye gain x probe efficiency
x total target intensity x methylated or unmethylated fraction, with explicit
Infinium-I/II mapping and independent control calibration. Treat censoring/low
intensity and missingness separately; total signal, copy number, efficiency and
methylation can be nonidentifiable. Do not convert inferred structural loss into
a reliable methylation estimate. Select likelihood, priors and variance
components prospectively with identifiable controls/replicate/titration
evidence. Preserve rare locus deviations using robust/heavy-tailed or explicitly
validated rare-effect alternatives; avoid priors that force a population-average
effect. Include exact simple analytic reference, prior sensitivity, known
synthetic truth and calibrated independent posterior reference (e.g., suitable
MCMC); assess VI convergence and dispersion, simulation-based calibration,
interval coverage and rare-effect shrinkage, not just ELBO or correlation.

Output a separate derived view of latent beta/log2 odds, intervals, uncertainty
definition, technical and biological components where identified,
source/status/protection flags and model version. No overwriting or automatic
unmasking. pOOBAH p-values are detection statistics, not precision weights.
Posterior variance alone is not automatically a valid WLS precision; prior
shrinkage, measurement-error selection, shared uncertainty and biological
residual variance matter. Estimate/calibrate relative precision on the analysis
M-value scale with independent replicates/simulation and an explicit variance
model, e.g. total variance components where justified. Compare inverse-variance
weighting, multiple-imputation propagation or an integrated measurement-error
likelihood as distinct research arms; use no uncertainty weighting when
unsupported. Define zero/nonfinite/unsupported weights and nonestimability,
avoid double-counting variance in eBayes, preserve missingness/selection and
assess type-I/FDR/power, interval coverage and rare-effect retention.

### SRS-15: weighted limma extension in its existing owner

Current named-v1 is unweighted; keep it unchanged. A separate versioned optional
contract in limma LM02/LM05 may add observation-level weights, explicit
axis/shape alignment, finite/nonnegative policy, zero-weight/exclusion and
positive residual-df/rank semantics; weighted QR, correct
residual/ordinary/moderated SE, covariance/contrast and eBayes/BH; independent
[R lmFit(weights=...)](https://rdrr.io/bioc/limma/man/lmFit.html) direct
same-model references, analytic and adverse fixtures. No silent downgrade to
unweighted. First synthetic known weights versus R, then validated
measurement-derived precision versus unweighted observed-only reference.
Weighted inference and posterior-based precision are separate gates; do not move
weights across the ABI without their exact scale and provenance. No primary
cohort use until validated and N1 frozen.

### SRS-16: selective acceleration and model guardrails

Use only for expensive downstream EWAS, VI or separately eligible model
inference. Preserve CPU references. Optional Rust CUDA/CubeCL/cudarc where
supported FP64 or model-specific precision; do not require tensor framework for
CPU core. Direct Rust XLA leads from source docs: [xla 0.4.4
PjRtClient](https://docs.rs/xla/0.4.4/xla/struct.PjRtClient.html) exposes
explicit CPU/GPU/TPU constructors and [ryft-pjrt
0.0.2](https://docs.rs/crate/ryft-pjrt/0.0.2) wraps the PJRT C ABI with TPU
feature. These are general runtime bindings, not bioinformatics-specific
validated methods. Current search did not identify a ready XLA/TPU-native Rust
methylation/EWAS implementation; absence not exhaustive. Cyanea/Rust-Bio remain
CPU-first reuse leads. Evaluate one maintained PJRT/StableHLO route first with
CPU compilation and explicit device selection, pinned plugin/build/driver, dtype
and ops, transfer/compilation costs, exact CPU comparison and no auto()
fallback. Reactant/Lux or JAX remain optional existing-language adapters for
concrete same-model needs; no Rust XLA compiler implementation. TPU
bfloat16/FP32 or mixed precision is not presumptively equivalent to FP64
tail/rank tests. No raw QCDPB offload.

MethylGPT/CpGPT and other existing eligible foundation-model portfolio arms:
retain original observations and immutable masks; protect prespecified
rare-locus/structural-loss flags, evaluate anomalies before imputation, abstain
on structural/unmeasured/conflicted loci or unknown domain. Never overwrite
observed input; separate imputed estimates and uncertainty,
model/weights/checkpoint/split hashes and disclosure. Hold out whole
donors/studies/diseases/platforms as appropriate, audit upstream train/test
overlap, tune only on permitted training/discovery; no treating known upstream
test cohorts as unseen. Include synthetic single-locus spikes, extreme and
mosaic effects, low total intensity/structural missingness and observed rare
reference signals with independent truth if available; score retained
sign/magnitude, false repairs, detection sensitivity and false-positive rate,
not just average reconstruction. No model hallucination guarantee; use
abstention and observation-preserving storage. N0/N1/N2/N3 and
source/rights/institutional approvals per actual consuming experiment. Use #168
optional profiles and central Colab protected live route only after explicit
eligible hardware/cost/teardown acceptance; no paid/unreviewed allocations,
arbitrary jobs, private cohort data, or unreviewed model download. Retain all
failed/held attempts and separate research outputs from clinical decisions.

## Proposed Cargo workspace and dependency boundaries

The owner's `meth-*` naming and faer shared CPU mathematical backbone replace
the
earlier illustrative `sesame-*` crate names. Use the [Cargo workspace and
borrowed
interface design](contracts/sesame-rs-workspace.md) for root/member manifests,
optional feature routing, typed assay views, direct named v1 adapter and
separate weighted producer qualification. See [five-stage methylation
system](methylation-system-architecture.md) for shared medallion and
sequencing/count branches. Keep CPU-only QCDPB, existing limma numerical
semantics and separately qualified count inference. No mandatory
Arrow/GPU/Python/Bayes or direct GPL link; no new active workspace yet.
Implement only real required crates and direct comparators incrementally.

## Benchmark and validation ladder

Use [comparator plan](qualification/sesame-rs-comparators-2026-12-09.json), not
a new scheduler. Public examples make algorithmic reproduction much easier;
source access alone does not settle annotation correspondence, algorithmic
divergence, sample independence, accuracy against known methylation, or
redistribution. First tiny independent known answers (malformed IDAT, pairing,
ties, NaN/NA, bead/control masks, zero background, tiny tail, p=.05 boundary,
beta extremes and status flags), then exact eligible existing unrelated
technical fixture and upstream corpus, minfiData six HM450 samples,
minfiDataEPIC three GM12878 technical replicates; pin source bytes/terms/version
before processing. Use paired GSE86829/GSE86831 (GSE86833 SuperSeries,
sequencing GSE86832 for a separately qualified orthogonal context), larger
GSE154566 only after actual admission/approved route, then independently
recruited held clinical comparisons as existing T01/T02 allows. Technical
repeats are not independent biological replicates. Synthetic rare spikes,
mixtures, deletions/low-intensity/structural holds and platform absence require
known truth and protected status; beta agreement alone is insufficient
scientific validation.
[minfiData](https://bioconductor.org/packages/minfiData/),
[minfiDataEPIC](https://bioconductor.org/packages/minfiDataEPIC/),
[GSE86833](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE86833),
[GSE154566](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE154566). For
full-size synthetic EWAS use existing 408966 x 18/22/36 and larger predeclared
invented scales only as needed, separate EPIC-v2 identity. No new source fetched
or admitted by this roadmap.

1. Dimension: Numerical

   Required evidence: Exact axes/raw counts/masks/channel/status/null/error
   semantics; max/quantile absolute, relative and ULP errors where appropriate;
   full denominators, thresholds near p=.05, rank/pivot/df, beta/M tails,
   intervals and family-level FDR; preserve differences and exact failed
   criteria. Separate genuine method differences from precision.

2. Dimension: Biological

   Required evidence: Known rare-effect sign/magnitude, attenuation and loss,
   protected-locus retention, false fills/repairs, replicate concordance,
   calibration/coverage, type-I/power/FDR and transportability with independent
   biological units; report negatives.

3. Dimension: Resource

   Required evidence: Same source bytes, flags, version, machine/threads,
   allocated/observed CPU/GPU/TPU/precision, cold setup/compile and warm runs
   (multiple repetitions), CPU and wall time per stage, peak RSS/working set and
   disk, alloc/copy and IO bytes, output sizes, samples/probes per second,
   transfer and actual attributable cost or null. Include all overhead; not an
   invented speedup or a single cherry-picked result. Compare 1,2,4 and
   available bounded worker counts; compare scalar/SIMD and same thread counts
   across C/R/Rust.

4. Dimension: Storage

   Required evidence: Roundtrip byte/axis/value/status hashes, partition
   correctness, memory and copy measurements, time for read/write and
   projected/region/sample scans, complete-family reconstruction and bounded
   peak memory.

5. Dimension: Reproducibility

   Required evidence: Exact producer/reference/annotation/assets, method
   options, lock/toolchain, source and fixture hashes, explicit actual
   backend/dtype and no hidden fallback, separate reference versions and error
   reasons; independent review, actual exact-head hook and receiving CI;
   preserve actual failures and any intentional divergence.

Existing profiling: [CPU
baseline](qualification/accelerator-cpu-baseline-2026-12-09.json) has provider
whole-step timings, some older native R scale receipts record phase/RSS and the
active #161 Rust scale workflow uses /usr/bin/time -v around exporter
invocation. These are not comprehensive stage-level profiles. Search of actual
Atlas and limma main found no Scalene installation or integration. Central
standards mentions Scalene/py-spy in verification/optional scientific tooling.
Use existing wall/RSS instrumentation first; add explicit stage
spans/allocations in native workflows at their existing owner and measure actual
native C/Rust executables using perf stat/record or samply/flamegraphs where
runner allows; Rprof or existing R profiling,
[Scalene](https://github.com/plasma-umass/scalene) for optional Python
orchestration/array paths, not a universal standalone Rust/C profiler. Use
appropriate device profiling (Nsight or XLA profiling) only after actual
downstream qualification. Keep profile-only dependencies isolated and pinned,
compare profiled diagnostics separately from uninstrumented performance runs, no
overhead/permission assumptions. No new profiler or runtime installed in this
increment.

## Integration, publication, and open risks

Each ready batch is one bounded implementation and direct comparator test in the
relevant existing owner; failing contract fixture before code, exact reference
and receiving checks before replacing a stage, no weakened tests, no repeated
review of unchanged code or forced stack. Reuse #161 native evidence and current
LM02 owner, T07 for CPU core/receiving and T04/T05 for optional model consumer,
T09 for selected retention. Existing #168 defines declarative hardware profiles;
the live Colab route remains unqualified. Use central versioned
human/machine-readable evidence, input/analysis/output hashes and
BPMN/Mermaid/lineage, complete attempt/failure records, and existing trusted
publisher for approved aggregate/synthetic receipts only; no new publisher,
arbitrary input graph, or automatic outputs triggering themselves. Archive
bounded implementation only after actual review and receiving evidence. Parent
scientific admission and N1 remain held.

Principal risks: source/licence compatibility and incomplete public upstream
corpus; annotation/version drift or genuinely differing semantics; SIMD and
float operation order near decision thresholds; inability to identify rare
structural loss versus noise; inappropriate batch correction removing biological
variation; bias/shrinkage and undercoverage in VI; invalid posterior-derived
weights and correlated errors; platform/split leakage and inflated imputation
accuracy; expensive chunk/layout copies and accelerator setup, limited
FP64/device support. Use independent reference, fixed method/scope, source
rights, falsification tests, observed-only primary and explicit abstention to
manage these risks. First ready work after planning: confirm licences/pins,
profile current C/R/Rust stages through their owners, choose smallest reader/ABI
conformance test and implement SRS-01/SRS-02 with direct predecessor
comparisons. No full port, GPU benchmark, clinical data processing, statistical
model fit or new dependency claimed.

## 14 December — bounded foundation implementation candidate

[WP-RD-FOUNDATIONS-01 evidence](qualification/rare-disease-foundations-2026-12-14/README.md)
records the EPIC/EPICv2 reference census, SRS-09 observed-M/CSV boundary and
SRS-10 explicit measured-locus mapping implementation. Actual separate-process
execution keeps limma at `c08c53943a7acb9c6a1152df8d79e27cffe7199b`. The full
eight-feature synthetic fixture is expected to reject for zero residual df;
a declared six-feature demonstration retains the full original family and
all status cells. Producer BH6 and receiving BH8 remain separately checked.

This implements the engineering boundaries and synthetic checks. SRS-08 real
array preprocessing/masks and SRS-10 matched C/R mapping comparators remain
separate acceptance work; these batch descriptions are not marked complete.
No existing scientific route, numerical tolerance or dependency changes.

## 14 December — native reference and measured mapping follow-up

The [initial foundation package][rd-foundation-followup] is received through
PR #267 at `aedbc0362141223de8bdc2fa500c41b71a154d5f`. Its substantive
follow-up `WP-RD-NATIVE-PARITY-01` closes native platform-mask receiving and
the fixed synthetic C/R/Rust mapping comparator. Every full probe identity,
replicate, held cell and absent target remains represented.

SRS-08 now has two explicitly sourced public GM12878 technical arrays and
complete raw/Q/C/D/P/B exports from unchanged pinned C/R and existing Rust.
Full-family comparisons retain original tolerances and per-stage outcomes.
The selected EPIC source reveals an undocumented sorted-address assumption
in the native C reader; its failed original output is preserved. Rust D/P/B
and derived beta semantics also remain implementation-specific until exact
parity is demonstrated. The reference and Rust replacement decisions stay
separate; no optional backend is promoted by diagnostic execution alone.

SRS-10 adds a named first-source-row-including-missing rule. Its actual
C/R/Rust fixture comparison agrees on twelve first-row cells and ten native
mean cells; two absent-target cells remain in the receiving family. Existing
first-finite behavior is unchanged and its declared difference is tested.
These results qualify the stated mapping semantics, not real genomic-build
identity or scientific cohort admission.

[rd-foundation-followup]: qualification/rare-disease-foundations-2026-12-14/README.md

## 19 December — measured engineering and parity repair

Use the [source-grounded SeSAMe repair plan](sesame-parity-repair-plan.md)
for the observed D/P/B, derived-beta and mask-lineage gaps. The
[performance programme](performance-engineering.md) and
[T07 executable sequence][performance-rust-t07] define independent stage-fed
oracles, complete-array receiving and optimisation after method acceptance.
Retain original failed comparisons, the separate C lookup diagnosis and all
existing tolerances. The synthetic integer ECDF timing does not establish a
valid pOOBAH implementation for fractional corrected intensities.

[performance-rust-t07]: ../conductor/tracks/t07-backend-qualification/performance-and-rust-plan.md
