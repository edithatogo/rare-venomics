#!/usr/bin/env python3
"""Run the pinned CPU embedding baseline for observe-only issue routing.

The requests file is ephemeral. Predictions and the receipt contain identifiers,
hashes, finite route IDs and controlled metrics only. Cosine similarities rank
candidates; they are not probabilities or permission to change an issue.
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
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast
from urllib.error import URLError
from urllib.request import urlopen

REPOSITORY = "edithatogo/rare-venomics"
REPOSITORY_ID = 1467227964
MODEL_ID = "bge_small_en_v1_5_onnx"
MODEL_REPOSITORY = "BAAI/bge-small-en-v1.5"
ROUTE_IDS = frozenset(
    {
        "dependency_maintenance",
        "ci_diagnostics",
        "package_resolution",
        "source_provenance_review",
        "scientific_method_review",
        "documentation",
        "other",
    }
)
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_CASES = 100
MAX_TEXT_CHARS = 4000
MAX_TOKENS = 512
DIMENSIONS = 384
MAX_WALL_SECONDS = 360
RUNTIME = {
    "python": "3.12.16",
    "provider": "CPUExecutionProvider",
    "numpy": "2.5.5",
    "onnxruntime": "1.32.0",
    "tokenizers": "1.0.0",
    "pooling": "cls_l2_normalized",
    "embedding_dimensions": DIMENSIONS,
    "max_tokens": MAX_TOKENS,
    "intra_op_threads": 2,
    "inter_op_threads": 1,
    "batch_size": 1,
}
ASSET_PATHS = frozenset(
    {
        "onnx/model.onnx",
        "tokenizer.json",
        "config.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
    }
)


class InputError(ValueError):
    """A malformed envelope or policy; never include input text in the message."""


class ModelUnavailable(RuntimeError):
    """A model failure with a controlled, non-text diagnostic."""


def _failure_reason(error: Exception) -> str:
    """Expose finite categories, never provider messages or request text."""
    reason = error.args[0] if len(error.args) == 1 else None
    if (
        isinstance(error, ModelUnavailable)
        and isinstance(reason, str)
        and reason
        in {
            "asset_integrity",
            "asset_unavailable",
            "offline_cache_miss",
            "runtime_version_mismatch",
            "unexpected_provider",
            "unexpected_model_inputs",
            "unexpected_model_output",
            "unsupported_environment",
            "invalid_embedding",
            "invalid_tokens",
            "route_reference_truncated",
            "ambiguous_scores",
        }
    ):
        return reason
    if isinstance(error, MemoryError):
        return "memory_error"
    if isinstance(error, ImportError):
        return "import_error"
    if isinstance(error, AttributeError):
        return "attribute_error"
    return "runtime_error"


@dataclass(frozen=True)
class Asset:
    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Model:
    revision: str
    assets: tuple[Asset, ...]


@dataclass(frozen=True)
class Case:
    case_id: str
    input_sha256: str
    text: str


@dataclass(frozen=True)
class Embedding:
    vector: tuple[float, ...]
    token_count: int
    truncated: bool


class Backend(Protocol):
    def embed(self, text: str) -> Embedding: ...


BackendFactory = Callable[[Model, Path, bool], Backend]


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputError("object_required")
    return cast(dict[str, Any], value)


def _rows(value: object, maximum: int) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(cast(list[object], value)) > maximum:
        raise InputError("bounded_list_required")
    return [_object(row) for row in cast(list[object], value)]


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InputError("duplicate_key")
        result[key] = value
    return result


def _nonfinite(_value: str) -> None:
    raise InputError("nonfinite_json")


def _safe_path(path: Path) -> Path:
    absolute = path.absolute()
    if any(part.is_symlink() for part in (absolute, *absolute.parents)):
        raise InputError("symlink_path")
    return absolute.resolve()


def _read_json(path: Path) -> tuple[dict[str, Any], str]:
    path = _safe_path(path)
    if not path.is_file():
        raise InputError("regular_file_required")
    with path.open("rb") as handle:
        raw = handle.read(MAX_JSON_BYTES + 1)
    if len(raw) > MAX_JSON_BYTES:
        raise InputError("json_too_large")
    try:
        value: object = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_nonfinite
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise InputError("invalid_json") from error
    return _object(value), hashlib.sha256(raw).hexdigest()


def _hex(value: object, length: int = 64) -> str:
    if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
        raise InputError("invalid_digest")
    return value


def _policy(value: dict[str, Any]) -> dict[str, str]:
    expected = {
        "schema_version": 1,
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "mode": "observe_only",
        "max_items": MAX_CASES,
        "max_text_chars": MAX_TEXT_CHARS,
        "max_title_chars": 512,
        "max_body_chars": 32000,
    }
    if set(value) != {*expected, "routes"} or any(
        type(value.get(key)) is not type(item) or value[key] != item
        for key, item in expected.items()
    ):
        raise InputError("invalid_policy")
    routes: dict[str, str] = {}
    for row in _rows(value["routes"], len(ROUTE_IDS)):
        route_id = row.get("id")
        description = row.get("description")
        examples = row.get("examples")
        if (
            set(row) != {"id", "description", "examples"}
            or not isinstance(route_id, str)
            or route_id not in ROUTE_IDS
            or route_id in routes
            or not isinstance(description, str)
            or not description.strip()
            or not isinstance(examples, list)
            or len(cast(list[object], examples)) > 8
            or any(
                not isinstance(item, str) or not item.strip()
                for item in cast(list[object], examples)
            )
        ):
            raise InputError("invalid_route")
        text = "\n".join([description, *cast(list[str], examples)])
        if len(text) > MAX_TEXT_CHARS:
            raise InputError("route_text_too_large")
        routes[route_id] = text
    if set(routes) != set(ROUTE_IDS):
        raise InputError("incomplete_routes")
    return routes


def _model(value: dict[str, Any]) -> Model:
    if (
        type(value.get("schema_version")) is not int
        or value["schema_version"] != 1
        or value.get("mode") != "observe_only"
        or value.get("active_model") != MODEL_ID
    ):
        raise InputError("invalid_model_manifest")
    rows = _rows(value.get("models"), 2)
    active = [row for row in rows if row.get("id") == MODEL_ID]
    if len(active) != 1 or any(
        row.get("enabled") is not False for row in rows if row.get("id") != MODEL_ID
    ):
        raise InputError("unsupported_enabled_model")
    row = active[0]
    if (
        row.get("enabled") is not True
        or row.get("repository") != MODEL_REPOSITORY
        or row.get("kind") != "embedding"
        or row.get("runtime") != RUNTIME
        or _object(row.get("license")).get("id") != "MIT"
    ):
        raise InputError("unsupported_runtime")
    revision = _hex(row.get("revision"), 40)
    assets: list[Asset] = []
    for item in _rows(row.get("files"), len(ASSET_PATHS)):
        name = item.get("path")
        size = item.get("size")
        if (
            set(item) != {"path", "size", "sha256"}
            or not isinstance(name, str)
            or name not in ASSET_PATHS
            or type(size) is not int
            or not 0 < size <= 140_000_000
        ):
            raise InputError("invalid_asset")
        assets.append(Asset(name, size, _hex(item.get("sha256"))))
    if len(assets) != len(ASSET_PATHS) or {asset.path for asset in assets} != set(ASSET_PATHS):
        raise InputError("incomplete_assets")
    if sum(asset.size for asset in assets) > 140_000_000:
        raise InputError("asset_budget_exceeded")
    return Model(revision, tuple(assets))


def _cases(
    value: dict[str, Any], policy_sha256: str, models_sha256: str | None = None
) -> list[Case]:
    version = value.get("schema_version")
    keys = {"schema_version", "source_revision", "policy_sha256", "cases_sha256", "cases"}
    if version == 2:
        keys.add("models_sha256")
        if models_sha256 is None or value.get("models_sha256") != models_sha256:
            raise InputError("preflight_model_mismatch")
    if set(value) != keys or type(version) is not int or version not in (1, 2):
        raise InputError("invalid_request_envelope")
    _hex(value["source_revision"], 40)
    _hex(value["cases_sha256"])
    if _hex(value["policy_sha256"]) != policy_sha256:
        raise InputError("policy_hash_mismatch")
    cases: list[Case] = []
    seen: set[str] = set()
    for row in _rows(value["cases"], MAX_CASES):
        case_id = row.get("case_id")
        text = row.get("text")
        if (
            set(row) != {"case_id", "input_sha256", "text"}
            or not isinstance(case_id, str)
            or not re.fullmatch(r"(?:issue|pr)-[1-9][0-9]{0,9}", case_id)
            or case_id in seen
            or not isinstance(text, str)
        ):
            raise InputError("invalid_case")
        seen.add(case_id)
        cases.append(Case(case_id, _hex(row.get("input_sha256")), text))
    return cases


def _matches(path: Path, asset: Asset) -> bool:
    path = _safe_path(path)
    if not path.is_file() or path.stat().st_size != asset.size:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest() == asset.sha256


def _download(model: Model, asset: Asset, destination: Path) -> None:
    url = f"https://huggingface.co/{MODEL_REPOSITORY}/resolve/{model.revision}/{asset.path}"
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as target:
            temporary = Path(target.name)
            size = 0
            digest = hashlib.sha256()
            with urlopen(url, timeout=30) as source:
                while chunk := source.read(1024 * 1024):
                    size += len(chunk)
                    if size > asset.size:
                        raise ModelUnavailable("asset_integrity")
                    digest.update(chunk)
                    target.write(chunk)
            if size != asset.size or digest.hexdigest() != asset.sha256:
                raise ModelUnavailable("asset_integrity")
        _safe_path(destination)
        temporary.replace(destination)
    except (OSError, URLError) as error:
        raise ModelUnavailable("asset_unavailable") from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _assets(model: Model, cache_dir: Path, offline: bool) -> dict[str, Path]:
    cache = _safe_path(cache_dir) / model.revision
    cache = _safe_path(cache)
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    result: dict[str, Path] = {}
    for asset in model.assets:
        destination = _safe_path(cache / asset.path.replace("/", "_"))
        if destination.exists():
            if not _matches(destination, asset):
                raise ModelUnavailable("asset_integrity")
        elif offline:
            raise ModelUnavailable("offline_cache_miss")
        else:
            _download(model, asset, destination)
        result[asset.path] = destination
    return result


def _unit(vector: Sequence[float]) -> tuple[float, ...]:
    if len(vector) != DIMENSIONS or any(
        type(value) not in (int, float) or not math.isfinite(value) for value in vector
    ):
        raise ModelUnavailable("invalid_embedding")
    magnitude = math.sqrt(math.fsum(value * value for value in vector))
    if not math.isfinite(magnitude) or magnitude <= 0:
        raise ModelUnavailable("invalid_embedding")
    return tuple(value / magnitude for value in vector)


def _compile_tokenizer(path: Path) -> Any:
    """Use the same verified tokenizer and thread limit for preflight and inference."""
    tokenizers: Any = importlib.import_module("tokenizers")
    tokenizers.set_max_threads(1)
    tokenizer: Any = tokenizers.Tokenizer.from_file(str(path))
    tokenizer.truncation = tokenizers.Truncation(
        max_length=MAX_TOKENS, strategy="longest_first", direction="right"
    )
    return tokenizer.compile()


def _original_count(tokenizer: Any, text: str) -> int:
    original: Any = tokenizer.encode(text, add_special_tokens=True, padding=None, truncation=None)
    count = len(original.ids)
    if count < 1:
        raise ModelUnavailable("invalid_tokens")
    return count


class BgeBackend:
    """Only this boundary imports ONNX and NumPy; no remote Python is loaded."""

    def __init__(self, files: dict[str, Path]) -> None:
        for package in ("numpy", "onnxruntime", "tokenizers"):
            if importlib.metadata.version(package) != RUNTIME[package]:
                raise ModelUnavailable("runtime_version_mismatch")
        if platform.python_version() != RUNTIME["python"]:
            raise ModelUnavailable("runtime_version_mismatch")
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        os.environ["HF_HUB_OFFLINE"] = "1"
        numpy: Any = importlib.import_module("numpy")
        ort: Any = importlib.import_module("onnxruntime")
        ort.disable_telemetry_events()
        self._numpy: Any = numpy
        self._tokenizer: Any = _compile_tokenizer(files["tokenizer.json"])
        options: Any = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        options.log_severity_level = 4
        options.enable_mem_pattern = False
        self._session: Any = ort.InferenceSession(
            str(files["onnx/model.onnx"]),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        if self._session.get_providers() != ["CPUExecutionProvider"]:
            raise ModelUnavailable("unexpected_provider")
        self._input_names = {str(item.name) for item in self._session.get_inputs()}
        if "input_ids" not in self._input_names or not self._input_names <= {
            "input_ids",
            "attention_mask",
            "token_type_ids",
        }:
            raise ModelUnavailable("unexpected_model_inputs")

    def embed(self, text: str) -> Embedding:
        original_count = _original_count(self._tokenizer, text)
        encoded: Any = self._tokenizer.encode(text, add_special_tokens=True, padding=None)
        token_count = len(encoded.ids)
        if not 1 <= token_count <= MAX_TOKENS:
            raise ModelUnavailable("invalid_tokens")
        values: dict[str, object] = {
            "input_ids": encoded.ids,
            "attention_mask": encoded.attention_mask,
            "token_type_ids": encoded.type_ids,
        }
        feed: dict[str, Any] = {
            name: self._numpy.asarray([values[name]], dtype="int64") for name in self._input_names
        }
        output: Any = self._session.run(None, feed)[0]
        if tuple(output.shape) != (1, token_count, DIMENSIONS):
            raise ModelUnavailable("unexpected_model_output")
        vector = _unit(cast(list[float], output[0, 0].tolist()))
        return Embedding(vector, token_count, original_count > MAX_TOKENS)


def _require_hosted(cache_dir: Path) -> None:
    """Model assets are used only in the designated hosted Linux CPU job."""
    temporary = os.environ.get("RUNNER_TEMP")
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
        or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
        or os.environ.get("RUNNER_OS") != "Linux"
        or os.environ.get("RUNNER_ARCH") != "X64"
        or not temporary
        or not _safe_path(cache_dir).is_relative_to(_safe_path(Path(temporary)))
    ):
        raise ModelUnavailable("unsupported_environment")


def token_counter(models: Path, cache_dir: Path) -> tuple[dict[str, Any], Callable[[str], int]]:
    """Measure complete inputs before constructing requests. Fetch no weights."""
    _require_hosted(cache_dir)
    manifest, digest = _read_json(models)
    model = _model(manifest)
    if (
        importlib.metadata.version("tokenizers") != RUNTIME["tokenizers"]
        or platform.python_version() != RUNTIME["python"]
    ):
        raise ModelUnavailable("runtime_version_mismatch")
    asset = next(a for a in model.assets if a.path == "tokenizer.json")
    files = _assets(Model(model.revision, (asset,)), cache_dir, False)
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    tokenizer = _compile_tokenizer(files[asset.path])
    return {
        "max_tokens": MAX_TOKENS,
        "model_manifest_sha256": digest,
        "tokenizer_sha256": asset.sha256,
    }, lambda text: _original_count(tokenizer, text)


def create_backend(model: Model, cache_dir: Path, offline: bool) -> Backend:
    _require_hosted(cache_dir)
    return BgeBackend(_assets(model, cache_dir, offline))


def _checked_embedding(backend: Backend, text: str) -> Embedding:
    result = backend.embed(text)
    if (
        type(result.token_count) is not int
        or not 1 <= result.token_count <= MAX_TOKENS
        or type(result.truncated) is not bool
    ):
        raise ModelUnavailable("invalid_embedding")
    return Embedding(_unit(result.vector), result.token_count, result.truncated)


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path = _safe_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as handle:
        temporary = Path(handle.name)
        handle.write(raw)
    try:
        _safe_path(path)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def run(
    requests: Path,
    routes: Path,
    models: Path,
    output: Path,
    cache_dir: Path,
    *,
    offline: bool = False,
    factory: BackendFactory | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate, classify eligible requests and persist text-free result files."""
    started = clock()
    request_data, request_hash = _read_json(requests)
    route_data, policy_hash = _read_json(routes)
    model_data, model_hash = _read_json(models)
    route_texts = _policy(route_data)
    model = _model(model_data)
    cases = _cases(request_data, policy_hash, model_hash)
    receipt_path = output.with_name(f"{output.stem}.receipt.json")
    inputs = {_safe_path(path) for path in (requests, routes, models)}
    if any(_safe_path(path) in inputs for path in (output, receipt_path)):
        raise InputError("output_overwrites_input")

    valid: dict[str, bool] = {
        case.case_id: bool(case.text.strip())
        and len(case.text) <= MAX_TEXT_CHARS
        and hashlib.sha256(case.text.encode("utf-8")).hexdigest() == case.input_sha256
        for case in cases
    }
    predictions: list[dict[str, Any]] = []
    metrics: list[dict[str, Any]] = []
    backend: Backend | None = None
    vectors: dict[str, tuple[float, ...]] = {}
    model_calls = 0
    runtime_status = "not_requested"
    runtime_failure: dict[str, str] | None = None
    failure = "unavailable"
    startup_stage = "backend_initialization"
    if any(valid.values()):
        try:
            backend = (factory or create_backend)(model, cache_dir, offline)
            startup_stage = "route_embedding"
            for route_id, text in route_texts.items():
                if clock() - started >= MAX_WALL_SECONDS:
                    raise TimeoutError
                model_calls += 1
                embedded = _checked_embedding(backend, text)
                if embedded.truncated:
                    raise ModelUnavailable("route_reference_truncated")
                vectors[route_id] = embedded.vector
            runtime_status = "ready"
        except TimeoutError:
            runtime_status, failure = "timeout", "timeout"
            runtime_failure = {"stage": startup_stage, "reason": "timeout"}
        except Exception as error:
            runtime_status = "unavailable"
            runtime_failure = {"stage": startup_stage, "reason": _failure_reason(error)}

    for case in cases:
        case_started = clock()
        prediction: dict[str, Any] = {
            "case_id": case.case_id,
            "input_sha256": case.input_sha256,
        }
        metric: dict[str, Any] = dict(prediction)
        status = "invalid"
        if valid[case.case_id]:
            status = failure
            if runtime_status == "ready" and backend is not None:
                try:
                    if clock() - started >= MAX_WALL_SECONDS:
                        raise TimeoutError
                    model_calls += 1
                    embedded = _checked_embedding(backend, case.text)
                    metric["token_count"] = embedded.token_count
                    metric["truncated"] = embedded.truncated
                    if clock() - started >= MAX_WALL_SECONDS:
                        raise TimeoutError
                    if embedded.truncated:
                        status = "invalid"
                    else:
                        scores = sorted(
                            (
                                (
                                    math.fsum(
                                        a * b for a, b in zip(embedded.vector, vector, strict=True)
                                    ),
                                    route_id,
                                )
                                for route_id, vector in vectors.items()
                            ),
                            reverse=True,
                        )
                        margin = scores[0][0] - scores[1][0]
                        if margin <= 1e-9:
                            raise ModelUnavailable("ambiguous_scores")
                        status = "ok"
                        prediction["route"] = scores[0][1]
                        metric.update(
                            route=scores[0][1],
                            cosine_similarity=round(max(-1.0, min(1.0, scores[0][0])), 8),
                            cosine_margin=round(margin, 8),
                        )
                except TimeoutError:
                    status = "timeout"
                    metric["failure"] = {"stage": "case_embedding", "reason": "timeout"}
                except Exception as error:
                    status = "unavailable"
                    metric["failure"] = {
                        "stage": "case_embedding",
                        "reason": _failure_reason(error),
                    }
        prediction["status"] = status
        metric.update(status=status, elapsed_ms=round((clock() - case_started) * 1000, 3))
        predictions.append(prediction)
        metrics.append(metric)

    result = {
        "schema_version": 1,
        "cases_sha256": request_data["cases_sha256"],
        "policy_sha256": policy_hash,
        "predictions": predictions,
    }
    receipt = {
        "schema_version": 1,
        "mode": "observe_only",
        "candidate_only": True,
        "calibrated": False,
        "score_kind": "cosine_similarity",
        "source_revision": request_data["source_revision"],
        "cases_sha256": request_data["cases_sha256"],
        "requests_sha256": request_hash,
        "policy_sha256": policy_hash,
        "models_sha256": model_hash,
        "model_id": MODEL_ID,
        "model_revision": model.revision,
        "model_files": [
            {"path": asset.path, "size": asset.size, "sha256": asset.sha256}
            for asset in model.assets
        ],
        "runtime": RUNTIME,
        "runtime_status": runtime_status,
        "runtime_failure": runtime_failure,
        "limits": {
            "max_cases": MAX_CASES,
            "max_text_chars": MAX_TEXT_CHARS,
            "max_tokens": MAX_TOKENS,
            "wall_seconds": MAX_WALL_SECONDS,
        },
        "model_calls": model_calls,
        "offline": offline,
        "elapsed_ms": round((clock() - started) * 1000, 3),
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "cases": metrics,
    }
    _write_json(output, result)
    receipt["predictions_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    _write_json(receipt_path, receipt)
    return result, receipt


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("requests", "routes", "models", "output", "cache-dir"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--offline", action="store_true", help="Use verified cached assets only.")
    arguments = parser.parse_args(argv)
    try:
        _, receipt = run(
            arguments.requests,
            arguments.routes,
            arguments.models,
            arguments.output,
            arguments.cache_dir,
            offline=arguments.offline,
        )
    except (InputError, OSError, UnicodeError):
        print("triage_route_model: invalid_input", file=sys.stderr)
        return 2
    if receipt["runtime_status"] in {"unavailable", "timeout"} or any(
        row["status"] in {"unavailable", "timeout"} for row in receipt["cases"]
    ):
        print("triage_route_model: model_unavailable", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
