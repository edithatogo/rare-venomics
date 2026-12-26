#!/usr/bin/env python3
"""Plan, build, and verify the CPIC diplotype-phenotype Silver reference tables."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal, Protocol, cast
from xml.parsers import expat

ROOT = Path(__file__).resolve().parents[1]
HUB_REPOSITORY = "edithatogo/rare-omics-atlas"
HUB_REVISION = "e1ed5656abb5892102b2dc56f1bd9d7a497017cb"
DATASET_ID = "cpic_diplotypes"
SCHEMA_NAME = "pgx_diplotype_reference_v1"
GENE_DRUG_PAIRS_STATUS = "held_no_gene_drug_table"
HGNC_REGISTRY = "research/registries/hgnc-gene-references.json"
MANIFEST_PATHS = (
    "research/releases/2026-12-08-cpic-diplotypes/manifest.json",
    "research/releases/2026-12-19-cpic-diplotypes/manifest.json",
    "research/releases/2026-12-25-cpic-storage/manifest.json",
)
TABLES = ("features.parquet", "sample_metadata.parquet", "feature_entity_map.parquet")
EXPECTED_OBJECT_NAMES = frozenset(
    (*TABLES, "NOTICE.md", "normalization.json", "manifest.json", "provenance.json")
)
HEADER_TAIL = (
    "Activity Score",
    "Coded Diplotype/Phenotype Summary",
    "EHR Priority Notation",
)
DATA_COLUMNS = ("A", "B", "C", "D")
EXPECTED_ROWS = 214764
EXPECTED_GENES = 16
EXPECTED_SOURCES = 32
MAX_WORKBOOK_BYTES = 4 * 1024 * 1024
MAX_ZIP_ENTRIES = 64
MAX_MEMBER_BYTES = 24 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 32 * 1024 * 1024
MAX_TOTAL_RELEASE_BYTES = 64 * 1024 * 1024
READ_CHUNK = 64 * 1024
NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CELL_REF_RE = re.compile(r"^([A-Z]+)([1-9][0-9]*)$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
HEX40_RE = re.compile(r"^[0-9a-f]{40}$")
FORBIDDEN_XML_TOKENS = ("<!doctype", "<!entity", "<!element", "<!attlist")

VERIFY_QUERY = """
SELECT
    s.edition,
    s.gene_symbol,
    s.source_sha256,
    s.row_count,
    COUNT(*) AS joined_row_count,
    COUNT(f.activity_score_literal) AS non_null_activity,
    COUNT(f.phenotype_summary) AS non_null_phenotype,
    COUNT(f.ehr_priority_notation) AS non_null_ehr,
    m.mapping_status,
    CAST(
        bit_xor(
            hash(
                f.dataset_id,
                f.edition,
                f.gene_symbol,
                f.diplotype,
                f.activity_score_literal,
                f.phenotype_summary,
                f.ehr_priority_notation,
                f.source_sha256,
                f.source_row_index,
                m.entity_id,
                m.mapping_status
            )
        ) AS VARCHAR
    ) AS row_checksum
FROM features f
JOIN sample_metadata s USING (dataset_id, edition, gene_symbol, source_sha256)
JOIN feature_entity_map m USING (dataset_id, gene_symbol)
GROUP BY
    s.edition,
    s.gene_symbol,
    s.source_sha256,
    s.row_count,
    m.mapping_status
ORDER BY s.edition, s.gene_symbol, s.source_sha256
""".strip()

Row = dict[str, Any]
WorkbookRow = tuple[int, str, str | None, str | None, str | None]


class _HubDownloadClient(Protocol):
    def hf_hub_download(
        self,
        repo_id: str,
        filename: str,
        *,
        repo_type: Literal["dataset"],
        revision: str,
        local_dir: str,
        token: Literal[False],
    ) -> str: ...


class _PayloadLike(Protocol):
    path_in_repo: str
    size_bytes: int
    sha256: str


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(READ_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_regular_bytes(path: Path, max_bytes: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected regular file: {path.name}")
    size = path.stat().st_size
    if size <= 0 or size > max_bytes:
        raise ValueError(f"File size out of bounds: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(max_bytes + 1)
    if len(data) != size:
        raise ValueError(f"File size changed while reading: {path.name}")
    return data


def _load_json_object(path: Path) -> Row:
    def _unique(pairs: list[tuple[str, Any]]) -> Row:
        out: Row = {}
        for key, value in pairs:
            if key in out:
                raise ValueError(f"Duplicate JSON key: {key}")
            out[key] = value
        return out

    raw = _read_regular_bytes(path, 2 * 1024 * 1024)
    parsed: object = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object: {path.name}")
    return cast(Row, parsed)


def load_hgnc_map(root: Path = ROOT) -> dict[str, str]:
    """Load the pinned approved-symbol -> HGNC ID mapping."""
    data = _load_json_object(root / HGNC_REGISTRY)
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported HGNC registry schema_version")
    records = data.get("records")
    if not isinstance(records, list):
        raise ValueError("Invalid HGNC registry records")
    mapping: dict[str, str] = {}
    for entry_raw in cast(list[object], records):
        if not isinstance(entry_raw, dict):
            raise ValueError("Invalid HGNC record")
        entry = cast(Row, entry_raw)
        if entry.get("status") != "Approved" or entry.get("in_withdrawn_source") is True:
            continue
        symbol = entry.get("symbol")
        hgnc_id = entry.get("hgnc_id")
        if (
            not isinstance(symbol, str)
            or not symbol
            or not isinstance(hgnc_id, str)
            or not hgnc_id.startswith("HGNC:")
        ):
            raise ValueError("Invalid HGNC symbol or identifier")
        if symbol in mapping:
            raise ValueError(f"Duplicate HGNC symbol: {symbol}")
        mapping[symbol] = hgnc_id
    return mapping


def load_inputs(root: Path = ROOT) -> list[Row]:
    """Read and validate the 3 Bronze manifests and return canonical workbook specs."""
    hgnc_map = load_hgnc_map(root)
    specs: list[Row] = []
    seen_keys: set[tuple[str, str]] = set()
    seen_paths: set[str] = set()
    for rel_path in MANIFEST_PATHS:
        manifest_path = root / rel_path
        manifest_bytes = _read_regular_bytes(manifest_path, 2 * 1024 * 1024)
        manifest_sha = _sha256_bytes(manifest_bytes)
        manifest = _load_json_object(manifest_path)
        if manifest.get("schema_version") != 1:
            raise ValueError(f"Unsupported manifest schema_version: {rel_path}")
        if manifest.get("repo_id") != HUB_REPOSITORY:
            raise ValueError(f"Unexpected manifest repo_id: {rel_path}")
        if manifest.get("upstream_license") != "CC0-1.0":
            raise ValueError(f"Unexpected upstream_license: {rel_path}")
        release_id = manifest.get("release_id")
        guideline_url = manifest.get("upstream_reference_url")
        objects = manifest.get("objects")
        if (
            not isinstance(release_id, str)
            or not release_id
            or not isinstance(guideline_url, str)
            or not guideline_url.startswith("https://")
            or not isinstance(objects, list)
        ):
            raise ValueError(f"Invalid manifest metadata: {rel_path}")
        for obj_raw in cast(list[object], objects):
            if not isinstance(obj_raw, dict):
                raise ValueError(f"Invalid manifest object: {rel_path}")
            obj = cast(Row, obj_raw)
            if obj.get("kind") != "external_source":
                continue
            edition = obj.get("source_report_date")
            gene = obj.get("source_gene")
            path_in_repo = obj.get("path_in_repo")
            size_bytes = obj.get("size_bytes")
            sha256 = obj.get("sha256")
            source_url = obj.get("source_url")
            record_id = obj.get("source_record_id")
            if (
                not isinstance(edition, str)
                or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", edition)
                or not isinstance(gene, str)
                or not re.fullmatch(r"[A-Z0-9-]+", gene)
                or not isinstance(path_in_repo, str)
                or not path_in_repo.startswith("bronze/reference/cpic/diplotypes/")
                or not path_in_repo.endswith(".xlsx")
                or type(size_bytes) is not int
                or not 0 < size_bytes <= MAX_WORKBOOK_BYTES
                or not isinstance(sha256, str)
                or not HEX64_RE.fullmatch(sha256)
                or not isinstance(source_url, str)
                or not source_url.startswith("https://files.cpicpgx.org/data/report/")
                or type(record_id) is not int
            ):
                raise ValueError(f"Invalid CPIC workbook descriptor in {rel_path}")
            key = (edition, gene)
            if key in seen_keys or path_in_repo in seen_paths:
                raise ValueError(f"Duplicate CPIC workbook entry: {key}")
            seen_keys.add(key)
            seen_paths.add(path_in_repo)
            entity_id = hgnc_map.get(gene)
            specs.append(
                {
                    "dataset_id": DATASET_ID,
                    "edition": edition,
                    "gene_symbol": gene,
                    "path_in_repo": path_in_repo,
                    "size_bytes": size_bytes,
                    "sha256": sha256,
                    "upstream_license": "CC0-1.0",
                    "guideline_url": guideline_url,
                    "source_record_id": record_id,
                    "source_url": source_url,
                    "release_id": release_id,
                    "manifest_path": rel_path,
                    "manifest_sha256": manifest_sha,
                    "hgnc_entity_id": entity_id,
                    "mapping_status": (
                        "mapped_hgnc" if entity_id is not None else "held_unpinned_hgnc_gene"
                    ),
                }
            )
    specs.sort(key=lambda s: (str(s["edition"]), str(s["gene_symbol"])))
    if not specs:
        raise ValueError("No CPIC workbook inputs found")
    return specs


def source_digest(specs: Sequence[Row]) -> str:
    """Compute canonical SHA-256 over the ordered workbook descriptors."""
    canonical = [
        {
            "edition": s["edition"],
            "gene_symbol": s["gene_symbol"],
            "path_in_repo": s["path_in_repo"],
            "sha256": s["sha256"],
            "size_bytes": s["size_bytes"],
        }
        for s in sorted(specs, key=lambda item: (str(item["edition"]), str(item["gene_symbol"])))
    ]
    return _sha256_bytes(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode())


def _safe_zip_read(zf: zipfile.ZipFile) -> dict[str, bytes]:
    infos = zf.infolist()
    if not infos or len(infos) > MAX_ZIP_ENTRIES:
        raise ValueError("XLSX zip entry count out of bounds")
    seen: set[str] = set()
    declared_total = 0
    for info in infos:
        name = info.filename
        if (
            not name
            or name in seen
            or name.startswith("/")
            or "\\" in name
            or ".." in name.split("/")
        ):
            raise ValueError("Unsafe XLSX zip member path")
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError("Symlink entry rejected in XLSX zip")
        if info.flag_bits & 0x1:
            raise ValueError("Encrypted entry rejected in XLSX zip")
        if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ValueError("Unsupported compression type in XLSX zip")
        if info.file_size < 0 or info.file_size > MAX_MEMBER_BYTES:
            raise ValueError("Declared XLSX member exceeds bound")
        declared_total += info.file_size
        if declared_total > MAX_UNCOMPRESSED_BYTES:
            raise ValueError("Declared XLSX uncompressed size exceeds bound")
        seen.add(name)
    members: dict[str, bytes] = {}
    actual_total = 0
    for info in infos:
        if info.is_dir():
            continue
        buf = bytearray()
        with zf.open(info, "r") as stream:
            while True:
                chunk = stream.read(READ_CHUNK)
                if not chunk:
                    break
                buf.extend(chunk)
                if len(buf) > MAX_MEMBER_BYTES:
                    raise ValueError("Actual XLSX member exceeds bound")
                actual_total += len(chunk)
                if actual_total > MAX_UNCOMPRESSED_BYTES:
                    raise ValueError("Actual XLSX uncompressed size exceeds bound")
        members[info.filename] = bytes(buf)
    return members


def _reject_xml_construct(*_args: object, **_kwargs: object) -> Any:
    raise ValueError("DTD or entity declaration rejected in XLSX XML")


def _expand_expat_name(name: str) -> str:
    if " " in name:
        uri, local = name.rsplit(" ", 1)
        return f"{{{uri}}}{local}"
    return name


def _parse_xml_expat(text: str) -> ET.Element:
    parser = expat.ParserCreate("UTF-8", " ")
    parser.buffer_text = True
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.StartDoctypeDeclHandler = _reject_xml_construct
    parser.EntityDeclHandler = _reject_xml_construct
    parser.UnparsedEntityDeclHandler = _reject_xml_construct
    parser.NotationDeclHandler = _reject_xml_construct
    parser.ExternalEntityRefHandler = _reject_xml_construct
    parser.ElementDeclHandler = _reject_xml_construct
    parser.AttlistDeclHandler = _reject_xml_construct

    stack: list[ET.Element] = []
    root: ET.Element | None = None
    data_chunks: list[str] = []
    tail_target: ET.Element | None = None

    def _flush() -> None:
        if not data_chunks:
            return
        chunk = "".join(data_chunks)
        data_chunks.clear()
        if not stack:
            return
        if tail_target is not None:
            tail_target.tail = chunk
        else:
            stack[-1].text = chunk

    def _start_element(name: str, attrs: dict[str, str]) -> None:
        nonlocal root, tail_target
        _flush()
        expanded = _expand_expat_name(name)
        attrib = {_expand_expat_name(k): v for k, v in attrs.items()} if attrs else {}
        if stack:
            elem = ET.SubElement(stack[-1], expanded, attrib)
        else:
            elem = ET.Element(expanded, attrib)
            root = elem
        stack.append(elem)
        tail_target = None

    def _end_element(_name: str) -> None:
        nonlocal tail_target
        _flush()
        tail_target = stack.pop()

    def _char_data(data: str) -> None:
        if stack:
            data_chunks.append(data)

    parser.StartElementHandler = _start_element
    parser.EndElementHandler = _end_element
    parser.CharacterDataHandler = _char_data
    try:
        parser.Parse(text, True)
    except expat.ExpatError as exc:
        raise ValueError(f"Malformed XML in XLSX: {exc}") from exc
    if root is None:
        raise ValueError("Empty XML document in XLSX")
    return root


def _parse_xml_safe(raw: bytes) -> ET.Element:
    if len(raw) > MAX_MEMBER_BYTES:
        raise ValueError("XML payload exceeds bound")
    if b"\x00" in raw:
        raise ValueError("Null byte or non-UTF-8 encoding rejected in XLSX XML")
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Invalid UTF-8 in XLSX XML") from exc
    lowered = text.lower()
    for token in FORBIDDEN_XML_TOKENS:
        if token in lowered:
            raise ValueError("DTD or entity declaration rejected in XLSX XML")
    return _parse_xml_expat(text)


def _resolve_sheet1_path(members: dict[str, bytes]) -> str:
    if "xl/workbook.xml" not in members:
        raise ValueError("Missing xl/workbook.xml")
    wb = _parse_xml_safe(members["xl/workbook.xml"])
    sheets = wb.findall(f".//{{{NS_MAIN}}}sheet")
    if not sheets:
        raise ValueError("Workbook contains no sheets")
    first = sheets[0]
    if first.attrib.get("name") != "Diplotypes":
        raise ValueError("First sheet is not named 'Diplotypes'")
    rid = first.attrib.get(f"{{{NS_REL}}}id")
    if not rid:
        raise ValueError("First sheet missing relationship id")
    rels_path = "xl/_rels/workbook.xml.rels"
    if rels_path not in members:
        raise ValueError("Missing workbook relationships")
    rels = _parse_xml_safe(members[rels_path])
    target: str | None = None
    for rel in rels.findall(f"{{{NS_PKG_REL}}}Relationship"):
        if rel.attrib.get("Id") == rid:
            target = rel.attrib.get("Target")
            break
    if not target:
        raise ValueError("Sheet1 relationship target not found")
    normalized = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
    parts: list[str] = []
    for part in normalized.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError("Traversal in worksheet relationship target")
        parts.append(part)
    resolved = "/".join(parts)
    if not resolved.startswith("xl/worksheets/") or resolved not in members:
        raise ValueError("Resolved worksheet path invalid or missing")
    return resolved


def _load_shared_strings(members: dict[str, bytes]) -> list[str]:
    if "xl/sharedStrings.xml" not in members:
        return []
    root = _parse_xml_safe(members["xl/sharedStrings.xml"])
    strings: list[str] = []
    for si in root.findall(f"{{{NS_MAIN}}}si"):
        parts = [tx.text or "" for tx in si.iter(f"{{{NS_MAIN}}}t")]
        strings.append("".join(parts))
    return strings


def _extract_cell_text(cell: ET.Element, shared_strings: list[str]) -> str | None:
    if cell.find(f"{{{NS_MAIN}}}f") is not None:
        raise ValueError("Formula cell rejected in CPIC workbook")
    cell_type = cell.attrib.get("t")
    if cell_type == "e":
        raise ValueError("Error cell rejected in CPIC workbook")
    if cell_type == "s":
        v_el = cell.find(f"{{{NS_MAIN}}}v")
        if v_el is None or v_el.text is None:
            return None
        raw_idx = v_el.text
        if not raw_idx.isascii() or not raw_idx.isdigit():
            raise ValueError("Invalid shared string index")
        idx = int(raw_idx)
        if idx >= len(shared_strings):
            raise ValueError("Shared string index out of bounds")
        return shared_strings[idx]
    if cell_type == "inlineStr":
        is_el = cell.find(f"{{{NS_MAIN}}}is")
        if is_el is None:
            return None
        return "".join(tx.text or "" for tx in is_el.iter(f"{{{NS_MAIN}}}t"))
    if cell_type in (None, "str", "b"):
        v_el = cell.find(f"{{{NS_MAIN}}}v")
        return v_el.text if v_el is not None else None
    raise ValueError(f"Unsupported XLSX cell type: {cell_type}")


def parse_workbook(data: bytes, expected_gene: str) -> list[WorkbookRow]:
    """Safely parse the Diplotypes sheet of a verified CPIC workbook."""
    if not data or len(data) > MAX_WORKBOOK_BYTES:
        raise ValueError("Workbook byte length out of bounds")
    with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
        members = _safe_zip_read(zf)
    sheet_path = _resolve_sheet1_path(members)
    shared = _load_shared_strings(members)
    ws = _parse_xml_safe(members[sheet_path])
    sheet_data = ws.find(f"{{{NS_MAIN}}}sheetData")
    if sheet_data is None:
        raise ValueError("Missing sheetData in Diplotypes worksheet")

    parsed_rows: list[tuple[int, dict[str, str]]] = []
    prev_row_num = 0
    for row_el in sheet_data.findall(f"{{{NS_MAIN}}}row"):
        row_attr = row_el.attrib.get("r")
        if row_attr is not None:
            if not row_attr.isascii() or not row_attr.isdigit():
                raise ValueError("Invalid row index attribute")
            row_num = int(row_attr)
            if row_num <= prev_row_num:
                raise ValueError("Non-increasing row index in worksheet")
        else:
            row_num = prev_row_num + 1
        prev_row_num = row_num

        row_map: dict[str, str] = {}
        seen_cols: set[str] = set()
        for cell in row_el.findall(f"{{{NS_MAIN}}}c"):
            ref = cell.attrib.get("r", "")
            match = CELL_REF_RE.fullmatch(ref)
            if match is None:
                raise ValueError(f"Invalid cell reference: {ref!r}")
            col, ref_row_str = match.group(1), match.group(2)
            if int(ref_row_str) != row_num:
                raise ValueError(f"Cell reference row mismatch: {ref!r} vs row {row_num}")
            if col in seen_cols:
                raise ValueError(f"Duplicate cell reference column: {ref!r}")
            seen_cols.add(col)
            value = _extract_cell_text(cell, shared)
            if value is None or value == "":
                continue
            if col not in DATA_COLUMNS:
                raise ValueError(f"Unexpected non-empty column {col} at row {row_num}")
            row_map[col] = value
        parsed_rows.append((row_num, row_map))

    while parsed_rows and not parsed_rows[-1][1]:
        parsed_rows.pop()
    if len(parsed_rows) < 2:
        raise ValueError("Workbook lacks header or data rows")

    _, header_map = parsed_rows[0]
    expected_header = (f"{expected_gene} Diplotype", *HEADER_TAIL)
    actual_header = tuple(header_map.get(col, "") for col in DATA_COLUMNS)
    if actual_header != expected_header:
        raise ValueError(f"Unexpected header for {expected_gene}: {actual_header!r}")

    output: list[WorkbookRow] = []
    seen_diplotypes: set[str] = set()
    for row_num, row_map in parsed_rows[1:]:
        if not row_map:
            raise ValueError(f"Internal blank row at row {row_num}")
        diplotype = row_map.get("A")
        if diplotype is None or not diplotype.strip():
            raise ValueError(f"Missing or blank diplotype at row {row_num}")
        if diplotype in seen_diplotypes:
            raise ValueError(f"Duplicate diplotype in {expected_gene}: {diplotype!r}")
        seen_diplotypes.add(diplotype)
        output.append(
            (
                row_num,
                diplotype,
                row_map.get("B"),
                row_map.get("C"),
                row_map.get("D"),
            )
        )
    return output


def _features_schema(pa_mod: Any) -> Any:
    return pa_mod.schema(
        [
            pa_mod.field("dataset_id", pa_mod.string(), nullable=False),
            pa_mod.field("edition", pa_mod.string(), nullable=False),
            pa_mod.field("gene_symbol", pa_mod.string(), nullable=False),
            pa_mod.field("diplotype", pa_mod.string(), nullable=False),
            pa_mod.field("activity_score_literal", pa_mod.string(), nullable=True),
            pa_mod.field("phenotype_summary", pa_mod.string(), nullable=True),
            pa_mod.field("ehr_priority_notation", pa_mod.string(), nullable=True),
            pa_mod.field("source_sha256", pa_mod.string(), nullable=False),
            pa_mod.field("source_row_index", pa_mod.int64(), nullable=False),
        ]
    )


def _sample_metadata_schema(pa_mod: Any) -> Any:
    return pa_mod.schema(
        [
            pa_mod.field("dataset_id", pa_mod.string(), nullable=False),
            pa_mod.field("edition", pa_mod.string(), nullable=False),
            pa_mod.field("gene_symbol", pa_mod.string(), nullable=False),
            pa_mod.field("source_path", pa_mod.string(), nullable=False),
            pa_mod.field("source_sha256", pa_mod.string(), nullable=False),
            pa_mod.field("size_bytes", pa_mod.int64(), nullable=False),
            pa_mod.field("row_count", pa_mod.int64(), nullable=False),
            pa_mod.field("upstream_license", pa_mod.string(), nullable=False),
            pa_mod.field("guideline_url", pa_mod.string(), nullable=False),
        ]
    )


def _entity_map_schema(pa_mod: Any) -> Any:
    return pa_mod.schema(
        [
            pa_mod.field("dataset_id", pa_mod.string(), nullable=False),
            pa_mod.field("gene_symbol", pa_mod.string(), nullable=False),
            pa_mod.field("entity_id", pa_mod.string(), nullable=True),
            pa_mod.field("mapping_status", pa_mod.string(), nullable=False),
            pa_mod.field("source_edition_count", pa_mod.int64(), nullable=False),
        ]
    )


def check_metadata(path: Path) -> None:
    """Allow only the standard Arrow schema marker in Parquet file metadata."""
    import pyarrow.parquet as pq  # type: ignore[import-untyped]

    pq_mod = cast(Any, pq)

    def _clean(field: Any) -> bool:
        return not field.metadata and all(
            _clean(field.type.field(i)) for i in range(field.type.num_fields)
        )

    with pq_mod.ParquetFile(path) as dataset:
        raw_meta: object = dataset.metadata.metadata
        file_meta = cast(dict[bytes, bytes], raw_meta) if isinstance(raw_meta, dict) else {}
        schema = dataset.schema_arrow
        if (
            set(file_meta) != {b"ARROW:schema"}
            or schema.metadata
            or not all(_clean(f) for f in schema)
        ):
            raise ValueError(f"Unexpected custom Parquet/Arrow metadata in {path.name}")


def verify_tables(
    table_dir: Path,
    specs: Sequence[Row],
    *,
    expected_rows: int | None = EXPECTED_ROWS,
    expected_genes: int | None = EXPECTED_GENES,
    expected_sources: int | None = EXPECTED_SOURCES,
) -> Row:
    """Verify Parquet schemas, zero custom metadata, and DuckDB full join integrity."""
    import duckdb  # type: ignore[import-untyped]
    import pyarrow as pa  # type: ignore[import-untyped]
    import pyarrow.parquet as pq  # type: ignore[import-untyped]

    pa_mod = cast(Any, pa)
    pq_mod = cast(Any, pq)
    ddb_mod = cast(Any, duckdb)

    expected_schemas = {
        "features.parquet": _features_schema(pa_mod),
        "sample_metadata.parquet": _sample_metadata_schema(pa_mod),
        "feature_entity_map.parquet": _entity_map_schema(pa_mod),
    }
    for name, expected_schema in expected_schemas.items():
        path = table_dir / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing Parquet table: {name}")
        check_metadata(path)
        with pq_mod.ParquetFile(path) as pf:
            if pf.schema_arrow != expected_schema:
                raise ValueError(f"Parquet schema mismatch for {name}")

    with ddb_mod.connect(config={"threads": 2, "memory_limit": "2GB"}) as db:
        for name in TABLES:
            db.read_parquet(str(table_dir / name)).create_view(Path(name).stem)
        feat_count = int(db.execute("SELECT COUNT(*) FROM features").fetchone()[0])
        meta_count = int(db.execute("SELECT COUNT(*) FROM sample_metadata").fetchone()[0])
        map_count = int(db.execute("SELECT COUNT(*) FROM feature_entity_map").fetchone()[0])
        rows = db.execute(VERIFY_QUERY).fetchall()

    if len(rows) != len(specs) or meta_count != len(specs):
        raise ValueError("Source count mismatch in DuckDB join")
    editions = {str(r[0]) for r in rows}
    genes = {str(r[1]) for r in rows}
    if map_count != len(genes):
        raise ValueError("Gene entity map count mismatch in DuckDB join")
    expected_by_key = {(str(s["edition"]), str(s["gene_symbol"])): str(s["sha256"]) for s in specs}
    total_joined = 0
    for row in rows:
        edition, gene, sha256, row_count, joined_row_count = (
            str(row[0]),
            str(row[1]),
            str(row[2]),
            int(row[3]),
            int(row[4]),
        )
        if expected_by_key.get((edition, gene)) != sha256:
            raise ValueError(f"Source digest mismatch in join for {(edition, gene)}")
        if row_count <= 0 or joined_row_count != row_count:
            raise ValueError(f"Row count mismatch in join for {(edition, gene)}")
        total_joined += joined_row_count
    if total_joined != feat_count:
        raise ValueError("Joined row count differs from features table row count")
    if expected_rows is not None and total_joined != expected_rows:
        raise ValueError(f"Unexpected total row count: {total_joined} != {expected_rows}")
    if expected_genes is not None and len(genes) != expected_genes:
        raise ValueError(f"Unexpected distinct gene count: {len(genes)} != {expected_genes}")
    if expected_sources is not None and len(rows) != expected_sources:
        raise ValueError(f"Unexpected distinct source count: {len(rows)} != {expected_sources}")

    result_sha256 = _sha256_bytes(json.dumps(rows, separators=(",", ":")).encode())
    return {
        "joined_rows": total_joined,
        "distinct_genes": len(genes),
        "distinct_sources": len(rows),
        "distinct_editions": len(editions),
        "result_sha256": result_sha256,
    }


def _default_hub_fetch(path_in_repo: str, revision: str, dest_dir: Path) -> Path:
    import huggingface_hub

    client = cast(_HubDownloadClient, huggingface_hub)
    downloaded = client.hf_hub_download(
        HUB_REPOSITORY,
        path_in_repo,
        repo_type="dataset",
        revision=revision,
        local_dir=str(dest_dir),
        token=False,
    )
    return Path(downloaded)


def _verify_downloaded_file(path: Path, expected_size: int, expected_sha256: str) -> bytes:
    data = _read_regular_bytes(path, expected_size)
    if len(data) != expected_size:
        raise ValueError(f"Size mismatch for {path.name}: {len(data)} != {expected_size}")
    actual_sha = _sha256_bytes(data)
    if actual_sha != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {path.name}: {actual_sha} != {expected_sha256}")
    return data


def generate(
    work: Path,
    root: Path = ROOT,
    *,
    fetcher: Callable[[Row, Path], Path] | None = None,
    expected_rows: int | None = EXPECTED_ROWS,
    expected_genes: int | None = EXPECTED_GENES,
    expected_sources: int | None = EXPECTED_SOURCES,
) -> Row:
    """Download, verify, parse, write zstd Parquet tables, and verify with DuckDB."""
    import pyarrow as pa  # type: ignore[import-untyped]
    import pyarrow.parquet as pq  # type: ignore[import-untyped]

    pa_mod = cast(Any, pa)
    pq_mod = cast(Any, pq)

    if work.exists() or work.is_symlink():
        raise ValueError("Output work directory already exists or is a symlink")
    specs = load_inputs(root)

    features_rows: list[Row] = []
    meta_rows: list[Row] = []
    gene_editions: dict[str, set[str]] = defaultdict(set)
    gene_info: dict[str, tuple[str | None, str]] = {}
    null_counts = {
        "activity_score_literal": 0,
        "phenotype_summary": 0,
        "ehr_priority_notation": 0,
    }
    per_source: list[Row] = []

    with tempfile.TemporaryDirectory() as tmp_str:
        tmp_dir = Path(tmp_str)
        for spec in specs:
            if fetcher is not None:
                local_path = fetcher(spec, tmp_dir)
            else:
                local_path = _default_hub_fetch(str(spec["path_in_repo"]), HUB_REVISION, tmp_dir)
            raw = _verify_downloaded_file(local_path, int(spec["size_bytes"]), str(spec["sha256"]))
            edition = str(spec["edition"])
            gene = str(spec["gene_symbol"])
            sha = str(spec["sha256"])
            parsed = parse_workbook(raw, gene)
            for row_num, diplotype, activity, phenotype, ehr in parsed:
                if activity is None:
                    null_counts["activity_score_literal"] += 1
                if phenotype is None:
                    null_counts["phenotype_summary"] += 1
                if ehr is None:
                    null_counts["ehr_priority_notation"] += 1
                features_rows.append(
                    {
                        "dataset_id": DATASET_ID,
                        "edition": edition,
                        "gene_symbol": gene,
                        "diplotype": diplotype,
                        "activity_score_literal": activity,
                        "phenotype_summary": phenotype,
                        "ehr_priority_notation": ehr,
                        "source_sha256": sha,
                        "source_row_index": row_num,
                    }
                )
            meta_rows.append(
                {
                    "dataset_id": DATASET_ID,
                    "edition": edition,
                    "gene_symbol": gene,
                    "source_path": str(spec["path_in_repo"]),
                    "source_sha256": sha,
                    "size_bytes": int(spec["size_bytes"]),
                    "row_count": len(parsed),
                    "upstream_license": str(spec["upstream_license"]),
                    "guideline_url": str(spec["guideline_url"]),
                }
            )
            gene_editions[gene].add(edition)
            entity_id = cast(str | None, spec["hgnc_entity_id"])
            gene_info[gene] = (entity_id, str(spec["mapping_status"]))
            per_source.append(
                {
                    "edition": edition,
                    "gene_symbol": gene,
                    "row_count": len(parsed),
                    "size_bytes": int(spec["size_bytes"]),
                    "sha256": sha,
                }
            )

    features_rows.sort(
        key=lambda r: (str(r["edition"]), str(r["gene_symbol"]), int(r["source_row_index"]))
    )
    meta_rows.sort(key=lambda r: (str(r["edition"]), str(r["gene_symbol"])))
    map_rows = [
        {
            "dataset_id": DATASET_ID,
            "gene_symbol": gene,
            "entity_id": gene_info[gene][0],
            "mapping_status": gene_info[gene][1],
            "source_edition_count": len(gene_editions[gene]),
        }
        for gene in sorted(gene_editions)
    ]

    work.mkdir(parents=True, exist_ok=False)
    table_specs = (
        ("features.parquet", features_rows, _features_schema(pa_mod)),
        ("sample_metadata.parquet", meta_rows, _sample_metadata_schema(pa_mod)),
        ("feature_entity_map.parquet", map_rows, _entity_map_schema(pa_mod)),
    )
    for name, rows_data, schema in table_specs:
        table = pa_mod.Table.from_pylist(rows_data, schema=schema)
        pq_mod.write_table(table, work / name, compression="zstd")

    query = verify_tables(
        work,
        specs,
        expected_rows=expected_rows,
        expected_genes=expected_genes,
        expected_sources=expected_sources,
    )
    files = {
        name: {"size_bytes": (work / name).stat().st_size, "sha256": _sha256_file(work / name)}
        for name in TABLES
    }
    stats = {
        "rows": len(features_rows),
        "sources": len(meta_rows),
        "genes": len(map_rows),
        "editions": query["distinct_editions"],
        "null_counts": null_counts,
        "mapped_hgnc_genes": sum(1 for r in map_rows if r["mapping_status"] == "mapped_hgnc"),
        "held_unpinned_hgnc_genes": sum(
            1 for r in map_rows if r["mapping_status"] == "held_unpinned_hgnc_gene"
        ),
        "scientific_admission": False,
        "participant_measurements": False,
    }
    return {
        "query": query,
        "stats": stats,
        "files": files,
        "source_manifest_set_sha256": source_digest(specs),
        "per_source": per_source,
    }


def receive_public(
    payloads: Sequence[_PayloadLike],
    revision: str,
    work: Path,
    root: Path = ROOT,
    *,
    fetcher: Callable[[_PayloadLike, str, Path], Path] | None = None,
    expected_rows: int | None = EXPECTED_ROWS,
    expected_genes: int | None = EXPECTED_GENES,
    expected_sources: int | None = EXPECTED_SOURCES,
) -> Row:
    """Download all 7 published objects at an immutable Hub commit and verify with DuckDB."""
    if not HEX40_RE.fullmatch(revision):
        raise ValueError("Invalid immutable Hub revision")
    if len(payloads) != len(EXPECTED_OBJECT_NAMES):
        raise ValueError("Expected exact 7-object CPIC Silver release")
    total_size = sum(p.size_bytes for p in payloads)
    if total_size <= 0 or total_size > MAX_TOTAL_RELEASE_BYTES:
        raise ValueError("Release payload size out of bounds")
    validated: list[tuple[_PayloadLike, str]] = []
    seen_names: set[str] = set()
    for payload in payloads:
        path_in_repo = payload.path_in_repo
        if (
            not path_in_repo
            or path_in_repo.startswith("/")
            or "\\" in path_in_repo
            or "\x00" in path_in_repo
            or any(part in ("", ".", "..") for part in path_in_repo.split("/"))
        ):
            raise ValueError("Unsafe remote object path")
        name = path_in_repo.split("/")[-1]
        if name in seen_names or name not in EXPECTED_OBJECT_NAMES:
            raise ValueError(f"Unexpected or duplicate remote object: {name}")
        if payload.size_bytes <= 0 or not HEX64_RE.fullmatch(payload.sha256):
            raise ValueError(f"Invalid payload descriptor: {name}")
        seen_names.add(name)
        validated.append((payload, name))
    if frozenset(seen_names) != EXPECTED_OBJECT_NAMES:
        raise ValueError("Incomplete remote object set")
    specs = load_inputs(root)
    parent = work.parent if work.parent.exists() else None
    with tempfile.TemporaryDirectory(dir=parent) as tmp_str:
        tmp_dir = Path(tmp_str)
        parquet_dir = tmp_dir / "tables"
        parquet_dir.mkdir()
        for payload, name in validated:
            if fetcher is not None:
                local_path = fetcher(payload, revision, tmp_dir)
            else:
                local_path = _default_hub_fetch(payload.path_in_repo, revision, tmp_dir)
            data = _verify_downloaded_file(local_path, payload.size_bytes, payload.sha256)
            if name in TABLES:
                with (parquet_dir / name).open("xb") as out_stream:
                    out_stream.write(data)
        return verify_tables(
            parquet_dir,
            specs,
            expected_rows=expected_rows,
            expected_genes=expected_genes,
            expected_sources=expected_sources,
        )


def build_plan(root: Path = ROOT) -> Row:
    """Build deterministic offline plan JSON without any network access."""
    specs = load_inputs(root)
    hgnc_map = load_hgnc_map(root)
    hgnc_sha = _sha256_bytes(_read_regular_bytes(root / HGNC_REGISTRY, 2 * 1024 * 1024))
    manifests = [
        {
            "path": rel,
            "sha256": _sha256_bytes(_read_regular_bytes(root / rel, 2 * 1024 * 1024)),
        }
        for rel in MANIFEST_PATHS
    ]
    editions = sorted({str(s["edition"]) for s in specs})
    genes = sorted({str(s["gene_symbol"]) for s in specs})
    return {
        "schema_version": 1,
        "schema": SCHEMA_NAME,
        "dataset_id": DATASET_ID,
        "hub_repository": HUB_REPOSITORY,
        "hub_revision": HUB_REVISION,
        "gene_drug_pairs_status": GENE_DRUG_PAIRS_STATUS,
        "scientific_admission": False,
        "participant_measurements": False,
        "manifests": manifests,
        "hgnc_registry": {
            "path": HGNC_REGISTRY,
            "sha256": hgnc_sha,
            "pinned_gene_count": len(hgnc_map),
        },
        "source_manifest_set_sha256": source_digest(specs),
        "source_count": len(specs),
        "gene_count": len(genes),
        "editions": editions,
        "inputs": specs,
    }


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    plan_cmd = sub.add_parser("plan", help="Emit deterministic offline plan JSON")
    plan_cmd.add_argument("--out", type=Path, required=True)
    args = cli.parse_args(argv)
    if args.command == "plan":
        out: Path = args.out
        if out.exists() or out.is_symlink():
            raise SystemExit("Refusing to overwrite existing output or symlink")
        payload = (json.dumps(build_plan(ROOT), indent=2, sort_keys=True) + "\n").encode("utf-8")
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as stream:
            stream.write(payload)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
