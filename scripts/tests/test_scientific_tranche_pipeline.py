"""Fixed workflow scheduling, real-provider receiving and immutable whole-family cache guards."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
for directory in (ROOT / "scripts", ROOT / "scripts/tests"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import scientific_tranche_pipeline as science  # noqa: E402
from test_gold_result_index import (  # noqa: E402
    arrow_boundary_double,
    fixture_plan,
    fixture_receipt,
    fixture_task,
    write_family,
)

SOURCE = "1" * 40


def fixed_run(receiver="vit", **changes):
    repository = {"id": science.gate.REPOSITORY_ID, "full_name": science.gate.REPOSITORY}
    return {
        "id": 23,
        "run_attempt": 1,
        "workflow_id": science.CONSUMERS[receiver]["workflow_id"],
        "path": ".github/workflows/" + science.CONSUMERS[receiver]["workflow"],
        "head_sha": SOURCE,
        "head_branch": "main",
        "event": "workflow_dispatch",
        "repository": repository,
        "head_repository": repository,
        "status": "completed",
        "conclusion": "success",
        "run_started_at": "2026-12-19T01:00:00Z",
        "updated_at": "2026-12-19T02:00:00Z",
        **changes,
    }


def strict_run(**changes):
    return {
        **fixed_run(),
        "id": 24,
        "workflow_id": science.gate.WORKFLOW_ID,
        "name": "Strict CI",
        "path": science.gate.WORKFLOW_PATH,
        "event": "push",
        **changes,
    }


def provider_api(task, run=None, artifact=None):
    selected = fixed_run(task["consumer"]) if run is None else run

    def read(endpoint):
        if "/actions/runs/23/attempts/1" in endpoint:
            return selected
        if "/actions/runs/24/attempts/1" in endpoint:
            return strict_run()
        if "/actions/artifacts/33" in endpoint:
            return artifact if artifact is not None else artifact_metadata(task["consumer"])
        if "/git/commits/" in endpoint:
            return {"tree": {"sha": "5" * 40}}
        if "/git/trees/" in endpoint:
            return {
                "truncated": False,
                "tree": [
                    {"path": name, "type": "blob", "sha": pin["git_blob"]}
                    for name, pin in task["software"]["files"].items()
                ],
            }
        raise AssertionError("unexpected provider read: " + endpoint)

    return read


def artifact_metadata(receiver="vit", path=None, **changes):
    raw = None if path is None else Path(path).read_bytes()
    return {
        "id": 33,
        "name": science.CONSUMERS[receiver]["artifact_prefix"] + "-" + SOURCE + "-23",
        "size_in_bytes": 64 if raw is None else len(raw),
        "digest": "sha256:" + ("9" * 64 if raw is None else science.ep.digest(raw)),
        "expired": False,
        "created_at": "2026-12-19T01:30:00Z",
        "workflow_run": {
            "id": 23,
            "repository_id": science.gate.REPOSITORY_ID,
            "head_repository_id": science.gate.REPOSITORY_ID,
            "head_sha": SOURCE,
        },
        **changes,
    }


def artifact_pin(metadata):
    return {
        "artifact_id": metadata["id"],
        "artifact_name": metadata["name"],
        "size_bytes": metadata["size_in_bytes"],
        "sha256": metadata["digest"][7:],
        "created_at": metadata["created_at"],
        "run_started_at": "2026-12-19T01:00:00Z",
        "workflow_run_id": 23,
        "workflow_run_attempt": 1,
    }


def host_environment():
    return {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "GITHUB_REPOSITORY": science.gate.REPOSITORY,
        "GITHUB_REPOSITORY_ID": str(science.gate.REPOSITORY_ID),
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": SOURCE,
        "GITHUB_WORKFLOW_REF": (
            science.gate.REPOSITORY
            + "/.github/workflows/medallion-graphrag-orchestrator.yml@refs/heads/main"
        ),
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_RUN_ID": "25",
        "GITHUB_RUN_ATTEMPT": "1",
    }


def archive_payloads(task, payloads):
    receiver = task["consumer"]
    config = science.CONSUMERS[receiver]
    execution = {
        "status": config["executed_status"],
        "source_revision": SOURCE,
        "github_run_id": "23",
        "hub_revision": task["inputs"][0]["revision"],
        "n1_revision": task["n1_revision"],
        "python": "3.15.2",
        "execution_qualification": task["binding"]["execution_qualification"],
        "historical_replay": {
            "status": "identical",
            "comparison": "exact_bytes",
            "outputs": task["expected_outputs"],
        },
        "outputs": list(reversed(task["expected_outputs"])),
        "inputs": [
            {
                "path_in_repo": item["path"],
                "size_bytes": item["size_bytes"],
                "sha256": item["sha256"],
            }
            for item in task["inputs"]
        ],
    }
    if receiver == "vit":
        execution.update(protocol_sha256=task["numerical_protocol_sha256"], exit_code=0)
    else:
        execution.update(
            freeze_sha256=science.vreq.ORIGINAL_FREEZES[receiver],
            failures=[],
            commands=[{"exit_code": 0}] * 3,
            source_scripts_executed=False,
            participant_labelled_outputs=False,
        )
    control = {
        config["result_dir"] + "/execution.json": execution,
        config["gate_file"]: {
            "status": "passed",
            "source_revision": SOURCE,
            "strict_run_id": 24,
            "strict_run_attempt": 1,
            "scientific_admission": False,
        },
        config["qualification_file"]: {
            "status": "passed",
            **task["binding"]["execution_qualification"],
        },
    }
    return {
        **{config["result_dir"] + "/" + name: raw for name, raw in payloads.items()},
        **{name: science.ep.canonical(value) for name, value in control.items()},
    }


def write_archive(path, payloads):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as output:
        for name, raw in payloads.items():
            output.writestr(name, raw)


class ScientificPipelineTests(unittest.TestCase):
    def setUp(self):
        self.tasks = [fixture_task(name)[0] for name in sorted(science.CONSUMERS)]
        self.task, self.payloads = fixture_task()
        self.plan = fixture_plan(self.tasks, execution_enabled=True)

    def task_reader(self, receiver, _root=science.ROOT):
        return copy.deepcopy(next(row for row in self.tasks if row["consumer"] == receiver))

    def test_source_bytes_include_git_identity_and_link_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github").mkdir()
            (root / ".github/workflow.yml").write_bytes(b"fixed\n")
            (root / "script.py").write_bytes(b"pass\n")
            values = science.source_files(root, {".github/workflow.yml", "script.py"})
            self.assertEqual(values["script.py"]["sha256"], science.ep.digest(b"pass\n"))
            self.assertEqual(
                values["script.py"]["git_blob"],
                hashlib.sha1(b"blob 5\0pass\n", usedforsecurity=False).hexdigest(),
            )
            (root / "link.py").symlink_to(root / "script.py")
            with self.assertRaises(ValueError):
                science.source_files(root, {"link.py"})

    def test_task_contract_calls_existing_admission_and_retains_holds(self):
        root = science.ROOT
        files = {"scripts/fixed.py": {"sha256": "a" * 64, "git_blob": "b" * 40}}
        module = SimpleNamespace(
            HUB_REVISION="a" * 40,
            selected_sources=lambda _root: [
                {"path_in_repo": "bronze/a.csv", "size_bytes": 1, "sha256": "b" * 64}
            ],
            read_freeze=mock.Mock(return_value={}),
        )
        with (
            mock.patch.object(science, "_consumer", return_value=module),
            mock.patch.object(science.gold, "source_paths", return_value=("scripts/fixed.py",)),
            mock.patch.object(science, "source_files", return_value=files),
            mock.patch.object(
                science.fp, "historical_result_contract", return_value={"protocol_sha256": "e" * 64}
            ),
            mock.patch.object(
                science.ep, "execution_environment", return_value={"python": "3.15.2"}
            ),
            mock.patch.object(
                science.gold, "expected_outputs", return_value=self.task["expected_outputs"]
            ),
        ):
            ready = science.task_contract("vit", root)
            self.assertEqual(ready["status"], "ready")
            self.assertEqual(ready["cell_id"], science.digest(ready["binding"]))
            self.assertEqual(ready["binding"]["protocol_sha256"], "e" * 64)
            module.read_freeze.side_effect = ValueError("private detail must not enter the receipt")
            held = science.task_contract("vit", root)
            self.assertEqual(held["reason_codes"], ["current_execution_qualification_ValueError"])
            self.assertEqual(held["cell_id"], ready["cell_id"])
            module.read_freeze.assert_called_with(root)
        with self.assertRaises(ValueError):
            science._consumer("unregistered")
        first_module, vit_module = SimpleNamespace(), SimpleNamespace()
        with mock.patch.dict(
            sys.modules, {"venomics_first_results": first_module, "venomics_vit_run": vit_module}
        ):
            self.assertIs(science._consumer("first-results"), first_module)
            self.assertIs(science._consumer("vit"), vit_module)

    def test_plan_keeps_unregistered_science_held_and_binds_current_source(self):
        metadata = {"tier": "confirmatory", "cells": [{"cell_id": "6" * 64}]}
        with mock.patch.object(science, "task_contract", side_effect=self.task_reader):
            with mock.patch.dict(os.environ, host_environment(), clear=True):
                plan = science.build_plan(SOURCE, metadata, execute_frozen_replays=True)
                self.assertTrue(plan["execution_enabled"])
                self.assertEqual(plan["held_factorial_cells"][0]["status"], "held")
                science.validate_plan(plan)
                self.assertFalse(science.build_plan(SOURCE, metadata)["execution_enabled"])
            changed = copy.deepcopy(plan)
            changed["tasks"][0]["binding"]["parameters_sha256"] = "7" * 64
            with self.assertRaises(ValueError):
                science.validate_plan(changed)
            changed = copy.deepcopy(plan)
            changed["tasks"][0]["expected_outputs"] = []
            changed["payload_sha256"] = science.digest(
                {k: v for k, v in changed.items() if k != "payload_sha256"}
            )
            with self.assertRaisesRegex(ValueError, "source changed"):
                science.validate_plan(changed)
            for key, value in (
                ("execution_enabled", 1),
                ("arbitrary", "unexpected"),
                ("held_factorial_cells", plan["held_factorial_cells"] * 2),
                ("held_factorial_cells", [{**plan["held_factorial_cells"][0], "tier": "unknown"}]),
                ("orchestration_run_id", True),
                ("registered_family_count", 3),
                ("ready_family_count", 0),
                ("scope", "new_science"),
            ):
                changed = {**plan, key: value}
                changed["payload_sha256"] = science.digest(
                    {k: v for k, v in changed.items() if k != "payload_sha256"}
                )
                with self.subTest(key=key), self.assertRaises(ValueError):
                    science.validate_plan(changed, current=False)
            for event in ("push", "schedule"):
                with mock.patch.dict(
                    os.environ, {**host_environment(), "GITHUB_EVENT_NAME": event}, clear=True
                ):
                    self.assertFalse(
                        science.build_plan(SOURCE, metadata, execute_frozen_replays=True)[
                            "execution_enabled"
                        ]
                    )
            with mock.patch.dict(os.environ, {}, clear=True):
                disabled = science.build_plan(SOURCE, metadata)
                self.assertFalse(disabled["execution_enabled"])

    def test_closed_host_and_api_context(self):
        with mock.patch.dict(os.environ, host_environment(), clear=True):
            science.require_host(SOURCE)
            for key, bad in (
                ("GITHUB_EVENT_NAME", "pull_request"),
                ("GITHUB_EVENT_NAME", "push"),
                ("GITHUB_EVENT_NAME", "schedule"),
                ("RUNNER_ENVIRONMENT", "self-hosted"),
                ("GITHUB_REF", "refs/heads/other"),
                ("GITHUB_REPOSITORY_ID", "1"),
                ("GITHUB_WORKFLOW_REF", "other"),
            ):
                with mock.patch.dict(os.environ, {key: bad}):
                    self.assertFalse(science.host_context(SOURCE))
                    with self.assertRaises(ValueError):
                        science.require_host(SOURCE)
        with mock.patch.object(
            science.gate, "read_command", return_value='{"result":1}'
        ) as command:
            self.assertEqual(
                science.github_json("repos/" + science.gate.REPOSITORY + "/actions"), {"result": 1}
            )
            self.assertEqual(command.call_args.args[0][0:2], ["gh", "api"])
            with self.assertRaises(ValueError):
                science.github_json("repos/other/repository/actions")
        with mock.patch.object(science.gate, "read_command", return_value='{"x":1,"x":2}'):
            with self.assertRaises(ValueError):
                science.github_json("repos/" + science.gate.REPOSITORY + "/actions")
        with mock.patch.object(
            science.gate, "read_command", return_value="x" * (science.MAX_API + 1)
        ):
            with self.assertRaises(ValueError):
                science.github_json("repos/" + science.gate.REPOSITORY + "/actions")

    def test_exact_current_strict_wait_and_timeout(self):
        api = mock.Mock(
            side_effect=[
                {"total_count": 0, "workflow_runs": []},
                {"total_count": 1, "workflow_runs": [strict_run()]},
            ]
        )
        with (
            mock.patch.object(science.gate, "require_current_source") as current,
            mock.patch.object(science.time, "sleep") as pause,
        ):
            self.assertEqual(science.current_strict(SOURCE, api)["id"], 24)
            self.assertEqual(current.call_count, 3)
            pause.assert_called_once()
        with (
            mock.patch.object(science.gate, "require_current_source"),
            mock.patch.object(science.time, "monotonic", side_effect=[0, science.WAIT_SECONDS + 1]),
        ):
            with self.assertRaises(ValueError):
                science.current_strict(SOURCE, lambda _: {"total_count": 0, "workflow_runs": []})

    def test_provider_cannot_be_replaced_by_caller_success_or_changed_code(self):
        receipt = fixture_receipt(self.task)
        science.verify_provider_receipt(receipt, self.task, provider_api(self.task))
        pin = receipt["provider_artifact"]
        for change in [{"workflow_run_attempt": True}, {"size_bytes": float(pin["size_bytes"])}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                science.verify_provider_receipt(
                    receipt | {"provider_artifact": pin | change},
                    self.task,
                    provider_api(self.task),
                )
        for changes in (
            {"head_sha": "2" * 40},
            {"workflow_id": 1},
            {"path": ".github/workflows/other.yml"},
            {"event": "pull_request"},
            {"head_branch": "other"},
            {"run_attempt": 2},
            {"repository": {"id": 1, "full_name": science.gate.REPOSITORY}},
            {"status": "completed", "conclusion": "failure"},
            {"status": "unknown"},
            {"id": True},
            {"run_attempt": 0},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                science.verify_provider_receipt(
                    receipt, self.task, provider_api(self.task, fixed_run(**changes))
                )
        changed = copy.deepcopy(self.task)
        changed["software"]["files"] = {
            "scripts/changed.py": {"sha256": "a" * 64, "git_blob": "b" * 40}
        }
        with self.assertRaisesRegex(ValueError, "software source"):
            science.verify_software_source(changed, SOURCE, provider_api(self.task))
        with self.assertRaises(ValueError):
            science.verify_software_source(
                self.task,
                SOURCE,
                lambda endpoint: (
                    {"tree": {"sha": "5" * 40}}
                    if "/commits/" in endpoint
                    else {"truncated": True, "tree": []}
                ),
            )

    def test_receive_complete_original_families_from_fixed_provider(self):
        for receiver in science.CONSUMERS:
            task, payloads = fixture_task(receiver)
            with (
                self.subTest(receiver=receiver),
                tempfile.TemporaryDirectory() as tmp,
                mock.patch.object(science, "task_contract", return_value=task),
                mock.patch.object(
                    science.gold, "expected_outputs", return_value=task["expected_outputs"]
                ),
                mock.patch.object(science.vreq, "compare_outputs") as comparison,
            ):
                root = Path(tmp)
                archive = root / "archive.zip"
                values = archive_payloads(task, payloads)
                values[science.CONSUMERS[receiver]["result_dir"] + "/"] = b""
                write_archive(archive, values)
                metadata = artifact_metadata(receiver, archive)
                result = science.receive_archive(
                    archive,
                    task,
                    fixed_run(receiver),
                    "attempt-1",
                    root / "received",
                    provider_artifact=artifact_pin(metadata),
                    execution_origin="new_provider_run",
                    api=provider_api(task, artifact=metadata),
                )
                self.assertEqual(result["family"]["complete"], science.gold.CONSUMERS[receiver])
                self.assertTrue(result["fresh_numerical_execution"])
                self.assertFalse(result["scientific_admission"])
                comparison.assert_called_once()
                self.assertEqual(science.document(root / "received/receipt.json"), result)
                reused = science.receive_archive(
                    archive,
                    task,
                    fixed_run(receiver),
                    "attempt-2",
                    root / "existing-run",
                    provider_artifact=artifact_pin(metadata),
                    api=provider_api(task, artifact=metadata),
                )
                self.assertEqual(reused["status"], "cached")
                self.assertFalse(reused["fresh_numerical_execution"])
                self.assertEqual(reused["receiving_mode"], "existing_provider_run")
                with self.assertRaises(ValueError):
                    science.receive_archive(
                        archive,
                        task,
                        fixed_run(receiver),
                        "attempt-2",
                        root / "received",
                        provider_artifact=artifact_pin(metadata),
                    )

    def test_receiving_rejects_partial_forged_or_changed_execution_before_acceptance(self):
        config = science.CONSUMERS["vit"]
        base = archive_payloads(self.task, self.payloads)
        execution_name = config["result_dir"] + "/execution.json"
        variants = []
        for name, change in (
            ("status", "failed"),
            ("source_revision", "2" * 40),
            ("github_run_id", "999"),
            ("hub_revision", "b" * 40),
            ("n1_revision", "b" * 40),
            ("python", "3.13"),
            ("outputs", self.task["expected_outputs"][:-1]),
            ("inputs", []),
            ("exit_code", 1),
            ("protocol_sha256", "e" * 64),
        ):
            document = json.loads(base[execution_name])
            document[name] = change
            variants.append({**base, execution_name: science.ep.canonical(document)})
        variants.extend(
            [
                {name: raw for name, raw in base.items() if name != execution_name},
                {**base, "arbitrary.py": b"pass"},
                {**base, "../escape": b"x"},
                {**base, "unregistered/": b""},
                {
                    **base,
                    config["gate_file"]: b'{"status":"failed","source_revision":"'
                    + SOURCE.encode()
                    + b'"}',
                },
                {**base, config["qualification_file"]: b'{"status":"failed","lane":"vit"}'},
                {**base, config["result_dir"] + "/receipt.json": b"changed"},
            ]
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science, "task_contract", return_value=self.task),
            mock.patch.object(
                science.gold, "expected_outputs", return_value=self.task["expected_outputs"]
            ),
        ):
            root = Path(tmp)
            for number, values in enumerate(variants):
                archive, destination = root / f"{number}.zip", root / f"received-{number}"
                write_archive(archive, values)
                with self.subTest(number=number), self.assertRaises((ValueError, KeyError)):
                    science.receive_archive(
                        archive,
                        self.task,
                        fixed_run(),
                        "attempt-1",
                        destination,
                        provider_artifact=artifact_pin(artifact_metadata("vit", archive)),
                        api=provider_api(self.task, artifact=artifact_metadata("vit", archive)),
                    )
                self.assertFalse((destination / "receipt.json").exists())
            linked = root / "linked.zip"
            with zipfile.ZipFile(linked, "w") as archive:
                entry = zipfile.ZipInfo(config["result_dir"] + "/receipt.json")
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(entry, "outside")
            with self.assertRaises(ValueError):
                science.receive_archive(
                    linked,
                    self.task,
                    fixed_run(),
                    "attempt-1",
                    root / "link",
                    provider_artifact=artifact_pin(artifact_metadata("vit", linked)),
                    api=provider_api(self.task),
                )

    def test_artifact_download_uses_closed_name_inventory_and_provider_digest(self):
        raw = b"synthetic-archive"
        artifact = artifact_metadata(
            size_in_bytes=len(raw), digest="sha256:" + science.ep.digest(raw)
        )

        def download(source, destination):
            self.assertEqual(source["artifact_id"], 33)
            self.assertEqual(source["head_revision"], SOURCE)
            self.assertEqual(source["run_id"], 23)
            destination.write_bytes(raw)

        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science, "_download_registered_artifact", side_effect=download),
        ):
            root = Path(tmp)

            def api(endpoint):
                return (
                    fixed_run()
                    if "/attempts/" in endpoint
                    else {"total_count": 1, "artifacts": [artifact]}
                )

            science.download_artifact(fixed_run(), "vit", root / "good.zip", api)
            self.assertEqual((root / "good.zip").read_bytes(), raw)
            for number, values in enumerate(
                (
                    {"total_count": 2, "artifacts": [artifact]},
                    {"total_count": 0, "artifacts": []},
                    {"total_count": 1, "artifacts": [{**artifact, "expired": True}]},
                    {"total_count": 1, "artifacts": [{**artifact, "digest": "sha256:" + "f" * 64}]},
                )
            ):
                with self.assertRaises(ValueError):
                    science.download_artifact(
                        fixed_run(),
                        "vit",
                        root / f"bad-{number}.zip",
                        lambda endpoint, values=values: (
                            fixed_run() if "/attempts/" in endpoint else values
                        ),
                    )

    def test_artifact_identity_cannot_infer_a_new_attempt_from_an_old_run_artifact(self):
        metadata = artifact_metadata()
        identity = science.artifact_identity(metadata, fixed_run(), "vit")
        self.assertEqual(identity, artifact_pin(metadata))
        reused_attempt = fixed_run(
            run_attempt=2, run_started_at="2026-12-19T02:30:00Z", updated_at="2026-12-19T03:00:00Z"
        )
        with self.assertRaisesRegex(ValueError, "selected provider attempt"):
            science.artifact_identity(metadata, reused_attempt, "vit")
        for mutation in (
            {"expired": True},
            {"expired": 0},
            {"created_at": "2026-12-19T00:00:00Z"},
            {"created_at": "2026-12-19T03:00:00Z"},
            {"created_at": "2026-12-19T01:30:00"},
            {"id": True},
            {"digest": "invalid"},
            {"name": "wrong"},
            {"workflow_run": {**metadata["workflow_run"], "head_sha": "a" * 40}},
        ):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                science.artifact_identity({**metadata, **mutation}, fixed_run(), "vit")
        receipt = fixture_receipt(self.task)
        with self.assertRaises(ValueError):
            science.verify_provider_receipt(
                {**receipt, "artifact_archive_sha256": "8" * 64}, self.task, provider_api(self.task)
            )
        with self.assertRaises(ValueError):
            science.verify_provider_receipt(
                receipt,
                self.task,
                provider_api(
                    self.task, artifact={**metadata, "created_at": "2026-12-19T01:40:00Z"}
                ),
            )
        with self.assertRaises(ValueError):
            science.verify_provider_receipt(
                {**receipt, "strict_run_id": True}, self.task, provider_api(self.task)
            )

    def test_archive_transfer_reuses_existing_streaming_receiver(self):
        receiver = SimpleNamespace(download_artifact=mock.Mock(), Artifact=dict)
        with mock.patch.dict(sys.modules, {"publish_limma_replay_evidence": receiver}):
            source = {"artifact_id": 33}
            science._download_registered_artifact(source, Path("not-created.zip"))
            receiver.download_artifact.assert_called_once_with(source, Path("not-created.zip"))

    def test_run_inventory_is_complete_and_closed(self):
        task = self.task
        runs = science._matching_runs(
            task, SOURCE, lambda _: {"total_count": 1, "workflow_runs": [fixed_run()]}
        )
        self.assertEqual(runs[0]["id"], 23)
        with self.assertRaises(ValueError):
            science._matching_runs(
                task, SOURCE, lambda _: {"total_count": 2, "workflow_runs": [fixed_run()]}
            )

    def test_untrusted_and_unqualified_plans_never_dispatch(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science, "task_contract", side_effect=self.task_reader),
            mock.patch.object(science, "current_strict") as strict,
            mock.patch.object(science.gate, "read_command") as commands,
        ):
            root = Path(tmp)
            disabled = fixture_plan(self.tasks, execution_enabled=False)
            received = science.execute_task(disabled, "vit", "attempt-1", root / "disabled")
            self.assertEqual(received["status"], "held")
            strict.assert_not_called()
            commands.assert_not_called()
            with self.assertRaises(ValueError):
                science.execute_task(disabled, "arbitrary", "attempt-1", root / "arbitrary")
            with self.assertRaises(ValueError):
                science.execute_task(disabled, "vit", "attempt-1", root / "disabled")

    def test_cache_hit_skips_dispatch_and_current_gate_failure_is_retained(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science, "task_contract", side_effect=self.task_reader),
            mock.patch.object(science, "require_host"),
            mock.patch.object(science, "current_strict"),
            mock.patch.object(science, "restore_cached_attempt", return_value={"status": "cached"}),
            mock.patch.object(science, "_matching_runs") as runs,
        ):
            root = Path(tmp)
            self.assertEqual(
                science.execute_task(self.plan, "vit", "attempt-1", root / "cached")["status"],
                "cached",
            )
            runs.assert_not_called()
            with mock.patch.object(
                science, "current_strict", side_effect=ValueError("source moved")
            ):
                receipt = science.execute_task(self.plan, "vit", "attempt-2", root / "failed")
            self.assertEqual(receipt["status"], "failed")
            self.assertEqual(science.document(root / "failed/receipt.json")["family"]["failed"], 3)

    def test_expired_provider_yields_to_active_replacement_but_missing_evidence_stays_held(self):
        prior = fixed_run()
        replacement = fixed_run(id=21, status="in_progress", conclusion=None)
        expired = artifact_metadata(expired=True)
        api = mock.Mock(return_value={"total_count": 1, "artifacts": [expired]})
        self.assertIs(science.reusable_run([replacement, prior], "vit", api), replacement)
        self.assertIsNone(science.reusable_run([prior], "vit", api))
        for entries in ([], [expired, expired], [{**expired, "expired": 1}]):
            api.return_value = {"total_count": len(entries), "artifacts": entries}
            with self.assertRaises(ValueError):
                science.reusable_run([prior], "vit", api)

    def test_dispatch_and_existing_run_receiving_keep_fixed_public_entrypoint(self):
        for existing in (False, True):
            with (
                self.subTest(existing=existing),
                tempfile.TemporaryDirectory() as tmp,
                mock.patch.object(science, "task_contract", side_effect=self.task_reader),
                mock.patch.object(science, "require_host"),
                mock.patch.object(science, "current_strict"),
                mock.patch.object(science, "restore_cached_attempt", return_value=None),
                mock.patch.object(science.gate, "require_current_source"),
                mock.patch.object(science.gate, "read_command", return_value="") as dispatch,
                mock.patch.object(science.time, "sleep"),
                mock.patch.object(science, "download_artifact") as downloaded,
                mock.patch.object(
                    science, "receive_archive", return_value={"status": "passed"}
                ) as receiver,
                mock.patch.object(
                    science,
                    "_matching_runs",
                    side_effect=[[fixed_run()]] if existing else [[], [fixed_run()]],
                ),
            ):
                result = science.execute_task(
                    self.plan,
                    "vit",
                    "attempt-1",
                    Path(tmp) / "result",
                    api=lambda url: (
                        {"total_count": 1, "artifacts": [artifact_metadata()]}
                        if "artifacts?" in url
                        else fixed_run()
                    ),
                )
                self.assertEqual(result["status"], "passed")
                downloaded.assert_called_once()
                receiver.assert_called_once()
                self.assertEqual(
                    receiver.call_args.kwargs["execution_origin"],
                    "existing_provider_run" if existing else "new_provider_run",
                )
                if existing:
                    dispatch.assert_not_called()
                else:
                    command = dispatch.call_args.args[0]
                    self.assertEqual(command[0:4], ["gh", "api", "--method", "POST"])
                    self.assertEqual(command[-2:], ["-f", "ref=main"])
                    self.assertIn("/venomics-vit-results.yml/dispatches", command[4])

    def test_failed_ambiguous_and_timed_out_runs_reconcile_as_failures(self):
        variants = (
            ([fixed_run(conclusion="failure")], []),
            ([], [fixed_run(), fixed_run(id=29)]),
            ([], []),
        )
        for number, (prior, later) in enumerate(variants):
            with (
                self.subTest(number=number),
                tempfile.TemporaryDirectory() as tmp,
                mock.patch.object(science, "task_contract", side_effect=self.task_reader),
                mock.patch.object(science, "require_host"),
                mock.patch.object(science, "current_strict"),
                mock.patch.object(science, "restore_cached_attempt", return_value=None),
                mock.patch.object(science.gate, "require_current_source"),
                mock.patch.object(science.gate, "read_command", return_value=""),
                mock.patch.object(science, "_matching_runs", side_effect=[prior, later]),
                mock.patch.object(
                    science.time, "monotonic", side_effect=[0, science.WAIT_SECONDS + 1]
                ),
            ):
                receipt = science.execute_task(
                    self.plan,
                    "vit",
                    "attempt-1",
                    Path(tmp) / "attempt",
                    api=lambda _: fixed_run(conclusion="failure"),
                )
                self.assertEqual(receipt["status"], "failed")
                self.assertFalse(receipt["fresh_numerical_execution"])

    def test_active_run_waits_and_failed_provider_identity_is_retained(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science, "task_contract", side_effect=self.task_reader),
            mock.patch.object(science, "require_host"),
            mock.patch.object(science, "current_strict"),
            mock.patch.object(science, "restore_cached_attempt", return_value=None),
            mock.patch.object(science.gate, "require_current_source"),
            mock.patch.object(science.time, "sleep") as pause,
            mock.patch.object(
                science,
                "_matching_runs",
                return_value=[fixed_run(status="in_progress", conclusion=None)],
            ),
        ):
            api = mock.Mock(
                side_effect=[
                    fixed_run(status="in_progress", conclusion=None),
                    fixed_run(conclusion="failure"),
                ]
            )
            receipt = science.execute_task(
                self.plan, "vit", "attempt-1", Path(tmp) / "failed", api=api
            )
            self.assertEqual(receipt["workflow_run_id"], 23)
            self.assertEqual(receipt["status"], "failed")
            pause.assert_called_once()

    def test_immutable_cache_requires_complete_current_family_and_real_provider(self):
        pa, pq = arrow_boundary_double()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science.gold, "arrow_libraries", return_value=(pa, pq)),
            mock.patch.object(
                science.gold, "expected_outputs", return_value=self.task["expected_outputs"]
            ),
        ):
            root = Path(tmp)
            family = root / "family"
            write_family(family, self.payloads)
            export = root / "export"
            receipt = fixture_receipt(self.task)
            science.gold.write_export(
                fixture_plan([self.task], execution_enabled=True),
                [{"receipt": receipt, "family_dir": family}],
                export,
            )
            received = science.cached_attempt(
                self.task, export, "attempt-2", api=provider_api(self.task)
            )
            self.assertIsNotNone(received)
            self.assertEqual(received["receipt"]["status"], "cached")
            self.assertFalse(received["receipt"]["fresh_numerical_execution"])
            self.assertEqual(
                received["receipt"]["cache_source"]["content_id"],
                science.document(export / "output-manifest.json")["content_id"],
            )
            altered = copy.deepcopy(self.task)
            altered["binding"]["parameters_sha256"] = "f" * 64
            altered["cell_id"] = science.digest(altered["binding"])
            self.assertIsNone(
                science.cached_attempt(altered, export, "attempt-3", api=provider_api(altered))
            )
            with self.assertRaises(ValueError):
                science.cached_attempt(
                    self.task,
                    export,
                    "attempt-3",
                    api=provider_api(self.task, fixed_run(conclusion="failure")),
                )

    def test_remote_cache_readback_handles_sdk_links_and_complete_immutable_inventory(self):
        pa, pq = arrow_boundary_double()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science.gold, "arrow_libraries", return_value=(pa, pq)),
            mock.patch.object(
                science.gold, "expected_outputs", return_value=self.task["expected_outputs"]
            ),
        ):
            root = Path(tmp)
            family = root / "family"
            write_family(family, self.payloads)
            export = root / "export"
            manifest = science.gold.write_export(
                fixture_plan([self.task], execution_enabled=True),
                [
                    {"receipt": fixture_receipt(self.task), "family_dir": family},
                ],
                export,
            )
            prefix = science.gold.PREFIX + manifest["content_id"]
            downloads = []

            def download(repo, name, revision):
                self.assertEqual((repo, revision), (science.ep.HUB_REPOSITORY, "a" * 40))
                self.assertTrue(name.startswith(prefix + "/"))
                relative = name.removeprefix(prefix + "/")
                link = root / "sdk" / relative
                link.parent.mkdir(parents=True, exist_ok=True)
                if not link.exists():
                    link.symlink_to(export / relative)
                downloads.append(name)
                return link

            publisher = SimpleNamespace(public_download=download)

            def metadata(_repo, paths, **_kwargs):
                if paths == [science.gold.PREFIX.rstrip("/")]:
                    return [SimpleNamespace(path=paths[0])]
                return [
                    SimpleNamespace(
                        path=name, size=(export / name.removeprefix(prefix + "/")).stat().st_size
                    )
                    for name in paths
                ]

            hub = SimpleNamespace(
                repo_info=lambda *args, **kwargs: SimpleNamespace(private=False, sha="a" * 40),
                get_paths_info=metadata,
                list_repo_tree=lambda *args, **kwargs: [
                    SimpleNamespace(path=prefix + "/output-manifest.json")
                ],
            )
            remote = root / "remote"
            self.assertEqual(
                science.receive_remote_export(
                    "a" * 40, prefix, remote, publisher=publisher, hub=hub
                ),
                manifest,
            )
            self.assertEqual(len(downloads), len(manifest["objects"]) + 1)
            with self.assertRaises(ValueError):
                science.receive_remote_export(
                    "a" * 40, "other/" + "b" * 64, root / "other", publisher=publisher, hub=hub
                )
            with self.assertRaises(ValueError):
                science.receive_remote_export(
                    "a" * 40, prefix, remote, publisher=publisher, hub=hub
                )
            with mock.patch("huggingface_hub.HfApi", return_value=hub) as actual_client:
                science.receive_remote_export(
                    "a" * 40, prefix, root / "default-remote", publisher=publisher
                )
                actual_client.assert_called_once_with(token=False)
            restored = science.restore_cached_attempt(
                self.task,
                "attempt-3",
                root / "restored",
                publisher=publisher,
                hub=hub,
                api=provider_api(self.task),
            )
            self.assertEqual(restored["status"], "cached")
            self.assertEqual(restored["cache_source"]["revision"], "a" * 40)
            self.assertFalse(restored["fresh_numerical_execution"])
            no_match = copy.deepcopy(self.task)
            no_match["cell_id"] = "9" * 64
            self.assertIsNone(
                science.restore_cached_attempt(
                    no_match,
                    "attempt-4",
                    root / "miss",
                    publisher=publisher,
                    hub=hub,
                )
            )
            hub.get_paths_info = lambda *args, **kwargs: []
            self.assertIsNone(
                science.restore_cached_attempt(
                    self.task, "attempt-4", root / "absent", publisher=publisher, hub=hub
                )
            )
            with (
                mock.patch.dict(sys.modules, {"publisher": SimpleNamespace()}),
                mock.patch("huggingface_hub.HfApi", return_value=hub) as actual_client,
            ):
                self.assertIsNone(
                    science.restore_cached_attempt(self.task, "attempt-4", root / "default")
                )
                actual_client.assert_called_once_with(token=False)
            hub.repo_info = lambda *args, **kwargs: SimpleNamespace(private=True, sha="a" * 40)
            with self.assertRaises(ValueError):
                science.restore_cached_attempt(
                    self.task, "attempt-4", root / "private", publisher=publisher, hub=hub
                )

    def test_public_metadata_bounds_precede_sdk_download_and_hash_checks_follow_it(self):
        name = science.gold.PREFIX + "a" * 64 + "/results_index.parquet"
        publisher = SimpleNamespace(public_download=mock.Mock())
        hub = SimpleNamespace(get_paths_info=mock.Mock())
        cases = (
            [],
            [SimpleNamespace(path=name, size=science.gold.MAX_INDEX_BYTES + 1)],
            [SimpleNamespace(path=name, size=0)],
            [SimpleNamespace(path="other", size=5)],
            [SimpleNamespace(path=name, size=5)] * 2,
        )
        for entries in cases:
            hub.get_paths_info.return_value = entries
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                science.public_object(
                    publisher, hub, "a" * 40, name, limit=science.gold.MAX_INDEX_BYTES
                )
            publisher.public_download.assert_not_called()
        hub.get_paths_info.return_value = [SimpleNamespace(path=name, size=5)]
        with self.assertRaises(ValueError):
            science.public_object(
                publisher,
                hub,
                "a" * 40,
                name,
                limit=64,
                pin={"size_bytes": 4, "sha256": "b" * 64},
            )
        publisher.public_download.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache"
            path.write_bytes(b"wrong")
            publisher.public_download.return_value = path
            with self.assertRaises(ValueError):
                science.public_object(
                    publisher,
                    hub,
                    "a" * 40,
                    name,
                    limit=64,
                    pin={"size_bytes": 5, "sha256": "b" * 64},
                )
            self.assertEqual(publisher.public_download.call_count, 1)
            path.write_bytes(b"size changed")
            with self.assertRaises(ValueError):
                science.public_object(publisher, hub, "a" * 40, name, limit=64)

    def test_reconcile_retains_missing_failed_retries_and_full_families(self):
        pa, pq = arrow_boundary_double()

        def expected(receiver, _root=science.ROOT):
            return self.task_reader(receiver)["expected_outputs"]

        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science.gold, "arrow_libraries", return_value=(pa, pq)),
            mock.patch.object(science, "task_contract", side_effect=self.task_reader),
            mock.patch.object(science.gold, "expected_outputs", side_effect=expected),
        ):
            root = Path(tmp)
            incomplete = science.reconcile(self.plan, [], root / "missing")
            self.assertEqual(incomplete["status"], "incomplete")
            self.assertEqual(incomplete["counts"]["missing"], 2)
            held = science.reconcile(fixture_plan(self.tasks), [], root / "held")
            self.assertEqual(held["status"], "complete")
            self.assertEqual(held["counts"]["held"], 2)
            attempts = []
            for task in self.tasks:
                for number, state in enumerate(("failed", "passed")):
                    directory = root / (task["consumer"] + str(number))
                    directory.mkdir()
                    receipt = fixture_receipt(task, state, "attempt-" + str(number))
                    science.save(directory / "receipt.json", receipt)
                    if state == "passed":
                        write_family(directory / "family", fixture_task(task["consumer"])[1])
                    attempts.append(directory)
            result = science.reconcile(self.plan, attempts, root / "complete")
            self.assertEqual(result["status"], "complete")
            self.assertEqual(result["counts"]["failed"], 2)
            self.assertEqual(result["counts"]["passed"], 2)
            retry = root / "retry"
            retry.mkdir()
            science.save(retry / "receipt.json", fixture_receipt(self.task, "passed", "retry"))
            write_family(retry / "family", self.payloads)
            retried = science.reconcile(self.plan, [*attempts, retry], root / "retried")
            self.assertEqual(retried["counts"]["passed"], 3)
            self.assertEqual(retried["fresh_numerical_families"], 2)
            with self.assertRaisesRegex(ValueError, "disabled"):
                science.reconcile(fixture_plan(self.tasks), attempts, root / "disabled")
            with self.assertRaises(ValueError):
                science.reconcile(self.plan, [attempts[0], attempts[0]], root / "duplicate")

    def test_publisher_verifier_counts_every_success_and_checks_each_unique_provider(self):
        pa, pq = arrow_boundary_double()
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(science.gold, "arrow_libraries", return_value=(pa, pq)),
            mock.patch.object(science, "task_contract", side_effect=self.task_reader),
            mock.patch.object(
                science.gold, "expected_outputs", return_value=self.task["expected_outputs"]
            ),
        ):
            root = Path(tmp)
            family = root / "family"
            write_family(family, self.payloads)
            attempts = [
                {
                    "receipt": fixture_receipt(self.task, "passed", "attempt-1"),
                    "family_dir": family,
                },
                {
                    "receipt": fixture_receipt(self.task, "cached", "attempt-2"),
                    "family_dir": family,
                },
                {
                    "receipt": fixture_receipt(self.tasks[0], "held", "attempt-3"),
                    "family_dir": None,
                },
            ]
            export = root / "export"
            manifest = science.gold.write_export(self.plan, attempts, export)
            with mock.patch.object(science, "verify_provider_receipt") as provider:
                result = science.verify_export_providers(export, manifest)
                self.assertEqual(result["actual_provider_receipts_verified"], 2)
                self.assertEqual(result["unique_provider_runs_verified"], 1)
                self.assertFalse(result["cache_authority"])
                provider.assert_called_once()
            attempts[1]["receipt"]["artifact_archive_sha256"] = "a" * 64
            with self.assertRaisesRegex(ValueError, "archive hash"):
                science.gold.write_export(self.plan, attempts, root / "conflicting-provider")
            with self.assertRaises(ValueError):
                science.verify_export_providers(export, {**manifest, "content_id": "b" * 64})

    def test_cli_plan_run_and_reconciliation_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            metadata = root / "metadata.json"
            science.save(metadata, {"cells": [], "tier": "exploratory"})
            plan_path = root / "plan.json"
            with mock.patch.object(science, "build_plan", return_value=self.plan):
                self.assertEqual(
                    science.main(
                        [
                            "plan",
                            "--metadata-plan",
                            str(metadata),
                            "--source-revision",
                            SOURCE,
                            "--out",
                            str(plan_path),
                        ]
                    ),
                    0,
                )
            with mock.patch.object(science, "execute_task", return_value={"status": "failed"}):
                self.assertEqual(
                    science.main(
                        [
                            "run",
                            "--plan",
                            str(plan_path),
                            "--consumer",
                            "vit",
                            "--attempt-id",
                            "attempt-1",
                            "--out",
                            str(root / "attempt"),
                        ]
                    ),
                    1,
                )
            with mock.patch.object(science, "reconcile", return_value={"status": "incomplete"}):
                self.assertEqual(
                    science.main(
                        [
                            "reconcile",
                            "--plan",
                            str(plan_path),
                            "--out",
                            str(root / "gold"),
                            "--attempt-dir",
                            str(root / "attempt"),
                            "--receipt",
                            str(root / "summary.json"),
                        ]
                    ),
                    1,
                )
            self.assertEqual(science.document(root / "summary.json"), {"status": "incomplete"})
