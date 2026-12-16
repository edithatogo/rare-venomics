# Optional CPU reranker runtime

This environment serves the [advisory A07 pilot][qualification]. Ordinary
repository checks import the standard-library adapters and use test doubles.
Scientific and publisher environments do not install these dependencies.

## Qualified runtime candidate

The separate lock targets Linux x86-64 and Python 3.12.16. It pins all twenty
resolved distributions by version and exact wheel SHA-256. Install it in a
fresh environment with `pip install --require-hashes --only-binary=:all:`,
then run `pip check`. The adapter verifies installed versions on inference.

The model is `cross-encoder/ms-marco-MiniLM-L6-v2` at publisher revision
`233902d25c440f23af6f7d6e94d2946bac0bee0a`. [model-lock.json](model-lock.json)
binds the Apache-2.0 model's AVX2 quantized ONNX export and tokenizer. Their
combined download is 23,912,112 bytes. Weights are not committed.

The two assets are downloaded from the immutable publisher URL and checked
by size and SHA-256. Cache entries are rechecked; offline mode requires both.
No arbitrary model URL or remote model code is accepted.

## Invocation

Prepare the request through `scripts/advisory_triage.py prepare`, using
`--top-k 10` to include all seven curated labels and bounded context matches.
Then run the adapter with the optional environment's Python:

```sh
python scripts/advisory_reranker.py \
  --request request.json \
  --model-lock tools/triage-reranker/model-lock.json \
  --cache-dir /tmp/advisory-triage-model \
  --output scores.json

python scripts/advisory_triage.py finish \
  --request request.json --scores scores.json --output advisory.json
```

Use new output paths; existing receipts are not overwritten. `--offline`
prevents model downloads. A failed model run exits unsuccessfully and cannot
supply partial successful rankings. A zero-pair request performs no inference.

Inference uses CPUExecutionProvider, batches of eight, two intra-operation
threads and one inter-operation thread. Longest-first pair truncation is
bounded at 512 tokens. Receipts record original token lengths and truncation
counts, elapsed/inference time, process peak RSS, runtime versions and hashes.

The [workflow][workflow] uses only a free standard public Ubuntu runner,
read-only permissions and no inference service. It keeps JSON artifacts for
fourteen days and records actual runtime metadata in its job summary.

## Interpretation

Scores are raw uncalibrated relevance logits. A sigmoid or a large score does
not establish a probability that a label is correct. Rules retain priority;
model ranking cannot override explicit references or current path ownership.

The small label set is included in the workflow's shortlist. Package and
runbook retrieval still needs lexical or explicit-rule evidence, so the model
cannot recover candidates omitted at that stage. Negative cases expose
irrelevant suggestions. The pilot always abstains from automatic decisions.

The implementing agents wrote the development cases and expected matches.
They are not independent annotations, held-out tasks or evidence of production
label accuracy. Real-task evaluation and calibration remain open in the
[Conductor plan][plan]. No action label, issue closure, scientific readiness or
execution permission follows from this experiment.

[qualification]: ../../research/qualification/advisory-reranker-2026-12-17/README.md
[workflow]: ../../.github/workflows/advisory-triage.yml
[plan]: ../../conductor/tracks/t00-advisory-reranker/plan.md
