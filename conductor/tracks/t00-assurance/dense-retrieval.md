# Dense retrieval pilot — 17 December 2026

## Work package and integration boundary

[WP-DENSE-RETRIEVAL-01](../../work-packages/WP-DENSE-RETRIEVAL-01.json)
owns the optional model runtime and retrieval qualification for existing
`A05.advanced_verification` and `A07.operational_maturity`
work. Its separate rollback boundary is the downloadable embedding runtime.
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

- [ ] Receive the source-bound corpus, validation, deterministic baselines and
  meaningful positive/negative unit controls through the existing native gates.
- [ ] Execute pinned MiniLM and BGE on free standard public CPU runners; retain
  actual total and inference time, cache behaviour, truncation and resource
  observations alongside model, source and runtime identities.
- [ ] Compare lexical, dense and combined retrieval on the committed development
  cases. These package-derived paraphrases are development fixtures, not an
  independent estimate of generalisation or label precision.
- [ ] Review failed matches and tie/identifier behaviour. Keep the baseline if
  dense retrieval adds no useful matches within the measured resource budget.
- [ ] Integrate the accepted score adapter into the existing advisory shortlist
  before reranking, retaining per-kind bounds and source/request hashes.
- [ ] Freeze and judge genuinely held-out issue/PR/CI examples before enabling
  production routing or any narrowly allowed label writes.

EmbeddingGemma 2 is recorded as a challenger; downloading its larger checkpoint
and qualifying a compatible runtime is not implied by the small-model pilot.
The optional encoder dependencies stay outside the core publisher environment.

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
