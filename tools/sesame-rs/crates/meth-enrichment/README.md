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

- **IDs and universe:** Unique original CpG IDs, selected subset, exact native
  gene order, explicit absent/unmapped/multiple-gene dispositions.
- **Annotation:** Takes hash-bound native flattened pairs; first CpG/Entrez
  duplicate and its group win.
- **Multigene correction:** Inverse unique-association count per tested CpG;
  equivalent counts over the whole tested universe; selected fractional counts
  capped at one.
- **Features:** Explicit 450K/EPIC/EPIC-v2 feature names and replicate suffixes;
  restrictions change selected associations, not the universe.
- **PWF:** Stable bias ordering, original span 0.5 tricube weights, padded
  convolution and native edge correction.
- **Sets:** Retains every source set, source-member count and empty-universe
  disposition; rejects duplicate members and undefined odds.
- **Tail exchange:** Requires complete native family, exact discrete parameters
  and IDs/order; checks fractional counts/odds at the unchanged 1e-12 tolerance.
- **BH and receipt:** Verifies native raw BH, corrects only corroborated
  reported DE=0 tails to exactly one, recomputes the same full family,
  preserves nonzero raw p values and significance decisions.
- **Independent diagnostic:** Bounded safe-Rust sequential weighted-urn
  recurrence, including support endpoints, mass and underflow checks; no
  production backend switch.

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

Create a complete `Vec<Probe>`, the selected CpG IDs and the original flattened
`Vec<AnnotationPair>`. Pass them, the verified AnnotationIdentity and selected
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
original stage's nonzero status as well as the exporter's status. Exported
evidence includes:

- Every original tested/selected CpG, missing annotation and zero-gene row.
- Every original flattened pair, inverse weight and native alias.
- The complete ordered gene universe, frequencies, equivalent/fractional counts
  and independently exported PWF.
- All source GO/Reactome memberships, outside-universe members, empty sets,
  fractional DE, odds, raw/received p values and separate-family FDR.
- Original p-plus-density sums, exact-zero-fallback flags and independent
  precise-inclusive-tail values for every tested term.
- A separate full-family native precision ladder: direct inclusive tails at
  the unchanged default, requested 1e-14 and requested 1e-16, plus the original
  p-plus-density arithmetic requested at 1e-12. Every native diagnostic error
  is retained as an explicit NA/status pair for its original term.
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
disagreements. The additional native-tail-convergence.tsv file preserves
the independently computed precision ladder and error messages; it is hashed
with the original native exchange. The executable requires every tested term
exactly once in its original collection order, including diagnostic errors.
The rust-tail-convergence-summary.tsv report counts all terms, comparisons,
unavailable values and mismatches, and records maximum absolute errors with
their set IDs for each complete collection. Join the unchanged per-term Rust
diagnostics to the native ladder on collection/set_id to inspect any result.

Requested precision is an algorithm input, not a certified bound on native
error. The precision ladder distinguishes approximation changes from the
p-plus-density versus direct-tail calculation without choosing an oracle after
seeing the results. It adds no qualification bypass: the default-native and
original precision=1e-12 comparisons, complete-family BH, exact decisions,
fallback accounting and original urn grid remain mandatory for strict tail
parity. The 1e-12 absolute-or-relative acceptance tolerance is unchanged.
A tighter native calculation alone does not establish an independent exact
oracle, a Rust numerical defect or a qualified standalone replacement.

The rust-resource-observations.tsv file separates mapping,
PWF/set construction, receiving/BH and the recurrence. The recurrence stage
also includes the precision-comparison aggregation; its timer is not directly
comparable with earlier kernel-only observations. A comparison with no available
pairs reports an undefined maximum as NA, preserving its full unavailable count.
It is observational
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
Its stdout is a deterministic scope/iteration/checksum receipt; wall
observations are emitted separately on stderr so they cannot alter a
byte-exact stdout comparison. This path runs mapping, PWF, all prespecified
sets, bounded recurrence and receiver/BH on 1024 invented CpGs and 32
invented sets. It prints an explicit invented-profile scope and no
qualification/scientific admission. Its temporary receiver inputs cannot
be serialized as native or golden evidence. Keep its measurements separate
from end-to-end native-reference fixture measurements.

## Robustness evidence and remaining gates

Unit tests cover native feature aliases, first-duplicate semantics, missing
annotation, multigene weights, preserved universes, malformed identities,
incompatible builds, complete-family receipt, raw-p preservation, invalid
probabilities, BH ties, bounded work and underflow. Independent sequence
enumeration and analytic urn cases check the recurrence. The small discrete-null
calibration grid obtains null masses from independent ordered-draw enumeration,
then evaluates the candidate's rejection probability against those masses at
the unchanged 1e-12 tolerance. A wrong but monotone tail vector is rejected
against the analytic 4-red/4-white/4-draw probabilities: its false-positive
probability is 69/70 at alpha 0.05. These finite cases do not establish
probe-aware end-to-end statistical calibration. Constant/short PWF tests
complement the original-R grid.
The existing qualification example is also a Cargo test target. Its tests
reject ambiguous value/error pairs and missing, duplicate or reordered
precision-ladder rows, and verify that unavailable comparisons retain the
complete denominator and unchanged 1e-12 tolerance.

The release remains gated on actual hosted compilation, formatting, lint,
coverage and complete native-oracle results for the integrated commit. Further
maturity requires predeclared large/extreme families, independent native
EPIC/EPIC-v2 and feature restrictions, statistical calibration outside the
small exact grids, stable paired performance evidence, fault injection,
platform/reproducibility evidence and an explicit rollout/fallback decision.
No cohort, clinical, disease-effect or scientific admission follows from these
technical tests.

## Complete-family outward interval evidence

The optional hosted test command extends the five exploratory Decimal cases:

    python scripts/tests/test_meth_enrichment_contract.py \
      --native-family-bounds EXCHANGE_DIR REPORT_PATH

It retains that original diagnostic and every original tested term and
no-gene-in-tested-universe disposition in source order. It rejects missing,
duplicate or reordered family rows. The new rust-recurrence-family.tsv export
contains the actual Rust BH result for every original term; any failed
recurrence holds the whole corresponding BH family and emits explicit NA/status
rows. It changes no original native or diagnostic column or acceptance gate.

The full report records per-family observed, unavailable, nonunit and significant
adjusted-value counts for Rust, native raw and native received results. If every
observed adjusted value is one and the family is complete, it explicitly records
that the fixture does not exercise nontrivial adjusted values or the significance
boundary. This limitation survives a passing mathematical comparison. Invented
complete support and exact 1/45 controls check the report counts. Separate Rust
example tests pass two nontrivial complete families through the actual BH API,
the actual export writer and numeric receipt, including both decision sides and
the binary64 0.05 boundary. They preserve separate family denominators and do
not add positive signals to the frozen native inputs or establish wider-domain
qualification.

Both report modes share one validated input snapshot: hashes describe the
same bytes that were parsed and used. A failure or unavailable observation in
one of the five exploratory cases is retained in a failed subreport while the
full-family mode continues every valid request. The standalone five-case
command retains its original failure semantics. Input-mutation and selected
Rust/native NA controls verify these boundaries.

The independent backward test oracle writes each binary64 odds value exactly
as integer A/B. At each state, remaining red/white weights are exact integers
A*r and B*w. It rounds each nonnegative child product, sum and division down
for the lower endpoint and up for the upper endpoint using explicit 80-digit
Decimal contexts. Exact 0/1 terminal indicators and whole-support outcomes
start an inductive arithmetic enclosure. There is no probability cutoff,
complement reconstruction or renormalization. Exceptional numeric states
fail; an upper endpoint slightly above one is retained rather than silently
clipped. The enclosure relies on correctly rounded Decimal operations and is
not formal verification of the interpreter or an all-domain proof of the Rust
implementation. See the [Python Decimal documentation][decimal-arithmetic].

BH is coordinatewise monotone: the adjusted value for term i is the minimum
over k of n*max(p_i,p_(k))/k, capped at one. Sorting each complete endpoint
family separately therefore bounds every original row despite rank
uncertainty. The calculation retains separate GO and Reactome denominators.
It tests actual Rust p/FDR against the unchanged absolute-OR-relative 1e-12
criterion over the entire enclosure and requires an unambiguous exact decision
at the original binary64 0.05 threshold. An interval crossing that threshold
is held. Native requested-1e-16 comparisons and their full denominators remain
visible; they do not determine whether the mathematical comparison passes.

Bounds are frozen before execution: 1000 draws, 200000 state updates per
request, 50000000 aggregate updates, 80 digits and a maximum interval width
of 1e-60. Exact rational ordered-draw paths, a large central hypergeometric
sum, extreme binary64 odds, BH ties/permutations/overlapping ranks and injected
failure controls test these bounds independently. Native-error and missing-Rust
rows retain the complete family. The existing five-case 80/120-digit stability
report remains explicitly uncertified and exploratory.

A passing complete-fixture comparison qualifies only that bounded mathematical
comparison. The report always retains acceptance=false,
standalone_native_replacement_qualified=false and scientific_admission=false.
It does not make the default native approximation equivalent to an exact
inclusive tail, change the original 120 retained native residuals or
authorize a production backend switch. Wider supported-domain, independent
platform, shadow, resource and scientific gates remain separate.

[decimal-arithmetic]: https://docs.python.org/3/library/decimal.html

## Bounded invented known-truth experiment

The existing qualifier has a separate mode:

    qualify_enrichment --known-truth EXCHANGE_DIR

Its input is generated by the separate native experiment helper in the
existing pinned P1 container:

    Rscript --vanilla scripts/tests/meth_enrichment_known_truth.R \
      --known-truth OUTPUT_DIR

The original GO/Reactome exporter remains byte-for-byte unchanged, preserving
its historical source binding, numerical exports, native residuals and receipts.
The new experiment records its own helper/launcher source hashes and does not
accept real cohort data.

The prospectively fixed design has nine cells and 3,072 planned trials on
128 gene labels: five complete-null cells with 512 trials each, and four
weak/strong-effect and threshold/top-five-percent cells with 128 trials each.
Four invented mappings vary private-probe count and one four-gene shared
probe per block. The native flattener must verify all intended relationships.
Every planned case and all eleven named set outcomes are retained, including
native errors and budget-limited nonexecution.

The original native `gsameth` supplies the sole primary statistical experiment.
Seven simultaneous exact-binomial endpoints assess the five complete-null
family risks and two strong-target powers. Their tail alpha is 0.05/14; the
null-risk ceiling is explicitly the practical tolerance 0.075, and the strong
power floor is 0.80. Missing outcomes widen bounds in both directions and
prevent support. Weak effects and paired comparisons are separate descriptive
results. The Rust native-tail receiver is assessed for concordance; the
standalone recurrence is secondary and remains unqualified for replacement.

The R work has a 540-second internal budget and a 600-second outer deadline.
A complete planned ledger is not a claim that every computation ran. A bounded
experiment may report support, falsification or uncertainty while retaining
scientific admission, performance acceptance and production-default changes as
false. Read the current T07 plan and actual source-bound hosted receipt before
interpreting a result beyond this invented design.

### Disjoint execution of the same fixed cases

The native helper also accepts a fixed batch index from zero through seven:

    Rscript --vanilla scripts/tests/meth_enrichment_known_truth.R \
      --known-truth-batch INDEX OUTPUT_DIR

Ownership is `(replicate - 1) % 8`: each batch has 384 cases and
4,224 set outcomes. The full original plan, stream table, mappings and interval
lookup remain unchanged. Each case uses its original global random stream,
and paired selectors remain together. Batch-local reseeding and case
renumbering are not supported.

The fixed Python batch assembler validates the complete current-run collection,
actual source and artifact identities, native/static closure, counters and
exact case ownership. It keeps all raw batch inputs and creates a new derived
exchange in global canonical order, preserving native row text. The derivation
receipt identifies the original manifests and actual assembler source.
Run the existing Rust `--known-truth` mode once on that assembled exchange.
The hosted step bounds assembly and Rust receiving together at 180 seconds;
the scientific receiver is unchanged.

Missing or invalid batches prevent assembly. Explicit native errors or
`budget_not_run` cases inside valid batches retain the existing full-denominator
and worst-case interpretation. Each R invocation still has the 540-second
internal budget and 600-second outer deadline. A complete run need not establish
statistical support.

The earlier partial attempts are retained separately. They repeat the same
fixed case identities and must not be pooled as additional independent trials.
Batch execution changes work distribution, not the native method, statistical
family, original 1e-12 tolerance or qualification/admission boundary.
