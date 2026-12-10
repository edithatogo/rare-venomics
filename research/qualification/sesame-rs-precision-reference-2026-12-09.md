# SRS-14/15 — independent weighted and uncertainty known answers

9 December 2026. Bounded consumer-led reference preparation for the [SeSAMe.rs
roadmap](../sesame-rs-roadmap.md) and existing [limma numerical
ownership](../repository-integration.md). The named-v1 producer is unweighted.
LM05, not an Atlas solver or a replacement of LM02, owns an eventual separately
versioned weighted method and R parity. Existing limma PR #9 retains near-zero
qualification; no competing producer edits. The purpose here is to freeze
independent elementary known answers and falsification examples before
implementing any weighted/uncertainty model.

## Actual exact-arithmetic tests

[Machine-readable receipt](sesame-rs-precision-reference-2026-12-09.json) pins
the locally executed source and test bytes. The test-first local missing-module
failure and subsequent eight green tests are actual observations (Python 3.13.5,
standard-library Fraction). Reproduce with:

```sh
python -m unittest discover -s scripts/tests -p test_precision_reference.py -v
```

The finite rational two-group oracle uses weighted group means,
positive-observation df, exact residual sums and direct case-coefficient
variance, independently checking both weighted residual normal-equation
conditions. It is not a general numerical implementation. Heterogeneous weights
(1,2,0,3,1,2) yield effect 7/2, df 3, residual variance 91/6 and ordinary case
coefficient variance 91/12. Zero weight matches actual exclusion, not observed
zero. Equal weights yield 8/3, df 4; scaling all weights by four preserves the
ordinary effect and its variance while changing the residual and unscaled
components. Prespecified tiny signed contrasts +/- 2^-40 remain exactly nonzero;
exact zero is separate. Test invalid
shape/group/negative-weight/nonestimable/no-df cases. The first supported finite
rational fixture does not establish NA/Inf/float tolerance, full weighted
QR/rank/pivot/contrasts, moderated variances, tails or global BH acceptance.

A direct [R reference script](../../scripts/tests/srs15_weighted_reference.R) is
staged for the existing canonical producer environment (R 4.5.0, limma 3.68.5,
statmod 1.5.2; see limma-rust tests-validation/FRESH_REFERENCE.md and its pinned
archives). It exports ordinary weighted coefficients, residual df, residual and
unscaled/ordinary variances from lmFit using the actual observation-level weight
matrix. Use a direct binary case coefficient to avoid conflating weighted
contrast covariance approximation with ordinary WLS. No actual R or native
weighted fit executed locally. Next producer gate: run this exact reference,
compare all outputs and independently qualify weighted rank, zero/nonfinite
policy, signed near-zero, weights/axis provenance, covariance and
contrast-specific SE, then global eBayes/BH under a prospectively versioned LM05
contract. Preserve v1 and earlier failed near-zero criteria. Do not change
tolerances from these tiny examples.

## Bayesian falsification fixture

For an invented Gaussian measurement of 4 with known variance 1/4, prior N(0,1)
gives posterior mean 16/5 and variance 1/5. A stronger N(0,1/16) prior gives
mean 4/5 and variance 1/20 despite exactly the same observed measurement
precision. Higher posterior precision can accompany much greater suppression of
an unusual signal. This is a concrete counterexample to automatically supplying
inverse posterior variance as a limma precision weight. The second toy verifies
two technical repeats estimate a single latent quantity (mean 7/4, variance
1/4), not independent biological observations. Invalid prior/variance/shape
examples reject.

This is an analytic test reference on invented M-scale values only, not a chosen
fluorescence likelihood or calibration. Preserve observed raw/corrected signals,
detection, structural-loss and missingness status; do not overwrite observations
or admit a prior-derived/imputed value. Separately identify technical variance
and biological residual variation, independently calibrate any proposed relative
precision on the receiving scale using admissible technical
repeats/control/known-truth evidence, account for shared uncertainty and assess
rare-effect shrinkage, coverage, false positives, FDR and abstention. Keep
observed-only unweighted primary, version separate weighted/uncertainty
sensitivity arms. VI, robust priors, full likelihood and optional acceleration
require actual justified consumer and validated method. No new runtime
dependency, GPU, clinical data, publication, scientific admission or N1 freeze.

Local Rust/R and full pinned tooling unavailable. Actual hosted Strict, native
hook, provider checks and independent exact-head review remain necessary. Reuse
existing T07/T04 and LM05 work; no change to active readiness graph or producer
pin.
