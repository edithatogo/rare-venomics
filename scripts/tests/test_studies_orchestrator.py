"""Invented registry fixtures verify orchestration; no empirical fits are performed."""

import copy
import hashlib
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

from huggingface_hub.hf_api import RepoFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bronze_registration
import cohort_input_inventory as cohort_inputs
import cohort_qc_orchestration as preprocessing
import kabuki_benchmark_replay as replay
import kabuki_replay_outputs as replay_outputs
import rare_disease_batch as batch
import rare_disease_graph as evidence
import studies_orchestrator as orchestration


class ImmutableFixtureHub:
    """Invented LFS metadata and bounded control bytes; no external data or writes."""

    def __init__(self, root, revision, files, sources):
        self.root = root
        self.revision = revision
        self.files = dict(files)
        self.sources = sources
        self.downloads = []

    def get_paths_info(self, repo_id, paths, *, revision, repo_type):
        assert repo_id == orchestration.pipeline.HUB_REPOSITORY and repo_type == "dataset"
        assert revision == self.revision
        return [
            RepoFile(
                path=path,
                size=len(self.files[path]),
                oid=cohort_inputs.pub.bytes_payload(path, self.files[path]).git_blob_sha1,
                lfs={
                    "oid": hashlib.sha256(self.files[path]).hexdigest(),
                    "size": len(self.files[path]),
                    "pointerSize": 132,
                },
            )
            for path in paths
            if path in self.files
        ]

    def download(self, repo_id, path, revision):
        assert repo_id == orchestration.pipeline.HUB_REPOSITORY and revision == self.revision
        assert path not in self.sources, "Inventory must not acquire cohort payloads"
        self.downloads.append(path)
        target = self.root / "hub-control-cache" / hashlib.sha256(path.encode()).hexdigest()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.files[path])
        return target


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

    def mixed_release_fixture(self):
        """Match the registered originals topology with tiny invented archive bytes."""
        self.enterContext(patch.object(cohort_inputs.transport, "assert_checkout"))
        self.mixed_release = "fixture-geo-originals"
        groups = [
            (self.mixed_release, self.accessions[:3]),
            *[(self.release_for[a], [a]) for a in [*self.accessions[3:], "GSE126575"]],
        ]
        releases, files, sources = [], {}, set()
        for key, accessions in groups:
            manifest_path = f"research/releases/{key}/manifest.json"
            objects = []
            for accession in accessions:
                self.release_for[accession] = key
                path = f"bronze/{accession}/raw.tar"
                files[path] = (
                    f"Invented archive bytes for {accession}; no empirical input.\n".encode()
                )
                sources.add(path)
                objects.append(
                    {
                        "kind": "source_archive",
                        "accession": accession,
                        "source_url": (
                            f"https://ftp.ncbi.nlm.nih.gov/geo/series/{accession[:-3]}nnn/"
                            f"{accession}/suppl/{accession}_RAW.tar"
                        ),
                        "cache_path": f"{accession}_RAW.tar",
                        "path_in_repo": path,
                        "size_bytes": len(files[path]),
                        "sha256": hashlib.sha256(files[path]).hexdigest(),
                        "redistribution_basis": "Invented engineering fixture only",
                    }
                )
            if key == self.mixed_release:
                notice = f"research/releases/{key}/NOTICE.md"
                path = f"releases/{key}/NOTICE.md"
                files[path] = b"Invented shared notice; no scientific admission.\n"
                (self.root / notice).parent.mkdir(parents=True, exist_ok=True)
                (self.root / notice).write_bytes(files[path])
                objects.append(
                    {
                        "kind": "metadata",
                        "source_path": notice,
                        "path_in_repo": path,
                        "size_bytes": len(files[path]),
                        "sha256": hashlib.sha256(files[path]).hexdigest(),
                        "redistribution_basis": "Invented engineering fixture only",
                    }
                )
            manifest = {
                "schema_version": 1,
                "repo_id": orchestration.pipeline.HUB_REPOSITORY,
                "release_id": key,
                "objects": objects,
            }
            self.write(self.root / manifest_path, manifest)
            payloads = [
                cohort_inputs.pub.bytes_payload(row["path_in_repo"], files[row["path_in_repo"]])
                for row in objects
            ]
            for payload in cohort_inputs.pub.release_payloads(
                manifest,
                (self.root / manifest_path).read_bytes(),
                payloads,
                self.source_revision,
            ):
                files[payload.path_in_repo] = payload.content
            releases.append(
                {
                    "id": key,
                    "manifest": manifest_path,
                    "manifest_sha256": orchestration.cohort_native_qc.digest(
                        self.root / manifest_path
                    ),
                    "owner_milestone": "T09.hf_publication",
                    "consumer_stages": [],
                    "mode": "publish",
                }
            )
        self.plan["input_releases"] = releases
        self.write(self.root / orchestration.PLAN, self.plan)
        datasets = [
            {"accession": a, "originals": {"release_id": self.release_for[a]}}
            for a in self.accessions
        ]
        self.write(self.root / orchestration.DISPOSITIONS, {"datasets": datasets})
        self.write(self.root / orchestration.RIGHTS, {"datasets": datasets})
        return files, sources

    def observed_inventory(self, hub, name):
        """Exercise whole and scoped inspectors on the same immutable fake Hub."""
        output = self.root / f"{name}.json"
        _, original = self.inventory()
        plan = cohort_inputs.transport.read_plan(self.root, orchestration.PLAN)
        _, _, selected = orchestration.source_selection(self.root)
        original["releases"] = []
        original["status"] = "complete"
        with patch.object(cohort_inputs.pub, "public_download", side_effect=hub.download):
            for release in plan.releases:
                if release.id not in selected:
                    continue
                try:
                    row = cohort_inputs.transport.inspect_input(
                        hub, plan, release, self.hub_revision, self.source_revision
                    )
                except cohort_inputs.transport.InputUnavailable as error:
                    row = {
                        "release_id": release.id,
                        "status": "unavailable",
                        "failure_type": type(error).__name__,
                    }
                except cohort_inputs.pub.ReleaseError as error:
                    original["status"] = "failed"
                    row = {
                        "release_id": release.id,
                        "status": "failed",
                        "failure_type": type(error).__name__,
                    }
                original["releases"].append(row)

            def whole_release_cli(command, **kwargs):
                self.write(Path(command[command.index("--receipt") + 1]), original)
                return subprocess.CompletedProcess(command, int(original["status"] == "failed"))

            with (
                patch.object(orchestration.subprocess, "run", side_effect=whole_release_cli) as cli,
                patch.object(cohort_inputs, "HfApi", return_value=hub),
            ):
                result = orchestration.inspect_hub(self.root, output, self.hub_revision)
            self.inspector_command = cli.call_args.args[0]
        return output, original, result

    def private_run(self, inventory, name):
        private = self.root / "invented-private.json"
        self.write(private, {"schema_version": 1, "invented": True})
        return orchestration.run(
            self.root,
            self.root / name,
            inventory=inventory,
            mode="execute-private",
            private_inventory=private,
            private_inventory_sha256=orchestration.cohort_native_qc.digest(private),
        )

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

    def test_public_graph_rejects_duplicate_canonical_stage(self):
        self.write(
            self.root / evidence.sources.PLAN,
            {"schema_version": 1, "source_revision": self.source_revision, "studies": []},
        )
        (self.root / "research/experiment-publication-plan.md").write_text(
            "Invented plan for the public graph test.\n", encoding="utf-8"
        )
        self.stages.append(self.stage("E6", ["E3"], ["T01.admission"]))
        self.write(self.root / orchestration.PLAN, self.plan)
        stages = evidence.study_definitions(self.root)["stages"]
        self.assertEqual([stage["id"] for stage in stages], list(evidence.CANONICAL_STAGES))

        self.stages.append(copy.deepcopy(self.stages[1]))
        self.write(self.root / orchestration.PLAN, self.plan)
        with self.assertRaisesRegex(ValueError, "duplicate canonical stage"):
            evidence.study_definitions(self.root)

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
        self.assertIsNone(frozen["cohort_inventory"])
        self.assertTrue(
            all(
                row["status"] == "cohort_verified" and row["basis"] == "complete_verified_release"
                for row in frozen["cohort_arrivals"].values()
            )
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
            frozen["cohort_arrivals"][accession] = {"status": "held"}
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

    def test_mixed_release_optional_faults_preserve_required_private_dispatch(self):
        files, sources = self.mixed_release_fixture()
        selected = {a: {"status": "passed"} for a in ("GSE97362", "GSE116300")}
        optional_path = "bronze/GSE218186/raw.tar"
        for fault in ("missing", "wrong_hash"):
            with self.subTest(fault=fault):
                hub = ImmutableFixtureHub(self.root, self.hub_revision, files, sources)
                if fault == "missing":
                    del hub.files[optional_path]
                else:
                    hub.files[optional_path] = b"!" + hub.files[optional_path][1:]
                inventory, original, code = self.observed_inventory(hub, f"optional-{fault}")
                self.assertEqual(code, 1)
                document = orchestration.read(inventory)
                raw = inventory.with_name(inventory.name + ".whole-release.json")
                self.assertEqual(orchestration.read(raw), original)
                self.assertEqual(document["releases"], original["releases"])
                self.assertEqual(document["status"], original["status"])
                self.assertEqual(
                    document["whole_release_receipt_sha256"],
                    orchestration.cohort_native_qc.digest(raw),
                )
                whole = next(
                    r for r in original["releases"] if r["release_id"] == self.mixed_release
                )
                self.assertEqual(whole["status"], "unavailable" if fault == "missing" else "failed")
                with patch.object(
                    orchestration, "private_adapters", return_value=(selected, {"status": "passed"})
                ) as private:
                    result = self.private_run(inventory, f"dispatch-{fault}")
                private.assert_called_once()
                frozen = orchestration.read(self.root / f"dispatch-{fault}/frozen-inventory.json")
                self.assertEqual(frozen["arrivals"][self.mixed_release]["status"], "held")
                for accession in selected:
                    self.assertEqual(
                        frozen["cohort_arrivals"][accession]["status"], "cohort_verified"
                    )
                self.assertEqual(frozen["cohort_arrivals"]["GSE218186"]["status"], "held")
                self.assertEqual(result["benchmark"]["status"], "passed")
                self.assertFalse(
                    any(
                        reason.startswith("required_arrival:")
                        for reason in result["studies"]["T02"]["reason_codes"]
                    )
                )
                self.assertFalse(result["publication_enabled"])
                self.assertTrue(all(row["status"] == "held" for row in result["studies"].values()))
                inputs = orchestration.read(self.root / f"dispatch-{fault}/T02.inputs.json")
                for row in inputs["cohorts"]:
                    self.assertEqual(row["arrival"], frozen["cohort_arrivals"][row["accession"]])
                self.assertFalse(set(hub.downloads) & sources)

    def test_required_and_shared_faults_hold_only_affected_cohort_arrivals(self):
        files, sources = self.mixed_release_fixture()
        failures = {
            "required_missing": "bronze/GSE97362/raw.tar",
            "required_hash": "bronze/GSE97362/raw.tar",
            "notice_hash": f"releases/{self.mixed_release}/NOTICE.md",
            "manifest_hash": f"releases/{self.mixed_release}/manifest.json",
            "provenance": f"releases/{self.mixed_release}/provenance.json",
        }
        for fault, path in failures.items():
            with self.subTest(fault=fault):
                hub = ImmutableFixtureHub(self.root, self.hub_revision, files, sources)
                if fault == "required_missing":
                    del hub.files[path]
                elif fault == "provenance":
                    content = json.loads(hub.files[path])
                    content["manifest_sha256"] = "e" * 64
                    hub.files[path] = json.dumps(content).encode()
                else:
                    hub.files[path] = b"!" + hub.files[path][1:]
                inventory, _, code = self.observed_inventory(hub, fault)
                self.assertEqual(code, 1)
                with patch.object(orchestration, "private_adapters") as private:
                    result = self.private_run(inventory, f"hold-{fault}")
                private.assert_not_called()
                self.assertIn(
                    "immutable_selected40_arrival_unverified", result["benchmark"]["reason_codes"]
                )
                frozen = orchestration.read(self.root / f"hold-{fault}/frozen-inventory.json")
                self.assertEqual(frozen["cohort_arrivals"]["GSE97362"]["status"], "held")
                self.assertEqual(frozen["cohort_arrivals"]["GSE74432"]["status"], "cohort_verified")
                if fault.startswith("required_"):
                    self.assertEqual(
                        frozen["cohort_arrivals"]["GSE116300"]["status"], "cohort_verified"
                    )
                else:
                    for accession in self.accessions[:3]:
                        self.assertEqual(
                            frozen["cohort_arrivals"][accession]["reason"],
                            "shared_input_control_failed",
                        )
                self.assertIn(
                    f"required_arrival:{self.mixed_release}:GSE97362:unverified",
                    result["studies"]["T02"]["reason_codes"],
                )
                self.assertFalse(
                    any(
                        reason.startswith("required_arrival:")
                        for reason in result["studies"]["T03"]["reason_codes"]
                    )
                )

    def test_scoped_receipt_bindings_and_forged_held_success_reject(self):
        files, sources = self.mixed_release_fixture()
        hub = ImmutableFixtureHub(self.root, self.hub_revision, files, sources)
        del hub.files["bronze/GSE218186/raw.tar"]
        inventory, _, _ = self.observed_inventory(hub, "scoped-bindings")
        original = orchestration.read(inventory)
        for mutation in (
            "source",
            "header_and_sources",
            "revision",
            "manifest",
            "payload",
            "shared",
            "observation",
            "duplicate",
            "missing",
            "held_status",
        ):
            document = copy.deepcopy(original)
            rows = document["cohort_inputs"]
            row = next(r for r in rows if r["accession"] == "GSE97362")
            if mutation == "source":
                row["source_revision"] = "e" * 40
            elif mutation == "header_and_sources":
                document["source_revision"] = "e" * 40
                for item in rows:
                    item["source_revision"] = "e" * 40
            elif mutation == "revision":
                row["hub_revision"] = "e" * 40
            elif mutation == "manifest":
                row["source_manifest"]["sha256"] = "e" * 64
            elif mutation == "payload":
                row["objects"][0]["path_in_repo"] = "bronze/GSE218186/raw.tar"
            elif mutation == "shared":
                row["shared_objects"].pop()
            elif mutation == "observation":
                row["remote_objects"][0]["observed_hash"] = "e" * 64
            elif mutation == "duplicate":
                rows.append(copy.deepcopy(row))
            elif mutation == "missing":
                rows.remove(row)
            else:
                next(r for r in rows if r["accession"] == "GSE218186")["status"] = "cohort_verified"
            self.write(inventory, document)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                orchestration.freeze(self.root, inventory)
        self.write(inventory, original)
        frozen = orchestration.freeze(self.root, inventory)
        frozen["cohort_arrivals"]["GSE218186"]["status"] = "cohort_verified"
        self.rehash(frozen)
        with self.assertRaises(ValueError):
            orchestration.verify_freeze(self.root, frozen)

    def test_narrow_receipt_cannot_remove_optional_objects_from_original_provenance(self):
        files, sources = self.mixed_release_fixture()
        hub = ImmutableFixtureHub(self.root, self.hub_revision, files, sources)
        del hub.files["bronze/GSE218186/raw.tar"]
        inventory, _, _ = self.observed_inventory(hub, "full-provenance")
        document = orchestration.read(inventory)
        for row in document["cohort_inputs"]:
            if row["release_id"] != self.mixed_release or row["status"] != "cohort_verified":
                continue
            provenance = row["provenance"]
            content = json.loads(provenance["content"])
            content["objects"] = [
                obj
                for obj in content["objects"]
                if obj["path_in_repo"] != "bronze/GSE218186/raw.tar"
            ]
            provenance["content"] = json.dumps(content)
            provenance["sha256"] = hashlib.sha256(provenance["content"].encode()).hexdigest()
            provenance["size_bytes"] = len(provenance["content"].encode())
            observed = row["shared_remote_objects"][-1]
            observed.update(
                size_bytes=provenance["size_bytes"],
                local_sha256=provenance["sha256"],
                observed_hash=provenance["sha256"],
            )
        self.write(inventory, document)
        with self.assertRaisesRegex(ValueError, "full registered release"):
            orchestration.freeze(self.root, inventory)

    def test_failed_legacy_mixed_release_cannot_infer_a_successful_subset(self):
        files, sources = self.mixed_release_fixture()
        hub = ImmutableFixtureHub(self.root, self.hub_revision, files, sources)
        hub.files["bronze/GSE218186/raw.tar"] = b"wrong optional bytes"
        inventory, original, _ = self.observed_inventory(hub, "legacy-mixed")
        self.write(inventory, original)
        with patch.object(orchestration, "private_adapters") as private:
            result = self.private_run(inventory, "legacy-mixed-held")
        private.assert_not_called()
        self.assertEqual(result["benchmark"]["status"], "held")
        frozen = orchestration.read(self.root / "legacy-mixed-held/frozen-inventory.json")
        self.assertIsNone(frozen["cohort_inventory"])
        self.assertTrue(
            all(frozen["cohort_arrivals"][a]["status"] == "held" for a in self.accessions[:3])
        )

    def test_legacy_verified_receipts_retain_accepted_source_identity(self):
        inventory, document = self.inventory()
        document["source_revision"] = "e" * 40
        for row in document["releases"]:
            row["source_revision"] = "e" * 40
        self.write(inventory, document)
        frozen = orchestration.freeze(self.root, inventory)
        orchestration.verify_freeze(self.root, frozen)
        self.assertIsNone(frozen["cohort_inventory"])
        self.assertTrue(
            all(row["status"] == "cohort_verified" for row in frozen["cohort_arrivals"].values())
        )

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
        frozen_path = work / "frozen-inventory.local.json"
        self.write(frozen_path, {"invented_frozen_context": True})

        def received_outputs(root, folder, inventory, **kwargs):
            self.assertEqual(root, self.root)
            self.assertEqual(inventory, document_path)
            self.assertEqual(kwargs["frozen_inventory"], frozen_path)
            self.assertEqual(
                kwargs["frozen_inventory_sha256"],
                orchestration.cohort_native_qc.digest(frozen_path),
            )
            self.write(folder / "output-manifest.json", {"private_detail": "must remain private"})
            return {"benchmark_result_eligible": False}

        def private_index(runs, target, *, private_root):
            self.assertEqual(private_root, self.root)
            self.assertEqual(runs, [work / "benchmark"])
            self.assertTrue(target.is_relative_to(self.root / "data/silver"))
            self.write(target, {"invented_private_index": True})
            return {}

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
            patch.object(replay_outputs, "seal", side_effect=received_outputs) as receiver,
            patch.object(batch, "build_index", side_effect=private_index) as indexer,
        ):
            qc, benchmark = orchestration.private_adapters(self.root, document, work)
        self.assertEqual(qc["GSE97362"]["status"], "passed")
        self.assertEqual(qc["GSE116300"]["status"], "failed")
        self.assertEqual(qc_run.call_args.kwargs["expected_prepare_sha256"], "f" * 64)
        self.assertEqual(benchmark["status"], "held")
        receiver.assert_called_once()
        indexer.assert_called_once()
        self.assertEqual(benchmark["output_readback"], "verified")
        self.assertFalse(benchmark["batch_inference_eligible"])
        self.assertEqual(
            benchmark["output_manifest_sha256"],
            orchestration.cohort_native_qc.digest(work / "benchmark/output-manifest.json"),
        )
        self.assertNotIn(str(work), json.dumps(benchmark))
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

    def test_passed_replay_without_complete_private_receiving_is_not_published_as_passed(self):
        source = self.root / "private-replay.json"
        self.write(source, {"invented": True})
        document = {
            "benchmark": {
                "path": str(source),
                "sha256": orchestration.cohort_native_qc.digest(source),
            }
        }
        work = self.root / "data/silver/private-attempt"
        self.write(work / "frozen-inventory.local.json", {"invented": True})
        self.write(work / "benchmark/replay.local.json", {"status": "passed"})

        def retained_failure(root, folder, inventory, **kwargs):
            self.write(folder / "output-manifest.json", {"status": "failed"})
            return {"benchmark_result_eligible": False}

        def private_index(runs, target, *, private_root):
            self.assertEqual(runs, [work / "benchmark"])
            self.assertEqual(private_root, self.root)
            self.assertTrue(target.is_relative_to(self.root / "data/silver"))
            self.write(target, {"retained_failed_attempt": True})
            return {}

        for received in (False, ValueError("private result details")):
            with self.subTest(received=type(received).__name__):
                outcome = (
                    {"side_effect": received}
                    if isinstance(received, Exception)
                    else {"side_effect": retained_failure}
                )
                with (
                    patch.object(replay, "run", return_value={"status": "passed"}),
                    patch.object(replay_outputs, "seal", **outcome),
                    patch.object(batch, "build_index", side_effect=private_index) as indexer,
                ):
                    _, benchmark = orchestration.private_adapters(self.root, document, work)
                self.assertEqual(benchmark["status"], "failed")
                self.assertNotIn("private result details", json.dumps(benchmark))
                if isinstance(received, Exception):
                    indexer.assert_not_called()
                    self.assertNotIn("output_manifest_sha256", benchmark)
                else:
                    indexer.assert_called_once()
                    self.assertEqual(benchmark["output_readback"], "verified")
                    self.assertIn(
                        "complete_private_replay_receiving_failed", benchmark["reason_codes"]
                    )
                    self.assertEqual(
                        benchmark["output_manifest_sha256"],
                        orchestration.cohort_native_qc.digest(
                            work / "benchmark/output-manifest.json"
                        ),
                    )
                    self.assertNotIn(str(work), json.dumps(benchmark))
        self.assertEqual(
            orchestration.read(work / "benchmark/replay.local.json"), {"status": "passed"}
        )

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
        files, sources = self.mixed_release_fixture()
        hub = ImmutableFixtureHub(self.root, self.hub_revision, files, sources)
        inventory, original, code = self.observed_inventory(hub, "complete-inventory")
        self.assertEqual(code, 0)
        command = self.inspector_command
        self.assertIn("inventory-inputs", command)
        self.assertNotIn("--upload", command)
        self.assertNotIn("--fetch-sources", command)
        self.assertIn(self.hub_revision, command)
        self.assertNotIn(self.release_for["GSE126575"], command)
        final = orchestration.read(inventory)
        self.assertEqual(final["releases"], original["releases"])
        self.assertEqual({r["hub_revision"] for r in final["cohort_inputs"]}, {self.hub_revision})
        self.assertEqual(
            {r["source_revision"] for r in final["cohort_inputs"]}, {self.source_revision}
        )
        self.assertTrue(all(r["status"] == "cohort_verified" for r in final["cohort_inputs"]))
        self.assertFalse(set(hub.downloads) & sources)
        with self.assertRaisesRegex(ValueError, "already exists"):
            orchestration.inspect_hub(self.root, inventory, self.hub_revision)

    def test_wrong_whole_receipt_binding_rejects_before_scoped_inspection(self):
        _, original = self.inventory()
        for field in ("record_type", "source_revision", "plan_sha256"):
            document = copy.deepcopy(original)
            document[field] = "incorrect"

            def wrong_receipt(command, document=document, **kwargs):
                self.write(Path(command[command.index("--receipt") + 1]), document)
                return subprocess.CompletedProcess(command, 1)

            with (
                self.subTest(field=field),
                patch.object(orchestration.subprocess, "run", side_effect=wrong_receipt),
                patch.object(cohort_inputs, "inspect_cohorts") as scoped,
                self.assertRaisesRegex(ValueError, "whole-release inventory binding differs"),
            ):
                orchestration.inspect_hub(self.root, self.root / f"wrong-{field}.json", None)
            scoped.assert_not_called()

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


class CatalogueVisitTests(unittest.TestCase):
    """The public planning route keeps all six held stages and both source checks."""

    @classmethod
    def setUpClass(cls):
        cls.root = evidence.ROOT
        cls.path = bronze_registration.workflow_catalogue(cls.root)
        cls.sha = evidence.ep.digest(cls.path.read_bytes())
        cls.graph = evidence.build_graph(
            json.loads(cls.path.read_bytes()), inventory_sha256=cls.sha
        )
        cls.definitions = evidence.study_definitions()

    def test_catalogue_matches_all_six_independent_calls_and_rechecks_on_every_visit(self):
        expected = {
            stage["id"]: evidence.prepare_study(self.graph, stage)
            for stage in self.definitions["stages"]
        }
        self.assertEqual(tuple(expected), evidence.CANONICAL_STAGES)
        for _ in range(2):
            with patch.object(evidence, "validate_graph", wraps=evidence.validate_graph) as check:
                report = orchestration.catalogue_evidence(self.root, self.path, self.sha, [], {})
            self.assertEqual(check.call_count, 2)
            self.assertEqual(report["evidence_graph"], self.graph)
            self.assertEqual(report["evidence_definitions"], self.definitions)
            self.assertEqual(
                evidence.ep.canonical(report["evidence_designs"]), evidence.ep.canonical(expected)
            )
            for design in report["evidence_designs"].values():
                self.assertEqual(design["status"], "held")
                self.assertIs(design["scientific_admission"], False)
                self.assertEqual(design["eligible_samples"], [])

    def test_changed_plan_missing_stage_and_untrusted_graph_fail_before_any_design(self):
        changed = copy.deepcopy(self.definitions)
        changed["stages"].pop()
        wrong_type = {**self.definitions, "schema_version": True}
        altered = {**self.graph, "scientific_admission": True}
        for graph, definitions in (
            (self.graph, changed),
            (self.graph, wrong_type),
            (altered, self.definitions),
        ):
            with patch.object(evidence, "project_rows") as project:
                with self.assertRaises(ValueError):
                    evidence.prepare_studies(graph, definitions)
                project.assert_not_called()

    def test_rehashed_graph_and_bindings_require_exact_json_scalar_types(self):
        for field, key, value, reason in (
            ("typed_graph", "schema_version", True, "typed graph source projection"),
            ("typed_graph", "schema_version", 1.0, "typed graph source projection"),
            ("catalogue_bindings", "scientific_admission", 0, "catalogue bindings differ"),
        ):
            with self.subTest(field=field, kind=type(value)):
                changed = copy.deepcopy(self.graph)
                changed[field][key] = value
                self.assertEqual(changed, self.graph)  # Ordinary equality overlooks the edit.
                del changed["graph_revision"]
                changed["graph_revision"] = evidence.ep.digest(evidence.ep.canonical(changed))
                with self.assertRaisesRegex(ValueError, reason):
                    evidence.validate_graph(changed)

    def test_shared_projection_rejects_equal_valued_type_change_before_return(self):
        original = evidence.project_rows

        def drift(checked, spec, stage_id):
            rows = original(checked, spec, stage_id)
            checked.document["schema_version"] = True
            return rows

        with patch.object(evidence, "project_rows", side_effect=drift):
            with self.assertRaisesRegex(ValueError, "graph changed"):
                evidence.prepare_studies(self.graph, self.definitions)

    def test_changed_source_or_projection_during_preparation_rejects_the_whole_family(self):
        changed = copy.deepcopy(self.definitions)
        changed["stages"][-1]["hold_reason"] = "changed"
        with patch.object(evidence, "study_definitions", side_effect=[self.definitions, changed]):
            with self.assertRaisesRegex(ValueError, "definitions changed"):
                evidence.prepare_studies(self.graph, self.definitions)

        original = evidence.project_rows

        def drift(checked, spec, stage_id):
            rows = original(checked, spec, stage_id)
            checked.outgoing["unexpected"] = []
            return rows

        with patch.object(evidence, "project_rows", side_effect=drift):
            with self.assertRaisesRegex(ValueError, "graph changed"):
                evidence.prepare_studies(self.graph, self.definitions)


class HostedExecutionBoundary(unittest.TestCase):
    """Public planning must decide the private hold before touching its locators."""

    @staticmethod
    def plan():
        return {
            "freeze_id": "f" * 64,
            "catalogue": None,
            "cohorts": [{"accession": "GSE97362"}, {"accession": "GSE116300"}],
        }

    def run_public_plan(self, mode, private_inventory=None):
        records = {}
        with (
            patch.object(Path, "mkdir"),
            patch.object(orchestration, "freeze", return_value=self.plan()) as freeze,
            patch.object(orchestration, "verify_freeze"),
            patch.object(
                orchestration, "write", side_effect=lambda p, v: records.update({p.name: v})
            ),
            patch.object(
                orchestration, "study_inputs", side_effect=lambda f, t, q, b: {"track": t}
            ),
            patch.object(
                orchestration, "disposition", return_value=orchestration.held("study_held")
            ),
            patch.object(orchestration, "private_input") as private_input,
            patch.object(orchestration, "private_adapters") as private_adapters,
            patch.object(orchestration.cohort_native_qc, "execution_route") as private_route,
        ):
            result = orchestration.run(
                Path("/invented-source"),
                Path("/invented-public-status"),
                mode=mode,
                private_inventory=private_inventory,
                private_inventory_sha256="invalid-and-must-not-be-consumed",
            )
        freeze.assert_called_once()
        private_input.assert_not_called()
        private_adapters.assert_not_called()
        private_route.assert_not_called()
        return result, records

    def test_actions_private_request_is_held_before_private_inputs_on_every_runner(self):
        for runner in ("github-hosted", "self-hosted", ""):
            for locator in (None, Path("/private/must-not-be-opened.json")):
                with (
                    self.subTest(runner=runner, locator=locator is None),
                    patch.dict(
                        os.environ,
                        {
                            "GITHUB_ACTIONS": "true",
                            "GITHUB_REF": "refs/heads/main",
                            "GITHUB_EVENT_NAME": "workflow_dispatch",
                            "RUNNER_ENVIRONMENT": runner,
                        },
                    ),
                ):
                    result, records = self.run_public_plan("execute-private", locator)
                self.assertEqual(result["mode"], "execute-private")
                self.assertEqual(result["status"], "held")
                self.assertEqual(
                    result["benchmark"],
                    orchestration.held("approved_hosted_private_route_unavailable"),
                )
                self.assertEqual(records["run.json"], result)
                self.assertEqual(records["benchmark.json"], result["benchmark"])
                self.assertEqual(set(records["preprocessing.json"]), {"GSE97362", "GSE116300"})
                self.assertTrue(
                    all(v == result["benchmark"] for v in records["preprocessing.json"].values())
                )
                self.assertFalse(result["publication_enabled"])
                self.assertFalse(result["scientific_promotion"])
                self.assertNotIn("/private/", json.dumps(records))
                self.assertNotIn("invalid-and-must-not-be-consumed", json.dumps(records))

    def test_hosted_dry_run_retains_existing_public_planning(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
            result, records = self.run_public_plan("dry-run")
        self.assertEqual(result["status"], "dry_run_complete")
        self.assertEqual(
            result["benchmark"], orchestration.held("dry_run_does_not_replay_benchmark")
        )
        self.assertTrue(all(v["status"] == "held" for v in records["preprocessing.json"].values()))

    def test_private_request_cli_returns_held_code_and_public_reason(self):
        result = {
            "status": "held",
            "freeze_id": "f" * 64,
            "benchmark": orchestration.held("approved_hosted_private_route_unavailable"),
        }
        output = io.StringIO()
        with (
            patch.object(
                sys,
                "argv",
                [
                    "studies_orchestrator.py",
                    "run",
                    "--mode",
                    "execute-private",
                    "--out",
                    "/invented-public-status",
                    "--private-inventory",
                    "/private/must-not-be-opened.json",
                ],
            ),
            patch.object(orchestration, "run", return_value=result),
            redirect_stdout(output),
        ):
            self.assertEqual(orchestration.main(), 2)
        summary = json.loads(output.getvalue())
        self.assertEqual(summary["status"], "held")
        self.assertEqual(
            summary["benchmark_reason_codes"], ["approved_hosted_private_route_unavailable"]
        )
        self.assertFalse(summary["publication_enabled"])
        self.assertNotIn("/private/", output.getvalue())

    def test_manual_workflow_has_no_private_device_queue_or_locator_input(self):
        path = (
            Path(__file__).resolve().parents[2] / ".github/workflows/rare-disease-orchestration.yml"
        )
        workflow = path.read_text(encoding="utf-8")
        runners = [line.strip() for line in workflow.splitlines() if "runs-on:" in line]
        self.assertEqual(runners, ["runs-on: ubuntu-24.04"])
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("options: [dry-run, execute-private]", workflow)
        self.assertIn('scripts/studies_orchestrator.py run --mode "$REQUESTED_MODE"', workflow)
        self.assertIn("REQUESTED_MODE: ${{ inputs.mode }}", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        for forbidden in (
            "self-hosted",
            "private_inventory",
            "inputs.target",
            "secrets.",
            "id-token:",
        ):
            self.assertNotIn(forbidden, workflow)
        for command in ("finalize", "verify", "index"):
            self.assertIn(f"scripts/rare_disease_batch.py {command}", workflow)
        self.assertEqual(workflow.count("if: always()"), 2)


if __name__ == "__main__":
    unittest.main()
