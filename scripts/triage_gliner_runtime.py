"""Pinned local CPU inference for the public-title triage shadow experiment.

Importing this module needs only the standard library. Network access is confined
to the explicit fetch command; inference requires a verified local snapshot.
Third-party diagnostics and source literals never enter the public projection.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import importlib
import importlib.metadata
import json
import logging
import math
import os
import platform
import re
import resource
import sys
import tempfile
import time
import urllib.request
from collections.abc import Generator
from contextlib import ExitStack, contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, cast

MODEL_ID = "fastino/gliner2.5-small-v1"
MODEL_REVISION = "b5d42bf7dc7d01c40304ae4ed43c2f13c325a75b"
RUNTIME_VERSION = "2.2.0"
ASSET_PATHS = frozenset(
    {
        "config.json",
        "encoder_config/config.json",
        "model.safetensors",
        "tokenizer.json",
        "tokenizer_config.json",
    }
)
OFFLINE_ENVIRONMENT = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "HF_HUB_DISABLE_TELEMETRY": "1",
    "HF_HUB_DISABLE_PROGRESS_BARS": "1",
    "TOKENIZERS_PARALLELISM": "false",
}


class RuntimeFailure(RuntimeError):
    """A bounded diagnostic that contains no source or dependency exception text."""


def require_model_python() -> None:
    """Match the Python identity required by the title adapter before acquiring or using a model."""
    if re.fullmatch(r"3\.12\.[0-9]+", platform.python_version()) is None:
        raise RuntimeFailure("model_requires_python_3_12")


def _hex_digest(value: Any, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is not None


def _assets(contract: dict[str, Any]) -> list[dict[str, Any]]:
    raw_model = contract.get("model", {})
    if not isinstance(raw_model, dict):
        raise RuntimeFailure("invalid_model_contract")
    model = cast(dict[str, Any], raw_model)
    if (
        model.get("id") != MODEL_ID
        or model.get("revision") != MODEL_REVISION
        or model.get("runtime_version") != RUNTIME_VERSION
        or str(model.get("license", "")).lower() != "apache-2.0"
    ):
        raise RuntimeFailure("invalid_model_contract")
    raw_assets = model.get("assets")
    if not isinstance(raw_assets, list):
        raise RuntimeFailure("invalid_asset_contract")
    assets = cast(list[Any], raw_assets)
    if len(assets) != len(ASSET_PATHS):
        raise RuntimeFailure("invalid_asset_contract")
    paths: set[str] = set()
    validated: list[dict[str, Any]] = []
    for raw_asset in assets:
        if not isinstance(raw_asset, dict):
            raise RuntimeFailure("invalid_asset_contract")
        asset = cast(dict[str, Any], raw_asset)
        name = asset.get("path")
        size = asset.get("size_bytes")
        if (
            not isinstance(name, str)
            or name not in ASSET_PATHS
            or name in paths
            or type(size) is not int
            or not 0 < size <= 400_000_000
            or not _hex_digest(asset.get("git_blob_sha1"), 40)
            or ("sha256" in asset and not _hex_digest(asset["sha256"], 64))
            or (name == "model.safetensors" and "sha256" not in asset)
        ):
            raise RuntimeFailure("invalid_asset_contract")
        paths.add(name)
        validated.append(asset)
    return validated


def _asset_path(model_dir: Path, name: str) -> Path:
    absolute = model_dir.absolute()
    if any(path.is_symlink() for path in (absolute, *absolute.parents)) or (
        model_dir.exists() and not model_dir.is_dir()
    ):
        raise RuntimeFailure("invalid_model_directory")
    target = model_dir
    for component in Path(name).parts:
        target = target / component
        if target.is_symlink():
            raise RuntimeFailure("invalid_model_directory")
    return target


def _verify_asset(path: Path, asset: dict[str, Any]) -> dict[str, Any]:
    size = asset["size_bytes"]
    sha256 = hashlib.sha256()
    blob = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
    total = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            if total > size:
                raise RuntimeFailure("asset_size_mismatch")
            sha256.update(chunk)
            blob.update(chunk)
    digest = sha256.hexdigest()
    if total != size:
        raise RuntimeFailure("asset_size_mismatch")
    if asset["path"] == "model.safetensors":
        # Hub's Git OID identifies the LFS pointer, not the weight payload.
        pointer = (
            f"version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {total}\n"
        ).encode()
        blob = hashlib.sha1(f"blob {len(pointer)}\0".encode() + pointer, usedforsecurity=False)
    if blob.hexdigest() != asset["git_blob_sha1"] or (
        "sha256" in asset and digest != asset["sha256"]
    ):
        raise RuntimeFailure("asset_digest_mismatch")
    return {
        "path": asset["path"],
        "size_bytes": total,
        "git_blob_sha1": blob.hexdigest(),
        "sha256": digest,
    }


def verify_assets(model_dir: Path | str, contract: dict[str, Any]) -> list[dict[str, Any]]:
    """Verify all five assets and reject additional tokenizer/code/weight files.

    Ordinary files are checked against Git blob SHA-1 and measured SHA-256. The
    safetensors payload is checked against both its pinned SHA-256 and LFS pointer
    Git identity. The returned receipt contains identities, never file contents.
    """
    try:
        assets = _assets(contract)
        directory = Path(model_dir)
        receipts = [_verify_asset(_asset_path(directory, asset["path"]), asset) for asset in assets]
        for path in directory.rglob("*"):
            relative = path.relative_to(directory).as_posix()
            if path.is_symlink() or (
                relative not in ASSET_PATHS and not (path.is_dir() and relative == "encoder_config")
            ):
                raise RuntimeFailure("unexpected_model_asset")
        return receipts
    except RuntimeFailure:
        raise
    except Exception:
        raise RuntimeFailure("asset_verification_failed") from None


def fetch_assets(model_dir: Path | str, contract: dict[str, Any]) -> list[dict[str, Any]]:
    """Explicitly fetch missing assets from this one immutable public HF revision.

    Existing files must verify; this command does not replace corrupt assets.
    Downloads are bounded by the manifest and verified before atomic promotion.
    """
    try:
        require_model_python()
        assets = _assets(contract)
        directory = Path(model_dir)
        _asset_path(directory, "config.json")
        directory.mkdir(parents=True, exist_ok=True)
        for asset in assets:
            target = _asset_path(directory, asset["path"])
            if target.exists():
                _verify_asset(target, asset)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            request = urllib.request.Request(
                f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{asset['path']}",
                headers={"User-Agent": "rare-venomics-triage-shadow/1"},
            )
            temporary: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
                    temporary = Path(output.name)
                    total = 0
                    with urllib.request.urlopen(request, timeout=60) as response:
                        while chunk := response.read(1024 * 1024):
                            total += len(chunk)
                            if total > asset["size_bytes"]:
                                raise RuntimeFailure("asset_size_mismatch")
                            output.write(chunk)
                _verify_asset(temporary, asset)
                temporary.replace(target)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
        return verify_assets(directory, contract)
    except RuntimeFailure:
        raise
    except Exception:
        raise RuntimeFailure("asset_fetch_failed") from None


def _score(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeFailure("invalid_model_output")
    score = float(value)
    if not math.isfinite(score) or not 0 <= score <= 1:
        raise RuntimeFailure("invalid_model_output")
    return score


def _validate_inputs(raw_titles: Any, contract: dict[str, Any]) -> None:
    for key, upper in (("max_title_bytes", 4096), ("max_cases", 100), ("max_len", 4096)):
        if type(contract.get(key)) is not int or not 0 < contract[key] <= upper:
            raise RuntimeFailure("invalid_inference_contract")
    if not isinstance(raw_titles, list):
        raise RuntimeFailure("invalid_titles")
    titles = cast(list[Any], raw_titles)
    if not 0 < len(titles) <= contract["max_cases"]:
        raise RuntimeFailure("invalid_titles")
    for title in titles:
        if (
            not isinstance(title, str)
            or not title.strip()
            or len(title.encode("utf-8")) > contract["max_title_bytes"]
        ):
            raise RuntimeFailure("invalid_titles")
    for key in ("label_descriptions", "entity_types"):
        raw_descriptions = contract.get(key)
        if not isinstance(raw_descriptions, dict):
            raise RuntimeFailure("invalid_inference_contract")
        descriptions = cast(dict[Any, Any], raw_descriptions)
        if not 0 < len(descriptions) <= 32:
            raise RuntimeFailure("invalid_inference_contract")
        for name, description in descriptions.items():
            if (
                not isinstance(name, str)
                or re.fullmatch(r"[a-z][a-z0-9_:]{0,63}", name) is None
                or not isinstance(description, str)
                or not 0 < len(description) <= 1024
            ):
                raise RuntimeFailure("invalid_inference_contract")
    raw_thresholds = contract.get("thresholds")
    if not isinstance(raw_thresholds, dict):
        raise RuntimeFailure("invalid_inference_contract")
    thresholds = cast(dict[str, Any], raw_thresholds)
    if set(thresholds) != {"label", "entity"}:
        raise RuntimeFailure("invalid_inference_contract")
    for value in thresholds.values():
        _score(value)


@contextmanager
def _quiet_dependencies() -> Generator[None, None, None]:
    """Silence synchronous Python/descriptor writes and drain native stdio."""
    previous_logging = logging.root.manager.disable
    previous_environment = {name: os.environ.get(name) for name in OFFLINE_ENVIRONMENT}
    os.environ.update(OFFLINE_ENVIRONMENT)
    logging.disable(logging.CRITICAL)
    try:
        native_flush = ctypes.CDLL(None).fflush
        native_flush.argtypes = [ctypes.c_void_p]
        native_flush.restype = ctypes.c_int
        with ExitStack() as descriptors, open(os.devnull, "w", encoding="utf-8") as sink:
            # Native extensions may write directly to the process descriptors.
            # Save each descriptor before changing it; callbacks also restore a
            # partially completed setup if the next duplication fails.
            sys.stdout.flush()
            sys.stderr.flush()
            if native_flush(None) != 0:
                raise RuntimeFailure("native_stdio_flush_failed")
            for target in (1, 2):
                saved = os.dup(target)
                descriptors.callback(os.close, saved)
                descriptors.callback(os.dup2, saved, target)
                os.dup2(sink.fileno(), target)
            with redirect_stdout(sink), redirect_stderr(sink):
                try:
                    yield
                finally:
                    try:
                        sink.flush()
                    finally:
                        # libc may still hold printf output after the last
                        # Python write. Drain it while fd 1/2 still target null.
                        if native_flush(None) != 0:
                            raise RuntimeFailure("native_stdio_flush_failed")
    finally:
        logging.disable(previous_logging)
        for name, previous in previous_environment.items():
            if previous is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = previous


def _load_model(model_dir: Path) -> Any:
    # Heavy dependencies stay isolated from normal stdlib verification/tests.
    if importlib.metadata.version("gliner2") != RUNTIME_VERSION:
        raise RuntimeFailure("runtime_version_mismatch")
    torch = importlib.import_module("torch")
    torch.set_num_threads(max(1, min(2, os.cpu_count() or 1)))
    gliner2 = importlib.import_module("gliner2")
    model = gliner2.AutoExtractor.from_pretrained(
        str(model_dir),
        local_files_only=True,
        map_location="cpu",
        attention_backend="standard",
        quantize=False,
        compile=False,
    )
    model.to("cpu")
    model.eval()
    return model


def _project(raw: Any, title: str, index: int, contract: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise RuntimeFailure("invalid_model_output")
    result = cast(dict[str, Any], raw)
    if not isinstance(result.get("triage_labels"), list):
        raise RuntimeFailure("invalid_model_output")
    labels: dict[str, float] = {}
    seen_labels: set[str] = set()
    for raw_label in result["triage_labels"]:
        if not isinstance(raw_label, dict):
            raise RuntimeFailure("invalid_model_output")
        item = cast(dict[str, Any], raw_label)
        if item.get("label") not in contract["label_descriptions"]:
            raise RuntimeFailure("invalid_model_output")
        name = item["label"]
        score = _score(item.get("confidence"))
        if name in seen_labels:
            raise RuntimeFailure("invalid_model_output")
        seen_labels.add(name)
        labels[name] = score
    if seen_labels != set(contract["label_descriptions"]):
        raise RuntimeFailure("invalid_model_output")
    raw_entities = result.get("entities")
    if not isinstance(raw_entities, dict):
        raise RuntimeFailure("invalid_model_output")
    entities: list[dict[str, Any]] = []
    for name, items in cast(dict[str, Any], raw_entities).items():
        if name not in contract["entity_types"] or not isinstance(items, list):
            raise RuntimeFailure("invalid_model_output")
        for raw_entity in cast(list[Any], items):
            if not isinstance(raw_entity, dict):
                raise RuntimeFailure("invalid_model_output")
            item = cast(dict[str, Any], raw_entity)
            start, end = item.get("start"), item.get("end")
            if (
                type(start) is not int
                or type(end) is not int
                or not 0 <= start < end <= len(title)
                or item.get("text") != title[start:end]
            ):
                raise RuntimeFailure("invalid_entity_span")
            score = _score(item.get("confidence"))
            if score >= contract["thresholds"]["entity"]:
                entities.append(
                    {
                        "type": name,
                        "start": start,
                        "end": end,
                        "score": score,
                        "text_sha256": hashlib.sha256(title[start:end].encode()).hexdigest(),
                    }
                )
    return {
        "index": index,
        "labels": [{"label": name, "score": labels[name]} for name in sorted(labels)],
        "entities": sorted(entities, key=lambda item: (item["type"], item["start"], item["end"])),
    }


def predict(titles: list[str], model_dir: Path | str, contract: dict[str, Any]) -> dict[str, Any]:
    """Run bounded CPU inference and return source-free, indexed predictions."""
    try:
        require_model_python()
        _validate_inputs(titles, contract)
        verify_assets(model_dir, contract)
        with _quiet_dependencies():
            started = time.perf_counter()
            try:
                model = _load_model(Path(model_dir).resolve())
            except RuntimeFailure:
                raise
            except Exception:
                raise RuntimeFailure("model_load_failed") from None
            loaded = time.perf_counter()
            schema = (
                model.create_schema()
                .entities(contract["entity_types"])
                .classification(
                    "triage_labels",
                    contract["label_descriptions"],
                    multi_label=True,
                    # Preserve the complete score vector for diagnosis. The
                    # adapter applies the unchanged advisory threshold.
                    cls_threshold=0.0,
                )
            )
            predictions: list[dict[str, Any]] = []
            for index, title in enumerate(titles):
                # Check the actual schema-plus-text tokenization without a cap.
                # GLiNER max_len otherwise silently caps word tokens, not IDs.
                full = model.processor.transform_record(title, schema, max_len=None)
                if (
                    len(full.input_ids) > contract["max_len"]
                    or len(full.start_token_idx) > contract["max_len"]
                ):
                    raise RuntimeFailure("token_limit_exceeded")
                raw = model.extract(
                    title,
                    schema,
                    threshold=contract["thresholds"]["entity"],
                    include_confidence=True,
                    include_spans=True,
                    max_len=contract["max_len"],
                )
                predictions.append(_project(raw, title, index, contract))
            finished = time.perf_counter()
        return {
            "predictions": predictions,
            "runtime": {
                "model_load_seconds": round(loaded - started, 6),
                "inference_seconds": round(finished - loaded, 6),
                "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "python_version": platform.python_version(),
                "runtime_version": RUNTIME_VERSION,
                "device": "cpu",
                "case_count": len(titles),
            },
        }
    except RuntimeFailure:
        raise
    except Exception:
        raise RuntimeFailure("inference_failed") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("fetch", "verify"))
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        contract = json.loads(arguments.contract.read_text(encoding="utf-8"))
        action = fetch_assets if arguments.command == "fetch" else verify_assets
        print(json.dumps({"assets": action(arguments.model_dir, contract)}, sort_keys=True))
        return 0
    except Exception:
        print("triage_gliner_runtime: asset_operation_failed", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
