#!/usr/bin/env python3
"""Tests for scripts/layered_hybrid_graphrag.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import layered_hybrid_graphrag as lhg  # noqa: E402


class TestLayeredHybridGraphRAG(unittest.TestCase):
    def test_build_verify_query_and_merge_gold(self) -> None:
        snap = lhg.build_layered_graphrag(ROOT)
        ok, errs = lhg.verify_graph_gate(snap)
        self.assertTrue(ok, errs)
        self.assertEqual(snap["hub_repository"], "edithatogo/rare-omics-atlas")
        self.assertTrue(snap["zero_local_retention"])
        self.assertFalse(snap["scientific_admission"])
        l2 = snap["layers"]["layer_2_study_context"]
        self.assertEqual(len(l2["evidence"]), l2["evidence_count"])
        cohort_nodes = [n for n in l2["nodes"] if n["kind"] == "cohort"]
        self.assertTrue(any(n["attrs"].get("disease_context") for n in cohort_nodes))
        self.assertTrue(any(n["evidence"] for n in cohort_nodes))
        file_nodes = [n for n in l2["nodes"] if n["kind"] == "file"]
        self.assertTrue(
            any(
                n["attrs"].get("sha256")
                and n["attrs"].get("repo_id")
                and n["attrs"].get("revision")
                and n["attrs"].get("redistribution_basis")
                for n in file_nodes
            )
        )

        hits = lhg.hybrid_query(snap, "Kabuki methylation", top_k=5)
        self.assertTrue(hits)
        self.assertLessEqual(len(hits), 5)
        self.assertIn("neighbors", hits[0])

        gold_edge = {
            "cell_id": "b" * 64,
            "freeze_sha256": None,
            "tranche_id": "methylation_cpg",
            "source_dataset_id": "gse97362",
            "target_dataset_id": "gse116300",
            "tier": "exploratory_atlas",
            "metric": "contract_readiness_concordance",
            "direction": "unassessed_metadata_only",
        }
        rev = lhg.input_graph_rev(snap)
        receipt = lhg.metadata_receipt(gold_edge, rev)
        gold_edge["evidence_sha256"] = receipt["evidence_sha256"]
        updated = lhg.merge_gold_edges(snap, [gold_edge], [receipt])
        self.assertEqual(updated, lhg.merge_gold_edges(updated, [gold_edge], [receipt]))
        for change in (
            {"source_dataset_id": "absent"},
            {"direction": "increased"},
            {"tranche_id": ""},
            {"freeze_sha256": "a" * 64},
            {"cell_id": "bad"},
            {"evidence_sha256": "f" * 64},
            {"q_value": 0.01},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                lhg.merge_gold_edges(snap, [{**gold_edge, **change}], [receipt])
        with self.assertRaisesRegex(ValueError, "Gold receipts"):
            lhg.merge_gold_edges(snap, [gold_edge], [{**receipt, "scientific_admission": True}])
        altered = {**gold_edge, "tranche_id": "another"}
        second = lhg.metadata_receipt(altered, rev)
        altered["evidence_sha256"] = second["evidence_sha256"]
        with self.assertRaisesRegex(ValueError, "Contradictory"):
            lhg.merge_gold_edges(updated, [altered], [second])
        with self.assertRaisesRegex(ValueError, "Invalid Gold edge"):
            lhg.merge_gold_edges(snap, [None])
        self.assertNotEqual(updated["snapshot_id"], snap["snapshot_id"])
        self.assertEqual(len(snap["layers"]["layer_3_gold_results"]["edges"]), 0)
        self.assertEqual(len(updated["layers"]["layer_3_gold_results"]["edges"]), 1)
        ok2, errs2 = lhg.verify_graph_gate(updated)
        self.assertTrue(ok2, errs2)

    def test_graph_semantics_survive_resealing(self):
        snap = lhg.build_layered_graphrag(ROOT)

        def errors():
            snap["snapshot_id"] = lhg._canonical_sha256(
                {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
            )
            ok, reasons = lhg.verify_graph_gate(snap)
            self.assertFalse(ok)
            return " ".join(reasons)

        snap["scientific_admission"] = True
        self.assertIn("cannot admit", errors())
        snap["scientific_admission"] = False
        gold = snap["layers"]["layer_3_gold_results"]
        gold["receipts"].append({"cell_id": "orphan"})
        self.assertIn("receipts", errors())
        gold["receipts"].clear()
        provenance = snap["layers"]["layer_0_provenance"]
        provenance["edges"][0]["target"] = "absent"
        self.assertIn("endpoint", errors())
        provenance["nodes"].append(None)
        self.assertIn("node identity", errors())

    def test_gate_query_and_merge_error_paths(self) -> None:
        snap = lhg.build_layered_graphrag(ROOT)

        tampered: dict[str, Any] = json.loads(json.dumps(snap))
        tampered["schema_version"] = 2
        tampered["graph_complete"] = False
        tampered["layers"]["layer_3_gold_results"] = {}
        ok, errs = lhg.verify_graph_gate(tampered)
        self.assertFalse(ok)
        self.assertGreaterEqual(len(errs), 3)

        bad_layers: dict[str, Any] = json.loads(json.dumps(snap))
        bad_layers["layers"] = "not_a_dict"
        ok_l, _ = lhg.verify_graph_gate(bad_layers)
        self.assertFalse(ok_l)

        empty_l0: dict[str, Any] = json.loads(json.dumps(snap))
        empty_l0["layers"]["layer_0_provenance"] = {"nodes": [], "edges": []}
        empty_l0["layers"]["layer_1_biological_anchors"] = "missing"
        ok_e, errs_e = lhg.verify_graph_gate(empty_l0)
        self.assertFalse(ok_e)
        self.assertIn("missing layer_1_biological_anchors", errs_e)

        with self.assertRaisesRegex(ValueError, "Graph gate failed"):
            lhg.hybrid_query(tampered, "kabuki")
        with self.assertRaisesRegex(ValueError, "top_k"):
            lhg.hybrid_query(snap, "kabuki", top_k=0)
        with self.assertRaisesRegex(ValueError, "Unknown layer"):
            lhg.hybrid_query(snap, "kabuki", layers=["layer_99"])
        with self.assertRaisesRegex(ValueError, "Graph gate failed"):
            lhg.merge_gold_edges(tampered, [])
        with self.assertRaisesRegex(ValueError, "Invalid Gold edge"):
            lhg.merge_gold_edges(snap, [{"cell_id": "x"}])

    def test_cli_subcommands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            snap_path = Path(tmp) / "graphrag.json"
            query_out = Path(tmp) / "query.json"
            self.assertEqual(lhg.main(["build", "--root", str(ROOT), "--out", str(snap_path)]), 0)
            self.assertEqual(lhg.main(["verify-gate", "--snapshot", str(snap_path)]), 0)
            self.assertEqual(
                lhg.main(
                    [
                        "query",
                        "--snapshot",
                        str(snap_path),
                        "--query",
                        "venom",
                        "--out",
                        str(query_out),
                    ]
                ),
                0,
            )
            q_data = json.loads(query_out.read_text(encoding="utf-8"))
            self.assertIn("results", q_data)

            self.assertEqual(
                lhg.main(["verify-gate", "--snapshot", str(Path(tmp) / "nope.json")]), 1
            )
            snap = json.loads(snap_path.read_text(encoding="utf-8"))
            snap["graph_complete"] = False
            snap_path.write_text(json.dumps(snap), encoding="utf-8")
            self.assertEqual(lhg.main(["verify-gate", "--snapshot", str(snap_path)]), 1)


if __name__ == "__main__":
    unittest.main()
