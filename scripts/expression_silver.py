#!/usr/bin/env python3
"""Project pinned GSE126575 VenomSeq raw counts into reviewed Silver Parquet tables."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib
import json
import re
import tempfile
import time
import urllib.parse
import urllib.request
from array import array
from collections.abc import Callable
from dataclasses import dataclass
from http.client import IncompleteRead
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
HUB_REPOSITORY = "edithatogo/rare-omics-atlas"
HUB_REVISION = "e1ed5656abb5892102b2dc56f1bd9d7a497017cb"
RELEASE_ID = "2026-12-08-venomseq-originals"
RELEASE_MANIFEST = f"research/releases/{RELEASE_ID}/manifest.json"
HGNC_REGISTRY = "research/registries/hgnc-gene-references.json"
DATASET_ID = "gse126575_venomseq"
ACCESSION = "GSE126575"
PROFILE = "expression_source_counts_v1"
COUNT_UNIT = "raw_read_counts"
MATERIAL = "IMR-32 cultured neuroblastoma cell line"
COUNTS_FILENAME = "GSE126575_venomseq_25venoms-vs-imr32_counts.csv.gz"
COUNTS_PATH = f"bronze/geo/{ACCESSION}/{COUNTS_FILENAME}"
COUNTS_SIZE = 3039015
COUNTS_SHA256 = "1877765d38ca56f6e1fc1c18965647222f6e026eb6821ec7b9a3dcaaceb003d4"
GSM_FILENAME = "GSE126575_gsm_brief_2026-12-01.txt"
GSM_PATH = f"bronze/geo/{ACCESSION}/{GSM_FILENAME}"
GSM_SIZE = 588248
GSM_SHA256 = "5d7c6c616b85e765c545affeca1a2cf0dbd5ade5fb20c945e94843d4cf741bd2"
SOURCE_DOI = "10.3390/toxins15070451"

EXPECTED_CELL_LINE = "IMR-32"
EXPECTED_ORGANISM = "Homo sapiens"
EXPECTED_TAXON_ID = "9606"
EXPECTED_SAMPLES = 192
EXPECTED_FEATURES = 25132
EXPECTED_ROWS = 4825344
EXPECTED_NONZERO = 2273982
EXPECTED_SUM = 235049101
EXPECTED_ERCC = 92
EXPECTED_MAPPED_HGNC = 5
EXPECTED_MATCHED_EXACT = 48
EXPECTED_MATCHED_ZERO_PADDED = 144

MAX_GSM_BYTES = 16 * 1024 * 1024
MAX_EXPANDED_BYTES = 128 * 1024 * 1024
MAX_RELEASE_BYTES = 256 * 1024 * 1024
MAX_INT64 = (1 << 63) - 1
SAMPLE_BATCH_SIZE = 8
TABLES = ("features.parquet", "sample_metadata.parquet", "feature_entity_map.parquet")
RELEASE_FILES: frozenset[str] = frozenset(
    (*TABLES, "NOTICE.md", "normalization.json", "manifest.json", "provenance.json")
)
# 5 data objects + publisher manifest.json + provenance.json = 7 objects.
RELEASE_OBJECT_COUNT = 7

HEX40_RE = re.compile(r"[0-9a-f]{40}")
HEX64_RE = re.compile(r"[0-9a-f]{64}")
GSM_RE = re.compile(r"GSM[0-9]+")
WELL_RE = re.compile(r"V([1-9][0-9]*)([A-H])([0-9]+)")
DIGITS_RE = re.compile(r"[0-9]+")
ERCC_RE = re.compile(r"ERCC-[0-9A-Za-z_.-]+")

Fetcher = Callable[[str, str, int, str, Path], None]

JOIN_SUMMARY_SQL = """
SELECT
  count(*) AS joined_rows,
  count(*) FILTER (WHERE f.raw_count > 0) AS nonzero_rows,
  CAST(sum(f.raw_count) AS VARCHAR) AS sum_raw_count,
  count(DISTINCT f.sample_id) AS samples,
  count(DISTINCT f.entrez_gene_id) AS features,
  count(DISTINCT f.entrez_gene_id)
    FILTER (WHERE m.mapping_status = 'mapped_hgnc_pinned') AS mapped_hgnc_pinned,
  count(DISTINCT f.entrez_gene_id)
    FILTER (WHERE m.mapping_status = 'ercc_spike_in') AS ercc_spike_in,
  count(DISTINCT f.entrez_gene_id)
    FILTER (WHERE m.mapping_status = 'held_no_pinned_entrez_map') AS held_no_pinned_entrez_map
FROM features f
JOIN sample_metadata s USING (dataset_id, sample_id, source_column_label)
JOIN feature_entity_map m USING (dataset_id, entrez_gene_id)
""".strip()

JOIN_BY_SAMPLE_SQL = """
SELECT
  f.sample_id,
  count(*) AS n,
  count(*) FILTER (WHERE f.raw_count > 0) AS nonzero_n,
  CAST(sum(f.raw_count) AS VARCHAR) AS sum_raw_count,
  CAST(
    bit_xor(hash(f.entrez_gene_id, f.raw_count, m.mapping_status, s.gsm_accession))
    AS VARCHAR
  ) AS row_digest
FROM features f
JOIN sample_metadata s USING (dataset_id, sample_id, source_column_label)
JOIN feature_entity_map m USING (dataset_id, entrez_gene_id)
GROUP BY f.sample_id
ORDER BY f.sample_id
""".strip()


@dataclass(frozen=True)
class HgncRecord:
    hgnc_id: str
    symbol: str
    entrez_id: str


@dataclass(frozen=True)
class GsmRecord:
    sample_id: str
    gsm_accession: str
    cell_line: str
    organism: str
    taxon_id: str
    treatment_label: str
    concentration_literal: str | None
    time_post_treatment_literal: str | None


@dataclass(frozen=True)
class MatchedSample:
    record: GsmRecord
    source_column_label: str
    source_column_index: int
    linkage_status: str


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


def load_hgnc_map(root: Path = ROOT) -> tuple[dict[str, HgncRecord], str]:
    path = root / HGNC_REGISTRY
    require(path.is_file() and not path.is_symlink(), "HGNC registry unavailable")
    raw = path.read_bytes()
    data = _load_json_object(raw, "HGNC registry")
    require(
        type(data.get("schema_version")) is int and data.get("schema_version") == 1,
        "unsupported HGNC registry schema",
    )
    records = cast(list[dict[str, Any]], data["records"])
    mapping: dict[str, HgncRecord] = {}
    for row in records:
        if row.get("status") != "Approved" or row.get("in_withdrawn_source") is True:
            continue
        entrez_id = str(row["entrez_id"])
        hgnc_id = str(row["hgnc_id"])
        symbol = str(row["symbol"])
        require(bool(DIGITS_RE.fullmatch(entrez_id)), f"invalid HGNC entrez_id: {entrez_id!r}")
        require(entrez_id not in mapping, f"duplicate HGNC entrez_id: {entrez_id!r}")
        require(hgnc_id.startswith("HGNC:") and bool(symbol), "invalid HGNC record")
        mapping[entrez_id] = HgncRecord(hgnc_id=hgnc_id, symbol=symbol, entrez_id=entrez_id)
    return mapping, sha256_bytes(raw)


def _load_manifest(root: Path = ROOT) -> tuple[dict[str, Any], str]:
    path = root / RELEASE_MANIFEST
    require(path.is_file() and not path.is_symlink(), "VenomSeq release manifest unavailable")
    raw = path.read_bytes()
    data = _load_json_object(raw, "VenomSeq manifest")
    require(
        type(data.get("schema_version")) is int and data.get("schema_version") == 1,
        "unsupported VenomSeq manifest schema",
    )
    require(
        data.get("repo_id") == HUB_REPOSITORY and data.get("release_id") == RELEASE_ID,
        "unexpected VenomSeq manifest identity",
    )
    objects: dict[str, dict[str, Any]] = {}
    for obj in cast(list[dict[str, Any]], data["objects"]):
        path_in_repo = str(obj["path_in_repo"])
        require(
            path_in_repo not in objects,
            f"duplicate manifest path_in_repo: {path_in_repo!r}",
        )
        objects[path_in_repo] = obj
    counts = objects.get(COUNTS_PATH)
    gsm = objects.get(GSM_PATH)
    require(counts is not None and gsm is not None, "VenomSeq manifest missing pinned sources")
    assert counts is not None and gsm is not None
    require(
        counts["size_bytes"] == COUNTS_SIZE and counts["sha256"] == COUNTS_SHA256,
        "counts source pin mismatch in manifest",
    )
    require(
        gsm["size_bytes"] == GSM_SIZE and gsm["sha256"] == GSM_SHA256,
        "GSM source pin mismatch in manifest",
    )
    return data, sha256_bytes(raw)


def plan(root: Path = ROOT) -> dict[str, Any]:
    """Build deterministic offline metadata plan with zero network access."""
    manifest, manifest_sha = _load_manifest(root)
    hgnc_map, hgnc_sha = load_hgnc_map(root)
    objects = cast(list[dict[str, Any]], manifest["objects"])
    notice = next(
        (obj for obj in objects if obj.get("kind") == "metadata"),
        None,
    )
    sources = [
        {
            "filename": Path(str(obj["path_in_repo"])).name,
            "path_in_repo": str(obj["path_in_repo"]),
            "source_url": str(obj["source_url"]),
            "size_bytes": int(obj["size_bytes"]),
            "sha256": str(obj["sha256"]),
        }
        for obj in sorted(
            (o for o in objects if o.get("kind") == "external_source"),
            key=lambda item: str(item["path_in_repo"]),
        )
    ]
    return {
        "schema_version": 1,
        "profile": PROFILE,
        "scope": ACCESSION,
        "dataset_id": DATASET_ID,
        "count_unit": COUNT_UNIT,
        "material": MATERIAL,
        "source_doi": SOURCE_DOI,
        "hub_repository": HUB_REPOSITORY,
        "hub_revision": HUB_REVISION,
        "release_id": RELEASE_ID,
        "manifest_path": RELEASE_MANIFEST,
        "manifest_sha256": manifest_sha,
        "notice_sha256": str(notice["sha256"]) if notice is not None else None,
        "hgnc_registry_path": HGNC_REGISTRY,
        "hgnc_registry_sha256": hgnc_sha,
        "pinned_hgnc_genes": [
            {
                "entrez_id": rec.entrez_id,
                "hgnc_id": rec.hgnc_id,
                "symbol": rec.symbol,
            }
            for rec in sorted(hgnc_map.values(), key=lambda r: r.entrez_id)
        ],
        "sources": sources,
        "tables": list(TABLES),
        "expected_counts": {
            "samples": EXPECTED_SAMPLES,
            "features": EXPECTED_FEATURES,
            "rows": EXPECTED_ROWS,
            "nonzero_rows": EXPECTED_NONZERO,
            "sum_raw_count": EXPECTED_SUM,
            "ercc_spike_ins": EXPECTED_ERCC,
            "mapped_hgnc_pinned": EXPECTED_MAPPED_HGNC,
            "matched_exact": EXPECTED_MATCHED_EXACT,
            "matched_zero_padded": EXPECTED_MATCHED_ZERO_PADDED,
        },
        "participant_measurements": False,
        "scientific_admission": False,
    }


def _single_value(kv: dict[str, list[str]], key: str, gsm: str) -> str:
    values = kv.get(key, [])
    require(len(values) == 1 and bool(values[0].strip()), f"{gsm}: expected single {key}")
    return values[0].strip()


def parse_gsm_brief(
    text: str,
    *,
    expected_series: str = ACCESSION,
    expected_cell_line: str = EXPECTED_CELL_LINE,
    expected_organism: str = EXPECTED_ORGANISM,
    expected_taxon_id: str = EXPECTED_TAXON_ID,
) -> list[GsmRecord]:
    """Parse GEO brief-text GSM records and fail closed on unexpected metadata."""
    parts = text.split("^SAMPLE = ")
    require(len(parts) >= 2 and not parts[0].strip(), "unexpected GSM brief preamble or empty file")
    records: list[GsmRecord] = []
    seen_accessions: set[str] = set()
    seen_titles: set[str] = set()
    for block in parts[1:]:
        lines = block.splitlines()
        require(bool(lines), "empty GSM block")
        gsm = lines[0].strip()
        require(bool(GSM_RE.fullmatch(gsm)), f"invalid GSM accession: {gsm!r}")
        require(gsm not in seen_accessions, f"duplicate GSM accession: {gsm}")
        seen_accessions.add(gsm)
        kv: dict[str, list[str]] = {}
        chars: dict[str, str] = {}
        for line in lines[1:]:
            if not line.strip():
                continue
            require(line.startswith("!Sample_") and " = " in line, f"{gsm}: malformed line")
            key, val = line.split(" = ", 1)
            if key == "!Sample_characteristics_ch1":
                require(": " in val, f"{gsm}: malformed characteristic entry")
                ck, cv = val.split(": ", 1)
                ck_clean = ck.strip()
                cv_clean = cv.strip()
                require(bool(ck_clean), f"{gsm}: empty characteristic key")
                require(ck_clean not in chars, f"{gsm}: duplicate characteristic {ck_clean!r}")
                chars[ck_clean] = cv_clean
            else:
                kv.setdefault(key, []).append(val)
        require(
            _single_value(kv, "!Sample_geo_accession", gsm) == gsm,
            f"{gsm}: mismatched !Sample_geo_accession",
        )
        require(
            _single_value(kv, "!Sample_series_id", gsm) == expected_series,
            f"{gsm}: unexpected series ID",
        )
        title = _single_value(kv, "!Sample_title", gsm)
        require(title not in seen_titles, f"duplicate GSM title: {title!r}")
        seen_titles.add(title)
        organism = _single_value(kv, "!Sample_organism_ch1", gsm)
        require(organism == expected_organism, f"{gsm}: unexpected organism {organism!r}")
        taxon_id = _single_value(kv, "!Sample_taxid_ch1", gsm)
        require(taxon_id == expected_taxon_id, f"{gsm}: unexpected taxon_id {taxon_id!r}")
        cell_line = chars.get("cell line", "")
        require(cell_line == expected_cell_line, f"{gsm}: unexpected cell line {cell_line!r}")
        treatment = chars.get("venom treatment", "")
        require(bool(treatment), f"{gsm}: missing venom treatment characteristic")
        conc_keys = [k for k in chars if k.startswith("venom concentration")]
        require(len(conc_keys) <= 1, f"{gsm}: multiple venom concentration keys")
        concentration = (chars[conc_keys[0]] or None) if conc_keys else None
        time_raw = chars.get("time post-treatment")
        time_post = (time_raw or None) if time_raw is not None else None
        records.append(
            GsmRecord(
                sample_id=title,
                gsm_accession=gsm,
                cell_line=cell_line,
                organism=organism,
                taxon_id=taxon_id,
                treatment_label=treatment,
                concentration_literal=concentration,
                time_post_treatment_literal=time_post,
            )
        )
    return records


def well_key(label: str) -> tuple[str, str, int]:
    match = WELL_RE.fullmatch(label)
    require(match is not None, f"unparseable well label: {label!r}")
    assert match is not None
    col = int(match.group(3))
    require(col >= 1, f"invalid well column in {label!r}")
    return (match.group(1), match.group(2), col)


def match_gsm_to_columns(
    source_columns: list[str], gsm_records: list[GsmRecord]
) -> list[MatchedSample]:
    """Match source CSV columns 1-to-1 with GSM titles (exact first, then zero-padded)."""
    require(len(source_columns) > 0, "empty source column list")
    require(len(set(source_columns)) == len(source_columns), "duplicate source column label")
    require(
        len(source_columns) == len(gsm_records),
        f"column count ({len(source_columns)}) != GSM count ({len(gsm_records)})",
    )
    gsm_by_exact: dict[str, GsmRecord] = {}
    gsm_by_well: dict[tuple[str, str, int], GsmRecord] = {}
    for rec in gsm_records:
        require(rec.sample_id not in gsm_by_exact, f"duplicate GSM title: {rec.sample_id!r}")
        gsm_by_exact[rec.sample_id] = rec
        wk = well_key(rec.sample_id)
        require(wk not in gsm_by_well, f"ambiguous normalized GSM well key: {wk!r}")
        gsm_by_well[wk] = rec

    col_wells: dict[tuple[str, str, int], str] = {}
    for col in source_columns:
        require(bool(col.strip()), "empty source column label")
        wk = well_key(col)
        require(wk not in col_wells, f"ambiguous normalized source column well key: {wk!r}")
        col_wells[wk] = col

    matched: list[MatchedSample] = []
    matched_gsm: set[str] = set()
    unmatched_cols: list[tuple[int, str]] = []

    for idx, col in enumerate(source_columns):
        exact = gsm_by_exact.get(col)
        if exact is not None:
            matched.append(
                MatchedSample(
                    record=exact,
                    source_column_label=col,
                    source_column_index=idx,
                    linkage_status="matched_exact",
                )
            )
            matched_gsm.add(exact.gsm_accession)
        else:
            unmatched_cols.append((idx, col))

    for idx, col in unmatched_cols:
        wk = well_key(col)
        candidate = gsm_by_well.get(wk)
        require(candidate is not None, f"unmatched source column: {col!r}")
        assert candidate is not None
        require(
            candidate.gsm_accession not in matched_gsm,
            f"ambiguous GSM match for column {col!r} -> {candidate.sample_id!r}",
        )
        matched.append(
            MatchedSample(
                record=candidate,
                source_column_label=col,
                source_column_index=idx,
                linkage_status="matched_zero_padded",
            )
        )
        matched_gsm.add(candidate.gsm_accession)

    require(len(matched_gsm) == len(gsm_records), "unmatched GSM record(s) remain")
    return sorted(matched, key=lambda item: item.record.sample_id)


def _decompress_checked(
    counts_gz: Path, dest_csv: Path, max_expanded_bytes: int
) -> tuple[int, str]:
    require(counts_gz.is_file() and not counts_gz.is_symlink(), "missing or symlinked counts gzip")
    require(max_expanded_bytes > 0, "max_expanded_bytes must be positive")
    expanded = 0
    digest = hashlib.sha256()
    with gzip.open(counts_gz, "rb") as src, dest_csv.open("xb") as dst:
        while chunk := src.read(1024 * 1024):
            expanded += len(chunk)
            require(expanded <= max_expanded_bytes, "expanded counts CSV exceeded size bound")
            digest.update(chunk)
            dst.write(chunk)
    require(expanded > 0, "empty decompressed counts CSV")
    return expanded, digest.hexdigest()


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
            pa.field("source_column_label", pa.string()),
            pa.field("entrez_gene_id", pa.string()),
            pa.field("raw_count", pa.int64()),
            pa.field("source_sha256", pa.string()),
        ]
    )
    sample_schema = pa.schema(
        [
            pa.field("dataset_id", pa.string()),
            pa.field("sample_id", pa.string()),
            pa.field("source_column_label", pa.string()),
            pa.field("gsm_accession", pa.string()),
            pa.field("cell_line", pa.string()),
            pa.field("organism", pa.string()),
            pa.field("taxon_id", pa.string()),
            pa.field("treatment_label", pa.string()),
            pa.field("concentration_literal", pa.string()),
            pa.field("time_post_treatment_literal", pa.string()),
            pa.field("linkage_status", pa.string()),
        ]
    )
    feature_map_schema = pa.schema(
        [
            pa.field("dataset_id", pa.string()),
            pa.field("entrez_gene_id", pa.string()),
            pa.field("entity_id", pa.string()),
            pa.field("gene_symbol", pa.string()),
            pa.field("feature_class", pa.string()),
            pa.field("mapping_status", pa.string()),
        ]
    )
    return features_schema, sample_schema, feature_map_schema


def convert_expression(
    counts_gz: Path,
    gsm_txt: Path,
    out_dir: Path,
    hgnc_map: dict[str, HgncRecord],
    *,
    source_sha256: str,
    max_expanded_bytes: int = MAX_EXPANDED_BYTES,
    dataset_id: str = DATASET_ID,
    expected_series: str = ACCESSION,
    expected_cell_line: str = EXPECTED_CELL_LINE,
    expected_organism: str = EXPECTED_ORGANISM,
    expected_taxon_id: str = EXPECTED_TAXON_ID,
) -> dict[str, Any]:
    """Convert verified VenomSeq CSV.gz + GSM brief text to sorted zstd Parquet tables."""
    require(not out_dir.exists() and not out_dir.is_symlink(), "occupied output directory")
    require(bool(HEX64_RE.fullmatch(source_sha256)), "invalid source_sha256")
    require(gsm_txt.is_file() and not gsm_txt.is_symlink(), "missing or symlinked GSM brief")
    require(gsm_txt.stat().st_size <= MAX_GSM_BYTES, "GSM brief exceeded size bound")
    with gsm_txt.open("rb") as gsm_stream:
        raw_gsm = gsm_stream.read(MAX_GSM_BYTES + 1)
    require(len(raw_gsm) <= MAX_GSM_BYTES, "GSM brief exceeded size bound")
    gsm_text = raw_gsm.decode("utf-8")
    gsm_records = parse_gsm_brief(
        gsm_text,
        expected_series=expected_series,
        expected_cell_line=expected_cell_line,
        expected_organism=expected_organism,
        expected_taxon_id=expected_taxon_id,
    )
    pa, pq = _arrow_modules()
    features_schema, sample_schema, feature_map_schema = _schemas(pa)
    out_dir.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=out_dir.parent) as scratch:
        raw_csv = Path(scratch) / "counts.csv"
        expanded_bytes, expanded_sha256 = _decompress_checked(
            counts_gz, raw_csv, max_expanded_bytes
        )
        with raw_csv.open("rt", encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, None)
            require(header is not None and len(header) >= 2, "missing or invalid CSV header")
            assert header is not None
            require(header[0] == "", f"expected empty corner header cell, got {header[0]!r}")
            source_columns = header[1:]
            matched_samples = match_gsm_to_columns(source_columns, gsm_records)
            num_cols = len(source_columns)
            col_buffers: list[array[int]] = [array("q") for _ in range(num_cols)]
            gene_ids: list[str] = []
            seen_genes: set[str] = set()
            ercc_count = 0
            nonzero_rows = 0
            sum_raw_count = 0
            for row_idx, row in enumerate(reader, start=1):
                require(len(row) == num_cols + 1, f"row {row_idx}: column count mismatch")
                gene_id = row[0]
                require(bool(gene_id), f"row {row_idx}: empty gene ID")
                require(gene_id not in seen_genes, f"duplicate gene ID: {gene_id!r}")
                if ERCC_RE.fullmatch(gene_id):
                    ercc_count += 1
                elif not DIGITS_RE.fullmatch(gene_id):
                    raise ValueError(f"row {row_idx}: unexpected gene ID {gene_id!r}")
                seen_genes.add(gene_id)
                gene_ids.append(gene_id)
                for col_idx in range(num_cols):
                    token = row[col_idx + 1]
                    require(
                        bool(DIGITS_RE.fullmatch(token)),
                        f"row {row_idx} col {col_idx + 1}: invalid count {token!r}",
                    )
                    value = int(token)
                    require(0 <= value <= MAX_INT64, f"row {row_idx}: count out of int64 range")
                    col_buffers[col_idx].append(value)
                    if value:
                        nonzero_rows += 1
                        sum_raw_count += value
            require(bool(gene_ids), "counts matrix contains zero genes")

    out_dir.mkdir()
    gene_order = sorted(range(len(gene_ids)), key=lambda i: gene_ids[i])
    sorted_genes = [gene_ids[i] for i in gene_order]
    num_genes = len(sorted_genes)
    sorted_genes_arr = pa.array(sorted_genes, type=pa.string())

    features_path = out_dir / TABLES[0]
    with pq.ParquetWriter(features_path, features_schema, compression="zstd") as writer:
        for offset in range(0, len(matched_samples), SAMPLE_BATCH_SIZE):
            chunk = matched_samples[offset : offset + SAMPLE_BATCH_SIZE]
            batch_rows = num_genes * len(chunk)
            sample_ids: list[str] = []
            col_labels: list[str] = []
            counts_chunk = array("q")
            for sample in chunk:
                sample_ids.extend([sample.record.sample_id] * num_genes)
                col_labels.extend([sample.source_column_label] * num_genes)
                buf = col_buffers[sample.source_column_index]
                counts_chunk.extend(buf[i] for i in gene_order)
            batch = pa.record_batch(
                [
                    pa.array([dataset_id] * batch_rows, type=pa.string()),
                    pa.array(sample_ids, type=pa.string()),
                    pa.array(col_labels, type=pa.string()),
                    pa.concat_arrays([sorted_genes_arr] * len(chunk)),
                    pa.array(counts_chunk, type=pa.int64()),
                    pa.array([source_sha256] * batch_rows, type=pa.string()),
                ],
                schema=features_schema,
            )
            writer.write_batch(batch)

    sample_rows: list[dict[str, str | None]] = [
        {
            "dataset_id": dataset_id,
            "sample_id": s.record.sample_id,
            "source_column_label": s.source_column_label,
            "gsm_accession": s.record.gsm_accession,
            "cell_line": s.record.cell_line,
            "organism": s.record.organism,
            "taxon_id": s.record.taxon_id,
            "treatment_label": s.record.treatment_label,
            "concentration_literal": s.record.concentration_literal,
            "time_post_treatment_literal": s.record.time_post_treatment_literal,
            "linkage_status": s.linkage_status,
        }
        for s in matched_samples
    ]
    sample_table = pa.Table.from_pylist(sample_rows, schema=sample_schema)
    pq.write_table(sample_table, out_dir / TABLES[1], compression="zstd")

    mapped_hgnc_pinned = 0
    held_unmapped = 0
    entity_rows: list[dict[str, str | None]] = []
    for gene_id in sorted_genes:
        if ERCC_RE.fullmatch(gene_id):
            entity_rows.append(
                {
                    "dataset_id": dataset_id,
                    "entrez_gene_id": gene_id,
                    "entity_id": None,
                    "gene_symbol": None,
                    "feature_class": "ercc_spike_in",
                    "mapping_status": "ercc_spike_in",
                }
            )
        elif gene_id in hgnc_map:
            rec = hgnc_map[gene_id]
            mapped_hgnc_pinned += 1
            entity_rows.append(
                {
                    "dataset_id": dataset_id,
                    "entrez_gene_id": gene_id,
                    "entity_id": rec.hgnc_id,
                    "gene_symbol": rec.symbol,
                    "feature_class": "entrez_gene",
                    "mapping_status": "mapped_hgnc_pinned",
                }
            )
        else:
            held_unmapped += 1
            entity_rows.append(
                {
                    "dataset_id": dataset_id,
                    "entrez_gene_id": gene_id,
                    "entity_id": None,
                    "gene_symbol": None,
                    "feature_class": "entrez_gene",
                    "mapping_status": "held_no_pinned_entrez_map",
                }
            )
    entity_table = pa.Table.from_pylist(entity_rows, schema=feature_map_schema)
    pq.write_table(entity_table, out_dir / TABLES[2], compression="zstd")

    for name in TABLES:
        check_parquet_metadata(out_dir / name)

    matched_exact = sum(1 for s in matched_samples if s.linkage_status == "matched_exact")
    matched_zero_padded = sum(
        1 for s in matched_samples if s.linkage_status == "matched_zero_padded"
    )
    treatments = sorted({s.record.treatment_label for s in matched_samples})
    files = {
        name: {
            "size_bytes": (out_dir / name).stat().st_size,
            "sha256": sha256_file(out_dir / name),
        }
        for name in TABLES
    }
    stats: dict[str, Any] = {
        "samples": len(matched_samples),
        "features": num_genes,
        "rows": num_genes * len(matched_samples),
        "nonzero_rows": nonzero_rows,
        "sum_raw_count": sum_raw_count,
        "negative_counts": 0,
        "ercc_spike_ins": ercc_count,
        "mapped_hgnc_pinned": mapped_hgnc_pinned,
        "held_no_pinned_entrez_map": held_unmapped,
        "matched_exact": matched_exact,
        "matched_zero_padded": matched_zero_padded,
        "treatment_labels": len(treatments),
        "expanded_bytes": expanded_bytes,
        "expanded_sha256": expanded_sha256,
        "participant_measurements": False,
        "scientific_admission": False,
    }
    return {"stats": stats, "files": files}


def query_tables(
    paths: tuple[Path, Path, Path], *, temporary: Path | None = None
) -> dict[str, Any]:
    """Run full DuckDB join verification over the three Silver Parquet tables."""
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
    nonzero_rows = int(summary[1])
    sum_raw_count = int(summary[2])
    samples = int(summary[3])
    features = int(summary[4])
    mapped_hgnc_pinned = int(summary[5])
    ercc_spike_in = int(summary[6])
    held_unmapped = int(summary[7])
    require(len(by_sample) == samples, "per-sample group count mismatch")
    require(sum(int(r[1]) for r in by_sample) == joined_rows, "per-sample row sum mismatch")
    normalized_rows = [[str(r[0]), int(r[1]), int(r[2]), int(r[3]), str(r[4])] for r in by_sample]
    result_sha256 = sha256_bytes(json.dumps(normalized_rows, separators=(",", ":")).encode("utf-8"))
    return {
        "joined_rows": joined_rows,
        "nonzero_rows": nonzero_rows,
        "sum_raw_count": sum_raw_count,
        "samples": samples,
        "features": features,
        "mapped_hgnc_pinned": mapped_hgnc_pinned,
        "ercc_spike_in": ercc_spike_in,
        "held_no_pinned_entrez_map": held_unmapped,
        "result_sha256": result_sha256,
    }


def generate(
    work: Path,
    root: Path = ROOT,
    *,
    fetcher: Fetcher | None = None,
    hub_revision: str = HUB_REVISION,
) -> dict[str, Any]:
    """Download pinned Bronze files at hub_revision, convert, and verify full DuckDB join."""
    require(not work.exists() and not work.is_symlink(), "occupied output directory")
    require(bool(HEX40_RE.fullmatch(hub_revision)), "invalid immutable Hub revision")
    _, manifest_sha = _load_manifest(root)
    hgnc_map, hgnc_sha = load_hgnc_map(root)
    download = fetcher if fetcher is not None else fetch_hub_object
    work.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work.parent) as scratch:
        scratch_dir = Path(scratch)
        counts_path = scratch_dir / COUNTS_FILENAME
        gsm_path = scratch_dir / GSM_FILENAME
        download(hub_revision, COUNTS_PATH, COUNTS_SIZE, COUNTS_SHA256, counts_path)
        download(hub_revision, GSM_PATH, GSM_SIZE, GSM_SHA256, gsm_path)
        verify_pinned_file(counts_path, COUNTS_SIZE, COUNTS_SHA256)
        verify_pinned_file(gsm_path, GSM_SIZE, GSM_SHA256)
        converted = convert_expression(
            counts_path,
            gsm_path,
            work,
            hgnc_map,
            source_sha256=COUNTS_SHA256,
        )
        stats = cast(dict[str, Any], converted["stats"])
        files = cast(dict[str, dict[str, Any]], converted["files"])
        require(
            stats["samples"] == EXPECTED_SAMPLES
            and stats["features"] == EXPECTED_FEATURES
            and stats["rows"] == EXPECTED_ROWS
            and stats["nonzero_rows"] == EXPECTED_NONZERO
            and stats["sum_raw_count"] == EXPECTED_SUM
            and stats["ercc_spike_ins"] == EXPECTED_ERCC
            and stats["mapped_hgnc_pinned"] == EXPECTED_MAPPED_HGNC
            and stats["matched_exact"] == EXPECTED_MATCHED_EXACT
            and stats["matched_zero_padded"] == EXPECTED_MATCHED_ZERO_PADDED
            and stats["negative_counts"] == 0,
            "converted VenomSeq counts differ from pinned expectations",
        )
        total_parquet_bytes = sum(int(files[name]["size_bytes"]) for name in TABLES)
        require(total_parquet_bytes <= MAX_RELEASE_BYTES, "Parquet outputs exceed 256 MiB bound")
        query = query_tables(
            (work / TABLES[0], work / TABLES[1], work / TABLES[2]),
            temporary=scratch_dir,
        )
        require(
            query["joined_rows"] == EXPECTED_ROWS
            and query["nonzero_rows"] == EXPECTED_NONZERO
            and query["sum_raw_count"] == EXPECTED_SUM
            and query["samples"] == EXPECTED_SAMPLES
            and query["features"] == EXPECTED_FEATURES
            and query["mapped_hgnc_pinned"] == EXPECTED_MAPPED_HGNC
            and query["ercc_spike_in"] == EXPECTED_ERCC,
            "DuckDB join verification failed pinned counts",
        )
    return {
        "hub_revision": hub_revision,
        "manifest_sha256": manifest_sha,
        "hgnc_registry_sha256": hgnc_sha,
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
        "plan", help="Emit deterministic offline expression Silver plan"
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
