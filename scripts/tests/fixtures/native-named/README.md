# Native named-consumer reference fixtures

These are synthetic reference tables, not cohort inputs. The seven
`synthetic-n1-*.tsv` files are unchanged exports from the accepted
[PR #27 native run](https://github.com/edithatogo/rare-venomics/actions/runs/45473804234),
artifact `14959726445`, ZIP SHA-256
`c5e910f8053d41cc19a6c42d6abe86a6df840bf56796db70294b5ebf5da0c37d`.
They retain the original native limma outputs rather than regenerating expected
values from the file consumer under test. `SHA256SUMS` pins every TSV.

`expected-common-ols.tsv` contains four independently computed ordinary
least-squares case effects, ordinary SEs and residual degrees of freedom for the
two-study common-region fixture. Its original NumPy 2.3.5 replay used
`linalg.lstsq`, residual sums of squares and the inverse design cross-product;
it does not independently estimate empirical-Bayes prior parameters.

All eight tables were recovered from the 19,287-byte
`rare-venomics-native-consumer-candidate.zip`, SHA-256
`0b67dcd954bf6f4a110b02cd50b71e6d54f420194e8c32fcce482a593f32a8e6`.
That archive and its original checksums were verified on 29 November 2026.
The recovery, original native-execution limitation and receiving requirements
are recorded in the [T07 receipt](../../../../research/qualification/t07-native-reference-candidate.md).

Run the consumer test with the existing pinned R 4.5 / limma 3.66.0 route:

```sh
Rscript --vanilla scripts/tests/test_native_named_consumer.R \
  scripts/native_named_consumer.R scripts/tests/fixtures/native-named \
  artifacts/reference-qualification/named-consumer
```

The output directory must not exist. The test retains the actual synthetic
input bundles, manifest pins, primary/sensitivity fits, frozen/common members,
scores, study-specific fits, all-held audit, session information and output
hashes. Existing results are not overwritten. The native workflow uses the same
test and preserves its evidence with the other reference-stage artifacts.
No production-size, clinical, participant-independence, N1 or device acceptance
follows from a synthetic pass.
