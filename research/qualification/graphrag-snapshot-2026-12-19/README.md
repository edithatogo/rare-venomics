# Pinned biomedical GraphRAG snapshot candidate

This increment adds a real, pinned biomedical dense backend to the existing
layered metadata graph. It reuses the repository's direct ONNX CPU encoder and
the existing trusted Hub publisher. The hash projection remains an explicitly
separate fallback. Neither backend admits scientific inputs, biological links,
clinical claims or results.

## Exact model and rights

The fixed candidate is
[MedBrevia's MedEmbed-small ONNX INT8 export][model].
It derives from
[MedEmbed-small at its pinned revision][upstream].
The derivative and upstream declare Apache-2.0; the reported BGE base is MIT.
The exact publisher NOTICE is retained as `model-NOTICE.txt`, preserving its
bytes without editorial changes. The retained BGE licence is included beside
the source intake record. The repository Apache-2.0 licence matches the pinned
model licence bytes. Generated snapshots retain these notices. Original data
rights remain attached to their source evidence.

The model lock pins all six required objects: the 34,057,273-byte model,
tokenizer, Apache licence, BGE licence, NOTICE and provenance. Source review
read only public metadata and small textual records. The model-weight digest
is the pinned publisher's declaration until the hosted downloader verifies
the actual bytes. No weights or private scientific rows belong in the snapshot.

The ONNX graph emits a normalized 384-dimensional sentence embedding, with
CLS pooling already included. The adapter selects that output explicitly.
It does not apply token pooling again or load remote Python code. It reuses
the existing hash-locked Python 3.12 Linux CPU runtime.

## Shared runtime evidence

The [read-only graph build](../../../.github/workflows/reusable-graphrag-build.yml)
and [trusted publisher](../../../.github/workflows/publish-hf.yml) use
the same [runtime inventory](../../../.github/actions/publisher-runtime-sbom/inventory.py).
Both record its source hash. The helper checks the isolated encoder first
and the active projection environment second. Each receipt contains the
Python version, installed packages, installation paths, source revision
and a false scientific admission flag. Every validated installation path
enters the existing audit, including an empty overlay directory.

The [integration review](runtime-inventory-review-2026-12-26.json)
compares the old and new records for both working directories. It covers
software identity and failure handling. The qualification job still has
read-only access. Only the separate publisher can upload on trusted main
after its existing checks. No model score or research decision follows.

## Fixed execution and receiving

Prepare the exact public graph texts from the received clean checkout:

~~~sh
python scripts/graphrag_snapshot.py prepare-inputs \
  --source-revision "$SOURCE_REVISION" --output-dir "$GRAPH_WORK/inputs"
~~~

In the existing locked Python 3.12.16 encoder environment, run:

~~~sh
python scripts/dense_encoder.py \
  --model medembed-small-int8 \
  --corpus "$GRAPH_WORK/inputs/corpus.json" \
  --queries "$GRAPH_WORK/inputs/queries.json" \
  --cache-dir "$GRAPH_WORK/model-cache" \
  --output "$GRAPH_WORK/evidence/embeddings-cold.json"

python scripts/dense_encoder.py \
  --model medembed-small-int8 --offline \
  --corpus "$GRAPH_WORK/inputs/corpus.json" \
  --queries "$GRAPH_WORK/inputs/queries.json" \
  --cache-dir "$GRAPH_WORK/model-cache" \
  --output "$GRAPH_WORK/evidence/embeddings-warm.json"
~~~

The cold cache must start empty. Both receipts bind every input and every
model object. The receiving function requires all cold misses and offline
warm hits, the locked runtime and observed resource/token accounting.
Every document and synthetic query must have one finite unit vector.
Cold and offline vectors must agree within absolute 1e-6; hybrid query ranks
must match and scores must agree within 2e-6. These are repeatability and
interface checks. They provide no relevance benchmark or independent
upstream numerical-reference comparison.

In the separate Arrow 26.0.1 / DuckDB 2.0.1 environment, the generator accepts
those distinct receipts. It exports this closed family:

| File | Contract |
| --- | --- |
| graph.json | Complete layered metadata graph and admission holds |
| nodes.parquet | Typed node identity, layer, text and complete record |
| edges.parquet | Typed Layer 0–2 endpoints and complete relation record |
| lexical-index.parquet | Typed BM25 token postings and term frequencies |
| dense-index.parquet | Exactly one fixed-size float32[384] vector per node |
| embedding.json | Source, method, runtime, model and index identity |
| NOTICE.md | Repository, model and underlying source notices |

The unchanged publisher adds its exact manifest and provenance, making nine
remote objects. Snapshot identity includes exact source revision and file
hashes, model and runtime locks, method and serializer identities, and actual
float32 vector content. Timing and resource observations stay in the execution
receipts rather than changing content identity.

Receiving reconstructs the expected nine-object publication family locally
through the existing publisher. It validates every object's actual immutable
Hub bytes, including publisher-generated provenance; remote declarations are
not accepted as expected hashes. It then executes a bounded DuckDB node/vector
join against immutable Parquet URLs and compares every returned ID and vector
with the locally validated complete family. No scientific admission follows.

## Query and index compatibility

The learned route uses the same fixed encoder:

~~~sh
python scripts/graphrag_snapshot.py query \
  --snapshot "$GRAPH_WORK/release/graph.json" \
  --cache-dir "$GRAPH_WORK/model-cache" --offline \
  --query "Kabuki methylation" --top-k 5
~~~

The graph API rejects missing, mismatched, nonfinite, non-unit or incorrectly
sized learned query vectors. It rejects a learned query supplied to the hash
fallback and a hash query supplied to the learned index. The embedding
contract binds the exact corpus and model. Similarity remains a retrieval
hint over source records.

## Scope and remaining acceptance

This source candidate contains no successful hosted execution receipt.
Unit fixtures exercise identity, failure and receiving boundaries; they do
not qualify biomedical model quality or substitute for actual Arrow, DuckDB
or ONNX execution. Actual source-bound hosted and immutable Hub receiving
receipts must be retained separately.

Independent held-out biomedical retrieval evaluation and upstream numerical
reference comparison remain explicit holds. The existing Gemma access-smoke
package and its model-specific holds are unchanged. New scientific results,
study admission and broader ontology assertions require their existing
separate scientific receiving contracts.

[model]: https://huggingface.co/medbrevia/medembed-small-v0.1-onnx-int8/tree/6cbe4664f1e0067da935f5abc24e4f8b5406b13f
[upstream]: https://huggingface.co/abhinand/MedEmbed-small-v0.1/tree/40a5850d046cfdb56154e332b4d7099b63e8d50e
