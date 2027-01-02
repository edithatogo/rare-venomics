"""Offline asset identity, output privacy and CPU loader contract controls."""

import copy
import hashlib
import io
import json
import logging
import os
import runpy
import subprocess
import sys
import tempfile
import traceback
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import triage_gliner_runtime as runtime


def git_blob(payload):
    return hashlib.sha1(
        f"blob {len(payload)}\0".encode() + payload, usedforsecurity=False
    ).hexdigest()


class GLiNERInterpreterTests(unittest.TestCase):
    def test_python_for_the_model_job(self):
        # Strict runs the offline suite with the publisher's separate Python.
        # The dedicated job uses this interpreter for its isolated environment.
        if os.environ.get("GITHUB_JOB") == "gliner-cpu":
            runtime.require_model_python()
        for version in ("3.12.0", "3.12.16"):
            with (
                self.subTest(version=version),
                patch.object(runtime.platform, "python_version", return_value=version),
            ):
                runtime.require_model_python()


class TriageGLiNERRuntimeTests(unittest.TestCase):
    def setUp(self):
        # Keep synthetic CPU fixtures independent of the test harness Python.
        self.enterContext(patch.object(runtime.platform, "python_version", return_value="3.12.16"))
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.model_dir = self.directory / "model"
        self.model_dir.mkdir()
        self.contents = {
            "config.json": b'{"architecture":"boundary"}',
            "encoder_config/config.json": b'{"model_type":"deberta-v2"}',
            "model.safetensors": b"synthetic bytes; never loaded as a model",
            "tokenizer.json": b'{"synthetic":"tokenizer"}',
            "tokenizer_config.json": b'{"synthetic":"configuration"}',
        }
        assets = []
        for name, payload in self.contents.items():
            target = self.model_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            identity = payload
            if name == "model.safetensors":
                identity = (
                    "version https://git-lfs.github.com/spec/v1\n"
                    f"oid sha256:{digest}\nsize {len(payload)}\n"
                ).encode()
            asset = {
                "path": name,
                "size_bytes": len(payload),
                "git_blob_sha1": git_blob(identity),
            }
            if name == "model.safetensors":
                asset["sha256"] = digest
            assets.append(asset)
        self.contract = {
            "model": {
                "id": runtime.MODEL_ID,
                "revision": runtime.MODEL_REVISION,
                "runtime_version": runtime.RUNTIME_VERSION,
                "license": "Apache-2.0",
                "assets": assets,
            },
            "label_descriptions": {"kind:maintenance": "CI maintenance"},
            "entity_types": {"software_tool": "Named software"},
            "thresholds": {"label": 0.8, "entity": 0.5},
            "max_title_bytes": 4096,
            "max_cases": 100,
            "max_len": 4096,
        }
        self.title = "fix: TestTool crash"
        self.raw = {
            "triage_labels": [{"label": "kind:maintenance", "confidence": 0.9}],
            "entities": {
                "software_tool": [{"text": "TestTool", "start": 5, "end": 13, "confidence": 0.75}]
            },
        }
        self.model = MagicMock()
        schema = self.model.create_schema.return_value
        schema.entities.return_value = schema
        schema.classification.return_value = schema
        self.model.processor.transform_record.return_value = SimpleNamespace(
            input_ids=[1] * 50, start_token_idx=[0, 5, 14]
        )
        self.model.extract.return_value = self.raw

    def predict(self, titles=None):
        with patch.object(runtime, "_load_model", return_value=self.model):
            return runtime.predict(titles or [self.title], self.model_dir, self.contract)

    def test_import_does_not_import_local_inference_dependencies(self):
        source = (
            "import sys; "
            f"sys.path.insert(0, {str(Path(runtime.__file__).parent)!r}); "
            "import triage_gliner_runtime; "
            "assert not {'torch', 'transformers', 'gliner2'} & set(sys.modules)"
        )
        completed = subprocess.run([sys.executable, "-I", "-c", source], capture_output=True)
        self.assertEqual(completed.returncode, 0, completed.stderr.decode())

    def test_verification_measures_all_hashes_and_handles_lfs_identity(self):
        receipts = runtime.verify_assets(self.model_dir, self.contract)
        self.assertEqual(len(receipts), 5)
        for item in receipts:
            self.assertEqual(
                item["sha256"], hashlib.sha256(self.contents[item["path"]]).hexdigest()
            )
            self.assertEqual(set(item), {"path", "size_bytes", "git_blob_sha1", "sha256"})
        self.assertNotEqual(
            receipts[2]["git_blob_sha1"], git_blob(self.contents["model.safetensors"])
        )

    def test_changed_missing_oversize_and_truncated_assets_fail_closed(self):
        target = self.model_dir / "tokenizer.json"
        original = target.read_bytes()
        for value in (b"x" * len(original), original + b"x", original[:-1]):
            with self.subTest(value=value):
                target.write_bytes(value)
                with self.assertRaises(runtime.RuntimeFailure):
                    runtime.verify_assets(self.model_dir, self.contract)
        target.unlink()
        with self.assertRaisesRegex(runtime.RuntimeFailure, "asset_verification_failed"):
            runtime.verify_assets(self.model_dir, self.contract)

    def test_payload_sha256_is_independently_required(self):
        self.contract["model"]["assets"][2]["sha256"] = "f" * 64
        with self.assertRaisesRegex(runtime.RuntimeFailure, "asset_digest_mismatch"):
            runtime.verify_assets(self.model_dir, self.contract)

    def test_additional_loader_inputs_and_symlinks_are_rejected(self):
        for name in ("added_tokens.json", "pytorch_model.bin", "remote.py", "extra/directory"):
            target = self.model_dir / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(b"unverified")
            with self.subTest(name=name):
                with self.assertRaisesRegex(runtime.RuntimeFailure, "unexpected_model_asset"):
                    runtime.verify_assets(self.model_dir, self.contract)
            target.unlink()
            if target.parent != self.model_dir:
                target.parent.rmdir()
        target = self.model_dir / "config.json"
        target.unlink()
        outside = self.directory / "outside.json"
        outside.write_bytes(self.contents["config.json"])
        target.symlink_to(outside)
        with self.assertRaisesRegex(runtime.RuntimeFailure, "invalid_model_directory"):
            runtime.verify_assets(self.model_dir, self.contract)
        root_link = self.directory / "link"
        root_link.symlink_to(self.model_dir, target_is_directory=True)
        with self.assertRaises(runtime.RuntimeFailure):
            runtime.verify_assets(root_link, self.contract)

    def test_symlink_ancestor_cannot_redirect_verification_or_download(self):
        parent_link = self.directory / "parent-link"
        parent_link.symlink_to(self.directory, target_is_directory=True)
        for action in (runtime.verify_assets, runtime.fetch_assets):
            with self.subTest(action=action.__name__):
                with self.assertRaisesRegex(runtime.RuntimeFailure, "invalid_model_directory"):
                    action(parent_link / "model", self.contract)
        file_root = self.directory / "file-root"
        file_root.write_bytes(b"not a directory")
        with self.assertRaisesRegex(runtime.RuntimeFailure, "invalid_model_directory"):
            runtime.verify_assets(file_root, self.contract)

    def test_manifest_cannot_select_another_repository_revision_or_path(self):
        mutations = (
            lambda value: value.update(model=None),
            lambda value: value["model"].update(id="other/model"),
            lambda value: value["model"].update(revision="main"),
            lambda value: value["model"].update(runtime_version="2.1.0"),
            lambda value: value["model"].update(license="unknown"),
            lambda value: value["model"].update(assets=None),
            lambda value: value["model"].update(assets=[]),
            lambda value: value["model"]["assets"][0].update(path="../escape"),
            lambda value: value["model"]["assets"][0].update(size_bytes=True),
            lambda value: value["model"]["assets"][0].update(git_blob_sha1="invalid"),
            lambda value: value["model"]["assets"][2].update(sha256="invalid"),
            lambda value: value["model"]["assets"][2].pop("sha256"),
            lambda value: value["model"]["assets"].__setitem__(0, "invalid"),
            lambda value: value["model"]["assets"].__setitem__(0, value["model"]["assets"][1]),
        )
        for mutate in mutations:
            contract = copy.deepcopy(self.contract)
            mutate(contract)
            with self.subTest(contract=contract):
                with self.assertRaises(runtime.RuntimeFailure):
                    runtime.verify_assets(self.model_dir, contract)

    def test_incompatible_python_stops_before_download_or_inference(self):
        destination = self.directory / "uncreated"
        for version in ("3.11.9", "3.12.0rc1", "3.13.0", "3.15.2", "3.120.0"):
            with (
                self.subTest(version=version),
                patch.object(runtime.platform, "python_version", return_value=version),
                patch.object(runtime.urllib.request, "urlopen") as download,
                patch.object(runtime, "_load_model") as load,
            ):
                with self.assertRaisesRegex(runtime.RuntimeFailure, "^model_requires_python_3_12$"):
                    runtime.fetch_assets(destination, self.contract)
                self.assertFalse(destination.exists())
                download.assert_not_called()
                with self.assertRaisesRegex(runtime.RuntimeFailure, "^model_requires_python_3_12$"):
                    runtime.predict([self.title], self.model_dir, self.contract)
                load.assert_not_called()
                self.assertEqual(len(runtime.verify_assets(self.model_dir, self.contract)), 5)

    def test_fetch_uses_five_fixed_immutable_urls_and_reuses_verified_files(self):
        destination = self.directory / "downloaded"
        responses = [io.BytesIO(payload) for payload in self.contents.values()]
        with patch.object(runtime.urllib.request, "urlopen", side_effect=responses) as fetch:
            receipts = runtime.fetch_assets(destination, self.contract)
        self.assertEqual(len(receipts), 5)
        expected = [
            f"https://huggingface.co/{runtime.MODEL_ID}/resolve/{runtime.MODEL_REVISION}/{name}"
            for name in self.contents
        ]
        self.assertEqual([call.args[0].full_url for call in fetch.call_args_list], expected)
        with patch.object(runtime.urllib.request, "urlopen") as fetch:
            self.assertEqual(runtime.fetch_assets(destination, self.contract), receipts)
            fetch.assert_not_called()

    def test_failed_fetch_cleans_partial_files_and_omits_provider_error(self):
        destination = self.directory / "downloaded"
        with patch.object(runtime.urllib.request, "urlopen", return_value=io.BytesIO(b"x" * 200)):
            with self.assertRaisesRegex(runtime.RuntimeFailure, "asset_size_mismatch"):
                runtime.fetch_assets(destination, self.contract)
        self.assertEqual(list(destination.iterdir()), [])
        with patch.object(runtime.urllib.request, "urlopen", side_effect=OSError("SOURCE_SECRET")):
            with self.assertRaisesRegex(runtime.RuntimeFailure, "asset_fetch_failed") as raised:
                runtime.fetch_assets(destination, self.contract)
        self.assertNotIn("SOURCE_SECRET", str(raised.exception))

    def test_predictions_are_literal_validated_then_hashed(self):
        report = self.predict()
        prediction = report["predictions"][0]
        self.assertEqual(prediction["index"], 0)
        self.assertEqual(prediction["labels"], [{"label": "kind:maintenance", "score": 0.9}])
        self.assertEqual(
            prediction["entities"],
            [
                {
                    "type": "software_tool",
                    "start": 5,
                    "end": 13,
                    "score": 0.75,
                    "text_sha256": hashlib.sha256(b"TestTool").hexdigest(),
                }
            ],
        )
        self.assertNotIn(self.title, json.dumps(report))
        self.assertNotIn("TestTool", json.dumps(report))
        self.assertEqual(
            set(report["runtime"]),
            {
                "model_load_seconds",
                "inference_seconds",
                "max_rss_kib",
                "python_version",
                "runtime_version",
                "device",
                "case_count",
            },
        )
        self.assertEqual(report["runtime"]["device"], "cpu")
        self.assertEqual(report["runtime"]["case_count"], 1)
        self.model.processor.transform_record.assert_called_once()
        self.assertIsNone(self.model.processor.transform_record.call_args.kwargs["max_len"])
        self.assertEqual(self.model.extract.call_args.kwargs["max_len"], 4096)

    def test_unicode_spans_and_entity_threshold_preserve_label_scores(self):
        self.title = "Fix 🧪Tool crash"
        self.raw["entities"]["software_tool"][0].update(text="🧪Tool", start=4, end=9)
        self.raw["triage_labels"][0]["confidence"] = 0.79
        report = self.predict()
        entity = report["predictions"][0]["entities"][0]
        self.assertEqual(entity["text_sha256"], hashlib.sha256("🧪Tool".encode()).hexdigest())
        self.assertEqual(
            report["predictions"][0]["labels"],
            [{"label": "kind:maintenance", "score": 0.79}],
        )
        self.raw["entities"]["software_tool"][0]["confidence"] = 0.49
        self.assertEqual(self.predict()["predictions"][0]["entities"], [])

    def test_complete_label_scores_survive_without_admission_filtering(self):
        scores = {
            "area:t00": 0.0,
            "kind:documentation": 0.79,
            "kind:maintenance": 0.8,
            "kind:qualification": 1.0,
        }
        self.contract["label_descriptions"] = dict.fromkeys(scores, "Description")
        self.raw["triage_labels"] = [
            {"label": name, "confidence": score} for name, score in reversed(list(scores.items()))
        ]
        report = self.predict()
        self.assertEqual(
            report["predictions"][0]["labels"],
            [{"label": name, "score": scores[name]} for name in sorted(scores)],
        )
        self.assertEqual(self.contract["thresholds"]["label"], 0.8)
        self.model.create_schema.return_value.classification.assert_called_once_with(
            "triage_labels",
            self.contract["label_descriptions"],
            multi_label=True,
            cls_threshold=0.0,
        )
        self.assertNotIn(self.title, json.dumps(report))
        self.assertNotIn("TestTool", json.dumps(report))

    def test_missing_classification_scores_fail_closed(self):
        self.contract["label_descriptions"]["kind:documentation"] = "Documentation change"
        for labels in ([], self.raw["triage_labels"]):
            self.model.extract.return_value = {"triage_labels": labels, "entities": {}}
            with self.subTest(label_count=len(labels)):
                with self.assertRaisesRegex(runtime.RuntimeFailure, "invalid_model_output"):
                    self.predict()

    def test_actual_schema_tokenization_must_fit_without_truncation(self):
        for field in ("input_ids", "start_token_idx"):
            transformed = SimpleNamespace(input_ids=[1], start_token_idx=[0])
            setattr(transformed, field, [1] * 4097)
            self.model.processor.transform_record.return_value = transformed
            with self.subTest(field=field):
                with self.assertRaisesRegex(runtime.RuntimeFailure, "token_limit_exceeded"):
                    self.predict()
        self.model.extract.assert_not_called()

    def test_titles_are_bounded_before_model_loading(self):
        cases = (None, [], [""], ["  "], [None], ["é" * 2049], ["x"] * 101)
        with patch.object(runtime, "_load_model") as load:
            for titles in cases:
                with self.subTest(titles=titles):
                    with self.assertRaises(runtime.RuntimeFailure):
                        runtime.predict(titles, self.model_dir, self.contract)
            load.assert_not_called()

    def test_bad_configuration_is_rejected_before_loading(self):
        variants = (
            {"max_len": 4097},
            {"max_cases": True},
            {"max_title_bytes": 0},
            {"label_descriptions": None},
            {"label_descriptions": {}},
            {"entity_types": {"unsafe name": "description"}},
            {"entity_types": {"tool": ""}},
            {"thresholds": None},
            {"thresholds": {}},
            {"thresholds": {"label": float("nan"), "entity": 0.5}},
        )
        for changes in variants:
            contract = {**self.contract, **changes}
            with self.subTest(changes=changes):
                with self.assertRaises(runtime.RuntimeFailure):
                    runtime.predict([self.title], self.model_dir, contract)

    def test_output_schema_and_scores_fail_closed(self):
        variants = (
            None,
            {"triage_labels": "unknown", "entities": {}},
            {"triage_labels": [{"label": "outside", "confidence": 0.9}], "entities": {}},
            {"triage_labels": ["SOURCE_SECRET"], "entities": {}},
            {"triage_labels": self.raw["triage_labels"] * 2, "entities": {}},
            {"triage_labels": [], "entities": {}},
            {"triage_labels": self.raw["triage_labels"], "entities": []},
            {"triage_labels": self.raw["triage_labels"], "entities": {"outside": []}},
            {"triage_labels": self.raw["triage_labels"], "entities": {"software_tool": [None]}},
        )
        for value in variants:
            self.model.extract.return_value = value
            with self.subTest(value=value):
                with self.assertRaises(runtime.RuntimeFailure):
                    self.predict()
        self.model.extract.return_value = self.raw
        for score in (True, "SOURCE_SECRET", -0.1, 1.1, float("inf"), float("nan")):
            self.raw["triage_labels"][0]["confidence"] = score
            with self.subTest(score=score):
                with self.assertRaises(runtime.RuntimeFailure):
                    self.predict()

    def test_duplicate_labels_are_rejected_at_every_score(self):
        for first, second in ((0.79, 0.79), (0.79, 0.9), (0.9, 0.9)):
            self.model.extract.return_value = {
                "triage_labels": [
                    {"label": "kind:maintenance", "confidence": first},
                    {"label": "kind:maintenance", "confidence": second},
                ],
                "entities": {},
            }
            with self.subTest(first=first, second=second):
                with self.assertRaisesRegex(runtime.RuntimeFailure, "invalid_model_output"):
                    self.predict()

    def test_unverified_entity_literals_or_offsets_are_rejected(self):
        entity = self.raw["entities"]["software_tool"][0]
        for changes in (
            {"text": "SOURCE_SECRET"},
            {"start": -1},
            {"start": True},
            {"end": 500},
            {"end": 5},
            {"start": 1.5},
        ):
            original = dict(entity)
            entity.update(changes)
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(runtime.RuntimeFailure, "invalid_entity_span"):
                    self.predict()
            entity.clear()
            entity.update(original)

    def test_source_prose_in_dependency_logs_and_errors_is_not_disclosed(self):
        secret = "SOURCE_SECRET"

        def fail(*args, **kwargs):
            print(secret)
            print(secret, file=sys.stderr)
            logging.error(secret)
            raise ValueError(secret)

        self.model.extract.side_effect = fail
        output, errors = io.StringIO(), io.StringIO()
        previous_logging = logging.root.manager.disable
        with redirect_stdout(output), redirect_stderr(errors):
            try:
                self.predict()
            except runtime.RuntimeFailure as error:
                trace = "".join(traceback.format_exception(error))
            else:
                self.fail("Expected sanitized inference failure")
        self.assertNotIn(secret, output.getvalue() + errors.getvalue() + trace)
        self.assertEqual(logging.root.manager.disable, previous_logging)

    def test_offline_environment_is_set_for_load_and_restored(self):
        previous = {key: os.environ.get(key) for key in runtime.OFFLINE_ENVIRONMENT}

        def load(directory):
            for key, value in runtime.OFFLINE_ENVIRONMENT.items():
                self.assertEqual(os.environ[key], value)
            return self.model

        with patch.dict(os.environ, {"HF_HUB_OFFLINE": "0"}):
            with patch.object(runtime, "_load_model", side_effect=load):
                runtime.predict([self.title], self.model_dir, self.contract)
            self.assertEqual(os.environ["HF_HUB_OFFLINE"], "0")
        self.assertEqual(previous, {key: os.environ.get(key) for key in previous})

    def test_loader_uses_cpu_local_files_and_exact_distribution_version(self):
        torch, gliner2 = MagicMock(), MagicMock()
        model = gliner2.AutoExtractor.from_pretrained.return_value
        modules = {"torch": torch, "gliner2": gliner2}
        with patch.object(runtime.importlib.metadata, "version", return_value="2.2.0"):
            with patch.object(runtime.importlib, "import_module", side_effect=modules.__getitem__):
                self.assertIs(runtime._load_model(self.model_dir), model)
        options = gliner2.AutoExtractor.from_pretrained.call_args.kwargs
        self.assertEqual(
            options,
            {
                "local_files_only": True,
                "map_location": "cpu",
                "attention_backend": "standard",
                "quantize": False,
                "compile": False,
            },
        )
        model.to.assert_called_once_with("cpu")
        model.eval.assert_called_once_with()
        with patch.object(runtime.importlib.metadata, "version", return_value="9.9.9"):
            with self.assertRaisesRegex(runtime.RuntimeFailure, "runtime_version_mismatch"):
                runtime._load_model(self.model_dir)

    def test_load_errors_are_sanitized_and_preserve_safe_runtime_failures(self):
        for error, message in (
            (ValueError("SOURCE_SECRET"), "model_load_failed"),
            (runtime.RuntimeFailure("runtime_version_mismatch"), "runtime_version_mismatch"),
        ):
            with patch.object(runtime, "_load_model", side_effect=error):
                with self.assertRaisesRegex(runtime.RuntimeFailure, message):
                    runtime.predict([self.title], self.model_dir, self.contract)

    def test_native_descriptors_are_silent_and_restored_after_success_and_error(self):
        source = f"""
import os
import sys
sys.path.insert(0, {str(Path(runtime.__file__).parent)!r})
import triage_gliner_runtime as runtime
os.write(1, b'stdout_before\\n')
os.write(2, b'stderr_before\\n')
for should_fail in (False, True):
    try:
        with runtime._quiet_dependencies():
            os.write(1, b'NATIVE_PRIVATE_SENTINEL\\n')
            os.write(2, b'NATIVE_PRIVATE_SENTINEL\\n')
            print('PYTHON_PRIVATE_SENTINEL')
            if should_fail:
                raise RuntimeError('synthetic failure')
    except RuntimeError:
        pass
os.write(1, b'stdout_after\\n')
os.write(2, b'stderr_after\\n')
"""
        completed = subprocess.run(
            [sys.executable, "-I", "-c", source], capture_output=True, text=True, timeout=30
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout, "stdout_before\nstdout_after\n")
        self.assertEqual(completed.stderr, "stderr_before\nstderr_after\n")

    def test_native_stdio_buffers_are_drained_before_descriptor_restoration(self):
        source = f"""
import ctypes
import sys
sys.path.insert(0, {str(Path(runtime.__file__).parent)!r})
import triage_gliner_runtime as runtime
native = ctypes.CDLL(None)
native.printf.argtypes = [ctypes.c_char_p]
native.printf.restype = ctypes.c_int
native.fflush.argtypes = [ctypes.c_void_p]
native.fflush.restype = ctypes.c_int
native.printf(b'native_before\\n')
for should_fail in (False, True):
    try:
        with runtime._quiet_dependencies():
            native.printf(b'BUFFERED_PRIVATE_SENTINEL\\n')
            if should_fail:
                raise RuntimeError('synthetic failure')
    except RuntimeError:
        pass
    native.fflush(None)
native.printf(b'native_after\\n')
native.fflush(None)
"""
        completed = subprocess.run(
            [sys.executable, "-I", "-c", source], capture_output=True, text=True, timeout=30
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout, "native_before\nnative_after\n")
        self.assertEqual(completed.stderr, "")

    def test_cli_reports_receipts_and_safe_failure_only(self):
        contract_path = self.directory / "contract.json"
        contract_path.write_text(json.dumps(self.contract), encoding="utf-8")
        arguments = ["--contract", str(contract_path), "--model-dir", str(self.model_dir)]
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(runtime.main(["verify", *arguments]), 0)
            self.assertEqual(runtime.main(["fetch", *arguments]), 0)
        self.assertNotIn("synthetic bytes", output.getvalue())
        with (
            patch.object(runtime.platform, "python_version", return_value="3.15.2"),
            redirect_stdout(io.StringIO()) as blocked_output,
            redirect_stderr(io.StringIO()) as blocked_errors,
        ):
            self.assertEqual(runtime.main(["fetch", *arguments]), 2)
            self.assertEqual(blocked_output.getvalue(), "")
            self.assertEqual(
                blocked_errors.getvalue(), "triage_gliner_runtime: asset_operation_failed\n"
            )
            self.assertEqual(runtime.main(["verify", *arguments]), 0)
        contract_path.write_text("SOURCE_SECRET", encoding="utf-8")
        errors = io.StringIO()
        with redirect_stderr(errors):
            self.assertEqual(runtime.main(["verify", *arguments]), 2)
        self.assertNotIn("SOURCE_SECRET", errors.getvalue())

    def test_direct_entrypoint_preserves_failure_status(self):
        contract_path = self.directory / "bad.json"
        contract_path.write_text("SOURCE_SECRET", encoding="utf-8")
        arguments = [
            runtime.__file__,
            "verify",
            "--contract",
            str(contract_path),
            "--model-dir",
            str(self.model_dir),
        ]
        with patch.object(sys, "argv", arguments), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                runpy.run_path(runtime.__file__, run_name="__main__")
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
