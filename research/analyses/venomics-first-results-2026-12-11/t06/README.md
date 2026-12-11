# T06: finite-deposit donor response benchmark

This analysis asks how consistently the four deposited donor-derived neural
stem-cell contexts respond relative to their own same-time vehicle, and how
sensitive the finite-deposit summaries are to leaving out one donor. The
[N1 contract](n1.json) fixes the complete family before the new effects are
calculated. The [search receipt](n1-searches.json) records actual source and
overlap checks, including failed requests and their bounded interpretation.

## Measurement and units

GSE287744 contains 24 libraries from four source-reported individuals, each
represented in six recorded condition/time cells. The
[original publication](https://doi.org/10.3390/biom15030381) already analysed
these measurements. This is a reproducibility benchmark using the same
observations; it provides no independent biological replication.

The [received design qualification](../../../qualification/venomics-designs-2026-12-11/t06/README.md)
establishes the source-to-library map and preserves the unresolved culture,
relatedness and batch structure. The measured values include fractional
allocations. The [vendor documentation](https://www.strand-ngs.com/FAQ)
describes proportional allocation of multiply mapping reads, but does not
recover every setting used in this experiment.

The consumer keeps the original decimal values and source feature keys. It
uses the total over every deposited feature, then transforms relative allocated
signal as `log2(1 + 1000000 * value / total)`. A single expression-only rule
retains features with at least one relative unit per million in at least four
assays. Each retained feature enters all four same-donor, same-time contrasts.
Distinct source keys sharing a symbol remain distinct.

The output reports mean, median, range, direction counts and leave-one-donor
sensitivity. A sign reversal means that a three-donor mean has the opposite
nonzero direction from the four-donor mean, using the frozen `1e-12` numerical
zero tolerance. These summaries describe the deposit; they are not population
confidence intervals, differential-expression tests or evidence for a causal
mechanism. The four contrasts remain separate. Neither dose rankings nor
cross-time causal effects are estimated.

## Implementation and qualification

The [consumer](../../../../scripts/venomics_t06_results.py) reuses the exact
received source/design qualifier and rank helper. It checks the frozen
manifest, three original input identities, helper identities and caller-supplied
N1 hash before the analysis. Additional unregistered files are ignored.

The [invented-input suite](../../../../scripts/tests/test_venomics_t06_results.py)
checks a separate 70-digit Decimal logarithm oracle, analytical shifts,
numerical nulls, fractional values, the exact filter boundary, column and donor
label invariance, per-library scaling, heterogeneous donor effects, empty
families, malformed inputs, publication boundaries and source/protocol changes.
Actual outcomes and source identities are in [method qualification](method-qualification.json).
Independent review and protected immutable N1 receiving remain separate.

The complete feature family is written to `feature-response.csv`; every
excluded key and its fixed reason is in `excluded-features.csv`. The public
receipt records all source, protocol, code and output hashes. Labelled donor
differences and labelled leave-one-out means are optional private working
outputs, outside the checkout and public artifact collection.

```sh
python scripts/venomics_t06_results.py \
  --source-root /path/to/source-root \
  --public-output /path/to/new/public-results \
  --frozen-protocol-sha256 HASH_OF_RECEIVED_N1
```

`--source-root` denotes the parent containing the `GSE287744/` directory.
The trusted hosted wrapper supplies exactly the three immutable original
objects. No source-supplied analysis script runs. The existing publisher receives
only reviewed eligible outputs after execution and N2 review.

## Interpretation and later questions

Balanced donor blocking does not change these equal-weight contrast means.
The incremental information is observed donor heterogeneity and robustness.
Leave-one-donor-out analysis is sensitivity within four contexts, not external
validation. Unknown culture and condition-aligned batch effects remain plausible
alternative explanations. No inferred genetic susceptibility, natural clinical
envenomation endpoint or treatment efficacy follows from this model.

The other response designs retain their own dispositions: GSE248215 needs its
platform/code-set, control and assay-QC uncertainties resolved for stronger
claims; the selected GSE334138 adjusted comparison is confounded by collection
date and lacks an animal-to-library map; GSE92866 addresses a separate allergy
immunotherapy question. None is silently pooled with GSE287744.

N2 will retain the complete effects, nulls and limitations and decide whether
this benchmark supports a combined reproducibility report. The conditional
Toxins target is a scope assessment, not a submission decision.
