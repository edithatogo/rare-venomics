# meth-enrichment

Unpublished, dependency-free Rust implementation of the probe-aware mapping,
equivalent CpG counts, selected fractional counts, tricube probability weights,
set construction, complete-family BH and qualified native-tail receipt used by
the frozen missMethyl 1.44.0 HM450 GO/Reactome reference route.

The package name is **meth-enrichment**; Rust imports use **meth_enrichment**.
It follows the workspace edition, compiler and version conventions, explicitly
declares GPL-2.0-only, and forbids unsafe Rust. See NOTICE.md for the pinned
upstream sources and the external BiasedUrn licence boundary.

## Implemented boundary

| Layer | Implementation and acceptance boundary |
| --- | --- |
| IDs and universe | Unique original CpG IDs, selected subset, exact native gene order, explicit absent/unmapped/multiple-gene dispositions |
| Annotation | Takes hash-bound native flattened pairs; first CpG/Entrez duplicate and its group win |
| Multigene correction | Inverse unique-association count per tested CpG; equivalent counts over the whole tested universe; selected fractional counts capped at one |
| Features | Explicit 450K/EPIC/EPIC-v2 feature names and replicate suffixes; restrictions change selected associations, not the universe |
| PWF | Stable bias ordering, original span 0.5 tricube weights, padded convolution and native edge correction |
| Sets | Retains every source set, source-member count and empty-universe disposition; rejects duplicate members and undefined odds |
| Tail exchange | Requires complete native family, exact discrete parameters and IDs/order; checks fractional counts/odds at the unchanged 1e-12 tolerance |
| BH and receipt | Verifies native raw BH, corrects only corroborated reported DE=0 tails to exactly one, recomputes the same full family, preserves nonzero raw p values and significance decisions |
| Independent diagnostic | Bounded safe-Rust sequential weighted-urn recurrence, including support endpoints, mass and underflow checks; no production backend switch |

The current numerical option tuple is prior.prob=TRUE, equiv.cpg=TRUE,
fract.counts=TRUE, with sig.genes=FALSE. The hosted complete-family fixture
uses 450K/hg19 and genomic.features="ALL". EPIC, EPIC-v2 and restricted-feature
mapping branches have invented-input unit tests; this does not establish an
independent native array-wide qualification for those platforms.

The Rust crate receives the original native tails. It preserves missMethyl's
fractional-to-integer coercion, default-precision p-plus-density calculation and
exact-zero hypergeometric fallback through the native exchange. It does not
silently replace those semantics with fgsea, a central hypergeometric test or
a high-precision inclusive tail.

The separately named recurrence computes an inclusive weighted-urn probability.
It cannot by itself reproduce all approximation/fallback choices made by the
original package. It admits at most 1000 draws and the caller's explicit
transition budget, checks that probability mass is conserved and rejects
interior underflow. A failure is retained for the entire alternative family;
it is never dropped before BH. The limit does not truncate the native family
or change the supported native-input receiver.

## Minimal library flow

Create a complete Vec<Probe>, the selected CpG IDs and the original flattened
Vec<AnnotationPair>. Pass them, the verified AnnotationIdentity and selected
Feature values to map_probes. Use prepare_family with all prespecified
GeneSet entries. Its requests expose the exact arguments required by the
original native tail exchange. Pass the whole ordered native family to
receive_native_tails.

Mapping and Family expose immutable slices, preventing accidental realignment
between mapping, PWF and tail receipt. An incompatible identity, missing row,
duplicate member, undefined numeric state or changed decision returns an
error for the whole exchange.

These functions check semantic consistency, not resource authenticity. The
caller must verify annotation and collection hashes and preserve the original
IDs, genome build, package release and licences. A numeric Entrez association
does not establish a new authoritative transcript mapping or biological
regulation.

## Independent hosted qualification

All repository execution and dataset handling occur on the free public GitHub
Actions runner. The existing qualify_reference.R generator is unchanged.
After its enrichment stage, in the same pinned native container, run:

    Rscript --vanilla /production-scripts/tests/meth_enrichment_reference.R \
      /tmp/atlas-reference/synthetic-probe-universe.txt \
      /input/NCBI2Reactome_All_Levels.txt \
      /output /output/meth-enrichment

The exporter calls the original installed methods again and checks full GO and
Reactome results against the historical generator's raw files. It takes
received values from that generator's existing receiver outputs. Rust never
creates these golden values. If the original stage failed or its outputs are
missing/incompatible, the exporter still retains the independent raw and
intermediate diagnostics, writes received fields as NA, records the failure
and exits nonzero after writing its evidence. The workflow must preserve the
original stage's nonzero status as well as the exporter's status. Exported evidence includes:

- Every original tested/selected CpG, missing annotation and zero-gene row.
- Every original flattened pair, inverse weight and native alias.
- The complete ordered gene universe, frequencies, equivalent/fractional counts
  and independently exported PWF.
- All source GO/Reactome memberships, outside-universe members, empty sets,
  fractional DE, odds, raw/received p values and separate-family FDR.
- Original p-plus-density sums, exact-zero-fallback flags and independent
  precise-inclusive-tail values for every tested term.
- Fifty-six short, tied-bias, constant and boundary PWF cases, plus a native
  small-urn parameter grid.
- Installed package versions/licences, original function bodies and hashes,
  original generator-output hashes, annotation/source hashes, session and
  resource observations, and a complete file SHA-256 manifest.

After the existing workflow transfers artifact ownership to the runner, use
the pinned workspace toolchain on the **host**, avoiding cross-container libc
assumptions:

    cargo test --locked --manifest-path tools/sesame-rs/Cargo.toml \
      -p meth-enrichment
    cargo run --release --locked --manifest-path tools/sesame-rs/Cargo.toml \
      -p meth-enrichment --example qualify_enrichment -- \
      artifacts/reference-qualification/meth-enrichment

The executable verifies SHA-256 with the runner's sha256sum, strict TSV
schemas, exact axis identities and package pins. Every numeric comparison uses
the existing 1e-12 absolute-or-relative rule; significance decisions are exact.
Source files are bounded to 512 MiB each, rows to ten million and lines to
4096 bytes. These I/O bounds reject an oversized exchange rather than sampling
or truncating its families.

The rust-qualification.tsv report separates the accepted native-input slice
from the full-family alternative-tail comparison. The rust-tail-diagnostics.tsv
file retains every alternative result/error, including approximation
disagreements. The rust-resource-observations.tsv file separates mapping,
PWF/set construction, receiving/BH and the recurrence. It is observational
evidence, not a paired speedup measurement; the native exporter also includes
reference recomputation and serialization work.

The optional flag --require-native-tail-parity fails if any complete-family
p/FDR comparison, significance decision, precise-tail comparison, native urn
case or native fallback prevents qualification of the diagnostic calculation.
The default command requires the native-input slice to pass and still writes
all alternative-tail failures. Both modes explicitly record
standalone_native_replacement_qualified=false. One synthetic fixture cannot
establish a standalone drop-in replacement or statistical maturity.

## Synthetic profiling entry

The same release executable exposes a deterministic invented-input profile:

    cargo run --release --locked --manifest-path tools/sesame-rs/Cargo.toml \
      -p meth-enrichment --example qualify_enrichment -- --synthetic-benchmark 1

For Callgrind or DHAT, build once and invoke the executable at
tools/sesame-rs/target/release/examples/qualify_enrichment with those same two
arguments under the selected profiler. The iteration count must be 1..1000.
Its stdout is a deterministic scope/iteration/checksum receipt; wall observations
are emitted separately on stderr so they cannot alter a byte-exact stdout
comparison. This path runs mapping, PWF, all prespecified sets, bounded recurrence and
receiver/BH on 1024 invented CpGs and 32 invented sets. It prints an explicit
invented-profile scope and no qualification/scientific admission. Its temporary
receiver inputs cannot be serialized as native or golden evidence. Keep its
measurements separate from end-to-end native-reference fixture measurements.

## Robustness evidence and remaining gates

Unit tests cover native feature aliases, first-duplicate semantics, missing
annotation, multigene weights, preserved universes, malformed identities,
incompatible builds, complete-family receipt, raw-p preservation, invalid
probabilities, BH ties, bounded work and underflow. Independent sequence
enumeration, analytic urn cases, monotone tails and exact discrete-null
calibration falsify the recurrence without using it to generate its own
expected values. Constant/short PWF tests complement the original-R grid.

The release remains gated on actual hosted compilation, formatting, lint,
coverage and complete native-oracle results for the integrated commit. Further
maturity requires predeclared large/extreme families, independent native
EPIC/EPIC-v2 and feature restrictions, statistical calibration outside the
small exact grids, stable paired performance evidence, fault injection,
platform/reproducibility evidence and an explicit rollout/fallback decision.
No cohort, clinical, disease-effect or scientific admission follows from these
technical tests.
