# SeSAMe.rs workspace, shared faer views and method contracts

**Owner-directed design, 9 December 2026.** Concrete proposals below describe
the eventual workspace. The initial bounded member is staged separately; see the
implementation increment at the end. See [five-stage
architecture](../methylation-system-architecture.md),
[medallion](../medallion-layout.md) and [16-batch
roadmap](../sesame-rs-roadmap.md). Project name remains SeSAMe.rs; use requested
meth-* crates. Start actual implementation with the smallest
reader/view/comparator, not empty scaffolding for every eventual crate. Keep
existing limma numerical owner, catalogue/publisher locks and readiness graph.
No new licence, direct-link distribution, dependency installation, model or
provider activation.

## Layout and ownership

```text
sesame-rs/
  Cargo.toml
  Cargo.lock                    # generate during actual qualification
  crates/
    meth-types/Cargo.toml
    meth-io/Cargo.toml
    meth-preprocess/Cargo.toml
    meth-bayes/Cargo.toml
    meth-limma/Cargo.toml
    meth-ml/Cargo.toml
    meth-ffi/Cargo.toml
    meth-cli/Cargo.toml
  qualification/
    comparators/{c,r,rust}/
    fixtures/
    benchmarks/
```

1. Crate: meth-types

   Responsibility: Shared identity, axes, status/provenance, checked borrowed
   faer views

2. Crate: meth-io

   Responsibility: Safe native IDAT/count input and Arrow/Parquet/optional Zarr
   exchange

3. Crate: meth-preprocess

   Responsibility: Multicore CPU/SIMD QCDPB, explicit
   BMIQ/funnorm/ComBat/mapping alternatives

4. Crate: meth-bayes

   Responsibility: Optional CPU uncertainty/VI and separately calibrated
   precision outputs

5. Crate: meth-limma

   Responsibility: Existing pinned named model adapter; separate future WLS
   contract

6. Crate: meth-ml

   Responsibility: Optional downstream CUDA/ML, Python/FFI and eventual
   qualified PJRT

7. Crate: meth-ffi

   Responsibility: Small opt-in C-callable Rust static-library boundary for
   incremental replacement, no existing C or heavy Python/GPU dependency

8. Crate: meth-cli

   Responsibility: Explicit mode/feature/backend selection, lightweight default

External Bismark/Modkit/callers and R/C reference processes remain separate.
Keep existing limma-core as its own repository, not a copied core. No new
generic orchestrator/plugin system. The eventual workspace can live at a single
reviewed boundary; do not create/publish a new repository until the source and
licence decisions are resolved.

## Proposed root/member Cargo.toml

Versions are illustrative source-documented candidates, not a resolved lock or
approved dependency set. Use existing Rust 1.95.0 for initial qualification;
verify current advisories, licences, MSRV, build/link closure. faer is the
shared CPU mathematical backbone; existing limma LINPACK/rank, tail and eBayes
semantics are retained. Do not replace algorithms just to use faer.

```toml
[workspace]
members = [
  "crates/meth-types",
  "crates/meth-io",
  "crates/meth-preprocess",
  "crates/meth-bayes",
  "crates/meth-limma",
  "crates/meth-ml",
  "crates/meth-ffi",
  "crates/meth-cli",
]
default-members = ["crates/meth-cli"]
resolver = "3"

[workspace.package]
version = "0.1.0"
edition = "2024"
rust-version = "1.95"
publish = false

[workspace.dependencies]
rayon = "1.11"

[workspace.dependencies.faer]
version = "0.23.2"
default-features = false
features = ["std", "linalg"]

[workspace.dependencies.flate2]
version = "1.1"
default-features = false
features = ["rust_backend"]

[workspace.dependencies.arrow-array]
version = "57"
default-features = false

[workspace.dependencies.arrow-buffer]
version = "57"
default-features = false

[workspace.dependencies.arrow-schema]
version = "57"
default-features = false

[workspace.dependencies.arrow-ipc]
version = "57"
default-features = false

[workspace.dependencies.parquet]
version = "57"
default-features = false
features = ["arrow", "snap", "lz4"]

[workspace.dependencies.zarrs]
version = "0.23"
default-features = false

[workspace.dependencies.candle-core]
version = "0.9.1"
default-features = false

[workspace.dependencies.pyo3]
version = "0.27"
default-features = false
features = ["auto-initialize"]

[workspace.dependencies.limma-core]
git = "https://github.com/edithatogo/limma-rust.git"
rev = "1526c2722b4fa43adb7d263f9b56a3b65a01c2b1"
default-features = false

[workspace.dependencies.meth-types]
path = "crates/meth-types"
default-features = false

[workspace.dependencies.meth-io]
path = "crates/meth-io"
default-features = false

[workspace.dependencies.meth-preprocess]
path = "crates/meth-preprocess"
default-features = false

[workspace.dependencies.meth-bayes]
path = "crates/meth-bayes"
default-features = false

[workspace.dependencies.meth-limma]
path = "crates/meth-limma"
default-features = false

[workspace.dependencies.meth-ml]
path = "crates/meth-ml"
default-features = false

[workspace.dependencies.meth-ffi]
path = "crates/meth-ffi"
default-features = false

[workspace.dependencies.meth-cli]
path = "crates/meth-cli"
default-features = false
```

### crates/meth-types/Cargo.toml

```toml
[package]
name = "meth-types"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[dependencies]
faer = { workspace = true }
[features]
default = []
```

### crates/meth-io/Cargo.toml

```toml
[package]
name = "meth-io"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[dependencies]
meth-types = { workspace = true }
flate2 = { workspace = true }
arrow-array = { workspace = true, optional = true }
arrow-buffer = { workspace = true, optional = true }
arrow-schema = { workspace = true, optional = true }
arrow-ipc = { workspace = true, optional = true }
parquet = { workspace = true, optional = true }
zarrs = { workspace = true, optional = true }
[features]
default = []
arrow = ["dep:arrow-array", "dep:arrow-buffer", "dep:arrow-schema", "dep:arrow-ipc"]
parquet = ["arrow", "dep:parquet"]
zarr = ["dep:zarrs"]
```

### crates/meth-preprocess/Cargo.toml

```toml
[package]
name = "meth-preprocess"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[dependencies]
meth-types = { workspace = true }
faer = { workspace = true }
rayon = { workspace = true }
[features]
default = []
```

### crates/meth-bayes/Cargo.toml

```toml
[package]
name = "meth-bayes"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[dependencies]
meth-types = { workspace = true }
faer = { workspace = true }
[features]
default = []
```

### crates/meth-limma/Cargo.toml

```toml
[package]
name = "meth-limma"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[dependencies]
meth-types = { workspace = true }
faer = { workspace = true }
limma-core = { workspace = true, optional = true }
[features]
default = []
direct-limma = ["dep:limma-core"]
```

### crates/meth-ml/Cargo.toml

```toml
[package]
name = "meth-ml"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[dependencies]
meth-types = { workspace = true }
candle-core = { workspace = true, optional = true }
pyo3 = { workspace = true, optional = true }
[features]
default = []
gpu = ["dep:candle-core", "candle-core/cuda"]
python = ["dep:pyo3"]
```

### crates/meth-ffi/Cargo.toml

```toml
[package]
name = "meth-ffi"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[lib]
crate-type = ["rlib", "staticlib"]

[dependencies]
meth-types = { workspace = true }
meth-preprocess = { workspace = true }
[features]
default = []
```

### crates/meth-cli/Cargo.toml

```toml
[package]
name = "meth-cli"
version.workspace = true
edition.workspace = true
rust-version.workspace = true
publish.workspace = true

[dependencies]
meth-types = { workspace = true }
meth-io = { workspace = true }
meth-preprocess = { workspace = true }
meth-limma = { workspace = true }
meth-bayes = { workspace = true, optional = true }
meth-ml = { workspace = true, optional = true }
[features]
default = []
arrow = ["meth-io/arrow"]
parquet = ["meth-io/parquet"]
zarr = ["meth-io/zarr"]
bayes = ["dep:meth-bayes"]
direct-limma = ["meth-limma/direct-limma"]
gpu = ["dep:meth-ml", "meth-ml/gpu"]
python = ["dep:meth-ml", "meth-ml/python"]
```

Default-members keeps ordinary build scoped to meth-cli, not all workspace
packages. The default CLI includes CPU interfaces, not a claimed completed
native pipeline. Retain existing file-based limma reference until the optional
direct-limma GPL linkage is separately cleared and qualified; file exchange is
not zero-copy. bayes selects the optional CPU crate when its model exists. gpu
selects one provisional Candle/CUDA downstream backend; Burn is an alternative
rather than a mandatory second backend. Python embedding is explicit python
feature, no automatic GPU/TPU claim. A future qualified PJRT backend is isolated
in meth-ml; no fake TPU feature. bayes,gpu enables a future explicit downstream
model route, not automatic raw QCDPB offload. meth-ffi is a separate small
optional CPU adapter, not linked into default binary.

Set default-features=false explicitly; faer std/linalg initially, add inner
Rayon only after measuring and avoid oversubscription with outer sample workers.
Parquet's default codec features can enable native libraries; start with
Arrow+Snappy/LZ4 candidates, no automatic zstd-sys/libz-sys/native BLAS. Zarr
optional local pure-Rust storage/codec selection requires actual closure check;
do not use yanked zarrs 0.22.0. Inspect build scripts and actual target
dependencies; disabling defaults does not prove transitive pure Rust. Cargo lock
resolution considers optional packages; compile/package selection is separate,
and --workspace --all-features is not the default CPU job. [Cargo
features](https://doc.rust-lang.org/cargo/reference/features.html),
[resolver](https://doc.rust-lang.org/cargo/reference/resolver.html), [faer
features](https://docs.rs/crate/faer/0.23.2/features),
[Parquet](https://docs.rs/crate/parquet/57.0.0),
[zarrs](https://docs.rs/crate/zarrs/latest),
[Candle](https://docs.rs/crate/candle-core/0.9.1/source/Cargo.toml.orig),
[PyO3](https://docs.rs/crate/pyo3/0.27.0). Review exact C/YAME and
GPL-3.0-or-later limma linkage/distribution and original Apache-2.0 code
boundary; no assumed permission.

## Checked zero-copy interface proposal

Column-major features x assays, one owner for compatible buffers; views borrow.
Source-owned or Arrow-backed slices, faer MatRef for numerical access, exact
ID/shape/layout checks before view construction. Keep data status distinct from
numerical NaN. The proposed Rust excerpt below has **not been compiled** in this
environment. Actual first crate must test shape, ordered IDs, identical axes
across every payload, full provenance/status/numeric domain, integer count
relationships, held/admitted policy and correct metadata. Version status bit
meanings; distinguish structural, unmeasured, uncertain, masked and observed
zero. Additional long-read class/no-call/deletion/fail/different-base native
count fields belong in source-specific extension or sidecar with exact axes. Raw
IDAT intensities and control metadata remain in immutable observed source
objects.

```rust
use faer::MatRef;
use std::collections::HashSet;

pub struct FeatureMeta {
    pub source_id: String,
    pub assembly: Option<String>,
    pub contig: Option<String>,
    pub start0: Option<u64>,
    pub end0: Option<u64>,
    pub strand: Option<String>,
    pub modification: String,
    pub mapping_status: String,
}
pub struct AssayMeta {
    pub assay_id: String,
    pub study_id: String,
    pub biological_unit: Option<String>,
    pub specimen_id: Option<String>,
    pub platform: String,
    pub chemistry: String,
}

#[derive(Clone, Copy)]
pub struct AxesRef<'a> {
    pub feature_ids: &'a [String],
    pub assay_ids: &'a [String],
    pub features: &'a [FeatureMeta],
    pub assays: &'a [AssayMeta],
}

#[derive(Debug)]
pub enum ContractError { Shape, Identity, InvalidValue, Held }

pub struct DenseRef<'a, T> {
    data: &'a [T],
    axes: AxesRef<'a>,
}
impl<'a, T> DenseRef<'a, T> {
    pub fn try_new(data: &'a [T], axes: AxesRef<'a>)
        -> Result<Self, ContractError>
    {
        let p = axes.feature_ids.len();
        let n = axes.assay_ids.len();
        if p == 0 || n == 0 || p.checked_mul(n) != Some(data.len())
            || p != axes.features.len() || n != axes.assays.len()
        {
            return Err(ContractError::Shape);
        }
        for ids in [axes.feature_ids, axes.assay_ids] {
            let mut seen = HashSet::with_capacity(ids.len());
            if ids.iter().any(|id| id.trim().is_empty() || !seen.insert(id)) {
                return Err(ContractError::Identity);
            }
        }
        if axes.feature_ids.iter().zip(axes.features)
            .any(|(id, f)| id != &f.source_id)
            || axes.assay_ids.iter().zip(axes.assays)
                .any(|(id, a)| id != &a.assay_id)
        {
            return Err(ContractError::Identity);
        }
        Ok(Self { data, axes })
    }
    pub fn as_slice(&self) -> &'a [T] { self.data }
    pub fn axes(&self) -> AxesRef<'a> { self.axes }
}
impl<'a> DenseRef<'a, f64> {
    pub fn as_faer(&self) -> MatRef<'a, f64> {
        MatRef::from_column_major_slice(
            self.data, self.axes.feature_ids.len(), self.axes.assay_ids.len()
        )
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum ValueOrigin { ObservedCorrected, Normalized, LatentPosterior, Imputed }
#[repr(transparent)]
pub struct CellFlags(pub u32); // versioned independent status/reason bits

pub struct ProvenanceRef<'a> {
    pub source_manifest_sha256: &'a str,
    pub axes_sha256: &'a str,
    pub method_revision: &'a str,
    pub options_sha256: &'a str,
}
pub struct PrecisionRef<'a> {
    pub relative_precision: DenseRef<'a, f64>, // feature x assay, M-scale
    pub calibration_manifest_sha256: &'a str,
    pub variance_model_id: &'a str,
}
pub struct ArrayView<'a> {
    pub beta: DenseRef<'a, f64>,
    pub m_value: DenseRef<'a, f64>,
    pub flags: DenseRef<'a, CellFlags>,
    pub detection_p: Option<DenseRef<'a, f64>>,
    pub weights: Option<PrecisionRef<'a>>,
    pub origin: ValueOrigin,
    pub provenance: ProvenanceRef<'a>,
}
pub struct CountView<'a> {
    pub modified: DenseRef<'a, u64>,
    pub valid_coverage: DenseRef<'a, u64>,
    pub canonical: Option<DenseRef<'a, u64>>,
    pub other_modification: Option<DenseRef<'a, u64>>,
    pub flags: DenseRef<'a, CellFlags>,
    pub provenance: ProvenanceRef<'a>,
}
pub enum MethylationAssay<'a> {
    Array(ArrayView<'a>),
    ShortRead(CountView<'a>),
    LongRead(CountView<'a>),
}

pub trait Preprocessor {
    type Raw;
    type Output; // owns observed-only buffers and stage evidence
    type Error;
    fn process(&self, raw: &Self::Raw) -> Result<Self::Output, Self::Error>;
}
pub trait UncertaintyEstimator {
    type Output; // separate posterior, uncertainty, weights and lineage
    type Error;
    fn estimate(&self, observed: &ArrayView<'_>) -> Result<Self::Output, Self::Error>;
}
pub struct NamedNumericRef<'a> {
    pub values: &'a [f64],
    pub rows: &'a [String],
    pub cols: &'a [String],
}
pub struct FitRequest<'a> {
    pub assay: &'a ArrayView<'a>,
    pub design: NamedNumericRef<'a>,
    pub contrasts: NamedNumericRef<'a>,
}
pub trait ArrayModel {
    type Output<'a> where Self: 'a;
    type Error;
    fn fit<'a>(&'a self, request: FitRequest<'a>)
        -> Result<Self::Output<'a>, Self::Error>;
}

```

Data owner outlives borrowed views; no matrix clones to pass stages. faer
borrowed view is compatible with the existing slice interface; do not assume
every faer owned Mat or separate Arrow columns have one contiguous layout. For
strided/padded/chunked layout use checked views if consumer supports them,
otherwise one deliberate bounded materialization with copy-byte receipt. Arrow
validity bitmap and IEEE NaN differ; explicit mapping and separate reason bits.
Compatible IPC buffers may share/mmap; compressed Parquet/Zarr require decode
and can allocate. Count data stays integer; never pass count view into array
limma. 850000 x 1000 FP64 plane = 6.8 GB, beta+M+weights = 20.4 GB before
flags/intensities/scratch; avoid redundant materialization, consider lazy
derived planes and calibrated broadcast only if scientifically defined. No
all-ones weight matrix solely to signify unweighted.

## Existing limma adapter and future weights

The exact [limma-core
source](https://github.com/edithatogo/limma-rust/tree/1526c2722b4fa43adb7d263f9b56a3b65a01c2b1)
accepts borrowed column-major float64 slices and ordered String IDs in
NamedMatrix. First direct adapter after licence and receiving qualification
(example, not an accepted new API):

```rust
// Only for a separately validated, admitted analysis view with explicit
// NaN/non-estimability policy and after direct-link licence qualification.
#[cfg(feature = "direct-limma")]
pub fn fit_v1<'a>(request: FitRequest<'a>)
    -> Result<limma_core::consumer::NamedAnalysis<'a>, limma_core::LimmaError>
{
    use limma_core::consumer::{fit_named_contrasts, InputScale, NamedMatrix};
    let m = &request.assay.m_value;
    if request.assay.weights.is_some() {
        return Err(limma_core::LimmaError::Invalid(
            "named v1 does not support weights".into()
        ));
    }
    let axes = m.axes();
    fit_named_contrasts(
        NamedMatrix { data: m.as_slice(), row_ids: axes.feature_ids,
                      column_ids: axes.assay_ids },
        NamedMatrix { data: request.design.values, row_ids: request.design.rows,
                      column_ids: request.design.cols },
        NamedMatrix { data: request.contrasts.values, row_ids: request.contrasts.rows,
                      column_ids: request.contrasts.cols },
        InputScale::Log2MethylationOdds,
    )
}

```

Do not discard a requested weight matrix or change v1. Preserve full returned
family and borrowed ID lifetimes. A no-copy input boundary is not a claim that
numerical fitting allocates nothing. Keep file/CLI reference and existing
comparison gate until actual linked exchange passes. Existing LM02 near-zero
work and pinned receiving stay unchanged.

LM02/LM05 owns separate weighted producer version: weights per feature AND
assay, finite/nonnegative, zero means excluded, unknown held (not one/zero by
default), same axes, explicit variance model/calibration/scale. Check effective
design rank/pivot, positive residual df, ordinary/weighted covariance and SE,
contrasts, eBayes and global BH. First independent analytic WLS and same-model R
limma::lmFit(weights=...), equal weights/unweighted, zero versus exclusion,
heterogeneous weights, rank loss/no df, nonfinite, tiny signed contrast, tail
and full family fixtures. Prospectively reconcile reference weighted-contrast
covariance approximation versus exact contrast-specific design rather than claim
universal equivalence. Calibrate observation precision from independent
technical/control/replicate truth with biological residual variation and shared
dependence; pOOBAH p or posterior variance is not automatically a valid weight.
Distinguish derived posterior/imputed view and explicit calibrated weighted
research arm from observed-only primary. Protected/structural/unmeasured holds
cannot silently become observed. Check empirical FDR, coverage, power,
rare-signal attenuation and false filling. No unvalidated weighting to improve
apparent power. Keep complete-family moderation. Before accelerator, profile
existing shared-QR/per-feature missingness branch; group exact common effective
designs/masks (weights may differ), bound caches; no generic QR or
normal-equation replacement. Test optional FP64 GPU/XLA downstream against CPU
only when needed and qualified.

## Verification and benchmarks

1. Gate: Compile/dependency isolation

   Required actual evidence: cargo metadata --locked, cargo tree -e features
   including build deps, clean per-profile target dirs,
   compile/link/size/RSS/time/cold/warm results; no heavy/native deps in
   intended CPU closure, exact toolchain/lock/advisories, supported target

2. Gate: Feature matrix

   Required actual evidence: cargo +1.95.0 check --locked -p meth-cli
   --no-default-features; separately
   arrow/parquet/zarr/bayes/direct-limma/gpu/python/bayes,gpu on eligible
   environments, cargo test -p each real crate, separate optional C ABI; no
   unsupported all-features CPU invocation or hidden fallback

3. Gate: Borrowed views

   Required actual evidence: same original pointer as slice and compatible
   MatRef, no matrix copy/allocation at adapter boundary, lifetime, stride and
   axis identity, malformed shape/overflow/duplicate IDs/null/status;
   distinguish output/scratch allocation and deliberate conversion

4. Gate: Storage

   Required actual evidence: independent tiny known-answer
   Arrow/Parquet/optional Zarr and native roundtrips, exact ordered
   metadata/status/integers and float precision, actual R/Python adapter and
   transpose/null mapping, chunk family integrity, I/O/copy bytes/peak RSS

5. Gate: Method

   Required actual evidence: direct C/R/Rust stage and cumulative QCDPB,
   matching and native manifests, actual exports; existing named limma and
   separate weighted R comparator, rank/df/SE/t/p/BH/CI and rare-effect known
   truth; preserve prior failed criteria and actual held rows

6. Gate: Workload

   Required actual evidence: same exact fixture/options/device/threads, multiple
   cold/warm measurements, elapsed/CPU time per
   decode/mapping/QCDPB/QC/gather/fit/contrast/moderation/BH/export, peak
   RSS/disk/copy bytes, throughput and output sizes; GNU time and phase spans,
   native perf/samply, Rprof, optional Scalene/py-spy for Python only

7. Gate: Accelerator

   Required actual evidence: actual compatible hardware/dtype/operation/device,
   transfer/compilation/full workload cost and teardown, no hidden CPU fallback;
   no array preprocessing offload

Use existing comparator plan, native hooks and Strict/provider/independent
receiving gates, and trusted publisher's approved manifest/evidence envelope.
Static direct dependency graph only was checked from authored configuration
objects; not actual Cargo resolution, verified pure Rust closure, compiler/test
run, pointer measurement, weight fit or published result. Local rustc/Cargo
unavailable. Implement one real reader/view and comparator next, then
materialize required crates and qualify actual feature closures. No new
crate/runtime installation, data admission, scientific gate changes or live
device from this document.

## Initial checked data boundary — SRS-02a (9 December)

The first actual workspace is
[tools/sesame-rs](../../tools/sesame-rs/Cargo.toml), with only the [meth-types
member](../../tools/sesame-rs/crates/meth-types/Cargo.toml). This is a
dependency-free, unpublished CPU-only implementation candidate, not empty future
packages. It owns [validated exact ordered axes and borrowed contiguous
buffers](../../tools/sesame-rs/crates/meth-types/src/lib.rs), with [independent
tests](../../tools/sesame-rs/crates/meth-types/tests/named_views.rs) for
zero-copy input pointer identity, column-major indexing, NaN preservation, exact
integer counts, duplicate/blank identities, wrong lengths and wrong ordering
even when shapes match. Axis validation allocates a set of borrowed identifiers;
the numerical buffer is never copied. The view does not validate biological
linkage, admission, value scales, weights or the meaning of flags. Keep exact
metadata and status semantics in the future assay constructors, not inferred
from a numeric NaN or shape. faer remains the selected shared mathematical view
adapter, to be added with its actual independently reviewed
lock/dependency/compile evidence; this increment intentionally has no external
dependency or alternate solver. No new GPL link, ML or raw accelerator.

The existing strict verifier now requires both workspaces' locked
format/lint/debug/release/doc tests, actual coverage, advisory and dependency
inventories. The catalogue checks stay unchanged; a second real LCOV/Cobertura
output is included in patch coverage and provider coverage. Missing/stale
reports fail. This is not a new scheduler or exemption. Local Rust and full
pinned tooling are unavailable; tests were authored first, but no native
RED/GREEN or faer build has occurred locally. Actual hosted native-hook,
compile, tests, coverage and independent review must precede integration. All
scientific and reader acceptance remains separate. The bounded metadata
correction received in #174 is documented in [the observed
receipt](../qualification/sesame-rs-metadata-receiving-2026-12-09.json);
remaining RunInfo, defensive field spans, gzip/pair and real-array qualification
continue separately.
