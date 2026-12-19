#!/usr/bin/env python3
"""Tests for scripts/factorial_pipeline.py."""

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

import factorial_pipeline as fp  # noqa: E402
import layered_hybrid_graphrag as lhg  # noqa: E402


class TestFactorialPipeline(unittest.TestCase):
    def test_plan_execute_delta_skip_and_merge_roundtrip(self) -> None:
        cfg = fp.load_analysis_tranches(ROOT)
        snap = lhg.build_layered_graphrag(ROOT)

        c1 = fp.compute_cell_id(
            "methylation_cpg", "1.0.0", {"a": 1}, ["b", "a"], snap["snapshot_id"]
        )
        c2 = fp.compute_cell_id(
            "methylation_cpg", "1.0.0", {"a": 1}, ["a", "b"], snap["snapshot_id"]
        )
        self.assertEqual(c1, c2)

        plan = fp.plan_factorial_cells(snap, cfg)
        self.assertGreater(plan["status_counts"]["scheduled"], 0)
        self.assertGreater(plan["status_counts"]["not_applicable"], 0)
        self.assertGreater(plan["status_counts"]["held"], 0)

        pairs = [c for c in plan["cells"] if c["mode"] == "pairwise"]
        self.assertTrue(pairs)
        self.assertTrue(all(c["status"] == "held" for c in pairs))
        with self.assertRaisesRegex(ValueError, "Cache lacks"):
            fp.plan_factorial_cells(snap, cfg, existing_cell_ids={pairs[0]["cell_id"]})
        held = fp.execute_shard(snap, plan, tranche_id="cross_layer_concordance")
        self.assertEqual(held["status"], "no_scheduled_cells")
        self.assertEqual(len(pairs), held["tranche_dispositions"]["held"])
        self.assertEqual(held["gold_edges"], [])

        # Execute one shard + confirmatory tier
        res = fp.execute_shard(snap, plan, tranche_id="methylation_cpg", shard_index=0)
        self.assertGreater(res["executed_count"], 0)
        self.assertFalse(res["receipts"][0]["scientific_admission"])
        ok, errs = lhg.verify_graph_gate(res["updated_snapshot"])
        self.assertTrue(ok, errs)

        config = dict(tier="confirmatory", freeze_sha256="f" * 64)
        conf = fp.execute_shard(
            snap,
            fp.plan_factorial_cells(snap, cfg, **config),
            tranche_id="cross_layer_concordance",
            shard_index=0,
            tier="confirmatory",
            freeze_sha256="f" * 64,
        )
        self.assertEqual(conf["executed_count"], 0)

        # Re-planning against updated_snapshot preserves input graph_rev & skips cached cells
        done_ids = {e["cell_id"] for e in res["gold_edges"]}
        replan = fp.plan_factorial_cells(res["updated_snapshot"], cfg, existing_cell_ids=done_ids)
        self.assertEqual(replan["graph_rev"], plan["graph_rev"])
        self.assertEqual(replan["status_counts"]["skipped_cached"], res["executed_count"])

        # Confirmatory run on same tranche does not overwrite exploratory Gold edges
        conf_same = fp.execute_shard(
            res["updated_snapshot"],
            fp.plan_factorial_cells(snap, cfg, tier="confirmatory", freeze_sha256="e" * 64),
            tranche_id="methylation_cpg",
            shard_index=0,
            tier="confirmatory",
            freeze_sha256="e" * 64,
        )
        self.assertEqual(
            len(conf_same["updated_snapshot"]["layers"]["layer_3_gold_results"]["edges"]),
            res["executed_count"] + conf_same["executed_count"],
        )

    def test_pair_requires_evidence_and_execution_rechecks_plan(self):
        cfg = fp.load_analysis_tranches(ROOT)
        snap = lhg.build_layered_graphrag(ROOT)
        plan = fp.plan_factorial_cells(snap, cfg)
        for changes in ({"tier": "invalid"}, {"tier": "confirmatory"}, {"freeze_sha256": "a" * 64}):
            with self.assertRaises(ValueError):
                fp.plan_factorial_cells(snap, cfg, **changes)
        for args in (
            {"tranche_id": "unknown"},
            {"tranche_id": "methylation_cpg", "shard_index": 999},
            {"tranche_id": "all", "tier": "confirmatory", "freeze_sha256": "0" * 64},
        ):
            with self.assertRaises(ValueError):
                fp.execute_shard(snap, plan, **args)
        plan["shards"][0]["cell_ids"].append(
            next(c["cell_id"] for c in plan["cells"] if c["status"] == "held")
        )
        plan["plan_sha256"] = fp._canonical_sha256(
            {k: v for k, v in plan.items() if k != "plan_sha256"}
        )
        with self.assertRaisesRegex(ValueError, "Changed factorial plan"):
            fp.execute_shard(snap, plan, tranche_id="all")
        layers = snap["layers"]
        target = next(
            n["id"] for n in layers["layer_2_study_context"]["nodes"] if n["kind"] == "cohort"
        )
        ref = layers["layer_2_study_context"]["evidence"][0]["id"]
        edges = layers["layer_2_study_context"]["edges"]
        for dataset in ("gse97362", "gse116300"):
            edges.append(
                dict(
                    source="dataset:methylation:" + dataset,
                    target=target,
                    relation="has_anchor_bridge",
                    status="confirmed",
                    evidence=[ref],
                )
            )

        def refresh():
            snap["snapshot_id"] = lhg._canonical_sha256(
                {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
            )
            return fp.plan_factorial_cells(snap, cfg)

        self.assertEqual(refresh()["status_counts"], plan["status_counts"])
        cfg["tranches"][-1]["requires_graph_bridge"] = False
        self.assertEqual(refresh()["status_counts"], plan["status_counts"])
        with self.assertRaisesRegex(ValueError, "Stale"):
            fp.execute_shard(snap, plan, tranche_id="all")

    def test_cache_rejects_a_valid_receipt_for_the_wrong_tranche(self):
        cfg = fp.load_analysis_tranches(ROOT)
        snap = lhg.build_layered_graphrag(ROOT)
        plan = fp.plan_factorial_cells(snap, cfg)
        result = fp.execute_shard(snap, plan, tranche_id="methylation_cpg")
        edge = dict(result["gold_edges"][0], tranche_id="regional_pathway")
        receipt = lhg.metadata_receipt(edge, plan["graph_rev"])
        edge["evidence_sha256"] = receipt["evidence_sha256"]
        updated = lhg.merge_gold_edges(snap, [edge], [receipt])
        with self.assertRaisesRegex(ValueError, "Cached Gold metadata"):
            fp.plan_factorial_cells(updated, cfg, existing_cell_ids={edge["cell_id"]})

    def test_error_branches_and_validation(self) -> None:
        cfg = fp.load_analysis_tranches(ROOT)
        snap = lhg.build_layered_graphrag(ROOT)
        plan = fp.plan_factorial_cells(snap, cfg)

        bad_snap: dict[str, Any] = json.loads(json.dumps(snap))
        bad_snap["graph_complete"] = False
        with self.assertRaisesRegex(ValueError, "Graph gate failed"):
            fp.plan_factorial_cells(bad_snap, cfg)

        with self.assertRaisesRegex(ValueError, "shard_size"):
            fp.plan_factorial_cells(snap, cfg, shard_size=0)

        tight_cfg: dict[str, Any] = json.loads(json.dumps(cfg))
        tight_cfg["max_matrix_jobs"] = 1
        with self.assertRaisesRegex(ValueError, "exceeds max_matrix_jobs"):
            fp.plan_factorial_cells(snap, tight_cfg)

        with self.assertRaisesRegex(ValueError, "Unsupported execution tier"):
            fp.execute_shard(snap, plan, tranche_id="methylation_cpg", tier="bad")

        with self.assertRaisesRegex(ValueError, "freeze_sha256"):
            fp.execute_shard(
                snap, plan, tranche_id="methylation_cpg", tier="confirmatory", freeze_sha256="bad"
            )

        with tempfile.TemporaryDirectory() as tmp:
            bad_root = Path(tmp) / "bad"
            (bad_root / "research/registries").mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "Missing"):
                fp.load_analysis_tranches(bad_root)

            t_path = bad_root / "research/registries/analysis-tranches.json"
            t_path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "object"):
                fp.load_analysis_tranches(bad_root)

            t_path.write_text(json.dumps({"schema_version": 2}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "schema_version"):
                fp.load_analysis_tranches(bad_root)

            t_path.write_text(json.dumps({"schema_version": 1, "tranches": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "non-empty list"):
                fp.load_analysis_tranches(bad_root)

            t_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "tranches": [{}],
                        "max_matrix_jobs": 0,
                        "default_shard_size": 1,
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "positive integers"):
                fp.load_analysis_tranches(bad_root)

            t_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "tranches": ["bad"],
                        "max_matrix_jobs": 10,
                        "default_shard_size": 1,
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "must be an object"):
                fp.load_analysis_tranches(bad_root)

            t_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "tranches": [{"id": "x", "mode": "bad"}],
                        "max_matrix_jobs": 10,
                        "default_shard_size": 1,
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Invalid tranche"):
                fp.load_analysis_tranches(bad_root)

    def test_cli_subcommands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            snap_path = Path(tmp) / "snap.json"
            idx_path = Path(tmp) / "existing.json"
            plan_out = Path(tmp) / "plan.json"
            shard_out = Path(tmp) / "shard.json"
            gold_out = Path(tmp) / "gold.json"

            self.assertEqual(lhg.main(["build", "--root", str(ROOT), "--out", str(snap_path)]), 0)
            idx_path.write_text("{}", encoding="utf-8")
            self.assertEqual(
                fp.main(["plan", "--snapshot", str(snap_path), "--existing-index", str(idx_path)]),
                1,
            )
            idx_path.write_text("[]", encoding="utf-8")

            self.assertEqual(
                fp.main(
                    [
                        "plan",
                        "--root",
                        str(ROOT),
                        "--snapshot",
                        str(snap_path),
                        "--existing-index",
                        str(idx_path),
                        "--out",
                        str(plan_out),
                    ]
                ),
                0,
            )
            self.assertEqual(
                fp.main(
                    [
                        "run-shard",
                        "--root",
                        str(ROOT),
                        "--snapshot",
                        str(snap_path),
                        "--tranche-id",
                        "methylation_cpg",
                        "--out",
                        str(shard_out),
                    ]
                ),
                0,
            )
            self.assertEqual(
                fp.main(
                    [
                        "merge-gold",
                        "--root",
                        str(ROOT),
                        "--snapshot",
                        str(snap_path),
                        "--tranche-id",
                        "all",
                        "--out",
                        str(gold_out),
                    ]
                ),
                0,
            )
            self.assertEqual(fp.main(["plan", "--root", str(Path(tmp) / "missing")]), 1)


if __name__ == "__main__":
    unittest.main()
