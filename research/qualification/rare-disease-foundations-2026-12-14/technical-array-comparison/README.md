# Complete public technical-array comparison

This record measures two fixed established GM12878 cell-line arrays through
unchanged pinned C and R reference functions and the existing Rust engine.
Every original input and complete stage output remains private under
`artifacts/`. Only source-use records, aggregate results, commands and hashes
are retained here. The arrays are technical references from distinct source
collections, not independent donors or a disease comparison.

## Frozen inputs and criteria

The [primary contract](contract.json), SHA-256
`7ab5ae05137517baa75ce3595d76e963141d6c168b5afed79fb1f6c6ca3ee302`,
fixes both complete platforms and six stages: raw, Q, QC, QCD, QCDP and
QCDPB. Source use, acquisition, complete gzip integrity and named annotation
identity are in the [source audit](../platform-fixture-source-audit.json).

EPIC uses minfiDataEPIC's NA12878.1 pair, barcode `200144450018`, from
immutable source revision `05b85ec1fbe9dc030296a01754a09cfb3a62eea4`.
EPICv2 uses public GEO sample GSM7139627, barcode `206909630040`.
The audit distinguishes pre-acquisition Git object pins from SHA-256 values
measured on first receipt; it does not invent a provider checksum.

The full row spaces contain 866,553 and 937,690 probes. Every stage checks
literal IDs and ordering, five numerical fields, channels, missingness and
binary masks. Rust-only flags are retained separately. Raw/Q/QC require
exact binary64 equality. Later numerical fields require absolute error at
most `1e-12` or relative error at most `1e-12`, with relative error defined
as `abs(a-b)/max(abs(a),abs(b))`; paired zeros have zero relative error.
Every unequal NA position or discrete value fails the corresponding parity
claim. Missing, duplicated, reordered or extra rows reject the receipt.

The first C/R and C/Rust comparisons remain primary. Before numerical
comparison, independent source review exposed the EPIC C address-lookup
issue below. A [separately frozen supplement](supplementary-pair-contract.json)
adds R/Rust for both full arrays and every stage with identical criteria.
It cannot replace or rescue failed primary results. No input, denominator,
numeric method or tolerance was changed in response to outcomes.

## Actual implementations and runtime

The C adapter calls public APIs from unchanged SeSAMe
`f6713747181764e0b7a97b64c3c0d52ab9d82703`, with YAME
`e1e7b38e9f3b67981a78b1116e7312864677d69d`. It links the actual built
objects using `yame-config --libs`. The [C execution](c-execution.json)
binds the complete command, linked objects, binary, inputs and all outputs.
No upstream implementation or local reference binary is redistributed.

The R adapter executes ten unchanged source files at
`8b1fcfaed89b28e0def8b031a81611a0a770053c`. A narrow local annotation-cache
adapter supplies every pinned mask track; full probe identity is verified
before native mask selection. This is source-function execution, not an
installed full sesame package or a separately published sesameData object.
The [EPIC](r-epic-execution.json) and [EPICv2](r-epicv2-execution.json)
receipts bind the independent original reader, sources, runtime and outputs.

The R environment reuses all 111 historical package builds, with no solver
or version changes. The [exact lock](r-runtime-explicit.txt),
[runtime receipt](r-runtime-receipt.json) and
[actual archive/installation audit](r-runtime-audit.json) record the
identities. R is 4.5.2; the existing dplyr binary's warning that it was built
under R 4.5.3 is retained. The pinned preprocessCore 1.72.0 source was built
with `--disable-threading` into a separate private library. Both OpenBLAS
and OpenMP were limited to one thread.

The Rust example uses the existing IDAT parser, paired-address validation,
manifest, extraction and public stage methods. Both internal barcodes must
match the declared barcode before output creation. The
[Rust execution](rust-execution.json) binds its binary and all source/input
and stage-file hashes. Its D/P/B pools, transforms and derived beta formula
are unchanged; the exporter does not compensate for reference differences.

After compatible PR #268 landed, the
[current-main Rust replay](rust-current-main-execution.json) rebuilt against
`e777a1ceee6973081394f72423eabaff21bd8f6b`. All 14 output identities,
including the 12 complete stage tables, match the original execution.
The replay binds the changed library source and new executable; it does
not relabel the original binary as current. The
[base reconciliation](current-base-reconciliation.json) preserves the
external guard repairs and the original failed qualification evidence.

All methods use no bead filtering, default channel inference, nonlinear
dye correction, detection threshold 0.05 and noob offset 15. The C/R paths
combine negative controls and retain their native background-mask policy.
Detection probabilities are evaluated on QCD and retained through P and B.
Source controls and negative rows remain visible; no invented control
annotation is attached to the R signal object.

## Measured results

The [complete aggregate receipt](receipt.json) validates all 36 stage files,
2,669,456,043 output bytes and every original platform row. The
[receiver execution](receiver-execution.json) binds the actual command,
contracts, source, tests and output. Producer execution remains separately
bound above. The two primary pairs have nine passing and fifteen held
platform-stage comparisons; the supplementary pair has six passing and
six held comparisons.

The original R and receiver attempts did not enforce a process deadline.
Their receipts remain unchanged. Separate
[EPIC](r-epic-bounded-execution.json),
[EPICv2](r-epicv2-bounded-execution.json) and
[receiver](receiver-bounded-execution.json) replays actually enforced a
900-second subprocess limit. They completed in 88.57, 115.51 and 276.30
seconds respectively. All 46 R export identities and the aggregate receipt
are byte-identical to the original attempts. These are elapsed times for
the declared private runtime, not comparative backend benchmarks.

| Platform | Pair | raw, Q, QC | QCD onward |
| --- | --- | --- | --- |
| EPIC | C/R | Held | Held |
| EPIC | C/Rust | Held | Held |
| EPIC | R/Rust supplement | Exact pass | Held |
| EPICv2 | C/R | Exact pass | Pass |
| EPICv2 | C/Rust | Exact pass | Held |
| EPICv2 | R/Rust supplement | Exact pass | Held |

Here “QCD onward” includes QCD, QCDP and QCDPB separately. These are complete
fixture-specific results, not universal platform or production acceptance.
The original EPIC C lookup failure is propagated and counted rather than
removed. EPICv2 C/R has zero missingness, channel or mask disagreements at
all six stages. Its largest post-D absolute M/U error is approximately
`4.55e-12`, with relative error approximately `5.11e-15`; the unchanged
absolute-or-relative rule accepts this. Final beta differences are below
`7e-16`.

The supplementary R/Rust comparison isolates the existing Rust method
limitations. Raw, Q and QC pass exactly on all 1,804,243 original probe rows.
At QCD, maximum beta differences are approximately 0.10647 for EPIC and
0.30059 for EPICv2. At both P and B, EPIC and EPICv2 retain 6,628 and
1,361 mask disagreements, respectively. Missing beta positions also differ
and remain counted.
The D/P/B distributions, background selection and derived-beta semantics
therefore remain unqualified as replacements. No rounded threshold, common
intersection or selected subset converts these findings to a pass.

The existing qualified specialist route remains available within its own
accepted scope. These results support EPICv2 C/R equivalence on this fixture
and Rust's earlier stages on both fixtures; they do not promote the entire
new C or Rust pipeline. Real mapping/build provenance, named production
M-value ingestion, downstream fits and scientific admission retain their
own conditions.

## Native C lookup limitation

Independent review found an open major upstream reference issue. The EPIC
IDAT axis has 1,052,641 unique addresses and 10,150 descending adjacent
pairs. Every required manifest address is present. However, C uses binary
search while preserving the original address order. An independent replay
of its exact search control flow predicts 23,646 falsely missing probe rows,
matching the actual C status exactly. The public API neither documents nor
enforces this ordering precondition and exposes no canonicalization helper.

EPICv2 is strictly ascending and has two genuinely missing manifest rows.
Those rows remain in every denominator. R reports their raw missing signals
separately from Q masks; P subsequently masks them.

The original C input, source, outputs and failure remain unchanged. This
diagnostic package does not sort the original files, repair the upstream
algorithm, select a more convenient fixture or promote EPIC C as a
qualified default. The [independent review](../review-technical-references.json)
records the exact source and search evidence. Integration of an honest
diagnostic does not close its upstream qualification finding.

## Reproduction and receiving

First acquire only the exact source objects listed in the source audit and
verify all contract byte counts and hashes. Rebuild the exact clean C/YAME
checkout, the prescribed Rust example and the isolated R environment. The
retained execution receipts provide complete actual argument vectors and
environment variables. Every producer requires a new output directory.

Compile the native adapter against the unchanged native objects. The R
adapter takes `PLATFORM GREEN RED ORDERING MASK_TSV R_SOURCE OUTPUT`.
The Rust example takes `PLATFORM ORDERING Q GREEN RED BARCODE OUTPUT`.
Use the complete native mask-track table for R and the exact full-ID Q
vector for Rust. Both derived inputs are bound in the source audit.

Arrange complete producer outputs as `C/PLATFORM/STAGE.tsv`,
`R/PLATFORM/STAGE.tsv` and `Rust/PLATFORM/STAGE.tsv`. For a fresh receiver
invocation from the repository root:

```sh
timeout 900s tools/hf-release/.venv/bin/python \
  scripts/qualify_technical_arrays.py \
  --input-root "$TECHNICAL_INPUTS" \
  --c-root "$TECHNICAL_OUTPUTS/C" \
  --r-root "$TECHNICAL_OUTPUTS/R" \
  --rust-root "$TECHNICAL_OUTPUTS/Rust" \
  --output artifacts/verification/technical-array-new-receipt.json
```

Set those task-specific paths to the verified inputs and private exports.
The receiver does not execute producers. Its zero exit status means that
complete, valid diagnostic output was received; each pair and stage has a
separate parity result. A numerical failure cannot become an acceptance
merely because the diagnostic ran successfully. Producer execution/source
binding is retained in the separate receipts above.

No clinical deployment, participant admission, biological replication,
new effect estimation, frozen N1/N2 change or default backend replacement
is implied by these engineering results.
