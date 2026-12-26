#!/usr/bin/env python3
"""Project pinned Bothrops atrox pntd.0008299 workbooks into reviewed Silver Parquet tables."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from http.client import IncompleteRead
from pathlib import Path
from typing import Any, cast

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from lysosomal_workbook_design import Cell, iter_rows, prepare  # noqa: E402
from silver_feature_lake import load_silver_schemas, validate_silver_record  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
HUB_REPOSITORY = "edithatogo/rare-omics-atlas"
HUB_REVISION = "5d6bc611a16e39b061c670f60611a05a3b187afe"
RELEASE_ID = "2026-12-11-v02-animal-originals"
RELEASE_MANIFEST = f"research/releases/{RELEASE_ID}/manifest.json"
DATASET_ID = "bothrops_atrox_pntd0008299"
SCOPE = "pntd.0008299"
PROFILE = "proteomics_bothrops_spectral_counts_v1"
SOURCE_DOI = "10.1371/journal.pntd.0008299"
SOURCE_PMC = "PMC7302866.1"
TAXON_ID = "NCBITaxon:8725"
BIOLOGICAL_UNIT = "individual_culprit_snake_venom"
UNMAPPED_STATUS = "held_no_pinned_uniprot_map"
COUNT_UNIT = "normalized_spectral_counts"

S1_FILENAME = "pntd.0008299.s001.xlsx"
S1_PATH = f"bronze/venomics/bothrops-pairs/{S1_FILENAME}"
S1_SIZE = 52383
S1_SHA256 = "c9af36cb6cca128e02b548ed29ae256e1ebf98a3b1cf21fb872bc4ff9908afa9"

S2_FILENAME = "pntd.0008299.s002.xlsx"
S2_PATH = f"bronze/venomics/bothrops-pairs/{S2_FILENAME}"
S2_SIZE = 4506432
S2_SHA256 = "59f3cf57e13a9316b9c346bf28b5cd6b7b334b81754a006cb40c624b45259259"

ANIMALS: tuple[int, ...] = (3, 5, 8, 9, 10, 13, 15, 18, 24, 25, 27, 28, 30, 32)
GROUPS: tuple[tuple[str, tuple[int, ...], int], ...] = (
    ("CRISP", (5,), 6),
    ("CTL", tuple(range(8, 44)), 44),
    ("HYAL", (46,), 46),
    ("LAAO", (48, 49), 50),
    ("NGF", (52,), 52),
    ("NUC", (54,), 54),
    ("PDE", (56,), 56),
    ("PLA2", tuple(range(58, 63)), 63),
    ("SVMP - I", (65, 66), 67),
    ("SVMP - II", tuple(range(68, 74)), 74),
    ("SVMP - III", tuple(range(75, 96)), 96),
    ("SVSP", tuple(range(99, 113)), 113),
    ("VEGF", (115, 116), 117),
)
SINGLETONS: dict[int, str] = {
    46: "BATXHYAL1",
    52: "BATXNGF1",
    54: "BATXNUC1",
    56: "BATXPDE1",
}
TOLERANCE = Decimal("1e-9")

EXPECTED_SAMPLES = 14
EXPECTED_ISOFORMS = 93
EXPECTED_FAMILIES = 13
EXPECTED_ROWS = 1302
EXPECTED_TOTAL_CLOSURE = 6000
EXPECTED_EXCLUSIVE_CLOSURE = 730
EXPECTED_TOTAL_SUM = 84000.0
EXPECTED_EXCLUSIVE_SUM = 10220.0
EXPECTED_S2_CAPTION_REPORTED_ISOFORMS = 92
EXPECTED_S2_PEPTIDE_ROWS = 89259

MAX_RELEASE_BYTES = 256 * 1024 * 1024
TABLES = ("features.parquet", "sample_metadata.parquet", "feature_entity_map.parquet")
RELEASE_FILES: frozenset[str] = frozenset(
    (*TABLES, "NOTICE.md", "normalization.json", "manifest.json", "provenance.json")
)
# 5 data objects + publisher manifest.json + provenance.json = 7 objects.
RELEASE_OBJECT_COUNT = 7

HEX40_RE = re.compile(r"[0-9a-f]{40}")
HEX64_RE = re.compile(r"[0-9a-f]{64}")
ISOFORM_RE = re.compile(r"(BATX[A-Z]+)([0-9]+)")

Fetcher = Callable[[str, str, int, str, Path], None]

JOIN_SUMMARY_SQL = """
SELECT
  count(*) AS joined_rows,
  count(DISTINCT f.sample_id) AS distinct_samples,
  count(DISTINCT f.peptide_id) AS distinct_isoforms,
  count(DISTINCT f.toxin_family) AS distinct_families,
  count(DISTINCT f.peptide_id)
    FILTER (WHERE m.mapping_status = 'held_no_pinned_uniprot_map') AS held_no_pinned_uniprot_map,
  round(sum(f.intensity), 6) AS sum_intensity,
  round(sum(f.exclusive_unique_intensity), 6) AS sum_exclusive_unique_intensity,
  count(f.uniprot_accession) AS non_null_feature_uniprot,
  count(m.uniprot_accession) AS non_null_map_uniprot,
  count(*) FILTER (WHERE s.participant_measurements) AS participant_rows,
  count(*) FILTER (WHERE s.venom_gland_flag) AS gland_rows,
  count(*) FILTER (WHERE NOT m.s2_peptide_sheet_present) AS missing_s2_rows
FROM features f
JOIN sample_metadata s USING (dataset_id, sample_id)
JOIN feature_entity_map m USING (dataset_id, peptide_id, toxin_family)
""".strip()

JOIN_BY_SAMPLE_SQL = """
SELECT
  f.sample_id,
  count(*) AS n,
  round(sum(f.intensity), 6) AS sum_intensity,
  round(sum(f.exclusive_unique_intensity), 6) AS sum_exclusive_unique_intensity,
  CAST(
    bit_xor(
      hash(
        f.peptide_id,
        f.toxin_family,
        CAST(round(f.intensity, 9) AS VARCHAR),
        CAST(round(f.exclusive_unique_intensity, 9) AS VARCHAR),
        m.mapping_status,
        m.s2_peptide_row_count,
        s.source_column_label,
        s.taxon_id
      )
    ) AS VARCHAR
  ) AS row_digest
FROM features f
JOIN sample_metadata s USING (dataset_id, sample_id)
JOIN feature_entity_map m USING (dataset_id, peptide_id, toxin_family)
GROUP BY f.sample_id
ORDER BY f.sample_id
""".strip()


@dataclass(frozen=True)
class IsoformSpec:
    row: int
    source_row_label: str
    peptide_id: str
    toxin_family: str


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    require(path.is_file() and not path.is_symlink(), f"unsafe file: {path.name}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_pinned_file(path: Path, expected_size: int, expected_sha256: str) -> None:
    require(path.is_file() and not path.is_symlink(), f"missing or symlinked file: {path.name}")
    require(path.stat().st_size == expected_size, f"size mismatch for {path.name}")
    require(sha256_file(path) == expected_sha256, f"sha256 mismatch for {path.name}")


def _validate_rel_path(path_in_repo: str) -> str:
    parts = path_in_repo.split("/")
    require(
        bool(path_in_repo)
        and not path_in_repo.startswith("/")
        and "\\" not in path_in_repo
        and all(part not in ("", ".", "..") for part in parts),
        f"invalid repository path: {path_in_repo!r}",
    )
    return path_in_repo


def hub_resolve_url(revision: str, path_in_repo: str) -> str:
    require(bool(HEX40_RE.fullmatch(revision)), "invalid immutable Hub revision")
    clean = _validate_rel_path(path_in_repo)
    quoted = urllib.parse.quote(clean, safe="/")
    return f"https://huggingface.co/datasets/{HUB_REPOSITORY}/resolve/{revision}/{quoted}"


def _download_once(
    revision: str, path_in_repo: str, size_bytes: int, sha256: str, dest: Path
) -> None:
    require(not dest.exists() and not dest.is_symlink(), f"occupied destination: {dest.name}")
    require(size_bytes > 0 and bool(HEX64_RE.fullmatch(sha256)), "invalid pinned object metadata")
    url = hub_resolve_url(revision, path_in_repo)
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=120) as response:
        final_scheme = urllib.parse.urlparse(str(response.geturl())).scheme
        require(final_scheme == "https", "unexpected non-HTTPS redirect")
        require(
            response.status == 200
            and int(response.headers.get("Content-Length", str(size_bytes))) == size_bytes
            and response.headers.get("Content-Encoding", "identity") == "identity",
            "unexpected Hub response identity",
        )
        with dest.open("xb") as stream:
            try:
                digest = hashlib.sha256()
                remaining = size_bytes
                while chunk := response.read(min(4 * 1024 * 1024, remaining + 1)):
                    remaining -= len(chunk)
                    require(remaining >= 0, "downloaded object exceeded pinned size")
                    stream.write(chunk)
                    digest.update(chunk)
                if remaining:
                    raise IncompleteRead(b"", remaining)
                require(digest.hexdigest() == sha256, "downloaded object sha256 mismatch")
            except Exception:
                dest.unlink(missing_ok=True)
                raise


def fetch_hub_object(
    revision: str, path_in_repo: str, size_bytes: int, sha256: str, dest: Path
) -> None:
    for attempt in range(1, 4):
        try:
            _download_once(revision, path_in_repo, size_bytes, sha256, dest)
            return
        except (OSError, IncompleteRead):
            if attempt == 3 or dest.exists():
                raise
            time.sleep(2 ** (attempt - 1))


def _load_json_object(raw: bytes, label: str) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key in {label}: {key!r}")
            result[key] = value
        return result

    value: object = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(value, dict), f"expected JSON object in {label}")
    return cast(dict[str, Any], value)


def _load_manifest(root: Path = ROOT) -> tuple[dict[str, Any], str]:
    path = root / RELEASE_MANIFEST
    require(path.is_file() and not path.is_symlink(), "v02 release manifest unavailable")
    raw = path.read_bytes()
    data = _load_json_object(raw, "v02 manifest")
    require(
        type(data.get("schema_version")) is int and data.get("schema_version") == 1,
        "unsupported v02 manifest schema",
    )
    require(
        data.get("repo_id") == HUB_REPOSITORY and data.get("release_id") == RELEASE_ID,
        "unexpected v02 manifest identity",
    )
    objects: dict[str, dict[str, Any]] = {}
    for obj in cast(list[dict[str, Any]], data["objects"]):
        path_in_repo = str(obj["path_in_repo"])
        require(
            path_in_repo not in objects,
            f"duplicate manifest path_in_repo: {path_in_repo!r}",
        )
        objects[path_in_repo] = obj
    s1 = objects.get(S1_PATH)
    s2 = objects.get(S2_PATH)
    require(s1 is not None and s2 is not None, "v02 manifest missing Bothrops sources")
    assert s1 is not None and s2 is not None
    require(
        s1["size_bytes"] == S1_SIZE and s1["sha256"] == S1_SHA256,
        "S1 source pin mismatch in manifest",
    )
    require(
        s2["size_bytes"] == S2_SIZE and s2["sha256"] == S2_SHA256,
        "S2 source pin mismatch in manifest",
    )
    return data, sha256_bytes(raw)


def plan(root: Path = ROOT) -> dict[str, Any]:
    """Build deterministic offline metadata plan with zero network access."""
    manifest, manifest_sha = _load_manifest(root)
    objects = cast(list[dict[str, Any]], manifest["objects"])
    notice = next((obj for obj in objects if obj.get("kind") == "metadata"), None)
    selected = {S1_PATH, S2_PATH}
    sources = [
        {
            "filename": Path(str(obj["path_in_repo"])).name,
            "path_in_repo": str(obj["path_in_repo"]),
            "source_url": str(obj["source_url"]),
            "size_bytes": int(obj["size_bytes"]),
            "sha256": str(obj["sha256"]),
        }
        for obj in sorted(
            (o for o in objects if str(o.get("path_in_repo")) in selected),
            key=lambda item: str(item["path_in_repo"]),
        )
    ]
    return {
        "schema_version": 1,
        "profile": PROFILE,
        "scope": SCOPE,
        "dataset_id": DATASET_ID,
        "count_unit": COUNT_UNIT,
        "taxon_id": TAXON_ID,
        "biological_unit": BIOLOGICAL_UNIT,
        "source_doi": SOURCE_DOI,
        "source_pmc": SOURCE_PMC,
        "hub_repository": HUB_REPOSITORY,
        "hub_revision": HUB_REVISION,
        "release_id": RELEASE_ID,
        "manifest_path": RELEASE_MANIFEST,
        "manifest_sha256": manifest_sha,
        "notice_sha256": str(notice["sha256"]) if notice is not None else None,
        "sources": sources,
        "tables": list(TABLES),
        "excluded_columns": [
            "Control (cols 16, 32): inconsistent individual/pool description",
            "PMC7302866.1 patient Table 1 variables",
        ],
        "expected_counts": {
            "samples": EXPECTED_SAMPLES,
            "isoforms": EXPECTED_ISOFORMS,
            "families": EXPECTED_FAMILIES,
            "rows": EXPECTED_ROWS,
            "total_closure": EXPECTED_TOTAL_CLOSURE,
            "exclusive_closure": EXPECTED_EXCLUSIVE_CLOSURE,
            "sum_intensity": EXPECTED_TOTAL_SUM,
            "sum_exclusive_unique_intensity": EXPECTED_EXCLUSIVE_SUM,
            "s2_caption_reported_isoforms": EXPECTED_S2_CAPTION_REPORTED_ISOFORMS,
            "s2_peptide_rows": EXPECTED_S2_PEPTIDE_ROWS,
        },
        "participant_measurements": False,
        "scientific_admission": False,
    }


def sample_key(value: str, animals: tuple[int, ...] = ANIMALS) -> str:
    """Only the observed BBATX_5 -> BATX_5 alias is normalized; unknown IDs fail closed."""
    normalized = "BATX_5" if value == "BBATX_5" else value
    if normalized.strip() == "Control":
        return "Control"
    require(normalized in {f"BATX_{n}" for n in animals}, "unknown animal column")
    return normalized


def isoform_key(value: str) -> str:
    match = ISOFORM_RE.fullmatch(value)
    require(match is not None, f"unknown isoform label: {value!r}")
    assert match is not None
    return match.group(1) + str(int(match.group(2)))


def text_cell(cell: Cell | None, label: str) -> str:
    require(cell is not None and cell[0] == "text" and isinstance(cell[1], str), label)
    assert cell is not None and isinstance(cell[1], str)
    require(bool(cell[1].strip()), label)
    return cell[1]


def numeric_cell(cell: Cell | None) -> Decimal:
    require(
        cell is not None and cell[0] == "n" and cell[1] is not None,
        "missing or nonnumeric measurement",
    )
    assert cell is not None and cell[1] is not None
    try:
        value = Decimal(cell[1])
    except InvalidOperation as exc:
        raise ValueError(f"invalid numeric measurement: {cell[1]!r}") from exc
    require(value.is_finite() and value >= 0, "nonfinite or negative measurement")
    return value


def within(actual: Decimal, expected: Decimal) -> None:
    require(abs(actual - expected) <= TOLERANCE, "measurement identity mismatch")


def _arrow_modules() -> tuple[Any, Any]:
    pa = importlib.import_module("pyarrow")
    pq = importlib.import_module("pyarrow.parquet")
    return pa, pq


def _duckdb_module() -> Any:
    return importlib.import_module("duckdb")


def check_parquet_metadata(path: Path) -> None:
    """Require only the standard Arrow schema marker and zero custom metadata."""
    pq = importlib.import_module("pyarrow.parquet")

    def clean(field: Any) -> bool:
        if field.metadata:
            return False
        ftype = field.type
        return all(clean(ftype.field(i)) for i in range(ftype.num_fields))

    with pq.ParquetFile(path) as dataset:
        meta = cast(dict[bytes, bytes], dataset.metadata.metadata or {})
        schema = dataset.schema_arrow
        require(
            set(meta) == {b"ARROW:schema"}
            and not schema.metadata
            and all(clean(schema.field(i)) for i in range(len(schema))),
            f"unexpected custom Parquet metadata in {path.name}",
        )


def _schemas(pa: Any) -> tuple[Any, Any, Any]:
    features_schema = pa.schema(
        [
            pa.field("dataset_id", pa.string()),
            pa.field("sample_id", pa.string()),
            pa.field("peptide_id", pa.string()),
            pa.field("intensity", pa.float64()),
            pa.field("exclusive_unique_intensity", pa.float64()),
            pa.field("uniprot_accession", pa.string(), nullable=True),
            pa.field("toxin_family", pa.string()),
        ]
    )
    sample_schema = pa.schema(
        [
            pa.field("dataset_id", pa.string()),
            pa.field("sample_id", pa.string()),
            pa.field("source_column_label", pa.string()),
            pa.field("taxon_id", pa.string()),
            pa.field("venom_gland_flag", pa.bool_()),
            pa.field("biological_unit", pa.string()),
            pa.field("participant_measurements", pa.bool_()),
        ]
    )
    feature_map_schema = pa.schema(
        [
            pa.field("dataset_id", pa.string()),
            pa.field("peptide_id", pa.string()),
            pa.field("source_row_label", pa.string()),
            pa.field("toxin_family", pa.string()),
            pa.field("uniprot_accession", pa.string(), nullable=True),
            pa.field("mapping_status", pa.string()),
            pa.field("s2_peptide_sheet_present", pa.bool_()),
            pa.field("s2_peptide_row_count", pa.int64()),
        ]
    )
    return features_schema, sample_schema, feature_map_schema


def _count_s2_peptide_rows(book: zipfile.ZipFile, target: str, strings: list[str]) -> int:
    count = 0
    for row_number, cells in iter_rows(book, target, strings):
        if row_number == 1:
            continue
        if any(cell[1] is not None and str(cell[1]).strip() != "" for cell in cells.values()):
            count += 1
    return count


def _parse_and_verify_workbooks(
    s1_xlsx: Path,
    s2_xlsx: Path,
    *,
    animals: tuple[int, ...],
    groups: tuple[tuple[str, tuple[int, ...], int], ...],
    singletons: dict[int, str],
    total_closure: int,
    exclusive_closure: int,
) -> tuple[
    list[str],
    dict[str, str],
    list[dict[str, Any]],
    list[IsoformSpec],
    dict[str, int],
    dict[tuple[str, str], Decimal],
    dict[tuple[str, str], Decimal],
    dict[str, Any],
]:
    with zipfile.ZipFile(s1_xlsx) as book:
        s1_sheets, s1_strings = prepare(book)
        require(list(s1_sheets) == ["Planilha1"], "unexpected S1 sheet")
        rows = dict(iter_rows(book, s1_sheets["Planilha1"], s1_strings))

    with zipfile.ZipFile(s2_xlsx) as book:
        s2_sheets, s2_strings = prepare(book)
        require("Index" in s2_sheets, "missing S2 Index sheet")
        peptide_sheets = set(s2_sheets) - {"Index"}
        s2_row_counts: dict[str, int] = {
            name: _count_s2_peptide_rows(book, s2_sheets[name], s2_strings)
            for name in sorted(peptide_sheets)
        }

    expected_animals = [f"BATX_{n}" for n in animals]
    expected_axis = expected_animals + ["Control"]
    width = len(expected_axis)
    aliases: list[dict[str, Any]] = []
    source_labels: dict[str, str] = {aid: aid for aid in expected_animals}
    for row in (4, 122):
        require(row in rows, f"missing header row {row}")
        for start in (2, 18):
            observed = [
                text_cell(rows[row].get(c), f"missing header cell ({row}, {c})")
                for c in range(start, start + width)
            ]
            canonical = [sample_key(x, animals) for x in observed]
            require(canonical == expected_axis, "sample axis mismatch")
            for idx, raw_label in enumerate(observed):
                if raw_label == "BBATX_5":
                    aliases.append(
                        {
                            "row": row,
                            "column": start + idx,
                            "source": raw_label,
                            "canonical": "BATX_5",
                        }
                    )
                    source_labels["BATX_5"] = raw_label

    isoforms: list[IsoformSpec] = []
    for family, indices, _ in groups:
        for row_num in indices:
            require(row_num in rows, f"missing isoform row {row_num}")
            raw_row_label = text_cell(
                rows[row_num].get(1), f"missing isoform label at row {row_num}"
            )
            canonical_id = singletons.get(row_num) or isoform_key(raw_row_label)
            isoforms.append(
                IsoformSpec(
                    row=row_num,
                    source_row_label=raw_row_label,
                    peptide_id=canonical_id,
                    toxin_family=family,
                )
            )
    isoform_ids = [spec.peptide_id for spec in isoforms]
    require(len(isoform_ids) == len(set(isoform_ids)), "duplicate S1 isoform identity")
    require(set(isoform_ids) == peptide_sheets, "S1/S2 isoform identities differ")

    total_values: dict[tuple[str, str], Decimal] = {}
    exclusive_values: dict[tuple[str, str], Decimal] = {}
    zero_total = 0
    zero_exclusive = 0
    max_grouping_delta = Decimal(0)
    max_repeated_delta = Decimal(0)
    max_closure_delta = Decimal(0)

    svmp_total_rows = {67, 74, 96}
    check_svmp_total = 97 in rows and {total_row for _, _, total_row in groups}.issuperset(
        svmp_total_rows
    )
    if groups == GROUPS:
        require(check_svmp_total, "missing SVMP Total row 97 or subclass totals")

    for name, start, closure, store in (
        ("total_spectra", 2, total_closure, total_values),
        ("exclusive_unique_spectra", 18, exclusive_closure, exclusive_values),
    ):
        cols = range(start, start + len(expected_animals))
        for index, (family, indices, total_row) in enumerate(groups):
            summary_row = 123 + index
            require(
                summary_row in rows
                and text_cell(rows[summary_row].get(1), f"missing family label row {summary_row}")
                == family,
                "family label mismatch",
            )
            for offset, col in enumerate(cols):
                animal = expected_animals[offset]
                summed = Decimal(0)
                for row_num in indices:
                    val = numeric_cell(rows.get(row_num, {}).get(col))
                    spec_id = singletons.get(row_num) or isoform_key(
                        text_cell(rows[row_num].get(1), f"missing isoform label at row {row_num}")
                    )
                    store[(animal, spec_id)] = val
                    summed += val
                    if val == 0:
                        if name == "total_spectra":
                            zero_total += 1
                        else:
                            zero_exclusive += 1
                published = numeric_cell(rows.get(total_row, {}).get(col))
                within(summed, published)
                max_grouping_delta = max(max_grouping_delta, abs(summed - published))
                repeated = numeric_cell(rows.get(summary_row, {}).get(col))
                within(published, repeated)
                max_repeated_delta = max(max_repeated_delta, abs(published - repeated))
        for col in cols:
            fam_total = sum(
                (numeric_cell(rows.get(total_row, {}).get(col)) for _, _, total_row in groups),
                Decimal(0),
            )
            within(fam_total, Decimal(closure))
            max_closure_delta = max(max_closure_delta, abs(fam_total - Decimal(closure)))
            if check_svmp_total:
                svmp_sum = sum(
                    (numeric_cell(rows.get(r, {}).get(col)) for r in (67, 74, 96)),
                    Decimal(0),
                )
                within(numeric_cell(rows.get(97, {}).get(col)), svmp_sum)

    qc = {
        "zero_total_cells": zero_total,
        "zero_exclusive_cells": zero_exclusive,
        "max_isoform_to_family_diff": str(max_grouping_delta),
        "max_repeated_family_diff": str(max_repeated_delta),
        "max_closure_diff": str(max_closure_delta),
        "s1_s2_isoform_sets_equal": True,
        "s2_caption_reported_isoforms": EXPECTED_S2_CAPTION_REPORTED_ISOFORMS,
    }
    return (
        expected_animals,
        source_labels,
        aliases,
        isoforms,
        s2_row_counts,
        total_values,
        exclusive_values,
        qc,
    )


def convert_proteomics(
    s1_xlsx: Path,
    s2_xlsx: Path,
    out_dir: Path,
    *,
    s1_sha256: str,
    s2_sha256: str,
    root: Path = ROOT,
    dataset_id: str = DATASET_ID,
    animals: tuple[int, ...] = ANIMALS,
    groups: tuple[tuple[str, tuple[int, ...], int], ...] = GROUPS,
    singletons: dict[int, str] = SINGLETONS,
    total_closure: int = EXPECTED_TOTAL_CLOSURE,
    exclusive_closure: int = EXPECTED_EXCLUSIVE_CLOSURE,
) -> dict[str, Any]:
    """Convert verified Bothrops S1/S2 XLSX files into sorted zstd Silver Parquet tables."""
    require(not out_dir.exists() and not out_dir.is_symlink(), "occupied output directory")
    require(bool(HEX64_RE.fullmatch(s1_sha256)), "invalid s1_sha256")
    require(bool(HEX64_RE.fullmatch(s2_sha256)), "invalid s2_sha256")
    require(s1_xlsx.is_file() and not s1_xlsx.is_symlink(), "missing or symlinked S1 workbook")
    require(s2_xlsx.is_file() and not s2_xlsx.is_symlink(), "missing or symlinked S2 workbook")
    require(sha256_file(s1_xlsx) == s1_sha256, "S1 sha256 mismatch")
    require(sha256_file(s2_xlsx) == s2_sha256, "S2 sha256 mismatch")

    (
        expected_animals,
        source_labels,
        aliases,
        isoforms,
        s2_row_counts,
        total_values,
        exclusive_values,
        qc,
    ) = _parse_and_verify_workbooks(
        s1_xlsx,
        s2_xlsx,
        animals=animals,
        groups=groups,
        singletons=singletons,
        total_closure=total_closure,
        exclusive_closure=exclusive_closure,
    )

    sorted_animals = sorted(expected_animals)
    sorted_isoforms = sorted(isoforms, key=lambda spec: spec.peptide_id)
    silver_schemas = load_silver_schemas(root)

    sample_rows: list[dict[str, Any]] = []
    for sample_id in sorted_animals:
        row: dict[str, Any] = {
            "dataset_id": dataset_id,
            "sample_id": sample_id,
            "source_column_label": source_labels[sample_id],
            "taxon_id": TAXON_ID,
            "venom_gland_flag": False,
            "biological_unit": BIOLOGICAL_UNIT,
            "participant_measurements": False,
        }
        validate_silver_record(
            "proteomics",
            {
                "dataset_id": row["dataset_id"],
                "sample_id": row["sample_id"],
                "taxon_id": row["taxon_id"],
                "venom_gland_flag": row["venom_gland_flag"],
            },
            silver_schemas,
            table="sample_metadata_columns",
        )
        sample_rows.append(row)

    feature_rows: list[dict[str, Any]] = []
    sum_intensity_dec = Decimal(0)
    sum_exclusive_dec = Decimal(0)
    for sample_id in sorted_animals:
        for spec in sorted_isoforms:
            tot_dec = total_values[(sample_id, spec.peptide_id)]
            exc_dec = exclusive_values[(sample_id, spec.peptide_id)]
            intensity = float(tot_dec)
            exclusive = float(exc_dec)
            require(
                math.isfinite(intensity) and intensity >= 0.0,
                "nonfinite or negative float intensity",
            )
            require(
                math.isfinite(exclusive) and exclusive >= 0.0,
                "nonfinite or negative float exclusive_unique_intensity",
            )
            sum_intensity_dec += tot_dec
            sum_exclusive_dec += exc_dec
            row = {
                "dataset_id": dataset_id,
                "sample_id": sample_id,
                "peptide_id": spec.peptide_id,
                "intensity": intensity,
                "exclusive_unique_intensity": exclusive,
                "uniprot_accession": None,
                "toxin_family": spec.toxin_family,
            }
            validate_silver_record(
                "proteomics",
                {
                    "dataset_id": row["dataset_id"],
                    "sample_id": row["sample_id"],
                    "peptide_id": row["peptide_id"],
                    "intensity": row["intensity"],
                    "uniprot_accession": row["uniprot_accession"],
                },
                silver_schemas,
                table="required_columns",
            )
            feature_rows.append(row)

    entity_rows: list[dict[str, Any]] = []
    total_s2_peptide_rows = 0
    for spec in sorted_isoforms:
        row_count = s2_row_counts[spec.peptide_id]
        total_s2_peptide_rows += row_count
        entity_rows.append(
            {
                "dataset_id": dataset_id,
                "peptide_id": spec.peptide_id,
                "source_row_label": spec.source_row_label,
                "toxin_family": spec.toxin_family,
                "uniprot_accession": None,
                "mapping_status": UNMAPPED_STATUS,
                "s2_peptide_sheet_present": True,
                "s2_peptide_row_count": row_count,
            }
        )

    pa, pq = _arrow_modules()
    features_schema, sample_schema, feature_map_schema = _schemas(pa)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir()

    pq.write_table(
        pa.Table.from_pylist(feature_rows, schema=features_schema),
        out_dir / TABLES[0],
        compression="zstd",
    )
    pq.write_table(
        pa.Table.from_pylist(sample_rows, schema=sample_schema),
        out_dir / TABLES[1],
        compression="zstd",
    )
    pq.write_table(
        pa.Table.from_pylist(entity_rows, schema=feature_map_schema),
        out_dir / TABLES[2],
        compression="zstd",
    )

    for name in TABLES:
        check_parquet_metadata(out_dir / name)

    files = {
        name: {
            "size_bytes": (out_dir / name).stat().st_size,
            "sha256": sha256_file(out_dir / name),
        }
        for name in TABLES
    }
    stats: dict[str, Any] = {
        "samples": len(sample_rows),
        "isoforms": len(entity_rows),
        "families": len({spec.toxin_family for spec in sorted_isoforms}),
        "rows": len(feature_rows),
        "held_no_pinned_uniprot_map": len(entity_rows),
        "s1_isoforms": len(isoforms),
        "s2_isoform_sheets": len(s2_row_counts),
        "s2_caption_reported_isoforms": qc["s2_caption_reported_isoforms"],
        "s1_s2_isoform_sets_equal": qc["s1_s2_isoform_sets_equal"],
        "s2_peptide_rows": total_s2_peptide_rows,
        "total_closure": total_closure,
        "exclusive_closure": exclusive_closure,
        "sum_intensity": round(float(sum_intensity_dec), 6),
        "sum_exclusive_unique_intensity": round(float(sum_exclusive_dec), 6),
        "zero_total_cells": qc["zero_total_cells"],
        "zero_exclusive_cells": qc["zero_exclusive_cells"],
        "sample_aliases": aliases,
        "control_column_excluded": True,
        "patient_table1_excluded": True,
        "participant_measurements": False,
        "scientific_admission": False,
    }
    return {"stats": stats, "files": files, "qc": qc}


def query_tables(
    paths: tuple[Path, Path, Path], *, temporary: Path | None = None
) -> dict[str, Any]:
    """Run full DuckDB join verification over the three proteomics Silver Parquet tables."""
    duckdb = _duckdb_module()
    config: dict[str, Any] = {"threads": 2, "memory_limit": "2GB"}
    if temporary is not None:
        config["temp_directory"] = str(temporary / "duckdb-spill")
    with duckdb.connect(config=config) as db:
        for table_name, table_path in zip(TABLES, paths, strict=True):
            db.read_parquet(str(table_path)).create_view(Path(table_name).stem)
        summary = db.execute(JOIN_SUMMARY_SQL).fetchone()
        require(summary is not None, "empty DuckDB join summary")
        assert summary is not None
        by_sample = db.execute(JOIN_BY_SAMPLE_SQL).fetchall()
    require(bool(by_sample), "empty DuckDB per-sample join result")
    joined_rows = int(summary[0])
    distinct_samples = int(summary[1])
    distinct_isoforms = int(summary[2])
    distinct_families = int(summary[3])
    held_unmapped = int(summary[4])
    sum_intensity = round(float(summary[5]), 6)
    sum_exclusive = round(float(summary[6]), 6)
    require(int(summary[7]) == 0, "unexpected non-null feature uniprot_accession")
    require(int(summary[8]) == 0, "unexpected non-null map uniprot_accession")
    require(int(summary[9]) == 0, "unexpected participant_measurements=true row")
    require(int(summary[10]) == 0, "unexpected venom_gland_flag=true row")
    require(int(summary[11]) == 0, "unexpected missing S2 peptide sheet row")
    require(len(by_sample) == distinct_samples, "per-sample group count mismatch")
    require(sum(int(r[1]) for r in by_sample) == joined_rows, "per-sample row sum mismatch")
    normalized_rows = [
        [str(r[0]), int(r[1]), round(float(r[2]), 6), round(float(r[3]), 6), str(r[4])]
        for r in by_sample
    ]
    result_sha256 = sha256_bytes(json.dumps(normalized_rows, separators=(",", ":")).encode("utf-8"))
    return {
        "joined_rows": joined_rows,
        "distinct_samples": distinct_samples,
        "distinct_isoforms": distinct_isoforms,
        "distinct_families": distinct_families,
        "held_no_pinned_uniprot_map": held_unmapped,
        "sum_intensity": sum_intensity,
        "sum_exclusive_unique_intensity": sum_exclusive,
        "result_sha256": result_sha256,
    }


def generate(
    work: Path,
    root: Path = ROOT,
    *,
    fetcher: Fetcher | None = None,
    hub_revision: str = HUB_REVISION,
) -> dict[str, Any]:
    """Download pinned Bothrops Bronze files at hub_revision, convert, and verify DuckDB join."""
    require(not work.exists() and not work.is_symlink(), "occupied output directory")
    require(bool(HEX40_RE.fullmatch(hub_revision)), "invalid immutable Hub revision")
    _, manifest_sha = _load_manifest(root)
    download = fetcher if fetcher is not None else fetch_hub_object
    work.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work.parent) as scratch:
        scratch_dir = Path(scratch)
        s1_path = scratch_dir / S1_FILENAME
        s2_path = scratch_dir / S2_FILENAME
        download(hub_revision, S1_PATH, S1_SIZE, S1_SHA256, s1_path)
        download(hub_revision, S2_PATH, S2_SIZE, S2_SHA256, s2_path)
        verify_pinned_file(s1_path, S1_SIZE, S1_SHA256)
        verify_pinned_file(s2_path, S2_SIZE, S2_SHA256)
        converted = convert_proteomics(
            s1_path,
            s2_path,
            work,
            s1_sha256=S1_SHA256,
            s2_sha256=S2_SHA256,
            root=root,
        )
        stats = cast(dict[str, Any], converted["stats"])
        files = cast(dict[str, dict[str, Any]], converted["files"])
        require(
            stats["samples"] == EXPECTED_SAMPLES
            and stats["isoforms"] == EXPECTED_ISOFORMS
            and stats["families"] == EXPECTED_FAMILIES
            and stats["rows"] == EXPECTED_ROWS
            and stats["held_no_pinned_uniprot_map"] == EXPECTED_ISOFORMS
            and stats["s1_isoforms"] == EXPECTED_ISOFORMS
            and stats["s2_isoform_sheets"] == EXPECTED_ISOFORMS
            and stats["s2_peptide_rows"] == EXPECTED_S2_PEPTIDE_ROWS
            and stats["sum_intensity"] == EXPECTED_TOTAL_SUM
            and stats["sum_exclusive_unique_intensity"] == EXPECTED_EXCLUSIVE_SUM,
            "converted Bothrops counts differ from pinned expectations",
        )
        total_parquet_bytes = sum(int(files[name]["size_bytes"]) for name in TABLES)
        require(total_parquet_bytes <= MAX_RELEASE_BYTES, "Parquet outputs exceed 256 MiB bound")
        query = query_tables(
            (work / TABLES[0], work / TABLES[1], work / TABLES[2]),
            temporary=scratch_dir,
        )
        require(
            query["joined_rows"] == EXPECTED_ROWS
            and query["distinct_samples"] == EXPECTED_SAMPLES
            and query["distinct_isoforms"] == EXPECTED_ISOFORMS
            and query["distinct_families"] == EXPECTED_FAMILIES
            and query["held_no_pinned_uniprot_map"] == EXPECTED_ISOFORMS
            and query["sum_intensity"] == EXPECTED_TOTAL_SUM
            and query["sum_exclusive_unique_intensity"] == EXPECTED_EXCLUSIVE_SUM,
            "DuckDB join verification failed pinned counts",
        )
    return {
        "hub_revision": hub_revision,
        "manifest_sha256": manifest_sha,
        "stats": stats,
        "query": query,
        "files": files,
    }


def receive_public(
    payloads: list[Any],
    revision: str,
    work: Path,
    root: Path = ROOT,
    *,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Download and verify all 7 immutable Hub objects, then recheck DuckDB join equality."""
    require(bool(HEX40_RE.fullmatch(revision)), "invalid immutable Hub revision")
    require(len(payloads) == RELEASE_OBJECT_COUNT, "readback count or size bound exceeded")
    total_size = 0
    for payload in payloads:
        raw_size = payload.size_bytes
        require(type(raw_size) is int and raw_size > 0, "invalid remote object size")
        require(
            isinstance(payload.sha256, str) and bool(HEX64_RE.fullmatch(payload.sha256)),
            "invalid remote object sha256",
        )
        total_size += raw_size
    require(total_size <= MAX_RELEASE_BYTES, "readback count or size bound exceeded")
    _load_manifest(root)
    download = fetcher if fetcher is not None else fetch_hub_object
    work.parent.mkdir(parents=True, exist_ok=True)
    downloaded: dict[str, Path] = {}
    with tempfile.TemporaryDirectory(dir=work.parent) as scratch:
        scratch_dir = Path(scratch)
        for payload in payloads:
            path_in_repo = str(payload.path_in_repo)
            _validate_rel_path(path_in_repo)
            name = Path(path_in_repo).name
            require(name not in downloaded, f"duplicate remote filename: {name}")
            size_bytes = cast(int, payload.size_bytes)
            sha256 = cast(str, payload.sha256)
            dest = scratch_dir / name
            download(revision, path_in_repo, size_bytes, sha256, dest)
            verify_pinned_file(dest, size_bytes, sha256)
            downloaded[name] = dest
        require(frozenset(downloaded) == RELEASE_FILES, "unexpected remote release object set")
        for table_name in TABLES:
            check_parquet_metadata(downloaded[table_name])
        return query_tables(
            (downloaded[TABLES[0]], downloaded[TABLES[1]], downloaded[TABLES[2]]),
            temporary=scratch_dir,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    plan_cmd = subparsers.add_parser(
        "plan", help="Emit deterministic offline proteomics Silver plan"
    )
    plan_cmd.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "plan":
        out = cast(Path, args.out)
        require(not out.exists() and not out.is_symlink(), "refusing occupied output path")
        payload = plan(ROOT)
        data = (json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n").encode(
            "utf-8"
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as stream:
            stream.write(data)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
