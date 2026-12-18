"""Invented registry fixtures verify orchestration; no empirical fits are performed."""

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_qc_orchestration as preprocessing
import kabuki_benchmark_replay as replay
import studies_orchestrator as orchestration


class OrchestrationBoundary(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.output = self.root / "attempt"
        self.source_revision = "a" * 40
        self.hub_revision = "b" * 40
        self.enterContext(patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}))
        self.git = self.enterContext(
            patch.object(
                orchestration.subprocess,
                "check_output",
                side_effect=lambda args, **kwargs: (
                    self.source_revision if args[1] == "rev-parse" else ""
                ),
            )
        )
        for name in (*orchestration.CODE, orchestration.PROTOCOL):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("Invented pinned source for boundary testing only.\n")
        self.write(self.root / orchestration.BENCHMARK, {"invented": True})
        self.accessions = ["GSE97362", "GSE116300", "GSE218186", "GSE74432", "GSE191276"]
        releases = []
        self.release_for = {}
        for index, accession in enumerate(self.accessions + ["GSE126575"]):
            key = f"fixture-release-{index}"
            self.release_for[accession] = key
            name = f"research/releases/{key}/manifest.json"
            self.write(
                self.root / name,
                {
                    "objects": [
                        {
                            "accession": accession,
                            "path_in_repo": f"bronze/{accession}/raw.tar",
                            "size_bytes": index + 10,
                            "sha256": "c" * 64,
                        }
                    ]
                },
            )
            release = {
                "id": key,
                "manifest": name,
                "manifest_sha256": orchestration.cohort_native_qc.digest(self.root / name),
                "owner_milestone": "T09.hf_publication",
                "consumer_stages": [],
                "mode": "publish",
            }
            if accession == "GSE191276":
                release.update(mode="reuse", revision="d" * 40)
            releases.append(release)
        self.stages = [
            self.stage("E0", [], ["T01.admission"]),
            self.stage("E2", ["E0"], ["T02.ready"], cohort="GSE97362"),
            self.stage("E3", ["E2"], ["T07.selected_backend"]),
            self.stage(
                "E4",
                ["E3"],
                ["T02.results"],
                primary_source="GSE74432",
                corroboration_candidate="GSE191276",
            ),
            self.stage("E5", ["E4"], ["T03.results"]),
        ]
        self.stages[2]["axes"] = {"candidate_cohort": ["GSE116300", "GSE218186"]}
        self.plan = {
            "schema_version": 1,
            "experiment_id": "invented-boundary-plan",
            "repository": orchestration.pipeline.REPOSITORY,
            "dataset_repo_id": orchestration.pipeline.HUB_REPOSITORY,
            "evidence_standard": {
                "repository": "edithatogo/repository-standards",
                "revision": "1" * 40,
                "script_sha256": "2" * 64,
                "schema_sha256": "3" * 64,
            },
            "input_releases": releases,
            "stages": self.stages,
        }
        self.write(self.root / orchestration.PLAN, self.plan)
        datasets = [
            {"accession": accession, "originals": {"release_id": self.release_for[accession]}}
            for accession in self.accessions
        ]
        self.write(self.root / orchestration.DISPOSITIONS, {"datasets": datasets})
        self.write(self.root / orchestration.RIGHTS, {"datasets": datasets})
        self.graph = {
            "milestones": [
                {"id": "T01.admission", "status": "complete", "requires": []},
                {"id": "T02.ready", "status": "complete", "requires": ["T01.admission"]},
                {"id": "T07.selected_backend", "status": "complete", "requires": []},
                {"id": "T02.results", "status": "in_progress", "requires": ["T02.ready"]},
                {"id": "T03.results", "status": "held", "requires": ["T02.results"]},
            ]
        }
        self.write(self.root / "conductor/dependencies.json", self.graph)

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2) + "\n")

    @staticmethod
    def stage(key, parents, milestones, **parameters):
        return {
            "id": key,
            "label": f"Invented boundary {key}",
            "requires": parents,
            "requires_milestones": milestones,
            "input_release": None,
            "adapter": "planned-science",
            "scope": "scientific",
            "axes": {},
            "parameters": {"protocol": orchestration.PROTOCOL, **parameters},
            "hold_reason": f"Retain canonical {key} scientific hold.",
        }

    def inventory(self):
        _, _, releases = orchestration.source_selection(self.root)
        rows = []
        for key, release in releases.items():
            manifest = orchestration.read(self.root / release["manifest"]["path"])
            registration = release["registration"]
            rows.append(
                {
                    "schema_version": 1,
                    "record_type": "verified_pipeline_input",
                    "role": "input",
                    "status": "remote_verified",
                    "release_id": key,
                    "dataset_repo_id": orchestration.pipeline.HUB_REPOSITORY,
                    "source_revision": self.source_revision,
                    "plan_sha256": orchestration.pin(self.root, orchestration.PLAN)["sha256"],
                    "manifest_sha256": release["manifest"]["sha256"],
                    "manifest_path": release["manifest"]["path"],
                    "source_manifest": {k: release["manifest"][k] for k in ("path", "sha256")},
                    "hub_revision": registration.get("revision", self.hub_revision),
                    "objects": [
                        orchestration.pipeline.object_pin(obj, receipt=False)
                        for obj in manifest["objects"]
                    ],
                }
            )
        document = {
            "schema_version": 1,
            "record_type": "pipeline_inventory",
            "command": "inventory-inputs",
            "status": "complete",
            "source_revision": self.source_revision,
            "plan_sha256": orchestration.pin(self.root, orchestration.PLAN)["sha256"],
            "hub_revision": self.hub_revision,
            "releases": rows,
        }
        path = self.root / "hub-inventory.json"
        self.write(path, document)
        return path, document

    @staticmethod
    def rehash(frozen):
        frozen["freeze_id"] = orchestration.pipeline.digest(
            orchestration.pipeline.canonical({k: v for k, v in frozen.items() if k != "freeze_id"})
        )

    def qc(self, status="passed"):
        return {
            accession: {"status": status, "reason_codes": ["invented fixture"]}
            for accession in self.accessions
        }

    def test_source_selection_keeps_canonical_cohorts_and_excludes_venomics(self):
        _, cohorts, releases = orchestration.source_selection(self.root)
        by_id = {row["accession"]: row for row in cohorts}
        self.assertEqual(set(by_id), set(self.accessions))
        self.assertEqual(by_id["GSE218186"]["optional_for"], ["T02"])
        self.assertEqual(by_id["GSE191276"]["optional_for"], ["T03"])
        self.assertEqual(by_id["GSE74432"]["required_by"], ["T03"])
        self.assertNotIn(self.release_for["GSE126575"], releases)

    def test_freeze_is_deterministic_and_binds_sources_graph_rights_and_roles(self):
        inventory, _ = self.inventory()
        frozen = orchestration.freeze(self.root, inventory)
        self.assertEqual(frozen, orchestration.freeze(self.root, inventory))
        orchestration.verify_freeze(self.root, frozen)
        self.assertEqual(
            frozen["canonical_studies"], {"T02": ["E2", "E3"], "T03": ["E4"], "T04": ["E5"]}
        )
        self.assertIsNone(frozen["numbered_study_aliases"])
        self.assertFalse(frozen["publication_enabled"])
        self.assertFalse(frozen["scientific_promotion"])
        self.assertTrue(
            all(item["status"] == "remote_verified" for item in frozen["arrivals"].values())
        )
        self.assertIn(orchestration.RIGHTS, {item["path"] for item in frozen["source_files"]})

    def test_source_drift_and_unhashed_modification_reject(self):
        frozen = orchestration.freeze(self.root)
        changed = copy.deepcopy(frozen)
        changed["publication_enabled"] = True
        with self.assertRaisesRegex(ValueError, "freeze modified"):
            orchestration.verify_freeze(self.root, changed)
        (self.root / orchestration.CODE[0]).write_text("source changed\n")
        with self.assertRaisesRegex(ValueError, "frozen source changed"):
            orchestration.verify_freeze(self.root, frozen)

    def test_rehashed_semantic_tamper_and_removed_source_pins_reject(self):
        frozen = orchestration.freeze(self.root)
        for field in ("graph", "stages", "cohorts", "source_files"):
            changed = copy.deepcopy(frozen)
            if field == "graph":
                changed[field]["milestones"]["T03.results"]["status"] = "complete"
            else:
                changed[field].pop()
            self.rehash(changed)
            with self.subTest(field=field), self.assertRaises(ValueError):
                orchestration.verify_freeze(self.root, changed)

    def test_changed_revision_and_dirty_hosted_freeze_reject(self):
        frozen = orchestration.freeze(self.root)
        self.source_revision = "e" * 40
        with self.assertRaisesRegex(ValueError, "revision changed"):
            orchestration.verify_freeze(self.root, frozen)
        self.git.side_effect = lambda args, **kwargs: (
            self.source_revision if args[1] == "rev-parse" else " M source\n"
        )
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            with self.assertRaisesRegex(ValueError, "source tree"):
                orchestration.freeze(self.root)

    def test_default_dry_run_never_invokes_private_adapters_or_publication(self):
        with (
            patch.object(orchestration, "private_adapters") as private,
            patch.object(orchestration.subprocess, "run") as external,
        ):
            result = orchestration.run(self.root, self.output)
        private.assert_not_called()
        external.assert_not_called()
        self.assertEqual(result["status"], "dry_run_complete")
        self.assertFalse(result["publication_enabled"])
        self.assertTrue(all(row["status"] == "held" for row in result["studies"].values()))
        for track in orchestration.STUDIES:
            inputs = orchestration.read(self.output / f"{track}.inputs.json")
            self.assertEqual(inputs["freeze_id"], result["freeze_id"])
            self.assertEqual(
                [row["id"] for row in inputs["stages"]], list(orchestration.STUDIES[track])
            )
            self.assertEqual(
                result["studies"][track]["input_sha256"],
                orchestration.pipeline.digest(orchestration.pipeline.canonical(inputs)),
            )
        with self.assertRaises(FileExistsError):
            orchestration.run(self.root, self.output)

    def test_optional_cohorts_do_not_add_required_failures(self):
        inventory, _ = self.inventory()
        frozen = orchestration.freeze(self.root, inventory)
        qc = self.qc()
        qc["GSE218186"] = {"status": "failed"}
        qc["GSE191276"] = {"status": "failed"}
        for accession in ("GSE218186", "GSE191276"):
            frozen["arrivals"][self.release_for[accession]] = {"status": "held"}
        previous = {"T02": {"status": "passed"}}
        for track in ("T02", "T03"):
            inputs = orchestration.study_inputs(frozen, track, qc, {"status": "passed"})
            result = orchestration.disposition(frozen, inputs, previous)
            self.assertFalse(
                any(
                    "GSE218186" in reason or "GSE191276" in reason
                    for reason in result["reason_codes"]
                )
            )
            self.assertFalse(
                any(reason.startswith("required_arrival:") for reason in result["reason_codes"])
            )

    def test_required_inputs_benchmark_and_ancestor_gates_have_explicit_reasons(self):
        self.graph["milestones"][0]["status"] = "held"
        self.write(self.root / "conductor/dependencies.json", self.graph)
        frozen = orchestration.freeze(self.root)
        inputs = orchestration.study_inputs(frozen, "T02", self.qc("failed"), {"status": "held"})
        result = orchestration.disposition(frozen, inputs, {})
        self.assertIn("accepted_kabuki_benchmark_not_replayed", result["reason_codes"])
        self.assertIn("milestone:T01.admission:held", result["reason_codes"])
        self.assertTrue(
            any(
                reason.startswith("required_cohort:GSE97362:failed")
                for reason in result["reason_codes"]
            )
        )
        self.assertTrue(
            any(reason.startswith("required_arrival:") for reason in result["reason_codes"])
        )

    def test_all_complete_flags_cannot_enable_planned_science(self):
        for row in self.graph["milestones"]:
            row["status"] = "complete"
        self.write(self.root / "conductor/dependencies.json", self.graph)
        inventory, _ = self.inventory()
        frozen = orchestration.freeze(self.root, inventory)
        previous = {track: {"status": "passed"} for track in orchestration.STUDIES}
        for track in orchestration.STUDIES:
            inputs = orchestration.study_inputs(frozen, track, self.qc(), {"status": "passed"})
            result = orchestration.disposition(frozen, inputs, previous)
            self.assertEqual(result["status"], "held")
            self.assertTrue(
                any(
                    reason.endswith(":planned_science_not_executable")
                    for reason in result["reason_codes"]
                )
            )
        inputs["stages"][0]["adapter"] = "arbitrary-command"
        with self.assertRaisesRegex(ValueError, "unreviewed scientific adapter"):
            orchestration.disposition(frozen, inputs, previous)

    def test_wrong_immutable_receipt_objects_identity_and_reuse_revision_reject(self):
        _, _, releases = orchestration.source_selection(self.root)
        original_path, original = self.inventory()
        for mutation in ("object", "plan", "repository", "revision", "duplicate", "type"):
            document = copy.deepcopy(original)
            if mutation == "object":
                document["releases"][0]["objects"][0]["sha256"] = "e" * 64
            elif mutation == "plan":
                document["plan_sha256"] = "e" * 64
            elif mutation == "repository":
                document["releases"][0]["dataset_repo_id"] = "invented/wrong"
            elif mutation == "revision":
                entry = next(
                    r
                    for r in document["releases"]
                    if r["release_id"] == self.release_for["GSE191276"]
                )
                entry["hub_revision"] = "e" * 40
            elif mutation == "duplicate":
                document["releases"].append(document["releases"][0])
            else:
                document["record_type"] = "pipeline_publication"
            self.write(original_path, document)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                orchestration.arrival_states(self.root, releases, original_path)

    def test_missing_and_unavailable_arrivals_stay_held(self):
        _, _, releases = orchestration.source_selection(self.root)
        path, document = self.inventory()
        missing = document["releases"].pop()
        unavailable = document["releases"][0]
        unavailable["status"] = "unavailable"
        self.write(path, document)
        states = orchestration.arrival_states(self.root, releases, path)
        self.assertEqual(states[missing["release_id"]]["status"], "held")
        self.assertEqual(states[unavailable["release_id"]]["status"], "held")

    def test_frozen_inventory_requires_independent_hash_and_reuses_original_identity(self):
        frozen = orchestration.freeze(self.root)
        path = self.root / "frozen.json"
        self.write(path, frozen)
        with self.assertRaisesRegex(ValueError, "independent frozen inventory hash"):
            orchestration.run(self.root, self.output, frozen_inventory=path)
        result = orchestration.run(
            self.root,
            self.output.with_name("reused"),
            frozen_inventory=path,
            frozen_inventory_sha256=orchestration.cohort_native_qc.digest(path),
        )
        self.assertEqual(result["freeze_id"], frozen["freeze_id"])
        with self.assertRaisesRegex(ValueError, "private input changed"):
            orchestration.run(
                self.root,
                self.output.with_name("bad-hash"),
                frozen_inventory=path,
                frozen_inventory_sha256="e" * 64,
            )

    def test_private_consumers_do_not_run_without_required_arrivals(self):
        path = self.root / "private.json"
        self.write(path, {"schema_version": 1})
        with patch.object(orchestration, "private_adapters") as adapters:
            result = orchestration.run(
                self.root,
                self.output,
                mode="execute-private",
                private_inventory=path,
                private_inventory_sha256=orchestration.cohort_native_qc.digest(path),
            )
        adapters.assert_not_called()
        self.assertEqual(result["status"], "held")

    def test_verified_required_arrivals_allow_only_fixed_private_consumers(self):
        inventory, document = self.inventory()
        for entry in document["releases"]:
            if entry["release_id"] in {
                self.release_for["GSE218186"],
                self.release_for["GSE191276"],
            }:
                entry["status"] = "unavailable"
        self.write(inventory, document)
        private = self.root / "private.json"
        self.write(private, {"schema_version": 1, "invented": True})
        selected = {accession: {"status": "passed"} for accession in ("GSE97362", "GSE116300")}
        with patch.object(
            orchestration, "private_adapters", return_value=(selected, {"status": "passed"})
        ) as adapters:
            result = orchestration.run(
                self.root,
                self.output,
                inventory=inventory,
                mode="execute-private",
                private_inventory=private,
                private_inventory_sha256=orchestration.cohort_native_qc.digest(private),
            )
        adapters.assert_called_once()
        self.assertTrue(adapters.call_args.args[2].is_relative_to(self.root / "data/silver"))
        self.assertEqual(result["benchmark"]["status"], "passed")
        self.assertTrue(all(row["status"] == "held" for row in result["studies"].values()))
        self.assertFalse(result["publication_enabled"])
        self.assertFalse(result["scientific_promotion"])

    def test_missing_private_inventory_and_unselected_adapters_remain_held(self):
        with patch.object(orchestration, "private_adapters") as adapters:
            result = orchestration.run(self.root, self.output, mode="execute-private")
        adapters.assert_not_called()
        self.assertIn("retained_private_inventory_missing", result["benchmark"]["reason_codes"])
        qc, benchmark = orchestration.private_adapters(
            self.root, {}, self.root / "data/silver/unused"
        )
        self.assertTrue(all(row["status"] == "held" for row in qc.values()))
        self.assertEqual(benchmark["status"], "held")

    def test_failed_partial_inventory_preserves_verified_required_arrivals(self):
        inventory, document = self.inventory()
        document["status"] = "failed"
        for entry in document["releases"]:
            if entry["release_id"] == self.release_for["GSE218186"]:
                entry.clear()
                entry.update(
                    release_id=self.release_for["GSE218186"],
                    status="failed",
                    failure_type="InventedOptionalSourceFailure",
                )
        self.write(inventory, document)
        private = self.root / "private.json"
        self.write(private, {"schema_version": 1, "invented": True})
        selected = {accession: {"status": "passed"} for accession in ("GSE97362", "GSE116300")}
        with patch.object(
            orchestration, "private_adapters", return_value=(selected, {"status": "passed"})
        ) as adapters:
            result = orchestration.run(
                self.root,
                self.output,
                inventory=inventory,
                mode="execute-private",
                private_inventory=private,
                private_inventory_sha256=orchestration.cohort_native_qc.digest(private),
            )
        adapters.assert_called_once()
        frozen = orchestration.read(self.output / "frozen-inventory.json")
        self.assertEqual(frozen["arrivals"][self.release_for["GSE218186"]]["status"], "held")
        for accession in ("GSE97362", "GSE116300"):
            self.assertEqual(
                frozen["arrivals"][self.release_for[accession]]["status"], "remote_verified"
            )
        self.assertEqual(result["benchmark"]["status"], "passed")
        self.assertFalse(result["publication_enabled"])

    def test_private_path_hash_and_traversal_are_checked(self):
        path = self.root / "private.json"
        self.write(path, {"invented": True})
        pin = orchestration.cohort_native_qc.digest(path)
        self.assertEqual(
            orchestration.private_input(self.root, {"path": "private.json", "sha256": pin}), path
        )
        for name, digest in (("../private.json", pin), (str(path), "e" * 64)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                orchestration.private_input(self.root, {"path": name, "sha256": digest})

    def test_private_projection_keeps_cohort_outcomes_separate_and_omits_text(self):
        document_path = self.root / "private.json"
        self.write(document_path, {"invented": True})
        pin = {
            "path": str(document_path),
            "sha256": orchestration.cohort_native_qc.digest(document_path),
        }
        document = {
            "qc": {"manifest": pin, "archives": str(self.root), "rscript": "Rscript"},
            "benchmark": pin,
        }
        work = self.root / "data/silver/private-attempt"
        self.write(work / "qc/receipt.local.json", {"private_detail": "must remain private"})
        native = {
            "cohorts": [
                {
                    "series": "GSE97362",
                    "status": "qc_execution_completed_pending_adjudication",
                    "reason": "private detail",
                },
                {"series": "GSE116300", "status": "failed", "reason": "private detail"},
            ]
        }
        replay_result = {"status": "held", "private_detail": "must remain private"}

        def retained_replay(*args, **kwargs):
            self.write(args[2] / "replay.local.json", replay_result)
            return replay_result

        with (
            patch.object(preprocessing, "prepare", return_value={"prepare_sha256": "f" * 64}),
            patch.object(preprocessing, "run", return_value=native) as qc_run,
            patch.object(
                replay,
                "run",
                side_effect=retained_replay,
            ),
        ):
            qc, benchmark = orchestration.private_adapters(self.root, document, work)
        self.assertEqual(qc["GSE97362"]["status"], "passed")
        self.assertEqual(qc["GSE116300"]["status"], "failed")
        self.assertEqual(qc_run.call_args.kwargs["expected_prepare_sha256"], "f" * 64)
        self.assertEqual(benchmark["status"], "held")
        self.assertEqual(
            benchmark["receipt_sha256"],
            orchestration.cohort_native_qc.digest(work / "benchmark/replay.local.json"),
        )
        self.assertNotEqual(
            benchmark["receipt_sha256"],
            orchestration.pipeline.digest(orchestration.pipeline.canonical(replay_result)),
        )
        self.assertNotIn("private detail", json.dumps([qc, benchmark]))
        self.assertNotIn("must remain private", json.dumps([qc, benchmark]))
        with (
            patch.object(preprocessing, "prepare", side_effect=ValueError("private error")),
            patch.object(replay, "run", side_effect=ValueError("private error")),
        ):
            qc, benchmark = orchestration.private_adapters(self.root, document, work)
        self.assertTrue(all(row["status"] == "failed" for row in qc.values()))
        self.assertEqual(benchmark["status"], "failed")
        self.assertNotIn("private error", json.dumps([qc, benchmark]))

    def test_private_replay_return_must_match_retained_receipt_bytes(self):
        source = self.root / "private-replay.json"
        self.write(source, {"invented": True})
        document = {
            "benchmark": {
                "path": str(source),
                "sha256": orchestration.cohort_native_qc.digest(source),
            }
        }
        work = self.root / "data/silver/private-attempt"
        self.write(work / "benchmark/replay.local.json", {"status": "failed"})
        with patch.object(replay, "run", return_value={"status": "passed"}):
            _, benchmark = orchestration.private_adapters(self.root, document, work)
        self.assertEqual(benchmark["status"], "failed")
        self.assertIn("private_replay_failed_see_private_receipt", benchmark["reason_codes"])

    def test_read_only_inspector_uses_existing_publisher_without_payload_acquisition(self):
        with patch.object(
            orchestration.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)
        ) as invoke:
            self.assertEqual(
                orchestration.inspect_hub(self.root, self.root / "receipt.json", self.hub_revision),
                0,
            )
        command = invoke.call_args.args[0]
        self.assertIn("inventory-inputs", command)
        self.assertNotIn("--upload", command)
        self.assertNotIn("--fetch-sources", command)
        self.assertIn(self.hub_revision, command)
        self.assertNotIn(self.release_for["GSE126575"], command)

    def test_cli_default_and_private_errors_are_sanitized(self):
        output, errors = io.StringIO(), io.StringIO()
        argv = ["studies_orchestrator.py", "run", "--out", str(self.output)]
        result = {"status": "dry_run_complete", "freeze_id": "f" * 64}
        with (
            patch.object(sys, "argv", argv),
            patch.object(orchestration, "ROOT", self.root),
            patch.object(orchestration, "run", return_value=result) as run,
            redirect_stdout(output),
        ):
            self.assertEqual(orchestration.main(), 0)
        self.assertEqual(run.call_args.kwargs["mode"], "dry-run")
        self.assertFalse(json.loads(output.getvalue())["publication_enabled"])
        with (
            patch.object(sys, "argv", argv),
            patch.object(orchestration, "run", side_effect=ValueError("sensitive private path")),
            redirect_stderr(errors),
        ):
            self.assertEqual(orchestration.main(), 1)
        self.assertNotIn("sensitive private path", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
