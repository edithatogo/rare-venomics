"""Unit and negative tests for scripts/proteomics_silver.py."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
import xml.sax.saxutils as saxutils
import zipfile
from collections import defaultdict
from http.client import IncompleteRead
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import proteomics_silver as ps  # noqa: E402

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


class _FakeProteomicsConnection:
    def __init__(self) -> None:
        self._views: dict[str, list[dict[str, Any]]] = {}

    def __enter__(self) -> _FakeProteomicsConnection:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read_parquet(self, path: str) -> SimpleNamespace:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        rows: list[dict[str, Any]] = payload["rows"]
        return SimpleNamespace(create_view=lambda name: self._views.update({name: rows}))

    def _joined(self) -> list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]:
        samples = {(r["dataset_id"], r["sample_id"]): r for r in self._views["sample_metadata"]}
        entities = {
            (r["dataset_id"], r["peptide_id"], r["toxin_family"]): r
            for r in self._views["feature_entity_map"]
        }
        out: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = []
        for f in self._views["features"]:
            sk = (f["dataset_id"], f["sample_id"])
            ek = (f["dataset_id"], f["peptide_id"], f["toxin_family"])
            if sk in samples and ek in entities:
                out.append((f, samples[sk], entities[ek]))
        return out

    def execute(self, sql: str) -> SimpleNamespace:
        stripped = sql.strip()
        joined = self._joined()
        if stripped == ps.JOIN_SUMMARY_SQL:
            row = (
                len(joined),
                len({f["sample_id"] for f, _, _ in joined}),
                len({f["peptide_id"] for f, _, _ in joined}),
                len({f["toxin_family"] for f, _, _ in joined}),
                len(
                    {
                        f["peptide_id"]
                        for f, _, m in joined
                        if m["mapping_status"] == "held_no_pinned_uniprot_map"
                    }
                ),
                round(sum(float(f["intensity"]) for f, _, _ in joined), 6),
                round(sum(float(f["exclusive_unique_intensity"]) for f, _, _ in joined), 6),
                sum(1 for f, _, _ in joined if f["uniprot_accession"] is not None),
                sum(1 for _, _, m in joined if m["uniprot_accession"] is not None),
                sum(1 for _, s, _ in joined if s["participant_measurements"]),
                sum(1 for _, s, _ in joined if s["venom_gland_flag"]),
                sum(1 for _, _, m in joined if not m["s2_peptide_sheet_present"]),
            )
            return SimpleNamespace(fetchone=lambda: row)
        if stripped == ps.JOIN_BY_SAMPLE_SQL:
            grouped: dict[str, list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]] = (
                defaultdict(list)
            )
            for triple in joined:
                grouped[str(triple[0]["sample_id"])].append(triple)
            rows: list[tuple[Any, ...]] = []
            for sample_id in sorted(grouped):
                items = grouped[sample_id]
                digest = 0
                for f, s, m in items:
                    token = json.dumps(
                        [
                            f["peptide_id"],
                            f["toxin_family"],
                            str(round(float(f["intensity"]), 9)),
                            str(round(float(f["exclusive_unique_intensity"]), 9)),
                            m["mapping_status"],
                            m["s2_peptide_row_count"],
                            s["source_column_label"],
                            s["taxon_id"],
                        ],
                        separators=(",", ":"),
                    ).encode("utf-8")
                    digest ^= int.from_bytes(hashlib.sha256(token).digest()[:8], "big")
                rows.append(
                    (
                        sample_id,
                        len(items),
                        round(sum(float(f["intensity"]) for f, _, _ in items), 6),
                        round(sum(float(f["exclusive_unique_intensity"]) for f, _, _ in items), 6),
                        str(digest),
                    )
                )
            return SimpleNamespace(fetchall=lambda: rows)
        raise AssertionError(f"Unexpected SQL in fake DuckDB: {stripped}")


def _fake_parquet_bundle() -> tuple[SimpleNamespace, SimpleNamespace, SimpleNamespace]:
    def read_table(path: str | Path) -> _FakeTable:
        pf = _FakeParquetFile(path)
        return _FakeTable(pf._rows, pf.schema_arrow)

    fake_pa = SimpleNamespace(
        string=lambda: _FakeType("string"),
        float64=lambda: _FakeType("float64"),
        int64=lambda: _FakeType("int64"),
        bool_=lambda: _FakeType("bool"),
        field=_FakeField,
        schema=_FakeSchema,
        Table=SimpleNamespace(from_pylist=lambda rows, schema: _FakeTable(rows, schema)),
    )
    fake_pq = SimpleNamespace(
        ParquetFile=_FakeParquetFile,
        write_table=_dump_table,
        read_table=read_table,
    )
    fake_ddb = SimpleNamespace(connect=lambda config=None: _FakeProteomicsConnection())
    return fake_pa, fake_pq, fake_ddb


def _col_letter(index: int) -> str:
    chars: list[str] = []
    n = index
    while n > 0:
        n, rem = divmod(n - 1, 26)
        chars.append(chr(ord("A") + rem))
    return "".join(reversed(chars))


def _write_xlsx(path: Path, sheets: dict[str, dict[int, dict[int, str | int | float]]]) -> str:
    ns_main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns_rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    ns_pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    strings: list[str] = []
    string_index: dict[str, int] = {}

    def intern(text: str) -> int:
        if text not in string_index:
            string_index[text] = len(strings)
            strings.append(text)
        return string_index[text]

    wb_sheets: list[str] = []
    rels: list[str] = []
    sheet_xmls: dict[str, str] = {}
    for idx, (name, rows) in enumerate(sheets.items(), start=1):
        rid = f"rId{idx}"
        target = f"worksheets/sheet{idx}.xml"
        wb_sheets.append(f'<sheet name={saxutils.quoteattr(name)} sheetId="{idx}" r:id="{rid}"/>')
        rels.append(f'<Relationship Id="{rid}" Type="{ns_rel}/worksheet" Target="{target}"/>')
        row_xml: list[str] = []
        for rnum in sorted(rows):
            cell_xml: list[str] = []
            for cnum in sorted(rows[rnum]):
                val = rows[rnum][cnum]
                ref = f"{_col_letter(cnum)}{rnum}"
                if isinstance(val, str):
                    si = intern(val)
                    cell_xml.append(f'<c r="{ref}" t="s"><v>{si}</v></c>')
                else:
                    cell_xml.append(f'<c r="{ref}"><v>{val}</v></c>')
            row_xml.append(f'<row r="{rnum}">' + "".join(cell_xml) + "</row>")
        sheet_xmls[f"xl/{target}"] = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<worksheet xmlns="{ns_main}"><sheetData>'
            + "".join(row_xml)
            + "</sheetData></worksheet>"
        )

    workbook_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<workbook xmlns="{ns_main}" xmlns:r="{ns_rel}"><sheets>'
        + "".join(wb_sheets)
        + "</sheets></workbook>"
    )
    rels_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<Relationships xmlns="{ns_pkg}">' + "".join(rels) + "</Relationships>"
    )
    sst_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<sst xmlns="{ns_main}">'
        + "".join(f"<si><t>{saxutils.escape(s)}</t></si>" for s in strings)
        + "</sst>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", rels_xml)
        zf.writestr("xl/sharedStrings.xml", sst_xml)
        for member, content in sheet_xmls.items():
            zf.writestr(member, content)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _synthetic_pair(
    root: Path,
    *,
    tot_ctl1: float = 4000.0,
    tot_ctl_row6: float = 4000.0,
    tot_rep123: float = 4000.0,
    tot_hyal: float = 2000.0,
    exc_ctl1: float = 500.0,
    exc_hyal: float = 230.0,
    animal2_header: str = "BATX_5",
    animal2_exc_header: str = "BBATX_5",
    s2_sheets: tuple[str, ...] = ("BATXCTL1", "BATXHYAL1"),
) -> tuple[Path, str, Path, str]:
    s1_rows: dict[int, dict[int, str | int | float]] = {
        4: {
            1: "Isoform",
            2: "BATX_3",
            3: animal2_header,
            4: "Control ",
            18: "BATX_3",
            19: animal2_exc_header,
            20: "Control",
        },
        5: {1: "BATXCTL01", 2: tot_ctl1, 3: 4000.0, 4: 999.0, 18: exc_ctl1, 19: 500.0, 20: 999.0},
        6: {
            1: "CTL - Total",
            2: tot_ctl_row6,
            3: 4000.0,
            4: 999.0,
            18: exc_ctl1,
            19: 500.0,
            20: 999.0,
        },
        46: {
            1: "HYAL - Single copy",
            2: tot_hyal,
            3: 2000.0,
            4: 999.0,
            18: exc_hyal,
            19: 230.0,
            20: 999.0,
        },
        122: {
            2: "BATX_3",
            3: "BBATX_5",
            4: "Control",
            18: "BATX_3",
            19: "BBATX_5",
            20: "Control",
        },
        123: {
            1: "CTL",
            2: tot_rep123,
            3: 4000.0,
            4: 999.0,
            18: exc_ctl1,
            19: 500.0,
            20: 999.0,
        },
        124: {
            1: "HYAL",
            2: tot_hyal,
            3: 2000.0,
            4: 999.0,
            18: exc_hyal,
            19: 230.0,
            20: 999.0,
        },
    }
    s1_path = root / "s1.xlsx"
    s1_sha = _write_xlsx(s1_path, {"Planilha1": s1_rows})
    s2_book: dict[str, dict[int, dict[int, str | int | float]]] = {
        "Index": {1: {1: "Supplementary table 2"}},
    }
    for name in s2_sheets:
        if name == "BATXCTL1":
            s2_book[name] = {
                1: {1: "Sample name", 2: "Peptide sequence"},
                2: {1: "BATX_03", 2: "PEPTIDE1"},
                3: {1: "   "},
                4: {1: "BATX_05", 2: "PEPTIDE2"},
            }
        else:
            s2_book[name] = {
                1: {1: "Sample name", 2: "Peptide sequence"},
                2: {1: "BATX_03", 2: "PEPTIDE3"},
            }
    s2_path = root / "s2.xlsx"
    s2_sha = _write_xlsx(s2_path, s2_book)
    return s1_path, s1_sha, s2_path, s2_sha


class TestProteomicsSilver(unittest.TestCase):
    def setUp(self) -> None:
        if not HAS_REAL_PARQUET:
            fake_pa, fake_pq, fake_ddb = _fake_parquet_bundle()
            patcher = patch.dict(
                sys.modules,
                {"pyarrow": fake_pa, "pyarrow.parquet": fake_pq, "duckdb": fake_ddb},
            )
            patcher.start()
            self.addCleanup(patcher.stop)
        self.animals = (3, 5)
        self.groups = (("CTL", (5,), 6), ("HYAL", (46,), 46))
        self.singletons = {46: "BATXHYAL1"}

    def test_offline_plan_cli_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out1 = Path(td) / "plan1.json"
            out2 = Path(td) / "plan2.json"
            with patch("urllib.request.urlopen", side_effect=AssertionError("network forbidden")):
                self.assertEqual(ps.main(["plan", "--out", str(out1)]), 0)
                self.assertEqual(ps.main(["plan", "--out", str(out2)]), 0)
            raw1 = out1.read_bytes()
            self.assertEqual(raw1, out2.read_bytes())
            payload = json.loads(raw1)
            self.assertEqual(payload["profile"], "proteomics_bothrops_spectral_counts_v1")
            self.assertEqual(payload["dataset_id"], "bothrops_atrox_pntd0008299")
            self.assertEqual(payload["taxon_id"], "NCBITaxon:8725")
            self.assertFalse(payload["participant_measurements"])
            self.assertFalse(payload["scientific_admission"])
            self.assertEqual(len(payload["sources"]), 2)
            self.assertEqual(payload["expected_counts"]["s2_caption_reported_isoforms"], 92)
            with self.assertRaisesRegex(ValueError, "occupied"):
                ps.main(["plan", "--out", str(out1)])
            link = Path(td) / "plan-link.json"
            link.symlink_to(out1)
            with self.assertRaisesRegex(ValueError, "occupied"):
                ps.main(["plan", "--out", str(link)])

    def test_sample_key_and_isoform_key(self) -> None:
        self.assertEqual(ps.sample_key("BBATX_5"), "BATX_5")
        self.assertEqual(ps.sample_key("BATX_3"), "BATX_3")
        self.assertEqual(ps.sample_key("Control "), "Control")
        self.assertEqual(ps.isoform_key("BATXCTL09"), "BATXCTL9")
        for bad in ("BBATX_8", "BATX_99", "Patient_1"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "unknown animal"):
                ps.sample_key(bad)
        with self.assertRaisesRegex(ValueError, "unknown isoform"):
            ps.isoform_key("BAD_ISO")

    def test_convert_and_duckdb_join_synthetic_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            s1, s1_sha, s2, s2_sha = _synthetic_pair(root)
            out_dir = root / "out"
            result = ps.convert_proteomics(
                s1,
                s2,
                out_dir,
                s1_sha256=s1_sha,
                s2_sha256=s2_sha,
                root=ps.ROOT,
                animals=self.animals,
                groups=self.groups,
                singletons=self.singletons,
            )
            stats = result["stats"]
            self.assertEqual(stats["samples"], 2)
            self.assertEqual(stats["isoforms"], 2)
            self.assertEqual(stats["families"], 2)
            self.assertEqual(stats["rows"], 4)
            self.assertEqual(stats["held_no_pinned_uniprot_map"], 2)
            self.assertEqual(stats["s2_caption_reported_isoforms"], 92)
            self.assertEqual(stats["s2_peptide_rows"], 3)
            self.assertEqual(stats["sum_intensity"], 12000.0)
            self.assertEqual(stats["sum_exclusive_unique_intensity"], 1460.0)
            self.assertEqual(len(stats["sample_aliases"]), 3)
            self.assertTrue(stats["control_column_excluded"])
            self.assertTrue(stats["patient_table1_excluded"])
            self.assertFalse(stats["participant_measurements"])
            self.assertFalse(stats["scientific_admission"])

            pa, pq = ps._arrow_modules()
            features = pq.read_table(out_dir / ps.TABLES[0]).to_pylist()
            samples = pq.read_table(out_dir / ps.TABLES[1]).to_pylist()
            entities = pq.read_table(out_dir / ps.TABLES[2]).to_pylist()
            self.assertEqual(
                [(r["sample_id"], r["peptide_id"]) for r in features],
                sorted((r["sample_id"], r["peptide_id"]) for r in features),
            )
            self.assertEqual(
                pa.float64(),
                pq.read_table(out_dir / ps.TABLES[0]).schema.field("intensity").type,
            )
            self.assertTrue(all(r["uniprot_accession"] is None for r in features))
            self.assertNotIn("Control", {r["sample_id"] for r in samples})
            by_sample = {r["sample_id"]: r for r in samples}
            self.assertEqual(by_sample["BATX_5"]["source_column_label"], "BBATX_5")
            self.assertEqual(by_sample["BATX_3"]["source_column_label"], "BATX_3")
            self.assertEqual(by_sample["BATX_5"]["taxon_id"], "NCBITaxon:8725")
            self.assertFalse(by_sample["BATX_5"]["venom_gland_flag"])
            self.assertFalse(by_sample["BATX_5"]["participant_measurements"])
            by_iso = {r["peptide_id"]: r for r in entities}
            self.assertEqual(by_iso["BATXCTL1"]["s2_peptide_row_count"], 2)
            self.assertEqual(by_iso["BATXCTL1"]["source_row_label"], "BATXCTL01")
            self.assertEqual(by_iso["BATXHYAL1"]["s2_peptide_row_count"], 1)
            self.assertEqual(by_iso["BATXHYAL1"]["mapping_status"], "held_no_pinned_uniprot_map")
            self.assertTrue(all(r["uniprot_accession"] is None for r in entities))

            query = ps.query_tables(
                (out_dir / ps.TABLES[0], out_dir / ps.TABLES[1], out_dir / ps.TABLES[2]),
                temporary=root,
            )
            self.assertEqual(query["joined_rows"], 4)
            self.assertEqual(query["distinct_samples"], 2)
            self.assertEqual(query["distinct_isoforms"], 2)
            self.assertEqual(query["distinct_families"], 2)
            self.assertEqual(query["held_no_pinned_uniprot_map"], 2)
            self.assertEqual(query["sum_intensity"], 12000.0)
            self.assertEqual(query["sum_exclusive_unique_intensity"], 1460.0)

            raw_files = {name: (out_dir / name).read_bytes() for name in ps.TABLES}
            for extra in ("NOTICE.md", "normalization.json", "manifest.json", "provenance.json"):
                raw_files[extra] = extra.encode("utf-8")
            payloads = [
                SimpleNamespace(
                    path_in_repo=f"silver/proteomics/{ps.DATASET_ID}/{'a' * 64}/{name}",
                    size_bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                )
                for name, data in raw_files.items()
            ]

            def fake_fetch(_rev: str, path_in_repo: str, _size: int, _sha: str, dest: Path) -> None:
                dest.write_bytes(raw_files[Path(path_in_repo).name])

            self.assertEqual(
                ps.receive_public(
                    payloads, "b" * 40, root / "recv", root=ps.ROOT, fetcher=fake_fetch
                ),
                query,
            )

            def bad_fetch(_rev: str, path_in_repo: str, _size: int, _sha: str, dest: Path) -> None:
                data = raw_files[Path(path_in_repo).name]
                if path_in_repo.endswith("NOTICE.md"):
                    data = b"TAMPERED!"
                dest.write_bytes(data)

            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                ps.receive_public(
                    payloads, "b" * 40, root / "recv-bad", root=ps.ROOT, fetcher=bad_fetch
                )

    def test_convert_rejects_bad_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            s1, s1_sha, s2, s2_sha = _synthetic_pair(root)

            with self.assertRaisesRegex(ValueError, "S1 sha256 mismatch"):
                ps.convert_proteomics(
                    s1,
                    s2,
                    root / "bad-sha",
                    s1_sha256="0" * 64,
                    s2_sha256=s2_sha,
                    animals=self.animals,
                    groups=self.groups,
                    singletons=self.singletons,
                )
            self.assertFalse((root / "bad-sha").exists())

            s1_link = root / "s1-link.xlsx"
            s1_link.symlink_to(s1)
            with self.assertRaisesRegex(ValueError, "symlinked S1"):
                ps.convert_proteomics(
                    s1_link,
                    s2,
                    root / "bad-link",
                    s1_sha256=s1_sha,
                    s2_sha256=s2_sha,
                    animals=self.animals,
                    groups=self.groups,
                    singletons=self.singletons,
                )

            cases = (
                ("bad-closure", {"tot_hyal": 1999.0}, "measurement identity mismatch"),
                ("bad-fam-total", {"tot_ctl_row6": 3999.0}, "measurement identity mismatch"),
                ("bad-repeated", {"tot_rep123": 3999.0}, "measurement identity mismatch"),
                ("missing-s2-sheet", {"s2_sheets": ("BATXCTL1",)}, "S1/S2 isoform identities"),
                ("neg-value", {"tot_ctl1": -1.0}, "negative measurement"),
                ("nan-value", {"tot_ctl1": "NaN"}, "nonnumeric measurement"),
                ("unknown-animal", {"animal2_header": "BBATX_8"}, "unknown animal column"),
            )
            for label, kwargs, msg in cases:
                with self.subTest(case=label):
                    sub = root / label
                    sub.mkdir()
                    p1, h1, p2, h2 = _synthetic_pair(sub, **kwargs)  # type: ignore[arg-type]
                    out = sub / "out"
                    with self.assertRaisesRegex(ValueError, msg):
                        ps.convert_proteomics(
                            p1,
                            p2,
                            out,
                            s1_sha256=h1,
                            s2_sha256=h2,
                            animals=self.animals,
                            groups=self.groups,
                            singletons=self.singletons,
                        )
                    self.assertFalse(out.exists())

            occupied = root / "occupied"
            occupied.mkdir()
            with self.assertRaisesRegex(ValueError, "occupied"):
                ps.convert_proteomics(
                    s1,
                    s2,
                    occupied,
                    s1_sha256=s1_sha,
                    s2_sha256=s2_sha,
                    animals=self.animals,
                    groups=self.groups,
                    singletons=self.singletons,
                )

    def test_load_manifest_rejects_duplicates_and_bad_schema(self) -> None:
        base_manifest = {
            "schema_version": 1,
            "repo_id": ps.HUB_REPOSITORY,
            "release_id": ps.RELEASE_ID,
            "objects": [
                {"path_in_repo": ps.S1_PATH, "size_bytes": ps.S1_SIZE, "sha256": ps.S1_SHA256},
                {"path_in_repo": ps.S2_PATH, "size_bytes": ps.S2_SIZE, "sha256": ps.S2_SHA256},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest_path = root / ps.RELEASE_MANIFEST
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(
                '{"schema_version": 1, "schema_version": 1, "objects": []}', encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                ps._load_manifest(root)
            for bad_schema in (2, True):
                manifest_path.write_text(
                    json.dumps({**base_manifest, "schema_version": bad_schema}), encoding="utf-8"
                )
                with self.assertRaisesRegex(ValueError, "schema"):
                    ps._load_manifest(root)
            dup_objects = [*base_manifest["objects"], base_manifest["objects"][0]]
            manifest_path.write_text(
                json.dumps({**base_manifest, "objects": dup_objects}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "duplicate manifest path_in_repo"):
                ps._load_manifest(root)

    def test_receive_public_rejects_invalid_size_or_sha256(self) -> None:
        names = (*ps.TABLES, "NOTICE.md", "normalization.json", "manifest.json", "provenance.json")
        base = [
            SimpleNamespace(
                path_in_repo=f"silver/proteomics/{ps.DATASET_ID}/{'a' * 64}/{name}",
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
                ("bool-size", {"size_bytes": True}),
                ("short-sha", {"sha256": "abc"}),
                ("upper-sha", {"sha256": "A" * 64}),
            ):
                bad = list(base)
                bad[0] = SimpleNamespace(**{**vars(base[0]), **override})
                with self.assertRaisesRegex(ValueError, "invalid remote object"):
                    ps.receive_public(bad, "b" * 40, root / label, root=ps.ROOT, fetcher=fail_fetch)

    def test_generate_verifies_hash_before_parsing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "work"

            def mismatch_fetch(_rev: str, _path: str, size: int, _sha: str, dest: Path) -> None:
                dest.write_bytes(b"x" * size)

            with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                ps.generate(work, root=ps.ROOT, fetcher=mismatch_fetch)
            self.assertFalse(work.exists())

    def test_hub_resolve_url_rejects_traversal(self) -> None:
        with self.assertRaisesRegex(ValueError, "invalid immutable Hub revision"):
            ps.hub_resolve_url("main", ps.S1_PATH)
        with self.assertRaisesRegex(ValueError, "invalid repository path"):
            ps.hub_resolve_url("a" * 40, "../secret")
        self.assertTrue(
            ps.hub_resolve_url("a" * 40, ps.S1_PATH).startswith("https://huggingface.co/datasets/")
        )

    def test_download_once_and_fetch_hub_object_retries(self) -> None:
        payload = b"hello world"
        sha = hashlib.sha256(payload).hexdigest()

        class FakeResponse:
            def __init__(
                self,
                body: bytes,
                *,
                scheme_url: str = "https://hf.co/x",
                cl: str | None = None,
            ) -> None:
                self._buf = io.BytesIO(body)
                self._url = scheme_url
                self.status = 200
                self.headers = {
                    "Content-Length": cl if cl is not None else str(len(body)),
                    "Content-Encoding": "identity",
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
            with patch("urllib.request.urlopen", return_value=FakeResponse(payload)):
                ps._download_once("a" * 40, ps.S1_PATH, len(payload), sha, dest)
            self.assertEqual(dest.read_bytes(), payload)

            bad_dest = Path(td) / "bad.bin"
            with patch("urllib.request.urlopen", return_value=FakeResponse(b"wrong-bytes")):
                with self.assertRaisesRegex(ValueError, "sha256 mismatch"):
                    ps._download_once("a" * 40, ps.S1_PATH, len(payload), sha, bad_dest)
            self.assertFalse(bad_dest.exists())

            short_dest = Path(td) / "short.bin"
            with patch(
                "urllib.request.urlopen",
                return_value=FakeResponse(b"short", cl=str(len(payload))),
            ):
                with self.assertRaises(IncompleteRead):
                    ps._download_once("a" * 40, ps.S1_PATH, len(payload), sha, short_dest)
            self.assertFalse(short_dest.exists())

            retry_dest = Path(td) / "retry.bin"
            with (
                patch.object(ps, "_download_once", side_effect=[OSError("transient"), None]) as dl,
                patch("time.sleep") as sleep_mock,
            ):
                ps.fetch_hub_object("a" * 40, ps.S1_PATH, len(payload), sha, retry_dest)
            self.assertEqual(dl.call_count, 2)
            sleep_mock.assert_called_once_with(1)

    def test_generate_success_path_with_mocked_conversion_and_query(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "work"
            fake_stats = {
                "samples": ps.EXPECTED_SAMPLES,
                "isoforms": ps.EXPECTED_ISOFORMS,
                "families": ps.EXPECTED_FAMILIES,
                "rows": ps.EXPECTED_ROWS,
                "held_no_pinned_uniprot_map": ps.EXPECTED_ISOFORMS,
                "s1_isoforms": ps.EXPECTED_ISOFORMS,
                "s2_isoform_sheets": ps.EXPECTED_ISOFORMS,
                "s2_peptide_rows": ps.EXPECTED_S2_PEPTIDE_ROWS,
                "sum_intensity": ps.EXPECTED_TOTAL_SUM,
                "sum_exclusive_unique_intensity": ps.EXPECTED_EXCLUSIVE_SUM,
            }
            fake_files = {name: {"size_bytes": 10, "sha256": "a" * 64} for name in ps.TABLES}
            fake_query = {
                "joined_rows": ps.EXPECTED_ROWS,
                "distinct_samples": ps.EXPECTED_SAMPLES,
                "distinct_isoforms": ps.EXPECTED_ISOFORMS,
                "distinct_families": ps.EXPECTED_FAMILIES,
                "held_no_pinned_uniprot_map": ps.EXPECTED_ISOFORMS,
                "sum_intensity": ps.EXPECTED_TOTAL_SUM,
                "sum_exclusive_unique_intensity": ps.EXPECTED_EXCLUSIVE_SUM,
                "result_sha256": "b" * 64,
            }

            def fake_fetch(_rev: str, _path: str, size: int, _sha: str, dest: Path) -> None:
                dest.write_bytes(b"x" * size)

            with (
                patch.object(ps, "verify_pinned_file"),
                patch.object(
                    ps,
                    "convert_proteomics",
                    return_value={"stats": fake_stats, "files": fake_files},
                ),
                patch.object(ps, "query_tables", return_value=fake_query),
            ):
                result = ps.generate(work, root=ps.ROOT, fetcher=fake_fetch)
            self.assertEqual(result["query"], fake_query)
            self.assertEqual(result["stats"], fake_stats)
            self.assertEqual(result["hub_revision"], ps.HUB_REVISION)


if __name__ == "__main__":
    unittest.main()
