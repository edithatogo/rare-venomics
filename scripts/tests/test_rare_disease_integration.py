"""Independent integration receiving of public metadata; no native fits or uploads."""

from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rare_disease_batch as batch
import studies_orchestrator as orchestration

ROOT = batch.ROOT
CATALOGUE = (
    ROOT
    / "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-metabolights-raw.json"
)
# Historical whole-release evidence seeds an explicitly synthetic current-plan
# fixture below. It remains unchanged and is never a fresh Hub observation.
# Scoped current-checkout receipts have separate regressions.
HUB = (
    ROOT
    / "research/qualification/rare-disease-orchestration-2026-12-18/hub-inventory.whole-release.json"
)


class RareDiseaseIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.environment = patch.dict(os.environ, {"GITHUB_ACTIONS": "false"})
        cls.environment.start()
        cls.addClassCleanup(cls.environment.stop)
        cls.base = Path(cls.workspace.name).resolve() / "unsealed-public-run"
        cls.catalogue_sha = batch.ep.digest(CATALOGUE.read_bytes())
        cls.hub = Path(cls.workspace.name).resolve() / "invented-current-plan-inventory.json"
        retained = cls.read(HUB)
        plan = orchestration.pin(ROOT, orchestration.PLAN)["sha256"]
        _, _, releases = orchestration.source_selection(ROOT)
        for entry in retained["releases"]:
            release = releases[entry["release_id"]]
            if entry.get("status") == "remote_verified":
                manifest = cls.read(ROOT / release["manifest"]["path"])
                assert entry["manifest_sha256"] == release["manifest"]["sha256"]
                assert [batch.ep.object_pin(row, receipt=True) for row in entry["objects"]] == [
                    batch.ep.object_pin(row, receipt=False) for row in manifest["objects"]
                ]
            entry["plan_sha256"] = plan
        retained["plan_sha256"] = plan
        retained["fixture_scope"] = "invented current-plan binding; no fresh network observation"
        cls.save(cls.hub, retained)
        with patch.object(
            orchestration, "private_adapters", side_effect=AssertionError("native work forbidden")
        ):
            orchestration.run(
                ROOT,
                cls.base,
                inventory=cls.hub,
                catalogue=CATALOGUE,
                catalogue_sha256=cls.catalogue_sha,
            )

    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.folder = Path(self.workspace.name).resolve()
        self.run_dir = self.copy_attempt("run")

    def copy_attempt(self, name):
        out = self.folder / name
        shutil.copytree(self.base, out)
        return out

    @staticmethod
    def read(path):
        return json.loads(path.read_text())

    @staticmethod
    def save(path, value):
        path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

    def catalogue_fixture(self, change):
        # The production receiver requires catalogue locators inside its source
        # root. These temporary, ignored fixtures never alter the reviewed file.
        parent = ROOT / "artifacts/verification"
        parent.mkdir(parents=True, exist_ok=True)
        temporary = tempfile.TemporaryDirectory(prefix="rd-integration-", dir=parent)
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "invented-catalogue.json"
        document = self.read(CATALOGUE)
        change(document)
        self.save(path, document)
        return path, batch.ep.digest(path.read_bytes())

    def freeze(self, catalogue=CATALOGUE, expected=None, inventory=None):
        return orchestration.freeze(
            ROOT,
            self.hub if inventory is None else inventory,
            catalogue=catalogue,
            catalogue_sha256=self.catalogue_sha if expected is None else expected,
        )

    def test_historical_plan_receipt_remains_stale_without_fixture_projection(self):
        retained = self.read(HUB)
        fixture = self.read(self.hub)
        self.assertNotIn("fixture_scope", retained)
        self.assertNotEqual(retained["plan_sha256"], fixture["plan_sha256"])
        with self.assertRaisesRegex(ValueError, "stale inventory plan"):
            self.freeze(inventory=HUB)

    def test_current_plan_rejects_historical_catalogue_evidence(self):
        for name in (
            "research/qualification/methylation-catalogue-2026-12-18/reconciliation.json",
            "research/qualification/study-pipeline-2026-12-18/reconciliation-current.json",
            "research/qualification/study-pipeline-2026-12-18/reconciliation-main-69a7.json",
        ):
            with self.subTest(catalogue=name):
                catalogue = ROOT / name
                with self.assertRaisesRegex(ValueError, "catalogue source binding changed"):
                    orchestration.freeze(
                        ROOT,
                        catalogue=catalogue,
                        catalogue_sha256=batch.ep.digest(catalogue.read_bytes()),
                    )

    def replace_frozen_and_derived_status(self, frozen):
        body = {key: value for key, value in frozen.items() if key != "freeze_id"}
        frozen["freeze_id"] = batch.ep.digest(batch.ep.canonical(body))
        self.save(self.run_dir / "frozen-inventory.json", frozen)
        qc = self.read(self.run_dir / "preprocessing.json")
        benchmark = self.read(self.run_dir / "benchmark.json")
        previous = {}
        for track in orchestration.STUDIES:
            inputs = orchestration.study_inputs(frozen, track, qc, benchmark)
            self.save(self.run_dir / f"{track}.inputs.json", inputs)
            previous[track] = orchestration.disposition(frozen, inputs, previous)
            self.save(self.run_dir / f"{track}.receipt.json", previous[track])
        summary = self.read(self.run_dir / "run.json")
        summary.update(freeze_id=frozen["freeze_id"], studies=previous)
        self.save(self.run_dir / "run.json", summary)

    def test_all_catalogue_and_definition_sources_are_pinned_and_checked_for_dirt(self):
        frozen = self.freeze()
        expected = {row["path"] for row in self.read(CATALOGUE)["source_bindings"]}
        definitions = frozen["evidence_definitions"]
        expected.add(definitions["publication_plan_source"]["path"])
        expected.update(stage["source"]["protocol_path"] for stage in definitions["stages"])
        self.assertLessEqual(expected, {row["path"] for row in frozen["source_files"]})
        real_git = orchestration.subprocess.check_output
        for dirty in (
            "research/experiment-publication-plan.md",
            "conductor/tracks/t05-multiomics/spec.md",
            "research/datasets.md",
        ):
            with self.subTest(path=dirty):

                def observed_git(command, *, dirty=dirty, **kwargs):
                    if command[:3] == ["git", "status", "--porcelain"]:
                        return f" M {dirty}\n" if dirty in command else ""
                    return real_git(command, **kwargs)

                with (
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}),
                    patch.object(
                        orchestration.subprocess, "check_output", side_effect=observed_git
                    ),
                    self.assertRaisesRegex(ValueError, "hosted source tree differs"),
                ):
                    self.freeze()

    def test_actual_public_run_seals_existing_artifacts_and_separate_index(self):
        frozen = self.read(self.run_dir / "frozen-inventory.json")
        self.assertLess(
            (self.run_dir / "frozen-inventory.json").stat().st_size,
            batch.ep.MAX_JSON,
        )
        self.assertTrue(
            all(path.stat().st_size < batch.ep.MAX_JSON for path in self.run_dir.rglob("*.json"))
        )
        original_receipts = {
            track: (self.run_dir / f"{track}.receipt.json").read_bytes()
            for track in orchestration.STUDIES
        }
        with (
            patch.object(
                orchestration,
                "private_adapters",
                side_effect=AssertionError("native work forbidden"),
            ),
            patch.object(batch, "run", side_effect=AssertionError("second scheduler forbidden")),
        ):
            result = batch.finalize_orchestration(ROOT, self.run_dir, "integration-public")
        self.assertEqual(batch.verify_run(self.run_dir), result)
        self.assertEqual(result["orchestration"]["freeze_id"], frozen["freeze_id"])
        self.assertEqual(result["graph_revision"], frozen["evidence_graph"]["graph_revision"])
        self.assertNotEqual(frozen["graph"], frozen["evidence_graph"])
        self.assertEqual(frozen["evidence_graph"]["samples"], [])
        self.assertEqual(result["input_inventory_sha256"], self.catalogue_sha)
        self.assertEqual(
            [row["study_id"] for row in result["studies"]], ["E0", "E2", "E3", "E4", "E5", "E6"]
        )
        self.assertTrue(
            all(
                row["status"] == "held"
                and row["estimates"] == []
                and row["uncertainty"] == []
                and row["execution_graph_revision"] is None
                and not row["batch_inference_eligible"]
                for row in result["studies"]
            )
        )
        self.assertFalse(result["publication"]["uploaded"])
        self.assertEqual(
            original_receipts,
            {
                track: (self.run_dir / f"{track}.receipt.json").read_bytes()
                for track in orchestration.STUDIES
            },
        )
        before = batch.file_pin(self.run_dir, "output-manifest.json")
        index = batch.build_index([self.run_dir], self.folder / "index.json")
        self.assertEqual(index["runs"][0]["eligible_studies"], [])
        self.assertEqual(batch.file_pin(self.run_dir, "output-manifest.json"), before)

    def test_identical_objects_can_be_bound_at_different_immutable_hub_revisions(self):
        arrival = self.read(self.hub)
        arrival["hub_revision"] = "a" * 40
        _, _, releases = orchestration.source_selection(ROOT)
        for entry in arrival["releases"]:
            if entry["release_id"] in releases:
                registration = releases[entry["release_id"]]["registration"]
                if registration["mode"] != "reuse":
                    entry["hub_revision"] = "a" * 40
        path = self.folder / "invented-hub-revision.json"
        self.save(path, arrival)
        frozen = self.freeze(inventory=path)
        self.assertTrue(
            all(v["status"] == "verified" for v in frozen["catalogue_cohorts"].values())
        )
        self.assertTrue(any(v.get("hub_revision") == "a" * 40 for v in frozen["arrivals"].values()))
        self.assertNotEqual(
            frozen["catalogue_cohorts"]["GSE97362"]["catalogue_hub_revision"], "a" * 40
        )
        orchestration.verify_freeze(ROOT, frozen)

    def test_wrong_catalogue_hash_or_changed_source_binding_rejects(self):
        with self.assertRaisesRegex(ValueError, "catalogue digest"):
            self.freeze(expected="f" * 64)
        with self.assertRaisesRegex(ValueError, "catalogue path missing"):
            self.freeze(catalogue=None)
        path, expected = self.catalogue_fixture(
            lambda report: report["source_bindings"][0].update(sha256="f" * 64)
        )
        with self.assertRaisesRegex(ValueError, "source binding changed"):
            self.freeze(path, expected)

    def test_required_catalogue_object_conflicts_and_unverified_evidence_hold(self):
        changes = (
            lambda item: item.update(sha256="f" * 64),
            lambda item: item.update(size_bytes=item["size_bytes"] + 1),
            lambda item: item.update(presence="missing"),
            lambda item: item["verification"].update(tier="not_verified", intake_action="hold"),
        )
        for index, change in enumerate(changes):
            with self.subTest(index=index):

                def alter(report, mutate=change):
                    entry = next(x for x in report["accessions"] if x["accession"] == "GSE97362")
                    for item in entry["files"]:
                        mutate(item)

                path, expected = self.catalogue_fixture(alter)
                frozen = self.freeze(path, expected)
                self.assertEqual(frozen["catalogue_cohorts"]["GSE97362"]["status"], "held")
                qc = {row["accession"]: {"status": "passed"} for row in frozen["cohorts"]}
                inputs = orchestration.study_inputs(frozen, "T02", qc, {"status": "passed"})
                outcome = orchestration.disposition(frozen, inputs, {})
                self.assertIn("required_catalogue:GSE97362:held", outcome["reason_codes"])

    def test_required_catalogue_hold_prevents_private_dispatch(self):
        def alter(report):
            entry = next(x for x in report["accessions"] if x["accession"] == "GSE97362")
            entry["files"] = []

        catalogue, expected = self.catalogue_fixture(alter)
        private = self.folder / "invented-private-inventory.json"
        self.save(private, {"schema_version": 1})
        output = self.folder / f"private-{self.folder.name}"

        def cleanup_attempt():
            frozen_path = output / "frozen-inventory.json"
            if frozen_path.exists():
                freeze_id = self.read(frozen_path)["freeze_id"]
                path = ROOT / "data/silver/orchestration-attempts" / freeze_id / output.name
                shutil.rmtree(path, ignore_errors=True)

        self.addCleanup(cleanup_attempt)
        with patch.object(
            orchestration,
            "private_adapters",
            return_value=({}, orchestration.held("invented_boundary_double")),
        ) as native:
            result = orchestration.run(
                ROOT,
                output,
                mode="execute-private",
                inventory=self.hub,
                catalogue=catalogue,
                catalogue_sha256=expected,
                private_inventory=private,
                private_inventory_sha256=batch.ep.digest(private.read_bytes()),
            )
        native.assert_not_called()
        self.assertEqual(result["benchmark"]["status"], "held")

    def test_optional_catalogue_hold_does_not_add_required_kabuki_gate(self):
        def alter(report):
            entry = next(x for x in report["accessions"] if x["accession"] == "GSE218186")
            entry["files"] = []

        catalogue, expected = self.catalogue_fixture(alter)
        frozen = self.freeze(catalogue, expected)
        self.assertEqual(frozen["catalogue_cohorts"]["GSE218186"]["status"], "held")
        qc = {row["accession"]: {"status": "passed"} for row in frozen["cohorts"]}
        qc["GSE218186"] = {"status": "failed"}
        inputs = orchestration.study_inputs(frozen, "T02", qc, {"status": "passed"})
        outcome = orchestration.disposition(frozen, inputs, {})
        self.assertFalse(any("GSE218186" in reason for reason in outcome["reason_codes"]))
        self.assertTrue(all(row["status"] == "held" for row in frozen["evidence_designs"].values()))

    def test_frozen_inputs_cannot_be_combined_with_replacement_catalogue(self):
        with self.assertRaisesRegex(ValueError, "catalogue must come from the frozen"):
            orchestration.run(
                ROOT,
                self.folder / "conflicting-inputs",
                frozen_inventory=self.run_dir / "frozen-inventory.json",
                frozen_inventory_sha256=batch.file_pin(self.run_dir, "frozen-inventory.json")[
                    "sha256"
                ],
                catalogue=CATALOGUE,
                catalogue_sha256=self.catalogue_sha,
            )

    def test_tampered_inputs_disposition_and_summary_are_not_sealed(self):
        for name, change in (
            ("T02.inputs.json", lambda value: value.update(evidence_graph_revision="f" * 64)),
            ("T02.receipt.json", lambda value: value["reason_codes"].append("invented_reason")),
            ("run.json", lambda value: value.update(status="passed")),
        ):
            with self.subTest(name=name):
                directory = self.copy_attempt(name.replace(".", "-"))
                value = self.read(directory / name)
                change(value)
                self.save(directory / name, value)
                with self.assertRaises(ValueError):
                    batch.finalize_orchestration(ROOT, directory, "changed-status")

    def test_rehashed_semantic_freeze_still_requires_canonical_definitions(self):
        frozen = self.read(self.run_dir / "frozen-inventory.json")
        next(stage for stage in frozen["stages"] if stage["id"] == "E2")["hold_reason"] = (
            "Invented changed scientific disposition."
        )
        self.replace_frozen_and_derived_status(frozen)
        with self.assertRaisesRegex(ValueError, "frozen definition differs"):
            batch.finalize_orchestration(ROOT, self.run_dir, "changed-freeze")

    def test_changed_design_report_is_rejected_before_sealing(self):
        path = self.run_dir / "studies/E2/design-report.json"
        value = self.read(path)
        value["reasons"] = []
        self.save(path, value)
        with self.assertRaisesRegex(ValueError, "design .*differ"):
            batch.finalize_orchestration(ROOT, self.run_dir, "changed-design")

    def test_derived_design_exports_must_match_frozen_design_before_sealing(self):
        for name in ("eligible-samples.tsv", "exclusions.tsv", "design-00.tsv", "contrasts.json"):
            with self.subTest(name=name):
                directory = self.copy_attempt(name.replace(".", "-"))
                path = directory / "studies/E2" / name
                path.write_bytes(path.read_bytes() + b"invented changed exported row\n")
                with self.assertRaises(ValueError):
                    batch.finalize_orchestration(ROOT, directory, "changed-export")

    def test_missing_or_extra_design_exports_are_rejected_before_sealing(self):
        for action in ("missing", "extra"):
            with self.subTest(action=action):
                directory = self.copy_attempt(action + "-design-file")
                if action == "missing":
                    (directory / "studies/E2/exclusions.tsv").unlink()
                else:
                    (directory / "studies/E2/invented-extra.tsv").write_text("invented\n")
                with self.assertRaisesRegex(ValueError, "design export inventory"):
                    batch.finalize_orchestration(ROOT, directory, "changed-export-inventory")

    def test_unbound_catalogue_cannot_be_promoted_to_a_sealed_graph_run(self):
        directory = self.folder / "without-catalogue"
        orchestration.run(ROOT, directory, inventory=self.hub)
        with self.assertRaisesRegex(ValueError, "reviewed catalogue not bound"):
            batch.finalize_orchestration(ROOT, directory, "missing-catalogue")

    def test_sealed_design_receiving_checks_semantics_after_object_hash_recalculation(self):
        manifest = batch.finalize_orchestration(ROOT, self.run_dir, "sealed-design")
        name = "studies/E2/design-report.json"
        value = self.read(self.run_dir / name)
        value["reasons"] = []
        self.save(self.run_dir / name, value)
        manifest["objects"] = [
            batch.file_pin(self.run_dir, name) if row["path"] == name else row
            for row in manifest["objects"]
        ]
        self.save(self.run_dir / "output-manifest.json", manifest)
        with self.assertRaises(ValueError):
            batch.verify_run(self.run_dir)

    def test_frozen_inventory_corruption_fails_clean_readback(self):
        batch.finalize_orchestration(ROOT, self.run_dir, "corrupted-frozen")
        path = self.run_dir / "frozen-inventory.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "checksum or size"):
            batch.verify_run(self.run_dir)

    def test_private_held_projection_preserves_unknown_native_execution(self):
        out = self.folder / "private-held"
        with patch.object(
            orchestration, "private_adapters", side_effect=AssertionError("native work forbidden")
        ):
            orchestration.run(
                ROOT,
                out,
                mode="execute-private",
                inventory=self.hub,
                catalogue=CATALOGUE,
                catalogue_sha256=self.catalogue_sha,
            )
        manifest = batch.finalize_orchestration(ROOT, out, "private-held")
        result = self.read(out / "result.json")
        self.assertEqual(manifest["mode"], "private-status")
        self.assertIsNone(result["scientific_fits_ran"])
        self.assertIsNone(result["raw_preprocessing_ran"])
        self.assertEqual(result["native_result_scope"], "private_receipts_not_embedded")
        self.assertEqual(self.read(out / "graph.json")["samples"], [])
        self.assertTrue(all(row["estimates"] == [] for row in manifest["studies"]))
        batch.verify_run(out)

    def test_private_sample_rows_are_rejected_from_public_projection(self):
        path = self.run_dir / "graph.json"
        graph = self.read(path)
        graph["samples"] = [{"assay_accession": "invented-private-observation"}]
        self.save(path, graph)
        with self.assertRaisesRegex(ValueError, "omit private sample rows"):
            batch.finalize_orchestration(ROOT, self.run_dir, "private-rows")
        self.assertFalse((self.run_dir / "output-manifest.json").exists())

    def test_cli_finalizer_receives_existing_run_without_execution(self):
        with (
            patch.object(
                sys,
                "argv",
                [
                    "rare_disease_batch.py",
                    "finalize",
                    "--run",
                    str(self.run_dir),
                    "--run-id",
                    "cli-receive",
                ],
            ),
            redirect_stdout(io.StringIO()) as stdout,
        ):
            batch.main()
        self.assertEqual(json.loads(stdout.getvalue())["status"], "completed_with_holds")
        self.assertEqual(batch.verify_run(self.run_dir)["run_id"], "cli-receive")


if __name__ == "__main__":
    unittest.main()
