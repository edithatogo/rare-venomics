# T07 — full-sized invented multi-sample named exchange candidate

5 December 2026; base `f275332226d85166a696ba4b3316353183d5f45a`; existing
consumer Git blob
`f22605d472567c4c8f67cff16c73b5c7aafb7b50` unchanged. The new [scale
test](../../scripts/tests/test_native_named_scale.R)
and [free-hosted workflow](../../.github/workflows/native-named-scale.yml)
reuse the existing named TSV receiver and Bioconductor 3.22 image;
install only the pinned limma 3.66.0 package if needed. No raw-array,
annotation or enrichment rerun.

Two free standard Ubuntu CPU jobs exercise 408966 entirely invented
rows at 22 and 36 samples (8997252 and 14722776 cells), with eight
invented design columns. These are engineering dimensions, not
admitted biological units. All identifiers, coordinate labels,
covariates and values are synthetic. Generate deterministic dyadic
values; reverse matrix rows/columns and design rows independently.
Require exact recovered M/design equality and named identities,
explicit NA preservation, rank and exact feature families. The
ordinal construction expects 388717 primary and 396817
sensitivity features at each size; includes all-missing, one-arm-missing,
one/two missing and nonautosomal rows. Reuse existing complete and
80%-per-arm/full-rank/df rules. Execute each entire native limma
family once; independently check all OLS effects/ordinary SE/df,
reported moderated p/CI and complete-family BH at the existing
1e-10 and 1e-12 bounds. Group only the independent OLS oracle by
missingness pattern, never the actual moderation or BH. This is
not an independent empirical-Bayes prior estimator.

Record exact source, manifest and four input hashes, input bytes,
aggregate fit errors, runtime/session, container identity/exit,
timings and Linux process peak RSS (not container-wide peak).
Temporary invented matrices are removed; only aggregate receipts
are uploaded. No new dependency/backend, clinical inputs, new
scientific method, paid compute or expiring artifact. Triggers
restricted to the actual consumer/test/workflow.

R script blob `d2845246d8d54cbeec022ccb20460b0286868561`; workflow blob
`cdef4a1db6902f2e1e192845ee5475ed059650b8`.
Local Rscript unavailable: no local R parse/execution pass claimed.
Local NumPy design preflight confirmed rank 8 for both dimensions
and the three fitted patterns, with residual df 14/13/12 and
28/27/26 and design condition numbers about 28–33.
Actual hosted native jobs, full current-base strict/hook/privacy/
dependency/provider, independent review and receiving main required.
Preserve failures, change only an observed defect. No clinical
admission, sample policy, N1 or E2/E3 acceptance follows.

## 5 December — actual native scale qualification and receiving

[PR #104](https://github.com/edithatogo/rare-venomics/pull/104) at
head `c4b9941b29a3a1d89a9568acf6b4db73e2b22908`, base
`f275332226d85166a696ba4b3316353183d5f45a`, passed installed
native-hook/34 strict checks, 186 harness tests, privacy, dependency,
Codecov and exact-head independent review. No coverage-reportable
executable lines in this R/docs/workflow diff. Artifact 15925987329
(260433 bytes, SHA-256
`e9855301f0ed1a27c38189c1883ee8e7992f48b6c749f227bc9bc1a58fe30607`)
has 52 unique CRC-valid members, hook candidate
`fda089998e3870cdf80fe557d5c94906ee6b7593`, tested tree
`3e04b6ddb7e45d48b7b2ebce72a93f59d32e0be0`. Received main
`63f68bbb962b73e79804ce9b70263aeeb65dfc86` has that exact tree.
Receiving [strict run
47513036333](https://github.com/edithatogo/rare-venomics/actions/runs/47513036333)
artifact 15930420695 (258518 bytes, SHA-256
`8119cd7c30af8281d0af477c02a29798e04d4924d02fbe4a774de171e544c138`):
50 unique CRC-valid members, 34/34 full checks, 186 harness tests,
clean main, same source-content hash
`4fa3b62a2de0400e52f65c14ccc8065198829c8f1dd173d35cbbb9edb982a229`
as the tested hook. All six actual ZIPs (including PR and main
QC/strict and scale receipts in their separate entries) were checked
when receiving their corresponding increments; the scale artifacts
below were independently downloaded, with nine unique members
and all ZIP CRCs passing in each.

1. Run / dimension: PR 47503529471 / 22

   Artifact: 15926116830

   SHA-256: ba5f3d671e862f5bc21c738165a807f7f47a8f4ea184a647cf223230f85fab62

   Test elapsed s: 83.971

   Peak process RSS bytes: 1167654912

2. Run / dimension: PR 47503529471 / 36

   Artifact: 15926081737

   SHA-256: d3446da46ab1ee82b3d082b169fbaa420356c673d9a9c29a7a8dd45823f0836a

   Test elapsed s: 61.672

   Peak process RSS bytes: 1723854848

3. Run / dimension: main 47513036331 / 22

   Artifact: 15930335124

   SHA-256: a4600657d9b897fd5b7dac8a4df63a3b53d4205a5b158cb1aeca7acfb30cfdfe

   Test elapsed s: 55.601

   Peak process RSS bytes: 1167847424

4. Run / dimension: main 47513036331 / 36

   Artifact: 15929456852

   SHA-256: ddf0561003ec4027d645ca6a642e89edb93cfc8919314f6ba555a554124c1ec7

   Test elapsed s: 59.733

   Peak process RSS bytes: 1723957248

Every container exited zero with no OOM. Both dimension-specific
input-hashes.tsv files, manifest hashes, consumer/test source hashes,
R 4.5.2/limma 3.66.0 and 388717/396817 feature family counts
reproduce exactly. M.tsv bytes were 85528019 and 135201052
respectively. Across all eight complete native family fits, maximum
independent OLS effect error 1.77635683940025e-15, ordinary SE error
2.22044604925031e-16, reported moderated p arithmetic error
4.9960036108132e-16; residual df, BH and CI errors zero. Do not
claim byte-identical fitted outputs or an independent eBayes prior
oracle; only aggregate error receipts retained. The actual eligible
synthetic workload fits free hosted runner resources. Runtime
differences are separate observations, not a controlled speed
comparison. [Main scale
runs](https://github.com/edithatogo/rare-venomics/actions/runs/47513036331)
qualify this bounded full-size M/design exchange and full-family
inference contract, not actual governed data ingestion, control/QC
policy or biological effects.
[Archive](../../conductor/archive/t07_qc_named_scale_20261205/index.md).
