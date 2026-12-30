"""Bounded planning, actual synthetic receiving and retained-evidence regressions."""

from __future__ import annotations

import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import experiment_pipeline as ep


class ExperimentPipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name).resolve()
        self.root = self.work / "source"
        self.inputs = self.work / "inputs"
        self.inputs.mkdir()
        for name, source in zip(
            ep.CODE_PATHS,
            (
                ep.__file__,
                ep.named_artifact_receiving.__file__,
                ep.model_eval.__file__,
            ),
            strict=True,
        ):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        original = Path(ep.named_artifact_receiving.__file__).resolve().parents[1]
        for name in ep.ENVIRONMENT_PATHS:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / name, target)
        fixture = (
            original
            / "research/qualification/t07-synthetic-native-acceptance-2026-12-07/native-named"
        )
        shutil.copytree(fixture, self.inputs / "native-named")
        objects = []
        for path in sorted(self.inputs.rglob("*")):
            if path.is_file():
                name = path.relative_to(self.inputs).as_posix()
                objects.append(
                    {
                        "path_in_repo": "bronze/test/" + name,
                        "local_path": name,
                        "size_bytes": path.stat().st_size,
                        "sha256": ep.digest(path.read_bytes()),
                    }
                )
        self.manifest_path = self.root / "research/releases/test/manifest.json"
        self.manifest = {"schema_version": 1, "release_id": "test", "objects": objects}
        self.save(self.manifest_path, self.manifest)
        self.config_path = self.root / "research/experiments/pipeline.json"
        self.save(
            self.root / "research/experiments/source-dispositions.json", {"scope": "test-only"}
        )
        self.config = {
            "schema_version": 1,
            "experiment_id": "receiving-test",
            "repository": ep.REPOSITORY,
            "dataset_repo_id": ep.HUB_REPOSITORY,
            "evidence_standard": {
                "repository": "edithatogo/repository-standards",
                "revision": "b" * 40,
                "script_sha256": "c" * 64,
                "schema_sha256": "d" * 64,
            },
            "input_releases": [
                {
                    "id": "test",
                    "manifest": "research/releases/test/manifest.json",
                    "manifest_sha256": ep.digest(self.manifest_path.read_bytes()),
                    "owner_milestone": "T09.metadata_publication",
                    "consumer_stages": ["Receiving"],
                    "mode": "publish",
                }
            ],
            "stages": [
                {
                    "id": "Receiving",
                    "label": "Synthetic receiving",
                    "requires": [],
                    "requires_milestones": ["T07.synthetic_consumer"],
                    "input_release": "test",
                    "adapter": ep.T07,
                    "scope": "engineering",
                    "axes": {},
                    "parameters": {
                        "relative_root": "native-named",
                        "summary_sha256": ep.digest(
                            (self.inputs / "native-named/summary.tsv").read_bytes()
                        ),
                    },
                    "hold_reason": "",
                },
                {
                    "id": "Draft",
                    "label": "Conditional draft",
                    "requires": ["Receiving"],
                    "requires_milestones": ["T06.results"],
                    "input_release": None,
                    "adapter": "planned-science",
                    "scope": "scientific",
                    "axes": {
                        "venom": [str(i) for i in range(1, 26)],
                        "time_h": [6, 24, 36],
                        "control": ["Water", "Untreated"],
                    },
                    "parameters": {"plates": ["V1", "V2"]},
                    "hold_reason": "N1 remains unfrozen",
                },
            ],
        }
        self.dependencies = {
            "milestones": [
                {
                    "id": "T07.synthetic_consumer",
                    "status": "complete",
                    "requires": ["T00.hosted_ci"],
                },
                {"id": "T00.hosted_ci", "status": "complete", "requires": []},
                {"id": "T06.results", "status": "pending", "requires": []},
            ]
        }
        self.save(self.root / "conductor/dependencies.json", self.dependencies)
        self.arrival_path = self.work / "arrival.json"
        self.arrival = {
            "schema_version": 1,
            "record_type": "verified_pipeline_input",
            "status": "downloaded_verified",
            "role": "input",
            "dataset_repo_id": ep.HUB_REPOSITORY,
            "source_revision": "a" * 40,
            "release_id": "test",
            "hub_revision": "e" * 40,
            "consumer": ep.T07,
            "input_root": str(self.inputs),
            "manifest_path": "research/releases/test/manifest.json",
            "objects": [
                {
                    "path_in_repo": obj["path_in_repo"],
                    "relative_path": obj["local_path"],
                    "size_bytes": obj["size_bytes"],
                    "sha256": obj["sha256"],
                }
                for obj in objects
            ],
        }
        self.sync_config()

    @staticmethod
    def save(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def sync_config(self):
        self.save(self.config_path, self.config)
        self.arrival.update(
            {
                "plan_sha256": ep.digest(self.config_path.read_bytes()),
                "manifest_sha256": self.config["input_releases"][0]["manifest_sha256"],
                "source_manifest": {
                    "path": "research/releases/test/manifest.json",
                    "sha256": self.config["input_releases"][0]["manifest_sha256"],
                },
            }
        )
        self.save(self.arrival_path, self.arrival)

    @staticmethod
    def fake_central(_config, _root, _python, command):
        # Exercise our boundary without making the central dependency part of ordinary CI.
        if command[0] == "render":
            for name in ("pipeline.bpmn", "pipeline.mmd", "lineage.mmd"):
                (Path(command[2]) / name).write_text("central-test-double\n", encoding="utf-8")

    def invoke(self, name="output", **kwargs):
        with patch.object(ep, "central", side_effect=self.fake_central):
            return ep.pipeline(
                self.config_path,
                kwargs.pop("arrivals", [self.arrival_path]),
                self.root,
                self.inputs,
                self.work / name,
                kwargs.pop("source_revision", "a" * 40),
                standards_root=self.work,
                **kwargs,
            )

    def read_arrivals(self):
        return ep.read_arrivals(
            [self.arrival_path], ep.read_config(self.config_path), self.root, self.inputs
        )

    def plan(self):
        config = ep.read_config(self.config_path)
        return ep.expand(
            config,
            self.read_arrivals(),
            ep.milestone_snapshot(self.root, config),
            {name: ep.digest((self.root / name).read_bytes()) for name in ep.CODE_PATHS},
            ep.execution_environment(self.root),
        )

    def rebind(self, directory):
        """Rehash an intentionally corrupted fixture, so semantic tests pass outer byte checks."""
        run = json.loads((directory / "run.json").read_text())
        interpretation = json.loads((directory / "interpretation.json").read_text())
        run["attempt"]["outputs"] = [
            ep.reference(directory, ref["locator"], ref["role"])
            for ref in run["attempt"]["outputs"]
        ]
        interpretation["results"] = [
            {k: ref[k] for k in ("role", "locator", "sha256")} for ref in run["attempt"]["outputs"]
        ]
        for claim in interpretation["claims"]:
            claim["result_sha256"] = next(
                ref["sha256"]
                for ref in run["attempt"]["outputs"]
                if ref["role"] == claim["result_role"]
            )
        self.save(directory / "interpretation.json", interpretation)
        run["attempt"]["evidence"] = [
            ep.reference(directory, ref["locator"], ref["role"])
            for ref in run["attempt"]["evidence"]
        ]
        self.save(directory / "run.json", run)
        validation = json.loads((directory / "central-validation.json").read_text())
        validation["run_sha256"] = ep.digest((directory / "run.json").read_bytes())
        self.save(directory / "central-validation.json", validation)
        manifest = json.loads((directory / "output-manifest.json").read_text())
        manifest["run_sha256"] = validation["run_sha256"]
        manifest["objects"] = [
            {
                "relative_path": p.relative_to(directory).as_posix(),
                "size_bytes": p.stat().st_size,
                "sha256": ep.digest(p.read_bytes()),
            }
            for p in sorted(directory.rglob("*"))
            if p.is_file() and p.name != "output-manifest.json"
        ]
        self.save(directory / "output-manifest.json", manifest)

    def test_actual_receiver_complete_denominator_and_interpretation(self):
        manifest = self.invoke()
        output = self.work / "output"
        result = ep.load(output / "result.json")[0]
        self.assertEqual(result["counts"], {"passed": 1, "failed": 0, "held": 150})
        self.assertEqual(result["registered_cells"], 151)
        cell = result["cells"][0]
        measured = ep.load(output / cell["outputs"][0])[0]
        gold = ep.load(output / cell["outputs"][1])[0]
        self.assertEqual(measured["verified_files"], 26)
        self.assertEqual(measured["total_regions"], 5)
        self.assertEqual(
            measured["region_status_counts"],
            {"tested": 2, "insufficient_common": 2, "coordinate_conflict": 1},
        )
        self.assertTrue(measured["held_regions_have_null_effects"])
        self.assertEqual(len(gold["regions"]), 5)
        for region in gold["regions"]:
            if region["status"] != "tested":
                self.assertIsNone(region["discovery"])
                self.assertIsNone(region["replication"])
        self.assertEqual((output / "config.json").read_bytes(), self.config_path.read_bytes())
        report = (output / "report.md").read_text()
        self.assertIn("Verified 26 inventory payload files", report)
        self.assertIn("null effects", report)
        self.assertEqual(len(ep.load(output / "interpretation.json")[0]["claims"]), 2)
        self.assertEqual(ep.load(output / "run.json")[0]["attempt"]["execution_status"], "partial")
        self.assertEqual(
            {p["relative_path"] for p in manifest["objects"]},
            {
                p.relative_to(output).as_posix()
                for p in output.rglob("*")
                if p.is_file() and p.name != "output-manifest.json"
            },
        )
        ep.validate_transport_bundle(self.root, output, [self.arrival_path])
        ep.validate_transport_bundle(self.root, output, [])

    def test_identity_is_content_based_but_preserves_actual_revisions(self):
        first = self.invoke("one", mode="plan")
        self.arrival["hub_revision"], self.arrival["source_revision"] = "f" * 40, "b" * 40
        self.save(self.arrival_path, self.arrival)
        second = self.invoke("two", mode="plan", source_revision="c" * 40)
        self.assertEqual(first["analysis_id"], second["analysis_id"])
        self.assertNotEqual(first["input_releases"], second["input_releases"])
        self.dependencies["note"] = "an unrelated documentation correction"
        self.save(self.root / "conductor/dependencies.json", self.dependencies)
        self.assertEqual(second["analysis_id"], self.plan()["analysis_id"])
        self.dependencies["milestones"][1]["status"] = "pending"
        self.save(self.root / "conductor/dependencies.json", self.dependencies)
        changed = self.plan()
        self.assertNotEqual(first["analysis_id"], changed["analysis_id"])
        self.assertEqual(changed["cells"][0]["status"], "held")
        inputs = first["input_releases"]
        gates = ep.milestone_snapshot(self.root, ep.read_config(self.config_path))
        self.assertNotEqual(
            ep.compute_analysis_id({"a": "b"}, "a" * 64, inputs, gates),
            ep.compute_analysis_id({"a": "c"}, "a" * 64, inputs, gates),
        )

    def output_inventory(self):
        plan = self.plan()
        key = plan["analysis_id"]
        return {
            "schema_version": 1,
            "record_type": "pipeline_inventory",
            "command": "inventory-inputs",
            "status": "complete",
            "source_revision": "a" * 40,
            "plan_sha256": plan["plan_sha256"],
            "hub_revision": "e" * 40,
            "known_outputs": [
                {
                    "analysis_id": key,
                    "hub_revision": "e" * 40,
                    "manifest_sha256": "c" * 64,
                    "source_revision": "d" * 40,
                    "run_id": "sha256:" + "e" * 64,
                    "status": "published_verified",
                    "completion_eligible": True,
                    "outcome": "complete",
                    "prefix": f"gold/experiments/receiving-test/{key}",
                    "plan_sha256": plan["plan_sha256"],
                    "input_receipts_sha256": "b" * 64,
                }
            ],
        }

    def test_reuse_respects_the_publisher_inventory_limit(self):
        inventory = self.output_inventory()
        outputs = inventory["known_outputs"]
        for i in range(1, 101):
            outputs.append(
                dict(
                    outputs[0],
                    analysis_id=f"{i:064x}",
                    prefix=f"gold/experiments/receiving-test/{i:064x}",
                )
            )
        path = self.work / "inventory.json"
        self.save(path, inventory)
        with self.assertRaisesRegex(ValueError, "inventory exceeds"):
            self.invoke("oversized", known_outputs=path)
        self.assertFalse((self.work / "oversized").exists())
        outputs.pop()
        self.save(path, inventory)
        accepted = self.invoke(known_outputs=path)
        self.assertEqual(accepted["known_output"], outputs[0])

    def test_dedup_does_not_execute_or_republish(self):
        inventory = self.output_inventory()
        selected = inventory["known_outputs"][0]
        # A new inventory can verify outputs created on earlier commits and plans.
        older = dict(
            selected,
            analysis_id="f" * 64,
            plan_sha256="f" * 64,
            prefix="gold/experiments/receiving-test/" + "f" * 64,
        )
        inventory["known_outputs"].insert(0, older)
        path = self.work / "inventory.json"
        self.save(path, inventory)
        with patch.object(ep, "execute", side_effect=AssertionError("must not execute")):
            skipped = self.invoke(known_outputs=path)
        self.assertEqual(skipped["status"], "already_published_verified")
        self.assertEqual(skipped["known_output"], selected)
        self.assertEqual(skipped["source_revision"], "a" * 40)
        self.assertEqual(skipped["inventory_sha256"], ep.digest(path.read_bytes()))
        self.assertEqual([p.name for p in (self.work / "output").iterdir()], ["skip.json"])

        inventory["known_outputs"] = [older]
        self.save(path, inventory)
        self.invoke("different", known_outputs=path)
        self.assertTrue((self.work / "different/result.json").is_file())
        self.assertFalse((self.work / "different/skip.json").exists())

    def test_reuse_requires_a_consistent_inventory_before_execution(self):
        path = self.work / "inventory.json"
        original = self.output_inventory()
        key = original["known_outputs"][0]["analysis_id"]
        for i, change in enumerate(
            (
                lambda d: d.update(status="failed"),
                lambda d: d.update(command="publish-inputs"),
                lambda d: d.update(source_revision="d" * 40),
                lambda d: d.pop("source_revision"),
                lambda d: d.update(plan_sha256="c" * 64),
                lambda d: d.update(hub_revision="b" * 40),
                lambda d: d["known_outputs"].append(d["known_outputs"][0]),
                lambda d: d["known_outputs"][0].update(hub_revision="b" * 40),
                lambda d: d["known_outputs"][0].update(completion_eligible=False),
                lambda d: d["known_outputs"][0].update(scientific_admission=True),
                lambda d: d["known_outputs"][0].update(completion_eligible=1),
                lambda d: d["known_outputs"][0].update(run_id="f" * 64),
                lambda d: d["known_outputs"][0].update(source_revision="main"),
                lambda d: d["known_outputs"][0].update(manifest_sha256="0" * 64),
                lambda d: d["known_outputs"].append(
                    dict(
                        d["known_outputs"][0],
                        analysis_id="b" * 64,
                        plan_sha256="b" * 64,
                        prefix="gold/experiments/receiving-test/" + "b" * 64,
                        extra_field="unexpected",
                    )
                ),
                lambda d: d["known_outputs"][0].update(plan_sha256="f" * 64),
                lambda d: d["known_outputs"][0].pop("plan_sha256"),
                lambda d: d["known_outputs"][0].pop("input_receipts_sha256"),
                lambda d: d["known_outputs"][0].update(input_receipts_sha256="0" * 64),
                lambda d: d["known_outputs"][0].update(
                    prefix="gold/experiments/receiving-test/" + "f" * 64
                ),
                lambda d: d["known_outputs"][0].update(prefix="gold/experiments/other/" + key),
                lambda d: d["known_outputs"][0].update(
                    prefix="gold/experiment-attempts/receiving-test/" + key
                ),
            )
        ):
            with self.subTest(change=i), patch.object(ep, "execute") as execute:
                candidate = copy.deepcopy(original)
                change(candidate)
                self.save(path, candidate)
                out = f"invalid-{i}"
                with self.assertRaises(ValueError):
                    self.invoke(out, known_outputs=path)
                execute.assert_not_called()
                self.assertFalse((self.work / out).exists())

    def test_runtime_and_lock_changes_cannot_reuse_a_result(self):
        baseline = self.invoke("baseline", mode="plan")
        lock = self.root / "tools/hf-release/uv.lock"
        lock.write_bytes(lock.read_bytes() + b"\n# changed reviewed environment\n")
        changed = self.invoke("lock-change", mode="plan")
        self.assertNotEqual(baseline["analysis_id"], changed["analysis_id"])
        with patch.object(ep.platform, "python_version", return_value="3.15.99"):
            runtime = self.invoke("runtime-change", mode="plan")
        self.assertNotEqual(changed["analysis_id"], runtime["analysis_id"])
        lock.unlink()
        with self.assertRaises(FileNotFoundError):
            self.invoke("missing-lock", mode="plan")

    def test_environment_binding_and_historical_identity(self):
        self.invoke()
        output = self.work / "output"
        retained = json.loads((output / "environment.json").read_text())
        retained["python"] = "3.15.99"
        self.save(output / "environment.json", retained)
        self.rebind(output)
        with self.assertRaisesRegex(ValueError, "environment binding"):
            ep.validate_transport_bundle(self.root, output, [])
        # Historical records retain their original hash algorithm and have no new field.
        plan = self.plan()
        gates = ep.milestone_snapshot(self.root, ep.read_config(self.config_path))
        legacy = ep.expand(
            ep.read_config(self.config_path), self.read_arrivals(), gates, plan["code"]
        )
        self.assertNotIn("environment", legacy)
        self.assertEqual(
            legacy["analysis_id"],
            ep.compute_analysis_id(
                plan["code"], plan["plan_sha256"], plan["input_releases"], gates
            ),
        )
        self.assertNotEqual(legacy["analysis_id"], plan["analysis_id"])

    def test_failure_and_held_cells_are_retained(self):
        with patch.object(ep, "run_adapter", side_effect=ValueError("injected input failure")):
            self.invoke()
        result = ep.load(self.work / "output/result.json")[0]
        self.assertEqual(result["counts"], {"failed": 1, "held": 150, "passed": 0})
        self.assertIn("injected input failure", result["cells"][0]["reasons"])
        self.assertEqual(
            ep.load(self.work / "output/run.json")[0]["attempt"]["execution_status"], "failed"
        )
        self.assertEqual(
            ep.load(self.work / "output/interpretation.json")[0]["decision"]["engineering"], "held"
        )
        ep.validate_transport_bundle(
            self.root, self.work / "output", [self.arrival_path], require_current=True
        )
        ep.validate_transport_bundle(self.root, self.work / "output", [])

    def test_no_arrival_holds_every_cell_without_adapter_execution(self):
        with patch.object(ep, "run_adapter", side_effect=AssertionError("must not execute")):
            self.invoke(arrivals=[])
        run = ep.load(self.work / "output/run.json")[0]
        self.assertEqual(run["attempt"]["execution_status"], "held")
        self.assertEqual(ep.load(self.work / "output/result.json")[0]["counts"]["held"], 151)
        ep.validate_transport_bundle(self.root, self.work / "output", [], require_current=True)

    def test_fresh_publication_requires_its_actual_inputs(self):
        self.invoke()
        with self.assertRaisesRegex(ValueError, "current receiving definition"):
            ep.validate_transport_bundle(self.root, self.work / "output", [], require_current=True)
        result = ep.load(self.work / "output/result.json")[0]
        result["counts"]["passed"] = True
        self.save(self.work / "output/result.json", result)
        self.rebind(self.work / "output")
        with self.assertRaisesRegex(ValueError, "result summary"):
            ep.validate_transport_bundle(self.root, self.work / "output", [])

    def test_no_overwrite_or_input_output_alias(self):
        self.invoke(mode="plan")
        before = (self.work / "output/plan.json").read_bytes()
        with self.assertRaises(FileExistsError):
            self.invoke(mode="plan")
        self.assertEqual(before, (self.work / "output/plan.json").read_bytes())
        with self.assertRaises(ValueError):
            self.invoke("inputs/output", mode="plan")
        (self.work / "linked").symlink_to(self.work, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.invoke("linked/child", mode="plan")

    def test_strict_json_and_path_primitives(self):
        for value in ("../escape", "/root", "a//b", "a/./b", "a\\b", "a:", ""):
            with self.subTest(path=value), self.assertRaises(ValueError):
                ep.relative(value)
        for bad in ("main", "0" * 64, "a" * 63):
            with self.assertRaises(ValueError):
                ep.sha(bad)
        for func, value in (
            (ep.mapping, []),
            (ep.sequence, {}),
            (ep.text, 4),
            (ep.identifier, "bad ID"),
        ):
            with self.assertRaises(ValueError):
                func(value)
        for raw in ('{"a":1,"a":2}', '{"x":NaN}', "[]"):
            self.config_path.write_text(raw)
            with self.assertRaises(ValueError):
                ep.load(self.config_path)
        self.config_path.write_bytes(b" " * (ep.MAX_JSON + 1))
        with self.assertRaises(ValueError):
            ep.load(self.config_path)
        with self.assertRaises(ValueError):
            ep.mapping({"x": 1}, {"y"})
        with self.assertRaises(ValueError):
            ep.strings(["x", "x"])

    def test_configuration_rejects_invalid_graph_and_factor_definitions(self):
        original = copy.deepcopy(self.config)
        changes = [
            lambda c: c.update(schema_version=True),
            lambda c: c.update(repository="untrusted/repo"),
            lambda c: c.update(unknown=True),
            lambda c: c["evidence_standard"].update(repository="untrusted/tool"),
            lambda c: c["input_releases"][0].update(mode="automatic"),
            lambda c: c["input_releases"].append(copy.deepcopy(c["input_releases"][0])),
            lambda c: c["input_releases"][0].update(consumer_stages=[]),
            lambda c: c["stages"][0].update(id="lowercase"),
            lambda c: c["stages"][0].update(label="<script>"),
            lambda c: c["stages"][0].update(input_release="absent"),
            lambda c: c["stages"][0].update(scope="admitted"),
            lambda c: c["stages"][0].update(requires=["Absent"]),
            lambda c: c["stages"][0].update(requires=["Draft"]),
            lambda c: c["stages"].append(copy.deepcopy(c["stages"][0])),
            lambda c: c.update(stages=[]),
            lambda c: c["stages"][0].update(axes={"x": []}),
            lambda c: c["stages"][0].update(axes={"x": [1, 1]}),
            lambda c: c["stages"][0].update(axes={"x": [None]}),
            lambda c: c["stages"][0].update(axes={"x": ["x" * 129]}),
            lambda c: c["stages"][0].update(axes={f"x{i}": [1] for i in range(9)}),
        ]
        for mutate in changes:
            with self.subTest(change=changes.index(mutate)), self.assertRaises(ValueError):
                candidate = copy.deepcopy(original)
                mutate(candidate)
                self.save(self.config_path, candidate)
                ep.read_config(self.config_path)
        self.config = original
        self.config["stages"][1]["axes"] = {"a": list(range(256)), "b": [1, 2]}
        self.sync_config()
        with self.assertRaisesRegex(ValueError, "cell limit"):
            self.plan()

    def test_unknown_adapters_factors_and_milestones_hold(self):
        self.config["stages"][0]["axes"] = {"flag": [True, 1]}
        self.config["stages"][0]["requires_milestones"] = ["Unknown"]
        self.sync_config()
        plan = self.plan()
        self.assertEqual(len(plan["cells"]), 152)
        self.assertTrue(all(cell["status"] == "held" for cell in plan["cells"]))
        self.config["stages"][0]["adapter"] = "unregistered"
        self.arrival["consumer"] = "unregistered"
        self.sync_config()
        self.assertIn(
            "adapter is not in the executable allowlist", self.plan()["cells"][0]["reasons"]
        )
        with self.assertRaises(ValueError):
            ep.run_adapter(ep.read_config(self.config_path).stages[0], self.read_arrivals()["test"])

    def test_milestone_cycle_duplicate_and_shared_prerequisite(self):
        self.config["stages"][0]["requires_milestones"].append("T00.hosted_ci")
        self.sync_config()
        self.assertEqual(
            len(ep.milestone_snapshot(self.root, ep.read_config(self.config_path))["milestones"]), 3
        )
        self.dependencies["milestones"][1]["requires"] = ["T07.synthetic_consumer"]
        self.save(self.root / "conductor/dependencies.json", self.dependencies)
        with self.assertRaises(ValueError):
            ep.milestone_snapshot(self.root, ep.read_config(self.config_path))
        self.dependencies["milestones"].append(self.dependencies["milestones"][0])
        self.save(self.root / "conductor/dependencies.json", self.dependencies)
        with self.assertRaises(ValueError):
            ep.milestone_snapshot(self.root, ep.read_config(self.config_path))

    def test_arrival_pin_and_inventory_mutations_rejected(self):
        original = copy.deepcopy(self.arrival)
        changes = [
            lambda a: a.update(release_id="unknown"),
            lambda a: a.update(schema_version=True),
            lambda a: a.update(status="remote_verified"),
            lambda a: a.update(role="output"),
            lambda a: a.update(dataset_repo_id="other/repo"),
            lambda a: a.update(plan_sha256="a" * 64),
            lambda a: a.update(manifest_sha256="b" * 64),
            lambda a: a.update(manifest_path="other.json"),
            lambda a: a["source_manifest"].update(sha256="b" * 64),
            lambda a: a.update(hub_revision="main"),
            lambda a: a.update(consumer="unknown"),
            lambda a: a.update(source_revision="main"),
            lambda a: a.update(input_root=str(self.work)),
            lambda a: a["objects"].pop(),
            lambda a: a["objects"][0].update(size_bytes=True),
            lambda a: a["objects"][0].update(sha256="f" * 64),
        ]
        for mutate in changes:
            with (
                self.subTest(change=changes.index(mutate)),
                self.assertRaises((ValueError, OSError)),
            ):
                candidate = copy.deepcopy(original)
                mutate(candidate)
                self.save(self.arrival_path, candidate)
                self.read_arrivals()
        self.save(self.arrival_path, original)
        (self.inputs / "extra.txt").write_text("unregistered")
        with self.assertRaises(ValueError):
            self.read_arrivals()
        (self.inputs / "extra.txt").unlink()
        target = self.inputs / "native-named/summary.tsv"
        target.write_bytes(target.read_bytes() + b"mutation")
        with self.assertRaises(ValueError):
            self.read_arrivals()

    def test_manifest_mutation_reuse_pin_and_symlinks_rejected(self):
        self.config["input_releases"][0].update(mode="reuse", revision="e" * 40)
        self.sync_config()
        self.read_arrivals()
        self.arrival["hub_revision"] = "f" * 40
        self.save(self.arrival_path, self.arrival)
        with self.assertRaises(ValueError):
            self.read_arrivals()
        self.arrival["hub_revision"] = "e" * 40
        self.save(self.arrival_path, self.arrival)
        self.manifest_path.write_text(self.manifest_path.read_text() + " ")
        with self.assertRaises(ValueError):
            self.read_arrivals()
        self.save(self.manifest_path, self.manifest)
        link = self.inputs / "native-named/summary.tsv"
        saved = self.work / "original-summary.tsv"
        link.rename(saved)
        link.symlink_to(saved)
        with self.assertRaises(ValueError):
            self.read_arrivals()

    def test_catalogue_audit_and_multiple_receipts_share_snapshot(self):
        table = self.inputs / "silver/catalogue/datasets.jsonl"
        table.parent.mkdir(parents=True)
        table.write_text('{"accession":"synthetic-study"}\n{"accession":"synthetic-other"}\n')
        obj = {
            "path_in_repo": table.relative_to(self.inputs).as_posix(),
            "size_bytes": table.stat().st_size,
            "sha256": ep.digest(table.read_bytes()),
        }
        legacy_path = self.root / "research/releases/legacy.json"
        self.save(legacy_path, {"stage_id": "legacy", "objects": [obj]})
        self.config["input_releases"].append(
            {
                "id": "legacy",
                "manifest": "research/releases/legacy.json",
                "manifest_sha256": ep.digest(legacy_path.read_bytes()),
                "owner_milestone": "T09.metadata_publication",
                "consumer_stages": ["Catalogue"],
                "mode": "reuse",
                "revision": "c" * 40,
            }
        )
        self.config["stages"].append(
            {
                "id": "Catalogue",
                "label": "Catalogue metadata",
                "requires": [],
                "requires_milestones": [],
                "input_release": "legacy",
                "adapter": ep.CATALOGUE,
                "scope": "reference",
                "axes": {},
                "parameters": {"tables": [obj["path_in_repo"]]},
                "hold_reason": "",
            }
        )
        self.sync_config()
        arrival = copy.deepcopy(self.arrival)
        arrival.update(
            {
                "release_id": "legacy",
                "hub_revision": "c" * 40,
                "consumer": ep.CATALOGUE,
                "manifest_sha256": ep.digest(legacy_path.read_bytes()),
                "manifest_path": "research/releases/legacy.json",
                "source_manifest": {
                    "path": "research/releases/legacy.json",
                    "sha256": ep.digest(legacy_path.read_bytes()),
                },
                "objects": [{**obj, "relative_path": obj["path_in_repo"]}],
            }
        )
        other = self.work / "catalogue-arrival.json"
        self.save(other, arrival)
        self.invoke(arrivals=[self.arrival_path, other])
        result = ep.load(self.work / "output/result.json")[0]
        self.assertEqual(result["counts"], {"passed": 2, "failed": 0, "held": 150})
        self.assertIn(
            "metadata records and request receipts", (self.work / "output/report.md").read_text()
        )
        ep.validate_transport_bundle(self.root, self.work / "output", [self.arrival_path, other])
        config = ep.read_config(self.config_path)
        arrivals = ep.read_arrivals([self.arrival_path, other], config, self.root, self.inputs)
        table.write_text('{"changed":true}\n')
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            ep.run_adapter(
                next(stage for stage in config.stages if stage.adapter == ep.CATALOGUE),
                arrivals["legacy"],
            )

    def test_transport_rejects_rehashed_false_claim_and_missing_cell(self):
        self.invoke()
        output = self.work / "output"
        interpretation = ep.load(output / "interpretation.json")[0]
        original = copy.deepcopy(interpretation)
        interpretation["claims"][0]["evidence_fields"][-1]["value"] = 0
        self.save(output / "interpretation.json", interpretation)
        self.rebind(output)
        with self.assertRaisesRegex(ValueError, "JSON type"):
            ep.validate_transport_bundle(self.root, output, [])
        self.save(output / "interpretation.json", original)
        result = ep.load(output / "result.json")[0]
        result["cells"].pop()
        self.save(output / "result.json", result)
        self.rebind(output)
        with self.assertRaisesRegex(ValueError, "denominator"):
            ep.validate_transport_bundle(self.root, output, [])

    def test_transport_binds_receipt_and_decisions_after_coherent_rehash(self):
        self.invoke(arrivals=[])
        original = self.work / "output"
        cases = [
            ([("receipt.json", ("source_revision",), "b" * 40)], "execution receipt"),
            ([("receipt.json", ("attempt_id",), "other-attempt")], "execution receipt"),
            ([("receipt.json", ("analysis_id",), "f" * 64)], "execution receipt"),
            ([("receipt.json", ("execution_status",), "passed")], "execution receipt"),
            (
                [("receipt.json", ("observed_at",), "2020-01-01T00:00:00+00:00")],
                "execution receipt",
            ),
            ([("run.json", ("attempt", "execution_status"), "passed")], "execution status"),
            (
                [("interpretation.json", ("decision", "engineering"), "accepted_bounded")],
                "engineering decision",
            ),
            (
                [
                    ("receipt.json", ("execution_status",), "passed"),
                    ("run.json", ("attempt", "execution_status"), "passed"),
                    ("interpretation.json", ("decision", "engineering"), "accepted_bounded"),
                ],
                "execution status",
            ),
        ]
        for index, (changes, message) in enumerate(cases):
            output = self.work / f"mutated-{index}"
            shutil.copytree(original, output)
            for filename, keys, value in changes:
                payload = ep.load(output / filename)[0]
                target = payload
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = value
                self.save(output / filename, payload)
            self.rebind(output)
            self.assertEqual(
                ep.load(output / "result.json")[0]["counts"],
                {"passed": 0, "failed": 0, "held": 151},
            )
            for current in (False, True):
                with (
                    self.subTest(mutation=index, require_current=current),
                    self.assertRaisesRegex(ValueError, message),
                ):
                    ep.validate_transport_bundle(self.root, output, [], require_current=current)

    def test_transport_accepts_completed_engineering_run_without_held_cells(self):
        self.config["stages"] = self.config["stages"][:1]
        self.sync_config()
        self.invoke()
        output = self.work / "output"
        self.assertEqual(
            ep.load(output / "result.json")[0]["counts"],
            {"passed": 1, "failed": 0, "held": 0},
        )
        self.assertEqual(ep.load(output / "run.json")[0]["attempt"]["execution_status"], "passed")
        self.assertEqual(
            ep.load(output / "interpretation.json")[0]["decision"]["engineering"],
            "accepted_bounded",
        )
        ep.validate_transport_bundle(self.root, output, [self.arrival_path], require_current=True)
        ep.validate_transport_bundle(self.root, output, [])

    def test_pointer_requires_literal_types_and_unambiguous_indices(self):
        value = {"a/b": [{"~": False}]}
        self.assertIs(ep.pointer(value, "/a~1b/0/~0"), False)
        self.assertIs(ep.pointer(value, ""), value)
        for name in ("a", "/a~2b", "/a~1b/00", "/a~1b/-1", "/a~1b/1"):
            with self.assertRaises(ValueError):
                ep.pointer(value, name)

    def test_central_pins_checked_before_fixed_command(self):
        root = self.work / "central"
        (root / "scripts").mkdir(parents=True)
        (root / "schemas").mkdir()
        script = root / "scripts/research_evidence.py"
        schema = root / "schemas/research-evidence-run.schema.json"
        script.write_text("# test transport boundary\n")
        schema.write_text("{}\n")
        self.config["evidence_standard"].update(
            script_sha256=ep.digest(script.read_bytes()),
            schema_sha256=ep.digest(schema.read_bytes()),
        )
        self.sync_config()
        config = ep.read_config(self.config_path)
        with patch.object(ep.subprocess, "run") as run:
            ep.central(config, root, sys.executable, ["verify", "run.json"])
            self.assertEqual(
                run.call_args.args[0], [sys.executable, str(script), "verify", "run.json"]
            )
        script.write_text("changed")
        with self.assertRaisesRegex(ValueError, "central tool pin"):
            ep.central(config, root, sys.executable, ["verify", "run.json"])

    def test_cli_success_failure_and_validation(self):
        args = [
            "experiment_pipeline",
            "plan",
            "--config",
            str(self.config_path),
            "--source-revision",
            "a" * 40,
            "--input-root",
            str(self.inputs),
            "--arrivals",
            str(self.arrival_path),
            "--output-dir",
            str(self.work / "cli"),
        ]
        with (
            patch.object(ep, "ROOT", self.root),
            patch.object(sys, "argv", args),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(ep.main(), 0)
        args[args.index("a" * 40)] = "main"
        with (
            patch.object(ep, "ROOT", self.root),
            patch.object(sys, "argv", args),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(ep.main(), 1)
        with self.assertRaises(ValueError):
            ep.pipeline(
                self.config_path,
                [],
                self.root,
                self.inputs,
                self.work / "bad",
                "a" * 40,
                mode="run",
                standards_root=None,
            )
        with patch.object(ep, "central", side_effect=subprocess.CalledProcessError(1, "central")):
            with self.assertRaises(subprocess.CalledProcessError):
                ep.pipeline(
                    self.config_path,
                    [self.arrival_path],
                    self.root,
                    self.inputs,
                    self.work / "central-fail",
                    "a" * 40,
                    standards_root=self.work,
                )
        self.assertTrue((self.work / "central-fail/result.json").exists())
        self.assertFalse((self.work / "central-fail/output-manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
