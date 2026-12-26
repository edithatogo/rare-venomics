"""Offline numerical and disclosure checks on invented data and public facts only."""

import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb
import public_projection as projection
import pyarrow.parquet as pq
import qualify


class TestPublicProjection(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.plan = projection.ms.plan()
        self.item = projection.public_source(self.plan)
        self.assertEqual(self.item["accession"], "GSE299394")

    def example(self, *, bad_key=False, unpaired=False):
        f = self.work / "example.gz"
        names = [f"TEST_{i}" for i in range(17)]
        header = ["ID_REF"] + [f"{n}_Beta" for n in names] + [f"{n}_detP" for n in names]
        if unpaired:
            header[-1] = "WRONG_detP"
        probe = "LABEL" if bad_key else "cg00000001"
        data = "\t".join(header) + "\n" + "\t".join([probe] + ["0.25", "0.5"] * 17) + "\n"
        raw = gzip.compress(data.encode())
        f.write_bytes(raw)
        profile = {k: v for k, v in self.item["profile"].items() if not k.startswith("expanded_")}
        item = self.item | {
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "profile": profile,
        }
        tables = self.work / "out"
        stats = projection.matrix.convert(f, tables, item, ["GPL21145"])
        return item, tables, stats

    def test_public_source_is_closed(self):
        for key, value in (
            ("sha256", "b" * 64),
            ("accession", "OTHER"),
            ("size_bytes", 1),
            ("filename", "GSE_OTHER.gz"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                projection.public_source({"objects": [self.item | {key: value}]})
        with self.assertRaises(ValueError):
            projection.public_source({"objects": [self.item, self.item]})

    def test_typed_projection_and_bounded_query(self):
        item, tables, stats = self.example()
        projection.disclosure_check(tables, item, stats)
        result = projection.query([tables / name for name in projection.matrix.TABLES])
        self.assertEqual(result["technical_keys"], 17)
        self.assertEqual(result["joined_rows"], 17)
        self.assertNotIn("TEST", str(result))
        self.assertNotIn("cg00000001", str(result))
        self.assertEqual(result["row_limit"], 18)
        with self.assertRaises(ValueError):
            projection.disclosure_check(tables, item, stats | {"unpaired_columns": 1})

    def test_rejects_an_unrecognised_probe(self):
        item, tables, stats = self.example(bad_key=True)
        with self.assertRaises(ValueError):
            projection.disclosure_check(tables, item, stats)

    def test_rejects_mispaired_detector(self):
        item, tables, stats = self.example(unpaired=True)
        with self.assertRaises(ValueError):
            projection.disclosure_check(tables, item, stats)

    def test_rejects_unreviewed_metadata(self):
        item, tables, stats = self.example()
        f = tables / "sample_metadata.parquet"
        t = pq.read_table(f)
        pq.write_table(t.append_column("unreviewed", t["sample_id"]), f)
        with self.assertRaises(ValueError):
            projection.disclosure_check(tables, item, stats)
        pq.write_table(t.set_column(t.column_names.index("tissue"), "tissue", t["sample_id"]), f)
        with self.assertRaises(ValueError):
            projection.disclosure_check(tables, item, stats)

    def test_rejects_hidden_file_and_field_metadata(self):
        item, tables, stats = self.example()
        for name in projection.matrix.TABLES:
            path = tables / name
            original = pq.read_table(path)
            field = original.schema.field(0).with_metadata({"note": "TEST_LABEL"})
            for changed in (
                original.replace_schema_metadata({"extra": "TEST_LABEL"}),
                original.set_column(0, field, original.column(0)),
            ):
                pq.write_table(changed, path)
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "public_metadata"):
                    projection.disclosure_check(tables, item, stats)
            pq.write_table(original, path)

    def test_index_reproduces_the_hosted_release_identity(self):
        profile = json.loads(Path(__file__).with_name("normalization.json").read_bytes())
        expected = profile["files"][projection.INDEX]
        path = self.work / projection.INDEX
        table = projection.source_index(self.plan)
        pq.write_table(table, path, compression="zstd")
        projection.check_metadata(path)
        self.assertTrue(pq.read_table(path).equals(table))
        self.assertEqual(path.stat().st_size, expected["size_bytes"])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected["sha256"])

    def test_index_is_factual_and_complete(self):
        index = projection.source_index(self.plan)
        self.assertEqual(len(index), 50)
        self.assertEqual(len(set(index["source_sha256"].to_pylist())), 50)
        self.assertFalse(
            {"sample_id", "probe_id", "beta_value", "tissue", "condition", "batch"}
            & set(index.column_names)
        )
        self.assertEqual(sum(i or 0 for i in index["idat_members"].to_pylist()), 2964)
        self.assertEqual(index["numerical_release"].to_pylist().count(True), 1)
        self.assertEqual(index["numerical_scope"].to_pylist().count("technical_receipt_only"), 23)
        self.assertEqual(index["source_channels"].null_count, 26)
        for r in index.to_pylist():
            if r["numerical_release"]:
                self.assertEqual(r["numerical_scope"], "reviewed_cell_line")
                self.assertEqual(r["source_channels"], ["beta_value", "detection_p_value"])
                self.assertEqual(r["channel_units"], ["fraction", "probability"])
            if r["source_channels"]:
                self.assertEqual(len(r["source_channels"]), len(r["channel_units"]))
        out = self.work / "index.parquet"
        pq.write_table(index, out, compression="zstd")
        self.assertTrue(index.equals(pq.read_table(out)))
        with duckdb.connect() as db:
            self.assertEqual(db.read_parquet(str(out)).count("*").fetchall(), [(50,)])

    def test_only_reviewed_metadata_can_exit_live_preflight(self):
        item, tables, stats = self.example()
        files = {
            p.name: {"size_bytes": p.stat().st_size, "sha256": projection.sha(p)}
            for p in tables.iterdir()
        }
        # Use an invented dataset internally. The real source guard remains mandatory.
        self.assertEqual(
            qualify.preflight(tables, self.plan, item, stats, files), {"status": "held"}
        )
        with patch.object(projection, "public_source", return_value=item):
            answer = qualify.preflight(tables, self.plan, item, stats, files)
        self.assertEqual(answer["status"], "verified")
        self.assertEqual(set(answer["files"]), set(files) | {"NOTICE.md", "source_index.parquet"})
        self.assertEqual(answer["query"]["technical_keys"], 17)
        self.assertNotIn("TEST_", str(answer))
        with patch.object(projection, "check", side_effect=RuntimeError("PRIVATE_FOR_TEST")):
            self.assertEqual(
                qualify.preflight(tables, self.plan, item, stats, files), {"status": "held"}
            )

    def test_generated_tables_are_rechecked(self):
        item, tables, stats = self.example()
        with (
            patch.object(projection, "public_source", return_value=item),
            patch.object(projection, "hosted"),
            patch.object(projection, "verify_metadata"),
            patch.object(
                projection,
                "fetch",
                side_effect=lambda s, r, p: p.write_bytes((self.work / "example.gz").read_bytes()),
            ),
        ):
            result = projection.generate(self.work / "fixture")
        self.assertEqual(stats, result["stats"])
        self.assertEqual(result["query"]["joined_rows"], 17)
        self.assertEqual(len(result["files"]), 4)

    def test_remote_needs_all_eight_objects_and_immutable_queries(self):
        from types import SimpleNamespace

        calls = []

        def download(record, revision, path):
            calls.append((revision, record["path_in_repo"]))
            if path.name == projection.INDEX:
                pq.write_table(projection.source_index(self.plan), path)

        names = [
            *projection.matrix.TABLES,
            projection.INDEX,
            "NOTICE.md",
            "normalization.json",
            "manifest.json",
            "provenance.json",
        ]
        args = [
            SimpleNamespace(path_in_repo="silver/" + name, size_bytes=4, sha256="d" * 64)
            for name in names
        ]
        with (
            patch.object(projection, "hosted"),
            patch.object(projection, "fetch", side_effect=download),
            patch.object(projection, "query", return_value={"joined_rows": 17}) as query,
        ):
            result = projection.receive_public(args, "a" * 40, self.work / "fixture")
            self.assertEqual(result["joined_rows"], 17)
            self.assertTrue(query.call_args.kwargs["remote"])
            self.assertEqual(len(calls), 8)
            self.assertTrue(all("/" + "a" * 40 + "/" in url for url in query.call_args.args[0]))
            with self.assertRaises(ValueError):
                projection.receive_public(args[:7], "a" * 40, self.work / "fixture")
            args[3].size_bytes = 512 * 1024**2
            with self.assertRaises(ValueError):
                projection.receive_public(args, "a" * 40, self.work / "fixture")
            self.assertEqual(len(calls), 8)
