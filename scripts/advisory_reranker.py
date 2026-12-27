#!/usr/bin/env python3
"""Run the pinned optional CPU reranker for bounded advisory triage requests.

Scores express uncalibrated relevance. This process cannot label, close, merge,
dispatch work, change Conductor readiness, or admit scientific data. Optional
model libraries are imported only after request and source-pin validation.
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
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, cast

from advisory_triage import validate_request

ROOT = Path(__file__).resolve().parents[1]
MODEL_LOCK = ROOT / "tools/triage-reranker/model-lock.json"
REQUIREMENTS = ROOT / "tools/triage-reranker/requirements-linux-x64-py312.lock"
REQUIREMENTS_SHA256 = "9ee0ed3e5f0895eb4390ad0d55e7bbc6a3b66e4673286fd4ba91c57ff68c3f52"
MODEL_ID = "cross-encoder/ms-marco-MiniLM-L6-v2"
MODEL_REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
BACKEND = "onnxruntime-cpu"
SCORE_SEMANTICS = "uncalibrated_relevance_logit"
ASSETS = {
    "onnx/model_quint8_avx2.onnx": {
        "size_bytes": 23_200_716,
        "sha256": "c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9",
    },
    "tokenizer.json": {
        "size_bytes": 711_396,
        "sha256": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    },
}
MAX_REQUEST_BYTES = 4 * 1024 * 1024
MAX_PAIRS = 512
BATCH_SIZE = 8
MAX_TOKENS = 512
THREADS = 2
Record = dict[str, Any]
Pair = tuple[str, str]


class Backend(Protocol):
    """The small inference boundary permits offline orchestration tests."""

    versions: dict[str, str]
    diagnostics: dict[str, int]

    def predict(self, pairs: list[Pair]) -> list[float]: ...


def _regular_path(path: Path) -> None:
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("symlinked input, output, or cache paths are unsupported")


def _read_bounded(path: Path, limit: int) -> bytes:
    _regular_path(path)
    if not path.is_file():
        raise ValueError("input must be a regular file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("input exceeds its byte limit")
    return data


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _parse_json(raw: bytes) -> object:
    return cast(object, json.loads(raw, object_pairs_hook=_unique_json_object))


def load_model_lock(path: Path) -> str:
    """A supplied lock must select the reviewed assets, never arbitrary URLs."""
    raw = _read_bounded(path, 16 * 1024)
    actual = _parse_json(raw)
    expected = {
        "schema_version": 1,
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "source_url": f"https://huggingface.co/{MODEL_ID}/tree/{MODEL_REVISION}",
        "license": "Apache-2.0",
        "backend": BACKEND,
        "score_semantics": SCORE_SEMANTICS,
        "assets": ASSETS,
        "runtime": {
            "python": "3.12",
            "platform": "linux",
            "architecture": "x86_64",
            "requirements_sha256": REQUIREMENTS_SHA256,
        },
    }
    if (
        not isinstance(actual, dict)
        or type(cast(Record, actual).get("schema_version")) is not int
        or actual != expected
    ):
        raise ValueError("model lock differs from the reviewed source and runtime pins")
    if hashlib.sha256(_read_bounded(REQUIREMENTS, 32 * 1024)).hexdigest() != REQUIREMENTS_SHA256:
        raise ValueError("optional runtime requirements differ from their reviewed hash")
    return hashlib.sha256(raw).hexdigest()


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


def cached_asset(cache: Path, name: str, *, offline: bool) -> Path:
    """Receive only an immutable publisher asset, with an atomic verified cache."""
    if name not in ASSETS:
        raise ValueError("unsupported model asset")
    pin = ASSETS[name]
    size, sha256 = cast(int, pin["size_bytes"]), cast(str, pin["sha256"])
    target = cache / MODEL_REVISION / name
    _regular_path(target)
    if target.exists():
        _checked_asset(target, size, sha256)
        return target
    if offline:
        raise ValueError("required model asset is absent from the offline cache")
    target.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{name}"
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
    return target


def runtime_versions() -> dict[str, str]:
    """Check the complete optional lock without adding it to Strict Python."""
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
    """Direct CPU inference on the two pinned files; no remote model code."""

    def __init__(self, model: Path, tokenizer_path: Path) -> None:
        self.versions = runtime_versions()
        self.diagnostics = {"truncated_pairs": 0, "maximum_original_pair_tokens": 0}
        self.numpy = importlib.import_module("numpy")
        onnx = importlib.import_module("onnxruntime")
        tokenizers = importlib.import_module("tokenizers")
        tokenizer = tokenizers.Tokenizer.from_file(str(tokenizer_path))
        tokenizer.padding = tokenizers.Padding(direction="right", pad_id=0, pad_token="[PAD]")
        tokenizer.truncation = tokenizers.Truncation(
            max_length=MAX_TOKENS, strategy="longest_first", direction="right"
        )
        self.tokenizer = tokenizer.compile()
        options = onnx.SessionOptions()
        options.intra_op_num_threads = THREADS
        options.inter_op_num_threads = 1
        options.execution_mode = onnx.ExecutionMode.ORT_SEQUENTIAL
        self.session = onnx.InferenceSession(
            str(model), sess_options=options, providers=["CPUExecutionProvider"]
        )
        inputs = [(node.name, node.type, node.shape) for node in self.session.get_inputs()]
        outputs = [(node.name, node.type, node.shape) for node in self.session.get_outputs()]
        expected_inputs = [
            (name, "tensor(int64)", ["batch_size", "sequence_length"])
            for name in ("input_ids", "attention_mask", "token_type_ids")
        ]
        if inputs != expected_inputs or outputs != [("logits", "tensor(float)", ["batch_size", 1])]:
            raise ValueError("model input/output contract differs from the qualified graph")

    def predict(self, pairs: list[Pair]) -> list[float]:
        original = self.tokenizer.encode_batch(pairs, padding=None, truncation=None)
        lengths = [len(row.ids) for row in original]
        self.diagnostics["truncated_pairs"] += sum(length > MAX_TOKENS for length in lengths)
        self.diagnostics["maximum_original_pair_tokens"] = max(
            [self.diagnostics["maximum_original_pair_tokens"], *lengths]
        )
        encodings = self.tokenizer.encode_batch(pairs)
        feed = {
            "input_ids": self.numpy.asarray([row.ids for row in encodings], dtype=self.numpy.int64),
            "attention_mask": self.numpy.asarray(
                [row.attention_mask for row in encodings], dtype=self.numpy.int64
            ),
            "token_type_ids": self.numpy.asarray(
                [row.type_ids for row in encodings], dtype=self.numpy.int64
            ),
        }
        result = self.session.run(["logits"], feed)[0]
        if result.shape != (len(pairs), 1):
            raise ValueError("inference returned an unexpected score shape")
        rows = cast(list[list[float]], result.tolist())
        return [float(row[0]) for row in rows]


def score_request(
    request: Record,
    cache_dir: Path,
    *,
    model_lock: Path = MODEL_LOCK,
    offline: bool = False,
    backend_factory: Callable[[Path, Path], Backend] = OnnxBackend,
) -> Record:
    """Score every candidate once; failures cannot become partial successful receipts."""
    started = time.perf_counter()
    started_at = datetime.now(UTC).isoformat()
    checked = validate_request(request)
    model_lock_sha256 = load_model_lock(model_lock)
    pairs: list[Pair] = []
    identities: list[tuple[str, str]] = []
    for item in checked["items"]:
        for candidate in item["candidates"]:
            pairs.append((item["query"], candidate["text"]))
            identities.append((item["id"], candidate["id"]))
    if len(pairs) > MAX_PAIRS or len(set(identities)) != len(identities):
        raise ValueError("request exceeds the unique inference pair limit")
    scores: list[Record] = []
    versions: dict[str, str] = {}
    diagnostics = {"truncated_pairs": 0, "maximum_original_pair_tokens": 0}
    inference_seconds = 0.0
    if pairs:
        assets = {name: cached_asset(cache_dir, name, offline=offline) for name in ASSETS}
        backend = backend_factory(assets["onnx/model_quint8_avx2.onnx"], assets["tokenizer.json"])
        versions = backend.versions
        inference_started = time.perf_counter()
        for offset in range(0, len(pairs), BATCH_SIZE):
            batch = pairs[offset : offset + BATCH_SIZE]
            predicted = backend.predict(batch)
            if len(predicted) != len(batch) or any(
                type(value) not in (int, float) or not math.isfinite(value) for value in predicted
            ):
                raise ValueError("inference must return one finite score for every candidate")
            for (item_id, candidate_id), score in zip(
                identities[offset : offset + BATCH_SIZE], predicted, strict=True
            ):
                scores.append({"item_id": item_id, "candidate_id": candidate_id, "score": score})
        inference_seconds = time.perf_counter() - inference_started
        diagnostics = backend.diagnostics
    return {
        "schema_version": 1,
        "request_sha256": checked["request_sha256"],
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "backend": BACKEND,
        "scores": scores,
        "metadata": {
            "advisory_only": True,
            "score_semantics": SCORE_SEMANTICS,
            "model_executed": bool(pairs),
            "offline": offline,
            "model_lock_sha256": model_lock_sha256,
            "requirements_lock_sha256": REQUIREMENTS_SHA256,
            "asset_sha256": {name: pin["sha256"] for name, pin in ASSETS.items()},
            "input_sha256": checked["input_sha256"],
            "catalogue_sha256": checked["catalogue_sha256"],
            "packages_sha256": checked["packages_sha256"],
            "versions": versions,
            "python": platform.python_version(),
            "platform": sys.platform,
            "architecture": platform.machine(),
            "started_at_utc": started_at,
            "elapsed_seconds": time.perf_counter() - started,
            "inference_seconds": inference_seconds,
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            * (1024 if sys.platform == "linux" else 1),
            "pair_count": len(pairs),
            "batch_size": BATCH_SIZE,
            "max_tokens": MAX_TOKENS,
            "truncation_strategy": "longest_first",
            "tokenization": diagnostics,
            "intra_op_threads": THREADS,
            "inter_op_threads": 1,
            "calibration": "not_established",
            "repository_accuracy": "not_established",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--model-lock", type=Path, default=MODEL_LOCK)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    try:
        output = cast(Path, args.output)
        _regular_path(output)
        if output.exists():
            raise ValueError("output already exists")
        request = _parse_json(_read_bounded(args.request, MAX_REQUEST_BYTES))
        if not isinstance(request, dict):
            raise ValueError("request must be an object")
        receipt = score_request(
            cast(Record, request),
            args.cache_dir,
            model_lock=args.model_lock,
            offline=args.offline,
        )
        serialized = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n"
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as stream:
            stream.write(serialized)
    except (OSError, ValueError, ImportError, importlib.metadata.PackageNotFoundError) as error:
        print(f"advisory reranker failed ({type(error).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
