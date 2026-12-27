"""Independent batch review: actual public metadata and synthetic corruption only."""

from __future__ import annotations

import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/hf-release"))
import publisher
import rare_disease_batch as batch

INVENTORY = (
    batch.ROOT
    / "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-metabolights-raw.json"
)


class RareDiseaseBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.base = Path(cls.workspace.name).resolve() / "baseline"
        cls.inventory_sha = batch.ep.digest(INVENTORY.read_bytes())
        cls.baseline = batch.run(
            batch.ROOT, INVENTORY, cls.inventory_sha, cls.base, "public-metadata-test"
        )

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name).resolve()
        self.run_dir = self.copy_run("run")

    def copy_run(self, name):
        out = self.folder / name
        shutil.copytree(self.base, out)
        return out

    @staticmethod
    def read(path):
        return json.loads(path.read_text())

    @staticmethod
    def save(path, value):
        path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")

    def reseal_artifact(self, name, value, directory=None):
        directory = self.run_dir if directory is None else directory
        self.save(directory / name, value)
        manifest = self.read(directory / "output-manifest.json")
        manifest["objects"] = [
            batch.file_pin(directory, name) if obj["path"] == name else obj
            for obj in manifest["objects"]
        ]
        self.save(directory / "output-manifest.json", manifest)
        return manifest

    def approval(self):
        pin = batch.file_pin(self.run_dir, "output-manifest.json")
        obj = next(row for row in self.baseline["objects"] if row["path"] == "result.json")
        return {
            "repo_id": batch.ep.HUB_REPOSITORY,
            "status": "approved_exact_deliverables",
            "run_manifest_sha256": pin["sha256"],
            "files": [
                {
                    "path": obj["path"],
                    "sha256": obj["sha256"],
                    "redistribution_basis": "Synthetic review approval; never an actual publication authority.",
                }
            ],
        }

    def test_actual_public_inventory_readback_preserves_holds_and_no_false_execution(self):
        identities = batch.source_identity(batch.ROOT)
        self.assertIn(
            "scripts/cohort_input_inventory.py", {row["path"] for row in identities["files"]}
        )
        result = batch.verify_run(self.run_dir)
        self.assertEqual(result["mode"], "dry-run")
        self.assertEqual(result["input_inventory_sha256"], self.inventory_sha)
        self.assertEqual(
            [row["study_id"] for row in result["studies"]], ["E0", "E2", "E3", "E4", "E5", "E6"]
        )
        self.assertTrue(
            all(
                row["status"] == "held"
                and row["estimates"] == []
                and row["uncertainty"] == []
                and not row["batch_inference_eligible"]
                for row in result["studies"]
            )
        )
        self.assertFalse(result["publication"]["uploaded"])
        outcomes = self.read(self.run_dir / "result.json")
        self.assertFalse(outcomes["scientific_fits_ran"])
        self.assertFalse(outcomes["raw_preprocessing_ran"])
        self.assertTrue(
            all(
                not row["reusable_qc"] and row["qc_outputs"] == []
                for row in outcomes["preprocessing"]
            )
        )
        self.assertEqual(self.read(self.run_dir / "graph.json")["samples"], [])
        definitions = self.read(self.run_dir / "study-definitions.json")
        self.assertEqual(
            definitions["requested_sequence"],
            [
                {"track_id": "T02", "stage_ids": ["E2", "E3"]},
                {"track_id": "T03", "stage_ids": ["E4"]},
                {"track_id": "T04", "stage_ids": ["E5"]},
            ],
        )
        self.assertFalse(definitions["sequence_provenance"]["numbered_aliases_created"])
        self.assertNotIn("requested_numbered_aliases", definitions)
        code = result["code"]
        self.assertEqual(
            code["content_revision"], batch.ep.digest(batch.ep.canonical(code["files"]))
        )
        self.assertEqual(
            {row["path"] for row in code["files"]},
            set((*batch.CODE_PATHS, *batch.ENVIRONMENT_PATHS, *batch.graph_api.provenance_paths())),
        )
        self.assertEqual(len(code["revision"]), 40)
        self.assertEqual(len(code["tree"]), 40)

    def test_current_registry_does_not_reuse_historical_catalogue_acceptance(self):
        for name in (
            "research/qualification/methylation-catalogue-2026-12-18/reconciliation.json",
            "research/qualification/study-pipeline-2026-12-18/reconciliation-current.json",
            "research/qualification/study-pipeline-2026-12-18/reconciliation-main-69a7.json",
            "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-cpic.json",
            "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-supplements.json",
            "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-storage.json",
        ):
            with self.subTest(catalogue=name):
                inventory = batch.ROOT / name
                output = self.folder / "stale-catalogue"
                with self.assertRaisesRegex(ValueError, "inventory source binding changed"):
                    batch.run(
                        batch.ROOT,
                        inventory,
                        batch.ep.digest(inventory.read_bytes()),
                        output,
                        "stale-catalogue",
                    )
                self.assertFalse(output.exists())

    def test_existing_run_cannot_be_overwritten_or_sealed_twice(self):
        with self.assertRaises(FileExistsError):
            batch.run(batch.ROOT, INVENTORY, self.inventory_sha, self.run_dir, "same")
        with self.assertRaisesRegex(ValueError, "already sealed"):
            batch.finish_manifest(self.run_dir, {})
        batch.verify_run(self.run_dir)

    def test_inventory_hash_type_and_source_binding_are_checked_before_output(self):
        out = self.folder / "attempt"
        with self.assertRaisesRegex(ValueError, "inventory digest differs"):
            batch.run(batch.ROOT, INVENTORY, "f" * 64, out, "test")
        self.assertFalse(out.exists())
        for key, value in (
            ("record_type", "unknown"),
            ("source_bindings", [{"path": "README.md", "sha256": "f" * 64}]),
        ):
            source = self.read(INVENTORY)
            source[key] = value
            path = self.folder / "modified-inventory.json"
            self.save(path, source)
            with self.assertRaises(ValueError):
                batch.run(batch.ROOT, path, batch.ep.digest(path.read_bytes()), out, "test")
            self.assertFalse(out.exists())

    def test_file_tampering_missing_extra_and_size_changes_reject(self):
        for case in ("content", "missing", "extra", "size"):
            with self.subTest(case=case):
                directory = self.copy_run(case)
                manifest_path = directory / "output-manifest.json"
                if case == "content":
                    with (directory / "result.json").open("a") as stream:
                        stream.write(" ")
                elif case == "missing":
                    (directory / "result.json").unlink()
                elif case == "extra":
                    (directory / "unexpected.txt").write_text("synthetic")
                else:
                    manifest = self.read(manifest_path)
                    manifest["objects"][0]["size_bytes"] += 1
                    self.save(manifest_path, manifest)
                with self.assertRaises((ValueError, OSError)):
                    batch.verify_run(directory)

    def test_manifest_duplicate_reserved_path_and_invalid_size_reject(self):
        for case in ("duplicate", "reserved", "traversal", "negative", "boolean"):
            with self.subTest(case=case):
                directory = self.copy_run(case)
                path = directory / "output-manifest.json"
                manifest = self.read(path)
                if case == "duplicate":
                    manifest["objects"].append(manifest["objects"][0])
                elif case in {"reserved", "traversal"}:
                    manifest["objects"][0]["path"] = (
                        "output-manifest.json" if case == "reserved" else "../outside"
                    )
                else:
                    manifest["objects"][0]["size_bytes"] = -1 if case == "negative" else True
                self.save(path, manifest)
                with self.assertRaises(ValueError):
                    batch.verify_run(directory)

    def test_symlink_files_directories_and_run_output_reject(self):
        for kind in ("file", "directory"):
            directory = self.copy_run(kind)
            target = directory / ("graph.json" if kind == "file" else "studies/E2")
            outside = self.folder / f"outside-{kind}"
            target.rename(outside)
            target.symlink_to(outside, target_is_directory=kind == "directory")
            with self.assertRaises(ValueError):
                batch.verify_run(directory)
        alias = self.folder / "run-alias"
        alias.symlink_to(self.run_dir, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "linked run output"):
            batch.run(batch.ROOT, INVENTORY, self.inventory_sha, alias / "new", "test")

    def test_resealed_graph_cannot_bind_a_different_input_inventory(self):
        value = self.read(self.run_dir / "graph.json")
        value["inventory_sha256"] = "f" * 64
        value["graph_revision"] = batch.ep.digest(
            batch.ep.canonical(
                {key: item for key, item in value.items() if key != "graph_revision"}
            )
        )
        manifest = self.reseal_artifact("graph.json", value)
        manifest["graph_revision"] = value["graph_revision"]
        self.save(self.run_dir / "output-manifest.json", manifest)
        with self.assertRaisesRegex(ValueError, "graph inventory binding differs"):
            batch.verify_run(self.run_dir)

    def test_cross_bindings_and_unsupported_run_schema_reject(self):
        for key, value in (
            ("graph_revision", "f" * 64),
            ("input_inventory_sha256", "f" * 64),
            ("study_definitions_sha256", "f" * 64),
            ("schema_version", True),
            ("record_type", "unrecognised"),
            ("mode", "executed"),
            ("scientific_admission", True),
        ):
            with self.subTest(key=key):
                directory = self.copy_run(key)
                path = directory / "output-manifest.json"
                manifest = self.read(path)
                manifest[key] = value
                self.save(path, manifest)
                with self.assertRaises(ValueError):
                    batch.verify_run(directory)

    def test_false_execution_and_estimates_reject_even_after_internal_resealing(self):
        for case in (
            "scientific_fits_ran",
            "raw_preprocessing_ran",
            "estimates",
            "eligibility",
            "outcomes",
        ):
            with self.subTest(case=case):
                directory = self.copy_run(case)
                result = self.read(directory / "result.json")
                if case in {"scientific_fits_ran", "raw_preprocessing_ran"}:
                    result[case] = True
                elif case == "estimates":
                    result["studies"][0]["estimates"] = [{"estimate": 1.0}]
                elif case == "eligibility":
                    result["studies"][0]["batch_inference_eligible"] = True
                else:
                    result["studies"][0]["status"] = "failed"
                manifest = self.reseal_artifact("result.json", result, directory)
                if case != "outcomes":
                    manifest["studies"] = result["studies"]
                self.save(directory / "output-manifest.json", manifest)
                with self.assertRaises(ValueError):
                    batch.verify_run(directory)

    def test_accepted_benchmark_identity_is_checked_without_claiming_replay(self):
        gate = batch.benchmark_gate(batch.ROOT)
        self.assertTrue(gate["reference_verified"])
        self.assertFalse(gate["replay_executed"])
        self.assertFalse(gate["numerical_comparison_passed"])
        target = self.folder / batch.REFERENCE
        target.parent.mkdir(parents=True)
        target.write_text("{}")
        with self.assertRaisesRegex(ValueError, "reference changed"):
            batch.benchmark_gate(self.folder)

    def test_parallel_preparation_keeps_optional_failure_separate(self):
        source = self.read(INVENTORY)
        source["accessions"][0]["files"][0].pop("sha256")
        results = batch.prepare_cohorts(source, "a" * 64, "b" * 64)
        self.assertEqual(results[0]["status"], "failed")
        self.assertTrue(all(row["status"] == "held" for row in results[1:]))
        self.assertTrue(
            all(
                row["qc_outputs"] == [] and not row["raw_preprocessing_executed"] for row in results
            )
        )
        self.assertTrue(any("non_methylation_context_only" in row["reasons"] for row in results))

    def test_design_artifacts_preserve_rows_contrasts_and_exclusion_reasons(self):
        out = self.folder / "synthetic-design"
        batch.retain_design(
            out,
            {
                "study_id": "E2",
                "eligible_samples": [
                    {
                        "dataset_accession": "synthetic",
                        "assay_accession": "s1",
                        "role": "case",
                        "disease": "synthetic",
                        "tissue": "whole_blood",
                        "platform": "synthetic",
                    }
                ],
                "exclusions": [{"assay_accession": "s2", "reasons": ["unknown_link", "held_qc"]}],
                "requested_contrasts": [{"id": "case_minus_control"}],
                "missing_combinations": [{"group": "control"}],
                "designs": [
                    {"columns": ["intercept", "case"], "row_ids": ["s1"], "matrix": [[1, 1]]}
                ],
            },
        )
        self.assertIn("s1\t1\t1", (out / "studies/E2/design-00.tsv").read_text())
        self.assertIn("unknown_link;held_qc", (out / "studies/E2/exclusions.tsv").read_text())
        self.assertEqual(
            self.read(out / "studies/E2/missing-combinations.json")["combinations"],
            [{"group": "control"}],
        )

    def test_index_is_rebuildable_separate_and_deduplicates_same_run(self):
        before = batch.file_pin(self.run_dir, "output-manifest.json")
        path = self.folder / "index.json"
        first = batch.build_index([self.run_dir, self.run_dir], path)
        second = batch.build_index([self.run_dir], path)
        self.assertEqual(first, second)
        self.assertEqual(len(second["runs"]), 1)
        self.assertEqual(second["runs"][0]["eligible_studies"], [])
        self.assertEqual(batch.file_pin(self.run_dir, "output-manifest.json"), before)

    def test_index_conflicting_run_id_inside_run_and_symlink_reject(self):
        other = self.copy_run("other-copy")
        with self.assertRaisesRegex(ValueError, "conflicting immutable run identity"):
            batch.build_index([self.run_dir, other], self.folder / "index.json")
        with self.assertRaisesRegex(ValueError, "outside immutable runs"):
            batch.build_index([self.run_dir], self.run_dir / "index.json")
        alias = self.folder / "index-alias"
        alias.symlink_to(self.run_dir, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "linked summary index"):
            batch.build_index([self.run_dir], alias / "index.json")

    def test_exact_approved_subset_uses_existing_publisher_without_upload(self):
        approval = self.folder / "approval.json"
        self.save(approval, self.approval())
        output = self.folder / "publisher-proposal.json"
        proposal = batch.stage_approved(self.run_dir, approval, output)
        publisher.validate_manifest(proposal)
        payloads = publisher.prepare(
            proposal,
            output.read_bytes(),
            self.run_dir,
            self.folder,
            False,
            self.baseline["code"]["revision"],
        )
        self.assertEqual(len(payloads), 3)  # One selected file plus publisher manifest/provenance.
        self.assertEqual([obj["source_path"] for obj in proposal["objects"]], ["result.json"])
        self.assertEqual(proposal["repo_id"], batch.ep.HUB_REPOSITORY)
        self.assertFalse(batch.verify_run(self.run_dir)["publication"]["uploaded"])

    def test_approval_wrong_destination_hash_rights_missing_or_duplicate_reject(self):
        changes = (
            lambda value: value.update(repo_id="unapproved/repo"),
            lambda value: value.update(status="proposed"),
            lambda value: value.update(run_manifest_sha256="f" * 64),
            lambda value: value["files"][0].update(sha256="f" * 64),
            lambda value: value["files"][0].update(path="unknown.json"),
            lambda value: value["files"][0].update(path="../outside"),
            lambda value: value["files"][0].update(redistribution_basis=" "),
            lambda value: value["files"].append(value["files"][0]),
            lambda value: value.update(files=[]),
        )
        for index, change in enumerate(changes):
            with self.subTest(case=index):
                value = copy.deepcopy(self.approval())
                change(value)
                approval = self.folder / f"approval-{index}.json"
                self.save(approval, value)
                output = self.folder / f"proposal-{index}.json"
                with self.assertRaises(ValueError):
                    batch.stage_approved(self.run_dir, approval, output)
                self.assertFalse(output.exists())

    def test_staging_cannot_change_immutable_run_via_direct_or_linked_output(self):
        approval = self.folder / "approval.json"
        self.save(approval, self.approval())
        with self.assertRaisesRegex(ValueError, "outside immutable run"):
            batch.stage_approved(self.run_dir, approval, self.run_dir / "new.json")
        alias = self.folder / "alias"
        alias.symlink_to(self.run_dir, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "linked release proposal"):
            batch.stage_approved(self.run_dir, approval, alias / "new.json")
        batch.verify_run(self.run_dir)

    def test_writers_reject_linked_and_traversal_outputs(self):
        alias = self.folder / "alias"
        alias.symlink_to(self.run_dir, target_is_directory=True)
        for function in (
            lambda root, path: batch.write_json(root, path, {}),
            lambda root, path: batch.write_table(root, path, ["x"], [[1]]),
        ):
            for root, relative in ((alias, "new.json"), (self.folder, "../outside")):
                with self.assertRaises(ValueError):
                    function(root, relative)
        batch.verify_run(self.run_dir)

    def test_cli_dispatches_all_commands_without_publication(self):
        approval = self.folder / "approval.json"
        self.save(approval, self.approval())
        calls = [
            ["verify", "--run", str(self.run_dir)],
            ["index", "--run", str(self.run_dir), "--output", str(self.folder / "cli-index.json")],
            [
                "stage-approved",
                "--run",
                str(self.run_dir),
                "--approval",
                str(approval),
                "--output",
                str(self.folder / "cli-proposal.json"),
            ],
            [
                "dry-run",
                "--inventory",
                str(INVENTORY),
                "--expected-sha256",
                self.inventory_sha,
                "--out",
                str(self.folder / "cli-run"),
                "--run-id",
                "cli-readback",
            ],
        ]
        for arguments in calls:
            buffer = io.StringIO()
            with (
                patch.object(sys, "argv", ["rare-disease-batch", *arguments]),
                redirect_stdout(buffer),
            ):
                batch.main()
            self.assertEqual(json.loads(buffer.getvalue())["command"], arguments[0])
        batch.verify_run(self.folder / "cli-run")


if __name__ == "__main__":
    unittest.main()
