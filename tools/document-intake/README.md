# Optional document extraction runtime

This directory isolates CPU document evaluation from the repository's normal
Python environment. It accepts one controlled, single-frame PNG (at most
20 MiB and 16 million pixels). Source intake, eligibility checks and evaluation
belong to the repository's document-intake workflow; this adapter does not fetch
issue attachments, classify scientific evidence, change labels or publish data.

## Run

Use Python 3.12 on Linux x86_64. The two extras share a pinned CPU-only Torch
build; choose the backend you need. Docling additionally needs the operating
system packages `tesseract-ocr` and `tesseract-ocr-eng`.

From the repository root:

```sh
uv sync --project tools/document-intake --frozen --extra docling --python 3.12
uv run --project tools/document-intake --frozen --extra docling python \
  tools/document-intake/run_model.py --backend docling --prepare \
  --cache-dir /tmp/document-models
uv run --project tools/document-intake --frozen --extra docling python \
  tools/document-intake/run_model.py --backend docling --input page.png \
  --output /tmp/docling-result.json --cache-dir /tmp/document-models
```

Replace both `docling` selections with `paddle` for the optional recognizer.
Docling uses full-page Tesseract OCR. The default `--tesseract-psm 3`
renders at 216 DPI. The sparse-text comparison (`--tesseract-psm 11`)
renders at 400 DPI to help distinguish characters near table borders.
Both use the same input bytes. The larger render can increase memory use
and processing time. This comparison changes both resolution and
segmentation, so it cannot isolate the effect of segmentation alone.

The runtime records the mode, scale (DPI divided by 72) and embedded DPI
in `model_identity.ocr`. Synthetic evaluation verifies these settings
before accepting a result. It never uses the reference answers to
correct extracted text.

Model preparation is a separate network phase. It downloads only the exact
files and commit revisions in [model-lock.json](model-lock.json), without an
authentication token, and records each file's SHA-256 and byte size. Inference
checks that receipt before loading the local assets and enables Hugging Face
offline mode. A missing or changed asset returns a failed JSON result and a
nonzero exit code. The cache is partitioned by backend and model-lock hash.

Preparation output includes the observed per-file hashes and sizes. Inference
also records the SHA-256 of that preparation manifest, so the uploaded
preparation and inference receipts can be joined. These hashes verify stability
after downloading from a pinned revision; they do not independently authenticate
the initial bytes. This pilot uses a fresh controlled cache. Externally supplied
or reused caches require separately pinned expected asset hashes and explicit
path, regular-file and complete-inventory checks before admission.

The lock targets the optional Python environment only. No model weights are
committed. CPU wheels come from PyTorch's official CPU index. System Tesseract
is deliberately external: each Docling result records its executable version
and the English trained-data hash. The system package version is not
cryptographically pinned by the Python lock.

## Backends and licences

| Backend | Components | Scope |
| --- | --- | --- |
| Docling | Docling 2.159.1, Heron, TableFormer | Full-page OCR; layout,tables |
| Paddle | PaddleOCR-VL-1.8 via Transformers | Single crop, `OCR:` prompt |

Heron and Paddle weights use Apache-2.0. The selected TableFormer revision uses
**CDLA-Permissive-2.0**. That explicit component entry is limited
to this runtime;
it does not expand any repository-wide model licence allowlist. Docling code
uses MIT. See the exact model-card URLs in the model lock for upstream terms.

Paddle's direct Transformers recognizer does not include PP-DocLayoutV4 or the
Paddle page-assembly pipeline. Its single returned region is the supplied
image/crop extent, **not a detected text box**. Its table array is empty. The
adapter does not parse generated text into invented table cells.

## Output contract and limits

Results have `schema_version: 1`, `backend`, `status`, `text`, `regions`,
`tables`, `model_identity`, `error` and `metrics`. Status is `complete` or
`failed`; errors preserve an explanatory string. A complete extraction records
execution completion, not text correctness or scientific validation.

Region and table boxes use `normalized_top_left`: `[left, top, right, bottom]`
in fractions of the page dimensions. Page numbers are 1 for this single-page
adapter. Table cells retain zero-based, half-open row/column offsets and header
flags. Cells without an upstream bounding box keep `bbox: null`.

Metrics include wall-clock seconds and this Python process's peak RSS in KiB.
These include model integrity checking/import/loading, but exclude preparation
and dependency installation. Docling launches Tesseract child processes; their
memory is not included in the Python process RSS. Paddle also reports generated
token count and truncation. Reaching the 512-token cap without EOS is failed,
with its partial text preserved.

Docling's document timeout is 240 seconds. Use the workflow's outer process
deadline as well: model loading and preprocessing can occur outside the
document timeout. Model downloads and environment setup have their own workflow
budget. Resource use and extraction quality must be measured on the actual free
hosted runner; package/model size is not an inference benchmark.

## Verification

The lightweight tests exercise missing/corrupted model-cache refusal and
preparation's exact file/revision selection without installing a model stack or
downloading weights:

```sh
python3 -m unittest discover -s tools/document-intake -p 'test_*.py' -v
```

Actual model smoke results, runtime failures and
source/revision identities belong
in the package's execution receipt, not in a claim of general OCR accuracy.
