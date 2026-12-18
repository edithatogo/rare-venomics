"""Tests for the optional runtime's model boundary; no weights or inference."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("document_runtime", HERE / "run_model.py")
assert SPEC is not None and SPEC.loader is not None
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


class ModelBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.spec = {
            "models": [
                {
                    "repository": "example/model",
                    "revision": "a" * 40,
                    "directory": "example--model",
                    "files": ["config.json", "model.safetensors"],
                }
            ]
        }

    def prepare_fixture(self) -> list[dict[str, object]]:
        calls = []

        def download(**kwargs: object) -> str:
            calls.append(kwargs)
            path = Path(str(kwargs["local_dir"])) / str(kwargs["filename"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"controlled fixture")
            return str(path)

        module = types.SimpleNamespace(hf_hub_download=download)
        with patch.dict(sys.modules, {"huggingface_hub": module}):
            runtime.prepare(self.root, self.spec, "lock-id")
        return calls

    def test_preparation_downloads_only_exact_reviewed_assets(self) -> None:
        calls = self.prepare_fixture()
        self.assertEqual(len(calls), 2)
        self.assertEqual(
            {call["filename"] for call in calls}, {"config.json", "model.safetensors"}
        )
        self.assertTrue(all(call["revision"] == "a" * 40 for call in calls))
        self.assertTrue(all(call["repo_id"] == "example/model" for call in calls))
        self.assertTrue(all(call["token"] is False for call in calls))
        runtime.verify_prepared(self.root, self.spec, "lock-id")

    def test_corrupted_model_file_is_rejected(self) -> None:
        self.prepare_fixture()
        artifact = self.root / "artifacts/example--model/model.safetensors"
        artifact.write_bytes(b"changed bytes")
        with self.assertRaisesRegex(ValueError, "missing or changed"):
            runtime.verify_prepared(self.root, self.spec, "lock-id")

    def test_changed_manifest_and_incomplete_receipt_are_rejected(self) -> None:
        self.prepare_fixture()
        with self.assertRaisesRegex(ValueError, "does not match"):
            runtime.verify_prepared(self.root, self.spec, "different-lock")
        receipt_path = self.root / "prepared.json"
        receipt = json.loads(receipt_path.read_text())
        receipt["files"].pop("example--model/config.json")
        receipt_path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, "unexpected file set"):
            runtime.verify_prepared(self.root, self.spec, "lock-id")

    def test_cli_missing_cache_writes_failure_without_inference_imports(self) -> None:
        output = self.root / "result.json"
        result = subprocess.run(
            [
                sys.executable,
                str(HERE / "run_model.py"),
                "--backend",
                "paddle",
                "--input",
                str(self.root / "unused.png"),
                "--output",
                str(output),
                "--cache-dir",
                str(self.root / "empty-cache"),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(output.read_text())
        self.assertEqual(payload["status"], "failed")
        self.assertIn("--prepare first", payload["error"])
        self.assertEqual(payload["regions"], [])
        self.assertEqual(payload["model_identity"]["device"], "cpu")
        self.assertGreaterEqual(payload["metrics"]["peak_rss_kib"], 0)


if __name__ == "__main__":
    unittest.main()
