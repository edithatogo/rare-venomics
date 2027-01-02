#!/usr/bin/env python3
"""Tests for scripts/layered_hybrid_graphrag.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import layered_hybrid_graphrag as lhg  # noqa: E402


class TestLayeredHybridGraphRAG(unittest.TestCase):
    def test_public_probe_reference_is_provenance_only(self):
        snap = lhg.build_layered_graphrag(ROOT)
        layer = snap["layers"]["layer_0_provenance"]
        name = "public_probe_coverage"
        (node,) = [n for n in layer["nodes"] if name in n]
        evidence = node[name]
        ref = node["received_silver"]
        self.assertEqual(node["id"], "release:" + ref["source_release_id"])
        self.assertEqual(evidence["source_release_id"], ref["source_release_id"])
        self.assertEqual(evidence["index_sha256"], lhg.sfl.PROBE_INDEX_SHA256)
        self.assertEqual(evidence["comparison"]["probes"], 818992)
        self.assertEqual(evidence["comparison"]["multiple_identifiers_at_coordinate"], 7)
        self.assertEqual(evidence["reference"]["genome_build"], "hg38")
        self.assertIs(evidence["gene_assignment"], False)
        for key in (
            "scientific_admission",
            "participant_measurements",
            "subject_linkage",
            "silver_changed",
            "reference_redistribution",
        ):
            self.assertIs(evidence[key], False)
        self.assertEqual(evidence["receipt_sha256"], ref["receipt_sha256"])
        self.assertIn(evidence["object"], ref["objects"])
        self.assertNotIn("hg38", node["summary"])
        (hit,) = lhg.hybrid_query(snap, node["id"], mode="identifier")
        self.assertEqual(hit[name], evidence)
        hit[name]["comparison"]["probes"] = 0
        self.assertEqual(evidence["comparison"]["probes"], 818992)
        other = next(n for n in layer["nodes"] if n["kind"] == "silver_dataset")
        (hit,) = lhg.hybrid_query(snap, other["id"], mode="identifier")
        self.assertNotIn(name, hit)

    def test_reseal_cannot_move_or_change_probe_evidence(self):
        snap = lhg.build_layered_graphrag(ROOT)
        layers = snap["layers"]
        l0, l1, l2, l3 = layers.values()
        name = "public_probe_coverage"
        (node,) = [n for n in l0["nodes"] if name in n]
        evidence = node[name]
        original = snap["snapshot_id"]

        def reject():
            snap["snapshot_id"] = lhg._canonical_sha256(
                {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
            )
            self.assertFalse(lhg.verify_graph_gate(snap)[0])
            with self.assertRaises(ValueError):
                lhg.hybrid_query(snap, node["id"], mode="identifier")

        del node[name]
        reject()
        node[name] = evidence
        other = next(n for n in l0["nodes"] if n["kind"] == "silver_dataset")
        for target in (
            other,
            l0["edges"][0],
            l1["nodes"][0],
            l2["nodes"][0],
            l2["edges"][0],
            l2["evidence"][0],
            l3,
            layers,
            snap,
        ):
            with self.subTest(target=target.get("id")):
                target[name] = evidence
                reject()
                del target[name]
        for replacement in (
            {"subject_linkage": 0},
            {"gene_assignment": True},
            {"receipt_sha256": "0" * 64},
            {"comparison": {"probes": 818991}},
            {"object": {"path_in_repo": "other"}},
            {"participant_id": "sample"},
        ):
            node[name] = evidence | replacement
            reject()
        node[name] = evidence
        snap["snapshot_id"] = original
        self.assertTrue(lhg.verify_graph_gate(snap)[0])

    def test_build_verify_query_and_merge_gold(self) -> None:
        snap = lhg.build_layered_graphrag(ROOT)
        ok, errs = lhg.verify_graph_gate(snap)
        self.assertTrue(ok, errs)
        self.assertEqual(snap["hub_repository"], "edithatogo/rare-omics-atlas")
        self.assertTrue(snap["zero_local_retention"])
        self.assertFalse(snap["scientific_admission"])
        sources = snap["layers"]["layer_0_provenance"]["nodes"]
        received = [node for node in sources if "received_silver" in node]
        self.assertEqual(len(received), 5)
        self.assertEqual(len({n["received_silver"]["publication_run_id"] for n in received}), 5)
        for ref in lhg.sfl.received_publications(ROOT).values():
            assert ref is not None
            manifests = ref.get("source_manifests")
            if manifests is None:
                manifests = {ref["source_release_id"]: ref["source_manifest_sha256"]}
            anchor = f"release:{min(manifests)}"
            (release,) = [n for n in received if n["id"] == anchor]
            self.assertEqual(release["received_silver"], ref)
            self.assertFalse(release["received_silver"]["scientific_admission"])
            for rid, digest in manifests.items():
                (source,) = [n for n in sources if n["id"] == f"release:{rid}"]
                self.assertEqual(source["manifest_sha256"], digest)
                if source["id"] != anchor:
                    self.assertEqual(source["received_silver_anchor"], anchor)
                    self.assertNotIn("received_silver", source)
        self.assertEqual(sum("received_silver_anchor" in n for n in sources), 2)
        self.assertTrue(
            all(not n["publication_verified"] for n in sources if n["kind"] == "silver_dataset")
        )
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

    def test_provenance_binds_every_reviewed_source(self) -> None:
        plan = lhg.sfl.plan_silver_layers(ROOT)
        with self.assertRaisesRegex(ValueError, "Missing reviewed Silver"):
            lhg._provenance(ROOT, {**plan, "received_proteomics": None})
        name = "received_pgx_reference"
        ref = plan[name]
        sources = ref["source_manifests"]
        last = max(sources)
        self.assertEqual(last, "2026-12-25-cpic-storage")
        for replacement in (
            None,
            {},
            {**ref, "source_manifests": {}},
            {**ref, "source_manifests": {**sources, last: "a" * 64}},
            {**ref, "source_manifests": {**sources, "absent": sources[last]}},
            plan["received_expression"],
        ):
            with self.subTest(replacement=bool(replacement)), self.assertRaises(ValueError):
                lhg._provenance(ROOT, {**plan, name: replacement})
        # The right digest at the wrong path still cannot identify the source.
        pipeline = Path("research/experiments/pipeline.json")
        data = json.loads((ROOT / pipeline).read_bytes())
        source = next(r for r in data["input_releases"] if r["id"] == last)
        source["manifest"] = f"research/releases/{min(sources)}/manifest.json"
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(
                lhg.dbi, "plan_backup_batch", return_value=lhg.dbi.plan_backup_batch(ROOT)
            ),
        ):
            path = Path(tmp) / pipeline
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "manifest differs"):
                lhg._provenance(Path(tmp), plan)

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
        by_kind = {
            n["received_silver"]["modality"]: n["received_silver"]
            for n in provenance["nodes"]
            if "received_silver" in n
        }
        pgx = by_kind["pgx_reference"]
        expr = by_kind["expression"]
        pointer = next(n for n in provenance["nodes"] if "received_silver_anchor" in n)
        for target, field, new in (
            (pgx, "scientific_admission", 0),
            (expr, "participant_measurements", True),
            (pgx, "source_manifests", expr["source_manifests"]),
            (pgx, "hub_revision", expr["hub_revision"]),
            (expr["table_uris"], "features", pgx["table_uris"]["features"]),
            (pointer, "received_silver_anchor", pointer["id"]),
        ):
            previous = target[field]
            target[field] = new
            with self.subTest(field=field):
                self.assertIn("Silver", errors())
            target[field] = previous
        other = snap["layers"]["layer_1_biological_anchors"]["nodes"][0]
        other["received_silver_anchor"] = pointer["received_silver_anchor"]
        self.assertIn("Silver", errors())
        del other["received_silver_anchor"]
        release, second, *_ = [node for node in provenance["nodes"] if "received_silver" in node]
        swapped = second.pop("received_silver")
        self.assertIn("Silver", errors())
        second["received_silver"] = release["received_silver"]
        self.assertIn("Silver", errors())
        second["received_silver"] = swapped
        receipt = release["received_silver"]
        receipt["fresh_execution"] = True
        self.assertIn("Silver", errors())
        receipt["fresh_execution"] = False
        for key in lhg.INPUT_LAYERS[1:]:
            other = snap["layers"][key]["nodes"][0]
            other["received_silver"] = release.pop("received_silver")
            self.assertIn("Silver", errors())
            release["received_silver"] = other.pop("received_silver")
        for obj, key in ((release, "label"), (snap, "hub_repository")):
            previous = obj[key]
            obj[key] = "unrelated"
            self.assertIn("Silver", errors())
            obj[key] = previous
        dataset = next(node for node in provenance["nodes"] if node["kind"] == "silver_dataset")
        label = dataset.pop("label")
        self.assertIn("dataset identity", errors())
        dataset["label"] = label
        provenance["edges"][0]["target"] = "absent"
        self.assertIn("endpoint", errors())
        provenance["nodes"].append(None)
        self.assertIn("node identity", errors())

    def test_public_gene_index_only_on_reviewed_edges_after_resealing(self):
        snap = lhg.build_layered_graphrag(ROOT)
        name = "layer_1_biological_anchors"
        layer = snap["layers"][name]
        links = [edge for edge in layer["edges"] if edge["relation"] == lhg.genes.RELATION]
        self.assertEqual(len(links), 2)
        self.assertEqual(
            {e["identifier_index"]["modality"] for e in links}, {"expression", "pgx_reference"}
        )
        self.assertTrue(all(e["source"].startswith("release:") for e in links))
        self.assertFalse(any(n["id"].startswith("HGNC:") for n in layer["nodes"]))
        original = lhg.input_graph_rev(snap)
        first, second = links
        for edge in links:
            self.assertEqual(edge["status"], "identifier_context_only")
            (hit,) = lhg.hybrid_query(snap, edge["source"], mode="identifier")
            self.assertNotIn(lhg.genes.TARGET, hit["neighbors"])
        (root,) = lhg.hybrid_query(snap, lhg.genes.TARGET, mode="identifier")
        self.assertTrue(all(e["source"] not in root["neighbors"] for e in links))

        def check():
            snap["snapshot_id"] = lhg._canonical_sha256(
                {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
            )
            self.assertNotEqual(lhg.input_graph_rev(snap), original)
            ok, errors = lhg.verify_graph_gate(snap)
            self.assertFalse(ok)
            self.assertRegex(" ".join(errors), "Layer 1|Silver identifier")

        record = first["identifier_index"]
        for mapping, key, altered in (
            (record, "hub_revision", "a" * 40),
            (record, "subject_linkage", True),
            (record, "scientific_admission", 0),
            (record["projection"], "relation_sha256", "a" * 64),
            (record["object"], "path_in_repo", "silver/unreviewed/feature_entity_map.parquet"),
            (record["authority_sources"][0], "version", "later edition"),
            (first, "source", second["source"]),
            (first, "relation", "has_anchor_bridge"),
            (first, "status", "confirmed"),
        ):
            with self.subTest(key=key):
                saved = mapping[key]
                mapping[key] = altered
                check()
                mapping[key] = saved
        offset = layer["edges"].index(first)
        layer["edges"].pop(offset)
        check()
        layer["edges"].insert(offset, first)
        layer["edges"].append(second)
        check()
        layer["edges"].pop()
        study = snap["layers"]["layer_2_study_context"]
        study["edges"].append(first)
        check()
        study["edges"].pop()
        study["nodes"][0]["identifier_index"] = record
        check()

    def test_gene_lookup_verifies_graph_before_any_remote_read(self):
        snap = lhg.build_layered_graphrag(ROOT)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(lhg.genes, "verify") as lookup:
            source = Path(tmp) / "snapshot.json"
            target = Path(tmp) / "check.json"
            original = json.dumps(snap)
            source.write_text(original)
            args = ["verify-genes", "--snapshot", str(source)]
            for blocked in (
                ["verify-genes"],
                ["build", "--hgnc", "HGNC:1"],
                args + ["--out", str(source)],
                args + ["--root", tmp],
            ):
                self.assertEqual(lhg.main(blocked), 1)
            lookup.assert_not_called()
            self.assertEqual(source.read_text(), original)
            lookup.return_value = {"verified": True, "matches": []}
            self.assertEqual(lhg.main(args + ["--out", str(target), "--expression-id", "10"]), 0)
            lookup.assert_called_once_with(None, "10", None)
            self.assertEqual(
                json.loads(target.read_bytes()),
                {
                    "snapshot_id": snap["snapshot_id"],
                    "input_graph_rev": lhg.input_graph_rev(snap),
                    "verified": True,
                    "matches": [],
                },
            )
            lookup.reset_mock()
            target.unlink()
            snap["scientific_admission"] = True
            source.write_text(json.dumps(snap))
            self.assertEqual(lhg.main(args + ["--out", str(target)]), 1)
            self.assertFalse(target.exists())
            lookup.assert_not_called()

    def test_public_study_links_require_source_support_even_without_citations(self):
        snap = lhg.build_layered_graphrag(ROOT)
        layer = snap["layers"]["layer_2_study_context"]
        edge = next(e for e in layer["edges"] if e["relation"] == "in_cohort")
        first = layer["nodes"][0]
        other = next(
            row["id"]
            for row in layer["evidence"]
            if row["id"] not in edge["evidence"] + first["evidence"]
        )
        node = edge["source"]
        (hit,) = lhg.hybrid_query(snap, node, mode="identifier")
        self.assertIn(edge["target"], hit["neighbors"])
        self.assertNotIn("citations", hit)
        reason = "Public study evidence differs from the reviewed catalogue"
        with mock.patch.object(lhg, "STUDY_PLAN_SHA256", "0" * 64):
            with self.subTest(key="pin"), self.assertRaisesRegex(ValueError, reason):
                lhg.hybrid_query(snap, node, mode="identifier")
        trusted_id = snap["snapshot_id"]
        for record, key, value in (
            (edge, "evidence", [other]),
            (edge, "target", node),
            (first, "evidence", [other]),
            (layer["evidence"][0], "sha256", "0" * 64),
            (layer, "edges", list(reversed(layer["edges"]))),
            (layer, "evidence_count", float(layer["evidence_count"])),
        ):
            saved = record[key]
            record[key] = value
            snap["snapshot_id"] = lhg._canonical_sha256(
                {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
            )
            self.assertNotEqual(trusted_id, snap["snapshot_id"])
            with (
                self.subTest(key=key, operation="query"),
                self.assertRaisesRegex(ValueError, reason),
            ):
                lhg.hybrid_query(snap, node, mode="identifier")
            with (
                self.subTest(key=key, operation="merge"),
                self.assertRaisesRegex(ValueError, reason),
            ):
                lhg.merge_gold_edges(snap, [])
            record[key] = saved

    def test_resealed_search_indices_must_match_the_input_nodes(self):
        for learned in (False, True):
            original = self.learned_snapshot() if learned else lhg.build_layered_graphrag(ROOT)
            for index in ("bm25_index", "dense_vectors"):
                snap = json.loads(json.dumps(original))
                layer = snap["layers"]["layer_2_study_context"]
                layer[index].clear()
                snap["snapshot_id"] = lhg._canonical_sha256(
                    {k: snap[k] for k in ("schema_version", "hub_repository", "layers")}
                )
                with (
                    self.subTest(learned=learned, index=index),
                    self.assertRaisesRegex(ValueError, "Graph gate failed"),
                ):
                    lhg.hybrid_query(snap, "metadata")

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

    @staticmethod
    def historical_record(receiver="vit"):
        """Invented structurally consistent assertion; never independent scientific receiving."""
        count = 3 if receiver == "vit" else 5
        release = lhg.HISTORICAL_RELEASES[receiver]
        outputs = [
            {
                "path": f"gold/invented/output-{index}.json",
                "size_bytes": index + 1,
                "sha256": "c" * 64,
            }
            for index in range(count)
        ]
        record = {
            "schema_version": 1,
            "record_type": "verified_historical_result",
            "receiver": receiver,
            "release_id": release,
            "source": {
                "repo_id": "edithatogo/rare-omics-atlas",
                "revision": "a" * 40,
                "path": f"releases/{release}/N2.json",
                "sha256": "b" * 64,
                "size_bytes": 100,
            },
            "registered_manifest": {
                "repository": "edithatogo/rare-venomics",
                "path": f"research/releases/{release}/manifest.json",
                "sha256": "d" * 64,
            },
            "protocol_sha256": "e" * 64,
            "execution_sha256": "f" * 64,
            "n2_sha256": "b" * 64,
            "input_objects_sha256": "1" * 64,
            "output_family_sha256": lhg._canonical_sha256(outputs),
            "outputs": outputs,
            "family": {
                "unit": "registered_output_objects",
                "expected": count,
                "complete": count,
                "held": 0,
                "failed": 0,
                "null": 0,
            },
            "result_scope": "historical_N2_accepted_complete_family",
            "fresh_numerical_execution": False,
            "scientific_admission": False,
        }
        record["payload_sha256"] = lhg._canonical_sha256(record)
        return record

    def test_historical_receipts_remain_source_assertions(self):
        snapshot = lhg.build_layered_graphrag(ROOT)
        record = self.historical_record()
        merged = lhg.merge_historical_results(snapshot, [record])
        self.assertTrue(lhg.verify_graph_gate(merged)[0])
        self.assertEqual(lhg.input_graph_rev(snapshot), lhg.input_graph_rev(merged))
        self.assertFalse(merged["scientific_admission"])
        layer = merged["layers"]["layer_3_gold_results"]
        self.assertEqual(layer["received_result_families"], [record])
        self.assertEqual(layer["received_result_validation_scope"], lhg.HISTORICAL_VALIDATION_SCOPE)
        self.assertEqual(layer["edges"], [])
        self.assertEqual(layer["receipts"], [])
        self.assertEqual(lhg.merge_historical_results(merged, [record]), merged)
        self.assertEqual(snapshot["layers"]["layer_3_gold_results"]["received_result_families"], [])
        lhg.validate_historical_result(self.historical_record("first-results"))
        changed = {**record, "protocol_sha256": "2" * 64}
        changed["payload_sha256"] = lhg._canonical_sha256(
            {key: value for key, value in changed.items() if key != "payload_sha256"}
        )
        with self.assertRaisesRegex(ValueError, "Contradictory"):
            lhg.merge_historical_results(merged, [changed])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            lhg.merge_historical_results(snapshot, [record, record])
        snapshot["graph_complete"] = False
        with self.assertRaisesRegex(ValueError, "Graph gate"):
            lhg.merge_historical_results(snapshot, [record])

    def test_historical_receipt_contract_rejects_incomplete_or_resealed_claims(self):
        record = self.historical_record()
        invalid = (
            None,
            {},
            {**record, "schema_version": True},
            {**record, "receiver": "arbitrary"},
            {**record, "scientific_admission": True},
            {**record, "fresh_numerical_execution": True},
            {**record, "execution_sha256": "unbound"},
            {**record, "source": None},
            {**record, "source": {**record["source"], "revision": "main"}},
            {**record, "source": {**record["source"], "path": "../n2.json"}},
            {**record, "source": {**record["source"], "sha256": "a" * 64}},
            {**record, "registered_manifest": None},
            {**record, "registered_manifest": {**record["registered_manifest"], "sha256": ""}},
            {**record, "family": None},
            {**record, "family": {**record["family"], "held": 1}},
            {**record, "family": {**record["family"], "held": False}},
            {**record, "outputs": record["outputs"][:2]},
            {**record, "outputs": [None, *record["outputs"][1:]]},
            {
                **record,
                "outputs": [{**record["outputs"][0], "size_bytes": True}, *record["outputs"][1:]],
            },
            {**record, "outputs": list(reversed(record["outputs"]))},
            {**record, "outputs": [record["outputs"][0]] * 3},
            {**record, "payload_sha256": "0" * 64},
        )
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                lhg.validate_historical_result(value)
        snapshot = lhg.merge_historical_results(lhg.build_layered_graphrag(ROOT), [record])
        gold = snapshot["layers"]["layer_3_gold_results"]
        for scope, records in (
            ("independent_scientific_admission", [record]),
            (lhg.HISTORICAL_VALIDATION_SCOPE, [record, record]),
        ):
            gold["received_result_validation_scope"] = scope
            gold["received_result_families"] = records
            snapshot["snapshot_id"] = lhg._canonical_sha256(
                {key: snapshot[key] for key in ("schema_version", "hub_repository", "layers")}
            )
            ok, errors = lhg.verify_graph_gate(snapshot)
            self.assertFalse(ok, errors)
            self.assertTrue(any("historical" in error.lower() for error in errors))

    def test_historical_receiver_identity_survives_payload_resealing(self):
        original = self.historical_record()
        for change in (
            {"release_id": "unregistered"},
            {"source": {**original["source"], "path": "releases/another/N2.json"}},
            {
                "registered_manifest": {
                    **original["registered_manifest"],
                    "path": "research/releases/another/manifest.json",
                }
            },
        ):
            record = {**original, **change}
            record["payload_sha256"] = lhg._canonical_sha256(
                {key: value for key, value in record.items() if key != "payload_sha256"}
            )
            with self.subTest(change=change), self.assertRaises(ValueError):
                lhg.validate_historical_result(record)

    def test_merge_received_cli_preserves_scope_and_requires_new_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot = root / "snapshot.json"
            snapshot.write_text(json.dumps(lhg.build_layered_graphrag(ROOT)), encoding="utf-8")
            files = []
            for receiver in ("first-results", "vit"):
                path = root / f"{receiver}.json"
                path.write_text(json.dumps(self.historical_record(receiver)), encoding="utf-8")
                files.extend(["--received-result", str(path)])
            output = root / "new-directory/graph.json"
            args = ["merge-received", "--snapshot", str(snapshot), *files, "--out", str(output)]
            self.assertEqual(lhg.main(args), 0)
            original = output.read_bytes()
            merged = json.loads(original)
            self.assertTrue(lhg.verify_graph_gate(merged)[0])
            self.assertFalse(merged["scientific_admission"])
            gold = merged["layers"]["layer_3_gold_results"]
            self.assertEqual(len(gold["received_result_families"]), 2)
            self.assertEqual(
                gold["received_result_validation_scope"], lhg.HISTORICAL_VALIDATION_SCOPE
            )
            self.assertEqual(lhg.main(args), 1)
            self.assertEqual(output.read_bytes(), original)
            replay = root / "replay.json"
            self.assertEqual(
                lhg.main(
                    ["merge-received", "--snapshot", str(output), *files, "--out", str(replay)]
                ),
                1,
            )
            self.assertFalse(replay.exists())
            for bad_args in (
                ["merge-received"],
                ["merge-received", "--snapshot", str(snapshot), "--out", str(replay)],
                ["build", "--received-result", str(root / "vit.json")],
                [
                    "merge-received",
                    "--snapshot",
                    str(snapshot),
                    *files,
                    *files,
                    "--out",
                    str(replay),
                ],
            ):
                with self.subTest(args=bad_args):
                    self.assertEqual(lhg.main(bad_args), 1)
            self.assertFalse(replay.exists())

    def test_merge_received_rejects_linked_and_unbounded_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.json"
            source.write_text("{}", encoding="utf-8")
            linked = root / "linked.json"
            linked.symlink_to(source)
            with self.assertRaisesRegex(ValueError, "symlinks"):
                lhg._read_bounded_object(linked, 10)
            directory = root / "real"
            directory.mkdir()
            alias = root / "alias"
            alias.symlink_to(directory, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlinks"):
                lhg.merge_received_files(source, [source], alias / "output.json")
            with self.assertRaisesRegex(ValueError, "sixteen"):
                lhg.merge_received_files(source, [source] * 17, root / "unused.json")
            with self.assertRaisesRegex(ValueError, "oversized"):
                lhg._read_bounded_object(source, 1)
            with self.assertRaisesRegex(ValueError, "missing"):
                lhg._read_bounded_object(root / "missing.json", 10)
            for raw, reason in (
                ('{"field":1,"field":2}', "duplicate"),
                ('{"field":NaN}', "nonfinite"),
                ("[]", "object"),
            ):
                source.write_text(raw, encoding="utf-8")
                with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, reason):
                    lhg._read_bounded_object(source, 100)

    @staticmethod
    def learned_snapshot():
        """Synthetic vectors exercise identity/shape gates; no model quality is inferred."""
        snapshot = lhg.build_layered_graphrag(ROOT)
        layer = snapshot["layers"]["layer_2_study_context"]
        ids = sorted(layer["dense_vectors"])
        layer["dense_vectors"] = {identity: [1.0] + [0.0] * 383 for identity in ids}
        layer["dense_vectors"][ids[-1]] = [0.0, 1.0] + [0.0] * 382
        layer["embedding_contract"] = {
            "backend": "onnxruntime-cpu",
            "model_key": lhg.DENSE_MODEL,
            "model_lock_sha256": lhg.dense.MODEL_LOCK_SHA256,
            "requirements_sha256": lhg.dense.REQUIREMENTS_SHA256,
            "model": lhg.dense.load_model_lock(lhg.DENSE_MODEL),
            "corpus_sha256": "a" * 64,
            "encoder_sha256": lhg.hashlib.sha256(Path(lhg.dense.__file__).read_bytes()).hexdigest(),
            "query_method_sha256": lhg.hashlib.sha256(Path(lhg.__file__).read_bytes()).hexdigest(),
            "quality_qualified": False,
            "scientific_admission": False,
        }
        snapshot["embedding_backend"] = lhg.DENSE_BACKEND
        snapshot["snapshot_id"] = lhg._canonical_sha256(
            {key: snapshot[key] for key in ("schema_version", "hub_repository", "layers")}
        )
        return snapshot

    def test_learned_query_requires_exact_model_identity_and_matching_vector_space(self):
        snapshot = self.learned_snapshot()
        identity = lhg.validate_dense_index(snapshot)
        vector = [0.0, 1.0] + [0.0] * 382
        with self.assertRaisesRegex(ValueError, "exact indexed model"):
            lhg.hybrid_query(snapshot, "###")
        with self.assertRaisesRegex(ValueError, "exact indexed model"):
            lhg.hybrid_query(snapshot, "###", query_vector=vector, embedding_identity="b" * 64)
        results = lhg.hybrid_query(
            snapshot, "###", top_k=1, query_vector=vector, embedding_identity=identity
        )
        expected = sorted(snapshot["layers"]["layer_2_study_context"]["dense_vectors"])[-1]
        self.assertEqual(results[0]["node_id"], expected)
        self.assertEqual(results[0]["score"], 0.35)
        dense = lhg.hybrid_query(
            snapshot,
            "###",
            top_k=1,
            mode="dense",
            query_vector=vector,
            embedding_identity=identity,
            evidence_root=ROOT,
        )
        self.assertEqual(dense[0]["score"], 1.0)
        self.assertIn("citations", dense[0])
        edge = snapshot["layers"]["layer_2_study_context"]["edges"][0]
        exact = lhg.hybrid_query(snapshot, edge["source"], mode="identifier", evidence_root=ROOT)
        self.assertEqual(exact[0]["citations"][0]["target"], edge["target"])
        self.assertFalse(snapshot["scientific_admission"])
        for invalid in (
            None,
            [1.0] * 32,
            [True] + [0.0] * 383,
            [float("nan")] + [0.0] * 383,
            [float("inf")] + [0.0] * 383,
            [0.0] * 384,
            [2.0] + [0.0] * 383,
        ):
            with self.subTest(invalid=repr(invalid)[:40]), self.assertRaises(ValueError):
                lhg.hybrid_query(snapshot, "###", query_vector=invalid, embedding_identity=identity)
        fallback = lhg.build_layered_graphrag(ROOT)
        self.assertIsNone(lhg.validate_dense_index(fallback))
        with self.assertRaisesRegex(ValueError, "mix learned"):
            lhg.hybrid_query(fallback, "###", query_vector=vector, embedding_identity=identity)

    def test_learned_index_shape_coverage_model_and_holds_survive_resealing(self):
        original = self.learned_snapshot()
        layer_key = "layer_2_study_context"
        first = next(iter(original["layers"][layer_key]["dense_vectors"]))
        changes = (
            lambda s: s.update(embedding_backend="other"),
            lambda s: s["layers"][layer_key].pop("embedding_contract"),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(model_key="bge-small"),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(quality_qualified=True),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(
                scientific_admission=True
            ),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(corpus_sha256="unbound"),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(encoder_sha256="0" * 64),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(
                query_method_sha256="0" * 64
            ),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(
                model_lock_sha256="0" * 64
            ),
            lambda s: s["layers"][layer_key]["embedding_contract"].update(
                requirements_sha256="0" * 64
            ),
            lambda s: s["layers"][layer_key]["embedding_contract"]["model"].update(revision="main"),
            lambda s: s["layers"][layer_key]["dense_vectors"].pop(first),
            lambda s: s["layers"][layer_key]["dense_vectors"].update(extra=[1.0] + [0.0] * 383),
            lambda s: s["layers"][layer_key]["dense_vectors"].update({first: [1.0]}),
        )
        for change in changes:
            snapshot = json.loads(json.dumps(original))
            change(snapshot)
            snapshot["snapshot_id"] = lhg._canonical_sha256(
                {key: snapshot[key] for key in ("schema_version", "hub_repository", "layers")}
            )
            with self.subTest(change=change):
                self.assertFalse(lhg.verify_graph_gate(snapshot)[0])
        snapshot = json.loads(json.dumps(original))
        snapshot["embedding_backend"] = "deterministic_hash_projection_v1"
        with self.assertRaisesRegex(ValueError, "Hash fallback"):
            lhg.validate_dense_index(snapshot)
        snapshot["layers"][layer_key].pop("embedding_contract")
        with self.assertRaisesRegex(ValueError, "finite dimensions"):
            lhg.validate_dense_index(snapshot)
        snapshot["layers"][layer_key]["dense_vectors"] = {"a": [float("inf")] * 32}
        with self.assertRaisesRegex(ValueError, "finite dimensions"):
            lhg.validate_dense_index(snapshot)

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
