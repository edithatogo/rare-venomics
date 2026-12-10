# Selected40 fixed-column leave-one-out: independent addendum

**The merged N1 counts are independently reproduced on our sealed b865/0fa design lineage.** This resolves the difference from the earlier diagnostic, which rebuilt observed factor levels after each omission. The earlier receipt remains unchanged and valid for that method.

## Actual calculation

The reviewer read the six full matrices already sealed in private receipt `3a849ff18ab81c84fa7fc18e5a4a5385c2a0373f41e6157fe2151beca7f8a8e6`. Each leave-one-out matrix was formed by removing one row while preserving every original column and its order. SVD rank and case-contrast row-space projection agreed with exact rational rank and an exact augmented-rank estimability check for all **126 matrices: six full designs and 120 deletions**.

Readiness uses the existing conditions: full column rank, estimable case contrast, at least two observations in each arm, and residual degrees of freedom of at least five. No M values or outcomes were opened and no models were fitted.

| Study | Model | Full rank / residual df | Fixed-column LOO ready | Fixed-column case estimable | Earlier rebuilt-level LOO ready |
|---|---|---:|---:|---:|---:|
| Discovery | Primary | 7 / 15 | **21/22** | 22/22 | 22/22 |
| Discovery | Array row | 12 / 10 | **20/22** | 22/22 | 22/22 |
| Discovery | Row + column | 13 / 9 | **20/22** | 22/22 | 22/22 |
| Replication | Primary | 6 / 12 | **18/18** | 18/18 | 18/18 |
| Replication | Array row | 11 / 7 | **17/18** | 17/18 | 17/18 |
| Replication | Row + column | 12 / 6 | **17/18** | 17/18 | 17/18 |

In discovery, each rank-deficient deletion leaves one all-zero nuisance column. The case contrast remains estimable, but the fixed matrix fails the existing full-column-rank requirement. The failed fixed-column ranks/df are 6/15 for primary, 11/10 for row, and 12/9 for row-plus-column. The ready deletions have ranks/df of 7/14, 12/9 and 13/8 respectively.

In replication, primary deletions all have rank 6/df 11. Each position model retains one nonestimable deletion: rank 10/df 7 for row and rank 11/df 6 for row-plus-column. Their ready deletions have rank 11/df 6 and rank 12/df 5. Every omission in both studies meets the existing arm-size and residual-df floors. These are design diagnostics, not new sample exclusions; all six full-cohort designs remain ready.

## Source and execution binding

The original design receipt `105f6ced…93cb` and fresh integrated receipt `0fa72b4d…6a9` differ only in `receiver.script_sha256`. The fresh receipt binds helper `b9bbad7e…78d9` and unchanged frozen adjudication `b86587b0…a65a`. All six bound input/source files were rehashed unchanged after the calculation. The complete identities and rank/df distributions are in the paired JSON.

This was one successful execution, exit 0, **0.250413546 seconds**, Python **3.12.16**, NumPy **2.3.5**, with **no execution failures**. The comparison N1 is the exact file at merged revision `7007811eab870dcc61aef0c093045e79de93a59d`, SHA256 `5b3bb321969a6391a1ccafc2d705045de0a1c02e0e6921a7b4f850fba8d6e548`. Its fixed-column counts all match.

## Required current-state wording clarification

The frozen graph proposal SHA256 `f537e8d70a88e7b5b991348c6ad09d34fdf65ac390a2abe328b0902c00ad7163` repeats an unqualified “all 40 primary leave-one-out designs ready” statement in five node scopes: `T01.analysis_admission`, `T07.selected_contract`, `T07.technical_preprocessing`, `T07.consumer_contract` and `T07.protocol_freeze`. A successor should explicitly label that as the historical **rebuilt-level** result and give the separately received **fixed-column** counts above. Preserve full-cohort readiness and existing node statuses and requirements.

The frozen T02 plan SHA256 `e9609a806880e18a71d52a8e4991cfed459c2124d245022da7d9a1075056f6d1` needs the same distinction in its current-state design bullet and the paragraph under “10 December — completed QC/design and current production boundary”. Both describe all/every primary leave-one-out checks without identifying the rebuilt-level method. The frozen T02 index makes no universal LOO-readiness claim and needs no LOO-specific correction. The paired JSON supplies exact locations and proposed successor wording. No frozen proposal or tracked file was edited by this review.

## Scope limits

These are the six previously sealed independent full designs; the original design producer wrote summary receipts, not matrix files. The original source join was not repeated. The separate PR201 canonical private lineage with adjudication `2c115de6…` and design `b58b8eda…` was not opened: agreement of aggregate counts does not independently receive or relabel those private M candidates.

This addendum changes no assay decision, prospective endpoint, scientific permission or admission state. N1 remains unfrozen. Preserve the earlier rebuilt-level receiving record alongside this fixed-column addendum.
