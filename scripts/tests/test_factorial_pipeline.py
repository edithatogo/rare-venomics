#!/usr/bin/env python3
"""Tests for scripts/factorial_pipeline.py."""

from __future__ import annotations

import gzip
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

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
        references = {
            node["label"]
            for node in snap["layers"]["layer_0_provenance"]["nodes"]
            if node.get("descriptor_kind") == "stream_reference"
        }
        self.assertTrue(references)
        self.assertTrue(
            all(
                c["status"] in {"held", "not_applicable"}
                for c in plan["cells"]
                if c["source_dataset_id"] in references
            )
        )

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

    def test_resealed_graph_cannot_invent_a_dataset_or_omit_a_received_release(self):
        cfg = fp.load_analysis_tranches(ROOT)
        snapshot = lhg.build_layered_graphrag(ROOT)
        for index, node in enumerate(snapshot["layers"]["layer_0_provenance"]["nodes"]):
            if "received_silver" not in node and node.get("descriptor_kind") != "stream_reference":
                continue
            changed = json.loads(json.dumps(snapshot))
            layers = changed["layers"]
            nodes = layers["layer_0_provenance"]["nodes"]
            if "received_silver" in node:
                del nodes[index]
            else:
                nodes[index]["descriptor_kind"] = "dataset"
            study = layers["layer_2_study_context"]
            study["bm25_index"], study["dense_vectors"] = lhg._build_indices(
                {name: layers[name]["nodes"] for name in lhg.INPUT_LAYERS}
            )
            changed["snapshot_id"] = lhg._canonical_sha256(
                {key: changed[key] for key in ("schema_version", "hub_repository", "layers")}
            )
            with (
                self.subTest(node=node["id"]),
                self.assertRaisesRegex(ValueError, "Silver dataset"),
            ):
                fp.plan_factorial_cells(changed, cfg)

    def test_plan_requires_at_least_one_dataset(self):
        snap = lhg.build_layered_graphrag(ROOT)
        for node in snap["layers"]["layer_0_provenance"]["nodes"]:
            if node["kind"] == "silver_dataset":
                node["kind"] = "unregistered"
        snap["snapshot_id"] = lhg._canonical_sha256(
            {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
        )
        with self.assertRaisesRegex(ValueError, "dataset"):
            fp.plan_factorial_cells(snap, fp.load_analysis_tranches(ROOT))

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

        snap["snapshot_id"] = lhg._canonical_sha256(
            {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
        )
        with self.assertRaisesRegex(ValueError, "study evidence"):
            fp.plan_factorial_cells(snap, cfg)
        cfg["tranches"][-1]["requires_graph_bridge"] = False
        with self.assertRaisesRegex(ValueError, "study evidence"):
            fp.plan_factorial_cells(snap, cfg)
        original = lhg.build_layered_graphrag(ROOT)
        self.assertEqual(
            fp.plan_factorial_cells(original, cfg)["status_counts"], plan["status_counts"]
        )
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

    def test_confirmatory_capability_and_software_bound_cache(self):
        cfg = fp.load_analysis_tranches(ROOT)
        snap = lhg.build_layered_graphrag(ROOT)
        clinical = next(row for row in cfg["tranches"] if row["id"] == "clinical_toxinology")
        self.assertFalse(clinical["supports_confirmatory_freeze"])
        exploratory = fp.plan_factorial_cells(snap, cfg)
        confirmed = fp.plan_factorial_cells(snap, cfg, tier="confirmatory", freeze_sha256="e" * 64)
        eligible = [
            row
            for row in confirmed["cells"]
            if row["tranche_id"] == "clinical_toxinology" and row["status"] != "not_applicable"
        ]
        self.assertTrue(eligible)
        self.assertTrue(all(row["status"] == "held" for row in eligible))
        held = fp.execute_shard(
            snap,
            confirmed,
            tranche_id="clinical_toxinology",
            tier="confirmatory",
            freeze_sha256="e" * 64,
        )
        self.assertEqual(held["gold_edges"], [])
        self.assertFalse(held["scientific_admission"])
        result = fp.execute_shard(snap, exploratory, tranche_id="methylation_cpg")
        cache = {edge["cell_id"] for edge in result["gold_edges"]}
        binding = fp.source_contract(ROOT)
        for changed in (
            {**binding, "code": {**binding["code"], "scripts/factorial_pipeline.py": "a" * 64}},
            {**binding, "environment": {**binding["environment"], "python": "0.0"}},
        ):
            with mock.patch.object(fp, "source_contract", return_value=changed):
                new_plan = fp.plan_factorial_cells(
                    result["updated_snapshot"], cfg, existing_cell_ids=cache
                )
                self.assertEqual(new_plan["status_counts"]["skipped_cached"], 0)
                with self.assertRaisesRegex(ValueError, "Changed factorial plan"):
                    fp.execute_shard(snap, exploratory, tranche_id="methylation_cpg")
        revised = json.loads(json.dumps(cfg))
        revised["tranches"][0]["default_params"]["fdr_threshold"] = 0.01
        new_plan = fp.plan_factorial_cells(
            result["updated_snapshot"], revised, existing_cell_ids=cache
        )
        self.assertEqual(new_plan["status_counts"]["skipped_cached"], 0)
        with self.assertRaises(ValueError):
            fp.compute_cell_id("x", "1", {"parameter": float("nan")}, [], "f" * 64)

    def test_source_contract_hashes_bytes_and_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = set(fp.SOURCE_PATHS) | set(fp.ep.ENVIRONMENT_PATHS)
            for name in paths:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("initial\n", encoding="utf-8")
            first = fp.source_contract(root)
            for name in (
                "scripts/gold_result_index.py",
                "scripts/graphrag_snapshot.py",
                "research/qualification/methylation-silver-2026-12-26/inspect_tables.py",
                "research/qualification/silver-multimodality-2026-12-26/receive_plan.py",
                "research/qualification/silver-multimodality-2026-12-26/bounded-read-review-2026-12-27.json",
            ):
                with self.subTest(name=name):
                    self.assertIn(name, first["code"])
                    path = root / name
                    path.write_text("edited\n", encoding="utf-8")
                    self.assertNotEqual(fp.source_contract(root)["code"][name], first["code"][name])
                    path.write_text("initial\n", encoding="utf-8")
                    self.assertEqual(fp.source_contract(root), first)
            path = root / fp.SOURCE_PATHS[0]
            path.write_text("changed\n", encoding="utf-8")
            self.assertNotEqual(fp.source_contract(root), first)
            path.unlink()
            path.symlink_to(root / fp.SOURCE_PATHS[1])
            with self.assertRaises(ValueError):
                fp.source_contract(root)

    def test_matrix_reconciliation_preserves_missing_failures_and_retry_denominator(self):
        snap = lhg.build_layered_graphrag(ROOT)
        plan = fp.plan_factorial_cells(snap, fp.load_analysis_tranches(ROOT), shard_size=1)
        matrix = fp.matrix_for_plan(plan)
        self.assertEqual(len(matrix["include"]), plan["shard_count"])
        matrix_ids = [(row["tranche_id"], int(row["shard_index"])) for row in matrix["include"]]
        self.assertEqual(len(matrix_ids), len(set(matrix_ids)))
        self.assertEqual(
            sum(len(row["cell_ids"]) for row in plan["shards"]),
            plan["status_counts"]["scheduled"],
        )
        reports = [
            fp.execute_shard(
                snap,
                plan,
                tranche_id=row["tranche_id"],
                shard_index=int(row["shard_index"]),
                attempt_id="first",
                include_snapshot=False,
            )
            for row in matrix["include"]
        ]
        complete = fp.reconcile_shards(snap, plan, reports)
        self.assertTrue(complete["all_shards_succeeded"])
        self.assertFalse(complete["scientific_admission"])
        self.assertEqual(sum(complete["counts"].values()), plan["total_cells"])
        self.assertEqual(complete["counts"]["held"], plan["status_counts"]["held"])
        self.assertEqual(
            complete["counts"]["metadata_completed"], plan["status_counts"]["scheduled"]
        )
        self.assertEqual(
            len(complete["updated_snapshot"]["layers"]["layer_3_gold_results"]["edges"]),
            plan["status_counts"]["scheduled"],
        )
        missing = fp.reconcile_shards(snap, plan, reports[1:])
        self.assertEqual(missing["status"], "incomplete")
        self.assertEqual(missing["counts"]["not_executed"], 1)
        failed = {
            key: reports[0][key]
            for key in (
                "schema_version",
                "tranche_id",
                "shard_index",
                "attempt_id",
                "plan_sha256",
                "graph_rev",
                "scientific_admission",
            )
        }
        failed.update(status="failed", error_type="OSError")
        incomplete = fp.reconcile_shards(snap, plan, [failed, *reports[1:]])
        self.assertEqual(incomplete["counts"]["failed"], 1)
        retry = dict(reports[0], attempt_id="retry")
        recovered = fp.reconcile_shards(snap, plan, [failed, retry, *reports[1:]])
        self.assertTrue(recovered["all_shards_succeeded"])
        self.assertEqual(len(recovered["attempts"]), len(reports) + 1)
        self.assertTrue(any(row["status"] == "failed" for row in recovered["attempts"]))
        self.assertEqual(recovered["counts"], complete["counts"])
        for altered in (
            [*reports, reports[0]],
            [dict(reports[0], plan_sha256="a" * 64), *reports[1:]],
            [dict(reports[0], tranche_id="unregistered"), *reports[1:]],
            [dict(reports[0], executed_count=999), *reports[1:]],
            [dict(reports[0], scientific_admission=0), *reports[1:]],
            [dict(reports[0], executed_count=True), *reports[1:]],
            [dict(reports[0], updated_snapshot={}), *reports[1:]],
            [dict(failed, scientific_admission=True), *reports[1:]],
        ):
            with self.subTest(altered=altered[0]["tranche_id"]), self.assertRaises(ValueError):
                fp.reconcile_shards(snap, plan, altered)
        with self.assertRaises(ValueError):
            fp.matrix_for_plan(dict(plan, plan_sha256="b" * 64))
        with self.assertRaises(ValueError):
            fp.reconcile_shards(snap, dict(plan, shard_size=2), reports)
        for receive in (
            lambda p: fp.reconcile_shards(snap, p, []),
            lambda p: fp.execute_shard(snap, p, tranche_id="all"),
        ):
            with self.assertRaises(ValueError):
                receive(dict(plan, schema_version=True))

    def test_fixed_historical_receiver_reads_complete_original_family(self):
        # This is an offline fixture readback on the hosted test runner. It is not
        # evidence that an immutable Hub revision was fetched by this unit test.
        for receiver, count in (("vit", 3), ("first-results", 5)):
            contract = fp.historical_result_contract(receiver)
            self.assertEqual(len(contract["expected_outputs"]), count)
            objects = [
                contract["n2_object"],
                contract["execution_object"],
                *contract["selected_objects"].values(),
            ]
            lookup = {row["path_in_repo"]: ROOT / row["source_path"] for row in objects}
            revision = fp.HISTORICAL_REVISIONS[receiver]
            calls = []
            cache = tempfile.TemporaryDirectory()
            self.addCleanup(cache.cleanup)
            cache_root = Path(cache.name)

            def download(
                repository,
                path,
                received_revision,
                *,
                expected_revision=revision,
                expected_lookup=lookup,
                seen_calls=calls,
                cache_root=cache_root,
            ):
                self.assertEqual(repository, fp.ep.HUB_REPOSITORY)
                self.assertEqual(received_revision, expected_revision)
                seen_calls.append(path)
                # Reproduce the pinned Hub SDK's snapshot-to-blob cache layout.
                cached = cache_root / "snapshots" / expected_revision / path
                cached.parent.mkdir(parents=True, exist_ok=True)
                cached.symlink_to(expected_lookup[path])
                self.assertTrue(cached.is_symlink())
                return cached

            publisher = SimpleNamespace(public_download=download)
            with (
                mock.patch.dict(
                    os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
                ),
                mock.patch.dict(sys.modules, {"publisher": publisher}),
            ):
                result = fp.receive_historical_result(receiver, revision)
                self.assertEqual(result, fp.expected_historical_receipt(receiver, contract))
                with self.assertRaisesRegex(ValueError, "revision changed"):
                    fp.receive_historical_result(receiver, "f" * 40)
            self.assertEqual(len(calls), count + 2)
            self.assertEqual(result["family"]["expected"], count)
            self.assertEqual(result["family"]["complete"], count)
            self.assertFalse(result["scientific_admission"])
            self.assertFalse(result["fresh_numerical_execution"])
            self.assertEqual(result["result_scope"], "historical_N2_accepted_complete_family")
            self.assertEqual(result["outputs"], sorted(result["outputs"], key=lambda x: x["path"]))
            self.assertEqual(
                result["output_family_sha256"], fp._canonical_sha256(result["outputs"])
            )
            self.assertEqual(
                result["payload_sha256"],
                fp._canonical_sha256({k: v for k, v in result.items() if k != "payload_sha256"}),
            )
        with self.assertRaisesRegex(ValueError, "unregistered result receiver"):
            fp.historical_result_contract("arbitrary.py")
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            with self.assertRaisesRegex(ValueError, "hosted route"):
                fp.receive_historical_result("vit", "e" * 40)
        intents = fp.consumer_intents()
        self.assertFalse(intents["automatic_dispatch"])
        self.assertEqual(len(intents["consumers"]), 2)
        self.assertTrue(all(row["registered"] for row in intents["consumers"]))
        self.assertTrue(all(row["inputs"] == {} for row in intents["consumers"]))

    def test_receiver_rejects_truncated_substituted_and_expanded_output_bytes(self):
        expected_bytes = b"feature,value\nheld,\nnull,\npassed,1\n"
        expected = {"size_bytes": len(expected_bytes), "sha256": fp.ep.digest(expected_bytes)}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.gz"
            for raw in (expected_bytes, expected_bytes[:-1], expected_bytes + b"extra"):
                payload = gzip.compress(raw)
                path.write_bytes(payload)
                obj = {
                    "source_path": "results/result.csv.gz",
                    "size_bytes": len(payload),
                    "sha256": fp.ep.digest(payload),
                }
                if raw == expected_bytes:
                    fp._verify_result_object(path, obj, expected)
                    with self.assertRaises(ValueError):
                        fp._verify_result_object(path, dict(obj, sha256="a" * 64), expected)
                else:
                    with self.assertRaises(ValueError):
                        fp._verify_result_object(path, obj, expected)
            path.write_bytes(expected_bytes)
            fp._verify_result_object(path, {"source_path": "result.csv", **expected}, expected)
            with self.assertRaises(ValueError):
                fp._verify_result_object(
                    path,
                    {"source_path": "result.csv", **expected},
                    dict(expected, sha256="b" * 64),
                )

    def test_cli_complete_matrix_reconciliation_and_failed_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot.json"
            plan_file = root / "plan.json"
            matrix_file = root / "matrix.json"
            self.assertEqual(lhg.main(["build", "--out", str(snapshot)]), 0)
            common = ["--snapshot", str(snapshot)]
            self.assertEqual(fp.main(["plan", *common, "--out", str(plan_file)]), 0)
            common += ["--plan", str(plan_file)]
            original = plan_file.read_bytes()
            plan = json.loads(original)
            for field, value in [
                ("schema_version", True),
                ("total_cells", float(plan["total_cells"])),
            ]:
                plan_file.write_text(json.dumps(plan | {field: value}))
                with self.subTest(field=field):
                    self.assertNotEqual(fp.main(["matrix", *common, "--out", str(matrix_file)]), 0)
                    self.assertFalse(matrix_file.exists())
            plan_file.write_bytes(original)
            self.assertEqual(fp.main(["matrix", *common, "--out", str(matrix_file)]), 0)
            matrix = json.loads(matrix_file.read_text())
            receipt_args = []
            for index, row in enumerate(matrix["include"]):
                path = root / f"receipt-{index}.json"
                args = [
                    "run-shard",
                    *common,
                    "--tranche-id",
                    row["tranche_id"],
                    "--shard-index",
                    row["shard_index"],
                    "--compact",
                    "--out",
                    str(path),
                ]
                self.assertEqual(fp.main(args), 0)
                self.assertNotIn("updated_snapshot", json.loads(path.read_text()))
                receipt_args.extend(["--receipt", str(path)])
            received = root / "received.json"
            self.assertEqual(
                fp.main(["reconcile", *common, *receipt_args, "--out", str(received)]), 0
            )
            self.assertTrue(json.loads(received.read_text())["all_shards_succeeded"])
            incomplete = root / "incomplete.json"
            self.assertEqual(fp.main(["reconcile", *common, "--out", str(incomplete)]), 1)
            self.assertFalse(json.loads(incomplete.read_text())["all_shards_succeeded"])
            failed = root / "failed.json"
            first = matrix["include"][0]
            with mock.patch.object(fp, "execute_shard", side_effect=OSError("fixture")):
                self.assertEqual(
                    fp.main(
                        [
                            "run-shard",
                            *common,
                            "--tranche-id",
                            first["tranche_id"],
                            "--shard-index",
                            first["shard_index"],
                            "--out",
                            str(failed),
                        ]
                    ),
                    1,
                )
            self.assertEqual(json.loads(failed.read_text())["status"], "failed")
            intent = root / "intents.json"
            self.assertEqual(fp.main(["consumer-intents", "--out", str(intent)]), 0)
            self.assertEqual(fp.main(["receive-result"]), 1)


if __name__ == "__main__":
    unittest.main()
