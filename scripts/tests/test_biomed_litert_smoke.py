"""Offline tests of the smoke contract; the runtime stand-in is synthetic."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import biomed_litert_smoke as smoke


class FakeEngine:
    def __init__(self, model, backend, cache_dir):
        self.model = model
        self.cache = cache_dir
        self.backend = backend

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def compute_embedding(self, prompt, *, options):
        if not prompt or not options.normalize or options.input_overflow_strategy != 2:
            raise ValueError("invalid fake request")
        vector = [0.0] * options.output_size
        index = next(
            i
            for i, prefix in enumerate(
                ("task: search result |", "title: ", "task: sentence similarity |")
            )
            if prompt.startswith(prefix)
        )
        vector[index] = 1.0
        return SimpleNamespace(embedding=vector)


class BiomedSmokeTests(unittest.TestCase):
    def test_query_and_document_prompts(self) -> None:
        self.assertEqual(
            smoke.format_text("query", "  phenotype  "), "task: search result | query: phenotype"
        )
        self.assertEqual(
            smoke.format_text("document", " evidence ", " Article "),
            "title: Article | text: evidence",
        )
        self.assertEqual(smoke.format_text("document", "evidence"), "title: none | text: evidence")
        self.assertEqual(
            smoke.format_text("similarity", "feature"), "task: sentence similarity | query: feature"
        )

    def test_reject_bad_prompt_inputs(self) -> None:
        for role, text, title in [
            ("invalid", "a", ""),
            ("query", " ", ""),
            ("query", "a", "title"),
        ]:
            with self.subTest(role=role, text=text, title=title), self.assertRaises(ValueError):
                smoke.format_text(role, text, title)

    def test_verified_asset_and_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "model.litertlm"
            asset.write_bytes(b"fixture")
            digest = hashlib.sha256(b"fixture").hexdigest()
            self.assertEqual(smoke.check_asset(asset, 7, digest), digest)
            for size, expected in [(8, digest), (7, "a" * 64), (7, "")]:
                with self.subTest(size=size, expected=expected), self.assertRaises(ValueError):
                    smoke.check_asset(asset, size, expected)
            link = asset.with_name("link.litertlm")
            link.symlink_to(asset)
            with self.assertRaises(ValueError):
                smoke.check_asset(link, 7, digest)
            with self.assertRaises(ValueError):
                smoke.check_asset(asset.with_name("absent"), 7, digest)

    def test_vector_contract(self) -> None:
        for dimension in (256, 512, 768):
            self.assertEqual(smoke.check_vector([1.0] + [0.0] * (dimension - 1), dimension), 1.0)
        for values, dimension in [
            ([1.0], 256),
            ([1.0] * 128, 128),
            ([0.0] * 256, 256),
            ([float("nan")] * 256, 256),
            ([float("inf")] * 256, 256),
            ([2.0] * 256, 256),
        ]:
            with self.subTest(dimension=dimension), self.assertRaises(ValueError):
                smoke.check_vector(values, dimension)

    def test_main_receipt_with_fake_cpu_backend(self) -> None:
        runtime = SimpleNamespace(
            EmbeddingEngine=FakeEngine,
            Backend=SimpleNamespace(CPU=lambda: "cpu"),
            EmbeddingOptions=SimpleNamespace,
            InputOverflowStrategy=SimpleNamespace(ERROR=2),
        )
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "model.litertlm"
            asset.write_bytes(b"fixture")
            digest = hashlib.sha256(b"fixture").hexdigest()
            output = io.StringIO()
            with (
                patch.object(smoke, "MODEL_BYTES", 7),
                patch.object(
                    smoke,
                    "checked_runtime",
                    return_value=(runtime, {"version": smoke.RUNTIME_VERSION}),
                ),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(smoke.main(["--model", str(asset), "--sha256", digest]), 0)
            receipt = json.loads(output.getvalue())
        self.assertEqual(receipt["asset_sha256"], digest)
        self.assertEqual(receipt["asset_digest_basis"], "caller_supplied")
        self.assertIs(receipt["independent_revision_verified"], False)
        self.assertIs(receipt["first_and_repeat_same_engine"], True)
        self.assertIsNone(receipt["effective_input_tokens"])
        self.assertEqual(receipt["backend"], "cpu")
        self.assertEqual(len(receipt["results"]), 9)
        self.assertEqual({row["dimensions"] for row in receipt["results"]}, {256, 512, 768})
        self.assertFalse(receipt["numerical_reference_qualified"])
        self.assertFalse(receipt["scientific_qualified"])

    def test_wrong_runtime_version_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "model.litertlm"
            asset.write_bytes(b"fixture")
            digest = hashlib.sha256(b"fixture").hexdigest()
            with (
                patch.object(smoke, "MODEL_BYTES", 7),
                patch.object(smoke.importlib.metadata, "version", return_value="0.0.0"),
                self.assertRaisesRegex(ValueError, "expected litert-lm"),
            ):
                smoke.main(["--model", str(asset), "--sha256", digest])

    def test_runtime_only_rejects_model_inputs(self) -> None:
        for arguments in (
            ["--runtime-only", "--sha256", "0" * 64],
            ["--runtime-only", "--model", "absent"],
            ["--model", "absent"],
        ):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                smoke.main(arguments)

    def test_runtime_manifest_rejects_additions_or_links(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "litert_lm"
            with self.assertRaisesRegex(ValueError, "installed"):
                smoke.runtime_payload(directory)
            directory.mkdir()
            source = directory / "engine.py"
            source.write_text("a")
            with (
                patch.object(Path, "is_file", return_value=False),
                self.assertRaisesRegex(ValueError, "regular"),
            ):
                smoke.runtime_payload(directory)
            before = smoke.runtime_payload(directory)
            cache = directory / "__pycache__"
            cache.mkdir()
            (cache / "engine.pyc").write_text("test")
            self.assertEqual(before, smoke.runtime_payload(directory))
            (directory / "extra.py").write_text("b")
            self.assertNotEqual(before, smoke.runtime_payload(directory))
            (directory / "linked.py").symlink_to(source)
            with self.assertRaisesRegex(ValueError, "symlink"):
                smoke.runtime_payload(directory)

    def test_runtime_preflight_only(self) -> None:
        runtime = SimpleNamespace(
            Backend=SimpleNamespace(CPU=lambda: "cpu"),
            EmbeddingOptions=SimpleNamespace,
            InputOverflowStrategy=SimpleNamespace(ERROR=2),
        )
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "litert_lm"
            directory.mkdir()
            module = directory / "__init__.py"
            module.write_text("fixture")
            dist = SimpleNamespace(locate_file=lambda name: Path(folder) / name)
            spec = SimpleNamespace(origin=str(module))
            output = io.StringIO()
            with (
                patch.object(
                    smoke.importlib.metadata, "version", return_value=smoke.RUNTIME_VERSION
                ),
                patch.object(smoke.importlib.metadata, "distribution", return_value=dist),
                patch.object(smoke.importlib.util, "find_spec", return_value=spec),
                patch.object(smoke.sys, "version_info", (3, 12, 0)),
                patch.object(smoke.sys, "platform", "linux"),
                patch.object(smoke.platform, "machine", return_value="x86_64"),
                patch.object(smoke, "RUNTIME_PAYLOAD_SHA256", smoke.runtime_payload(directory)),
                patch.object(smoke.importlib, "import_module", return_value=runtime),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(smoke.main(["--runtime-only"]), 0)
                receipt = json.loads(output.getvalue())
                self.assertFalse(receipt["model_executed"])
                self.assertNotIn("asset_sha256", receipt)
                self.assertEqual(receipt["runtime"]["overflow_policy"], "error")
                with (
                    patch.object(smoke.sys, "platform", "win32"),
                    self.assertRaisesRegex(ValueError, "3.12"),
                ):
                    smoke.checked_runtime()
                with (
                    patch.object(smoke, "LOCK_SHA256", "0" * 64),
                    self.assertRaisesRegex(ValueError, "requirements"),
                ):
                    smoke.checked_runtime()
                with (
                    patch.object(spec, "origin", "wrong"),
                    self.assertRaisesRegex(ValueError, "module location"),
                ):
                    smoke.checked_runtime()
                with (
                    patch.object(
                        runtime, "EmbeddingOptions", lambda **_: SimpleNamespace(output_size=1)
                    ),
                    self.assertRaisesRegex(ValueError, "options"),
                ):
                    smoke.checked_runtime()
                module.write_text("changed")
                with self.assertRaisesRegex(ValueError, "installed package"):
                    smoke.checked_runtime()

    def test_float32_prefix(self) -> None:
        vector = [0.6] + [0.0] * 510 + [0.8] + [0.0] * 256
        self.assertEqual(smoke.normalized_prefix(vector, 256), [1.0] + [0.0] * 255)
        self.assertAlmostEqual(smoke.normalized_prefix(vector, 512)[511], 0.8)
        with self.assertRaisesRegex(ValueError, "zero truncated"):
            smoke.normalized_prefix([0.0] * 767 + [1.0], 256)
        with self.assertRaisesRegex(ValueError, "unsupported projection"):
            smoke.normalized_prefix(vector, 128)
        with self.assertRaises(ValueError):
            smoke.check_vector([True] + [0.0] * 255, 256)

    def test_valid_norm_is_insufficient(self) -> None:
        class WrongDimension(FakeEngine):
            def compute_embedding(self, prompt, *, options):
                value = super().compute_embedding(prompt, options=options)
                if options.output_size == 512:
                    value.embedding.reverse()
                return value

        class Unstable(FakeEngine):
            calls = 0

            def compute_embedding(self, prompt, *, options):
                value = super().compute_embedding(prompt, options=options)
                self.calls += 1
                if self.calls % 2 == 0:
                    value.embedding.reverse()
                return value

        class Constant(FakeEngine):
            def compute_embedding(self, prompt, *, options):
                return SimpleNamespace(embedding=[1.0] + [0.0] * (options.output_size - 1))

        for cls, reason in [
            (WrongDimension, "prefix"),
            (Unstable, "repeat"),
            (Constant, "indistinguishable"),
        ]:
            runtime = SimpleNamespace(
                EmbeddingEngine=cls,
                Backend=SimpleNamespace(CPU=lambda: "cpu"),
                EmbeddingOptions=SimpleNamespace,
                InputOverflowStrategy=SimpleNamespace(ERROR=2),
            )
            with self.assertRaisesRegex(ValueError, reason):
                smoke.run_prompts(runtime, Path("unused"))

    def test_cli_rejects_missing_arguments(self) -> None:
        with (
            patch.object(sys, "argv", [smoke.__file__]),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            runpy.run_path(smoke.__file__, run_name="__main__")
        self.assertEqual(error.exception.code, 2)
