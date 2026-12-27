# Public metadata GraphRAG qualification and relevance contract

The original source audit on 23 December 2026 (Australia/Brisbane) used
`052ce446c0d07c45549a8b1f6213e207909a643c`. This record also covers
the later read-only public catalogue evaluation. All scores concern
metadata lookup. They confer no scientific or clinical admission.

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

The public Hub revision listed on 23 December
`b3d44791001b18ffc4a49cf7193ef63daf1d9c86` was independently listed via
the official Hub connector. All nine expected paths from the original
publication receipt are present with matching sizes. This is metadata
reconciliation, not a repeat of the full byte/hash readback.

## Retrieval and source checks on 26 December

All four search modes reuse the same sealed snapshot. The default hybrid
score remains 0.65 times BM25 plus 0.35 times clipped cosine similarity.
Those scores have different scales. The weights do not establish calibrated
importance or a threshold for declining to answer. Ties use the node ID.

- Mode: `identifier`
  - Result: An exact match to a complete node ID scores 1. A missing ID
    returns no hits.

- Mode: `lexical`
  - Result: BM25 on the indexed text, without vector scoring.

- Mode: `dense`
  - Result: Clipped cosine in the indexed vector space.

- Mode: `hybrid`
  - Result: The existing combined score.

The deterministic hash vector is a development control. A learned query
requires the exact model and embedding contract of the indexed data.
`scripts/graphrag_snapshot.py query` supports dense and hybrid modes. The
other two modes require no model inference, even on the learned snapshot.

Each hit includes at most five neighbour IDs for navigation. The list is
undirected. It excludes held study links and those lacking evidence IDs in
the snapshot. Directed citations are separate. With `--with-evidence`, the
reader reconstructs the public study graph from the exact study plan and its
pinned inputs. It checks the nodes, links, evidence inventory and count,
including JSON types. After ranking it attaches at most five outgoing
confirmed links, each with relation, source, target and the IDs, paths and
SHA-256 digests of its evidence. A changed edge cannot acquire a citation
just by resealing the snapshot. Provenance, modality anchors and similar
text alone yield no citations. A membership link establishes catalogue
membership only. A file link establishes its listed source association.

~~~sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/layered_hybrid_graphrag.py query --mode lexical \
  --query "public aggregate" --with-evidence --top-k 5
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -m unittest scripts.tests.test_public_graphrag_relevance \
  scripts.tests.test_layered_hybrid_graphrag scripts.tests.test_graphrag_snapshot
~~~

Before ranking or planning, the public graph verifier reconstructs Layer 0
from the pipeline and the Silver catalogue. It requires the earlier AIHW
aggregate and [GSE299394 readback](../methylation-silver-2026-12-26/publication-receiving.json)
on their exact source releases. Neither becomes a planned input. The
reconstruction rejects a missing release or a reference relabelled as a
dataset even if the search indexes and snapshot ID have been regenerated.

The offline comparison matched 588 catalogue memberships and 37 file links
to the 19 evidence records, including the study plan. The three encoder
replay queries have no independent relevance judgments. The separate
[dense retrieval pilot](../../../conductor/tracks/t00-assurance/dense-retrieval.md)
measures development relevance on a different corpus. Its scores cannot
establish performance here. See the
[technical review](../methylation-silver-2026-12-26/implementation-review.json)
for the exact comparison and the current limitations.

## Frozen public catalogue comparison

The [case file](cases.json) fixes 15 release descriptions, eight public
cohort descriptions and their 37 confirmed file links. Rebuild the reader
input in the listed order from each node ID, summary and confirmed
`cohort_file` targets. Serialize the records as two-space indented JSON
with a trailing newline. [The evaluator](evaluate.py) rejects any change
to that digest or the case file. Retrieval uses the existing graph index
with its original document frequencies. Only these 23 IDs can enter the
ranking report. Unlisted metadata may influence the index statistics.

One agent authored 24 questions. Two other agents independently read the
same candidate list and questions before observing any model results.
Both supplied all applicable one-based positions for each question and
agreed on all 24 sets. Questions 1–6 are development cases. Questions 7–24
are reserved for evaluation. They include 14 positive cases and four
explicit negatives, including an unsupported cohort-file pair. No participant
identifiers, measurements or clinical judgments enter this exercise.
The readers also checked implementation changes after giving their judgments.
There was no independent human assessment.

The read-only graph job uses the already verified model cache offline to
encode the question texts without judgments. It compares literal ID lookup
in DuckDB, traversal of confirmed file links, BM25, learned dense scoring
and the existing hybrid on every question. The two structured methods
return no matches without a corresponding ID. File traversal follows a
listed target to its source cohort and honours any explicit source ID.
The report stores ranks, supported paths and elapsed time for every method.
Only a matching directed file link can support a requested file association.

Precision uses five slots. Recall and reciprocal rank use all judged positive
questions, including misses. One query has eight relevant records, so its
maximum recall at five is 5/8. Count any nonempty answer to a confirmed
negative as a false positive. Compare cited relevant links to requested
file links separately. Missing queries or methods, changed candidate bytes,
unresolved judgments and unsupported citations fail the run. The workflow
matches the scorer's digest to the actual report before accepting it.

The prespecified comparison requires hybrid gains over BM25 of at least
0.10 in mean recall and 0.05 in mean reciprocal rank, no loss of precision,
no false positive on the four negatives and no unsupported citations.
The combined question encoding and evaluation budget is 180 seconds with
a maximum high-water mark of 4 GiB for either process. The comparison
excludes the existing graph build. Timings include the public graph checks
in each ranked query. Preserve poor scores as observations. The engineering
check neither selects a default nor qualifies a clinical retrieval system.

## Separate catalogue confirmation

The [first main evaluation](https://github.com/edithatogo/rare-venomics/actions/runs/51944780121/job/160618688412)
recorded mean recall at five of 0.964 for hybrid search and 0.786 for BM25.
Hybrid search returned results on all four negative questions. The
prespecified limit was zero. Retain that result and the original 24
questions. The search default stays unchanged.

The [PR graph job](https://github.com/edithatogo/rare-venomics/actions/runs/51952187726/job/160636099133)
and [main graph job](https://github.com/edithatogo/rare-venomics/actions/runs/51956586385/job/160652089196)
for PR 488 used the same tree and 710 document texts. Both completed.
The wider PR run was cancelled. Each graph job reproduced its own
vectors offline. The node, edge and lexical Parquet checksums matched
across jobs. The dense index checksums differed. Six dense rankings
and two hybrid rankings changed, including a different fifth result
for question 10 in both methods. The aggregate quality metrics and
citations were unchanged. This comparison does not identify the cause.
Keep the individual ranks and the exact snapshot with each result.

The [second set](confirmation.json) uses the same 23 records and 37
confirmed file links. An agent wrote 20 fresh questions. Two other agents
independently agreed on all 20 sets of relevant records before scoring.
Four development questions contain one negative. The 16 held out for
comparison contain 11 positives and five negatives. No human judgments
or new source data enter either set.

The additional method checks whether a single record satisfies the
request. It requires the exact named release or cohort and every requested
directed file link. After removing those identifiers it keeps recognized
catalogue tokens and all tokens containing digits. It drops the connecting
words “and” and “with”. Every retained term must occur in the same
description. Without an ID, link or recognized term the method returns
no matches. Ties use ascending catalogue ID. It can miss paraphrases,
ignore unfamiliar words and mishandle negation or calendar language.
It makes no claim to handle unrestricted questions.

Run the same five baselines and this deterministic comparison on all
20 questions in the existing offline job. Encode only IDs and question
text, with empty titles. The two sets share the same 180-second and
4 GiB limits. The workflow checks their separate question identities,
method sets, ranking counts and positive and negative denominators.
An adverse score remains a valid observation.

A directed link can be genuine while its source misses a second condition
in the question. Count those citations separately and give them no
relevance credit. Missing or unsupported links still fail validation.
The additional method must return nothing on every held-out negative,
make fewer such errors than hybrid search, have zero irrelevant or
unsupported citations and at least match hybrid recall, precision, mean
reciprocal rank and relevant link count. This threshold applies only to
the second set. The zero-irrelevant-citations check is an additional
restriction beyond the original method note. The [review](confirmation-review.json)
records the question, method and implementation identities and limits.

## Remaining relevance qualification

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

The dependency graph keeps `T08.layered_hybrid_graphrag` open. These
controls do not establish held-out relevance, independent model numerics,
new publication or clinical and scientific acceptance.
