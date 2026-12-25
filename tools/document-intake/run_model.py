#!/usr/bin/env python3
"""Optional, CPU-only extraction of one controlled PNG page.

Model downloads occur only with --prepare. Inference verifies the prepared files
and uses local artifacts with Hugging Face offline mode enabled.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import resource
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_INPUT_PIXELS = 16_000_000
COORDINATES = "normalized_top_left"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def load_lock(backend: str) -> tuple[dict[str, Any], str]:
    lock_bytes = (HERE / "model-lock.json").read_bytes()
    lock = json.loads(lock_bytes)
    if lock["schema_version"] != 1:
        raise ValueError("Unsupported model-lock schema")
    return lock["backends"][backend], hashlib.sha256(lock_bytes).hexdigest()


def cache_root(cache_dir: Path, backend: str, lock_hash: str) -> Path:
    return cache_dir / backend / lock_hash


def model_identity(backend: str, spec: dict[str, Any], lock_hash: str) -> dict[str, Any]:
    return {
        "backend": backend,
        "task": spec["task"],
        "model_lock_sha256": lock_hash,
        "models": [
            {key: model[key] for key in ("name", "repository", "revision", "license")}
            for model in spec["models"]
        ],
        "device": "cpu",
        "python": sys.version.split()[0],
        "remote_code": False,
    }


def expected_files(spec: dict[str, Any]) -> list[str]:
    return [
        str(Path(model["directory"]) / filename)
        for model in spec["models"]
        for filename in model["files"]
    ]


def verify_prepared(root: Path, spec: dict[str, Any], lock_hash: str) -> None:
    receipt_path = root / "prepared.json"
    if not receipt_path.is_file():
        raise ValueError("Model data unavailable: run this backend with --prepare first")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("model_lock_sha256") != lock_hash:
        raise ValueError("Prepared model receipt does not match model-lock.json")
    records = receipt.get("files", {})
    if set(records) != set(expected_files(spec)):
        raise ValueError("Prepared model receipt has an unexpected file set")
    for relative, record in records.items():
        path = root / "artifacts" / relative
        if (
            not path.is_file()
            or path.stat().st_size != record["size_bytes"]
            or sha256_file(path) != record["sha256"]
        ):
            raise ValueError(f"Prepared model file missing or changed: {relative}")


def prepare(root: Path, spec: dict[str, Any], lock_hash: str) -> None:
    # This is the sole network phase. No credentials are needed for these models.
    from huggingface_hub import hf_hub_download

    records = {}
    for model in spec["models"]:
        destination = root / "artifacts" / model["directory"]
        for filename in model["files"]:
            path = Path(
                hf_hub_download(
                    repo_id=model["repository"],
                    revision=model["revision"],
                    filename=filename,
                    local_dir=destination,
                    token=False,
                )
            )
            relative = str(Path(model["directory"]) / filename)
            records[relative] = {
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
    write_json(
        root / "prepared.json",
        {
            "schema_version": 1,
            "model_lock_sha256": lock_hash,
            "files": records,
        },
    )
    verify_prepared(root, spec, lock_hash)


def configure_offline() -> None:
    # Set before importing transformers, Docling or huggingface_hub.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    os.environ["OMP_NUM_THREADS"] = "2"
    os.environ["MKL_NUM_THREADS"] = "2"


def open_png(path: Path) -> Any:
    from PIL import Image

    if not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("Input must be a local file no larger than 20 MiB")
    image = Image.open(path)
    try:
        if image.format != "PNG" or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Only a single-frame PNG is supported")
        if image.width * image.height > MAX_INPUT_PIXELS:
            raise ValueError("Input exceeds the 16-million-pixel limit")
        image.load()
        return image.convert("RGB")
    finally:
        image.close()


def normalized_box(box: Any, size: Any) -> list[float]:
    top_left = box.to_top_left_origin(page_height=size.height)
    if size.width <= 0 or size.height <= 0:
        raise ValueError("Invalid page dimensions")
    return [
        round(float(top_left.l / size.width), 8),
        round(float(top_left.t / size.height), 8),
        round(float(top_left.r / size.width), 8),
        round(float(top_left.b / size.height), 8),
    ]


def tesseract_identity() -> dict[str, Any]:
    version = subprocess.run(
        ["tesseract", "--version"], capture_output=True, text=True, check=True, timeout=10
    ).stdout.splitlines()[0]
    languages = subprocess.run(
        ["tesseract", "--list-langs"], capture_output=True, text=True, check=True, timeout=10
    ).stdout
    directory = re.search(r'List of available languages in "([^"]+)"', languages)
    if directory is None or "eng" not in languages.splitlines():
        raise ValueError("Tesseract English trained data is unavailable")
    data_path = Path(directory.group(1)) / "eng.traineddata"
    return {"version": version, "language": "eng", "traineddata_sha256": sha256_file(data_path)}


def tesseract_configuration(psm: int) -> dict[str, Any]:
    # Render sparse text at higher resolution to separate glyphs from table rules.
    dpi = 400.0 if psm == 11 else 216.0
    return {
        "psm": psm,
        "mode": "full_page",
        "scale": dpi / 72,
        "embed_render_dpi": True,
        "render_dpi": dpi,
    }


def run_docling(
    path: Path, artifacts: Path, spec: dict[str, Any], *, tesseract_psm: int = 3
) -> dict[str, Any]:
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.object_detection_engine_options import (
        TransformersObjectDetectionEngineOptions,
    )
    from docling.datamodel.pipeline_options import (
        LayoutObjectDetectionOptions,
        OcrMode,
        PdfPipelineOptions,
        TableFormerMode,
        TableStructureOptions,
        TesseractCliOcrOptions,
    )
    from docling.document_converter import DocumentConverter, ImageFormatOption

    layout = LayoutObjectDetectionOptions.from_preset(
        "layout_heron_default",
        engine_options=TransformersObjectDetectionEngineOptions(
            torch_dtype="float32", compile_model=False
        ),
    )
    layout.model_spec.revision = spec["models"][0]["revision"]
    options = PdfPipelineOptions()
    options.artifacts_path = artifacts
    options.accelerator_options = AcceleratorOptions(device=AcceleratorDevice.CPU, num_threads=2)
    options.layout_options = layout
    options.do_ocr = True
    configuration = tesseract_configuration(tesseract_psm)
    options.ocr_options = TesseractCliOcrOptions(
        lang=["eng"],
        mode=OcrMode.FULL_PAGE,
        psm=configuration["psm"],
        scale=configuration["scale"],
        embed_render_dpi=configuration["embed_render_dpi"],
    )
    options.do_table_structure = True
    options.table_structure_options = TableStructureOptions(
        mode=TableFormerMode.ACCURATE, do_cell_matching=True
    )
    options.document_timeout = 240
    options.enable_remote_services = False
    options.allow_external_plugins = False
    converter = DocumentConverter(
        allowed_formats=[InputFormat.IMAGE],
        format_options={InputFormat.IMAGE: ImageFormatOption(pipeline_options=options)},
    )
    result = converter.convert(
        path,
        raises_on_error=False,
        max_num_pages=1,
        max_file_size=MAX_INPUT_BYTES,
        page_range=(1, 1),
    )
    if result.status.value != "success":
        errors = "; ".join(str(error) for error in result.errors)
        raise RuntimeError(f"Docling conversion {result.status.value}: {errors[:1000]}")
    document = result.document
    if len(document.pages) != 1:
        raise ValueError("Expected one converted page")
    regions = []
    for item in document.texts:
        for provenance in item.prov:
            page = document.pages[provenance.page_no]
            regions.append(
                {
                    "text": item.text,
                    "page": 1,
                    "bbox": normalized_box(provenance.bbox, page.size),
                    "coordinate_system": COORDINATES,
                }
            )
    tables = []
    for item in document.tables:
        if len(item.prov) != 1:
            raise ValueError("Expected one provenance region for a single-page table")
        provenance = item.prov[0]
        page = document.pages[provenance.page_no]
        tables.append(
            {
                "page": 1,
                "bbox": normalized_box(provenance.bbox, page.size),
                "coordinate_system": COORDINATES,
                "num_rows": item.data.num_rows,
                "num_cols": item.data.num_cols,
                "cells": [
                    {
                        "text": cell.text,
                        "start_row": cell.start_row_offset_idx,
                        "end_row": cell.end_row_offset_idx,
                        "start_col": cell.start_col_offset_idx,
                        "end_col": cell.end_col_offset_idx,
                        "row_span": cell.row_span,
                        "col_span": cell.col_span,
                        "bbox": normalized_box(cell.bbox, page.size) if cell.bbox else None,
                        "coordinate_system": COORDINATES,
                        "column_header": cell.column_header,
                        "row_header": cell.row_header,
                    }
                    for cell in item.data.table_cells
                ],
            }
        )
    return {
        "text": document.export_to_text(traverse_pictures=True),
        "regions": regions,
        "tables": tables,
        "tokens": None,
        "truncated": False,
    }


def run_paddle(image: Any, artifacts: Path, spec: dict[str, Any]) -> dict[str, Any]:
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor

    torch.set_num_threads(2)
    model_path = artifacts / spec["models"][0]["directory"]
    model = (
        AutoModelForImageTextToText.from_pretrained(
            model_path,
            dtype=torch.float32,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
        )
        .to("cpu")
        .eval()
    )
    processor = AutoProcessor.from_pretrained(
        model_path, local_files_only=True, trust_remote_code=False
    )
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": spec["prompt"]},
            ],
        }
    ]
    inputs = processor.apply_chat_template(
        messages,
        add_generation_prompt=True,
        tokenize=True,
        return_dict=True,
        return_tensors="pt",
        processor_kwargs={
            "images_kwargs": {
                "size": {
                    "shortest_edge": processor.image_processor.size["shortest_edge"],
                    "longest_edge": spec["max_pixels"],
                }
            }
        },
    ).to("cpu")
    with torch.inference_mode():
        outputs = model.generate(**inputs, do_sample=False, max_new_tokens=spec["max_new_tokens"])
    generated = outputs[0, inputs["input_ids"].shape[-1] :].tolist()
    tokens = len(generated)
    eos = processor.tokenizer.eos_token_id
    ended = bool(generated) and generated[-1] == eos
    truncated = tokens >= spec["max_new_tokens"] and not ended
    if ended:
        generated.pop()
    text = processor.decode(generated)
    return {
        "text": text,
        # This box describes the input crop, not a predicted text box.
        "regions": [
            {
                "text": text,
                "page": 1,
                "bbox": [0.0, 0.0, 1.0, 1.0],
                "coordinate_system": COORDINATES,
            }
        ],
        "tables": [],
        "tokens": tokens,
        "truncated": truncated,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("docling", "paddle"), required=True)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument(
        "--prepare", action="store_true", help="Download pinned model files and exit"
    )
    parser.add_argument(
        "--tesseract-psm",
        type=int,
        choices=(3, 11),
        default=3,
        help="Docling Tesseract segmentation: 3 is baseline; 11 is an unqualified challenger",
    )
    args = parser.parse_args(argv)
    if not args.prepare and (args.input is None or args.output is None):
        parser.error("--input and --output are required for inference")

    started = time.monotonic()
    payload: dict[str, Any] = {
        "schema_version": 1,
        "backend": args.backend,
        "status": "failed",
        "text": "",
        "regions": [],
        "tables": [],
        "model_identity": {},
        "error": None,
        "metrics": {"tokens": None, "truncated": False},
    }
    try:
        spec, lock_hash = load_lock(args.backend)
        payload["model_identity"] = model_identity(args.backend, spec, lock_hash)
        if args.backend == "docling":
            payload["model_identity"]["ocr"] = tesseract_configuration(args.tesseract_psm)
        root = cache_root(args.cache_dir.resolve(), args.backend, lock_hash)
        if args.prepare:
            prepare(root, spec, lock_hash)
            payload["prepared_assets"] = json.loads(
                (root / "prepared.json").read_text(encoding="utf-8")
            )
            payload["model_identity"]["prepared_manifest_sha256"] = sha256_file(
                root / "prepared.json"
            )
            payload["model_identity"]["phase"] = "preparation"
            payload["status"] = "complete"
        else:
            configure_offline()
            verify_prepared(root, spec, lock_hash)
            payload["model_identity"]["prepared_manifest_sha256"] = sha256_file(
                root / "prepared.json"
            )
            image = open_png(args.input.resolve())
            try:
                payload["model_identity"]["input_sha256"] = sha256_file(args.input)
                payload["model_identity"]["input_pixels"] = list(image.size)
                packages = ("torch", "torchvision", "transformers", "huggingface-hub")
                if args.backend == "docling":
                    packages += ("docling-slim", "docling-core", "docling-ibm-models")
                    payload["model_identity"]["ocr"].update(tesseract_identity())
                payload["model_identity"]["package_versions"] = {
                    name: importlib.metadata.version(name) for name in packages
                }
                if args.backend == "docling":
                    extraction = run_docling(
                        args.input.resolve(),
                        root / "artifacts",
                        spec,
                        tesseract_psm=args.tesseract_psm,
                    )
                else:
                    extraction = run_paddle(image, root / "artifacts", spec)
                for field in ("text", "regions", "tables"):
                    payload[field] = extraction[field]
                for field in ("tokens", "truncated"):
                    payload["metrics"][field] = extraction[field]
                if extraction["truncated"]:
                    payload["error"] = "Paddle generation reached the token limit"
                else:
                    payload["status"] = "complete"
            finally:
                image.close()
    except Exception as error:
        payload["error"] = f"{type(error).__name__}: {error}"[:2000]

    payload["metrics"].update(
        {
            "elapsed_seconds": round(time.monotonic() - started, 4),
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
    )
    if args.output is not None:
        write_json(args.output, payload)
    print(
        json.dumps(
            {"backend": args.backend, "status": payload["status"], "error": payload["error"]}
        )
    )
    return 0 if payload["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
