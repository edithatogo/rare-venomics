# meth-qc

Native MethylAid negative-control detection, HM450 M/U and control summaries,
and exact reference flags behind bounded Rust interfaces. The Cargo package
is `meth-qc`; the Rust import is `meth_qc`. Default features are empty.
The numerical core uses the Rust standard library; the optional `idat`
feature reuses the existing `meth-io` reader and `meth-types` axes.

## Preserved summary API

`summarize_hm450` accepts one assay's two positive finite raw M/U medians,
twelve selected raw controls and the complete native detection vector. It
takes log2 once, returns MU/OP/BS/HC/DP, and applies exact HM450 thresholds.
Its [summary-v1 contract][summary-contract], invented fixture and original
native oracle remain byte-for-byte unchanged. The existing native consumer
continues to define production behaviour.

Missing detection values are `None`, remain in the denominator and never
pass. A probability equal to 0.01 fails detection; a diagnostic equal to its
reference threshold is flagged. Invalid supplied probabilities, empty locus
universes and nonpositive/nonfinite required scalar inputs are errors.
The function remains allocation-free and uses one thread.

## Native detection

`detection::detect_native` accepts the complete ordered signal universe
and aligned green/red negative-control values. Raw signals are `Option<u16>`,
matching the reused IDAT reader's integer mean intensities. The function
reproduces the native method:

1. Recorded zero and absent intermediate values become missing.
2. Each negative-control channel independently removes missing values,
   computes its median and computes MAD with the native constant 1.4826.
3. Type-I signals use twice their channel's location and dispersion. Type-II
   signals use the sum of red/green locations and the sum of their dispersions.
4. Detection is the literal `1 - pnorm` used by MethylAid. The internal
   lower-CDF adaptation preserves R 4.5.2 coefficient literals and arithmetic.
   An upper-tail replacement would change native rounding to zero.
5. A zero MAD has R's degenerate-distribution behaviour: intensity equal to
   the mean has p = 0 after subtraction. Missing required signals or an
   all-missing required background produce missing p, never a fabricated pass.

The return value includes every locus, explicit background location/scale,
present/missing control counts, and total/passing/missing locus counts.
Probability values are never substituted from SeSAMe pOOBAH. The complete
native manifest is the denominator; neither eligible-analysis loci nor
detected-only loci can replace it.

The default numerical boundary does not authenticate addresses, assay labels
or annotation provenance. It accepts empty negative-control vectors as an
all-missing background, consistent with a numerical intermediate containing
no observations. The IDAT adapter requires a nonempty authenticated negative
control selection and complete required address joins.

## Optional IDAT and batch boundary

With `--features idat`, `array::Hm450ArrayLayout` combines a complete
`meth_io::ProbeManifest` with native control annotations. It verifies unique
nonzero control addresses, full probe mappings, selected native subtype
cardinalities, declared method channel roles and unambiguous control labels.
It does not infer that an arbitrary manifest is HM450 from those properties.

A control annotation's `Color` field is not this channel-role declaration.
The original MethylAid `as.background` method chooses `IntGrn` or `IntRed`
from `Type` and `ExtendedType`: NP C/G and BS C1/C2/C3 use green; NP A/T
and BS C4/C5/C6 use red; HYB High/Low use green. The reference exporter
derives those roles explicitly, declares both channels for negative controls
and leaves unselected controls unspecified. The Rust adapter independently
checks selected roles against those native subtype rules.

The hosted oracle retains a bounded original-colour/type/role inventory and
the hash of the full original control annotation. Full annotation rows remain
temporary. Changing annotation colours must not alter the selected roles;
missing, repeated or ambiguous subtypes and an incorrect declared role fail.
This corrects the receiving failure in run 50468413589, where annotation
colours had been mistaken for assay channels. It does not relax the selected
control channel checks or replace the native numerical method.

`receive_hm450` uses the existing reader and signal assembler. Paired
ordered address bytes and optional barcode metadata must agree. Required
probe, negative-control and selected summary-control addresses must exist.
Unused control annotations absent from observations are permitted, as in
native `summarizeControls` intersection. Recorded zeros, missing addresses
and malformed annotation remain different cases. Zero M/U values are omitted
from their native medians; all-missing M or U and zero selected scalar controls
are explicit receiver errors. Native MethylAid does not apply a bead-count
mask here, so this adapter does not introduce one.

The result retains all ordered raw M/U pairs, all detection probabilities and
backgrounds, native raw control values, M/U medians and five scalar summaries.
The raw signals retain recorded zeros; the oracle's comparison export maps
those zeros to native missing values. Separate raw observations are not
overwritten with corrected values.

`receive_hm450_batch` validates the complete exact feature and assay axes
through `meth-types` and returns an atomic batch. Blank or duplicate assay IDs,
unequal pair/assay counts, mismatched channel pairs and failed required inputs
reject the batch. Identifiers are not sorted, normalized or relabelled.
A method to collect probabilities in column-major order explicitly allocates
a new vector; individual assay columns can be borrowed without that copy.
Barcode equality and named axes do not establish patient identity or sample
independence.

Explicit limits are 1,500,000 loci per assay, 65,536 control annotations,
16 assays and 8,000,000 cells per batch. Detection uses
O(loci + controls log controls) time and O(loci + controls) storage. The
adapter also inherits the reader's byte/directory/record limits and its full
raw signal extraction costs. These are engineering bounds, not accepted
platform sizes or performance targets.

## Hosted qualification

All execution belongs on the approved free public GitHub Actions runner.
No local repository clone, dataset copy, test run or formatting run is required.

The receiving workflow must exercise the default/no-default/idat matrix,
its normal formatting and Clippy gates, and the pre-existing summary oracle:

```sh
cargo +1.95.0 test --locked --manifest-path tools/sesame-rs/Cargo.toml \
  -p meth-qc
cargo +1.95.0 test --locked --manifest-path tools/sesame-rs/Cargo.toml \
  -p meth-qc --no-default-features
cargo +1.95.0 test --locked --manifest-path tools/sesame-rs/Cargo.toml \
  -p meth-qc --features idat
cargo +1.95.0 clippy --locked --manifest-path tools/sesame-rs/Cargo.toml \
  -p meth-qc --all-targets --all-features -- -D warnings
cargo +1.95.0 build --locked --release \
  --manifest-path tools/sesame-rs/Cargo.toml \
  -p meth-qc --features idat --example array_fixture
```

In the existing pinned native container, install the exact received reference
versions: R 4.5.2, Bioconductor 3.22, MethylAid 1.44.0, minfi 1.56.0,
matrixStats 1.6.0 and IlluminaHumanMethylation450kmanifest 0.4.0. Mount the
repository read-only at `/work`, the already approved original technical
pair at `/input`, and an existing writable aggregate-output directory. Run:

```sh
Rscript --vanilla tools/sesame-rs/crates/meth-qc/tests/native_array_oracle.R \
  /input/3999492009_R01C01 \
  /work/tools/sesame-rs/target/release/examples/array_fixture \
  /work/artifacts/meth-qc-array
```

Before numerical comparison, five immutable MethylAid source files are downloaded
into the hosted temporary directory and checked against frozen SHA-256 values.
Eight installed function/method bodies and formals must match the pinned source
definitions. The source bodies are parsed for comparison, not executed as a
replacement numerical implementation. Actual runtime information is retained
even when version qualification fails. Malformed numeric output cannot be
silently coerced into an accepted missing value.

The new oracle has two independent scopes.

- **Invented numerical detection.** Ten named assays, 3,012 loci each and
  all three probe designs exercise zero/missing signals, independently
  missing backgrounds, even medians, zero MAD, a single present control,
  large integer signals, small MAD and threshold neighbourhoods. It calls
  the unchanged original MethylAid `detectionP` body with only annotation
  accessors adapted to those invented addresses. Original native
  `replaceZero`, matrixStats and R pnorm perform the computations.
  Feature, control and assay permutations repeat complete-output comparison.
- **One original HM450 technical input.** The previously qualified public
  IDAT pair is checked against its exact sizes and SHA-256 values. Native
  minfi supplies the full manifest/control exports; original MethylAid
  supplies detection, M/U medians and control summaries. Two named positions
  reuse that single technical input to exercise multi-assay transport; they
  are not independent biological samples. A full manifest/control/assay
  permutation repeats the receiving comparison.

Every probability and raw M/U value is compared, not a sample of loci.
All background values, selected raw controls, medians, scalar diagnostics,
denominators, flags and axes are checked. Continuous detection/summary
tolerance is fixed at absolute 1e-12; integer raw signals, raw control/median
values, thresholds, missingness, identities, order and decisions are exact.
No tolerance converts a decision mismatch into a pass. Failing comparisons,
exit statuses, version information and hashes are recorded before the gate.

The driver deletes its temporary manifest, full probe vectors and candidate
outputs on success or error. Only aggregate comparison/exit receipts,
versions, installed-function hashes and input/output hashes are retained;
failure messages contain no exported per-locus matrix. Keep failed-run
receipts and receiving-tree identities with the successful evidence.

Unit tests add known answers, zero-dispersion equality, all positive u16
signals, seeded permutation/color-exchange/scale invariants, address/control
failures, zero-vs-absent behaviour, resource bounds and atomic distinct-assay
transport. These bounded checks are not an unbounded fuzz campaign.

## Fixture executable and profiling

`array_fixture` is a hosted qualification tool with two explicit modes:

```text
array_fixture detect SIGNALS.tsv NEGATIVES.tsv NEW_OUTPUT_DIRECTORY [--stage-times]
array_fixture array MANIFEST.tsv CONTROLS.tsv PAIRS.tsv NEW_OUTPUT_DIRECTORY
```

The [array-v1 contract][array-contract] specifies exact TSV headers and axes.
The destination must not already exist. Each text input is bounded to
128 MiB, decoded IDAT inputs to 512 MiB in aggregate, and all IDs/rows to
explicit limits. Unknown designs/channels, missing required fields,
duplicate/noncontiguous sample groups and malformed u16 values fail.

Use a fresh destination in a trusted scratch directory with a single
writer. Both modes write and flush every file in a new sibling directory
before renaming it to the requested path. An existing output or staging
path stops the run. On a write failure the command tries to remove only
its own staging directory. An interruption or cleanup failure may leave
that directory behind. Its contents are incomplete and must be ignored.
Retry with a clean scratch location if the staging name is occupied.
This protects the final path during ordinary failures. It assumes that
no other process changes the path and gives no power-loss guarantee.

The detection mode supports fixed invented 10k/100k-locus process benchmarks.
Profile allocation/copies, instructions, time and memory in separately named
diagnostic runs. This process boundary includes parsing, validation, median/
MAD, normal CDF work and full TSV output. The IDAT mode additionally includes
the existing reader and signal assembler. Do not call either process
measurement a pure numerical hot-loop result, and do not derive a pipeline
speedup from the unchanged nine-assay summary-fixture canary.

For a separate diagnostic run, append `--stage-times` to `detect`. The
command writes a TSV to standard output after it commits both files.
Each row gives the assay count, loci per assay, controls per assay, stage
and cumulative elapsed nanoseconds from a single monotonic clock. The
header is `assays`, `loci`, `controls`, `stage`, `elapsed_ns`. The rows
carry no identifiers or measured values.

| Stage | Work since the preceding reading |
| --- | --- |
| `parse_signals` | Read and validate signals from the start of detection mode |
| `join_controls` | Read controls, match assays and verify the ordered axes |
| `detect` | Run the existing detection function on each assay |
| `export` | Write, flush and close both files, then rename their directory |

Subtract consecutive readings for individual spans. Use zero as the
starting offset. Startup, argument parsing, formatting the diagnostic
and final teardown are outside the spans. When using a diagnostic for
profiling, retain its exit status and complete files. Discard timings on any error,
including a write or flush failure on standard output. Such a failure can
leave a complete output directory in place. Use a fresh path for retries.
The default command reads no stage clock and writes no diagnostic.

The hosted check runs the built command in both modes on the invented
10,000-locus input after the timed comparison. It checks silent default
output, the four cumulative readings and refusal to reuse an occupied
directory. It compares both exports byte for byte in runner scratch space.
Only the validated stages TSV is archived from this check. It carries no
credit for speed or allocation improvements.

Before the comparison, record the installed time package, version output
and executable digest. Recheck the files and executable after the runs.
The comparison receipt binds both records even on an allocation regression.
A version banner can report UNKNOWN. Older logs without package provenance
cannot establish the time version from the displayed values alone.

For a nonzero elapsed display the reader checks whether the CPU percentage
is possible at GNU time 1.9's millisecond resolution. The two CPU fields and
the wall time each omit up to nine milliseconds. A displayed zero can
include a submillisecond reading, so the reader checks only the percentage
format in that case. The percentage does not enter the allocation decision.

The sixteen serial GNU time records must fit within the comparison step's
ten-minute limit. The same limit also covers setup, profiling and file
comparisons. The separate command-line check has its own time limit.

Include all new Rust modules, feature selections, Cargo.lock, binary and
contract/fixture identities in the inherited harness source closure.
Keep profiling overhead separate from timing comparisons and retain
allocation/copy visibility controls. Only a measured allocation or compute
bottleneck should justify replacing shared reader code or adding a different
algorithm. Production rollout and rollback remain explicit receiving gates.

### Native screen diagnostics

The existing hosted comparator runs the real singleton
`atlas_qc_methylaid` call on its one approved HM450 technical pair.
A second run measures the same code with local timers. The installed
namespaces and production caller stay unchanged. The test checks five
values, all thresholds, all flags and exact repeat serialization. The
five-row screen stays in temporary storage. Only aggregate timings are
added to the retained evidence.

The 13 rows in `array/singleton-profile.tsv` use seconds. R measures
elapsed time and the current process's user and system CPU time.
`original`, `instrumented` and `serialize` are separate operations.
The five subcalls of `summarizeWholeBunch` and the five subcalls of
`instrumented` are inclusive. Do not add them to their parent. Short
intervals can round to zero. Both runs follow earlier reference work.
The comparison does not measure a cold start or establish a speedup.

Run the invented controls from the repository root with
`Rscript --vanilla tools/sesame-rs/crates/meth-qc/tests/test_profile_screen.R`.
The installed reference comparison requires the existing pinned hosted
job. Do not feed it clinical data.

## Scope and licence

Array-v1 adds executable implementation and qualification; it does not widen
the immutable summary-v1 claim or change the original production consumer.
A successful bounded HM450 run does not establish EPIC/EPICv2 compatibility,
clinical admission, a complete M2–M6 portability/fuzzing programme, or a
measured speedup. Those questions stay visible in the migration programme
with actual receiving evidence required.

Source is GPL-2.0-or-later. The stdlib-only numerical core uses the existing
GPL text. Executables that enable `idat` combine Apache-2.0 dependencies and
explicitly elect a GPLv3-or-later-compatible distribution. They are not
described as GPLv2-only compatible. [NOTICE.md](NOTICE.md) preserves exact
MethylAid/R provenance and the feature-qualified licence closure.
[LICENSE-GPL-3.0-or-later](LICENSE-GPL-3.0-or-later) includes the full GPLv3 text.
`publish = false` remains set.

[summary-contract]: ../../../../research/contracts/meth-qc-summary-v1.json
[array-contract]: ../../../../research/contracts/meth-qc-array-v1.json
