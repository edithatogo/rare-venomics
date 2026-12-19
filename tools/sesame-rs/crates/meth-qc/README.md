# meth-qc

Checked HM450 MU, OP, BS, HC and DP scalars and exact reference flags from
native MethylAid intermediates. The Cargo package is `meth-qc`; its Rust
import is `meth_qc`. This internal crate has no dependencies, performs no
heap allocation in its numerical function and uses one CPU thread.

## Implemented boundary

Supply one assay's two positive finite native M/U medians, twelve selected
raw control intensities and the complete native detection-probability vector.
The fixed arrays name the exact control channels and subtypes. The core takes
log2 itself, computes the five summaries and applies the existing HM450
thresholds. It rejects empty detection universes, invalid probabilities and
nonpositive/nonfinite intensities. Missing detection values are explicit
`None`, remain in the denominator and do not pass. Probability equality at
0.01 fails detection; metric equality at its reference threshold is flagged.

The input medians still come from native `preprocessRaw` plus
`colMedians(..., na.rm=TRUE)`. Native raw-zero replacement, address joins,
manifest selection and the negative-control median/MAD detection estimator
remain upstream. A pOOBAH vector does not satisfy this method contract.
The core accepts one assay, so it cannot establish sample identity or verify a
control manifest. A future receiving adapter must reuse the existing named
axis and IDAT contracts and prove those joins.

This is an actual numerical summary implementation, with its scope frozen in
[the QC contract][contract]. It does not replace the existing native consumer.
Synthetic parity does not establish full MethylAid equivalence, a performance
gain, sample admission or scientific admission. The remaining implementation
and maturity gates stay in [the migration programme][programme].

## Hosted qualification

Run these commands on the approved GitHub-hosted runner, after the integrator
adds this crate to the workspace and its lockfile:

```sh
cargo test --locked --manifest-path tools/sesame-rs/Cargo.toml -p meth-qc
cargo run --locked --release --manifest-path tools/sesame-rs/Cargo.toml \
  -p meth-qc --example summary_fixture > artifacts/meth-qc/rust-summary.tsv
```

The example compiles the invented TSV fixture with `include_str!`. It accepts
no input arguments and writes deterministic TSV to stdout. Its eight columns
are assay ID, metric, value, reference threshold, flag, total loci, passing
loci and missing loci. Assays retain fixture order; each has MU/OP/BS/HC/DP
order. Values and thresholds use scientific notation with 17 decimal places.

In the pinned native reference container, with the repository root as the
working directory and MethylAid 1.44.0/minfi 1.56.0 already installed:

```sh
Rscript --vanilla \
  tools/sesame-rs/crates/meth-qc/tests/native_summary_oracle.R \
  tools/sesame-rs/crates/meth-qc/tests/fixtures/hm450-summary-v1.tsv \
  artifacts/meth-qc/rust-summary.tsv artifacts/meth-qc
```

The native driver constructs original MethylAid objects from the same invented
inputs and calls its original `prepareData`, `updateObject` and
`as.background` methods. It reuses the native receiving thresholds and flags.
It preserves native output and per-field comparisons before the final gate:
absolute scalar error at most 1e-12; exact flags, thresholds, counts, names,
order and family. No tolerance may turn a decision mismatch into a pass.

Keep the fixture, source revision, compiler, native package versions,
container digest, input/output hashes and actual exit status with each
receipt. Unit tests cover independent powers-of-two answers, adjacent
floating-point decisions, all-missing and malformed inputs, control
permutations, common scaling and intensity extremes. These bounded tests are
not a claim of fuzzing, broad portability or mature production qualification.

For a process-level harness canary, build once and invoke
`tools/sesame-rs/target/release/examples/summary_fixture` directly. The scope
includes process startup, parsing the compiled fixture and TSV emission.
An identical-command A/A comparison qualifies harness behaviour only.
A future hot-loop benchmark requires an actual measured question; do not
interpret this tiny fixture as an IDAT pipeline speedup.

## Licence and distribution boundary

This crate explicitly uses GPL-2.0-or-later, including its Rust source,
example, invented fixtures and oracle driver. It does not inherit the
workspace's Apache declaration. [NOTICE.md](NOTICE.md) records the exact
MethylAid source and adaptation; [LICENSE](LICENSE) contains the GPL text.
`publish = false` prevents accidental registry publication.

The standalone crate currently links only the Rust standard library. There
is no dependency from the existing Apache crates onto this crate and no new
combined production executable. Any future linking/distribution change must
review its complete licence closure and notices at that receiving boundary.
The retained native method and annotation dependencies keep their own terms.

[contract]: ../../../../research/contracts/meth-qc-summary-v1.json
[programme]: ../../../../research/rust-migration-programme.md
