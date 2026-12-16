"""Exercise source integrity, bounded inference and truthful advisory receipts.

Inference adapters in this suite are explicitly fake. The optional pinned CPU
runtime has its own actual smoke receipt and is not installed in Strict Python.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import advisory_reranker as runner
import advisory_triage as triage


class FakeBackend:
    """A test double, never model qualification evidence."""

    def __init__(self, values=None):
        self.values = values
        self.versions = {"unit-test-adapter": "fake"}
        self.diagnostics = {"truncated_pairs": 0, "maximum_original_pair_tokens": 12}
        self.batches = []

    def predict(self, pairs):
        self.batches.append(pairs)
        return [-2.0] * len(pairs) if self.values is None else self.values


class RerankerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="advisory-reranker-test-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "conductor/work-packages").mkdir(parents=True)

    def request(self, count=1, *, renovate=False):
        items = [
            {
                "id": f"issue:{index}",
                "kind": "issue",
                "title": "Workflow timeout",
                "current_text": "Runner setup timeout",
                **({"actor_login": "renovate[bot]"} if renovate else {}),
            }
            for index in range(1, count + 1)
        ]
        return triage.prepare(
            {"schema_version": 1, "items": items},
            self.root,
            {
                "schema_version": 1,
                "candidates": [
                    {
                        "id": "label:ci",
                        "kind": "label",
                        "title": "CI",
                        "text": "Workflow runner timeout",
                        "labels": ["area:ci"],
                    }
                ],
            },
        )

    def run_fake(self, request, backend):
        with patch.object(runner, "cached_asset", return_value=self.root / "unused-model"):
            return runner.score_request(
                request, self.root / "cache", backend_factory=lambda *_: backend
            )

    def test_optional_libraries_are_absent_on_plain_module_import(self):
        command = (
            "import sys;sys.path.insert(0,sys.argv[1]);import advisory_reranker;"
            "assert not {'numpy','onnxruntime','tokenizers'} & set(sys.modules)"
        )
        result = subprocess.run(
            [sys.executable, "-c", command, str(runner.ROOT / "scripts")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_real_manifest_and_runtime_lock_are_bound(self):
        self.assertEqual(
            runner.load_model_lock(runner.MODEL_LOCK),
            hashlib.sha256(runner.MODEL_LOCK.read_bytes()).hexdigest(),
        )
        self.assertEqual(len(runner.ASSETS), 2)
        self.assertEqual(
            hashlib.sha256(runner.REQUIREMENTS.read_bytes()).hexdigest(),
            runner.REQUIREMENTS_SHA256,
        )

    def test_changed_model_source_runtime_and_asset_pins_fail(self):
        valid = json.loads(runner.MODEL_LOCK.read_text())
        for field, value in (
            ("schema_version", True),
            ("model_id", "another/model"),
            ("model_revision", "main"),
            ("source_url", "https://example.invalid/model"),
            ("license", "unknown"),
            ("assets", {}),
            ("runtime", {}),
        ):
            manifest = {**valid, field: value}
            path = self.root / "model-lock.json"
            path.write_text(json.dumps(manifest))
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.load_model_lock(path)
        path.write_text("[]")
        with self.assertRaises(ValueError):
            runner.load_model_lock(path)

    def test_changed_requirements_are_rejected_before_inference(self):
        changed = self.root / "requirements.lock"
        changed.write_bytes(runner.REQUIREMENTS.read_bytes() + b"\n")
        with patch.object(runner, "REQUIREMENTS", changed), self.assertRaises(ValueError):
            runner.load_model_lock(runner.MODEL_LOCK)

    def test_oversized_and_symlinked_inputs_fail(self):
        path = self.root / "input.json"
        path.write_bytes(b"1234")
        self.assertEqual(runner._read_bounded(path, 4), b"1234")
        with self.assertRaises(ValueError):
            runner._read_bounded(path, 3)
        link = self.root / "link"
        link.symlink_to(path)
        with self.assertRaises(ValueError):
            runner._read_bounded(link, 10)

    def test_nonregular_inputs_are_rejected_before_opening(self):
        fifo = self.root / "request.fifo"
        os.mkfifo(fifo)
        for path in (self.root, fifo, self.root / "missing.json"):
            with (
                self.subTest(path=path.name),
                patch.object(Path, "open") as opened,
                self.assertRaises(ValueError),
            ):
                runner._read_bounded(path, 1024)
            opened.assert_not_called()

    def test_duplicate_model_lock_keys_fail_at_every_object_depth(self):
        valid = json.dumps(json.loads(runner.MODEL_LOCK.read_text()))
        source = self.root / "model-lock.json"
        duplicate_bodies = (
            '{"schema_version":0,' + valid[1:],
            valid.replace('"runtime": {', '"runtime": {"python":"0",', 1),
        )
        for body in duplicate_bodies:
            self.assertNotEqual(body, valid)
            source.write_text(body)
            with self.subTest(body=body), self.assertRaises(ValueError):
                runner.load_model_lock(source)

    def test_duplicate_request_keys_fail_before_scoring_or_writing(self):
        valid = json.dumps(self.request(renovate=True))
        source = self.root / "request.json"
        source.write_text('{"advisory_only":false,' + valid[1:])
        output = self.root / "scores.json"
        args = [
            "--request",
            str(source),
            "--output",
            str(output),
            "--cache-dir",
            str(self.root / "cache"),
            "--offline",
        ]
        with (
            patch.object(runner, "score_request") as score,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(runner.main(args), 1)
        score.assert_not_called()
        self.assertFalse(output.exists())

    def test_complete_bounded_batches_preserve_request_and_candidate_identity(self):
        request = self.request(9)
        original = copy.deepcopy(request)
        backend = FakeBackend()
        receipt = self.run_fake(request, backend)
        self.assertEqual([len(batch) for batch in backend.batches], [8, 1])
        self.assertEqual(
            backend.batches[0][0], (request["items"][0]["query"], "Workflow runner timeout")
        )
        self.assertEqual(request, original)
        self.assertEqual(receipt["request_sha256"], request["request_sha256"])
        self.assertEqual(
            [(row["item_id"], row["candidate_id"]) for row in receipt["scores"]],
            [(item["id"], "label:ci") for item in request["items"]],
        )
        self.assertTrue(receipt["metadata"]["model_executed"])
        self.assertEqual(receipt["metadata"]["calibration"], "not_established")
        self.assertEqual(receipt["metadata"]["repository_accuracy"], "not_established")
        self.assertEqual(receipt["metadata"]["score_semantics"], "uncalibrated_relevance_logit")
        self.assertEqual(receipt["metadata"]["tokenization"], backend.diagnostics)
        self.assertGreaterEqual(receipt["metadata"]["elapsed_seconds"], 0)
        self.assertGreater(receipt["metadata"]["process_peak_rss_bytes"], 0)
        self.assertEqual(len(triage.finish(request, receipt)["items"]), 9)

    def test_zero_pairs_neither_loads_models_nor_claims_inference(self):
        request = self.request(renovate=True)
        with (
            patch.object(runner, "cached_asset") as cache,
            patch.object(
                runner.importlib, "import_module", side_effect=AssertionError("optional import")
            ),
        ):
            receipt = runner.score_request(request, self.root / "cache", offline=True)
        cache.assert_not_called()
        self.assertFalse(receipt["metadata"]["model_executed"])
        self.assertEqual(receipt["scores"], [])
        self.assertEqual(receipt["metadata"]["versions"], {})
        self.assertEqual(receipt["metadata"]["inference_seconds"], 0)
        self.assertEqual(len(triage.finish(request, receipt)["items"]), 1)

    def test_tampered_request_is_rejected_before_source_access(self):
        request = self.request()
        request["items"][0]["query"] += " tampered"
        with patch.object(runner, "load_model_lock") as load, self.assertRaises(ValueError):
            runner.score_request(request, self.root / "cache")
        load.assert_not_called()

    def test_partial_extra_nonfinite_and_boolean_scores_fail(self):
        request = self.request()
        for values in ([], [1, 2], [float("nan")], [float("inf")], [True], ["invented"]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.run_fake(request, FakeBackend(values))

    def test_no_partial_success_when_a_later_batch_fails(self):
        backend = FakeBackend()
        backend.predict = Mock(side_effect=[[-2.0] * 8, [float("nan")]])
        with self.assertRaises(ValueError):
            self.run_fake(self.request(9), backend)

    def test_pair_count_defence_holds_before_asset_loading(self):
        request = self.request()
        with (
            patch.object(runner, "MAX_PAIRS", 0),
            patch.object(runner, "cached_asset") as cache,
            self.assertRaises(ValueError),
        ):
            runner.score_request(request, self.root / "cache")
        cache.assert_not_called()

    def test_cli_writes_a_complete_new_receipt_and_preserves_existing_output(self):
        request_path = self.root / "request.json"
        request_path.write_text(json.dumps(self.request(renovate=True)))
        output = self.root / "receipts/scores.json"
        args = [
            "--request",
            str(request_path),
            "--output",
            str(output),
            "--cache-dir",
            str(self.root / "cache"),
            "--offline",
        ]
        self.assertEqual(runner.main(args), 0)
        before = output.read_bytes()
        self.assertFalse(json.loads(before)["metadata"]["model_executed"])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(runner.main(args), 1)
        self.assertEqual(output.read_bytes(), before)
        self.assertFalse((self.root / "cache").exists())

    def test_cli_invalid_request_missing_dependencies_and_io_do_not_write(self):
        source = self.root / "request.json"
        output = self.root / "scores.json"
        args = [
            "--request",
            str(source),
            "--output",
            str(output),
            "--cache-dir",
            str(self.root / "cache"),
        ]
        for body in ("[]", "not JSON", "{}"):
            source.write_text(body)
            with self.subTest(body=body), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(runner.main(args), 1)
            self.assertFalse(output.exists())
        source.write_text(json.dumps(self.request()))
        for error in (ModuleNotFoundError("optional library"), OSError("connection failed")):
            stderr = io.StringIO()
            with (
                patch.object(runner, "score_request", side_effect=error),
                contextlib.redirect_stderr(stderr),
            ):
                self.assertEqual(runner.main(args), 1)
            self.assertNotIn(str(error), stderr.getvalue())
            self.assertFalse(output.exists())


class AssetCacheTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="advisory-model-cache-test-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.body = b"synthetic asset" * 6000
        self.name = "tokenizer.json"
        self.target = self.root / runner.MODEL_REVISION / self.name
        pins = {
            self.name: {
                "size_bytes": len(self.body),
                "sha256": hashlib.sha256(self.body).hexdigest(),
            }
        }
        self.pins = patch.object(runner, "ASSETS", pins)
        self.pins.start()
        self.addCleanup(self.pins.stop)

    def test_immutable_download_is_atomic_and_offline_reuse_checks_bytes(self):
        with patch.object(
            runner.urllib.request, "urlopen", return_value=io.BytesIO(self.body)
        ) as fetch:
            path = runner.cached_asset(self.root, self.name, offline=False)
        fetch.assert_called_once_with(
            f"https://huggingface.co/{runner.MODEL_ID}/resolve/{runner.MODEL_REVISION}/{self.name}",
            timeout=30,
        )
        self.assertEqual(path.read_bytes(), self.body)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        with patch.object(runner.urllib.request, "urlopen") as fetch:
            self.assertEqual(runner.cached_asset(self.root, self.name, offline=True), path)
        fetch.assert_not_called()
        path.write_bytes(b"x" * len(self.body))
        with self.assertRaises(ValueError):
            runner.cached_asset(self.root, self.name, offline=True)

    def test_missing_offline_unknown_path_and_nonregular_cache_fail(self):
        for name, offline in ((self.name, True), ("../model.onnx", False)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                runner.cached_asset(self.root, name, offline=offline)
        self.target.mkdir(parents=True)
        with self.assertRaises(ValueError):
            runner.cached_asset(self.root, self.name, offline=True)

    def test_truncated_oversized_wrong_digest_and_failed_downloads_leave_no_cache(self):
        for body in (self.body[:-1], self.body + b"x", b"x" * len(self.body)):
            with (
                self.subTest(size=len(body)),
                patch.object(runner.urllib.request, "urlopen", return_value=io.BytesIO(body)),
                self.assertRaises(ValueError),
            ):
                runner.cached_asset(self.root, self.name, offline=False)
            self.assertEqual(list(self.target.parent.iterdir()), [])
        with (
            patch.object(runner.urllib.request, "urlopen", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            runner.cached_asset(self.root, self.name, offline=False)
        self.assertEqual(list(self.target.parent.iterdir()), [])
        with (
            patch.object(runner.tempfile, "NamedTemporaryFile", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            runner.cached_asset(self.root, self.name, offline=False)
        self.assertFalse(self.target.exists())

    def test_symlinked_asset_and_parent_are_rejected_without_following_them(self):
        outside = self.root / "outside"
        outside.write_bytes(self.body)
        self.target.parent.mkdir()
        self.target.symlink_to(outside)
        with self.assertRaises(ValueError):
            runner.cached_asset(self.root, self.name, offline=True)
        self.target.unlink()
        self.target.parent.rmdir()
        destination = self.root / "elsewhere"
        destination.mkdir()
        self.target.parent.symlink_to(destination, target_is_directory=True)
        with self.assertRaises(ValueError):
            runner.cached_asset(self.root, self.name, offline=False)
        self.assertEqual(outside.read_bytes(), self.body)
        self.assertEqual(list(destination.iterdir()), [])


class RuntimeAdapterTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.session.get_inputs.return_value = [
            SimpleNamespace(
                name=name, type="tensor(int64)", shape=["batch_size", "sequence_length"]
            )
            for name in ("input_ids", "attention_mask", "token_type_ids")
        ]
        self.session.get_outputs.return_value = [
            SimpleNamespace(name="logits", type="tensor(float)", shape=["batch_size", 1])
        ]
        self.session.run.return_value = [
            SimpleNamespace(shape=(2, 1), tolist=lambda: [[-2.0], [-9.0]])
        ]
        self.options = SimpleNamespace()
        self.compiled = Mock()
        self.compiled.encode_batch.side_effect = lambda pairs, **kwargs: [
            SimpleNamespace(
                ids=[101] * (600 if kwargs and index == 1 else 3),
                attention_mask=[1, 1, 1],
                type_ids=[0, 1, 1],
            )
            for index, _ in enumerate(pairs)
        ]
        self.tokenizer = SimpleNamespace(compile=lambda: self.compiled)
        self.numpy = SimpleNamespace(
            asarray=Mock(side_effect=lambda rows, dtype: rows), int64="int64"
        )
        self.onnx = SimpleNamespace(
            SessionOptions=lambda: self.options,
            ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL="sequential"),
            InferenceSession=Mock(return_value=self.session),
        )
        self.tokens = SimpleNamespace(
            Tokenizer=SimpleNamespace(from_file=Mock(return_value=self.tokenizer)),
            Padding=lambda **kwargs: kwargs,
            Truncation=lambda **kwargs: kwargs,
        )
        self.modules = {"numpy": self.numpy, "onnxruntime": self.onnx, "tokenizers": self.tokens}

    def backend(self):
        with (
            patch.object(runner, "runtime_versions", return_value={"adapter": "fake"}),
            patch.object(runner.importlib, "import_module", side_effect=self.modules.__getitem__),
        ):
            return runner.OnnxBackend(Path("model.onnx"), Path("tokenizer.json"))

    def test_direct_adapter_uses_all_bert_inputs_cpu_bounds_and_raw_logits(self):
        backend = self.backend()
        pairs = [("CI failure", "CI maintenance"), ("CI failure", "Unrelated science")]
        self.assertEqual(backend.predict(pairs), [-2.0, -9.0])
        self.assertEqual(self.options.intra_op_num_threads, 2)
        self.assertEqual(self.options.inter_op_num_threads, 1)
        self.assertEqual(
            self.onnx.InferenceSession.call_args.kwargs["providers"], ["CPUExecutionProvider"]
        )
        self.assertEqual(self.tokenizer.truncation["max_length"], 512)
        self.assertEqual(self.tokenizer.padding["pad_id"], 0)
        output_names, feed = self.session.run.call_args.args
        self.assertEqual(output_names, ["logits"])
        self.assertEqual(set(feed), {"input_ids", "attention_mask", "token_type_ids"})
        self.assertEqual(feed["token_type_ids"], [[0, 1, 1], [0, 1, 1]])
        self.assertTrue(
            all(call.kwargs["dtype"] == "int64" for call in self.numpy.asarray.call_args_list)
        )
        self.assertEqual(
            backend.diagnostics, {"truncated_pairs": 1, "maximum_original_pair_tokens": 600}
        )

    def test_changed_graph_or_result_shape_is_rejected(self):
        self.session.get_inputs.return_value[0].type = "tensor(float)"
        with self.assertRaises(ValueError):
            self.backend()
        self.session.get_inputs.return_value[0].type = "tensor(int64)"
        self.session.get_outputs.return_value[0].shape = ["batch_size", 2]
        with self.assertRaises(ValueError):
            self.backend()
        self.session.get_outputs.return_value[0].shape = ["batch_size", 1]
        backend = self.backend()
        self.session.run.return_value[0].shape = (2, 2)
        with self.assertRaises(ValueError):
            backend.predict([("query", "candidate")])

    def test_wrong_python_platform_or_architecture_is_rejected(self):
        for version, system, machine in (
            ((3, 11), "linux", "x86_64"),
            ((3, 12), "darwin", "x86_64"),
            ((3, 12), "linux", "aarch64"),
        ):
            with (
                self.subTest(version=version, system=system, machine=machine),
                patch.object(runner.sys, "version_info", version),
                patch.object(runner.sys, "platform", system),
                patch.object(runner.platform, "machine", return_value=machine),
                self.assertRaises(ValueError),
            ):
                runner.runtime_versions()

    def test_runtime_checks_installed_versions_against_the_whole_optional_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "runtime.lock"
            lock.write_text("numpy==2.5.5 --hash=sha256:" + "a" * 64 + "\n")
            with (
                patch.object(runner, "REQUIREMENTS", lock),
                patch.object(runner.sys, "version_info", (3, 12)),
                patch.object(runner.sys, "platform", "linux"),
                patch.object(runner.platform, "machine", return_value="x86_64"),
                patch.object(runner.importlib.metadata, "version", return_value="2.5.5"),
            ):
                self.assertEqual(runner.runtime_versions(), {"numpy": "2.5.5"})
                with (
                    patch.object(runner.importlib.metadata, "version", return_value="0.0"),
                    self.assertRaises(ValueError),
                ):
                    runner.runtime_versions()
                lock.write_text("numpy>=2\n")
                with self.assertRaises(ValueError):
                    runner.runtime_versions()


if __name__ == "__main__":
    unittest.main()
