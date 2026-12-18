# Observe-only routing runtime

This isolated environment runs the pinned BGE-small English embedding baseline
on the repository's manually requested, free public GitHub-hosted Linux CPU job.
It has no model-service API, generation endpoint, GitHub write credentials or
issue-labelling operation. The classifier produces a candidate for evaluation;
it has not been qualified to assign labels automatically.

## Reproducible environment

Use Python 3.12.16 and the checked-in lock:

```sh
uv sync --project tools/triage-routing --frozen --python 3.12.16 --no-build
tools/triage-routing/.venv/bin/python scripts/triage_route_model.py \
  --requests "$RUNNER_TEMP/triage/requests.json" \
  --routes conductor/triage-routes.json \
  --models conductor/triage-models.json \
  --output "$RUNNER_TEMP/triage/predictions.json" \
  --cache-dir "$RUNNER_TEMP/triage/model-cache"
```

The ML packages load lazily, so ordinary unit tests and the empty-request path
use the standard library alone. The model environment is separate from
`tools/hf-release`. The real backend checks the Python patch version and
the exact three direct dependency versions. ONNX uses CPUExecutionProvider,
two intra-operation threads and one inter-operation thread, with a batch size
of one. The workflow supplies a separate process timeout; the adapter also checks
its 360-second budget between calls. A native inference call or a download is
ultimately bounded by that external process timeout.

## Model and input integrity

`conductor/triage-models.json` pins the upstream commit, byte size and SHA256
of the ONNX weights and each auxiliary file. Downloads contain only these static
model URLs. Input text is never transmitted to a remote inference service.
Cached files are rehashed before loading. A corrupt cache fails closed; it is
not silently replaced. Partial or oversized downloads are removed.

The real backend requires the designated GitHub-hosted Linux X64 repository
environment and a cache below RUNNER_TEMP. Do not persist that cache as a
cross-run Actions cache. Use `--offline` for verified-cache-only execution;
a cache miss produces unavailable predictions without a network request.

The ephemeral requests envelope binds the exact UTF-8 text with input_sha256.
It also carries the immutable source revision, route-policy digest and the
evaluator's cases-manifest digest. This adapter verifies the text and policy
bindings; it carries the cases digest as a correlation identifier because the
original cases manifest is not one of its inputs. There are at most 100 cases,
4000 characters per case and 512 model tokens. Empty, mismatched or oversized
texts are held without inference. Token-truncated text is held after tokenization.
No raw request text, route reference text or caught exception string is written
to predictions, receipts or diagnostics.

## Candidate semantics and receipt

Each route's description and examples form one reference text. Both the
reference and request use BGE's first-token (CLS) output, L2 normalized to 384
dimensions. The highest cosine similarity identifies the candidate route;
a tied top score, invalid embedding, runtime failure or timeout abstains.
No threshold or probability calibration is claimed.

`predictions.json` contains only the evaluator's finite schema: case ID,
input hash, status and a route ID for an ok result. Its sibling
`predictions.receipt.json` records the input/config/model hashes, model revision,
runtime limits, model-call count, token truncation, cosine similarity/margin,
elapsed times and peak process RSS. Scores are explicitly marked uncalibrated.
A ready runtime does not establish classification quality.

Exit codes are 0 for completed candidate/invalid-case results (including no
requests), 1 for unavailable or timed-out inference with result files, and 2 for
invalid envelopes/configuration or file access. The caller must preserve
abstention when either expected output is missing or the command is interrupted.

## Upstream sources and qualification

The baseline is
[BAAI/bge-small-en-v1.5 at the pinned revision](https://huggingface.co/BAAI/bge-small-en-v1.5/tree/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a).
Its [model card and MIT declaration](https://huggingface.co/BAAI/bge-small-en-v1.5/blob/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a/README.md)
describe normalization, the 512-token limit and the embedding method. This is a
semantic similarity baseline, not an issue-trained classifier.

The manifest also records the official
[Arch-Router Q4_K_M file](https://huggingface.co/katanemo/Arch-Router-1.5B.gguf/tree/bd9b1caf68e4b53aa9eee3ee949208f18a053c86).
That comparator is disabled and has no runtime adapter. Its
[pinned April 2, 2026 community licence](https://huggingface.co/katanemo/Arch-Router-1.5B.gguf/blob/bd9b1caf68e4b53aa9eee3ee949208f18a053c86/LICENSE)
requires separate licence qualification; its use is not implied by pinning it.

Unit tests mock the network and model runtime. Real weights must be exercised
only in the free public hosted CPU job. Held-out adjudicated repository cases,
measured CPU runtime and explicit threshold calibration remain required before
any proposal to activate automatic labelling.
