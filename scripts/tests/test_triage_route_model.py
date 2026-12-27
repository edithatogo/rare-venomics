"""CPU routing tests use fake weights, tokenizers and network responses."""

from __future__ import annotations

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
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import triage_route_model as router

ROOT = Path(__file__).resolve().parents[2]
# Fixed invented public test input, never a credential or real request.
SYNTHETIC_TEXT = "Invented routing fixture: this text must not appear in outputs."
ROUTE_NAMES = sorted(router.ROUTE_IDS)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def basis(index: int) -> tuple[float, ...]:
    return tuple(float(position == index) for position in range(router.DIMENSIONS))


def policy() -> dict:
    return {
        "schema_version": 1,
        "repository": router.REPOSITORY,
        "repository_id": router.REPOSITORY_ID,
        "mode": "observe_only",
        "max_items": 100,
        "max_text_chars": 4000,
        "max_title_chars": 512,
        "max_body_chars": 32000,
        "routes": [
            {"id": name, "description": f"Reference {name}", "examples": [f"Example {name}"]}
            for name in ROUTE_NAMES
        ],
    }


class FakeBackend:
    def __init__(self) -> None:
        self.seen: list[str] = []
        self.case_result = router.Embedding(basis(ROUTE_NAMES.index("documentation")), 5, False)
        self.case_error: Exception | None = None
        self.reference_truncated = False

    def embed(self, text: str) -> router.Embedding:
        self.seen.append(text)
        if text.startswith("Reference "):
            name = text.splitlines()[0].removeprefix("Reference ")
            return router.Embedding(basis(ROUTE_NAMES.index(name)), 5, self.reference_truncated)
        if self.case_error:
            raise self.case_error
        return self.case_result


class RoutingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.requests = self.root / "requests.json"
        self.routes = self.root / "routes.json"
        self.models = self.root / "models.json"
        self.output = self.root / "predictions.json"
        self.cache = self.root / "cache"
        self.policy = policy()
        self.manifest = json.loads((ROOT / "conductor/triage-models.json").read_text())
        self.write(self.routes, self.policy)
        self.write(self.models, self.manifest)
        self.request_data = {
            "schema_version": 1,
            "source_revision": "a" * 40,
            "policy_sha256": hashlib.sha256(self.routes.read_bytes()).hexdigest(),
            "cases_sha256": "b" * 64,
            "cases": [self.case("issue-1", SYNTHETIC_TEXT)],
        }
        self.write(self.requests, self.request_data)
        self.backend = FakeBackend()
        self.factory = Mock(return_value=self.backend)

    @staticmethod
    def write(path: Path, value: object) -> None:
        path.write_text(json.dumps(value), encoding="utf-8")

    @staticmethod
    def case(case_id: str, text: str) -> dict:
        return {"case_id": case_id, "input_sha256": digest(text), "text": text}

    def execute(self, **kwargs):
        return router.run(
            self.requests,
            self.routes,
            self.models,
            self.output,
            self.cache,
            factory=self.factory,
            **kwargs,
        )

    def set_cases(self, cases: list[dict]) -> None:
        self.request_data["cases"] = cases
        self.write(self.requests, self.request_data)

    def test_candidate_contract_provenance_and_nondisclosure(self) -> None:
        result, receipt = self.execute()
        self.assertEqual(
            result,
            {
                "schema_version": 1,
                "policy_sha256": self.request_data["policy_sha256"],
                "cases_sha256": "b" * 64,
                "predictions": [
                    {
                        "case_id": "issue-1",
                        "input_sha256": digest(SYNTHETIC_TEXT),
                        "status": "ok",
                        "route": "documentation",
                    }
                ],
            },
        )
        self.assertEqual(receipt["model_revision"], self.manifest["models"][0]["revision"])
        self.assertEqual(
            receipt["requests_sha256"], hashlib.sha256(self.requests.read_bytes()).hexdigest()
        )
        self.assertEqual(
            receipt["models_sha256"], hashlib.sha256(self.models.read_bytes()).hexdigest()
        )
        self.assertEqual(receipt["source_revision"], "a" * 40)
        self.assertEqual(receipt["score_kind"], "cosine_similarity")
        self.assertFalse(receipt["calibrated"])
        self.assertTrue(receipt["candidate_only"])
        self.assertEqual(receipt["cases"][0]["cosine_similarity"], 1.0)
        self.assertEqual(receipt["cases"][0]["cosine_margin"], 1.0)
        self.assertEqual(receipt["model_calls"], 8)
        self.assertEqual(receipt["runtime_status"], "ready")
        self.assertIsNone(receipt["runtime_failure"])
        for path in (self.output, self.root / "predictions.receipt.json"):
            self.assertNotIn(SYNTHETIC_TEXT, path.read_text())
            self.assertNotIn("Reference ", path.read_text())
        self.assertFalse(self.cache.exists())

    def test_empty_or_invalid_requests_never_load_model(self) -> None:
        invalid = [
            {**self.case("issue-1", SYNTHETIC_TEXT), "input_sha256": "0" * 64},
            self.case("pr-2", "x" * 4001),
            self.case("issue-3", " \n "),
        ]
        for cases in ([], invalid):
            with self.subTest(count=len(cases)):
                self.set_cases(cases)
                result, receipt = self.execute(offline=True)
                self.assertTrue(all(row["status"] == "invalid" for row in result["predictions"]))
                self.assertEqual(receipt["model_calls"], 0)
                self.assertEqual(receipt["runtime_status"], "not_requested")
        self.factory.assert_not_called()

    def test_mixed_cases_only_send_valid_text_to_backend(self) -> None:
        self.set_cases(
            [
                {**self.case("pr-2", "do not embed this"), "input_sha256": "0" * 64},
                self.case("issue-1", SYNTHETIC_TEXT),
            ]
        )
        result, _ = self.execute()
        self.assertEqual([row["status"] for row in result["predictions"]], ["invalid", "ok"])
        self.assertNotIn("do not embed this", self.backend.seen)

    def test_changed_model_is_rejected_before_loading_any_assets(self):
        self.request_data.update(
            schema_version=2, models_sha256=hashlib.sha256(self.models.read_bytes()).hexdigest()
        )
        self.write(self.requests, self.request_data)
        self.models.write_bytes(self.models.read_bytes() + b" ")
        with self.assertRaisesRegex(router.InputError, "preflight_model_mismatch"):
            self.execute()
        self.factory.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_token_truncation_abstains(self) -> None:
        self.backend.case_result = router.Embedding(basis(0), 512, True)
        result, receipt = self.execute()
        self.assertEqual(result["predictions"][0]["status"], "invalid")
        self.assertNotIn("route", result["predictions"][0])
        self.assertTrue(receipt["cases"][0]["truncated"])
        self.assertEqual(receipt["cases"][0]["token_count"], 512)

    def test_bad_reference_and_bad_case_vectors_abstain(self) -> None:
        bad = [
            router.Embedding((1.0,), 1, False),
            router.Embedding((float("nan"),) * 384, 1, False),
            router.Embedding((0.0,) * 384, 1, False),
            router.Embedding((1e308,) * 384, 1, False),
            router.Embedding((True,) * 384, 1, False),
            router.Embedding(basis(0), 0, False),
            router.Embedding(basis(0), True, False),
            router.Embedding(basis(0), 513, False),
            router.Embedding(basis(0), 3, 1),
            router.Embedding((1.0,) * 384, 3, False),
        ]
        for embedding in bad:
            with self.subTest(embedding=repr(embedding)[:50]):
                self.backend.case_result = embedding
                result, _ = self.execute()
                self.assertEqual(result["predictions"][0]["status"], "unavailable")
        self.backend.reference_truncated = True
        result, receipt = self.execute()
        self.assertEqual(result["predictions"][0]["status"], "unavailable")
        self.assertEqual(receipt["runtime_status"], "unavailable")
        self.assertEqual(
            receipt["runtime_failure"],
            {"stage": "route_embedding", "reason": "route_reference_truncated"},
        )

    def test_backend_failure_does_not_echo_exception_or_input(self) -> None:
        self.factory.side_effect = RuntimeError(SYNTHETIC_TEXT)
        result, receipt = self.execute()
        self.assertEqual(result["predictions"][0]["status"], "unavailable")
        self.assertNotIn(SYNTHETIC_TEXT, json.dumps(receipt))
        self.assertEqual(receipt["model_calls"], 0)
        self.assertEqual(
            receipt["runtime_failure"],
            {"stage": "backend_initialization", "reason": "runtime_error"},
        )
        self.factory.side_effect = None
        self.backend.case_error = RuntimeError(SYNTHETIC_TEXT)
        result, receipt = self.execute()
        self.assertEqual(result["predictions"][0]["status"], "unavailable")
        self.assertNotIn(SYNTHETIC_TEXT, json.dumps(receipt))
        self.assertEqual(
            receipt["cases"][0]["failure"],
            {"stage": "case_embedding", "reason": "runtime_error"},
        )

    def test_failure_categories_never_export_provider_messages(self) -> None:
        controlled = (
            "asset_integrity",
            "asset_unavailable",
            "offline_cache_miss",
            "runtime_version_mismatch",
            "unexpected_provider",
            "unexpected_model_inputs",
            "unexpected_model_output",
            "unsupported_environment",
            "invalid_embedding",
            "invalid_tokens",
            "route_reference_truncated",
            "ambiguous_scores",
        )
        for reason in controlled:
            self.assertEqual(router._failure_reason(router.ModelUnavailable(reason)), reason)
        examples = (
            (MemoryError(SYNTHETIC_TEXT), "memory_error"),
            (ImportError(SYNTHETIC_TEXT), "import_error"),
            (AttributeError(SYNTHETIC_TEXT), "attribute_error"),
            (RuntimeError(SYNTHETIC_TEXT), "runtime_error"),
            (router.ModelUnavailable(SYNTHETIC_TEXT), "runtime_error"),
            (router.ModelUnavailable(), "runtime_error"),
            (router.ModelUnavailable([]), "runtime_error"),
            (router.ModelUnavailable("asset_integrity", SYNTHETIC_TEXT), "runtime_error"),
        )
        for error, reason in examples:
            with self.subTest(reason=reason, error_type=type(error).__name__):
                self.factory.side_effect = error
                _, receipt = self.execute()
                self.assertEqual(
                    receipt["runtime_failure"],
                    {"stage": "backend_initialization", "reason": reason},
                )
                self.assertNotIn(SYNTHETIC_TEXT, json.dumps(receipt))

    def test_timeout_during_reference_and_case_embedding(self) -> None:
        counter = [0]

        def startup_clock() -> float:
            counter[0] += 1
            return 0.0 if counter[0] == 1 else 400.0

        result, receipt = self.execute(clock=startup_clock)
        self.assertEqual(result["predictions"][0]["status"], "timeout")
        self.assertEqual(receipt["runtime_status"], "timeout")
        self.assertEqual(receipt["model_calls"], 0)

        clock_value = [0.0]
        original = self.backend.embed

        def expire_after_case(text: str):
            embedded = original(text)
            if text == SYNTHETIC_TEXT:
                clock_value[0] = 400.0
            return embedded

        with patch.object(self.backend, "embed", side_effect=expire_after_case):
            result, _ = self.execute(clock=lambda: clock_value[0])
        self.assertEqual(result["predictions"][0]["status"], "timeout")
        clock_value[0] = 0.0

        def expire_after_references(text: str):
            embedded = original(text)
            if text.startswith(f"Reference {ROUTE_NAMES[-1]}\n"):
                clock_value[0] = 400.0
            return embedded

        with patch.object(self.backend, "embed", side_effect=expire_after_references):
            result, receipt = self.execute(clock=lambda: clock_value[0])
        self.assertEqual(result["predictions"][0]["status"], "timeout")
        self.assertEqual(receipt["model_calls"], 7)

    def test_request_envelope_rejects_wrong_bindings_and_extra_text(self) -> None:
        mutations = [
            {"policy_sha256": "0" * 64},
            {"source_revision": "main"},
            {"cases_sha256": "wrong"},
            {"schema_version": True},
            {"extra": SYNTHETIC_TEXT},
            {"cases": [self.case("issue-1", SYNTHETIC_TEXT)] * 2},
            {"cases": [self.case("issue-1", SYNTHETIC_TEXT)] * 101},
            {"cases": [self.case("../escape", SYNTHETIC_TEXT)]},
            {"cases": [{**self.case("issue-1", SYNTHETIC_TEXT), "text": None}]},
            {"cases": [{**self.case("issue-1", SYNTHETIC_TEXT), "input_sha256": "bad"}]},
            {"cases": [{**self.case("issue-1", SYNTHETIC_TEXT), "extra": SYNTHETIC_TEXT}]},
            {"cases": [None]},
            {"cases": None},
        ]
        for change in mutations:
            with self.subTest(change=list(change)):
                self.write(self.requests, {**self.request_data, **change})
                with self.assertRaises(router.InputError):
                    self.execute()
        self.factory.assert_not_called()

    def test_malformed_json_is_rejected_without_model_calls(self) -> None:
        bad = [
            b'{"x":1,"x":2}',
            b'{"x":NaN}',
            b"[1]",
            b"{",
            b"\xff",
            b" " * (router.MAX_JSON_BYTES + 1),
            b"[" * 2000 + b"]" * 2000,
        ]
        for raw in bad:
            with self.subTest(prefix=raw[:15]):
                self.requests.write_bytes(raw)
                with self.assertRaises(router.InputError):
                    self.execute()
        self.requests.unlink()
        with self.assertRaises(router.InputError):
            self.execute()
        self.factory.assert_not_called()

    def test_policy_requires_closed_route_catalogue_and_bounded_references(self) -> None:
        for change in (
            {"mode": "act"},
            {"max_items": True},
            {"unknown": SYNTHETIC_TEXT},
            {"routes": self.policy["routes"][:-1]},
            {"routes": [self.policy["routes"][0]] * 7},
        ):
            with self.subTest(change=list(change)):
                with self.assertRaises(router.InputError):
                    router._policy({**self.policy, **change})
        for change in (
            {"id": "invented"},
            {"description": ""},
            {"description": "x" * 4001},
            {"examples": [1]},
            {"examples": None},
            {"examples": ["x"] * 9},
            {"examples": [" "]},
            {"extra": "x"},
        ):
            with self.subTest(change=list(change)):
                value = copy.deepcopy(self.policy)
                value["routes"][0].update(change)
                with self.assertRaises(router.InputError):
                    router._policy(value)

    def test_manifest_rejects_enabled_comparator_and_mutable_or_unsafe_assets(self) -> None:
        self.assertEqual(
            router._model(self.manifest).revision, "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
        )
        for change in (
            {"schema_version": True},
            {"mode": "act"},
            {"active_model": "arch"},
            {"models": []},
            {"models": self.manifest["models"] * 2},
        ):
            with self.subTest(change=list(change)):
                with self.assertRaises(router.InputError):
                    router._model({**self.manifest, **change})
        comparator = copy.deepcopy(self.manifest)
        comparator["models"][1]["enabled"] = True
        with self.assertRaises(router.InputError):
            router._model(comparator)
        for change in (
            {"enabled": False},
            {"repository": "other/model"},
            {"runtime": {}},
            {"license": {"id": "unknown"}},
            {"kind": "generator"},
            {"revision": "main"},
            {"files": []},
            {"files": self.manifest["models"][0]["files"][:-1]},
        ):
            with self.subTest(change=list(change)):
                value = copy.deepcopy(self.manifest)
                value["models"][0].update(change)
                with self.assertRaises(router.InputError):
                    router._model(value)
        for change in (
            {"path": "../escape"},
            {"size": 0},
            {"size": True},
            {"size": 140_000_001},
            {"sha256": "invalid"},
            {"extra": 1},
        ):
            with self.subTest(change=change):
                value = copy.deepcopy(self.manifest)
                value["models"][0]["files"][0].update(change)
                with self.assertRaises(router.InputError):
                    router._model(value)
        value = copy.deepcopy(self.manifest)
        value["models"][0]["files"][0]["size"] = 140_000_000
        with self.assertRaises(router.InputError):
            router._model(value)

    def test_paths_reject_symlinks_and_overwriting_requests(self) -> None:
        link = self.root / "linked.json"
        link.symlink_to(self.requests)
        with self.assertRaises(router.InputError):
            router._read_json(link)
        directory_link = self.root / "linked-directory"
        directory_link.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(router.InputError):
            router._read_json(directory_link / "requests.json")
        with self.assertRaises(router.InputError):
            router.run(self.requests, self.routes, self.models, self.requests, self.cache)
        output = self.root / "requests.receipt.json"
        self.write(output, self.request_data)
        with self.assertRaises(router.InputError):
            router.run(output, self.routes, self.models, self.requests, self.cache)

    def test_main_exit_codes_and_controlled_diagnostics(self) -> None:
        arguments = [
            "--requests",
            str(self.requests),
            "--routes",
            str(self.routes),
            "--models",
            str(self.models),
            "--output",
            str(self.output),
            "--cache-dir",
            str(self.cache),
        ]
        with patch.object(router, "create_backend", self.factory):
            self.assertEqual(router.main(arguments), 0)
        for receipt in (
            {"runtime_status": "unavailable", "cases": []},
            {"runtime_status": "ready", "cases": [{"status": "timeout"}]},
        ):
            with patch.object(router, "run", return_value=({}, receipt)):
                with patch("sys.stderr", new_callable=io.StringIO) as stderr:
                    self.assertEqual(router.main(arguments), 1)
                    self.assertEqual(stderr.getvalue(), "triage_route_model: model_unavailable\n")
        self.requests.write_text('{"fixture":' + SYNTHETIC_TEXT, encoding="utf-8")
        with patch("sys.stderr", new_callable=io.StringIO) as stderr:
            self.assertEqual(router.main(arguments), 2)
            self.assertNotIn(SYNTHETIC_TEXT, stderr.getvalue())

    def test_module_cli_dry_run_uses_no_optional_imports_or_model_assets(self) -> None:
        self.set_cases([])
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/triage_route_model.py"),
                "--requests",
                str(self.requests),
                "--routes",
                str(self.routes),
                "--models",
                str(self.models),
                "--output",
                str(self.output),
                "--cache-dir",
                str(self.cache),
                "--offline",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(self.output.read_text())["predictions"], [])
        self.assertFalse(self.cache.exists())


class AssetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.payload = b"fake model bytes"
        self.asset = router.Asset(
            "onnx/model.onnx", len(self.payload), hashlib.sha256(self.payload).hexdigest()
        )
        self.model = router.Model("a" * 40, (self.asset,))

    def test_download_and_cache_use_immutable_url_and_verify_all_bytes(self) -> None:
        with patch.object(router, "urlopen", return_value=io.BytesIO(self.payload)) as network:
            files = router._assets(self.model, self.root, False)
        expected_url = (
            f"https://huggingface.co/{router.MODEL_REPOSITORY}/resolve/{'a' * 40}/onnx/model.onnx"
        )
        network.assert_called_once_with(expected_url, timeout=30)
        self.assertEqual(files["onnx/model.onnx"].read_bytes(), self.payload)
        with patch.object(router, "urlopen") as network:
            self.assertEqual(router._assets(self.model, self.root, True), files)
        network.assert_not_called()
        files["onnx/model.onnx"].write_bytes(b"x" * len(self.payload))
        with self.assertRaisesRegex(router.ModelUnavailable, "^asset_integrity$"):
            router._assets(self.model, self.root, False)

    def test_offline_cache_miss_never_uses_network(self) -> None:
        with patch.object(router, "urlopen") as network:
            with self.assertRaisesRegex(router.ModelUnavailable, "^offline_cache_miss$"):
                router._assets(self.model, self.root, True)
        network.assert_not_called()

    def test_wrong_hash_size_and_failed_downloads_leave_no_partial_file(self) -> None:
        target = self.root / "model"
        for content in (b"short", self.payload + b"too long", b"x" * len(self.payload)):
            with self.subTest(content=content):
                with patch.object(router, "urlopen", return_value=io.BytesIO(content)):
                    with self.assertRaisesRegex(router.ModelUnavailable, "^asset_integrity$"):
                        router._download(self.model, self.asset, target)
                self.assertEqual(list(self.root.iterdir()), [])
        with patch.object(router, "urlopen", side_effect=URLError(SYNTHETIC_TEXT)):
            with self.assertRaisesRegex(router.ModelUnavailable, "^asset_unavailable$"):
                router._download(self.model, self.asset, target)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_wrong_cached_size_missing_or_symlink_assets_are_rejected(self) -> None:
        self.assertFalse(router._matches(self.root / "missing", self.asset))
        self.assertFalse(router._matches(self.root, self.asset))
        path = self.root / "wrong"
        path.write_bytes(b"short")
        self.assertFalse(router._matches(path, self.asset))
        symlink = self.root / "link"
        symlink.symlink_to(path)
        with self.assertRaises(router.InputError):
            router._matches(symlink, self.asset)

    def test_real_backend_gate_allows_only_hosted_cpu_and_temporary_cache(self) -> None:
        environment = {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "GITHUB_REPOSITORY": router.REPOSITORY,
            "RUNNER_OS": "Linux",
            "RUNNER_ARCH": "X64",
            "RUNNER_TEMP": str(self.root),
        }
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(router.ModelUnavailable, "^unsupported_environment$"):
                router.create_backend(self.model, self.root, True)
        with patch.dict(os.environ, environment, clear=True):
            with self.assertRaises(router.ModelUnavailable):
                router.create_backend(self.model, self.root.parent / "outside", True)
            with patch.object(router, "_assets", return_value={}) as assets:
                with patch.object(router, "BgeBackend") as backend:
                    self.assertIs(
                        router.create_backend(self.model, self.root, True), backend.return_value
                    )
                    assets.assert_called_once_with(self.model, self.root, True)


class BackendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.vector = [3.0, 4.0, *([0.0] * 382)]
        self.tensor = Mock()
        self.tensor.shape = (1, 3, 384)
        self.tensor.__getitem__ = Mock(return_value=SimpleNamespace(tolist=lambda: self.vector))
        self.session = Mock()
        self.session.get_providers.return_value = ["CPUExecutionProvider"]
        self.session.get_inputs.return_value = [
            SimpleNamespace(name=name) for name in ("input_ids", "attention_mask", "token_type_ids")
        ]

        def run(_output_names: object, feed: dict[str, tuple[list[list[int]], str]]) -> list[Mock]:
            shapes = {(len(batch), len(batch[0])) for batch, _dtype in feed.values()}
            self.assertEqual(len(shapes), 1, "ONNX input shapes must agree")
            self.assertEqual(next(iter(shapes))[0], 1)
            return [self.tensor]

        self.session.run.side_effect = run
        self.options = SimpleNamespace()
        self.ort = Mock()
        self.ort.SessionOptions.return_value = self.options
        self.ort.InferenceSession.return_value = self.session
        self.ort.ExecutionMode.ORT_SEQUENTIAL = "sequential"
        self.encoded = SimpleNamespace(
            ids=[101, 42, 102], attention_mask=[1, 1, 1], type_ids=[0, 0, 0]
        )
        self.original = SimpleNamespace(ids=[101, 42, 102])
        self.compiled = Mock(spec_set=["encode"])
        self.compiled.encode.side_effect = lambda *_args, **kwargs: (
            self.original if kwargs.get("truncation", "default") is None else self.encoded
        )
        self.tokenizer = Mock(spec_set=["compile", "truncation"])
        self.tokenizer.compile.return_value = self.compiled
        self.tokenizers = Mock(spec_set=["Tokenizer", "Truncation", "set_max_threads"])
        self.tokenizers.Tokenizer.from_file.return_value = self.tokenizer
        self.numpy = Mock()
        self.numpy.asarray.side_effect = lambda value, dtype: (value, dtype)
        modules = {"numpy": self.numpy, "onnxruntime": self.ort, "tokenizers": self.tokenizers}
        self.addCleanup(patch.stopall)
        patch.object(router.importlib, "import_module", side_effect=modules.__getitem__).start()
        patch.object(
            router.importlib.metadata, "version", side_effect=router.RUNTIME.__getitem__
        ).start()
        patch.object(router.platform, "python_version", return_value="3.12.16").start()
        patch.dict(os.environ, {}, clear=True).start()
        self.files = {
            "onnx/model.onnx": Path("/fake/model.onnx"),
            "tokenizer.json": Path("/fake/tokenizer.json"),
        }

    def test_preflight_requests_only_pinned_tokenizer_and_counts_before_truncation(self) -> None:
        path = ROOT / "conductor/triage-models.json"
        self.original.ids = [0] * 513
        with (
            patch.object(router, "_require_hosted") as hosted,
            patch.object(router, "_assets", return_value=self.files) as assets,
        ):
            policy, counter = router.token_counter(path, Path("/fake"))
            hosted.assert_called_once_with(Path("/fake"))
            model = assets.call_args.args[0]
            self.assertEqual([a.path for a in model.assets], ["tokenizer.json"])
            self.assertEqual(model.assets[0].sha256, policy["tokenizer_sha256"])
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), policy["model_manifest_sha256"]
            )
            self.assertEqual(513, counter(SYNTHETIC_TEXT))
            self.original.ids = []
            with self.assertRaisesRegex(router.ModelUnavailable, "invalid_tokens"):
                counter(SYNTHETIC_TEXT)
            with patch.object(router.platform, "python_version", return_value="0"):
                with self.assertRaisesRegex(router.ModelUnavailable, "runtime_version_mismatch"):
                    router.token_counter(path, Path("/fake"))

    def test_cpu_threads_tokens_and_cls_normalization(self) -> None:
        backend = router.BgeBackend(self.files)
        result = backend.embed(SYNTHETIC_TEXT)
        self.assertEqual(result.vector[:2], (0.6, 0.8))
        self.assertEqual(result.token_count, 3)
        self.assertFalse(result.truncated)
        self.tensor.__getitem__.assert_called_once_with((0, 0))
        self.assertEqual(self.options.intra_op_num_threads, 2)
        self.assertEqual(self.options.inter_op_num_threads, 1)
        self.assertEqual(self.options.execution_mode, "sequential")
        self.assertEqual(self.options.log_severity_level, 4)
        self.assertFalse(self.options.enable_mem_pattern)
        self.assertEqual(
            self.ort.InferenceSession.call_args.kwargs["providers"], ["CPUExecutionProvider"]
        )
        self.ort.disable_telemetry_events.assert_called_once_with()
        self.tokenizers.set_max_threads.assert_called_once_with(1)
        self.tokenizers.Truncation.assert_called_once_with(
            max_length=512, strategy="longest_first", direction="right"
        )
        self.assertIs(self.tokenizer.truncation, self.tokenizers.Truncation.return_value)
        self.tokenizer.compile.assert_called_once_with()
        self.assertEqual(
            [call.kwargs for call in self.compiled.encode.call_args_list],
            [
                {"add_special_tokens": True, "padding": None, "truncation": None},
                {"add_special_tokens": True, "padding": None},
            ],
        )
        self.assertEqual(os.environ["HF_HUB_OFFLINE"], "1")
        self.assertEqual(os.environ["TOKENIZERS_PARALLELISM"], "false")
        self.assertEqual(
            set(self.session.run.call_args.args[1]),
            {"input_ids", "attention_mask", "token_type_ids"},
        )
        self.assertTrue(
            all(call.kwargs["dtype"] == "int64" for call in self.numpy.asarray.call_args_list)
        )
        self.original.ids = [1] * 513
        self.assertTrue(backend.embed(SYNTHETIC_TEXT).truncated)

    def test_exact_limit_and_truncation_use_original_encoding(self) -> None:
        backend = router.BgeBackend(self.files)
        self.encoded.ids = [1] * 512
        self.encoded.attention_mask = [1] * 512
        self.encoded.type_ids = [0] * 512
        self.tensor.shape = (1, 512, 384)
        for original_count, truncated in ((512, False), (513, True), (800, True)):
            with self.subTest(original_count=original_count):
                self.original.ids = [1] * original_count
                result = backend.embed(SYNTHETIC_TEXT)
                self.assertEqual(result.token_count, 512)
                self.assertEqual(result.truncated, truncated)

    def test_unpinned_runtime_and_python_are_rejected(self) -> None:
        with patch.object(router.importlib.metadata, "version", return_value="unapproved"):
            with self.assertRaises(router.ModelUnavailable):
                router.BgeBackend(self.files)
        with patch.object(router.platform, "python_version", return_value="3.15.2"):
            with self.assertRaises(router.ModelUnavailable):
                router.BgeBackend(self.files)

    def test_wrong_provider_inputs_tokens_and_outputs_are_rejected(self) -> None:
        self.session.get_providers.return_value = ["CUDAExecutionProvider"]
        with self.assertRaises(router.ModelUnavailable):
            router.BgeBackend(self.files)
        self.session.get_providers.return_value = ["CPUExecutionProvider"]
        for names in (["attention_mask"], ["input_ids", "unknown"]):
            self.session.get_inputs.return_value = [SimpleNamespace(name=name) for name in names]
            with self.assertRaises(router.ModelUnavailable):
                router.BgeBackend(self.files)
        self.session.get_inputs.return_value = [SimpleNamespace(name="input_ids")]
        backend = router.BgeBackend(self.files)
        for tokens in ([], [1] * 513):
            self.encoded.ids = tokens
            with self.assertRaises(router.ModelUnavailable):
                backend.embed(SYNTHETIC_TEXT)
        self.encoded.ids = [1, 2, 3]
        self.tensor.shape = (1, 3, 2)
        with self.assertRaises(router.ModelUnavailable):
            backend.embed(SYNTHETIC_TEXT)


if __name__ == "__main__":
    unittest.main()
