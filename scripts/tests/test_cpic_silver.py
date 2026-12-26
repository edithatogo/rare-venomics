"""Unit tests for offline planning, safe XLSX parsing, Parquet building, and DuckDB checks."""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import io
import json
import socket
import sys
import tempfile
import unittest
import warnings
import zipfile
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cpic_silver as cs  # noqa: E402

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

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, _FakeField)
            and self.name == other.name
            and self.type == other.type
            and self.nullable == other.nullable
            and (self.metadata or None) == (other.metadata or None)
        )


class _FakeSchema:
    def __init__(
        self,
        fields: list[_FakeField],
        metadata: dict[bytes, bytes] | None = None,
    ) -> None:
        self._fields = list(fields)
        self.metadata = dict(metadata) if metadata else None

    def __iter__(self) -> Any:
        return iter(self._fields)

    def __len__(self) -> int:
        return len(self._fields)

    def field(self, key: int | str) -> _FakeField:
        if isinstance(key, int):
            return self._fields[key]
        for item in self._fields:
            if item.name == key:
                return item
        raise KeyError(key)

    def replace_schema_metadata(self, metadata: dict[bytes, bytes] | None = None) -> _FakeSchema:
        return _FakeSchema(self._fields, metadata)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, _FakeSchema)
            and self._fields == other._fields
            and (self.metadata or None) == (other.metadata or None)
        )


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

    def replace_schema_metadata(self, metadata: dict[bytes, bytes] | None = None) -> _FakeTable:
        return _FakeTable(self._rows, self.schema.replace_schema_metadata(metadata))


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


class _FakeCpicConnection:
    def __init__(self) -> None:
        self._views: dict[str, list[dict[str, Any]]] = {}

    def __enter__(self) -> _FakeCpicConnection:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read_parquet(self, path: str) -> SimpleNamespace:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        rows: list[dict[str, Any]] = payload["rows"]
        return SimpleNamespace(create_view=lambda name: self._views.update({name: rows}))

    def execute(self, sql: str) -> SimpleNamespace:
        stripped = sql.strip()
        if stripped.startswith("SELECT COUNT(*) FROM "):
            table_name = stripped.removeprefix("SELECT COUNT(*) FROM ")
            return SimpleNamespace(fetchone=lambda: (len(self._views[table_name]),))
        if stripped == cs.VERIFY_QUERY:
            meta_by_key = {
                (r["dataset_id"], r["edition"], r["gene_symbol"], r["source_sha256"]): r
                for r in self._views["sample_metadata"]
            }
            map_by_key = {
                (r["dataset_id"], r["gene_symbol"]): r for r in self._views["feature_entity_map"]
            }
            grouped: dict[tuple[str, str, str, int, str], list[tuple[dict[str, Any], Any]]] = (
                defaultdict(list)
            )
            for feat in self._views["features"]:
                mk = (
                    feat["dataset_id"],
                    feat["edition"],
                    feat["gene_symbol"],
                    feat["source_sha256"],
                )
                ek = (feat["dataset_id"], feat["gene_symbol"])
                if mk not in meta_by_key or ek not in map_by_key:
                    continue
                srow = meta_by_key[mk]
                mrow = map_by_key[ek]
                gkey = (
                    str(srow["edition"]),
                    str(srow["gene_symbol"]),
                    str(srow["source_sha256"]),
                    int(srow["row_count"]),
                    str(mrow["mapping_status"]),
                )
                grouped[gkey].append((feat, mrow))
            results: list[tuple[Any, ...]] = []
            for gkey in sorted(grouped):
                edition, gene, sha, row_count, mapping_status = gkey
                items = grouped[gkey]
                non_null_act = sum(1 for f, _ in items if f["activity_score_literal"] is not None)
                non_null_pheno = sum(1 for f, _ in items if f["phenotype_summary"] is not None)
                non_null_ehr = sum(1 for f, _ in items if f["ehr_priority_notation"] is not None)
                checksum = 0
                for f, m in items:
                    row_json = json.dumps(
                        [
                            f["dataset_id"],
                            f["edition"],
                            f["gene_symbol"],
                            f["diplotype"],
                            f["activity_score_literal"],
                            f["phenotype_summary"],
                            f["ehr_priority_notation"],
                            f["source_sha256"],
                            f["source_row_index"],
                            m["entity_id"],
                            m["mapping_status"],
                        ],
                        separators=(",", ":"),
                    ).encode("utf-8")
                    checksum ^= int.from_bytes(hashlib.sha256(row_json).digest()[:8], "big")
                results.append(
                    (
                        edition,
                        gene,
                        sha,
                        row_count,
                        len(items),
                        non_null_act,
                        non_null_pheno,
                        non_null_ehr,
                        mapping_status,
                        str(checksum),
                    )
                )
            return SimpleNamespace(fetchall=lambda: results)
        raise AssertionError(f"Unexpected SQL in fake DuckDB: {stripped}")


def _fake_parquet_bundle() -> tuple[SimpleNamespace, SimpleNamespace, SimpleNamespace]:
    def make_table(mapping: dict[str, _FakeArray]) -> _FakeTable:
        names = list(mapping)
        length = len(mapping[names[0]].values) if names else 0
        fields = [_FakeField(name, mapping[name].type, True) for name in names]
        rows = [{name: mapping[name].values[i] for name in names} for i in range(length)]
        return _FakeTable(rows, _FakeSchema(fields))

    def write_table(table: _FakeTable, path: str | Path, compression: str = "zstd") -> None:
        if compression != "zstd":
            raise AssertionError(f"Unexpected compression: {compression}")
        meta = table.schema.metadata
        payload = {
            "fields": [
                {"name": f.name, "type": f.type.name, "nullable": f.nullable} for f in table.schema
            ],
            "schema_meta": (
                {k.decode("latin1"): v.decode("latin1") for k, v in meta.items()} if meta else None
            ),
            "rows": table.to_pylist(),
        }
        Path(path).write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")

    def read_table(path: str | Path) -> _FakeTable:
        pf = _FakeParquetFile(path)
        return _FakeTable(pf._rows, pf.schema_arrow)

    fake_pa = SimpleNamespace(
        string=lambda: _FakeType("string"),
        int64=lambda: _FakeType("int64"),
        field=_FakeField,
        schema=_FakeSchema,
        array=lambda values, type=None: _FakeArray(list(values), type or _FakeType("unknown")),
        table=make_table,
        Table=SimpleNamespace(from_pylist=lambda rows, schema: _FakeTable(rows, schema)),
    )
    fake_pq = SimpleNamespace(
        write_table=write_table,
        read_table=read_table,
        ParquetFile=_FakeParquetFile,
    )
    fake_pa.parquet = fake_pq
    fake_ddb = SimpleNamespace(connect=lambda config=None: _FakeCpicConnection())
    return fake_pa, fake_pq, fake_ddb


NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"


def _xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def _make_xlsx(
    rows: list[tuple[int, dict[str, tuple[str, str]]]],
    *,
    mode: str = "shared",
    sheet_name: str = "Diplotypes",
    rich_text: bool = False,
    sheet_target: str = "worksheets/sheet1.xml",
    extra_entries: dict[str, bytes] | None = None,
    raw_sheet_override: bytes | None = None,
    raw_workbook_override: bytes | None = None,
    symlink_name: str | None = None,
    duplicate_name: str | None = None,
    bad_shared_idx: bool = False,
    formula_cell: bool = False,
    error_cell: bool = False,
    bad_cell_ref: str | None = None,
) -> bytes:
    """Build a minimal valid (or deliberately malformed) XLSX zip in memory."""
    shared: list[str] = []
    shared_index: dict[str, int] = {}

    def intern(value: str) -> int:
        if value not in shared_index:
            shared_index[value] = len(shared)
            shared.append(value)
        return shared_index[value]

    row_xml_parts: list[str] = []
    for row_num, cells in rows:
        cell_parts: list[str] = []
        for col, (ctype, value) in cells.items():
            ref = (
                bad_cell_ref
                if (bad_cell_ref and row_num == 2 and col == "A")
                else f"{col}{row_num}"
            )
            if formula_cell and row_num == 2 and col == "B":
                cell_parts.append(f'<c r="{ref}"><f>1+1</f><v>2</v></c>')
            elif error_cell and row_num == 2 and col == "B":
                cell_parts.append(f'<c r="{ref}" t="e"><v>#VALUE!</v></c>')
            elif ctype == "inline" or mode == "inline":
                escaped = _xml_escape(value)
                cell_parts.append(f'<c r="{ref}" t="inlineStr"><is><t>{escaped}</t></is></c>')
            elif ctype == "raw":
                cell_parts.append(f'<c r="{ref}"><v>{_xml_escape(value)}</v></c>')
            elif ctype == "str":
                cell_parts.append(f'<c r="{ref}" t="str"><v>{_xml_escape(value)}</v></c>')
            else:
                idx = 9999 if (bad_shared_idx and row_num == 2 and col == "A") else intern(value)
                cell_parts.append(f'<c r="{ref}" t="s"><v>{idx}</v></c>')
        row_xml_parts.append(f'<row r="{row_num}">{"".join(cell_parts)}</row>')

    sheet_xml = (
        raw_sheet_override
        or (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<worksheet xmlns="{NS_MAIN}"><sheetData>{"".join(row_xml_parts)}</sheetData></worksheet>'
        ).encode()
    )

    workbook_xml = (
        raw_workbook_override
        or (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<workbook xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">'
            f'<sheets><sheet name="{_xml_escape(sheet_name)}" r:id="rId1" sheetId="1"/></sheets>'
            f"</workbook>"
        ).encode()
    )

    rels_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<Relationships xmlns="{NS_PKG_REL}">'
        f'<Relationship Id="rId1" Target="{_xml_escape(sheet_target)}" '
        f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"/>'
        f"</Relationships>"
    ).encode()

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", rels_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
        if shared:
            si_parts: list[str] = []
            for text in shared:
                if rich_text and len(text) > 1:
                    first, rest = _xml_escape(text[:1]), _xml_escape(text[1:])
                    si_parts.append(f"<si><r><t>{first}</t></r><r><t>{rest}</t></r></si>")
                else:
                    si_parts.append(f"<si><t>{_xml_escape(text)}</t></si>")
            ss_xml = (
                f'<?xml version="1.0" encoding="UTF-8"?>'
                f'<sst xmlns="{NS_MAIN}">{"".join(si_parts)}</sst>'
            ).encode()
            zf.writestr("xl/sharedStrings.xml", ss_xml)
        if extra_entries:
            for name, content in extra_entries.items():
                zf.writestr(name, content)
        if symlink_name:
            info = zipfile.ZipInfo(symlink_name)
            info.external_attr = 0o120777 << 16
            zf.writestr(info, b"xl/workbook.xml")
        if duplicate_name:
            zf.writestr(duplicate_name, b"<x/>")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                zf.writestr(duplicate_name, b"<x/>")
    return buf.getvalue()


def _hdr(gene: str) -> dict[str, tuple[str, str]]:
    return {
        "A": ("s", f"{gene} Diplotype"),
        "B": ("s", "Activity Score"),
        "C": ("s", "Coded Diplotype/Phenotype Summary"),
        "D": ("s", "EHR Priority Notation"),
    }


def _row(
    diplotype: str,
    activity: str = "n/a",
    phenotype: str = "Normal",
    ehr: str = "Normal/Routine/ Low Risk",
) -> dict[str, tuple[str, str]]:
    return {
        "A": ("s", diplotype),
        "B": ("s", activity),
        "C": ("s", phenotype),
        "D": ("s", ehr),
    }


class TestCpicSilverPlan(unittest.TestCase):
    def test_build_plan_offline_real_repo(self) -> None:
        with (
            patch.object(socket, "create_connection", side_effect=AssertionError("network used")),
            tempfile.TemporaryDirectory() as tmp,
        ):
            out = Path(tmp) / "plan.json"
            rc = cs.main(["plan", "--out", str(out)])
            self.assertEqual(rc, 0)
            plan = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(plan["schema"], "pgx_diplotype_reference_v1")
            self.assertEqual(plan["dataset_id"], "cpic_diplotypes")
            self.assertEqual(plan["hub_revision"], cs.HUB_REVISION)
            self.assertEqual(plan["gene_drug_pairs_status"], "held_no_gene_drug_table")
            self.assertIs(plan["scientific_admission"], False)
            self.assertIs(plan["participant_measurements"], False)
            self.assertEqual(plan["source_count"], 32)
            self.assertEqual(plan["gene_count"], 16)
            self.assertEqual(plan["editions"], ["2026-10-26", "2026-12-11"])
            self.assertEqual(len(plan["inputs"]), 32)
            self.assertEqual(plan["hgnc_registry"]["pinned_gene_count"], 5)
            self.assertTrue(
                all(row["mapping_status"] == "held_unpinned_hgnc_gene" for row in plan["inputs"])
            )
            self.assertTrue(all(row["hgnc_entity_id"] is None for row in plan["inputs"]))
            # Determinism: same bytes on second path.
            out2 = Path(tmp) / "plan2.json"
            self.assertEqual(cs.main(["plan", "--out", str(out2)]), 0)
            self.assertEqual(out.read_bytes(), out2.read_bytes())
            # Refuses overwrite.
            with self.assertRaises(SystemExit):
                cs.main(["plan", "--out", str(out)])


class TestCpicWorkbookParsing(unittest.TestCase):
    def test_shared_rich_inline_and_trailing_blanks(self) -> None:
        shared_bytes = _make_xlsx(
            [
                (1, _hdr("CYP2D6")),
                (2, _row("*1/*1", "2.0", "Normal Metabolizer", "Normal/Routine/ Low Risk")),
                (3, {"A": ("s", "*1/*2"), "B": ("s", "≥3.0"), "C": ("s", ""), "D": ("s", "none")}),
                (4, {"A": ("s", ""), "B": ("s", "")}),
            ],
            mode="shared",
            rich_text=True,
        )
        rows = cs.parse_workbook(shared_bytes, "CYP2D6")
        self.assertEqual(
            rows,
            [
                (2, "*1/*1", "2.0", "Normal Metabolizer", "Normal/Routine/ Low Risk"),
                (3, "*1/*2", "≥3.0", None, "none"),
            ],
        )

        inline_bytes = _make_xlsx(
            [
                (1, _hdr("MT-RNR1")),
                (2, _row("m.1555A>G", "n/a", "Increased Risk", "Priority/High Risk")),
            ],
            mode="inline",
        )
        self.assertEqual(
            cs.parse_workbook(inline_bytes, "MT-RNR1"),
            [(2, "m.1555A>G", "n/a", "Increased Risk", "Priority/High Risk")],
        )

    def test_rejects_malformed_and_unsafe_workbooks(self) -> None:
        base_rows = [(1, _hdr("TPMT")), (2, _row("*1/*1"))]
        cases: dict[str, bytes] = {
            "empty": b"",
            "oversized": b"x" * (cs.MAX_WORKBOOK_BYTES + 1),
            "non_empty_col_e": _make_xlsx(
                [(1, _hdr("TPMT")), (2, {**_row("*1/*1"), "E": ("s", "extra")})]
            ),
            "bad_header_tail": _make_xlsx(
                [
                    (
                        1,
                        {
                            "A": ("s", "TPMT Diplotype"),
                            "B": ("s", "Wrong"),
                            "C": ("s", "Coded Diplotype/Phenotype Summary"),
                            "D": ("s", "EHR Priority Notation"),
                        },
                    ),
                    (2, _row("*1/*1")),
                ]
            ),
            "wrong_gene_header": _make_xlsx([(1, _hdr("NUDT15")), (2, _row("*1/*1"))]),
            "wrong_sheet_name": _make_xlsx(base_rows, sheet_name="Notes"),
            "internal_blank": _make_xlsx(
                [(1, _hdr("TPMT")), (2, _row("*1/*1")), (3, {}), (4, _row("*1/*2"))]
            ),
            "blank_diplotype": _make_xlsx([(1, _hdr("TPMT")), (2, _row("   "))]),
            "duplicate_diplotype": _make_xlsx(
                [(1, _hdr("TPMT")), (2, _row("*1/*1")), (3, _row("*1/*1"))]
            ),
            "formula_cell": _make_xlsx(base_rows, formula_cell=True),
            "error_cell": _make_xlsx(base_rows, error_cell=True),
            "bad_shared_idx": _make_xlsx(base_rows, bad_shared_idx=True),
            "bad_cell_ref_row": _make_xlsx(base_rows, bad_cell_ref="A9"),
            "doctype_xml": _make_xlsx(
                base_rows,
                raw_sheet_override=b'<?xml version="1.0"?><!DOCTYPE x><worksheet/>',
            ),
            "entity_xml": _make_xlsx(
                base_rows,
                raw_workbook_override=b'<?xml version="1.0"?><!ENTITY a "b"><workbook/>',
            ),
            "null_bytes_xml": _make_xlsx(
                base_rows,
                raw_sheet_override=b"<\x00w\x00o\x00r\x00k\x00/>",
            ),
            "path_traversal_zip": _make_xlsx(base_rows, extra_entries={"../evil.xml": b"<x/>"}),
            "symlink_zip": _make_xlsx(base_rows, symlink_name="xl/link.xml"),
            "duplicate_zip_entry": _make_xlsx(base_rows, duplicate_name="xl/dup.xml"),
            "too_many_zip_entries": _make_xlsx(
                base_rows,
                extra_entries={f"xl/x{i}.xml": b"<x/>" for i in range(cs.MAX_ZIP_ENTRIES)},
            ),
            "traversal_rel_target": _make_xlsx(base_rows, sheet_target="../docProps/core.xml"),
        }
        for name, data in cases.items():
            with self.subTest(case=name), self.assertRaises((ValueError, zipfile.BadZipFile)):
                cs.parse_workbook(data, "TPMT")

        with self.assertRaises(zipfile.BadZipFile):
            cs.parse_workbook(b"not a zip", "TPMT")


class TestSyntheticPipeline(unittest.TestCase):
    def setUp(self) -> None:
        if HAS_REAL_PARQUET:
            self._pa: Any = importlib.import_module("pyarrow")
            self._pq: Any = importlib.import_module("pyarrow.parquet")
        else:
            fake_pa, fake_pq, fake_ddb = _fake_parquet_bundle()
            patcher = patch.dict(
                sys.modules,
                {"pyarrow": fake_pa, "pyarrow.parquet": fake_pq, "duckdb": fake_ddb},
            )
            patcher.start()
            self.addCleanup(patcher.stop)
            self._pa = fake_pa
            self._pq = fake_pq

    def _build_synthetic_root(self, base: Path) -> tuple[Path, dict[str, bytes]]:
        root = base / "repo"
        hgnc_path = root / cs.HGNC_REGISTRY
        hgnc_path.parent.mkdir(parents=True, exist_ok=True)
        hgnc_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "records": [
                        {
                            "hgnc_id": "HGNC:7133",
                            "symbol": "KMT2D",
                            "status": "Approved",
                            "in_withdrawn_source": False,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        blobs: dict[str, bytes] = {}

        def entry(
            edition: str,
            gene: str,
            record_id: int,
            rows: list[tuple[int, dict[str, tuple[str, str]]]],
        ) -> dict[str, object]:
            xlsx = _make_xlsx(rows)
            path_in_repo = (
                f"bronze/reference/cpic/diplotypes/{edition}/{gene}_Diplotype_Phenotype_Table.xlsx"
            )
            blobs[path_in_repo] = xlsx
            return {
                "kind": "external_source",
                "path_in_repo": path_in_repo,
                "size_bytes": len(xlsx),
                "sha256": hashlib.sha256(xlsx).hexdigest(),
                "source_report_date": edition,
                "source_gene": gene,
                "source_record_id": record_id,
                "source_url": f"https://files.cpicpgx.org/data/report/{edition}/diplotype_phenotype/{gene}_Diplotype_Phenotype_Table.xlsx",
            }

        manifests_data = [
            (
                cs.MANIFEST_PATHS[0],
                "2026-12-08-cpic-diplotypes",
                [
                    entry(
                        "2026-10-26",
                        "KMT2D",
                        1,
                        [(1, _hdr("KMT2D")), (2, _row("*1/*1", "2.0", "Ref", "Normal Risk"))],
                    ),
                    entry(
                        "2026-10-26",
                        "CYP2D6",
                        2,
                        [
                            (1, _hdr("CYP2D6")),
                            (2, _row("*1/*1", "2.0", "Normal", "Normal/Routine/ Low Risk")),
                            (3, {"A": ("s", "*4/*4"), "B": ("s", "0.0")}),
                        ],
                    ),
                ],
            ),
            (
                cs.MANIFEST_PATHS[1],
                "2026-12-19-cpic-diplotypes",
                [
                    entry(
                        "2026-12-11",
                        "CYP2D6",
                        2,
                        [(1, _hdr("CYP2D6")), (2, _row("*1/*1", "2.0", "Normal", "Normal Risk"))],
                    ),
                ],
            ),
            (
                cs.MANIFEST_PATHS[2],
                "2026-12-25-cpic-storage",
                [],
            ),
        ]
        for rel_path, release_id, objs in manifests_data:
            mp = root / rel_path
            mp.parent.mkdir(parents=True, exist_ok=True)
            mp.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "repo_id": cs.HUB_REPOSITORY,
                        "release_id": release_id,
                        "upstream_license": "CC0-1.0",
                        "upstream_reference_url": "https://www.clinpgx.org/page/pgxGeneRef",
                        "objects": objs,
                    }
                ),
                encoding="utf-8",
            )
        return root, blobs

    def test_generate_verify_and_receive_public_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, blobs = self._build_synthetic_root(base)

            def fetch_wb(spec: cs.Row, dest: Path) -> Path:
                p = dest / f"{spec['edition']}-{spec['gene_symbol']}.xlsx"
                p.write_bytes(blobs[str(spec["path_in_repo"])])
                return p

            work = base / "out"
            result = cs.generate(
                work,
                root=root,
                fetcher=fetch_wb,
                expected_rows=4,
                expected_genes=2,
                expected_sources=3,
            )
            self.assertEqual(result["stats"]["rows"], 4)
            self.assertEqual(result["stats"]["genes"], 2)
            self.assertEqual(result["stats"]["sources"], 3)
            self.assertEqual(result["stats"]["mapped_hgnc_genes"], 1)
            self.assertEqual(result["stats"]["held_unpinned_hgnc_genes"], 1)
            self.assertEqual(
                result["stats"]["null_counts"],
                {"activity_score_literal": 0, "phenotype_summary": 1, "ehr_priority_notation": 1},
            )
            ent = self._pq.read_table(work / "feature_entity_map.parquet").to_pylist()
            by_gene = {r["gene_symbol"]: r for r in ent}
            self.assertEqual(by_gene["KMT2D"]["entity_id"], "HGNC:7133")
            self.assertEqual(by_gene["KMT2D"]["mapping_status"], "mapped_hgnc")
            self.assertEqual(by_gene["KMT2D"]["source_edition_count"], 1)
            self.assertIsNone(by_gene["CYP2D6"]["entity_id"])
            self.assertEqual(by_gene["CYP2D6"]["mapping_status"], "held_unpinned_hgnc_gene")
            self.assertEqual(by_gene["CYP2D6"]["source_edition_count"], 2)

            # Occupied output directory rejected.
            with self.assertRaisesRegex(ValueError, "exists"):
                cs.generate(work, root=root, fetcher=fetch_wb)

            # Hash mismatch rejected before parsing.
            def fetch_tampered(spec: cs.Row, dest: Path) -> Path:
                p = dest / f"bad-{spec['edition']}-{spec['gene_symbol']}.xlsx"
                data = bytearray(blobs[str(spec["path_in_repo"])])
                data[0] ^= 1
                p.write_bytes(bytes(data))
                return p

            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                cs.generate(base / "bad", root=root, fetcher=fetch_tampered)

            # receive_public roundtrip with 7 payloads.
            remote_bytes: dict[str, bytes] = {
                "features.parquet": (work / "features.parquet").read_bytes(),
                "sample_metadata.parquet": (work / "sample_metadata.parquet").read_bytes(),
                "feature_entity_map.parquet": (work / "feature_entity_map.parquet").read_bytes(),
                "NOTICE.md": b"notice",
                "normalization.json": b"{}",
                "manifest.json": b"{}",
                "provenance.json": b"{}",
            }
            payloads = [
                SimpleNamespace(
                    path_in_repo=f"silver/pgx_reference/cpic_diplotypes/{'0' * 64}/{name}",
                    size_bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                )
                for name, data in remote_bytes.items()
            ]

            def fetch_remote(payload: object, _rev: str, dest: Path) -> Path:
                p_name = Path(payload.path_in_repo).name
                out_file = dest / p_name
                out_file.write_bytes(remote_bytes[p_name])
                return out_file

            remote_query = cs.receive_public(
                payloads,
                "a" * 40,
                work,
                root=root,
                fetcher=fetch_remote,
                expected_rows=4,
                expected_genes=2,
                expected_sources=3,
            )
            self.assertEqual(remote_query, result["query"])

            # Bad receive_public cases.
            with self.assertRaisesRegex(ValueError, "revision"):
                cs.receive_public(payloads, "main", work, root=root, fetcher=fetch_remote)
            with self.assertRaisesRegex(ValueError, "7-object"):
                cs.receive_public(payloads[:6], "a" * 40, work, root=root, fetcher=fetch_remote)
            bad_dup = [*payloads[:-1], payloads[0]]
            with self.assertRaisesRegex(ValueError, "duplicate"):
                cs.receive_public(bad_dup, "a" * 40, work, root=root, fetcher=fetch_remote)
            bad_extra = [
                *payloads[:-1],
                SimpleNamespace(
                    path_in_repo="silver/x/extra.bin",
                    size_bytes=1,
                    sha256="b" * 64,
                ),
            ]
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                cs.receive_public(bad_extra, "a" * 40, work, root=root, fetcher=fetch_remote)
            tampered_p = SimpleNamespace(
                path_in_repo=payloads[0].path_in_repo,
                size_bytes=payloads[0].size_bytes,
                sha256="f" * 64,
            )
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                cs.receive_public(
                    [tampered_p, *payloads[1:]], "a" * 40, work, root=root, fetcher=fetch_remote
                )

    def test_check_metadata_and_verify_tables_reject_tampering(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, blobs = self._build_synthetic_root(base)

            def fetch_wb(spec: cs.Row, dest: Path) -> Path:
                p = dest / f"{spec['edition']}-{spec['gene_symbol']}.xlsx"
                p.write_bytes(blobs[str(spec["path_in_repo"])])
                return p

            work = base / "out"
            cs.generate(
                work,
                root=root,
                fetcher=fetch_wb,
                expected_rows=4,
                expected_genes=2,
                expected_sources=3,
            )
            specs = cs.load_inputs(root)
            # Custom metadata rejected.
            bad_meta_path = base / "bad_meta.parquet"
            tbl = self._pa.table({"a": self._pa.array([1], type=self._pa.int64())})
            tbl = tbl.replace_schema_metadata({b"custom": b"value"})
            self._pq.write_table(tbl, bad_meta_path, compression="zstd")
            with self.assertRaisesRegex(ValueError, "metadata"):
                cs.check_metadata(bad_meta_path)

            # Wrong expected_rows rejected.
            with self.assertRaisesRegex(ValueError, "total row count"):
                cs.verify_tables(
                    work, specs, expected_rows=99, expected_genes=2, expected_sources=3
                )
            # Wrong schema rejected.
            clean_wrong_schema = self._pa.table({"a": self._pa.array([1], type=self._pa.int64())})
            self._pq.write_table(
                clean_wrong_schema, work / "feature_entity_map.parquet", compression="zstd"
            )
            with self.assertRaisesRegex(ValueError, "schema mismatch"):
                cs.verify_tables(work, specs, expected_rows=4, expected_genes=2, expected_sources=3)

    def test_receive_public_rejects_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root, _ = self._build_synthetic_root(base)
            work = base / "out"
            names = list(cs.EXPECTED_OBJECT_NAMES)
            good_payloads = [
                SimpleNamespace(
                    path_in_repo=f"silver/pgx_reference/cpic_diplotypes/{'0' * 64}/{name}",
                    size_bytes=2,
                    sha256=hashlib.sha256(b"{}").hexdigest(),
                )
                for name in names
            ]
            target_name = names[-1]
            bad_paths = [
                "",
                f"/silver/pgx_reference/{target_name}",
                f"silver\\pgx_reference\\{target_name}",
                f"silver//{target_name}",
                f"silver/./{target_name}",
                f"silver/../{target_name}",
                f"silver/{target_name}/",
                f"silver/\x00/{target_name}",
            ]
            called = False

            def should_not_fetch(_payload: object, _rev: str, dest: Path) -> Path:
                nonlocal called
                called = True
                return dest / "nope"

            for bad_path in bad_paths:
                with self.subTest(path_in_repo=bad_path):
                    bad_payload = SimpleNamespace(
                        path_in_repo=bad_path,
                        size_bytes=2,
                        sha256=hashlib.sha256(b"{}").hexdigest(),
                    )
                    with self.assertRaisesRegex(ValueError, "Unsafe remote object path"):
                        cs.receive_public(
                            [*good_payloads[:-1], bad_payload],
                            "a" * 40,
                            work,
                            root=root,
                            fetcher=should_not_fetch,
                        )
            self.assertFalse(called)


class TestExpatAndZipHardening(unittest.TestCase):
    def test_expat_tree_builder_preserves_namespaces_text_and_tail(self) -> None:
        xml_text = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<root xmlns="{NS_MAIN}" xmlns:r="{NS_REL}">'
            f'lead<item r:id="rId1">a&amp;b&lt;c&gt;</item>mid<empty/>end'
            f"</root>"
        )
        root = cs._parse_xml_expat(xml_text)
        self.assertEqual(root.tag, f"{{{NS_MAIN}}}root")
        self.assertEqual(root.text, "lead")
        children = list(root)
        self.assertEqual(len(children), 2)
        self.assertEqual(children[0].tag, f"{{{NS_MAIN}}}item")
        self.assertEqual(children[0].attrib, {f"{{{NS_REL}}}id": "rId1"})
        self.assertEqual(children[0].text, "a&b<c>")
        self.assertEqual(children[0].tail, "mid")
        self.assertEqual(children[1].tag, f"{{{NS_MAIN}}}empty")
        self.assertIsNone(children[1].text)
        self.assertEqual(children[1].tail, "end")

    def test_expat_handlers_fire_and_reject_dtd_and_entities(self) -> None:
        with (
            patch.object(
                cs, "_reject_xml_construct", side_effect=ValueError("expat-handler-fired")
            ) as handler,
            self.assertRaisesRegex(ValueError, "expat-handler-fired"),
        ):
            cs._parse_xml_expat('<?xml version="1.0"?><!DOCTYPE x><x/>')
        handler.assert_called_once()

        for payload in (
            '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>',
            '<?xml version="1.0"?><!DOCTYPE x SYSTEM "file:///etc/passwd"><x/>',
            '<?xml version="1.0"?><!DOCTYPE x [<!ELEMENT x EMPTY>]><x/>',
            '<?xml version="1.0"?><!DOCTYPE x [<!ATTLIST x a CDATA #IMPLIED>]><x/>',
            '<?xml version="1.0"?><!DOCTYPE x [<!NOTATION n SYSTEM "s">]><x/>',
            '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY % p SYSTEM "file:///x">%p;]><x/>',
        ):
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, "DTD or entity"):
                cs._parse_xml_expat(payload)

        with self.assertRaisesRegex(ValueError, "Malformed XML"):
            cs._parse_xml_expat("<unclosed>")

    def test_strict_ascii_digit_parsing_for_indices(self) -> None:
        bad_values = ("+0", "-1", "0_0", " 0", "0 ", "٠", "²")
        for bad in bad_values:
            with self.subTest(shared_index=bad):
                xlsx = _make_xlsx(
                    [(1, _hdr("TPMT")), (2, _row("*1/*1"))],
                    raw_sheet_override=(
                        f'<?xml version="1.0" encoding="UTF-8"?>'
                        f'<worksheet xmlns="{NS_MAIN}"><sheetData>'
                        f'<row r="1"><c r="A1" t="s"><v>{bad}</v></c></row>'
                        f"</sheetData></worksheet>"
                    ).encode(),
                )
                with self.assertRaisesRegex(ValueError, "shared string index"):
                    cs.parse_workbook(xlsx, "TPMT")
        for bad in ("+2", "2_0", " 2", "٢", "²"):
            with self.subTest(row_attr=bad):
                xlsx = _make_xlsx(
                    [(1, _hdr("TPMT")), (2, _row("*1/*1"))],
                    raw_sheet_override=(
                        f'<?xml version="1.0" encoding="UTF-8"?>'
                        f'<worksheet xmlns="{NS_MAIN}"><sheetData>'
                        f'<row r="{bad}"></row>'
                        f"</sheetData></worksheet>"
                    ).encode(),
                )
                with self.assertRaisesRegex(ValueError, "row index attribute"):
                    cs.parse_workbook(xlsx, "TPMT")

    def test_safe_zip_read_rejects_oversized_encrypted_and_bad_compression(self) -> None:
        # Encrypted entry rejected.
        enc_buf = io.BytesIO()
        with zipfile.ZipFile(enc_buf, "w") as zf:
            zf.writestr("xl/workbook.xml", b"<x/>")
        with zipfile.ZipFile(io.BytesIO(enc_buf.getvalue()), "r") as zf:
            zf.infolist()[0].flag_bits |= 0x1
            with self.assertRaisesRegex(ValueError, "Encrypted"):
                cs._safe_zip_read(zf)

        # Bad compression type rejected.
        bzip_buf = io.BytesIO()
        with zipfile.ZipFile(bzip_buf, "w", compression=zipfile.ZIP_BZIP2) as zf:
            zf.writestr("xl/workbook.xml", b"<x/>")
        with (
            zipfile.ZipFile(io.BytesIO(bzip_buf.getvalue()), "r") as zf,
            self.assertRaisesRegex(ValueError, "Unsupported compression"),
        ):
            cs._safe_zip_read(zf)

        # Declared single-member size exceeds MAX_MEMBER_BYTES.
        big_buf = io.BytesIO()
        with zipfile.ZipFile(big_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("xl/workbook.xml", b"a" * 64)
        with (
            patch.object(cs, "MAX_MEMBER_BYTES", 32),
            zipfile.ZipFile(io.BytesIO(big_buf.getvalue()), "r") as zf,
            self.assertRaisesRegex(ValueError, "Declared XLSX member"),
        ):
            cs._safe_zip_read(zf)

        # Declared total uncompressed size exceeds MAX_UNCOMPRESSED_BYTES.
        tot_buf = io.BytesIO()
        with zipfile.ZipFile(tot_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("xl/a.xml", b"a" * 24)
            zf.writestr("xl/b.xml", b"b" * 24)
        with (
            patch.object(cs, "MAX_MEMBER_BYTES", 32),
            patch.object(cs, "MAX_UNCOMPRESSED_BYTES", 40),
            zipfile.ZipFile(io.BytesIO(tot_buf.getvalue()), "r") as zf,
            self.assertRaisesRegex(ValueError, "Declared XLSX uncompressed"),
        ):
            cs._safe_zip_read(zf)

        # Actual streamed member bytes exceed MAX_MEMBER_BYTES despite tiny declared size.
        fake_info = SimpleNamespace(
            filename="xl/bomb.xml",
            external_attr=0,
            flag_bits=0,
            compress_type=zipfile.ZIP_DEFLATED,
            file_size=4,
            is_dir=lambda: False,
        )
        fake_zf = SimpleNamespace(
            infolist=lambda: [fake_info],
            open=lambda _info, _mode="r": io.BytesIO(b"x" * 64),
        )
        with (
            patch.object(cs, "MAX_MEMBER_BYTES", 32),
            patch.object(cs, "MAX_UNCOMPRESSED_BYTES", 128),
            self.assertRaisesRegex(ValueError, "Actual XLSX member"),
        ):
            cs._safe_zip_read(fake_zf)  # type: ignore[arg-type]

        # Actual streamed total uncompressed bytes exceed MAX_UNCOMPRESSED_BYTES.
        fake_infos = [
            SimpleNamespace(
                filename=f"xl/m{i}.xml",
                external_attr=0,
                flag_bits=0,
                compress_type=zipfile.ZIP_DEFLATED,
                file_size=4,
                is_dir=lambda: False,
            )
            for i in range(2)
        ]
        fake_zf_total = SimpleNamespace(
            infolist=lambda: fake_infos,
            open=lambda _info, _mode="r": io.BytesIO(b"x" * 24),
        )
        with (
            patch.object(cs, "MAX_MEMBER_BYTES", 32),
            patch.object(cs, "MAX_UNCOMPRESSED_BYTES", 40),
            self.assertRaisesRegex(ValueError, "Actual XLSX uncompressed"),
        ):
            cs._safe_zip_read(fake_zf_total)  # type: ignore[arg-type]


class TestCpicValidationAndCoverage(unittest.TestCase):
    def test_load_json_and_hgnc_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertRaisesRegex(
                ValueError, "Expected regular file", cs._read_regular_bytes, root / "missing", 10
            )
            empty = root / "empty.json"
            empty.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "File size out of bounds"):
                cs._read_regular_bytes(empty, 10)
            dup = root / "dup.json"
            dup.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                cs._load_json_object(dup)
            arr = root / "arr.json"
            arr.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Expected JSON object"):
                cs._load_json_object(arr)

            reg = root / cs.HGNC_REGISTRY
            reg.parent.mkdir(parents=True, exist_ok=True)
            for payload, msg in (
                ({"schema_version": 2, "records": []}, "Unsupported HGNC"),
                ({"schema_version": 1, "records": {}}, "Invalid HGNC registry records"),
                ({"schema_version": 1, "records": ["bad"]}, "Invalid HGNC record"),
                (
                    {
                        "schema_version": 1,
                        "records": [{"status": "Approved", "symbol": "", "hgnc_id": "BAD"}],
                    },
                    "Invalid HGNC symbol",
                ),
                (
                    {
                        "schema_version": 1,
                        "records": [
                            {"status": "Approved", "symbol": "TPMT", "hgnc_id": "HGNC:1"},
                            {"status": "Approved", "symbol": "TPMT", "hgnc_id": "HGNC:2"},
                        ],
                    },
                    "Duplicate HGNC symbol",
                ),
            ):
                reg.write_text(json.dumps(payload), encoding="utf-8")
                with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                    cs.load_hgnc_map(root)

            # Withdrawn record skipped cleanly.
            reg.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "records": [
                            {
                                "status": "Approved",
                                "symbol": "OLD",
                                "hgnc_id": "HGNC:9",
                                "in_withdrawn_source": True,
                            },
                            {"status": "Withdrawn", "symbol": "OLD2", "hgnc_id": "HGNC:10"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(cs.load_hgnc_map(root), {})

    def test_load_inputs_rejects_bad_manifest_fields(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            reg = root / cs.HGNC_REGISTRY
            reg.parent.mkdir(parents=True, exist_ok=True)
            reg.write_text(json.dumps({"schema_version": 1, "records": []}), encoding="utf-8")
            m0 = root / cs.MANIFEST_PATHS[0]
            m0.parent.mkdir(parents=True, exist_ok=True)
            for payload, msg in (
                ({"schema_version": 2}, "Unsupported manifest schema_version"),
                ({"schema_version": 1, "repo_id": "other/repo"}, "Unexpected manifest repo_id"),
                (
                    {
                        "schema_version": 1,
                        "repo_id": cs.HUB_REPOSITORY,
                        "upstream_license": "MIT",
                    },
                    "Unexpected upstream_license",
                ),
                (
                    {
                        "schema_version": 1,
                        "repo_id": cs.HUB_REPOSITORY,
                        "upstream_license": "CC0-1.0",
                        "release_id": "",
                    },
                    "Invalid manifest metadata",
                ),
                (
                    {
                        "schema_version": 1,
                        "repo_id": cs.HUB_REPOSITORY,
                        "upstream_license": "CC0-1.0",
                        "release_id": "r1",
                        "upstream_reference_url": "https://www.clinpgx.org/page/pgxGeneRef",
                        "objects": ["not-a-dict"],
                    },
                    "Invalid manifest object",
                ),
                (
                    {
                        "schema_version": 1,
                        "repo_id": cs.HUB_REPOSITORY,
                        "upstream_license": "CC0-1.0",
                        "release_id": "r1",
                        "upstream_reference_url": "https://www.clinpgx.org/page/pgxGeneRef",
                        "objects": [{"kind": "external_source", "source_report_date": "bad"}],
                    },
                    "Invalid CPIC workbook descriptor",
                ),
            ):
                m0.write_text(json.dumps(payload), encoding="utf-8")
                with self.subTest(msg=msg), self.assertRaisesRegex(ValueError, msg):
                    cs.load_inputs(root)

            good_obj = {
                "kind": "external_source",
                "source_report_date": "2026-10-26",
                "source_gene": "TPMT",
                "path_in_repo": "bronze/reference/cpic/diplotypes/2026-10-26/TPMT.xlsx",
                "size_bytes": 100,
                "sha256": "a" * 64,
                "source_url": "https://files.cpicpgx.org/data/report/2026-10-26/TPMT.xlsx",
                "source_record_id": 1,
            }
            m0.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "repo_id": cs.HUB_REPOSITORY,
                        "upstream_license": "CC0-1.0",
                        "release_id": "r1",
                        "upstream_reference_url": "https://www.clinpgx.org/page/pgxGeneRef",
                        "objects": [good_obj, good_obj],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Duplicate CPIC workbook entry"):
                cs.load_inputs(root)

    def test_verify_downloaded_file_rejects_size_and_sha_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.xlsx"
            f.write_bytes(b"abcd")
            with self.assertRaisesRegex(ValueError, "File size out of bounds|Size mismatch"):
                cs._verify_downloaded_file(f, 3, "a" * 64)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                cs._verify_downloaded_file(f, 4, "a" * 64)
            self.assertEqual(
                cs._verify_downloaded_file(f, 4, hashlib.sha256(b"abcd").hexdigest()), b"abcd"
            )


if __name__ == "__main__":
    unittest.main()
