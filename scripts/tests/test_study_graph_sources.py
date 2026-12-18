"""Public projection regression and source-proof tampering checks."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from collections import Counter
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import study_evidence_graph as core  # noqa: E402
import study_graph_sources as sources  # noqa: E402
from experiment_pipeline import canonical, digest, regular  # noqa: E402
from historical_source_fixture import (  # noqa: E402
    HISTORICAL_REGISTRY_SHA256,
    SNAPSHOT_DIRECTORY,
    copy_historical_sources,
)


class PublicGraphSourcesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.plan = json.loads((ROOT / sources.PLAN).read_text())
        pins = {row["path"]: row["sha256"] for row in self.plan["evidence"]}
        copy_historical_sources(ROOT, self.root, [sources.PLAN, *pins], expected_sha256=pins)

    def write(self, name: str, value: object, *, repin: bool = True) -> None:
        raw = (json.dumps(value, indent=2) + "\n").encode()
        (self.root / name).write_bytes(raw)
        if repin and name != sources.PLAN:
            for item in self.plan["evidence"]:
                if item["path"] == name:
                    item["sha256"] = digest(raw)
            self.write(sources.PLAN, self.plan, repin=False)

    def change_inventory(self, fn: Callable[[dict], None]) -> None:
        value = json.loads((self.root / sources.INVENTORY).read_text())
        fn(value)
        self.write(sources.INVENTORY, value)

    def raw_release(self, value: dict) -> dict:
        return next(r for r in value["releases"] if r["release_id"] == "2026-12-08-geo-originals")

    def test_real_public_projection_is_repeatable_and_has_no_patient_inference(self) -> None:
        graph = sources.build_public_graph(self.root)
        self.assertEqual(canonical(graph), canonical(sources.build_public_graph(self.root)))
        self.assertEqual(
            canonical(core.validate_graph(graph, self.root).document), canonical(graph)
        )
        self.assertEqual(
            Counter(n["kind"] for n in graph["nodes"]), {"cohort": 8, "assay": 588, "file": 16}
        )
        self.assertEqual(len(graph["links"]), 625)
        self.assertEqual(graph["source_revision"], self.plan["source_revision"])
        for node in graph["nodes"]:
            attrs = node["attrs"]
            if node["kind"] == "assay":
                for name in ("disease", "tissue", "batch", "molecular_eligible"):
                    self.assertIsNone(attrs[name])
                self.assertEqual(attrs["qc_status"], "unknown")
                self.assertNotIn("participant_id", attrs)
            if node["kind"] == "cohort":
                self.assertEqual(attrs["approved_studies"], [])
                accepted = attrs["accession"] in {"GSE97362", "GSE116300"}
                self.assertEqual(
                    attrs["admission_status"], "accepted_scoped" if accepted else "conditional"
                )
            if node["kind"] == "file":
                self.assertEqual(len(attrs["revision"]), 40)
                self.assertEqual(len(attrs["sha256"]), 64)
        for link in graph["links"]:
            self.assertIn(link["relation"], {"in_cohort", "cohort_file"})
            self.assertFalse(
                link["source"].startswith("assay.") and link["target"].startswith("file.")
            )
        adnp = [
            n["attrs"]["path"]
            for n in graph["nodes"]
            if n["kind"] == "file" and "/GSE152427/" in n["attrs"]["path"]
        ]
        self.assertEqual(adnp, ["bronze/geo/GSE152427/GSE152427_Matrix_Signal_Intensities.txt.gz"])

    def test_changed_pinned_bytes_are_rejected(self) -> None:
        with (self.root / sources.RIGHTS).open("ab") as handle:
            handle.write(b" ")
        with self.assertRaisesRegex(ValueError, "pinned evidence changed"):
            sources.build_public_graph(self.root)

    def test_evidence_ids_duplicates_versions_and_links_are_validated(self) -> None:
        for mutation in ("id", "duplicate", "recursive", "version", "revision", "missing"):
            with self.subTest(mutation=mutation):
                plan = copy.deepcopy(self.plan)
                if mutation == "id":
                    plan["evidence"][0]["id"] = "wrong"
                elif mutation == "duplicate":
                    plan["evidence"].append(plan["evidence"][0])
                elif mutation == "recursive":
                    plan["evidence"][0]["path"] = sources.PLAN
                elif mutation == "version":
                    plan["schema_version"] = 2
                elif mutation == "missing":
                    plan["evidence"] = [
                        r for r in plan["evidence"] if r["path"] != sources.ADMISSION
                    ]
                else:
                    plan["source_revision"] = "main"
                self.write(sources.PLAN, plan)
                with self.assertRaises(ValueError):
                    sources.build_public_graph(self.root)
        self.write(sources.PLAN, self.plan)
        path = self.root / sources.RIGHTS
        raw = path.read_bytes()
        path.unlink()
        real = self.root / "rights-target.json"
        real.write_bytes(raw)
        path.symlink_to(real)
        with self.assertRaisesRegex(ValueError, "linked or nonregular"):
            sources.build_public_graph(self.root)

    def test_inventory_and_release_status_and_identity_are_enforced(self) -> None:
        original = json.loads((self.root / sources.INVENTORY).read_text())
        for key, value in (
            ("status", "pending"),
            ("hub_revision", "main"),
            ("dataset_repo_id", "someone/else"),
            ("manifest_sha256", "a" * 64),
        ):
            with self.subTest(key=key):
                modified = copy.deepcopy(original)
                self.raw_release(modified)[key] = value
                self.write(sources.INVENTORY, modified)
                with self.assertRaises(ValueError):
                    sources.build_public_graph(self.root)
        modified = copy.deepcopy(original)
        modified["status"] = "partial"
        self.write(sources.INVENTORY, modified)
        with self.assertRaisesRegex(ValueError, "incomplete immutable inventory"):
            sources.build_public_graph(self.root)
        modified = copy.deepcopy(original)
        modified["releases"].append(modified["releases"][0])
        self.write(sources.INVENTORY, modified)
        with self.assertRaisesRegex(ValueError, "duplicate source record"):
            sources.build_public_graph(self.root)

    def test_remote_proof_hash_size_method_and_status_must_match(self) -> None:
        original = json.loads((self.root / sources.INVENTORY).read_text())
        for key, value in (
            ("observed_hash", "a" * 64),
            ("local_sha256", "b" * 64),
            ("size_bytes", 1),
            ("size_bytes", True),
            ("status", "missing"),
            ("verification_method", "git_blob_sha1"),
        ):
            with self.subTest(key=key, value=value):
                modified = copy.deepcopy(original)
                self.raw_release(modified)["remote_objects"][0][key] = value
                self.write(sources.INVENTORY, modified)
                with self.assertRaisesRegex(ValueError, "immutable file proof mismatch"):
                    sources.build_public_graph(self.root)
        modified = copy.deepcopy(original)
        self.raw_release(modified)["remote_objects"] = [
            p
            for p in self.raw_release(modified)["remote_objects"]
            if not p["path_in_repo"].endswith("GSE97362_RAW.tar")
        ]
        self.write(sources.INVENTORY, modified)
        with self.assertRaisesRegex(ValueError, "file missing from verified inventory"):
            sources.build_public_graph(self.root)

    def test_declared_file_identity_cannot_disagree_with_remote_proof(self) -> None:
        def change(value: dict) -> None:
            self.raw_release(value)["objects"][0]["sha256"] = "c" * 64

        self.change_inventory(change)
        with self.assertRaisesRegex(ValueError, "immutable file proof mismatch"):
            sources.build_public_graph(self.root)

    def test_complete_inventory_cannot_omit_a_required_release(self) -> None:
        def change(value: dict) -> None:
            value["releases"] = [
                r for r in value["releases"] if r["release_id"] != "2026-12-08-geo-originals"
            ]

        self.change_inventory(change)
        with self.assertRaisesRegex(ValueError, "required verified release missing"):
            sources.build_public_graph(self.root)

    def test_manifest_needs_exact_immutable_readback_too(self) -> None:
        def change(value: dict) -> None:
            release = self.raw_release(value)
            proof = next(
                p for p in release["remote_objects"] if p["path_in_repo"].endswith("/manifest.json")
            )
            proof["observed_hash"] = "a" * 64

        self.change_inventory(change)
        with self.assertRaisesRegex(ValueError, "immutable manifest proof mismatch"):
            sources.build_public_graph(self.root)

    def test_source_measurement_and_platform_remain_explicit(self) -> None:
        path = sources.CATALOGUE + "/tables/datasets.jsonl"
        original = (self.root / path).read_bytes()
        for assay_types in (["Proteomics"], ["Methylation profiling", "Expression profiling"]):
            rows = [json.loads(line) for line in original.splitlines()]
            next(r for r in rows if r["accession"] == "GSE97362")["assay_types"] = assay_types
            raw = b"".join(canonical(row) + b"\n" for row in rows)
            (self.root / path).write_bytes(raw)
            next(r for r in self.plan["evidence"] if r["path"] == path)["sha256"] = digest(raw)
            self.write(sources.PLAN, self.plan)
            with self.assertRaisesRegex(ValueError, "assay measurement"):
                sources.build_public_graph(self.root)

    def test_ambiguous_and_duplicated_assays_are_rejected(self) -> None:
        path = sources.CATALOGUE + "/tables/assays.jsonl"
        original = (self.root / path).read_bytes()
        for fault in ("platform", "duplicate"):
            with self.subTest(fault=fault):
                rows = [json.loads(line) for line in original.splitlines()]
                row = next(r for r in rows if r["dataset_accession"] == "GSE97362")
                if fault == "platform":
                    row["platform_accessions"].append("GPL21145")
                else:
                    rows.append(row)
                raw = b"".join(canonical(r) + b"\n" for r in rows)
                (self.root / path).write_bytes(raw)
                next(r for r in self.plan["evidence"] if r["path"] == path)["sha256"] = digest(raw)
                self.write(sources.PLAN, self.plan)
                with self.assertRaisesRegex(ValueError, "assay platform|duplicate catalogue assay"):
                    sources.build_public_graph(self.root)

    def test_rights_do_not_turn_unknown_or_prohibition_into_permission(self) -> None:
        for prohibition, assessment, expected in (
            (True, "Supported by public GEO release/policy; no contrary notice", "denied"),
            (False, "Not evaluated", "unknown"),
            (None, "Supported by public GEO release/policy; no contrary notice", "unknown"),
        ):
            with self.subTest(expected=expected):
                rights = json.loads((self.root / sources.RIGHTS).read_text())
                row = next(r for r in rights["datasets"] if r["accession"] == "GSE97362")
                row["source_specific_prohibition_found"] = prohibition
                row["source_research_reuse_assessment"] = assessment
                self.write(sources.RIGHTS, rights)
                graph = sources.build_public_graph(self.root)
                cohort = next(n for n in graph["nodes"] if n["id"] == "cohort.GSE97362")
                self.assertEqual(cohort["attrs"]["rights"]["research_use"], expected)

    def test_source_url_normalization_is_narrow(self) -> None:
        self.assertEqual(
            sources._source_url("ftp://ftp.ncbi.nlm.nih.gov/a.tar"),
            "https://ftp.ncbi.nlm.nih.gov/a.tar",
        )
        for url in (
            "http://ftp.ncbi.nlm.nih.gov/a",
            "https://elsewhere.test/a",
            "https://ftp.ncbi.nlm.nih.gov/a?name=b",
            "https://ftp.ncbi.nlm.nih.gov/a#b",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                sources._source_url(url)

    def test_studies_keep_existing_acceptance_and_pairing_holds(self) -> None:
        studies = self.plan["studies"]
        self.assertEqual(len(studies), 12)
        selected40 = [s for s in studies if s["historical_acceptance"]]
        self.assertEqual(len(selected40), 6)
        self.assertTrue(all(s["factors"]["batch"] == [] for s in selected40))
        for study in studies:
            self.assertTrue(study["holds"])
        paired = [s for s in studies if s["id"].startswith("E6.")]
        self.assertEqual(len(paired), 2)
        self.assertTrue(all(s["measurement"] is None and not s["contrasts"] for s in paired))
        self.assertTrue(
            all(s["paired_measurements"] == ["DNA_methylation", "RNA_expression"] for s in paired)
        )


class HistoricalGraphSourcesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.committed = json.loads((ROOT / "research/study-evidence/v1/graph.json").read_bytes())
        expected = next(
            row["sha256"] for row in self.committed["evidence"] if row["path"] == sources.PLAN
        )
        raw = regular(
            ROOT,
            "research/qualification/study-pipeline-2026-12-18/historical-studies-v1.json",
        ).read_bytes()
        self.assertEqual(digest(raw), expected)
        plan = json.loads(raw)
        pins = {row["path"]: row["sha256"] for row in plan["evidence"]}
        self.assertEqual(
            {name: pins[name] for name in HISTORICAL_REGISTRY_SHA256},
            dict(HISTORICAL_REGISTRY_SHA256),
        )
        copy_historical_sources(ROOT, self.root, pins, expected_sha256=pins)
        target = self.root / sources.PLAN
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    def test_immutable_v1_replays_its_original_plan_and_registry_sources(self) -> None:
        graph = sources.build_public_graph(self.root)
        self.assertEqual(canonical(graph), canonical(self.committed))
        self.assertEqual(
            canonical(core.validate_graph(self.committed, self.root).document), canonical(graph)
        )
        with self.assertRaisesRegex(ValueError, "source evidence checksum differs"):
            core.validate_graph(self.committed, ROOT)

    def test_current_registry_versions_do_not_satisfy_historical_source_pins(self) -> None:
        committed = json.loads((ROOT / "research/study-evidence/v1/graph.json").read_bytes())
        for name, expected in HISTORICAL_REGISTRY_SHA256.items():
            with self.subTest(path=name):
                target = self.root / name
                historical = target.read_bytes()
                current = (ROOT / name).read_bytes()
                self.assertEqual(digest(historical), expected)
                self.assertNotEqual(digest(current), expected)
                target.write_bytes(current)
                try:
                    with self.assertRaisesRegex(ValueError, "pinned evidence changed"):
                        sources.build_public_graph(self.root)
                    with self.assertRaisesRegex(ValueError, "source evidence checksum differs"):
                        core.validate_graph(committed, self.root)
                finally:
                    target.write_bytes(historical)


class HistoricalSourceFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_missing_changed_or_linked_snapshot_cannot_fall_back_to_current_bytes(self) -> None:
        name = "research/experiments/pipeline.json"
        expected = HISTORICAL_REGISTRY_SHA256[name]
        historical = (ROOT / SNAPSHOT_DIRECTORY / name).read_bytes()
        for mutation in ("missing", "changed", "linked"):
            with self.subTest(mutation=mutation):
                repository = self.root / mutation / "repository"
                current = repository / name
                current.parent.mkdir(parents=True)
                current.write_bytes(historical)
                snapshot = repository / SNAPSHOT_DIRECTORY / name
                snapshot.parent.mkdir(parents=True)
                if mutation == "changed":
                    snapshot.write_bytes(historical + b" ")
                elif mutation == "linked":
                    snapshot.symlink_to(current)
                destination = self.root / mutation / "destination"
                with self.assertRaises((FileNotFoundError, ValueError)):
                    copy_historical_sources(
                        repository, destination, [name], expected_sha256={name: expected}
                    )
                self.assertFalse(destination.exists())

    def test_only_exact_historical_pins_select_snapshots_and_workflows_remain_supported(
        self,
    ) -> None:
        repository = self.root / "repository"
        current = {
            "research/experiments/pipeline.json": b'{"scope":"current fixture"}\n',
            ".github/workflows/fixture.yml": b"name: Fixture\n",
        }
        for name, raw in current.items():
            source = repository / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(raw)
        pins = {name: digest(raw) for name, raw in current.items()}
        destination = copy_historical_sources(
            repository, self.root / "destination", current, expected_sha256=pins
        )
        for name, raw in current.items():
            self.assertEqual((destination / name).read_bytes(), raw)
        name = "research/experiments/pipeline.json"
        with self.assertRaisesRegex(ValueError, "fixture source checksum differs"):
            copy_historical_sources(
                repository, self.root / "wrong-pin", [name], expected_sha256={name: "a" * 64}
            )
        with self.assertRaisesRegex(ValueError, "fresh or empty"):
            copy_historical_sources(repository, destination, current, expected_sha256=pins)


if __name__ == "__main__":
    unittest.main()
