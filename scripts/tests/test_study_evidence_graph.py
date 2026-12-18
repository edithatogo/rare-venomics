"""Synthetic evidence graphs; no participant data or methylation matrices."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import study_evidence_graph as graph
from study_design import build_design


def fixture():
    study = "synthetic-study"
    spec = {
        "id": study,
        "cohort_ids": ["cohort.synthetic"],
        "measurement": "DNA_methylation",
        "factors": {
            "disease": ["control", "Kabuki"],
            "platform": ["P0", "P1"],
            "batch": ["B0", "B1"],
        },
        "terms": [["disease"], ["platform"], ["batch"]],
        "contrasts": [{"id": "case-control", "weights": {"disease=Kabuki": 1}}],
        "allowed_unit_bases": ["synthetic_unit"],
        "minimum_residual_df": 5,
    }
    evidence = [{"id": "source", "path": "source.json", "sha256": "1" * 64}]
    nodes = [
        {
            "id": "cohort.synthetic",
            "kind": "cohort",
            "attrs": {
                "accession": "SYNTHETIC",
                "disease_context": "Synthetic controls and cases",
                "admission_status": "approved_for_design",
                "admission_scope": "Invented fixture only",
                "approved_studies": [study],
                "row_status": "synthetic",
                "rights": {
                    "research_use": "permitted",
                    "redistribution": "artifact_specific",
                    "access": "public",
                },
                "notes": "No real observations",
            },
            "evidence": ["source"],
        },
        {
            "id": "file.synthetic",
            "kind": "file",
            "attrs": {
                "repo_id": "edithatogo/rare-omics-atlas",
                "revision": "2" * 40,
                "path": "synthetic/matrix.tsv",
                "sha256": "3" * 64,
                "size_bytes": 100,
                "role": "assay_data",
                "release_id": "synthetic-release",
                "manifest_evidence": "source",
                "publication_evidence": "source",
                "redistribution_basis": "Synthetic fixture only",
                "access": "public",
            },
            "evidence": ["source"],
        },
    ]
    links = []
    for i in range(16):
        assay = f"assay.synthetic-{i}"
        nodes.append(
            {
                "id": assay,
                "kind": "assay",
                "attrs": {
                    "assay_accession": f"synthetic-assay-{i}",
                    "measurement": "DNA_methylation",
                    "disease": "Kabuki" if i % 2 else "control",
                    "tissue": "blood",
                    "platform": f"P{i // 2 % 2}",
                    "batch": f"B{i // 4 % 2}",
                    "qc_status": "passed",
                    "molecular_eligible": True,
                    "covariates": {},
                    "catalogue_tissue_literal": None,
                },
                "evidence": ["source"],
            }
        )
        for kind in ("participant", "specimen", "family", "biological_unit"):
            attrs = {"namespace": "synthetic", "linkage_evidence_basis": "synthetic_fixture"}
            if kind == "biological_unit":
                attrs = {
                    "basis": "synthetic_unit",
                    "approved_studies": [study],
                    "linkage_evidence_basis": "synthetic_fixture",
                }
            nodes.append(
                {
                    "id": f"{kind}.synthetic-{i}",
                    "kind": kind,
                    "attrs": attrs,
                    "evidence": ["source"],
                }
            )
        for source, target, relation in (
            (assay, "cohort.synthetic", "in_cohort"),
            (assay, f"specimen.synthetic-{i}", "measured_from"),
            (f"specimen.synthetic-{i}", f"participant.synthetic-{i}", "from_participant"),
            (f"participant.synthetic-{i}", f"family.synthetic-{i}", "in_family"),
            (assay, f"biological_unit.synthetic-{i}", "independent_unit"),
            (assay, "file.synthetic", "data_file"),
        ):
            links.append(
                {
                    "source": source,
                    "target": target,
                    "relation": relation,
                    "status": "confirmed",
                    "reason": "Invented fixture assertion",
                    "evidence": ["source"],
                }
            )
    return {
        "schema_version": 1,
        "scope": "synthetic",
        "source_revision": "4" * 40,
        "evidence": evidence,
        "nodes": nodes,
        "links": links,
    }, spec


def node(document, node_id):
    return next(item for item in document["nodes"] if item["id"] == node_id)


def edge(document, source, relation):
    return next(
        item
        for item in document["links"]
        if item["source"] == source and item["relation"] == relation
    )


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, sort_keys=True).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def private_scope(document):
    document["scope"] = "approved_private"
    for item in document["nodes"]:
        if "linkage_evidence_basis" in item["attrs"]:
            item["attrs"]["linkage_evidence_basis"] = "reviewed_assertion_not_reidentification"


def bind_evidence(root, document):
    document["evidence"][0]["sha256"] = write(root / "source.json", {"scope": "synthetic fixture"})
    attrs = node(document, "file.synthetic")["attrs"]
    obj = {
        "path_in_repo": attrs["path"],
        "size_bytes": attrs["size_bytes"],
        "sha256": attrs["sha256"],
        "redistribution_basis": attrs["redistribution_basis"],
    }
    manifest = {"repo_id": attrs["repo_id"], "release_id": attrs["release_id"], "objects": [obj]}
    manifest_hash = write(root / "manifest.json", manifest)
    proof = {
        "status": "complete",
        "releases": [
            {
                "release_id": attrs["release_id"],
                "status": "remote_verified",
                "dataset_repo_id": attrs["repo_id"],
                "hub_revision": attrs["revision"],
                "manifest_path": "manifest.json",
                "manifest_sha256": manifest_hash,
                "source_manifest": {"path": "manifest.json", "sha256": manifest_hash},
                "objects": [obj],
                "remote_objects": [
                    {
                        "path_in_repo": attrs["path"],
                        "status": "verified",
                        "verification_method": "download_sha256",
                        "size_bytes": attrs["size_bytes"],
                        "local_sha256": attrs["sha256"],
                        "observed_hash": attrs["sha256"],
                    },
                    {
                        "path_in_repo": f"releases/{attrs['release_id']}/manifest.json",
                        "status": "verified",
                        "verification_method": "download_sha256",
                        "size_bytes": (root / "manifest.json").stat().st_size,
                        "local_sha256": manifest_hash,
                        "observed_hash": manifest_hash,
                    },
                ],
            }
        ],
    }
    proof_hash = write(root / "proof.json", proof)
    document["evidence"] += [
        {"id": "manifest", "path": "manifest.json", "sha256": manifest_hash},
        {"id": "proof", "path": "proof.json", "sha256": proof_hash},
    ]
    attrs.update(manifest_evidence="manifest", publication_evidence="proof")
    node(document, "file.synthetic")["evidence"] = ["manifest", "proof"]
    return proof


class GraphDesignTests(unittest.TestCase):
    def evaluate(self, document, spec):
        return build_design(graph.project_study(graph.validate_graph(document), spec), spec)

    def test_positive_fixture_generates_estimable_design(self):
        document, spec = fixture()
        result = self.evaluate(document, spec)
        self.assertTrue(result["ready"])
        self.assertEqual(result["independent_unit_count"], 16)
        self.assertEqual(result["rank"], 4)
        self.assertEqual(result["residual_df"], 12)
        self.assertEqual(result["exclusions"], [])
        self.assertTrue(result["contrasts"][0]["estimable"])
        self.assertFalse(result["scientific_admission"])

    def test_disease_confounded_with_platform_rejected(self):
        document, spec = fixture()
        for item in document["nodes"]:
            if item["kind"] == "assay":
                item["attrs"]["platform"] = "P1" if item["attrs"]["disease"] == "Kabuki" else "P0"
        result = self.evaluate(document, spec)
        self.assertFalse(result["ready"])
        self.assertFalse(result["contrasts"][0]["estimable"])
        self.assertIn("rank_deficient", result["reasons"])
        self.assertTrue(result["missing_combinations"])

    def test_repeats_are_not_counted_independently_despite_distinct_unit_ids(self):
        for source, relation, target in (
            ("assay.synthetic-1", "measured_from", "specimen.synthetic-0"),
            ("specimen.synthetic-1", "from_participant", "participant.synthetic-0"),
            ("participant.synthetic-1", "in_family", "family.synthetic-0"),
            ("assay.synthetic-1", "independent_unit", "biological_unit.synthetic-0"),
        ):
            with self.subTest(relation=relation):
                document, spec = fixture()
                edge(document, source, relation)["target"] = target
                result = self.evaluate(document, spec)
                excluded = {row["assay_id"] for row in result["exclusions"]}
                self.assertEqual(excluded, {"assay.synthetic-0", "assay.synthetic-1"})
                self.assertEqual(result["independent_unit_count"], 14)
                self.assertEqual(result["repeated_row_count"], 2)

    def test_uncertainty_at_every_identity_depth_never_matches(self):
        for source, relation in (
            ("assay.synthetic-0", "measured_from"),
            ("specimen.synthetic-0", "from_participant"),
            ("participant.synthetic-0", "in_family"),
            ("assay.synthetic-0", "independent_unit"),
        ):
            with self.subTest(relation=relation):
                document, spec = fixture()
                edge(document, source, relation)["status"] = "uncertain"
                rows = graph.project_study(graph.validate_graph(document), spec)
                row = next(row for row in rows if row["assay_id"] == "assay.synthetic-0")
                self.assertIn("uncertain_link:" + relation, row["reasons"])
                self.assertEqual(len(self.evaluate(document, spec)["exclusions"]), 1)

    def test_uncertain_alternative_is_retained_despite_confirmed_identity(self):
        document, spec = fixture()
        alternative = copy.deepcopy(edge(document, "specimen.synthetic-0", "from_participant"))
        alternative.update(target="participant.synthetic-1", status="uncertain")
        document["links"].append(alternative)
        result = self.evaluate(document, spec)
        self.assertEqual(result["repeated_row_count"], 0)
        self.assertEqual(result["exclusions"][0]["assay_id"], "assay.synthetic-0")
        alternative["status"] = "rejected"
        self.assertEqual(self.evaluate(document, spec)["exclusions"], [])

    def test_source_assay_repeated_across_membership_rows_is_held(self):
        document, spec = fixture()
        node(document, "assay.synthetic-1")["attrs"]["assay_accession"] = "synthetic-assay-0"
        result = self.evaluate(document, spec)
        self.assertEqual(len(result["exclusions"]), 2)
        self.assertTrue(
            all("repeated_source_assay_accession" in row["reasons"] for row in result["exclusions"])
        )

    def test_rights_metadata_qc_molecular_and_scope_holds(self):
        mutations = (
            lambda d: node(d, "cohort.synthetic")["attrs"]["rights"].update(research_use="denied"),
            lambda d: node(d, "cohort.synthetic")["attrs"]["rights"].update(access="unknown"),
            lambda d: node(d, "cohort.synthetic")["attrs"].update(approved_studies=[]),
            lambda d: node(d, "cohort.synthetic")["attrs"].update(admission_status="conditional"),
            lambda d: node(d, "cohort.synthetic")["attrs"].update(admission_status="held"),
            lambda d: node(d, "cohort.synthetic")["attrs"].update(row_status="metadata_only"),
            lambda d: node(d, "cohort.synthetic")["attrs"].update(row_status="unavailable_private"),
            lambda d: node(d, "assay.synthetic-0")["attrs"].update(qc_status="failed"),
            lambda d: node(d, "assay.synthetic-0")["attrs"].update(molecular_eligible=False),
            lambda d: node(d, "assay.synthetic-0")["attrs"].update(molecular_eligible=None),
            lambda d: node(d, "assay.synthetic-0")["attrs"].update(batch=None),
            lambda d: node(d, "assay.synthetic-0")["attrs"].update(measurement="RNA_expression"),
            lambda d: node(d, "biological_unit.synthetic-0")["attrs"].update(approved_studies=[]),
            lambda d: edge(d, "assay.synthetic-0", "in_cohort").update(status="uncertain"),
            lambda d: edge(d, "assay.synthetic-0", "data_file").update(status="uncertain"),
            lambda d: edge(d, "assay.synthetic-0", "data_file").update(status="rejected"),
            lambda d: node(d, "file.synthetic")["attrs"].update(role="catalogue_metadata"),
            lambda d: node(d, "file.synthetic")["attrs"].update(access="denied"),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                document, spec = fixture()
                mutate(document)
                result = self.evaluate(document, spec)
                self.assertTrue(result["exclusions"])

    def test_paired_measurements_are_explicit_and_do_not_imply_pairing(self):
        document, spec = fixture()
        spec.update(measurement=None, paired_measurements=["DNA_methylation", "RNA_expression"])
        result = self.evaluate(document, spec)
        self.assertFalse(result["ready"])
        self.assertTrue(
            all("paired_design_not_supported" in item["reasons"] for item in result["exclusions"])
        )
        spec["paired_measurements"] = []
        with self.assertRaisesRegex(ValueError, "measurement"):
            self.evaluate(document, spec)
        spec["cohort_ids"] = ["absent"]
        with self.assertRaisesRegex(ValueError, "cohort"):
            self.evaluate(document, spec)

    def test_no_unrequested_cohort_rows(self):
        document, spec = fixture()
        other = copy.deepcopy(node(document, "cohort.synthetic"))
        other["id"] = "cohort.other"
        document["nodes"].append(other)
        spec["cohort_ids"] = ["cohort.other"]
        self.assertEqual(graph.project_study(graph.validate_graph(document), spec), [])

    def test_uncertain_cohort_is_not_a_resolved_match(self):
        document, spec = fixture()
        edge(document, "assay.synthetic-0", "in_cohort")["status"] = "uncertain"
        rows = graph.project_study(graph.validate_graph(document), spec)
        self.assertIsNone(
            next(row for row in rows if row["assay_id"] == "assay.synthetic-0")["cohort_id"]
        )
        document["links"].reverse()
        self.assertEqual(graph.project_study(graph.validate_graph(document), spec), rows)

    def test_confirmed_participant_does_not_need_a_redundant_unit_node(self):
        document, spec = fixture()
        document["links"] = [
            item for item in document["links"] if item["relation"] != "independent_unit"
        ]
        spec["allowed_unit_bases"] = ["verified_participant"]
        result = self.evaluate(document, spec)
        self.assertTrue(result["ready"])
        self.assertEqual(
            result["eligible_rows"][0]["independent_unit"],
            result["eligible_rows"][0]["participant_id"],
        )
        self.assertEqual(result["eligible_rows"][0]["unit_basis"], "verified_participant")

    def test_tissue_filter_holds_wrong_tissue_without_erasing_candidate(self):
        document, spec = fixture()
        spec["tissue"] = "blood"
        node(document, "assay.synthetic-0")["attrs"]["tissue"] = "fibroblast"
        result = self.evaluate(document, spec)
        self.assertEqual(len(result["exclusions"]), 1)
        self.assertIn("tissue_not_requested", result["exclusions"][0]["reasons"])


class ValidationTests(unittest.TestCase):
    def test_invalid_graphs_fail_closed(self):
        mutations = (
            lambda d: d.update(schema_version=True),
            lambda d: d.update(scope="production"),
            lambda d: d.update(source_revision="main"),
            lambda d: d.update(matrix=[[1, 2]]),
            lambda d: d.update(evidence=[]),
            lambda d: d["evidence"].append(copy.deepcopy(d["evidence"][0])),
            lambda d: d["evidence"][0].update(path="../source.json"),
            lambda d: d["nodes"].append(copy.deepcopy(d["nodes"][0])),
            lambda d: d["nodes"][0].update(evidence=["missing"]),
            lambda d: d["nodes"][0]["attrs"].update(matrix=[[1]]),
            lambda d: d["nodes"][0]["attrs"].update(notes="x" * 4097),
            lambda d: d["nodes"][0]["attrs"].update(admission_status="approved"),
            lambda d: d["nodes"][0]["attrs"].update(row_status="claimed"),
            lambda d: d["nodes"][0]["attrs"]["rights"].update(research_use="approved"),
            lambda d: node(d, "assay.synthetic-0")["attrs"].update(molecular_eligible=1),
            lambda d: node(d, "assay.synthetic-0")["attrs"].update(covariates={"bad": [1]}),
            lambda d: node(d, "file.synthetic")["attrs"].update(revision="main"),
            lambda d: node(d, "file.synthetic")["attrs"].update(size_bytes=True),
            lambda d: node(d, "file.synthetic")["attrs"].update(manifest_evidence="absent"),
            lambda d: node(d, "file.synthetic")["attrs"].update(repo_id="unknown/repository"),
            lambda d: node(d, "participant.synthetic-0")["attrs"].update(
                linkage_evidence_basis="reviewed_assertion_not_reidentification"
            ),
            lambda d: node(d, "biological_unit.synthetic-0")["attrs"].update(
                linkage_evidence_basis="reviewed_assertion_not_reidentification"
            ),
            lambda d: d["links"].append(copy.deepcopy(d["links"][0])),
            lambda d: d["links"][0].update(target="missing"),
            lambda d: d["links"][0].update(target="file.synthetic"),
            lambda d: d["links"][0].update(status="probable"),
            lambda d: d["links"][0].update(reason=""),
            lambda d: d["links"][0].update(status="rejected"),
        )
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                document, _ = fixture()
                mutate(document)
                with self.assertRaises(ValueError):
                    graph.validate_graph(document)

    def test_duplicate_file_and_conflicting_confirmed_identity_rejected(self):
        document, _ = fixture()
        duplicate = copy.deepcopy(node(document, "file.synthetic"))
        duplicate["id"] = "file.duplicate"
        document["nodes"].append(duplicate)
        with self.assertRaisesRegex(ValueError, "duplicate immutable"):
            graph.validate_graph(document)
        document, _ = fixture()
        alternative = copy.deepcopy(edge(document, "assay.synthetic-0", "measured_from"))
        alternative["target"] = "specimen.synthetic-1"
        document["links"].append(alternative)
        with self.assertRaisesRegex(ValueError, "ambiguous confirmed"):
            graph.validate_graph(document)
        document, _ = fixture()
        contradictory = copy.deepcopy(edge(document, "assay.synthetic-0", "measured_from"))
        contradictory["status"] = "rejected"
        document["links"].append(contradictory)
        with self.assertRaisesRegex(ValueError, "contradictory"):
            graph.validate_graph(document)
        document["links"].reverse()
        with self.assertRaisesRegex(ValueError, "contradictory"):
            graph.validate_graph(document)

    def test_normalization_is_deterministic(self):
        document, _ = fixture()
        expected = graph.validate_graph(document).document
        document["nodes"].reverse()
        document["links"].reverse()
        self.assertEqual(graph.validate_graph(document).document, expected)

    def test_metadata_bounds(self):
        document, _ = fixture()
        with patch.object(graph, "MAX_NODES", 1):
            with self.assertRaisesRegex(ValueError, "bounded"):
                graph.validate_graph(document)


class SourceAndBundleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def test_private_graph_cannot_self_certify_admission(self):
        document, spec = fixture()
        bind_evidence(self.root, document)
        private_scope(document)
        checked = graph.validate_graph(document, self.root)
        rows = graph.project_study(checked, spec)
        self.assertTrue(
            all("private_graph_admission_not_verified" in row["reasons"] for row in rows)
        )
        self.assertEqual(build_design(rows, spec)["eligible_rows"], [])
        with self.assertRaisesRegex(ValueError, "checked source evidence"):
            graph.validate_graph(document)

    def test_public_graph_prohibits_private_identity_and_clinical_attributes(self):
        document, _ = fixture()
        bind_evidence(self.root, document)
        document["scope"] = "public_metadata"
        node(document, "cohort.synthetic")["attrs"]["approved_studies"] = []
        for item in document["nodes"]:
            if item["kind"] == "assay":
                item["attrs"].update(
                    disease=None,
                    tissue=None,
                    batch=None,
                    qc_status="unknown",
                    molecular_eligible=None,
                )
        with self.assertRaisesRegex(ValueError, "identity nodes"):
            graph.validate_graph(document, self.root)
        document["nodes"] = [
            item for item in document["nodes"] if item["kind"] in {"cohort", "assay", "file"}
        ]
        document["links"] = [
            item for item in document["links"] if item["relation"] in {"in_cohort", "data_file"}
        ]
        checked = graph.validate_graph(document, self.root)
        _, spec = fixture()
        self.assertEqual(
            build_design(graph.project_study(checked, spec), spec)["eligible_rows"], []
        )
        node(document, "assay.synthetic-0")["attrs"]["disease"] = "Kabuki"
        with self.assertRaisesRegex(ValueError, "clinical"):
            graph.validate_graph(document, self.root)

    def test_stale_source_bytes_missing_file_and_symlink_rejected(self):
        for action in ("stale", "missing", "symlink", "oversize"):
            with self.subTest(action=action):
                root = self.root / action
                document, _ = fixture()
                bind_evidence(root, document)
                path = root / "source.json"
                if action == "stale":
                    path.write_text("changed")
                elif action == "missing":
                    path.unlink()
                elif action == "symlink":
                    path.rename(root / "real.json")
                    path.symlink_to(root / "real.json")
                else:
                    path.write_bytes(b"x" * (graph.MAX_EVIDENCE_BYTES + 1))
                with self.assertRaises((ValueError, FileNotFoundError)):
                    graph.validate_graph(document, root)

    def test_readback_mismatch_is_not_fixed_by_rehashing_receipt(self):
        mutations = (
            lambda p: p.update(status="partial"),
            lambda p: p["releases"][0].update(hub_revision="5" * 40),
            lambda p: p["releases"][0].update(manifest_sha256="5" * 64),
            lambda p: p["releases"][0]["remote_objects"][0].update(observed_hash="5" * 64),
            lambda p: p["releases"][0]["remote_objects"][0].update(size_bytes=99),
            lambda p: p["releases"][0]["remote_objects"][0].update(status="missing"),
            lambda p: p["releases"][0]["remote_objects"][1].update(observed_hash="5" * 64),
            lambda p: p["releases"][0].update(source_manifest={}),
            lambda p: p["releases"][0].update(remote_objects=[]),
            lambda p: p["releases"][0]["objects"][0].update(sha256="5" * 64),
            lambda p: p.update(releases=[]),
        )
        for i, mutate in enumerate(mutations):
            with self.subTest(index=i):
                root = self.root / str(i)
                document, _ = fixture()
                proof = bind_evidence(root, document)
                private_scope(document)
                mutate(proof)
                document["evidence"][-1]["sha256"] = write(root / "proof.json", proof)
                with self.assertRaises(ValueError):
                    graph.validate_graph(document, root)

    def test_manifest_membership_and_rights_are_checked(self):
        document, _ = fixture()
        bind_evidence(self.root, document)
        private_scope(document)
        node(document, "file.synthetic")["attrs"]["redistribution_basis"] = "different"
        with self.assertRaisesRegex(ValueError, "manifest bytes or rights"):
            graph.validate_graph(document, self.root)
        node(document, "file.synthetic")["attrs"]["path"] = "absent.tsv"
        with self.assertRaisesRegex(ValueError, "absent or duplicated"):
            graph.validate_graph(document, self.root)

    def prepare_bundle(self, private=False):
        document, spec = fixture()
        bind_evidence(self.root, document)
        if private:
            private_scope(document)
        graph_path, plan_path = self.root / "graph-input.json", self.root / "studies.json"
        write(graph_path, document)
        write(
            plan_path,
            {
                "schema_version": 1,
                "source_revision": document["source_revision"],
                "studies": [spec],
            },
        )
        return graph_path, plan_path

    def test_bundle_is_complete_deterministic_exclusive_and_private_files(self):
        graph_path, plan_path = self.prepare_bundle()
        first = graph.run_bundle(self.root, graph_path, plan_path, self.root / "first")
        second = graph.run_bundle(self.root, graph_path, plan_path, self.root / "second")
        self.assertEqual(first, second)
        self.assertEqual(first["studies"][0]["eligible"], 16)
        self.assertEqual(len(first["objects"]), 6)
        for item in first["objects"]:
            path = self.root / "first" / item["path"]
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), item["sha256"])
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        with self.assertRaisesRegex(ValueError, "fresh"):
            graph.run_bundle(self.root, graph_path, plan_path, self.root / "first")
        self.assertFalse(first["scientific_admission"])
        self.assertFalse(first["numerical_execution"])
        header = (self.root / "first/synthetic-study/eligible.tsv").read_text().splitlines()[0]
        self.assertTrue(
            all(
                name in header
                for name in ("qc_status", "research_use", "source_access", "file_node_ids")
            )
        )
        report = json.loads((self.root / "first/synthetic-study/report.json").read_text())
        self.assertEqual(report["linkage_evidence_basis"], "synthetic_fixture")
        self.assertIn("scripts/study_evidence_graph.py", report["code_sha256"])
        self.assertNotIn("exclusions", report)
        self.assertEqual(report["eligible_sample_count"], 16)
        self.assertEqual(report["excluded_or_held_count"], 0)
        self.assertEqual(
            report["sample_tables"],
            {
                "eligible": "eligible.tsv",
                "exclusions": "exclusions.tsv",
                "design": "design.tsv",
                "contrasts": "contrasts.tsv",
            },
        )

    def test_compact_report_keeps_complete_manifest_bound_exclusion_table(self):
        graph_path, plan_path = self.prepare_bundle()
        document = json.loads(graph_path.read_text())
        for assay in ("assay.synthetic-0", "assay.synthetic-1"):
            node(document, assay)["attrs"]["qc_status"] = "failed"
        write(graph_path, document)
        result = graph.run_bundle(self.root, graph_path, plan_path, self.root / "compact")
        folder = self.root / "compact/synthetic-study"
        report = json.loads((folder / "report.json").read_text())
        self.assertNotIn("exclusions", report)
        self.assertEqual(report["eligible_sample_count"], 14)
        self.assertEqual(report["excluded_or_held_count"], 2)
        rows = (folder / report["sample_tables"]["exclusions"]).read_text().splitlines()
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[1].startswith("assay.synthetic-0\t"))
        self.assertTrue(rows[2].startswith("assay.synthetic-1\t"))
        self.assertTrue(all("qc_not_passed:failed" in row for row in rows[1:]))
        self.assertTrue(
            all(
                "synthetic-study/" + name in {item["path"] for item in result["objects"]}
                for name in report["sample_tables"].values()
            )
        )

    def test_private_route_and_output_path_guards(self):
        graph_path, plan_path = self.prepare_bundle(private=True)
        # Isolate the synthetic local-route test from the hosted CI environment.
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            with self.assertRaisesRegex(ValueError, "ignored data/silver"):
                graph.run_bundle(self.root, graph_path, plan_path, self.root / "public")
        for runner, ref, event in (
            ("github-hosted", "refs/heads/main", "push"),
            ("self-hosted", "refs/heads/main", "pull_request"),
            ("self-hosted", "refs/pull/1/merge", "push"),
        ):
            with (
                self.subTest(runner=runner, ref=ref, event=event),
                patch.dict(
                    os.environ,
                    {
                        "GITHUB_ACTIONS": "true",
                        "RUNNER_ENVIRONMENT": runner,
                        "GITHUB_REF": ref,
                        "GITHUB_EVENT_NAME": event,
                    },
                ),
            ):
                output = self.root / "data/silver/blocked"
                with self.assertRaisesRegex(ValueError, "public hosted"):
                    graph.run_bundle(self.root, graph_path, plan_path, output)
                self.assertFalse(output.exists())
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            result = graph.run_bundle(
                self.root, graph_path, plan_path, self.root / "data/silver/held"
            )
            self.assertEqual(result["studies"][0]["eligible"], 0)

    def test_changed_plan_and_symlinked_output_rejected(self):
        graph_path, plan_path = self.prepare_bundle()
        plan = json.loads(plan_path.read_text())
        plan["source_revision"] = "6" * 40
        write(plan_path, plan)
        with self.assertRaisesRegex(ValueError, "source revision"):
            graph.run_bundle(self.root, graph_path, plan_path, self.root / "out")
        plan["source_revision"] = "4" * 40
        plan["studies"].append(copy.deepcopy(plan["studies"][0]))
        write(plan_path, plan)
        with self.assertRaisesRegex(ValueError, "duplicate study"):
            graph.run_bundle(self.root, graph_path, plan_path, self.root / "out")
        plan["studies"].pop()
        write(plan_path, plan)
        (self.root / "linked").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "non-symlink"):
            graph.run_bundle(self.root, graph_path, plan_path, self.root / "linked/out")

    def test_duplicate_json_key_rejected_before_projection(self):
        graph_path, plan_path = self.prepare_bundle()
        graph_path.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            graph.run_bundle(self.root, graph_path, plan_path, self.root / "out")

    def test_cli_replay_bootstrap_holds_and_rejection(self):
        graph_path, plan_path = self.prepare_bundle()
        base = ["--root", str(self.root), "--studies", str(plan_path)]
        with redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(
                graph.main([*base, "--graph", str(graph_path), "--out", str(self.root / "cli")]), 0
            )
        self.assertEqual(json.loads(stdout.getvalue())["ready"], 1)
        document = json.loads(graph_path.read_text())
        with patch("study_graph_sources.build_public_graph", return_value=document):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    graph.main(
                        [*base, "--bootstrap-public", "--out", str(self.root / "bootstrap")]
                    ),
                    0,
                )
        plan = json.loads(plan_path.read_text())
        plan["studies"][0]["paired_measurements"] = ["DNA_methylation", "RNA_expression"]
        write(plan_path, plan)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                graph.main([*base, "--graph", str(graph_path), "--out", str(self.root / "held")]), 2
            )
        report = json.loads((self.root / "held/synthetic-study/report.json").read_text())
        self.assertIn("paired_design_not_supported", report["reasons"])
        with redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(
                graph.main([*base, "--graph", str(graph_path), "--out", str(self.root / "held")]), 1
            )
        self.assertIn("rejected", stderr.getvalue())

    def test_private_cli_does_not_print_counts_or_identifiers(self):
        graph_path, plan_path = self.prepare_bundle(private=True)
        with redirect_stdout(io.StringIO()) as stdout:
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
                self.assertEqual(
                    graph.main(
                        [
                            "--root",
                            str(self.root),
                            "--graph",
                            str(graph_path),
                            "--studies",
                            str(plan_path),
                            "--out",
                            str(self.root / "data/silver/cli"),
                        ]
                    ),
                    2,
                )
        self.assertEqual(stdout.getvalue(), "")

    def test_missing_private_evidence_never_exposes_path_or_identifier(self):
        graph_path, plan_path = self.prepare_bundle(private=True)
        document = json.loads(graph_path.read_text())
        private_marker = "private-participant-SYNTHETIC-ID-source.json"
        document["evidence"][0]["path"] = private_marker
        write(graph_path, document)
        with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr:
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
                status = graph.main(
                    [
                        "--root",
                        str(self.root),
                        "--graph",
                        str(graph_path),
                        "--studies",
                        str(plan_path),
                        "--out",
                        str(self.root / "data/silver/missing"),
                    ]
                )
        self.assertEqual(status, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertNotIn(private_marker, stderr.getvalue())
        self.assertNotIn(str(self.root), stderr.getvalue())
        self.assertEqual(
            stderr.getvalue(), "Evidence graph rejected (input_or_output_unavailable).\n"
        )

    def test_invalid_input_diagnostics_never_echo_exception_payload(self):
        graph_path, plan_path = self.prepare_bundle()
        for error in (ValueError("private-SYNTHETIC-payload"), KeyError("private-SYNTHETIC-key")):
            with self.subTest(error_type=type(error).__name__):
                with patch.object(graph, "run_bundle", side_effect=error):
                    with (
                        redirect_stdout(io.StringIO()) as stdout,
                        redirect_stderr(io.StringIO()) as stderr,
                    ):
                        status = graph.main(
                            [
                                "--root",
                                str(self.root),
                                "--graph",
                                str(graph_path),
                                "--studies",
                                str(plan_path),
                                "--out",
                                str(self.root / "invalid"),
                            ]
                        )
                self.assertEqual(status, 1)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(stderr.getvalue(), "Evidence graph rejected (invalid_input).\n")


if __name__ == "__main__":
    unittest.main()
