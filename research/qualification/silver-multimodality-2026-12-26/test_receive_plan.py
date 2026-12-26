"""Offline checks for the exact four read-only Silver publications."""

from __future__ import annotations

import copy
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

import receive_plan as check


class TestReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = check.gs.graph.build_layered_graphrag(check.gs.ROOT)

    def test_publication_rows_are_checked_at_their_own_revision(self):
        tables = check.selected(self.graph)
        self.assertEqual(len(tables), 13)
        self.assertEqual(len({uri for _, uri, _ in tables}), 13)
        answers = {
            "clinical_aggregate": [12, 1, 12],
            "methylation": [13_922_864, 17, 818_992],
            "source_index": [50],
            "pgx_reference": [214_764, 32, 16],
            "expression": [4_825_344, 192, 25_132],
        }
        expected = {}
        for _run, uri, obj in tables:
            self.assertEqual(uri.split("/", 5)[5], obj["path_in_repo"])
            name = obj["path_in_repo"].split("/")[-1].removesuffix(".parquet")
            family = "source_index" if name == "source_index" else obj["path_in_repo"].split("/")[1]
            column = (
                0
                if name == "source_index"
                else ("features", "sample_metadata", "feature_entity_map").index(name)
            )
            expected[uri] = answers[family][column]
        db = Mock()

        def query(sql, params):
            self.assertEqual(sql, "SELECT count(*) FROM read_parquet(?)")
            (address,) = params
            return Mock(fetchall=lambda: [(expected[address],)])

        db.execute.side_effect = query
        with patch.object(check, "prefix", return_value=b"PAR1") as get:
            observed = check.read_tables(tables, db)
        self.assertEqual([r["rows"] for r in observed], [expected[uri] for _, uri, _ in tables])
        self.assertEqual(db.execute.call_count, 13)
        self.assertEqual(get.call_count, 13)
        for call, (_, uri, obj) in zip(get.call_args_list, tables, strict=True):
            url = uri.replace("hf://", "https://huggingface.co/").replace("@", "/resolve/")
            self.assertEqual(call.args, (url, obj["size_bytes"], 4))
        self.assertNotIn("hf://", json.dumps(observed))

    def test_omissions_uri_swaps_and_joint_resolver_drift_fail_closed(self):
        graph = copy.deepcopy(self.graph)
        refs = [
            n["received_silver"]
            for n in graph["layers"]["layer_0_provenance"]["nodes"]
            if "received_silver" in n
        ]
        self.assertEqual(len(refs), 4)
        a, b, *_ = refs
        a["table_uris"]["features"] = b["table_uris"]["features"]
        with self.assertRaises(ValueError):
            check.selected(graph)
        # Even if an upstream gate accepts a changed object and its new address,
        # an independent fixed allowlist must reject the transfer target.
        graph = copy.deepcopy(self.graph)
        item = next(
            n["received_silver"]
            for n in graph["layers"]["layer_0_provenance"]["nodes"]
            if "received_silver" in n
        )
        obj = next(o for o in item["objects"] if o["path_in_repo"].endswith("features.parquet"))
        with patch.object(check.gs.graph, "verify_graph_gate", return_value=(True, [])):
            prior = item["hub_revision"]
            item["hub_revision"] = "0" * 40
            for table, uri in list(item["table_uris"].items()):
                item["table_uris"][table] = uri.replace(prior, item["hub_revision"])
            if "source_index_uri" in item:
                item["source_index_uri"] = item["source_index_uri"].replace(
                    prior, item["hub_revision"]
                )
            with self.assertRaisesRegex(ValueError, "Silver selection changed"):
                check.selected(graph)
            item["objects"].remove(obj)
            with self.assertRaisesRegex(ValueError, "Missing Silver object"):
                check.selected(graph)

    def test_untrusted_environment_stops_before_observation(self):
        with (
            patch.dict(check.os.environ, {"GITHUB_ACTIONS": "false"}),
            patch.object(check.gs, "read_record") as load,
        ):
            with self.assertRaises(ValueError):
                check.check()
            load.assert_not_called()

    def test_bad_prefix_or_count_and_native_errors(self):
        tables = check.selected(self.graph)
        db = Mock()
        with patch.object(check, "prefix", return_value=b"PAR2"):
            with self.assertRaises(ValueError):
                check.read_tables(tables, db)
            db.execute.assert_not_called()
        with patch.object(check, "prefix", return_value=b"PAR1"):
            for rows in ([], [(0,)], [(1,), (2,)]):
                db.execute.return_value.fetchall.return_value = rows
                with self.assertRaises(ValueError):
                    check.read_tables(tables, db)
            small = [
                r
                for r in tables
                if r[0] == 50564610729 and r[1].endswith("sample_metadata.parquet")
            ]
            self.assertEqual(len(small), 1)
            db.execute.return_value.fetchall.return_value = [(True,)]
            with self.assertRaises(ValueError):
                check.read_tables(small, db)
        output = io.StringIO()
        with (
            patch.object(check, "check", side_effect=OSError("redact this detail")),
            redirect_stdout(output),
        ):
            self.assertEqual(check.main(), 1)
        self.assertEqual(
            json.loads(output.getvalue()), {"verified": False, "failure_type": "OSError"}
        )

    def test_remote_prefix_must_point_to_the_sealed_table(self):
        tables = check.selected(self.graph)
        with (
            patch.object(check, "source_url", return_value="https://example.invalid/other"),
            patch.object(check, "prefix") as get,
        ):
            with self.assertRaisesRegex(ValueError, "Different Silver destination"):
                check.read_tables(tables, Mock())
            get.assert_not_called()
