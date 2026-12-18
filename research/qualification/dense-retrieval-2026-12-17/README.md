# Dense retrieval qualification

This directory contains public development queries for
[WP-DENSE-RETRIEVAL-01](../../../conductor/work-packages/
WP-DENSE-RETRIEVAL-01.json).
The corpus comes from the existing Conductor manifest loader and the received
advisory candidate catalogue. The existing dependency graph owns readiness.
The initial implementation base is
`a615dee9ec0462b770a2552c9fd1f093f53414d6`. The staged candidate incorporates
received observer PR #367 and reranker PR #368 from main
`d6b07221df25a424060c68f822016cb9bddc62ef`.

## What is measured

The manual, public-PR and matching-main CPU workflow compares lexical ranking,
normalised dense similarity and reciprocal-rank fusion. Two explicit package
identifier controls test deterministic priority. Thirteen judged queries were
written from public package descriptions, and two queries have no relevance
judgments. Unjudged inputs are retained and excluded from recall/MRR; they are
not treated as verified negatives or evidence for a confidence threshold.

The encoder uses SHA-256-verified, revision-pinned ONNX and tokenizer assets.
The small-model comparison is `sentence-transformers/all-MiniLM-L6-v2` versus
`BAAI/bge-small-en-v1.5`. The model lock records exact revisions, asset sizes,
pooling, context limits and the larger EmbeddingGemma 2 challenger. Dependencies
reuse the received reranker's exact hash-locked optional environment for Linux
x64/Python 3.12. There is one runtime lock, not a separately maintained copy.
Runtime receipts bind
corpus/query identities, effective model configuration and chunking, and report
observed resource/caching/truncation behaviour. Actual model execution is
distinct from a numerical comparison with an authoritative reference.

## Reproduce the bounded experiment

Use the `Dense retrieval CPU pilot` workflow in this public repository. It runs
on standard `ubuntu-24.04` CPU runners, has no service credentials, requests
only `contents: read`, and stops within its configured time budget. It uploads
public input manifests and execution/evaluation receipts for seven days. Model
weights stay in the temporary runner cache. No scheduled job or paid runner is
introduced.

The workflow runs the committed model-independent unit tests first, assembles
the manifest-derived corpus, runs each pinned model once with network access
for the reviewed weights and once using only the local verified cache, then
produces retrieval/evaluation receipts. Any failed step remains a failed run;
an artifact upload does not confer acceptance.

## Interpretation and remaining gates

These development queries establish a reproducible comparison, not unbiased
retrieval quality. Freeze and independently judge representative historical
issue, PR and CI examples before claiming generalisation. Keep the lexical
baseline if the measured dense approach adds no worthwhile matches. Review
truncation and inspect the original cited source before interpreting a result.

The score interface is intended to precede per-kind shortlist selection in the
existing advisory pipeline and its request-bound reranker. It must not be
applied only to an already truncated lexical list. Integration into that
pipeline and any allowed issue-label writer require their own recorded
qualification. Label automation is disabled in this increment.

The package remains active until actual candidate and receiving-main evidence
is recorded. Initial setup attempts were interrupted by workspace reclamation;
the first frozen baseline also failed before checks because the temporary
clone lacked `origin/main`. Those attempts are not successful verification.
A resumed clean baseline completed 12 checks before the executor disconnected
while Rust Clippy was running; it is also interrupted, not passed. The explicit
comparison base is retained for subsequent verification. The authorised API
staging route requires the existing hosted native installed-hook replay and
full Strict/privacy/dependency/coverage checks on the actual current-base tree.
No scientific or assurance milestone is promoted by these files.
