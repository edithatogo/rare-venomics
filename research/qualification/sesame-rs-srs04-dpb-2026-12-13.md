# SeSAMe.rs SRS-04 D, P, and B preprocessing qualification

Date: 13 December 2026 (Australia/Brisbane). Bounded CPU-only extension of
`tools/sesame-rs/crates/meth-preprocess` implementing Stage D (linear and
nonlinear dye-bias correction), Stage P (`pOOBAH` empirical OOB detection
p-values and monotonic masking), Stage B (`noob` normal-exponential OOB
background subtraction), and derived beta/M-value views.

## Boundaries

- `#![forbid(unsafe_code)]`; zero new dependencies in `Cargo.lock`.
- Raw `u16` intensities (`mg`, `mr`, `ug`, `ur`) remain immutable.
- Qualified against analytical synthetic fixtures; full C/R SeSAMe parity
  on real IDAT cohorts remains separate.
