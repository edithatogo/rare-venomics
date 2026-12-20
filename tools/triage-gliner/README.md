# GLiNER CPU shadow runtime

This isolated runtime supplies the public-title experiment in
[the model contract](../../conductor/triage-gliner.json).
The standard-library adapter and its tests do not import Torch or GLiNER.
Only an explicit inference call loads the local model. Use the dedicated free
standard hosted CPU workflow for actual qualification.

## Pinned inputs and source verification

The model is fastino/gliner2.5-small-v1 at immutable revision
b5d42bf7dc7d01c40304ae4ed43c2f13c325a75b, Apache-2.0.
The distribution is gliner2 2.2.0 with its local extra.
The complete runtime snapshot contains five files:

| Asset | Bytes | Identity |
| --- | ---: | --- |
| config.json | 4,104 | Git blob SHA-1 |
| encoder_config/config.json | 856 | Git blob SHA-1 |
| model.safetensors | 295,567,700 | SHA-256 and LFS pointer Git blob SHA-1 |
| tokenizer.json | 8,341,713 | Git blob SHA-1 |
| tokenizer_config.json | 645 | Git blob SHA-1 |

The contract contains the full identities. Verification also computes and
returns SHA-256 for every file. The weight SHA-256 is
4ee982787ace270d4bf15dbcb28ced38e0aa201372347114ceedd6336055de2b.
The five payloads total 303,915,018 bytes; that is download size, not RAM use.

Official source evidence:

- [Immutable model tree][model-tree] and [model card][model-card].
- [Published GLiNER2 2.2.0][pypi] and [release notes][release].
- [Pinned local loader][loader] and [tokenizer loader][tokenizer-loader].
- [Exact processor transformation][processor].
- [Official weight LFS pointer][pointer]. Its Git blob identity matches
  the target revision's a3ca3da8aaeab701b006da5d093eb3593110ae50.

GLiNER2.5 uses the boundary architecture and AutoExtractor. The pinned library
loads encoder_config/config.json explicitly. Loading a verified plain local
directory avoids the upstream tokenizer helper's unforwarded remote revision.
The worker supplies the supported local-files-only and CPU options; it does
not pass unsupported trust_remote_code or use_safetensors arguments.

Verification rejects missing, changed, truncated or additional files, plus
symlinks in the model path or any ancestor. The worker requires the verified
safetensors payload; no alternative pickle weight file is admitted.

## Isolated installation and explicit acquisition

Use Linux x86_64 and Python 3.12. The hash lock was actually resolved with
uv 0.13.15. Keep the inference environment separate from tools/hf-release.

~~~sh
uv venv --python 3.12 "$RUNNER_TEMP/gliner-runtime"
uv pip sync --python "$RUNNER_TEMP/gliner-runtime/bin/python" \
  --torch-backend cpu --require-hashes --no-build \
  tools/triage-gliner/requirements.txt
uv pip check --python "$RUNNER_TEMP/gliner-runtime/bin/python"
"$RUNNER_TEMP/gliner-runtime/bin/python" \
  scripts/triage_gliner_runtime.py fetch \
  --contract conductor/triage-gliner.json \
  --model-dir "$RUNNER_TEMP/gliner-model"
~~~

The CPU backend flag is also required at installation: the lock records
Torch's CPU index as an annotation, not a global extra index. Do not combine
--no-build with --only-binary; this uv release treats them as conflicting
options. --no-build prevents source builds.

The fetch command uses only the fixed public Hugging Face model revision
and five allowlisted paths. It needs no token. It bounds downloads by manifest
size, verifies temporary files before promotion and refuses to replace an
existing mismatched file. Normal verification and inference never fetch assets.
Do not put other files or Hub cache metadata in the model directory.

To deliberately regenerate the transitive lock with the same resolver:

~~~sh
uv pip compile tools/triage-gliner/requirements.in \
  --python-version 3.12 --python-platform x86_64-unknown-linux-gnu \
  --generate-hashes --torch-backend cpu --no-build \
  --emit-index-url --emit-index-annotation --no-strip-extras \
  --output-file tools/triage-gliner/requirements.txt
~~~

Review the resulting dependency changes and qualify the new lock in a clean
hosted environment before receiving it. A successful resolver run alone does
not establish successful model loading, inference, accuracy or runtime cost.
See the [resolution receipt](resolution.json) for actual local outcomes.

The 17 December executor replay completed a clean hash-enforced installation,
the actual AutoExtractor import, and verification of all five model assets.
Its two real 20-case evaluation attempts ended in SIGKILL without a report.
The second attempt matched the hosted thread settings and recorded child
maximum RSS of 1,085,492 KiB. The exact kill cause is unconfirmed: cgroup
memory events were unavailable. These observations do not establish completed
inference or a model memory requirement. The later hosted run and frozen
comparison below supersede that execution hold; the original failures remain.

## Inference and public output

The worker validates the contract's title byte limit, case count, label and
entity allowlists and score thresholds. It loads the verified snapshot with
offline Hub/Transformers settings, CPU standard attention, no compilation or
FP16 quantization, and evaluation mode. It uses at most two Torch CPU threads.
The hosted job sets OMP_NUM_THREADS=2, MKL_NUM_THREADS=2 and
TOKENIZERS_PARALLELISM=false before starting Python.

Before each model call, it runs the library's actual full processor transform
without truncation. Both the combined schema-plus-title input IDs and the
title word-token count must fit max_len. Oversize input fails explicitly.
This matters because the upstream inference max_len option caps word tokens;
it does not itself guarantee a complete schema-plus-text input.

Outputs contain only case indexes, allowlisted labels, numeric scores,
allowlisted entity types, character offsets and SHA-256 of verified literals.
An entity is admitted only when its returned literal exactly equals the
original title slice. No title or entity text is returned. Dependency stdout,
stderr and logging are redirected during execution, and errors use fixed
diagnostic codes. The in-process boundary covers synchronous Python logging,
stream writes and native writes to file descriptors 1 and 2. Native stdio is
flushed before redirection and before restoring the descriptors. Regression
tests exercise direct descriptor writes and buffered libc printf, including
restoration after exceptions.

The [hosted workflow](../../.github/workflows/a07-gliner-shadow.yml) also
captures the complete inference process's stdout and stderr in private
temporary files, covering later process-finalization diagnostics. Only the
validated report directory is uploaded. The in-process tests do not establish
the absence of arbitrary dependency behavior outside their exercised boundary.

Timing separates model loading from schema preparation, tokenization,
inference and projection. max_rss_kib is Linux process-wide maximum resident
memory, including earlier work in that process; it is not incremental model
RAM. The Python version, checked GLiNER version, CPU device and case count are
reported. These measurements establish engineering behavior only.
Advisory thresholds remain uncalibrated; the exposed development comparison
does not qualify label accuracy. The runtime grants no label-writing,
issue-closing,
scientific admission or clinical authority.

[model-tree]: https://huggingface.co/fastino/gliner2.5-small-v1/tree/b5d42bf7dc7d01c40304ae4ed43c2f13c325a75b
[model-card]: https://huggingface.co/fastino/gliner2.5-small-v1
[pypi]: https://pypi.org/project/gliner2/2.2.0/
[release]: https://github.com/fastino-ai/GLiNER2/releases/tag/v2.2.0
[loader]: https://github.com/fastino-ai/GLiNER2/blob/v2.2.0/gliner2/models/boundary/model.py
[tokenizer-loader]: https://github.com/fastino-ai/GLiNER2/blob/v2.2.0/gliner2/models/base.py
[processor]: https://github.com/fastino-ai/GLiNER2/blob/v2.2.0/gliner2/processor.py
[pointer]: https://huggingface.co/fastino/gliner2.5-small-v1/raw/0f9bfda3394fe71b6e2cd479b98d08eca5ba6f0b/model.safetensors

## 20 December — preserve scores before advisory filtering

The [18 December hosted comparison][hosted-comparison] completed on a free
standard CPU runner at source
`d2ebb02f5ca976fc031a822063255a2d9ccc7ff2`. It evaluated 20 titles,
with 19 scored cases and one unresolved case excluded. Model loading took
11.037385 seconds and inference plus projection took 13.866065 seconds.
Process-wide maximum RSS was 1,107,732 KiB. The model abstained on every scored
case at the unchanged 0.8 advisory threshold; the rule baseline exactly matched
17 of 19. This supersedes the earlier unexecuted-model status while preserving
the failed attempts. It is an exposed development comparison, not independent
human review or held-out qualification.

The pinned [upstream decoder][score-decoder] returns its highest-scoring label
when no label reaches its multi-label cutoff. The earlier runtime then removed
that below-threshold score, so the report could not explain the abstentions.
The [upstream processor][score-processor] does not include the decoder cutoff
in the model-facing schema tokens. The current diagnostic continuation requests
all classification scores with a zero decoder cutoff, validates the complete
configured vocabulary and preserves the scores in the existing report.

The advisory threshold remains 0.8. The downstream adapter alone derives
`suggested_labels` from the retained `label_scores`. Zero is an output-selection
setting, not an acceptance threshold. Model weights, runtime lock, title bounds,
entity threshold and no-write authority remain unchanged. Missing, duplicated,
unknown or invalid classification scores fail closed. No expected annotations
are passed to inference.

At initial preparation, a fresh hosted run was required to inspect the complete
score vectors and determine the next diagnostic step. The previous comparison
did not establish why the scores failed the cutoff, calibrate a lower
threshold, or qualify automatic labels.

[hosted-comparison]: https://github.com/edithatogo/rare-venomics/actions/runs/50251385895/job/154987347044
[score-decoder]: https://github.com/fastino-ai/GLiNER2/blob/ed9963f2463609634e42116ba2b137d2bbfede04/gliner2/inference/runtime.py
[score-processor]: https://github.com/fastino-ai/GLiNER2/blob/ed9963f2463609634e42116ba2b137d2bbfede04/gliner2/processor.py

## 20 December — receiving and manual observation

[PR #374][pilot-receiving] received the original software and CPU runtime.
Actual installed-hook replay passed all 44 full Strict checks, followed by
successful receiving-main Strict and model runs. The [qualification
record][qualification] retains their source identities, live observations
and the original failures.

The [candidate diagnostic run][diagnostic-run] at tested merge
`4e05bda0155993890b08eb9e2f337722ad6aa07b` retained all 340 classification
scores across 20 titles, with maximum 0.7751841545 and none reaching 0.8.
All 19 scored development cases still abstained. This establishes diagnostic
completeness on that source, not useful labels or calibrated confidence.

The A07 caller limits GLiNER observation to explicit manual `gliner-shadow`
runs on trusted `main`. The deterministic weekly observer continues.
The dedicated GLiNER workflow retains relevant-change PR/main evaluation
and its manual `observe` and `evaluate` modes. Current-candidate native-hook,
hosted and receiving checks remain required; prior runs qualify their own
source. Independent label and entity quality remain unaccepted.

[pilot-receiving]: https://github.com/edithatogo/rare-venomics/pull/374
[diagnostic-run]: https://github.com/edithatogo/rare-venomics/actions/runs/50566485430
[qualification]: ../../research/qualification/gliner-triage-2026-12-17/README.md
