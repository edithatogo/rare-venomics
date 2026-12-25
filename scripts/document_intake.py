#!/usr/bin/env python3
"""Bounded advisory document intake with native extraction before optional OCR."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, cast

from acquisition_batch import local_path, record
from model_eval import verify_artifact

ROOT = Path(__file__).resolve().parents[1]
Record = dict[str, Any]
MAX_BYTES = 20 * 1024 * 1024
MAX_OUTPUT = 2 * 1024 * 1024
MAX_PAGES = 5
STRUCTURED = {".csv", ".tsv", ".json", ".xml", ".xlsx"}
LITERALS = ["SYN-001", "SYN-002", "0.005", "12.50", "mg/mL", "ng/mL"]
SYNTHETIC_TABLE = [
    ["Specimen", "Abundance", "Unit"],
    ["SYN-001", "0.005", "mg/mL"],
    ["SYN-002", "12.50", "ng/mL"],
]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, value: Record) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> Record:
    value = record(path)
    json.dumps(value, allow_nan=False)
    return value


class ExecutionError(RuntimeError):
    def __init__(self, detail: Record):
        self.detail = detail
        super().__init__(str(detail["reason"]))


def execute(
    argv: list[str], directory: Path, outputs: tuple[Path, ...] = (), timeout: float = 45
) -> Record:
    """Bound duration and generated output, including failed subprocess attempts."""
    started = time.monotonic()
    stdout_path, stderr_path = directory / "stdout.log", directory / "stderr.log"
    watched = (stdout_path, stderr_path, *outputs)
    reason: str | None = None
    with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        with subprocess.Popen(
            argv, stdout=stdout, stderr=stderr, start_new_session=True
        ) as process:
            while process.poll() is None:
                if time.monotonic() - started > timeout:
                    reason = "timeout"
                if any(p.exists() and p.stat().st_size > MAX_OUTPUT for p in watched):
                    reason = "output_limit"
                if reason:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    break
                time.sleep(0.02)
            code = process.wait()
    if any(p.exists() and p.stat().st_size > MAX_OUTPUT for p in watched):
        reason = "output_limit"
    detail: Record = {
        "exit_code": code,
        "elapsed_seconds": round(time.monotonic() - started, 4),
        "reason": reason or ("nonzero_exit" if code else "complete"),
    }
    if reason or code:
        # Read only bounded excerpts: a child may overshoot the watched limit.
        for name, path in (("stdout", stdout_path), ("stderr", stderr_path)):
            with path.open("rb") as stream:
                limit = min(MAX_OUTPUT, 4096)
                excerpt = stream.read(limit + 1)
            detail[name] = excerpt[:limit].decode("utf-8", errors="replace")
            detail[f"{name}_truncated"] = len(excerpt) > limit
        raise ExecutionError(detail)
    detail["stdout"] = stdout_path.read_text(encoding="utf-8", errors="replace")
    detail["stderr"] = stderr_path.read_text(encoding="utf-8", errors="replace")
    return detail


def load_manifest(path: Path, expected_sha256: str) -> tuple[Record, list[Record]]:
    verify_artifact(path, path.stat().st_size, expected_sha256)
    manifest = read_json(path)
    if (
        set(manifest) != {"schema_version", "sources"}
        or type(manifest["schema_version"]) is not int
        or manifest["schema_version"] != 1
    ):
        raise ValueError("unsupported intake manifest schema")
    sources = manifest["sources"]
    if not isinstance(sources, list) or not 1 <= len(cast(list[object], sources)) <= 5:
        raise ValueError("manifest needs one to five sources")
    rows: list[Record] = []
    seen: set[str] = set()
    pages_total = 0
    for item in cast(list[object], sources):
        if not isinstance(item, dict):
            raise ValueError("invalid source record")
        row = cast(Record, item)
        if set(row) != {
            "id",
            "path",
            "size_bytes",
            "sha256",
            "eligibility",
            "rights_evidence",
            "pages",
            "reference_literals",
        }:
            raise ValueError("unexpected source fields")
        identifier = row["id"]
        if not isinstance(identifier, str) or not re.fullmatch(r"[a-z0-9-]{1,60}", identifier):
            raise ValueError("invalid source identity")
        if identifier in seen:
            raise ValueError("duplicate source identity")
        seen.add(identifier)
        source = local_path(path.parent, row["path"])
        if source.suffix.lower() not in STRUCTURED | {".pdf", ".png"}:
            raise ValueError("unsupported input format")
        size = row["size_bytes"]
        if type(size) is not int or not 0 < size <= MAX_BYTES:
            raise ValueError("source exceeds byte limit")
        if not isinstance(row["sha256"], str):
            raise ValueError("invalid source checksum")
        verify_artifact(source, size, row["sha256"])
        if row["eligibility"] not in ("synthetic", "approved-public"):
            raise ValueError("source is not eligible for this public intake pilot")
        rights = row["rights_evidence"]
        if not isinstance(rights, str) or not 1 <= len(rights.strip()) <= 500:
            raise ValueError("source rights evidence is required")
        pages = row["pages"]
        if not isinstance(pages, list) or not 1 <= len(cast(list[object], pages)) <= MAX_PAGES:
            raise ValueError("invalid page selection")
        pages = cast(list[Any], pages)
        if any(type(p) is not int or not 1 <= p <= 10000 for p in pages):
            raise ValueError("invalid page number")
        if len(set(cast(list[int], pages))) != len(pages):
            raise ValueError("duplicate selected page")
        if source.suffix.lower() != ".pdf" and pages != [1]:
            raise ValueError("non-PDF inputs have one logical page")
        pages_total += len(pages)
        literals = row["reference_literals"]
        if not isinstance(literals, list) or len(cast(list[object], literals)) > 100:
            raise ValueError("invalid reference literal list")
        literals = cast(list[Any], literals)
        if any(not isinstance(x, str) or not 1 <= len(x) <= 200 for x in literals):
            raise ValueError("invalid reference literal")
        if len(set(cast(list[str], literals))) != len(literals):
            raise ValueError("duplicate reference literal")
        rows.append(row)
    if pages_total > MAX_PAGES:
        raise ValueError("selected page budget exceeded")
    return manifest, rows


def literal_metrics(text: str, expected: list[str]) -> Record | None:
    """Exact literal presence only, never row association or table accuracy."""
    if not expected:
        return None
    matched = [
        s
        for s in expected
        if re.search(r"(?<![\w.+/%−-])" + re.escape(s) + r"(?![\w.+/%−-])", text)
    ]
    return {
        "metric": "exact_literal_presence",
        "expected": len(expected),
        "matched": len(matched),
        "missing": [s for s in expected if s not in matched],
        "table_relationships_scored": False,
        "scientific_accuracy_qualified": False,
    }


def parse_native(content: str, page_number: int) -> Record:
    if "<!ENTITY" in content.upper():
        raise ValueError("XML entity declarations are not accepted")
    tree = ET.fromstring(content)
    pages = [p for p in tree.iter() if p.tag.rsplit("}", 1)[-1] == "page"]
    if len(pages) != 1:
        raise ValueError("native extraction did not return exactly one selected page")
    page = pages[0]
    width, height = float(page.attrib["width"]), float(page.attrib["height"])
    if not all(math.isfinite(x) and x > 0 for x in (width, height)):
        raise ValueError("invalid page dimensions")
    regions: list[Record] = []
    lines: list[str] = []
    for line in page.iter():
        if line.tag.rsplit("}", 1)[-1] != "line":
            continue
        words: list[str] = []
        for word in line:
            if word.tag.rsplit("}", 1)[-1] != "word":
                continue
            text = "".join(word.itertext())
            box = [
                float(word.attrib[k]) / scale
                for k, scale in (
                    ("xMin", width),
                    ("yMin", height),
                    ("xMax", width),
                    ("yMax", height),
                )
            ]
            if not all(math.isfinite(x) and 0 <= x <= 1 for x in box):
                raise ValueError("native word outside page bounds")
            if box[0] > box[2] or box[1] > box[3]:
                raise ValueError("reversed native word bounds")
            words.append(text)
            regions.append(
                {
                    "text": text,
                    "page": page_number,
                    "bbox": box,
                    "coordinate_system": "normalized-top-left",
                }
            )
        lines.append(" ".join(words))
    return {
        "text": "\n".join(lines),
        "regions": regions,
        "tables": [],
        "adequacy": "requires_source_review",
    }


def native_page(source: Path, page: int, work: Path) -> Record:
    output = work / "native.xhtml"
    execution = execute(
        [
            "pdftotext",
            "-bbox-layout",
            "-enc",
            "UTF-8",
            "-f",
            str(page),
            "-l",
            str(page),
            str(source),
            str(output),
        ],
        work,
        (output,),
    )
    result = parse_native(output.read_text(encoding="utf-8"), page)
    result["execution"] = {k: v for k, v in execution.items() if k not in ("stdout", "stderr")}
    return result


def render_page(source: Path, page: int, work: Path) -> Path:
    output = work / "raster.png"
    execute(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-scale-to",
            "1024",
            "-singlefile",
            "-png",
            str(source),
            str(output.with_suffix("")),
        ],
        work,
        (output,),
    )
    return output


def model_page(
    source: Path,
    backend: str,
    runtime_python: Path,
    cache: Path,
    work: Path,
    page: int,
    tesseract_psm: int = 3,
) -> Record:
    output = work / "model.json"
    command = [
        str(runtime_python),
        str(ROOT / "tools/document-intake/run_model.py"),
        "--backend",
        backend,
        "--input",
        str(source),
        "--output",
        str(output),
        "--cache-dir",
        str(cache),
    ]
    if backend == "docling":
        command.extend(["--tesseract-psm", str(tesseract_psm)])
    try:
        execution = execute(command, work, (output,), timeout=600)
    except ExecutionError as exc:
        if output.is_file() and output.stat().st_size <= MAX_OUTPUT:
            try:
                exc.detail["backend_result"] = read_json(output)
            except (ValueError, OSError):
                exc.detail["backend_result_invalid"] = True
        raise
    result = read_json(output)
    if (
        type(result.get("schema_version")) is not int
        or result.get("schema_version") != 1
        or result.get("backend") != backend
    ):
        raise ValueError("unexpected OCR receipt identity")
    if result.get("status") != "complete":
        raise ExecutionError({"reason": "backend_failed", "backend_result": result})
    metrics = result.get("metrics")
    if not isinstance(metrics, dict):
        raise ValueError("invalid OCR metrics")
    metrics = cast(Record, metrics)
    if type(metrics.get("truncated")) is not bool:
        raise ValueError("OCR truncation evidence is required")
    if result.get("truncated", False) or metrics["truncated"]:
        raise ExecutionError({"reason": "backend_failed_or_truncated", "backend_result": result})
    identity = result.get("model_identity")
    if not isinstance(identity, dict):
        raise ValueError("OCR model identity is required")
    if cast(Record, identity).get("input_sha256") != sha256(source):
        raise ValueError("OCR input identity does not match its source")
    if not isinstance(result.get("text"), str) or not isinstance(result.get("regions"), list):
        raise ValueError("invalid OCR extraction shape")
    for value in cast(list[object], result["regions"]):
        if not isinstance(value, dict):
            raise ValueError("unexpected OCR region")
        region = cast(Record, value)
        if type(region.get("page")) is not int or region.get("page") != 1:
            raise ValueError("unexpected OCR region page")
        validate_region(region)
        region["page"] = page
    tables = result.get("tables", [])
    if not isinstance(tables, list):
        raise ValueError("invalid OCR tables")
    for value in cast(list[object], tables):
        if not isinstance(value, dict):
            raise ValueError("invalid OCR table")
        table = cast(Record, value)
        if type(table.get("page")) is not int or table.get("page") != 1:
            raise ValueError("unexpected OCR table page")
        validate_region(table, require_text=False)
        validate_table(table)
        table["page"] = page
    result["input_sha256"] = sha256(source)
    result["execution"] = {k: v for k, v in execution.items() if k not in ("stdout", "stderr")}
    result["adequacy"] = "requires_source_review"
    return result


def validate_region(region: Record, require_text: bool = True) -> None:
    if require_text and not isinstance(region.get("text"), str):
        raise ValueError("OCR region text is invalid")
    if region.get("coordinate_system") != "normalized_top_left":
        raise ValueError("OCR coordinate system is invalid")
    box = region.get("bbox")
    if not isinstance(box, list) or len(cast(list[object], box)) != 4:
        raise ValueError("OCR bounding box is invalid")
    box = cast(list[Any], box)
    if any(type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 1 for x in box):
        raise ValueError("OCR bounding box is outside page")
    if box[0] > box[2] or box[1] > box[3]:
        raise ValueError("OCR bounding box is reversed")


def validate_table(table: Record) -> None:
    rows, columns = table.get("num_rows"), table.get("num_cols")
    if any(type(n) is not int or not 1 <= n <= 10000 for n in (rows, columns)):
        raise ValueError("OCR table dimensions are invalid")
    rows, columns = cast(int, rows), cast(int, columns)
    cells = table.get("cells")
    if not isinstance(cells, list) or not cells:
        raise ValueError("OCR table cells are required")
    for value in cast(list[object], cells):
        if not isinstance(value, dict):
            raise ValueError("OCR table cell is invalid")
        cell = cast(Record, value)
        for axis, limit in (("row", rows), ("col", columns)):
            start, end, span = (
                cell.get(f"start_{axis}"),
                cell.get(f"end_{axis}"),
                cell.get(f"{axis}_span"),
            )
            if any(type(n) is not int for n in (start, end, span)):
                raise ValueError("OCR table offsets must be integers")
            start, end, span = cast(int, start), cast(int, end), cast(int, span)
            if not 0 <= start < end <= limit or span != end - start:
                raise ValueError("OCR table cell spans are inconsistent")
        if not isinstance(cell.get("text"), str):
            raise ValueError("OCR table text is invalid")
        if any(type(cell.get(k)) is not bool for k in ("row_header", "column_header")):
            raise ValueError("OCR header markers must be booleans")
        if cell.get("bbox") is not None:
            validate_region(cell)


def qualify(
    manifest_path: Path,
    manifest_sha: str,
    output: Path,
    backend: str = "native",
    runtime_python: Path | None = None,
    cache: Path | None = None,
    tesseract_psm: int = 3,
) -> Record:
    if backend not in ("native", "docling", "paddle"):
        raise ValueError("unsupported extraction backend")
    if type(tesseract_psm) is not int or tesseract_psm not in (3, 11):
        raise ValueError("unsupported Tesseract page segmentation mode")
    if backend != "native" and (runtime_python is None or cache is None):
        raise ValueError("OCR requires its separate runtime and prepared model cache")
    _, sources = load_manifest(manifest_path, manifest_sha)
    output.mkdir(parents=True, exist_ok=False)
    receipt: Record = {
        "schema_version": 1,
        "purpose": "document-intake-advisory",
        "backend": backend,
        "manifest_sha256": manifest_sha,
        "code_sha256": sha256(Path(__file__)),
        "scientific_qualification": False,
        "issue_actions": [],
        "sources": [],
        "source_eligibility_is_a_reviewed_declaration": True,
        "limits": {
            "source_bytes": MAX_BYTES,
            "selected_pages": MAX_PAGES,
            "process_output_bytes": MAX_OUTPUT,
            "ocr_process_seconds": 600,
        },
    }
    if backend == "docling":
        receipt["tesseract_psm"] = tesseract_psm
    results: list[Record] = []
    for source_row in sources:
        source = local_path(manifest_path.parent, source_row["path"])
        result: Record = {"source": source_row, "pages": []}
        results.append(result)
        if source.suffix.lower() in STRUCTURED:
            result.update(status="native_handler", routing_signals=["use_existing_native_reader"])
            continue
        page_results: list[Record] = []
        for page in cast(list[int], source_row["pages"]):
            item: Record = {"page": page}
            page_results.append(item)
            with tempfile.TemporaryDirectory(prefix="document-intake-") as temporary:
                work = Path(temporary)
                try:
                    snapshot = work / ("input" + source.suffix.lower())
                    with source.open("rb") as stream:
                        snapshot.write_bytes(stream.read(MAX_BYTES + 1))
                    verify_artifact(snapshot, source_row["size_bytes"], source_row["sha256"])
                    native = (
                        native_page(snapshot, page, work)
                        if source.suffix.lower() == ".pdf"
                        else None
                    )
                    if native is not None:
                        item["native"] = native
                    if native and native["text"].strip():
                        item.update(status="native_extracted", extraction=native)
                    elif backend == "native":
                        item.update(status="ocr_required", abstention="no_ocr_backend_selected")
                    else:
                        image = (
                            render_page(snapshot, page, work) if native is not None else snapshot
                        )
                        assert runtime_python is not None and cache is not None
                        model = model_page(
                            image, backend, runtime_python, cache, work, page, tesseract_psm
                        )
                        item.update(status="ocr_extracted", extraction=model)
                    if "extraction" in item:
                        item["literal_metrics"] = literal_metrics(
                            item["extraction"]["text"], source_row["reference_literals"]
                        )
                        item["routing_signals"] = ["source_review_required"]
                except (ExecutionError, OSError, ValueError, KeyError, ET.ParseError) as exc:
                    item.update(status="failed", error_type=type(exc).__name__)
                    item["failure"] = exc.detail if isinstance(exc, ExecutionError) else str(exc)
        result["pages"] = page_results
        result["status"] = (
            "failed" if any(p["status"] == "failed" for p in page_results) else "processed"
        )
    receipt["sources"] = results
    failed = sum(r["status"] == "failed" for r in results)
    abstentions = sum(p["status"] == "ocr_required" for r in results for p in r["pages"])
    receipt.update(failed_sources=failed, abstained_pages=abstentions)
    receipt["status"] = (
        "failed" if failed else ("completed_with_abstention" if abstentions else "complete")
    )
    write_json(output / "receipt.json", receipt)
    return receipt


def synthetic_table_metrics(tables: object) -> Record:
    """Score unchanged cell positions and report header flags independently."""
    result: Record = {
        "status": "unmeasured" if tables == [] else "invalid",
        "structure_matched": False,
        "cells_expected": 9,
        "cells_matched": 0,
        "headers_expected": 3,
        "headers_matched": 0,
        "cell_relationships_accepted": False,
        "header_flags_accepted": False,
    }
    if not isinstance(tables, list) or len(cast(list[object], tables)) != 1:
        return result
    value = cast(list[object], tables)[0]
    if not isinstance(value, dict):
        return result
    table = cast(Record, value)
    if type(table.get("page")) is not int or table.get("page") != 1:
        return result
    try:
        validate_region(table, require_text=False)
        validate_table(table)
    except ValueError:
        return result
    cells = cast(list[Record], table["cells"])
    positions: dict[tuple[int, int], Record] = {}
    structure = table["num_rows"] == 3 and table["num_cols"] == 3 and len(cells) == 9
    for cell in cells:
        position = (cell["start_row"], cell["start_col"])
        if position in positions or cell["row_span"] != 1 or cell["col_span"] != 1:
            structure = False
        positions[position] = cell
    result["structure_matched"] = structure
    mismatches: list[Record] = []
    correct_flags = 0
    for row, values in enumerate(SYNTHETIC_TABLE):
        for column, expected in enumerate(values):
            cell = positions.get((row, column), {})
            observed = cell.get("text")
            if observed == expected:
                result["cells_matched"] += 1
                if row == 0 and cell.get("column_header") is True:
                    result["headers_matched"] += 1
            else:
                mismatches.append(
                    {"row": row, "column": column, "expected": expected, "observed": observed}
                )
            correct_flags += cell.get("column_header") is (row == 0)
    result.update(
        status="scored",
        mismatches=mismatches,
        cell_relationships_accepted=structure and result["cells_matched"] == 9,
        header_flags_accepted=structure and correct_flags == 9,
    )
    return result


def evaluate_synthetic(
    manifest_path: Path,
    manifest_sha: str,
    receipt_path: Path,
    receipt_sha: str,
    output: Path,
    backend: str = "native",
    tesseract_psm: int = 3,
) -> Record:
    """Require literal/cell recovery; a completed model process is insufficient."""
    if backend not in ("native", "docling", "paddle"):
        raise ValueError("unsupported extraction backend")
    if type(tesseract_psm) is not int or tesseract_psm not in (3, 11):
        raise ValueError("unsupported Tesseract page segmentation mode")
    _, sources = load_manifest(manifest_path, manifest_sha)
    expected = {"native-pdf": "native.pdf", "scan-png": "scan.png", "native-csv": "native.csv"}
    if {source["id"] for source in sources} != set(expected):
        raise ValueError("synthetic evaluation requires all three fixed controls")
    for source in sources:
        if (
            source["path"] != expected[source["id"]]
            or source["eligibility"] != "synthetic"
            or source["pages"] != [1]
            or source["reference_literals"] != ([] if source["id"] == "native-csv" else LITERALS)
        ):
            raise ValueError("synthetic control identity or reference changed")
    size = receipt_path.stat().st_size
    if not 0 < size <= MAX_BYTES:
        raise ValueError("synthetic receipt exceeds byte limit")
    verify_artifact(receipt_path, size, receipt_sha)
    receipt = read_json(receipt_path)
    if (
        type(receipt.get("schema_version")) is not int
        or receipt.get("schema_version") != 1
        or receipt.get("purpose") != "document-intake-advisory"
        or receipt.get("backend") != backend
        or receipt.get("manifest_sha256") != manifest_sha
        or receipt.get("code_sha256") != sha256(Path(__file__))
        or receipt.get("scientific_qualification") is not False
        or receipt.get("issue_actions") != []
        or any(type(receipt.get(k)) is not int for k in ("failed_sources", "abstained_pages"))
    ):
        raise ValueError("synthetic receipt identity, counters or scope is invalid")
    if backend == "docling" and (
        type(receipt.get("tesseract_psm")) is not int
        or receipt.get("tesseract_psm") != tesseract_psm
    ):
        raise ValueError("synthetic receipt has a different OCR configuration")
    values = receipt.get("sources")
    if not isinstance(values, list) or len(cast(list[object], values)) != 3:
        raise ValueError("synthetic receipt source inventory is incomplete")
    by_id: dict[str, Record] = {}
    for value in cast(list[object], values):
        if not isinstance(value, dict):
            raise ValueError("synthetic receipt source is invalid")
        value = cast(Record, value)
        if not isinstance(value.get("source"), dict):
            raise ValueError("synthetic receipt source is invalid")
        identifier = value["source"].get("id")
        if not isinstance(identifier, str) or identifier not in expected or identifier in by_id:
            raise ValueError("synthetic receipt has a duplicate or unexpected source")
        by_id[identifier] = value
    checks: list[Record] = []
    controls: list[Record] = []

    def check(name: str, condition: bool) -> None:
        checks.append({"name": name, "passed": condition})

    check("no_failed_sources", receipt["failed_sources"] == 0)
    abstentions = 1 if backend == "native" else 0
    check("expected_abstentions", receipt["abstained_pages"] == abstentions)
    check(
        "execution_status",
        receipt.get("status") == ("completed_with_abstention" if abstentions else "complete"),
    )
    for source in sources:
        identifier = source["id"]
        row = by_id[identifier]
        if json.dumps(row["source"], sort_keys=True) != json.dumps(source, sort_keys=True):
            raise ValueError("synthetic receipt source does not match the pinned manifest")
        control: Record = {"id": identifier, "literal_metrics": None}
        controls.append(control)
        if identifier == "native-csv":
            check(
                "native-csv.route",
                row.get("status") == "native_handler"
                and row.get("pages") == []
                and row.get("routing_signals") == ["use_existing_native_reader"],
            )
            continue
        pages = row.get("pages")
        if not isinstance(pages, list) or len(cast(list[object], pages)) != 1:
            raise ValueError("synthetic receipt must contain one selected page per document")
        page = cast(list[object], pages)[0]
        if not isinstance(page, dict):
            raise ValueError("synthetic receipt page is invalid")
        page = cast(Record, page)
        if type(page.get("page")) is not int or page.get("page") != 1:
            raise ValueError("synthetic receipt page identity is invalid")
        check(f"{identifier}.processed", row.get("status") == "processed")
        if identifier == "scan-png" and backend == "native":
            check(
                "scan-png.expected_abstention",
                page.get("status") == "ocr_required"
                and page.get("abstention") == "no_ocr_backend_selected"
                and "extraction" not in page,
            )
            continue
        is_ocr = identifier == "scan-png"
        check(
            f"{identifier}.route",
            page.get("status") == ("ocr_extracted" if is_ocr else "native_extracted"),
        )
        extraction = page.get("extraction", {})
        if not isinstance(extraction, dict):
            raise ValueError("synthetic extraction must be an object")
        extraction = cast(Record, extraction)
        text = extraction.get("text", "")
        if not isinstance(text, str):
            raise ValueError("synthetic extraction text must be a string")
        metrics = literal_metrics(text, LITERALS)
        assert metrics is not None
        control["literal_metrics"] = metrics
        check(f"{identifier}.literal_recovery", metrics["matched"] == len(LITERALS))
        check(
            f"{identifier}.reported_metrics",
            json.dumps(page.get("literal_metrics"), sort_keys=True)
            == json.dumps(metrics, sort_keys=True),
        )
        execution = extraction.get("execution", {})
        if not isinstance(execution, dict):
            raise ValueError("synthetic execution metadata must be an object")
        execution = cast(Record, execution)
        check(
            f"{identifier}.execution",
            type(execution.get("exit_code")) is int
            and execution.get("exit_code") == 0
            and execution.get("reason") == "complete",
        )
        if is_ocr and extraction:
            identity, runtime_metrics = extraction.get("model_identity"), extraction.get("metrics")
            if not isinstance(identity, dict) or not isinstance(runtime_metrics, dict):
                raise ValueError("synthetic OCR identity and runtime metrics are required")
            identity, runtime_metrics = cast(Record, identity), cast(Record, runtime_metrics)
            if (
                type(extraction.get("schema_version")) is not int
                or extraction.get("schema_version") != 1
                or extraction.get("backend") != backend
                or extraction.get("input_sha256") != source["sha256"]
                or identity.get("input_sha256") != source["sha256"]
            ):
                raise ValueError("synthetic OCR output identity does not match its source")
            check("scan-png.complete", extraction.get("status") == "complete")
            check(
                "scan-png.untruncated",
                runtime_metrics.get("truncated") is False
                and extraction.get("truncated", False) is False,
            )
            if backend == "docling":
                ocr = identity.get("ocr", {})
                if not isinstance(ocr, dict):
                    raise ValueError("synthetic OCR configuration must be an object")
                ocr = cast(Record, ocr)
                if type(ocr.get("psm")) is not int or ocr.get("psm") != tesseract_psm:
                    raise ValueError("synthetic OCR output has a different segmentation mode")
                expected_dpi = 400 if tesseract_psm == 11 else 216
                if (
                    ocr.get("mode") != "full_page"
                    or ocr.get("embed_render_dpi") is not True
                    or ocr.get("render_dpi") != expected_dpi
                    or ocr.get("scale") != expected_dpi / 72
                ):
                    raise ValueError("synthetic OCR output has different render settings")
                table_metrics = synthetic_table_metrics(extraction.get("tables"))
                control["table_metrics"] = table_metrics
                check("scan-png.cell_relationships", table_metrics["cell_relationships_accepted"])
    failed = [item["name"] for item in checks if not item["passed"]]
    result: Record = {
        "schema_version": 1,
        "purpose": "document-intake-synthetic-acceptance",
        "status": "failed" if failed else "passed",
        "accepted": not failed,
        "acceptance_scope": "fixed_synthetic_literals_and_docling_cell_positions_only",
        "backend": backend,
        "manifest_sha256": manifest_sha,
        "receipt_sha256": receipt_sha,
        "code_sha256": sha256(Path(__file__)),
        "checks": checks,
        "failed_checks": failed,
        "controls": controls,
        "header_flags_are_separately_scored": backend == "docling",
        "invented_content_beyond_references_scored": False,
        "model_execution_verified": False,
        "real_document_accuracy_qualified": False,
        "scientific_qualification": False,
        "issue_actions": [],
    }
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def synthetic_pdf() -> bytes:
    """Small deterministic native-text control without an external PDF library."""
    entries = [
        (30, 270, "Synthetic document intake qualification"),
        (30, 220, "Specimen"),
        (170, 220, "Abundance"),
        (300, 220, "Unit"),
        (30, 195, "SYN-001"),
        (170, 195, "0.005"),
        (300, 195, "mg/mL"),
        (30, 170, "SYN-002"),
        (170, 170, "12.50"),
        (300, 170, "ng/mL"),
        (30, 90, "Footnote: synthetic values; no patient records."),
    ]
    commands = [f"BT /F1 12 Tf {x} {y} Td ({text}) Tj ET" for x, y, text in entries]
    commands.extend(f"30 {y} m 390 {y} l S" for y in (237, 207, 182, 152))
    commands.extend(f"{x} 152 m {x} 237 l S" for x in (30, 160, 290, 390))
    content = ("\n".join(commands) + "\n").encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 420 300] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"endstream",
    ]
    result = b"%PDF-1.4\n"
    offsets = [0]
    for index, value in enumerate(objects, 1):
        offsets.append(len(result))
        result += f"{index} 0 obj\n".encode() + value + b"\nendobj\n"
    xref = len(result)
    result += b"xref\n0 6\n0000000000 65535 f \n"
    result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
    result += f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return result


def fixture(directory: Path) -> Record:
    directory.mkdir(parents=True, exist_ok=False)
    pdf = directory / "native.pdf"
    pdf.write_bytes(synthetic_pdf())
    with tempfile.TemporaryDirectory(prefix="document-fixture-") as temporary:
        raster = render_page(pdf, 1, Path(temporary))
        (directory / "scan.png").write_bytes(raster.read_bytes())
    (directory / "native.csv").write_text(
        "specimen,abundance,unit\nSYN-001,0.005,mg/mL\nSYN-002,12.50,ng/mL\n", encoding="utf-8"
    )
    sources: list[Record] = []
    for name in ("native.pdf", "scan.png", "native.csv"):
        path = directory / name
        sources.append(
            {
                "id": name.replace(".", "-"),
                "path": name,
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
                "eligibility": "synthetic",
                "pages": [1],
                "rights_evidence": "Generated by scripts/document_intake.py; invented records.",
                "reference_literals": LITERALS if path.suffix != ".csv" else [],
            }
        )
    manifest = directory / "manifest.json"
    write_json(manifest, {"schema_version": 1, "sources": sources})
    return {"manifest_path": str(manifest), "sha256": sha256(manifest)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("fixture")
    generate.add_argument("--output-dir", type=Path, required=True)
    run = commands.add_parser("qualify")
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--manifest-sha256", required=True)
    run.add_argument("--output-dir", type=Path, required=True)
    run.add_argument("--backend", choices=("native", "docling", "paddle"), default="native")
    run.add_argument("--runtime-python", type=Path)
    run.add_argument("--cache-dir", type=Path)
    run.add_argument("--tesseract-psm", type=int, choices=(3, 11), default=3)
    evaluate = commands.add_parser("evaluate-synthetic")
    evaluate.add_argument("--manifest", type=Path, required=True)
    evaluate.add_argument("--manifest-sha256", required=True)
    evaluate.add_argument("--receipt", type=Path, required=True)
    evaluate.add_argument("--receipt-sha256", required=True)
    evaluate.add_argument("--output", type=Path, required=True)
    evaluate.add_argument("--backend", choices=("native", "docling", "paddle"), default="native")
    evaluate.add_argument("--tesseract-psm", type=int, choices=(3, 11), default=3)
    evaluate.add_argument(
        "--report-only",
        action="store_true",
        help="Retain an observational comparison; never grants acceptance",
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "fixture":
            print(json.dumps(fixture(args.output_dir.resolve())))
            return 0
        if args.command == "evaluate-synthetic":
            result = evaluate_synthetic(
                args.manifest.absolute(),
                args.manifest_sha256,
                args.receipt.absolute(),
                args.receipt_sha256,
                args.output.absolute(),
                args.backend,
                args.tesseract_psm,
            )
            print(
                json.dumps(
                    {
                        "status": result["status"],
                        "accepted": result["accepted"],
                        "failed_checks": result["failed_checks"],
                    }
                )
            )
            return 0 if result["accepted"] or args.report_only else 1
        result = qualify(
            args.manifest.absolute(),
            args.manifest_sha256,
            args.output_dir.resolve(),
            args.backend,
            args.runtime_python,
            args.cache_dir,
            args.tesseract_psm,
        )
        print(
            json.dumps(
                {
                    "status": result["status"],
                    "failed_sources": result["failed_sources"],
                    "abstained_pages": result["abstained_pages"],
                }
            )
        )
        return 1 if result["failed_sources"] else 0
    except (OSError, ValueError, ExecutionError) as exc:
        print(f"Document intake failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
