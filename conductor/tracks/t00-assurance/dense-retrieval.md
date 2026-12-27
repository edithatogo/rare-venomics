# Dense retrieval pilot — 17 December 2026

## Work package and integration boundary

[WP-DENSE-RETRIEVAL-01](../../work-packages/WP-DENSE-RETRIEVAL-01.json)
originally delivered the optional model runtime and retrieval qualification
for existing
`A05.advanced_verification` and `A07.operational_maturity`
work. The received implementation now continues in the A07 and T08 packages
specified below. Its rollback boundary remains the optional embedding runtime.
The deterministic observer and advisory reranker were received in PR #367 and
PR #368. The pilot reuses their public candidate vocabulary and exact optional
runtime lock. Its scores precede shortlist selection in the planned adapter.

The corpus is assembled with `repo_context.load_manifest`, the existing package
loader. Each package retains its canonical `package:WP-*` identity, source path,
source-byte digest and recorded status. An explicitly supplied existing advisory
catalogue may add label and precedent candidates. Dense retrieval searches the
full eligible corpus before a shortlist is formed. Exact package references
retain priority; lexical and dense ranks are combined with reciprocal rank
fusion. Complete candidate scores support the existing advisory pipeline's
separate per-kind selection and request-bound reranking.

This component is read-only. It does not interpret retrieval similarity
as readiness, permissions, biological identity, urgency or a calibrated
probability.
It neither changes labels nor closes issues. The dependency graph continues to
own milestone readiness. Label automation requires a later evaluated adapter
to the shared observer, an allowlist and calibrated abstention.

## Implementation and receiving plan

- [x] Receive the source-bound corpus, validation, deterministic baselines and
  meaningful positive/negative unit controls through the existing native gates.
- [x] Execute pinned MiniLM and BGE on free standard public CPU runners; retain
  actual total and inference time, cache behaviour, truncation and resource
  observations alongside model, source and runtime identities.
- [x] Compare lexical, dense and combined retrieval on the committed development
  cases. These package-derived paraphrases are development fixtures, not an
  independent estimate of generalisation or label precision.
- [x] Review failed matches and tie/identifier behaviour. Keep the baseline if
  dense retrieval adds no useful matches within the measured resource budget.
- [x] Integrate the accepted score adapter into the existing advisory shortlist
  before reranking, retaining per-kind bounds and source/request hashes.
- [ ] Freeze and judge genuinely held-out issue/PR/CI examples before enabling
  production routing or any narrowly allowed label writes.

EmbeddingGemma 2 is recorded as a challenger; downloading its larger checkpoint
and qualifying a compatible runtime is not implied by the small-model pilot.
The optional encoder dependencies stay outside the core publisher environment.

## Received pilot and adapter continuation

The original bounded pilot was received in [PR #371][pilot-pr] at
`d1bf48ac3deb6ae087a94af6d2be2cc2d6b25ef7`. Its final native-hook replay
and received tree were identical. The final patch gate reported 95%; both
receiving CPU jobs passed all 40 focused controls and reproduced their vectors
exactly from the offline cache.

The [receiving reconciliation][receiving] retains exact identities, failed
attempts, development metrics and observed resource limits. Both hybrid
rankings recovered all 13 judged development queries at five results.
MiniLM dense retrieval missed two of those queries; its hybrid ranking
recovered them. This is a development comparison with two unjudged queries,
not an independent quality estimate.

`WP-A07-ADVISORY-RERANKER-01` received the optional adapter, bounded
shortlist and reference comparison code in [PR #445][adapter]. Independent
real-task evaluation remains open. Its substantive continuation
reuses this retrieval core and preserves a separate lexical baseline.
The shared encoder and model-lock ownership remain with
`WP-T08-MEDALLION-CONTRACTS-01`. No A05/A07 or scientific milestone is
completed by receiving the original pilot.

## Acceptance limits and evidence

The [qualification directory](../../../research/qualification/
dense-retrieval-2026-12-17/README.md)
records actual execution and remaining work. Synthetic/fake-backend unit tests
qualify contracts; actual CPU inference qualifies execution; a separate
reference comparison is required for numerical implementation equivalence.
None alone establishes retrieval usefulness. Source changes invalidate their
corresponding receipts. Archive only the accepted bounded package after
current-base checks, native installed-hook replay, independent review and
receiving-main verification.

[adapter]: ../t00-advisory-reranker/plan.md#dense-adapter-continuation
[pilot-pr]: https://github.com/edithatogo/rare-venomics/pull/371
[receiving]:
  ../../../research/qualification/advisory-reranker-2026-12-17/receiving.json
