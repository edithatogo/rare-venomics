"""Unit and negative tests for scripts/expression_silver.py."""

from __future__ import annotations

import gzip
import hashlib
import importlib
import importlib.util
import json
import sys
import tempfile
import unittest
import zlib
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import expression_silver as es  # noqa: E402

HAS_REAL_PARQUET = (
    importlib.util.find_spec("pyarrow") is not None
    and importlib.util.find_spec("duckdb") is not None
)


class _FakeType:
    def __init__(self, name: str) -> None:
        self.name = name
        self.num_fields = 0

    def field(self, _index: int) -> Any:
        raise IndexError("scalar type has no child fields")

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _FakeType) and self.name == other.name


class _FakeField:
    def __init__(
        self,
        name: str,
        field_type: _FakeType,
        nullable: bool = True,
        metadata: dict[bytes, bytes] | None = None,
    ) -> None:
        self.name = name
        self.type = field_type
        self.nullable = nullable
        self.metadata = metadata


class _FakeSchema:
    def __init__(
        self,
        fields: list[_FakeField],
        metadata: dict[bytes, bytes] | None = None,
    ) -> None:
        self._fields = list(fields)
        self.metadata = dict(metadata) if metadata else None

    def __len__(self) -> int:
        return len(self._fields)

    def field(self, key: int | str) -> _FakeField:
        if isinstance(key, int):
            return self._fields[key]
        for item in self._fields:
            if item.name == key:
                return item
        raise KeyError(key)


class _FakeArray:
    def __init__(self, values: list[Any], array_type: _FakeType) -> None:
        self.values = list(values)
        self.type = array_type


class _FakeTable:
    def __init__(self, rows: list[dict[str, Any]], schema: _FakeSchema) -> None:
        self._rows = list(rows)
        self.schema = schema

    def to_pylist(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._rows]


def _dump_table(table: _FakeTable, path: str | Path, compression: str = "zstd") -> None:
    if compression != "zstd":
        raise AssertionError(f"Unexpected compression: {compression}")
    meta = table.schema.metadata
    payload = {
        "fields": [
            {
                "name": table.schema.field(i).name,
                "type": table.schema.field(i).type.name,
                "nullable": table.schema.field(i).nullable,
            }
            for i in range(len(table.schema))
        ],
        "schema_meta": (
            {k.decode("latin1"): v.decode("latin1") for k, v in meta.items()} if meta else None
        ),
        "rows": table.to_pylist(),
    }
    Path(path).write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")


class _FakeParquetWriter:
    def __init__(self, path: str | Path, schema: _FakeSchema, compression: str = "zstd") -> None:
        if compression != "zstd":
            raise AssertionError(f"Unexpected compression: {compression}")
        self._path = Path(path)
        self._schema = schema
        self._rows: list[dict[str, Any]] = []

    def __enter__(self) -> _FakeParquetWriter:
        return self

    def __exit__(self, *_args: object) -> None:
        _dump_table(_FakeTable(self._rows, self._schema), self._path, compression="zstd")

    def write_batch(self, batch: _FakeTable) -> None:
        self._rows.extend(batch.to_pylist())


class _FakeParquetFile:
    """JSON-backed ParquetFile double used only when real pyarrow/duckdb are absent."""

    def __init__(self, path: str | Path) -> None:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        fields = [
            _FakeField(str(f["name"]), _FakeType(str(f["type"])), bool(f["nullable"]))
            for f in payload["fields"]
        ]
        raw_meta = payload.get("schema_meta")
        meta = (
            {str(k).encode("latin1"): str(v).encode("latin1") for k, v in raw_meta.items()}
            if raw_meta
            else None
        )
        self._rows: list[dict[str, Any]] = payload["rows"]
        self.schema_arrow = _FakeSchema(fields, meta)
        self.metadata = SimpleNamespace(metadata={b"ARROW:schema": b"1"})

    def __enter__(self) -> _FakeParquetFile:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class _FakeExpressionConnection:
    def __init__(self) -> None:
        self._views: dict[str, list[dict[str, Any]]] = {}

    def __enter__(self) -> _FakeExpressionConnection:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read_parquet(self, path: str) -> SimpleNamespace:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        rows: list[dict[str, Any]] = payload["rows"]
        return SimpleNamespace(create_view=lambda name: self._views.update({name: rows}))

    def _joined(self) -> list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]:
        samples = {
            (r["dataset_id"], r["sample_id"], r["source_column_label"]): r
            for r in self._views["sample_metadata"]
        }
        entities = {
            (r["dataset_id"], r["entrez_gene_id"]): r for r in self._views["feature_entity_map"]
        }
        out: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
        for f in self._views["features"]:
            sk = (f["dataset_id"], f["sample_id"], f["source_column_label"])
            ek = (f["dataset_id"], f["entrez_gene_id"])
            if sk in samples and ek in entities:
                out.append((f, samples[sk], entities[ek]))
        return out

    def execute(self, sql: str) -> SimpleNamespace:
        stripped = sql.strip()
        joined = self._joined()
        if stripped == es.JOIN_SUMMARY_SQL:
            nonzero = sum(1 for f, _, _ in joined if int(f["raw_count"]) > 0)
            total = sum(int(f["raw_count"]) for f, _, _ in joined)
            sample_ids = {f["sample_id"] for f, _, _ in joined}
            gene_ids = {f["entrez_gene_id"] for f, _, _ in joined}
            mapped = {
                f["entrez_gene_id"]
                for f, _, m in joined
                if m["mapping_status"] == "mapped_hgnc_pinned"
            }
            ercc = {
                f["entrez_gene_id"] for f, _, m in joined if m["mapping_status"] == "ercc_spike_in"
            }
            held = {
                f["entrez_gene_id"]
                for f, _, m in joined
                if m["mapping_status"] == "held_no_pinned_entrez_map"
            }
            row = (
                len(joined),
                nonzero,
                str(total),
                len(sample_ids),
                len(gene_ids),
                len(mapped),
                len(ercc),
                len(held),
            )
            return SimpleNamespace(fetchone=lambda: row)
        if stripped == es.JOIN_BY_SAMPLE_SQL:
            grouped: dict[str, list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]] = (
                defaultdict(list)
            )
            for triple in joined:
                grouped[str(triple[0]["sample_id"])].append(triple)
            rows: list[tuple[Any, ...]] = []
            for sample_id in sorted(grouped):
                items = grouped[sample_id]
                nonzero = sum(1 for f, _, _ in items if int(f["raw_count"]) > 0)
                total = sum(int(f["raw_count"]) for f, _, _ in items)
                digest = 0
                for f, s, m in items:
                    token = json.dumps(
                        [
                            f["entrez_gene_id"],
                            f["raw_count"],
                            m["mapping_status"],
                            s["gsm_accession"],
                        ],
                        separators=(",", ":"),
                    ).encode("utf-8")
                    digest ^= int.from_bytes(hashlib.sha256(token).digest()[:8], "big")
                rows.append((sample_id, len(items), nonzero, str(total), str(digest)))
            return SimpleNamespace(fetchall=lambda: rows)
        raise AssertionError(f"Unexpected SQL in fake DuckDB: {stripped}")


def _fake_parquet_bundle() -> tuple[SimpleNamespace, SimpleNamespace, SimpleNamespace]:
    def concat_arrays(arrays: list[_FakeArray]) -> _FakeArray:
        merged: list[Any] = []
        arr_type = arrays[0].type if arrays else _FakeType("unknown")
        for arr in arrays:
            merged.extend(arr.values)
        return _FakeArray(merged, arr_type)

    def record_batch(columns: list[_FakeArray], schema: _FakeSchema) -> _FakeTable:
        length = len(columns[0].values) if columns else 0
        rows = [
            {schema.field(col).name: columns[col].values[i] for col in range(len(schema))}
            for i in range(length)
        ]
        return _FakeTable(rows, schema)

    def read_table(path: str | Path) -> _FakeTable:
        pf = _FakeParquetFile(path)
        return _FakeTable(pf._rows, pf.schema_arrow)

    fake_pa = SimpleNamespace(
        string=lambda: _FakeType("string"),
        int64=lambda: _FakeType("int64"),
        field=_FakeField,
        schema=_FakeSchema,
        array=lambda values, type=None: _FakeArray(list(values), type or _FakeType("unknown")),
        concat_arrays=concat_arrays,
        record_batch=record_batch,
        Table=SimpleNamespace(from_pylist=lambda rows, schema: _FakeTable(rows, schema)),
    )
    fake_pq = SimpleNamespace(
        ParquetWriter=_FakeParquetWriter,
        ParquetFile=_FakeParquetFile,
        write_table=_dump_table,
        read_table=read_table,
    )
    fake_ddb = SimpleNamespace(connect=lambda config=None: _FakeExpressionConnection())
    return fake_pa, fake_pq, fake_ddb


def _make_gsm_block(
    accession: str,
    title: str,
    *,
    cell_line: str = "IMR-32",
    organism: str = "Homo sapiens",
    taxon_id: str = "9606",
    series: str = "GSE126575",
    treatment: str = "1",
    concentration: str | None = "0.0086132",
    time_post: str | None = "6",
    extra_lines: list[str] | None = None,
) -> str:
    lines = [
        f"^SAMPLE = {accession}",
        f"!Sample_title = {title}",
        f"!Sample_geo_accession = {accession}",
        f"!Sample_organism_ch1 = {organism}",
        f"!Sample_taxid_ch1 = {taxon_id}",
        f"!Sample_characteristics_ch1 = venom treatment: {treatment}",
    ]
    if concentration is not None:
        lines.append(f"!Sample_characteristics_ch1 = venom concentration (ug/ul): {concentration}")
    if time_post is not None:
        lines.append(f"!Sample_characteristics_ch1 = time post-treatment: {time_post}")
    lines.append(f"!Sample_characteristics_ch1 = cell line: {cell_line}")
    lines.append(f"!Sample_series_id = {series}")
    if extra_lines:
        lines.extend(extra_lines)
    return "\n".join(lines) + "\n"


def _write_counts_gz(path: Path, header: list[str], rows: list[list[str]]) -> str:
    def q(item: str) -> str:
        return f'"{item}"'

    lines = [",".join(q(h) for h in header)]
    for row in rows:
        lines.append(q(row[0]) + "," + ",".join(row[1:]))
    raw = ("\n".join(lines) + "\n").encode("utf-8")
    with gzip.open(path, "wb") as gz:
        gz.write(raw)
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestExpressionSilver(unittest.TestCase):
    def setUp(self) -> None:
        if not HAS_REAL_PARQUET:
            fake_pa, fake_pq, fake_ddb = _fake_parquet_bundle()
            patcher = patch.dict(
                sys.modules,
                {"pyarrow": fake_pa, "pyarrow.parquet": fake_pq, "duckdb": fake_ddb},
            )
            patcher.start()
            self.addCleanup(patcher.stop)
        self.hgnc = {
            "8085": es.HgncRecord(hgnc_id="HGNC:7133", symbol="KMT2D", entrez_id="8085"),
            "7403": es.HgncRecord(hgnc_id="HGNC:12637", symbol="KDM6A", entrez_id="7403"),
        }

    def test_offline_plan_cli_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out1 = Path(td) / "plan1.json"
            out2 = Path(td) / "plan2.json"
            with patch("urllib.request.urlopen", side_effect=AssertionError("network forbidden")):
                self.assertEqual(es.main(["plan", "--out", str(out1)]), 0)
                self.assertEqual(es.main(["plan", "--out", str(out2)]), 0)
            raw1 = out1.read_bytes()
            self.assertEqual(raw1, out2.read_bytes())
            payload = json.loads(raw1)
            self.assertEqual(payload["profile"], "expression_source_counts_v1")
            self.assertEqual(payload["count_unit"], "raw_read_counts")
            self.assertEqual(payload["scope"], "GSE126575")
            self.assertFalse(payload["participant_measurements"])
            self.assertFalse(payload["scientific_admission"])
            self.assertEqual(len(payload["pinned_hgnc_genes"]), 5)
            self.assertEqual(len(payload["sources"]), 2)
            with self.assertRaisesRegex(ValueError, "occupied"):
                es.main(["plan", "--out", str(out1)])
            self.assertEqual(out1.read_bytes(), raw1)
            link = Path(td) / "plan-link.json"
            link.symlink_to(out1)
            with self.assertRaisesRegex(ValueError, "occupied"):
                es.main(["plan", "--out", str(link)])

    def test_gsm_matcher_exact_and_zero_padded(self) -> None:
        text = _make_gsm_block("GSM1001", "V1A01", concentration="0.5", time_post="6")
        text += _make_gsm_block(
            "GSM1002", "V1A10", treatment="Water", concentration=None, time_post="24"
        )
        text += _make_gsm_block(
            "GSM1003", "V2H09", treatment="Untreated", concentration=None, time_post="36"
        )
        records = es.parse_gsm_brief(text)
        matched = es.match_gsm_to_columns(["V1A1", "V1A10", "V2H9"], records)
        by_id = {m.record.sample_id: m for m in matched}
        self.assertEqual(by_id["V1A01"].linkage_status, "matched_zero_padded")
        self.assertEqual(by_id["V1A01"].source_column_label, "V1A1")
        self.assertEqual(by_id["V1A10"].linkage_status, "matched_exact")
        self.assertEqual(by_id["V2H09"].linkage_status, "matched_zero_padded")
        self.assertIsNone(by_id["V1A10"].record.concentration_literal)

    def test_gsm_matcher_rejects_collisions_and_unmatched(self) -> None:
        dup_gsm = _make_gsm_block("GSM1001", "V1A01") + _make_gsm_block("GSM1002", "V1A1")
        records = es.parse_gsm_brief(dup_gsm)
        with self.assertRaisesRegex(ValueError, "ambiguous normalized GSM"):
            es.match_gsm_to_columns(["V1A01", "V1A1"], records)

        one_gsm = es.parse_gsm_brief(_make_gsm_block("GSM1001", "V1A01"))
        with self.assertRaisesRegex(ValueError, "unmatched source column"):
            es.match_gsm_to_columns(["V1A02"], one_gsm)

        two_gsm = es.parse_gsm_brief(
            _make_gsm_block("GSM1001", "V1A01") + _make_gsm_block("GSM1002", "V1B01")
        )
        with self.assertRaisesRegex(ValueError, "ambiguous normalized source column"):
            es.match_gsm_to_columns(["V1A1", "V1A01"], two_gsm)

        with self.assertRaisesRegex(ValueError, "column count"):
            es.match_gsm_to_columns(["V1A1"], two_gsm)

    def test_parse_gsm_rejects_unexpected_cell_line_taxid_organism(self) -> None:
        for kwargs, msg in (
            ({"cell_line": "HEK293"}, "cell line"),
            ({"taxon_id": "10090"}, "taxon_id"),
            ({"organism": "Mus musculus"}, "organism"),
            ({"series": "GSE999999"}, "series ID"),
            ({"treatment": ""}, "venom treatment"),
        ):
            with self.subTest(kwargs=kwargs):
                block = _make_gsm_block("GSM1001", "V1A01", **kwargs)
                with self.assertRaisesRegex(ValueError, msg):
                    es.parse_gsm_brief(block)

    def test_convert_and_duckdb_join_synthetic_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gsm_path = root / "gsm.txt"
            gsm_path.write_text(
                _make_gsm_block("GSM1001", "V1A01", concentration="0.25", time_post="6")
                + _make_gsm_block(
                    "GSM1002", "V1A10", treatment="Water", concentration=None, time_post="24"
                ),
                encoding="utf-8",
            )
            counts_path = root / "counts.csv.gz"
            src_sha = _write_counts_gz(
                counts_path,
                ["", "V1A10", "V1A1"],
                [
                    ["8085", "5", "0"],
                    ["ERCC-00002", "10", "2"],
                    ["100287102", "0", "7"],
                    ["7403", "3", "1"],
                ],
            )
            out_dir = root / "out"
            result = es.convert_expression(
                counts_path,
                gsm_path,
                out_dir,
                self.hgnc,
                source_sha256=src_sha,
            )
            stats = result["stats"]
            self.assertEqual(stats["samples"], 2)
            self.assertEqual(stats["features"], 4)
            self.assertEqual(stats["rows"], 8)
            self.assertEqual(stats["nonzero_rows"], 6)
            self.assertEqual(stats["sum_raw_count"], 28)
            self.assertEqual(stats["ercc_spike_ins"], 1)
            self.assertEqual(stats["mapped_hgnc_pinned"], 2)
            self.assertEqual(stats["held_no_pinned_entrez_map"], 1)
            self.assertEqual(stats["matched_exact"], 1)
            self.assertEqual(stats["matched_zero_padded"], 1)
            self.assertFalse(stats["participant_measurements"])
            self.assertFalse(stats["scientific_admission"])

            query = es.query_tables(
                (out_dir / es.TABLES[0], out_dir / es.TABLES[1], out_dir / es.TABLES[2]),
                temporary=root,
            )
            self.assertEqual(query["joined_rows"], 8)
            self.assertEqual(query["nonzero_rows"], 6)
            self.assertEqual(query["sum_raw_count"], 28)
            self.assertEqual(query["samples"], 2)
            self.assertEqual(query["features"], 4)
            self.assertEqual(query["mapped_hgnc_pinned"], 2)
            self.assertEqual(query["ercc_spike_in"], 1)
            self.assertEqual(query["held_no_pinned_entrez_map"], 1)

            # Verify deterministic sort order in features.parquet
            pa, pq = es._arrow_modules()
            features = pq.read_table(out_dir / es.TABLES[0]).to_pylist()
            keys = [(r["sample_id"], r["entrez_gene_id"]) for r in features]
            self.assertEqual(keys, sorted(keys))
            self.assertEqual(
                pa.int64(), pq.read_table(out_dir / es.TABLES[0]).schema.field("raw_count").type
            )

            # Verify receive_public validates all 7 objects and rejects wrong count/hash
            raw_files = {name: (out_dir / name).read_bytes() for name in es.TABLES}
            for extra in ("NOTICE.md", "normalization.json", "manifest.json", "provenance.json"):
                raw_files[extra] = extra.encode("utf-8")
            payloads = [
                SimpleNamespace(
                    path_in_repo=f"silver/expression/gse126575_venomseq/{'a' * 64}/{name}",
                    size_bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                )
                for name, data in raw_files.items()
            ]

            def fake_fetch(_rev: str, path_in_repo: str, _size: int, _sha: str, dest: Path) -> None:
                dest.write_bytes(raw_files[Path(path_in_repo).name])

            remote_q = es.receive_public(
                payloads, "b" * 40, root / "recv", root=es.ROOT, fetcher=fake_fetch
            )
            self.assertEqual(remote_q, query)

            # Corrupt remote object fails hash verification
            def bad_fetch(_rev: str, path_in_repo: str, _size: int, _sha: str, dest: Path) -> None:
                data = raw_files[Path(path_in_repo).name]
                if path_in_repo.endswith("NOTICE.md"):
                    data = b"TAMPERED!"
                dest.write_bytes(data)

            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                es.receive_public(
                    payloads, "b" * 40, root / "recv-bad", root=es.ROOT, fetcher=bad_fetch
                )

    def test_convert_rejects_negative_count_corrupt_gzip_and_expanded_bound(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gsm_path = root / "gsm.txt"
            gsm_path.write_text(_make_gsm_block("GSM1001", "V1A01"), encoding="utf-8")

            neg_path = root / "neg.csv.gz"
            neg_sha = _write_counts_gz(neg_path, ["", "V1A1"], [["8085", "-1"]])
            with self.assertRaisesRegex(ValueError, "invalid count"):
                es.convert_expression(
                    neg_path, gsm_path, root / "out-neg", self.hgnc, source_sha256=neg_sha
                )
            self.assertFalse((root / "out-neg").exists())

            bad_gene_path = root / "badgene.csv.gz"
            bg_sha = _write_counts_gz(bad_gene_path, ["", "V1A1"], [["KMT2D", "1"]])
            with self.assertRaisesRegex(ValueError, "unexpected gene ID"):
                es.convert_expression(
                    bad_gene_path, gsm_path, root / "out-bg", self.hgnc, source_sha256=bg_sha
                )
            self.assertFalse((root / "out-bg").exists())

            corrupt_path = root / "corrupt.csv.gz"
            corrupt_path.write_bytes(b"\x1f\x8b\x08\x00not-valid-gzip")
            with self.assertRaises((OSError, zlib.error)):
                es.convert_expression(
                    corrupt_path,
                    gsm_path,
                    root / "out-corrupt",
                    self.hgnc,
                    source_sha256=hashlib.sha256(corrupt_path.read_bytes()).hexdigest(),
                )
            self.assertFalse((root / "out-corrupt").exists())

            small_path = root / "small.csv.gz"
            sm_sha = _write_counts_gz(small_path, ["", "V1A1"], [["8085", "42"]])
            with self.assertRaisesRegex(ValueError, "exceeded size bound"):
                es.convert_expression(
                    small_path,
                    gsm_path,
                    root / "out-bound",
                    self.hgnc,
                    source_sha256=sm_sha,
                    max_expanded_bytes=5,
                )
            self.assertFalse((root / "out-bound").exists())

            gsm_link = root / "gsm-link.txt"
            gsm_link.symlink_to(gsm_path)
            with self.assertRaisesRegex(ValueError, "symlinked GSM brief"):
                es.convert_expression(
                    small_path, gsm_link, root / "out-gsm-link", self.hgnc, source_sha256=sm_sha
                )
            self.assertFalse((root / "out-gsm-link").exists())

            with (
                patch.object(es, "MAX_GSM_BYTES", 10),
                self.assertRaisesRegex(ValueError, "GSM brief exceeded size bound"),
            ):
                es.convert_expression(
                    small_path, gsm_path, root / "out-gsm-big", self.hgnc, source_sha256=sm_sha
                )
            self.assertFalse((root / "out-gsm-big").exists())

            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                es.verify_pinned_file(small_path, small_path.stat().st_size, "0" * 64)

    def test_load_hgnc_map_filters_and_rejects_duplicate_keys(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            reg_path = root / es.HGNC_REGISTRY
            reg_path.parent.mkdir(parents=True)
            reg_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "records": [
                            {
                                "entrez_id": "8085",
                                "hgnc_id": "HGNC:7133",
                                "symbol": "KMT2D",
                                "status": "Approved",
                                "in_withdrawn_source": False,
                            },
                            {
                                "entrez_id": "1001",
                                "hgnc_id": "HGNC:1",
                                "symbol": "OLD1",
                                "status": "Withdrawn",
                                "in_withdrawn_source": False,
                            },
                            {
                                "entrez_id": "1002",
                                "hgnc_id": "HGNC:2",
                                "symbol": "OLD2",
                                "status": "Approved",
                                "in_withdrawn_source": True,
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            mapping, _ = es.load_hgnc_map(root)
            self.assertEqual(list(mapping), ["8085"])

            reg_path.write_text(
                '{"schema_version": 1, "schema_version": 1, "records": []}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                es.load_hgnc_map(root)

            reg_path.write_text(
                '{"schema_version": 1, "records": [{"entrez_id": "8085", "entrez_id": "7403"}]}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                es.load_hgnc_map(root)

    def test_load_manifest_rejects_duplicates_and_bad_schema(self) -> None:
        base_manifest = {
            "schema_version": 1,
            "repo_id": es.HUB_REPOSITORY,
            "release_id": es.RELEASE_ID,
            "objects": [
                {
                    "path_in_repo": es.COUNTS_PATH,
                    "size_bytes": es.COUNTS_SIZE,
                    "sha256": es.COUNTS_SHA256,
                },
                {
                    "path_in_repo": es.GSM_PATH,
                    "size_bytes": es.GSM_SIZE,
                    "sha256": es.GSM_SHA256,
                },
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest_path = root / es.RELEASE_MANIFEST
            manifest_path.parent.mkdir(parents=True)

            manifest_path.write_text(
                '{"schema_version": 1, "schema_version": 1, "objects": []}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                es._load_manifest(root)

            for bad_schema in (2, True):
                with self.subTest(schema_version=bad_schema):
                    manifest_path.write_text(
                        json.dumps({**base_manifest, "schema_version": bad_schema}),
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(ValueError, "schema"):
                        es._load_manifest(root)

            dup_objects = [*base_manifest["objects"], base_manifest["objects"][0]]
            manifest_path.write_text(
                json.dumps({**base_manifest, "objects": dup_objects}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate manifest path_in_repo"):
                es._load_manifest(root)

    def test_receive_public_rejects_invalid_size_or_sha256(self) -> None:
        names = (*es.TABLES, "NOTICE.md", "normalization.json", "manifest.json", "provenance.json")
        base_payloads = [
            SimpleNamespace(
                path_in_repo=f"silver/expression/gse126575_venomseq/{'a' * 64}/{name}",
                size_bytes=10,
                sha256="a" * 64,
            )
            for name in names
        ]

        def fail_fetch(_rev: str, _path: str, _size: int, _sha: str, _dest: Path) -> None:
            raise AssertionError("fetcher must not be called")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for label, override in (
                ("zero-size", {"size_bytes": 0}),
                ("neg-size", {"size_bytes": -5}),
                ("bool-size", {"size_bytes": True}),
                ("short-sha", {"sha256": "abc"}),
                ("upper-sha", {"sha256": "A" * 64}),
            ):
                with self.subTest(case=label):
                    bad = list(base_payloads)
                    bad[0] = SimpleNamespace(**{**vars(base_payloads[0]), **override})
                    with self.assertRaisesRegex(ValueError, "invalid remote object"):
                        es.receive_public(
                            bad,
                            "b" * 40,
                            root / label,
                            root=es.ROOT,
                            fetcher=fail_fetch,
                        )

    def test_generate_verifies_hash_before_parsing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            def mismatch_fetch(_rev: str, _path: str, size: int, _sha: str, dest: Path) -> None:
                dest.write_bytes(b"x" * size)

            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                es.generate(root / "work", root=es.ROOT, fetcher=mismatch_fetch)
            self.assertFalse((root / "work").exists())

    def test_hub_resolve_url_rejects_traversal(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid immutable Hub revision"):
            es.hub_resolve_url("main", es.COUNTS_PATH)
        with self.assertRaisesRegex(ValueError, "invalid repository path"):
            es.hub_resolve_url("a" * 40, "../secret")
        url = es.hub_resolve_url("a" * 40, es.COUNTS_PATH)
        self.assertTrue(url.startswith("https://huggingface.co/datasets/"))

    def test_download_once_and_fetch_hub_object_retries(self) -> None:
        import io
        from http.client import IncompleteRead
        from unittest import mock

        payload = b"hello world"
        sha = hashlib.sha256(payload).hexdigest()

        class FakeResponse:
            def __init__(
                self,
                body: bytes,
                *,
                scheme_url: str = "https://hf.co/x",
                status: int = 200,
                cl: str | None = None,
                ce: str = "identity",
            ) -> None:
                self._buf = io.BytesIO(body)
                self._url = scheme_url
                self.status = status
                self.headers = {
                    "Content-Length": cl if cl is not None else str(len(body)),
                    "Content-Encoding": ce,
                }

            def geturl(self) -> str:
                return self._url

            def read(self, n: int = -1) -> bytes:
                return self._buf.read(n)

            def __enter__(self) -> FakeResponse:
                return self

            def __exit__(self, *_args: object) -> None:
                return None

        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "obj.bin"
            with mock.patch("urllib.request.urlopen", return_value=FakeResponse(payload)):
                es._download_once("a" * 40, es.COUNTS_PATH, len(payload), sha, dest)
            self.assertEqual(dest.read_bytes(), payload)

            bad_dest = Path(td) / "bad.bin"
            with mock.patch("urllib.request.urlopen", return_value=FakeResponse(b"wrong-bytes")):
                with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                    es._download_once("a" * 40, es.COUNTS_PATH, len(payload), sha, bad_dest)
            self.assertFalse(bad_dest.exists())

            short_dest = Path(td) / "short.bin"
            with mock.patch(
                "urllib.request.urlopen",
                return_value=FakeResponse(b"short", cl=str(len(payload))),
            ):
                with self.assertRaises(IncompleteRead):
                    es._download_once("a" * 40, es.COUNTS_PATH, len(payload), sha, short_dest)
            self.assertFalse(short_dest.exists())

            http_dest = Path(td) / "http.bin"
            with mock.patch(
                "urllib.request.urlopen",
                return_value=FakeResponse(payload, scheme_url="http://hf.co/x"),
            ):
                with self.assertRaisesRegex(ValueError, "non-HTTPS"):
                    es._download_once("a" * 40, es.COUNTS_PATH, len(payload), sha, http_dest)

            retry_dest = Path(td) / "retry.bin"
            with (
                mock.patch.object(
                    es,
                    "_download_once",
                    side_effect=[OSError("transient"), None],
                ) as dl,
                mock.patch("time.sleep") as sleep_mock,
            ):
                es.fetch_hub_object("a" * 40, es.COUNTS_PATH, len(payload), sha, retry_dest)
            self.assertEqual(dl.call_count, 2)
            sleep_mock.assert_called_once_with(1)

            fail_dest = Path(td) / "fail.bin"
            with (
                mock.patch.object(es, "_download_once", side_effect=OSError("down")) as dl2,
                mock.patch("time.sleep"),
                self.assertRaises(OSError),
            ):
                es.fetch_hub_object("a" * 40, es.COUNTS_PATH, len(payload), sha, fail_dest)
            self.assertEqual(dl2.call_count, 3)

    def test_generate_success_path_with_mocked_conversion_and_query(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "work"
            fake_stats = {
                "samples": es.EXPECTED_SAMPLES,
                "features": es.EXPECTED_FEATURES,
                "rows": es.EXPECTED_ROWS,
                "nonzero_rows": es.EXPECTED_NONZERO,
                "sum_raw_count": es.EXPECTED_SUM,
                "ercc_spike_ins": es.EXPECTED_ERCC,
                "mapped_hgnc_pinned": es.EXPECTED_MAPPED_HGNC,
                "matched_exact": es.EXPECTED_MATCHED_EXACT,
                "matched_zero_padded": es.EXPECTED_MATCHED_ZERO_PADDED,
                "negative_counts": 0,
            }
            fake_files = {name: {"size_bytes": 10, "sha256": "a" * 64} for name in es.TABLES}
            fake_query = {
                "joined_rows": es.EXPECTED_ROWS,
                "nonzero_rows": es.EXPECTED_NONZERO,
                "sum_raw_count": es.EXPECTED_SUM,
                "samples": es.EXPECTED_SAMPLES,
                "features": es.EXPECTED_FEATURES,
                "mapped_hgnc_pinned": es.EXPECTED_MAPPED_HGNC,
                "ercc_spike_in": es.EXPECTED_ERCC,
                "result_sha256": "b" * 64,
            }

            def fake_fetch(_rev: str, _path: str, size: int, _sha: str, dest: Path) -> None:
                dest.write_bytes(b"x" * size)

            with (
                mock.patch.object(es, "verify_pinned_file"),
                mock.patch.object(
                    es,
                    "convert_expression",
                    return_value={"stats": fake_stats, "files": fake_files},
                ),
                mock.patch.object(es, "query_tables", return_value=fake_query),
            ):
                result = es.generate(work, root=es.ROOT, fetcher=fake_fetch)
            self.assertEqual(result["query"], fake_query)
            self.assertEqual(result["stats"], fake_stats)
            self.assertEqual(result["hub_revision"], es.HUB_REVISION)


if __name__ == "__main__":
    unittest.main()
