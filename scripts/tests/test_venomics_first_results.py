"""Synthetic trust-boundary checks; no real source outcomes are calculated."""

import importlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [
    str(Path(__file__).resolve().parents[1]),
    str(Path(__file__).resolve().parents[2] / "tools/hf-release"),
]
subject = importlib.import_module("venomics_first_results")


class FrozenConsumerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "source"
        self.root.mkdir()
        # Unit fixtures have their own exact freeze identity; real repository
        # admission and replay are exercised without these mocks in the integration suite.
        self.enterContext(patch.dict(subject.requalification.ORIGINAL_FREEZES))
        self.enterContext(
            patch.object(
                subject.requalification, "compare_outputs", return_value={"synthetic": True}
            )
        )
        self.work = self.base / "inputs"
        self.out = self.base / "aggregate"
        self.raw = b"invented input\n"
        self.cached = self.base / "cached"
        self.cached.write_bytes(self.raw)
        self.freeze = {
            "schema_version": 1,
            "status": "frozen_reviewed",
            "n1_revision": "1" * 40,
            "hub_revision": subject.HUB_REVISION,
            "protocols": {},
            "code_and_evidence": {},
            "manifests": {},
            "independent_reviews": [subject.ANALYSIS + "/reviews/independent.json"],
        }
        for stream, manifest in subject.SOURCES.items():
            objects = []
            for n in range({"v01": 13, "bothrops": 4, "t06": 3}[stream]):
                prefix = {
                    "v01": "bronze/toxinology/example/",
                    "bothrops": "bronze/venomics/bothrops-pairs/",
                    "t06": "bronze/geo/GSE287744/",
                }[stream]
                objects.append(
                    {
                        "kind": "external_source",
                        "path_in_repo": prefix + f"{n}.txt",
                        "cache_path": f"sources/v01/{n}.txt",
                        "size_bytes": len(self.raw),
                        "sha256": subject.digest(self.raw),
                    }
                )
            objects.append({"kind": "metadata", "path_in_repo": "NOTICE.md"})
            if stream != "v01":
                objects.append(
                    {"kind": "external_source", "path_in_repo": "bronze/unselected/source.txt"}
                )
            raw = json.dumps({"objects": objects}).encode()
            self.put(manifest, raw)
            self.freeze["manifests"][stream] = subject.digest(raw)
            name = subject.ANALYSIS + f"/{stream}/n1.json"
            self.put(name, b'{"invented":true}')
            self.freeze["protocols"][stream] = subject.digest(b'{"invented":true}')
        for name in subject.REQUIRED_CODE:
            self.put(name, b"qualified invented code")
            self.freeze["code_and_evidence"][name] = subject.digest(b"qualified invented code")
        for name in self.freeze["independent_reviews"]:
            raw = b'{"decision":"accepted_before_execution"}'
            self.put(name, raw)
            self.freeze["code_and_evidence"][name] = subject.digest(raw)
        self.save_freeze()

    def put(self, name, raw):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    def save_freeze(self):
        raw = json.dumps(self.freeze).encode()
        self.put(subject.ANALYSIS + "/freeze.json", raw)
        subject.requalification.ORIGINAL_FREEZES["first-results"] = subject.digest(raw)

    def git(self, command, **_kwargs):
        if command[1] == "show":
            return (self.root / command[2].split(":", 1)[1]).read_bytes()
        return "2" * 40 + "\n"

    def test_exact_freeze_and_fixed_input_family(self):
        with patch.object(subject.subprocess, "check_output", side_effect=self.git):
            self.assertEqual(subject.read_freeze(self.root), self.freeze)
        rows = subject.selected_sources(self.root)
        self.assertEqual(len(rows), 20)
        self.assertEqual(sum(r["stream"] == "bothrops" for r in rows), 4)
        self.assertFalse(any("unselected" in r["path_in_repo"] for r in rows))

    def test_path_traversal_and_symlink_rejected(self):
        for name in ("../escape", "/absolute", "a//b", "a/./b", "a/../b", "bad name"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                subject.checked_path(self.root, name)
        (self.root / "linked").symlink_to(self.cached)
        with self.assertRaises(ValueError):
            subject.checked_path(self.root, "linked")

    def test_incomplete_or_unfrozen_contract_rejected(self):
        changes = [
            ("status", "draft"),
            ("schema_version", 2),
            ("n1_revision", "main"),
            ("n1_revision", None),
            ("protocols", {}),
            ("code_and_evidence", {}),
            ("independent_reviews", []),
            ("independent_reviews", ["unbound.json"]),
            ("hub_revision", "main"),
        ]
        for key, value in changes:
            with self.subTest(key=key, value=value):
                original = self.freeze[key]
                self.freeze[key] = value
                self.save_freeze()
                with patch.object(subject.subprocess, "check_output", side_effect=self.git):
                    with self.assertRaises(ValueError):
                        subject.read_freeze(self.root)
                self.freeze[key] = original
        self.save_freeze()

    def test_mutated_protocol_history_code_review_and_manifest_rejected(self):
        with patch.object(subject.subprocess, "check_output", return_value=b"different history"):
            with self.assertRaisesRegex(ValueError, "N1 changed"):
                subject.read_freeze(self.root)
        cases = [
            subject.CONSUMERS["v01"],
            subject.SOURCES["v01"],
            self.freeze["independent_reviews"][0],
        ]
        for name in cases:
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(b"changed")
                with patch.object(subject.subprocess, "check_output", side_effect=self.git):
                    with self.assertRaises(ValueError):
                        subject.read_freeze(self.root)
                path.write_bytes(original)
        review = self.freeze["independent_reviews"][0]
        raw = b'{"decision":"held"}'
        self.put(review, raw)
        self.freeze["code_and_evidence"][review] = subject.digest(raw)
        self.save_freeze()
        with patch.object(subject.subprocess, "check_output", side_effect=self.git):
            with self.assertRaisesRegex(ValueError, "not admitted"):
                subject.read_freeze(self.root)

    def test_missing_or_duplicate_selected_inputs_rejected(self):
        path = self.root / subject.SOURCES["v01"]
        original = json.loads(path.read_bytes())
        for objects in (original["objects"][1:], [original["objects"][0]] * 13):
            path.write_text(json.dumps({"objects": objects}))
            with self.assertRaisesRegex(ValueError, "selection"):
                subject.selected_sources(self.root)

    def test_remote_bytes_verified_and_only_selected_stream_received(self):
        with patch.object(
            subject.publisher, "public_download", return_value=self.cached
        ) as download:
            rows = subject.receive(self.root, self.work, "bothrops")
        self.assertEqual(len(rows), 4)
        self.assertEqual(download.call_count, 4)
        self.assertEqual(len(list(self.work.rglob("*.txt"))), 4)
        with self.assertRaisesRegex(ValueError, "unregistered"):
            subject.receive(self.root, self.work, "unlisted")
        self.cached.write_bytes(self.raw + b"tampered")
        with patch.object(subject.publisher, "public_download", return_value=self.cached):
            with self.assertRaisesRegex(ValueError, "readback"):
                subject.receive(self.root, self.work, "v01")

    def test_commands_are_fixed_and_cannot_request_private_outputs(self):
        self.freeze["commands"] = ["malicious command ignored"]
        commands = subject.consumer_commands(self.root, self.work, self.out, self.freeze)
        self.assertEqual(
            [c[1] for c in commands], [str(self.root / p) for p in subject.CONSUMERS.values()]
        )
        self.assertEqual(len(commands), 3)
        self.assertFalse(
            any("private" in part or "malicious" in part for c in commands for part in c)
        )

    def execute_mock(self, command, **_kwargs):
        stream = next(
            k for k, name in subject.CONSUMERS.items() if command[1] == str(self.root / name)
        )
        folder = self.out / stream
        if stream == "t06":
            folder.mkdir()
            for name in ("receipt.json", "feature-response.csv", "excluded-features.csv"):
                (folder / name).write_text('{"invented":true}')
        else:
            self.assertTrue(folder.is_dir(), "file-output parent must already exist")
            (folder / "results.json").write_text('{"invented":true}')
        return subprocess.CompletedProcess(command, 0)

    def test_success_inventory_contains_only_aggregates_and_resource_evidence(self):
        with (
            patch.object(subject.subprocess, "check_output", side_effect=self.git),
            patch.object(subject.publisher, "public_download", return_value=self.cached),
            patch.object(subject.subprocess, "run", side_effect=self.execute_mock),
        ):
            receipt = subject.run(self.root, self.work, self.out)
        self.assertEqual(receipt["status"], "executed_pending_N2")
        self.assertEqual(len(receipt["outputs"]), 5)
        self.assertEqual(len(receipt["inputs"]), 20)
        self.assertEqual(len(receipt["commands"]), 3)
        self.assertFalse(receipt["participant_labelled_outputs"])
        self.assertEqual(json.loads((self.out / "execution.json").read_bytes()), receipt)
        validated = self.out.with_name(self.out.name + "-validated")
        self.assertEqual(
            {p.relative_to(validated).as_posix() for p in validated.rglob("*") if p.is_file()},
            subject.PUBLIC_OUTPUTS | {"execution.json"},
        )

    def test_failure_retained_and_independent_streams_continue(self):
        commands = []

        def execute(command, **kwargs):
            commands.append(command)
            if command[1] == str(self.root / subject.CONSUMERS["v01"]):
                return subprocess.CompletedProcess(command, 2)
            return self.execute_mock(command, **kwargs)

        with (
            patch.object(subject.subprocess, "check_output", side_effect=self.git),
            patch.object(subject.publisher, "public_download", return_value=self.cached),
            patch.object(subject.subprocess, "run", side_effect=execute),
        ):
            with self.assertRaisesRegex(ValueError, "all streams attempted"):
                subject.run(self.root, self.work, self.out)
        receipt = json.loads((self.out / "execution.json").read_bytes())
        self.assertEqual(len(commands), 3)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual([f["stream"] for f in receipt["failures"]], ["v01"])
        self.assertEqual(len(receipt["outputs"]), 4)

    def test_provider_error_is_scoped_and_never_leaves_running_receipt(self):
        class ProviderFailure(Exception):
            pass

        def download(_repo, name, _revision):
            if name.startswith("bronze/toxinology"):
                raise ProviderFailure("provider response must not be copied")
            return self.cached

        with (
            patch.object(subject.subprocess, "check_output", side_effect=self.git),
            patch.object(subject.publisher, "public_download", side_effect=download),
            patch.object(subject.subprocess, "run", side_effect=self.execute_mock),
        ):
            with self.assertRaises(ValueError):
                subject.run(self.root, self.work, self.out)
        raw = (self.out / "execution.json").read_text()
        receipt = json.loads(raw)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual([r["stream"] for r in receipt["commands"]], ["bothrops", "t06"])
        self.assertNotIn("provider response must not be copied", raw)

    def test_unexpected_and_linked_outputs_rejected(self):
        self.out.mkdir()
        self.assertEqual(subject.output_inventory(self.out, False), [])
        with self.assertRaisesRegex(ValueError, "allowlist"):
            subject.output_inventory(self.out, True)
        extra = self.out / "labelled-person-table.csv"
        extra.write_text("not allowed")
        with self.assertRaisesRegex(ValueError, "allowlist"):
            subject.output_inventory(self.out, False)
        extra.unlink()
        extra.symlink_to(self.cached)
        with self.assertRaisesRegex(ValueError, "linked"):
            subject.output_inventory(self.out, False)

    def test_unexpected_runtime_output_retains_failed_closed_inventory(self):
        def execute(command, **kwargs):
            completed = self.execute_mock(command, **kwargs)
            (self.out / "unexpected.csv").write_text("not admitted")
            return completed

        with (
            patch.object(subject.subprocess, "check_output", side_effect=self.git),
            patch.object(subject.publisher, "public_download", return_value=self.cached),
            patch.object(subject.subprocess, "run", side_effect=execute),
        ):
            with self.assertRaisesRegex(ValueError, "allowlist"):
                subject.run(self.root, self.work, self.out)
        receipt = json.loads((self.out / "execution.json").read_bytes())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["outputs"], [])
        self.assertTrue(receipt["output_inventory_error"])
        validated = self.out.with_name(self.out.name + "-validated")
        self.assertEqual([p.name for p in validated.iterdir()], ["execution.json"])

    def gate_environment(self):
        return {
            "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
            "GITHUB_REPOSITORY_ID": "1467227964",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": "2" * 40,
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_WORKFLOW_REF": "edithatogo/rare-venomics/.github/workflows/venomics-first-results.yml@refs/heads/main",
        }

    def test_gate_reuses_verified_reads_without_spoofing_publisher_context(self):
        with (
            patch.dict(os.environ, self.gate_environment(), clear=True),
            patch.object(subject.strict_gate, "require_current_source") as current,
            patch.object(subject.strict_gate, "read_command", return_value='{"workflow_runs":[]}'),
            patch.object(
                subject.strict_gate,
                "successful_run",
                side_effect=[None, {"id": 42, "run_attempt": 1}],
            ),
            patch.object(subject.time, "sleep") as sleep,
        ):
            receipt = subject.wait_for_strict("2" * 40)
        self.assertEqual(receipt["strict_run_id"], 42)
        self.assertEqual(current.call_count, 3)
        self.assertEqual(sleep.call_count, 1)
        for key, value in (
            ("GITHUB_WORKFLOW_REF", subject.strict_gate.PUBLISHER_REF),
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_SHA", "3" * 40),
        ):
            with patch.dict(os.environ, {**self.gate_environment(), key: value}, clear=True):
                with self.assertRaisesRegex(ValueError, "context"):
                    subject.wait_for_strict("2" * 40)
        with self.assertRaises(ValueError):
            subject.wait_for_strict("not a revision")

    def test_gate_timeout_and_cli_failure_receipt(self):
        with (
            patch.dict(os.environ, self.gate_environment(), clear=True),
            patch.object(subject.strict_gate, "require_current_source"),
            patch.object(subject.strict_gate, "read_command", return_value="{}"),
            patch.object(subject.strict_gate, "successful_run", return_value=None),
            patch.object(subject.time, "monotonic", side_effect=[0, 3000]),
        ):
            with self.assertRaisesRegex(ValueError, "timed out"):
                subject.wait_for_strict("2" * 40)
        receipt = self.base / "gate.json"
        args = ["runner", "--gate-source", "2" * 40, "--gate-receipt", str(receipt)]
        with (
            patch.object(sys, "argv", args),
            patch.object(subject, "wait_for_strict", side_effect=ValueError("held")),
        ):
            with self.assertRaises(ValueError):
                subject.main()
        self.assertEqual(json.loads(receipt.read_bytes())["status"], "failed")
        with (
            patch.object(sys, "argv", args),
            patch.object(subject, "wait_for_strict", return_value={"status": "passed"}),
        ):
            subject.main()
        self.assertEqual(json.loads(receipt.read_bytes())["status"], "passed")
        for bad in (["runner"], ["runner", "--gate-source", "2" * 40]):
            with patch.object(sys, "argv", bad), self.assertRaises(SystemExit):
                subject.main()

    def test_fresh_outside_and_non_nested_directories_required(self):
        for work, output in (
            (self.work, self.work),
            (self.work, self.work / "out"),
            (self.out / "inputs", self.out),
            (self.root / "work", self.out),
        ):
            with (
                self.subTest(work=work, output=output),
                patch.object(subject.subprocess, "check_output", side_effect=self.git),
            ):
                with self.assertRaises(ValueError):
                    subject.run(self.root, work, output)
        self.work.mkdir()
        with patch.object(subject.subprocess, "check_output", side_effect=self.git):
            with self.assertRaisesRegex(ValueError, "fresh"):
                subject.run(self.root, self.work, self.out)

    def test_cli_passes_only_output_locations_to_fixed_runner(self):
        with (
            patch.object(
                sys,
                "argv",
                ["venomics_first_results", "--work", str(self.work), "--output", str(self.out)],
            ),
            patch.object(
                subject, "run", return_value={"status": "synthetic", "outputs": []}
            ) as run,
        ):
            subject.main()
        run.assert_called_once_with(subject.ROOT, self.work, self.out, None)


if __name__ == "__main__":
    unittest.main()
