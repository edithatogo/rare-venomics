# Public metadata GraphRAG qualification and relevance contract

23 December 2026 (Australia/Brisbane). Source audit base
`052ce446c0d07c45549a8b1f6213e207909a643c`. This is a bounded,
read-only receiving reconciliation and synthetic development control,
not a new learned relevance result or scientific admission.

## Existing technical acceptance

The [20 December receiving record](../bronze-backup-reconciliation-2026-12-19/manual-publication-receiving-2026-12-20.json)
binds successful [hosted-graph run 50564947793](https://github.com/edithatogo/rare-venomics/actions/runs/50564947793)
to source `d4fe6e4128a62ed17a81fdd157de09fc3ddd1c4a`, artifact
17341295586, SHA-256
`4f79f284827f0053313323dbe8a7b9f8f1fade3571f3f01b421601923cfc50eb`,
and immutable Hub revision
`6e95481050dbf7e88dbe535d02ec7ed688b11dcd`.

- 707 document vectors and three synthetic query vectors; 384 dimensions.
- Six cold asset misses, six offline-warm hits, zero maximum replay
  difference; 40,604 tokens before and after truncation.
- All nine published objects, 8,281,274 bytes, separately read and hashed;
  707 node/vector rows verified by bounded remote DuckDB join.
- Independent retrieval relevance, independent numerical reference,
  scientific and clinical acceptance explicitly false.

The current public Hub revision
`b3d44791001b18ffc4a49cf7193ef63daf1d9c86` was independently listed via
the official Hub connector. All nine expected paths from the original
publication receipt are present with matching sizes. This is metadata
reconciliation, not a repeat of the full byte/hash readback.

## Actual retrieval boundary and findings

The existing `hybrid_query` combines BM25 and clipped cosine similarity
as 0.65 times lexical score plus 0.35 times dense score. It sorts by the
combined score and stable node ID. The score channels have different
scales, so those weights do not establish calibrated relative importance.
The API returns up to five sorted neighbour IDs per hit, not evidence-
qualified edge paths. Neighbour expansion does not change the rank score.
The neighbour list is undirected and does not distinguish a held relation
from a verified source relation. A neighbour must not be cited as an
established relationship without resolving its typed edge and evidence.
Nonempty unsupported queries may return positive similarities; no
calibrated no-answer or abstention decision is established.

The published technical graph is metadata, not a validated clinical
knowledge base. Its three encoder replay queries have no independent
relevance judgments. The separate [dense retrieval pilot](../../../conductor/tracks/t00-assurance/dense-retrieval.md)
reports package-derived development relevance, not held-out biomedical
quality and not this ranker. Do not transfer its scores to this snapshot.

## Added development controls

`scripts/tests/test_public_graphrag_relevance.py` calls the existing
ranker and graph gate on a small invented clinical-publication, geography
and economic metadata fixture. It checks exact-label retrieval, unique
bounded rankings, repeatability, empty-query output and a held-edge
counterexample to evidence-qualified adjacency. A zero-vector ablation
of the synthetic hash index exercises the existing BM25 score channel
without building a second ranking engine. This is deliberately not a
learned-vector ablation or a modification of any real snapshot.
No actual hosted test result is claimed yet.

Run the focused synthetic controls on GitHub Actions with the existing
locked test environment:

~~~sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -m unittest discover -s scripts/tests -p test_public_graphrag_relevance.py -v
~~~

## Independent relevance qualification, next receiving step

The incumbent `WP-T08-MEDALLION-CONTRACTS-01` owns the graph,
encoder, workflow and publication paths. Extend the existing retrieval
evaluation at that owner; do not fork the graph service or ranking core.

1. Freeze a finite, explicitly public-safe metadata corpus and evidence
   allowlist, using benign clinical aggregate, public population, costing
   and bibliographic context. Exclude private, identifying, restricted,
   held-source payloads and unsafe biological detail. No new corpus
   harvesting or experimental prediction. Bind snapshot, source hashes,
   model/query code, corpus, runtime and resource limits.
2. Obtain independent relevance judgments before running the learned
   method. Use separately authored positive, paraphrased, ambiguous,
   source-version, evidence-path and genuinely unanswerable questions.
   Include exact IDs and known non-links. Keep development and holdout
   separate, with full per-query decisions and disagreement. An empty
   query control is not a substitute for unanswerable questions.
3. Compare exact identifier lookup / structured SQL where applicable,
   BM25 alone, learned dense alone, existing hybrid and typed evidence-
   constrained graph traversal. Reuse the existing ranker and metrics
   interfaces; expose minimal score diagnostics at the incumbent owner
   rather than recoding the formula here. Compare recall@5, precision@5,
   MRR and evidence-supported citation coverage; record false evidence
   links, no-answer false positives, missing queries, latency, runtime
   and resource use. Record all per-query ranks and failures.
4. Require no unsupported evidence link or held/restricted record
   disclosure in the qualification cases. Prespecify the material
   improvement margin and permissible cost/latency before holdout
   execution. Prefer the simplest passing method. Exact identifiers and
   deterministic joins need not use embeddings. No hybrid default or
   calibrated abstention claim from replay alone.
5. Run only via the existing reviewed GitHub Actions qualification path.
   Retain actual role-separated agent review and disagreement, exact
   current-base native-hook/Strict/provider results and immutable
   evidence. Changes to inputs or retrieval semantics require new
   receiving. Numerical model equivalence and clinical/scientific
   admission retain separate gates.

Do not mark `T08.layered_hybrid_graphrag` complete on the basis of this
document or synthetic test. No actual new learned retrieval run, full
payload readback, held-out judgment, numerical reference or publication
has been executed in this increment. The connector does not provide a
new workflow dispatch action. No shared graph, model-lock, publisher,
workflow or dependency path has been changed.
