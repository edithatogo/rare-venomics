"""Fixed-runner boundary checks use synthetic data only."""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/hf-release"))
import venomics_vit_run as runner  # noqa: E402


class VitRunnerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        self.enterContext(patch.dict(runner.requalification.ORIGINAL_FREEZES))
        self.enterContext(
            patch.object(
                runner.requalification, "compare_outputs", return_value={"synthetic": True}
            )
        )
        self.protocol = b'{"test": "synthetic protocol"}\n'
        self.sha = runner.digest(self.protocol)

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def freeze(self):
        self.write(runner.PROTOCOL, self.protocol)
        self.write(runner.SOURCE_MANIFEST, b"{}")
        bindings = {}
        for name in runner.REQUIRED_CODE:
            self.write(name, b"synthetic code")
            bindings[name] = runner.digest(b"synthetic code")
        review = runner.ANALYSIS + "/reviews/independent.json"
        data = b'{"decision":"accepted_before_execution"}'
        self.write(review, data)
        bindings[review] = runner.digest(data)
        value = {
            "schema_version": 1,
            "status": "frozen_reviewed",
            "n1_revision": "a" * 40,
            "protocol_sha256": self.sha,
            "code_and_evidence": bindings,
            "independent_reviews": [review],
            "manifest_sha256": runner.digest(b"{}"),
            "hub_revision": runner.HUB_REVISION,
        }
        raw = json.dumps(value).encode()
        self.write(runner.ANALYSIS + "/freeze.json", raw)
        runner.requalification.ORIGINAL_FREEZES["vit"] = runner.digest(raw)
        return value

    def test_freeze_accepts_exact_history_and_rejects_changed_protocol(self):
        value = self.freeze()
        with patch.object(runner.subprocess, "check_output", return_value=self.protocol):
            self.assertEqual(runner.read_freeze(self.root), value)
            self.write(runner.PROTOCOL, b"changed")
            with self.assertRaises(ValueError):
                runner.read_freeze(self.root)

    def test_freeze_rejects_missing_and_mutated_bindings(self):
        for mutation in [
            "schema",
            "revision",
            "code",
            "review",
            "review_status",
            "manifest",
            "hub",
            "unbound_review",
        ]:
            value = self.freeze()
            if mutation == "schema":
                value["status"] = "draft"
            if mutation == "revision":
                value["n1_revision"] = "main"
            if mutation == "code":
                value["code_and_evidence"].pop(runner.CONSUMER)
            if mutation == "review":
                value["independent_reviews"] = []
            if mutation == "review_status":
                name = value["independent_reviews"][0]
                raw = b'{"decision":"held"}'
                self.write(name, raw)
                value["code_and_evidence"][name] = runner.digest(raw)
            if mutation == "manifest":
                value["manifest_sha256"] = "bad"
            if mutation == "hub":
                value["hub_revision"] = "main"
            if mutation == "unbound_review":
                value["independent_reviews"] = ["other.json"]
            self.write(runner.ANALYSIS + "/freeze.json", json.dumps(value).encode())
            with (
                self.subTest(mutation=mutation),
                patch.object(runner.subprocess, "check_output", return_value=self.protocol),
                self.assertRaises(ValueError),
            ):
                runner.read_freeze(self.root)
        self.freeze()
        self.write(runner.CONSUMER, b"altered")
        with (
            patch.object(runner.subprocess, "check_output", return_value=self.protocol),
            self.assertRaises(ValueError),
        ):
            runner.read_freeze(self.root)
        self.freeze()
        with (
            patch.object(runner.subprocess, "check_output", return_value=b"old"),
            self.assertRaises(ValueError),
        ):
            runner.read_freeze(self.root)

    def sources(self):
        entries = [
            {
                "kind": "external_source",
                "path_in_repo": "bronze/geo/GSE92866/" + name,
                "size_bytes": 3,
                "sha256": runner.digest(b"abc"),
            }
            for name in sorted(runner.NAMES)
        ]
        self.write(
            runner.SOURCE_MANIFEST,
            json.dumps(
                {"objects": entries + [{"kind": "metadata", "path_in_repo": "elsewhere.json"}]}
            ).encode(),
        )
        return entries

    def test_exact_input_family_and_immutable_readback(self):
        entries = self.sources()
        self.assertEqual(runner.selected_sources(self.root), entries)
        cached = Path(self.temp.name) / "cache"
        cached.write_bytes(b"abc")
        work = Path(self.temp.name) / "work"
        with patch.object(runner.publisher, "public_download", return_value=cached):
            self.assertEqual(len(runner.receive(self.root, work)), 3)
            with self.assertRaises(FileExistsError):
                runner.receive(self.root, work)
            cached.write_bytes(b"abcd")
            with self.assertRaises(ValueError):
                runner.receive(self.root, Path(self.temp.name) / "bad")
        entries.append({**entries[0], "path_in_repo": "bronze/geo/GSE92866/extra.gz"})
        self.write(runner.SOURCE_MANIFEST, json.dumps({"objects": entries}).encode())
        with self.assertRaises(ValueError):
            runner.selected_sources(self.root)

    def outputs(self, out):
        out.mkdir()
        with (out / "feature-response.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(runner.FEATURE_FIELDS)
            for i in range(18487):
                w.writerow([str(i) + "_at", "after12months_minus_prior"] + ["0"] * 13)
        (out / "excluded-features.csv").write_text("feature_key,reason\n")
        objects = [
            {
                "file": name,
                "bytes": (out / name).stat().st_size,
                "sha256": runner.digest((out / name).read_bytes()),
            }
            for name in ["feature-response.csv", "excluded-features.csv"]
        ]
        value = {
            "protocol_sha256": self.sha,
            "inventory": {"complete_pairs": 11},
            "results": {"eligible_features": 18487, "excluded_features": 0},
            "private_object": None,
            "population_inference": False,
            "clinical_efficacy_estimate": False,
            "natural_envenomation_estimate": False,
            "causal_claim": False,
            "public_objects": objects,
        }
        (out / "receipt.json").write_text(json.dumps(value))
        return value

    def test_output_boundary_rejects_extra_rows_ids_and_partial_family(self):
        out = Path(self.temp.name) / "out"
        receipt = self.outputs(out)
        self.assertEqual(len(runner.validate_outputs(out, self.sha)), 3)
        (out / "participant.csv").write_text("forbidden")
        with self.assertRaises(ValueError):
            runner.validate_outputs(out, self.sha)
        (out / "participant.csv").unlink()
        receipt["private_object"] = {"file": "individual.csv"}
        (out / "receipt.json").write_text(json.dumps(receipt))
        with self.assertRaises(ValueError):
            runner.validate_outputs(out, self.sha)
        receipt["private_object"] = None
        receipt["public_objects"] = []
        (out / "receipt.json").write_text(json.dumps(receipt))
        with self.assertRaises(ValueError):
            runner.validate_outputs(out, self.sha)

    def test_output_digest_schema_and_unique_family(self):
        for content in [
            "participant,contrast\n",
            "feature_key,reason\n",
            ",".join(runner.FEATURE_FIELDS)
            + "\n"
            + "1_at,after12months_minus_prior"
            + ",0" * 13
            + "\n",
            ",".join(runner.FEATURE_FIELDS) + "\n" + "bad_key,wrong" + ",0" * 13 + "\n",
        ]:
            out = Path(self.temp.name) / str(len(list(Path(self.temp.name).iterdir())))
            receipt = self.outputs(out)
            file = out / "feature-response.csv"
            file.write_text(content)
            with self.assertRaises(ValueError):
                runner.validate_outputs(out, self.sha)
            receipt["public_objects"][0].update(
                bytes=file.stat().st_size, sha256=runner.digest(file.read_bytes())
            )
            (out / "receipt.json").write_text(json.dumps(receipt))
            with self.assertRaises(ValueError):
                runner.validate_outputs(out, self.sha)

    def environment(self):
        rev = "a" * 40
        return {
            "GITHUB_REPOSITORY": runner.strict_gate.REPOSITORY,
            "GITHUB_REPOSITORY_ID": str(runner.strict_gate.REPOSITORY_ID),
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": rev,
            "GITHUB_WORKFLOW_REF": f"{runner.strict_gate.REPOSITORY}/{runner.WORKFLOW}@refs/heads/main",
            "GITHUB_EVENT_NAME": "push",
        }

    def test_current_main_gate_pass_retry_timeout_and_wrong_context(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            self.assertRaises(runner.strict_gate.GateError),
        ):
            runner.wait_for_strict("bad")
        with (
            patch.dict(os.environ, self.environment(), clear=True),
            patch.object(runner.strict_gate, "require_current_source") as current,
            patch.object(runner.strict_gate, "read_command", return_value="{}"),
            patch.object(
                runner.strict_gate,
                "successful_run",
                side_effect=[None, {"id": 1, "run_attempt": 1}],
            ),
            patch.object(runner.time, "sleep"),
        ):
            self.assertEqual(runner.wait_for_strict("a" * 40)["strict_run_id"], 1)
            self.assertEqual(current.call_count, 3)
        with (
            patch.dict(os.environ, self.environment(), clear=True),
            patch.object(runner.strict_gate, "require_current_source"),
            patch.object(runner.strict_gate, "read_command", return_value="{}"),
            patch.object(runner.strict_gate, "successful_run", return_value=None),
            patch.object(
                runner.time, "monotonic", side_effect=[0, runner.strict_gate.WAIT_SECONDS + 1]
            ),
            self.assertRaises(runner.strict_gate.GateError),
        ):
            runner.wait_for_strict("a" * 40)

    def test_fixed_execution_and_failure_artifact(self):
        freeze = {"n1_revision": "a" * 40, "protocol_sha256": self.sha}
        work = Path(self.temp.name) / "inputs"
        out = Path(self.temp.name) / "results"

        def child(*args, **kwargs):
            self.outputs(out)
            return subprocess.CompletedProcess(args, 0)

        with (
            patch.object(runner, "read_freeze", return_value=freeze),
            patch.object(runner, "receive", return_value=[]),
            patch.object(runner.subprocess, "check_output", return_value="b" * 40),
            patch.object(runner.subprocess, "run", side_effect=child),
        ):
            value = runner.run(self.root, work, out)
            self.assertEqual(value["status"], "passed")
        self.assertEqual(
            {p.name for p in out.with_name("results-validated").iterdir()},
            runner.OUTPUTS | {"execution.json"},
        )
        with (
            patch.object(runner, "read_freeze", return_value=freeze),
            self.assertRaises(ValueError),
        ):
            runner.run(self.root, self.root / "bad", Path(self.temp.name) / "elsewhere")
        with (
            patch.object(runner, "read_freeze", return_value=freeze),
            self.assertRaises(ValueError),
        ):
            runner.run(
                self.root, Path(self.temp.name) / "overlap", Path(self.temp.name) / "overlap/out"
            )
        bad = Path(self.temp.name) / "failed"
        with (
            patch.object(runner, "read_freeze", return_value=freeze),
            patch.object(runner, "receive", return_value=[]),
            patch.object(runner.subprocess, "check_output", return_value="b" * 40),
            patch.object(runner.subprocess, "run", return_value=subprocess.CompletedProcess([], 2)),
            self.assertRaises(ValueError),
        ):
            runner.run(self.root, Path(self.temp.name) / "failed-in", bad)
        self.assertEqual(
            json.loads(bad.with_name("failed-validated").joinpath("execution.json").read_text())[
                "status"
            ],
            "failed",
        )

    def test_cli_dispatch(self):
        gate = Path(self.temp.name) / "gate.json"
        with (
            patch.object(
                sys, "argv", ["run", "--gate-source", "a" * 40, "--gate-receipt", str(gate)]
            ),
            patch.object(runner, "wait_for_strict", return_value={"status": "passed"}),
        ):
            self.assertEqual(runner.main(), 0)
        with (
            patch.object(sys, "argv", ["run", "--work", "w", "--output", "o"]),
            patch.object(runner, "run"),
        ):
            self.assertEqual(runner.main(), 0)
        with patch.object(sys, "argv", ["run"]):
            self.assertEqual(runner.main(), 1)

    def test_failed_gate_is_preserved_without_starting_consumer(self):
        gate = Path(self.temp.name) / "failed-gate.json"
        with (
            patch.object(
                sys, "argv", ["run", "--gate-source", "a" * 40, "--gate-receipt", str(gate)]
            ),
            patch.object(
                runner,
                "wait_for_strict",
                side_effect=runner.strict_gate.GateError("private provider detail"),
            ),
            patch.object(runner, "run") as execute,
        ):
            self.assertEqual(runner.main(), 1)
            execute.assert_not_called()
        receipt = json.loads(gate.read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error_type"], "GateError")
        self.assertNotIn("private provider detail", gate.read_text())


if __name__ == "__main__":
    unittest.main()
