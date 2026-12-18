#!/usr/bin/env python3
"""Offline text-only LiteRT-LM smoke test; not a retrieval or clinical result."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import math
import re
import time
from collections.abc import Sequence
from pathlib import Path

MODEL_BYTES = 164_282_368
MODEL_REVISION = "9464e89ab31f12a5084fd587bad1f7d7f4fda1c2"
RUNTIME_VERSION = "0.21.0"
DIMENSIONS = (256, 512, 768)


def format_text(role: str, text: str, title: str = "") -> str:
    """Apply task-specific formatting to a nonempty public test text."""
    text, title = text.strip(), title.strip()
    if not text:
        raise ValueError("text must be nonempty")
    if role == "document":
        return f"title: {title or 'none'} | text: {text}"
    if title:
        raise ValueError("only documents may specify titles")
    if role == "query":
        return f"task: search result | query: {text}"
    if role == "similarity":
        return f"task: sentence similarity | query: {text}"
    raise ValueError("unsupported role")


def check_asset(path: Path, expected_size: int, expected_sha256: str) -> str:
    """Validate local bytes against an independently reviewed size and digest."""
    if not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("a reviewed SHA-256 is required")
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("symlinked model paths are unsupported")
    if not path.is_file() or path.stat().st_size != expected_size:
        raise ValueError("model file missing or size mismatch")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected_sha256:
        raise ValueError("model SHA-256 mismatch")
    return actual


def check_vector(values: Sequence[float], dimensions: int) -> float:
    """Fail on unexpected dimension, nonfinite values or non-unit norm."""
    if dimensions not in DIMENSIONS or len(values) != dimensions:
        raise ValueError("unsupported or mismatched dimension")
    if not all(math.isfinite(value) for value in values):
        raise ValueError("nonfinite vector")
    norm = math.hypot(*values)
    if not math.isclose(norm, 1.0, rel_tol=0.0, abs_tol=1e-4):
        raise ValueError("vector is not L2 normalized")
    return norm


def main(argv: list[str] | None = None) -> int:
    """Run only fixed synthetic prompts; never download or publish assets."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--sha256", required=True, help="Independently reviewed model-byte SHA-256")
    args = parser.parse_args(argv)
    digest = check_asset(args.model, MODEL_BYTES, args.sha256)
    version = importlib.metadata.version("litert-lm")
    if version != RUNTIME_VERSION:
        raise ValueError(f"expected litert-lm {RUNTIME_VERSION}")
    runtime = importlib.import_module("litert_lm")
    prompts = (
        format_text("query", "Congenital phenotype terminology"),
        format_text("document", "Synthetic phenotype descriptor"),
        format_text("similarity", "Feature terminology"),
    )
    started = time.perf_counter()
    results: list[dict[str, int | float]] = []
    with runtime.EmbeddingEngine(str(args.model), backend=runtime.Backend.CPU()) as engine:
        for dimensions in DIMENSIONS:
            options = runtime.EmbeddingOptions(normalize=True, output_size=dimensions)
            for prompt in prompts:
                tick = time.perf_counter()
                vector = engine.compute_embedding(prompt, options=options).embedding
                results.append(
                    {
                        "dimensions": dimensions,
                        "norm": check_vector(vector, dimensions),
                        "seconds": time.perf_counter() - tick,
                    }
                )
    print(
        json.dumps(
            {
                "model_revision": MODEL_REVISION,
                "asset_sha256": digest,
                "runtime_version": version,
                "backend": "cpu",
                "results": results,
                "seconds": time.perf_counter() - started,
                "scope": "fixed_synthetic_smoke_only",
                "numerical_reference_qualified": False,
                "scientific_qualified": False,
            },
            allow_nan=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
