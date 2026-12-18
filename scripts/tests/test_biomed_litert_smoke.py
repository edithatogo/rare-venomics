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
    def __init__(self, model, backend):
        self.model = model
        self.backend = backend

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def compute_embedding(self, prompt, *, options):
        if not prompt or not options.normalize:
            raise ValueError("invalid fake request")
        return SimpleNamespace(embedding=[1.0] + [0.0] * (options.output_size - 1))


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
        )
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / "model.litertlm"
            asset.write_bytes(b"fixture")
            digest = hashlib.sha256(b"fixture").hexdigest()
            output = io.StringIO()
            with (
                patch.object(smoke, "MODEL_BYTES", 7),
                patch.object(
                    smoke.importlib.metadata, "version", return_value=smoke.RUNTIME_VERSION
                ),
                patch.object(smoke.importlib, "import_module", return_value=runtime),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(smoke.main(["--model", str(asset), "--sha256", digest]), 0)
            receipt = json.loads(output.getvalue())
        self.assertEqual(receipt["asset_sha256"], digest)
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

    def test_cli_rejects_missing_arguments(self) -> None:
        with (
            patch.object(sys, "argv", [smoke.__file__]),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            runpy.run_path(smoke.__file__, run_name="__main__")
        self.assertEqual(error.exception.code, 2)
