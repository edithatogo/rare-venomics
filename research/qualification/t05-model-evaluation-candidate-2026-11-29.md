# T05 — Bounded model-evaluation helper candidate

Date: 29 November 2026 (Australia/Brisbane). Scope: public reference coverage and synthetic-only reconstruction scoring, not scientific inference, full model qualification or an N1 freeze. Parent T05 remains conditional. This candidate follows accepted #61; its own actual hosted and independent receiving gates are pending.

## Implementation

[model_eval.py](../../scripts/model_eval.py) and [focused tests](../../scripts/tests/test_model_eval.py) use only the Python standard library. Exact literal probe identity is not approximate EPIC replicate matching. The native coordinate export is a separately pinned T07 artifact; this helper does not replace its coordinate qualification. Separate platform denominator, exact overlap, coordinate-eligible coverage, regions with at least three retained probes and optional explicit QC-pass subset. Unknown QC stays null.

The synthetic scorer checks that declared participant, family and study groups are disjoint across train/test; these are declarations, not verified biological independence. Its mask selects measured test targets and creates a distinct visible input. The conventional probe mean is fitted from training observations alone (assay-weighted); observed-only abstains on masked targets, and absent training probes remain unscored. Supplied candidate predictions are checked for exact known axes, finite [0,1] values and observed-value preservation. MAE/RMSE/bias report their own scored denominator. The paired delta uses only jointly scored targets, not the difference between unequal denominators. The declared-participant count is not a precision estimate. This is target-weighted descriptive error, not a participant-cluster interval. Future predictions require separately verified fit/input provenance; masking does not prove a caller used only visible data. Do not apply to actual cohorts by relabelling samples.

Artifact verification uses exact file size and SHA-256 with no model loading. Archive-member/header validation, actual core schema/positive finite parameter checks and secured runtime remain held until real bytes and a known archive contract are available; no guessed schema or unsafe deserialization. No PCA fit, clinical effect-preservation test, pathway coverage, EPIC mapping, inference adapter or extra framework is introduced. Add these only for actual admitted consumers and measured evidence. Reuse qualified native numerical libraries rather than implement PCA again.

## Observed focused execution

Disposable local Linux/Python 3.13.5; not official owner-device acceptance. Red test failed importing the not-yet-implemented module. Green command from candidate working directory: PYTHONPATH=scripts python -m coverage run --branch --omit='*/tests/*' -m unittest discover -s scripts/tests -v, followed by python -m coverage report -m. All six focused methods passed, 107 production statements and 58 branches covered (100% locally). The tests exercise exact-ID/region and optional QC accounting; hash and malformed/duplicate reference rejection; size/truncation/hash/symlink rejection; withheld mask, training-only mean, equal-target scoring, partial/no predictions, observed-value and invalid-beta rejection; sample/participant/family/study separation. Example baseline masked-target MAE .45, RMSE sqrt(.205), bias -.45; supplied toy prediction MAE .05 and paired MAE delta -.4. No real-model performance claim.

Code/test Git blobs: fed42ca983dc75d00074cf36bfad734ff7bbe972 and 8042affc02d2484a6367551d39709c7e8a7cf030. Local file digests: e7a25c4aeab214108d6d9f09e32d5efb9c16f2ffa4f4ead14b197a7f8cbadca5 and cf128880158531f5fd1bb6c255c8685c578f0ce711f7e5385a2bede5982a5f56 respectively. Full pinned local toolchain unavailable; prior exact-main baseline passed [46256883753](https://github.com/edithatogo/rare-venomics/actions/runs/46256883753). Do not claim new full strict, installed-hook, provider, scientific or actual-device pass until observed.

## Actual full-reference transport challenge

Recovered the accepted [#55 native receiving artifact](https://github.com/edithatogo/rare-venomics/actions/runs/46244370477/artifacts/15303996739), 39,441,568 bytes, digest 393dfe4d6574e3c15cc04600f24ba49edbf745ad58fd571c83b1bf9b6a0aaeaf, valid ZIP CRCs. Native coordinate TSV digest e467bbbcd75aed82a41a1de47a8e41f443f8d58ea7ff311b6244bc532faf556f. See [accepted T07 receipt](t07-native-named-receiving-2026-11-29.json).

A deterministic **synthetic vocabulary challenge**, not the released MethylGPT vocabulary: select the first three nonduplicate probes in coordinate export order from the lexicographically first region with >=3 nonduplicate members; append the two duplicate-anchor probes in export order, an artificial replicate suffix on the first selected ID and a synthetic unmatched ID. Ordered LF-delimited challenge with final LF:
    
    cg14405603
    cg18522740
    cg19212550
    cg04746089
    cg26712673
    cg14405603_replicate
    synthetic-unmatched

Challenge digest 45cd513e71d624f34acf8d61f7def015d2dfab9ba0bb9d9e5a68f2fb3d2f7b32. Actual pinned-reference function elapsed 1.442 seconds in the disposable environment. All expected counts verified against independent CSV/Counter census: 408,966 reference probes, 7 challenge IDs, 5 exact matches, 2 unmatched, 3 coordinate-eligible matches, 46,274 reference regions with >=3 nonduplicate probes, 1 challenge region with >=3 members. QC pass fields null, not zero. Separate full reference census: 197,038 regions after two duplicate-anchor probes excluded. No participant or molecular data; no real-model intersection.

## Next actual coverage run

The complete ordered released vocabulary can be reconstructed from the pinned upstream annotation table and verified against the exact vocabulary digest in [#61](methylgpt-artifact-readiness-2026-11-29.json). Network/transfer failure prevented co-locating that full table with the recovered native reference here. On a permitted execution environment with both verified inputs, use the existing T07 coordinate export and call:

```python
from pathlib import Path
from model_eval import pinned_reference_coverage

result = pinned_reference_coverage(
    Path("vocab.txt"),
    Path("annotation-native-coordinates.tsv"),
    "bd5021bf778d6b143ecc8d131b1090075824edc97cae5c5202b4e66490e64ff6",
    "e467bbbcd75aed82a41a1de47a8e41f443f8d58ea7ff311b6244bc532faf556f",
)
print(result)
```

Use PYTHONPATH=scripts. Retain exact pins, actual counts and QC eligibility independently; do not infer mapping from the vendor platform counts. Qualify the EPIC manifests and named pathway mapping at existing T01/T07 owners as needed. Keep actual core retrieval, independent source/participant mapping, clinical admission, approved device and N1 holds. No new model dependency, patient-data processing or external publication.
