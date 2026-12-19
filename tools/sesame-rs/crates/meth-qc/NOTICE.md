# meth-qc provenance and licence

Copyright (C) 2026 Rare-Venomics contributors.

## MethylAid-derived method

The HM450 summary, native detection and input-boundary semantics in this crate
were adapted on 19 December 2026 from MethylAid 1.44.0, revision
`b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2`. This is a modified Rust
implementation with checked inputs and separately bounded qualification. It is
not the original MethylAid package and does not claim all of its supported
platforms, plotting, parallel execution, or scientific uses.

The upstream [DESCRIPTION][description] identifies Maarten van Iterson as
author/creator, with Elmar Tobi, Roderick Slieker, Wouter den Hollander,
Rene Luijk and Bas Heijmans as contributors, and declares GPL (>= 2).
The original `detectionP` in `R/util.R` is itself identified upstream as taken
from minfi, with missing-value and singleton-matrix adjustments. Its exact
Git blob is `1b7b3c32c699c8d6ed06dc07bde30244db9eeddc`; SHA-256
`b827cb54b4206406976252c590e47f5dbdb7bc373c4c57df60a2bb74dedcaeca`.

Other method references are `R/summarizedData.R` (`as.background`),
`R/filterControlPlots.R` (`rotateData`), `R/util.R` (`prepareData`),
`R/summarization.R` (`summarizeWholeBunch`/`DPfreq`),
`R/summarizeControls.R` (native control and M/U median extraction) and
`R/replaceZeros.R` (recorded zero to NA). Their Git blobs and content hashes
are frozen in [array-v1][array-contract]. The already received
[summary-v1 contract][summary-contract], its fixture and its original oracle
remain unchanged.

## R normal CDF adaptation

`src/normal.rs` adapts only the finite lower-CDF, non-logarithmic path of
R 4.5.2 `src/nmath/pnorm.c`, retaining the original coefficient literals and
operation order. Unused upper-tail/logarithmic paths are omitted. The
MethylAid detection caller deliberately evaluates `1 - lower_cdf`, including
native cancellation to zero, rather than introducing a different tail
algorithm. Degenerate zero dispersion is handled by the native R equality
rule before standardisation.

Original notices retained in that source:

- Copyright (C) 2000–2024 The R Core Team.
- Copyright (C) 2003 The R Foundation.
- Copyright (C) 1998 Ross Ihaka.

R source revision:
[`de4b0ef2fe1c5e4ff2ef7e53c9d56550e7dfadb1`][pnorm], the
31 October 2025 preparation of release 4.5.2 (SVN r88974). Its `VERSION`
file is exactly `4.5.2\n`, Git blob
`6cedcff630852f1fd2ebf2dd81bb6a2603d7a2cf`.
The `pnorm.c` Git blob is
`8006fd6df425521cee5e95d8d88d68de789ba387`; SHA-256
`01d86add6dd5c272852559603f11ae504533c2b4a798d2be5cc88027e7a4c873`.

The two mathematical constants also retain the exact decimal values from
`src/include/Rmath.h0.in` at that release, Git blob
`391a9b30463b351db6caa799e18fc8717adb8488`, SHA-256
`40732d9fcc2e069b9824eb0a66a8fb8f02f25cd14c7308930345a43baccbf5ed`.
That upstream header identifies the R Core Team (1998–2025) and R Foundation
(2004) and LGPL-2.1-or-later. Only two mathematical constant values are
retained here; no declarations, executable code or header body is copied.

This matches the actual pinned native runtime R 4.5.2 (2025-10-31), rather than
an unverified current implementation. The oracle requires that exact R
version, MethylAid 1.44.0, minfi 1.56.0, matrixStats 1.6.0, Bioconductor 3.22
and the HM450 manifest 0.4.0, and records the installed original function-body
hashes and session information. The R source grants GPL version 2 or any
later version. The adaptation date is 19 December 2026. The upstream
approximation attributes its mathematical lineage to W. J. Cody's rational
Chebyshev approximations and SPECFUN; see the original source for that
bibliography.

## Feature-qualified distribution

The crate's own source, tests, examples and oracle drivers are
**GPL-2.0-or-later**. They may be redistributed and modified under GNU GPL
version 2 or, at the recipient's option, any later version. They are provided
without warranty, including merchantability or fitness for a particular
purpose. [LICENSE](LICENSE) preserves the GPLv2 text for the numerical core.

The **default/no-default-features numerical core** has no Cargo dependencies.
The optional **`idat` feature** links the existing `meth-io` and
`meth-types` Apache-2.0 crates and their established compression dependency
closure. For a combined executable using that feature, this project
explicitly elects **GPL version 3 or any later compatible version** for its
GPL-covered components. Such a combined distribution is **not represented as
GPLv2-only compatible**. The original Apache and other permissive components
retain their notices and applicable terms; this election does not relicense
their source.

[LICENSE-GPL-3.0-or-later](LICENSE-GPL-3.0-or-later) contains the complete
GPLv3 text copied unchanged from SPDX's canonical licence-text catalogue,
revision `8ef412df51e71cd92dafdf837676973375627222`,
Git blob `f6cdd22a6c1fbc887e08a215cb4beb3c47048041`,
SHA-256 `fb981668c18a279e285fc4d83fba1e836cc84dd4daa73c9697d3cfd2d8aca6e0`.
The root distribution inventory must include both GPL texts, this notice,
the original Apache notices, the exact feature-qualified dependency closure,
and corresponding source/build instructions for any conveyed binary.
`publish = false` prevents accidental registry publication; the optional
fixture executable is a hosted qualification tool, not a new production
consumer.

The current lockfile closure to review for `idat` is `meth-io 0.1.0`,
`meth-types 0.1.0`, `flate2 1.1.11`, `crc32fast 1.5.0`,
`cfg-if 1.0.4`, `miniz_oxide 0.9.1`, `adler2 2.0.1` and
`simd-adler32 0.3.8`. No dependency version is added or upgraded by this
feature. Exact package licence selections and source checksums belong to the
receiving repository inventory; do not infer them from the name of this crate.

No GPL source is copied into the existing Apache crates. The original native
R oracle remains a separate reference process, but process separation alone
is not asserted to resolve licensing of an arbitrary future combination.
Array annotations and original public technical input retain their own
terms. Their full data and per-locus outputs are not redistributed as CI
artifacts by this oracle.

[description]: https://github.com/bioc/MethylAid/blob/b29b80381bc6eb01edb77bb9ab9e4ba3c4edd6a2/DESCRIPTION
[pnorm]: https://github.com/wch/r-source/blob/de4b0ef2fe1c5e4ff2ef7e53c9d56550e7dfadb1/src/nmath/pnorm.c
[summary-contract]: ../../../../research/contracts/meth-qc-summary-v1.json
[array-contract]: ../../../../research/contracts/meth-qc-array-v1.json
