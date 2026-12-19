#!/usr/bin/env python3
"""Encode bounded public triage records with optional, pinned CPU models.

The output contains vectors and receipts only. Held-out retrieval quality and
ONNX/reference numerical qualification remain separate from successful execution.
Optional libraries are imported after content and asset integrity checks.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
import platform
import re
import resource
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol, cast

ROOT = Path(__file__).resolve().parents[1]
MODEL_LOCK = ROOT / "tools/dense-retrieval/model-lock.json"
REQUIREMENTS = ROOT / "tools/triage-reranker/requirements-linux-x64-py312.lock"
MODEL_LOCK_SHA256 = "413f1ed980801e1ad0e680683373d54b2bb6e597a1838223006a34abc2efc6d1"
REQUIREMENTS_SHA256 = "9ee0ed3e5f0895eb4390ad0d55e7bbc6a3b66e4673286fd4ba91c57ff68c3f52"
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_TEXT_BYTES = 256 * 1024
MAX_RECORDS = 4096
MAX_CHUNKS = 8192
CHUNK_WORDS = 96
BATCH_SIZE = 8
Record = dict[str, Any]


class Backend(Protocol):
    """A fake implementation permits stdlib-only orchestration tests."""

    versions: dict[str, str]
    diagnostics: dict[str, int]

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _regular_path(path: Path) -> None:
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("symlinked input, output, or cache paths are unsupported")


def _read_bounded(path: Path, limit: int) -> bytes:
    _regular_path(path)
    if not path.is_file():
        raise ValueError("input must be a regular file")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("input exceeds its byte limit")
    return raw


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _parse_json(raw: bytes) -> Record:
    value: object = json.loads(raw, object_pairs_hook=_unique_object)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return cast(Record, value)


def reject_symlinks(path: Path) -> None:
    """Reject links anywhere in an input, output or cache path."""
    _regular_path(path)


def read_bounded(path: Path, limit: int) -> bytes:
    """Read a regular unlinked file using an explicit positive byte bound."""
    if type(limit) is not int or limit <= 0:
        raise ValueError("input byte limit must be a positive integer")
    return _read_bounded(path, limit)


def parse_json_object(raw: bytes) -> Record:
    """Parse an object and reject duplicate keys at every nesting level."""
    return _parse_json(raw)


def content_digest(value: Record, field: str) -> str:
    """Hash the complete canonical record, excluding only its digest field."""
    raw = json.dumps(
        {key: item for key, item in value.items() if key != field},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("input exceeds its byte limit")
    return hashlib.sha256(raw).hexdigest()


def _records(value: Record, group: str, digest_field: str, text_field: str) -> list[Record]:
    if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise ValueError("unsupported input schema")
    if value.get(digest_field) != content_digest(value, digest_field):
        raise ValueError(f"{digest_field} does not match the input content")
    rows: object = value.get(group)
    if not isinstance(rows, list) or len(cast(list[object], rows)) > MAX_RECORDS:
        raise ValueError("input record list is absent or exceeds its limit")
    checked: list[Record] = []
    seen: set[str] = set()
    for item in cast(list[object], rows):
        if not isinstance(item, dict):
            raise ValueError("input records must be objects")
        row = cast(Record, item)
        identity, title, text = row.get("id"), row.get("title"), row.get(text_field)
        if not isinstance(identity, str) or not identity or identity in seen:
            raise ValueError("record identities must be nonempty and unique")
        if not isinstance(title, str) or not isinstance(text, str):
            raise ValueError("record title and current text must be strings")
        if not (title + text).strip() or len((title + text).encode("utf-8")) > MAX_TEXT_BYTES:
            raise ValueError("record text is empty or exceeds its byte limit")
        seen.add(identity)
        checked.append(row)
    return checked


def split_chunks(title: str, text: str) -> list[str]:
    """Keep paragraph order and all words, with at most 96 words per chunk."""
    words = (title + "\n\n" + text).split()
    return [
        " ".join(words[offset : offset + CHUNK_WORDS])
        for offset in range(0, len(words), CHUNK_WORDS)
    ]


def _unit_vector(values: list[float], dimensions: int) -> list[float]:
    if len(values) != dimensions or any(
        type(value) not in (int, float) or not math.isfinite(value) for value in values
    ):
        raise ValueError("backend returned an invalid embedding")
    norm = math.sqrt(math.fsum(value * value for value in values))
    if not math.isfinite(norm) or norm <= 1e-12:
        raise ValueError("embedding has zero or invalid norm")
    return [float(value / norm) for value in values]


def _aggregate(vectors: list[list[float]], dimensions: int) -> list[float]:
    if not vectors:
        raise ValueError("cannot aggregate an empty record")
    return _unit_vector(
        [math.fsum(row[index] for row in vectors) / len(vectors) for index in range(dimensions)],
        dimensions,
    )


def load_model_lock(model: str) -> Record:
    model = "bge-small" if model == "bge" else model
    raw = _read_bounded(MODEL_LOCK, 32 * 1024)
    if hashlib.sha256(raw).hexdigest() != MODEL_LOCK_SHA256:
        raise ValueError("model lock differs from its reviewed hash")
    if hashlib.sha256(_read_bounded(REQUIREMENTS, 32 * 1024)).hexdigest() != REQUIREMENTS_SHA256:
        raise ValueError("optional runtime differs from its reviewed hash")
    models = cast(dict[str, Record], _parse_json(raw)["models"])
    if model not in models:
        raise ValueError("unsupported dense model")
    return models[model]


def _checked_asset(path: Path, size: int, sha256: str) -> None:
    _regular_path(path)
    if not path.is_file() or path.stat().st_size != size:
        raise ValueError("cached model asset has the wrong type or size")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(64 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != sha256:
        raise ValueError("cached model asset has the wrong SHA-256")


def cached_asset(cache: Path, spec: Record, name: str, *, offline: bool) -> tuple[Path, bool]:
    """Receive one fixed publisher asset and verify cached bytes on every use."""
    assets = cast(dict[str, Record], spec["assets"])
    if name not in assets:
        raise ValueError("unsupported model asset")
    pin = assets[name]
    size, sha256 = cast(int, pin["size_bytes"]), cast(str, pin["sha256"])
    target = cache / spec["revision"] / name
    _regular_path(target)
    if target.exists():
        _checked_asset(target, size, sha256)
        return target, True
    if offline:
        raise ValueError("required model asset is absent from the offline cache")
    target.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{spec['model_id']}/resolve/{spec['revision']}/{name}"
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
            total = 0
            with urllib.request.urlopen(url, timeout=30) as response:
                while block := response.read(min(64 * 1024, size - total + 1)):
                    total += len(block)
                    if total > size:
                        raise ValueError("model download exceeds its pinned byte limit")
                    stream.write(block)
        _checked_asset(temporary, size, sha256)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return target, False


def runtime_versions() -> dict[str, str]:
    if sys.version_info[:2] != (3, 12) or sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("optional inference requires Linux x86-64 and Python 3.12")
    versions: dict[str, str] = {}
    for line in _read_bounded(REQUIREMENTS, 32 * 1024).decode("utf-8").splitlines():
        match = re.fullmatch(r"([\w.-]+)==([^ ]+) --hash=sha256:[0-9a-f]{64}", line)
        if match is None:
            raise ValueError("invalid optional runtime lock entry")
        name, expected = match.groups()
        installed = importlib.metadata.version(name)
        if installed != expected:
            raise ValueError(f"optional runtime version mismatch: {name}")
        versions[name] = installed
    return versions


class OnnxBackend:
    """Direct CPU inference using publisher token embeddings and pooling rules."""

    def __init__(self, model_path: Path, tokenizer_path: Path, spec: Record) -> None:
        self.versions = runtime_versions()
        self.spec = spec
        self.diagnostics = {
            "truncated_chunks": 0,
            "maximum_original_chunk_tokens": 0,
            "tokens_before_truncation": 0,
            "tokens_after_truncation": 0,
        }
        self.numpy = importlib.import_module("numpy")
        onnx = importlib.import_module("onnxruntime")
        tokenizers = importlib.import_module("tokenizers")
        tokenizer = tokenizers.Tokenizer.from_file(str(tokenizer_path))
        tokenizer.padding = tokenizers.Padding(direction="right", pad_id=0, pad_token="[PAD]")
        tokenizer.truncation = tokenizers.Truncation(
            max_length=spec["max_tokens"], strategy="longest_first", direction="right"
        )
        self.tokenizer = tokenizer.compile()
        options = onnx.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.execution_mode = onnx.ExecutionMode.ORT_SEQUENTIAL
        self.session = onnx.InferenceSession(
            str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
        )
        inputs = self.session.get_inputs()
        if {node.name for node in inputs} != {"input_ids", "attention_mask", "token_type_ids"}:
            raise ValueError("model has unexpected inputs")
        if any(node.type != "tensor(int64)" or len(node.shape) != 2 for node in inputs):
            raise ValueError("model has unexpected input types or ranks")
        self.output_name = spec.get("output_name", "last_hidden_state")
        pooled_graph = spec["pooling"] == "graph_cls_l2"
        expected_name = "sentence_embedding" if pooled_graph else "last_hidden_state"
        expected_rank = 2 if pooled_graph else 3
        if self.output_name != expected_name or spec["pooling"] not in {
            "cls",
            "attention_mask_mean",
            "graph_cls_l2",
        }:
            raise ValueError("model has an unsupported pooling or output contract")
        outputs = [node for node in self.session.get_outputs() if node.name == self.output_name]
        if (
            len(outputs) != 1
            or outputs[0].type != "tensor(float)"
            or len(outputs[0].shape) != expected_rank
            or outputs[0].shape[-1] != spec["dimensions"]
        ):
            raise ValueError("model has an unexpected embedding output")

    def embed(self, texts: list[str]) -> list[list[float]]:
        original = self.tokenizer.encode_batch(texts, padding=None, truncation=None)
        lengths = [len(row.ids) for row in original]
        limit = cast(int, self.spec["max_tokens"])
        self.diagnostics["truncated_chunks"] += sum(length > limit for length in lengths)
        self.diagnostics["maximum_original_chunk_tokens"] = max(
            [self.diagnostics["maximum_original_chunk_tokens"], *lengths]
        )
        self.diagnostics["tokens_before_truncation"] += sum(lengths)
        encoded = self.tokenizer.encode_batch(texts)
        self.diagnostics["tokens_after_truncation"] += sum(
            sum(row.attention_mask) for row in encoded
        )
        feed = {
            "input_ids": self.numpy.asarray([row.ids for row in encoded], dtype=self.numpy.int64),
            "attention_mask": self.numpy.asarray(
                [row.attention_mask for row in encoded], dtype=self.numpy.int64
            ),
            "token_type_ids": self.numpy.asarray(
                [row.type_ids for row in encoded], dtype=self.numpy.int64
            ),
        }
        hidden = self.session.run([self.output_name], feed)[0]
        expected = (
            (len(texts), self.spec["dimensions"])
            if self.spec["pooling"] == "graph_cls_l2"
            else (len(texts), feed["input_ids"].shape[1], self.spec["dimensions"])
        )
        if hidden.shape != expected:
            raise ValueError("inference returned an unexpected embedding shape")
        if self.spec["pooling"] == "graph_cls_l2":
            pooled = hidden
        elif self.spec["pooling"] == "cls":
            pooled = hidden[:, 0, :]
        else:
            mask = feed["attention_mask"].astype(self.numpy.float32)[..., None]
            pooled = (hidden * mask).sum(axis=1) / self.numpy.maximum(mask.sum(axis=1), 1e-9)
        return cast(list[list[float]], pooled.tolist())


def encode(
    corpus: Record,
    queries: Record,
    cache_dir: Path,
    model: str = "minilm",
    offline: bool = False,
    *,
    backend_factory: Callable[[Path, Path, Record], Backend] = OnnxBackend,
) -> Record:
    """Verify both inputs, encode every chunk, and return one vector per record."""
    started = time.perf_counter()
    documents = _records(corpus, "documents", "corpus_sha256", "text")
    questions = _records(queries, "items", "queries_sha256", "current_text")
    spec = load_model_lock(model)
    dimensions = cast(int, spec["dimensions"])
    texts: list[str] = []
    identities: list[tuple[str, str, int, int]] = []
    for group, rows, field, prefix in (
        ("documents", documents, "text", spec["document_prefix"]),
        ("queries", questions, "current_text", spec["query_prefix"]),
    ):
        for row in rows:
            chunks = split_chunks(row["title"], row[field])
            start = len(texts)
            texts.extend(prefix + chunk for chunk in chunks)
            identities.append((group, row["id"], start, len(texts)))
    if len(texts) > MAX_CHUNKS:
        raise ValueError("input exceeds the total chunk limit")
    vectors: list[list[float]] = []
    versions: dict[str, str] = {}
    diagnostics = {
        "truncated_chunks": 0,
        "maximum_original_chunk_tokens": 0,
        "tokens_before_truncation": 0,
        "tokens_after_truncation": 0,
    }
    cache_receipts: list[Record] = []
    inference_seconds = 0.0
    if texts:
        paths: dict[str, Path] = {}
        for name, pin in cast(dict[str, Record], spec["assets"]).items():
            paths[name], hit = cached_asset(Path(cache_dir), spec, name, offline=offline)
            cache_receipts.append({"name": name, **pin, "hit": hit})
        backend = backend_factory(
            paths[spec.get("model_asset", "onnx/model.onnx")], paths["tokenizer.json"], spec
        )
        versions = backend.versions
        inference_started = time.perf_counter()
        for offset in range(0, len(texts), BATCH_SIZE):
            batch = texts[offset : offset + BATCH_SIZE]
            predicted = backend.embed(batch)
            if len(predicted) != len(batch):
                raise ValueError("backend returned a partial embedding batch")
            vectors.extend(_unit_vector(row, dimensions) for row in predicted)
        inference_seconds = time.perf_counter() - inference_started
        diagnostics = dict(backend.diagnostics)
        if set(diagnostics) != {
            "truncated_chunks",
            "maximum_original_chunk_tokens",
            "tokens_before_truncation",
            "tokens_after_truncation",
        } or any(type(value) is not int or value < 0 for value in diagnostics.values()):
            raise ValueError("backend returned invalid token diagnostics")
    output: dict[str, list[Record]] = {"documents": [], "queries": []}
    for group, identity, start, stop in identities:
        output[group].append(
            {"id": identity, "vector": _aggregate(vectors[start:stop], dimensions)}
        )
    holds = ["held_out_real_cases_not_qualified", "onnx_reference_numerics_not_qualified"]
    if diagnostics["truncated_chunks"]:
        holds.append("token_truncation_observed")
    receipt: Record = {
        "schema_version": 1,
        "corpus_sha256": corpus["corpus_sha256"],
        "queries_sha256": queries["queries_sha256"],
        "embedding_spec": {
            **spec,
            "backend": "onnxruntime-cpu",
            "model_lock_sha256": MODEL_LOCK_SHA256,
            "requirements_sha256": REQUIREMENTS_SHA256,
            "chunking": {
                "method": "paragraph_order_whitespace",
                "max_words": CHUNK_WORDS,
                "input": "title_then_current_text",
                "aggregation": "mean_of_l2_chunk_vectors_then_l2",
            },
        },
        **output,
        "quality_qualified": False,
        "quality_holds": holds,
        "diagnostics": {
            **diagnostics,
            "document_chunks": sum(
                stop - start for group, _, start, stop in identities if group == "documents"
            ),
            "query_chunks": sum(
                stop - start for group, _, start, stop in identities if group == "queries"
            ),
            "elapsed_seconds": time.perf_counter() - started,
            "inference_seconds": inference_seconds,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "peak_rss_scope": "process_high_water_mark",
            "runtime_versions": versions,
            "runtime_identity": {
                "python": platform.python_version(),
                "platform": sys.platform,
                "architecture": platform.machine(),
            },
            "cache": {"offline": offline, "assets": cache_receipts},
        },
    }
    receipt["receipt_sha256"] = content_digest(receipt, "receipt_sha256")
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument(
        "--model", choices=("minilm", "bge", "bge-small", "medembed-small-int8"), default="minilm"
    )
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        receipt = encode(
            _parse_json(_read_bounded(args.corpus, MAX_INPUT_BYTES)),
            _parse_json(_read_bounded(args.queries, MAX_INPUT_BYTES)),
            args.cache_dir,
            args.model,
            args.offline,
        )
        output = cast(Path, args.output)
        _regular_path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(
                    (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode("utf-8")
                )
            os.replace(temporary, output)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    except (OSError, ValueError, TypeError, ImportError) as exc:
        print(f"dense encoder failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
