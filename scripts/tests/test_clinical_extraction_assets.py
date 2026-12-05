from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_extraction_run import RunSpec, asset_manifest_digest, spec_digest, verify_run_inputs


class RunInputsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.assets = self.root / "snapshot"
        (self.assets / "tokenizer").mkdir(parents=True)
        self.files = {
            "config.json": b"{}",
            "tokenizer/tokenizer.json": b"synthetic tokenizer",
            "model.safetensors": b"synthetic bytes only",
        }
        for name, data in self.files.items():
            (self.assets / name).write_bytes(data)
        self.pins = {
            name: (len(data), hashlib.sha256(data).hexdigest()) for name, data in self.files.items()
        }
        self.prompt = self.root / "prompt.txt"
        self.runtime = self.root / "runtime.lock"
        self.generation = self.root / "generation.json"
        for path in (self.prompt, self.runtime, self.generation):
            path.write_bytes(b"fixture")
        digest = hashlib.sha256(b"fixture").hexdigest()
        self.spec = RunSpec(
            model_id="synthetic/fixture",
            model_revision="1" * 40,
            code_revision="2" * 40,
            benchmark_sha256="3" * 64,
            prompt_sha256=digest,
            assets_sha256=asset_manifest_digest(self.pins),
            runtime_sha256=digest,
            generation_sha256=digest,
            device="synthetic-fixture",
            precision="bf16",
        )

    def verify(self, spec=None, pins=None, root=None):
        return verify_run_inputs(
            self.spec if spec is None else spec,
            self.assets if root is None else root,
            self.pins if pins is None else pins,
            prompt=self.prompt,
            runtime=self.runtime,
            generation=self.generation,
        )

    def test_actual_inputs_match_locked_identity(self):
        self.assertEqual(self.verify(), spec_digest(self.spec))
        reverse = dict(reversed(list(self.pins.items())))
        self.assertEqual(asset_manifest_digest(reverse), self.spec.assets_sha256)
        self.assertEqual(self.verify(pins=reverse), spec_digest(self.spec))

    def test_manifest_binding_and_nonempty_inventory(self):
        with self.assertRaises(ValueError):
            self.verify(spec=replace(self.spec, assets_sha256="0" * 64))
        with self.assertRaises(ValueError):
            asset_manifest_digest({})
        with self.assertRaises(ValueError):
            self.verify(root=self.root / "missing")
        with self.assertRaises(ValueError):
            self.verify(root=self.prompt)
        for bad in (
            "",
            "../config.json",
            "/config.json",
            "./config.json",
            "tokenizer/../config.json",
            "tokenizer//config.json",
            "config.json/",
            "C:/config.json",
            "config.json:stream",
            "tokenizer\\config.json",
            "bad\x00name",
            "bad\nname",
        ):
            pins = dict(self.pins)
            pins[bad] = pins.pop("config.json")
            with self.subTest(name=bad), self.assertRaisesRegex(ValueError, "invalid asset path"):
                asset_manifest_digest(pins)
        for bad_size in (True, 2.0, 0):
            pins = {**self.pins, "config.json": (bad_size, self.pins["config.json"][1])}
            with self.subTest(size=bad_size), self.assertRaises(ValueError):
                asset_manifest_digest(pins)
        pins = {**self.pins, "config.json": (2, "invalid-digest")}
        with self.assertRaises(ValueError):
            asset_manifest_digest(pins)

    def test_changed_missing_or_extra_asset_fails(self):
        target = self.assets / "config.json"
        for data in (b"[]", b"larger file"):
            with self.subTest(data=data):
                target.write_bytes(data)
                with self.assertRaises(ValueError):
                    self.verify()
        target.unlink()
        with self.assertRaises(ValueError):
            self.verify()
        target.write_bytes(self.files["config.json"])
        extra = self.assets / "extra.txt"
        extra.write_bytes(b"unpinned")
        with self.assertRaises(ValueError):
            self.verify()
        extra.unlink()
        self.assertEqual(self.verify(), spec_digest(self.spec))

    def test_symlinked_asset_or_directory_is_not_followed(self):
        alias = self.root / "alias"
        try:
            alias.symlink_to(self.assets, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable: {type(exc).__name__}")
        with self.assertRaises(ValueError):
            self.verify(root=alias)
        target = self.assets / "config.json"
        target.unlink()
        target.symlink_to(self.prompt)
        with self.assertRaises(ValueError):
            self.verify()
        target.unlink()
        target.write_bytes(self.files["config.json"])
        directory = self.assets / "linked"
        directory.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.verify()
        directory.unlink()
        self.generation.unlink()
        self.generation.symlink_to(self.prompt)
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_prompt_runtime_or_generation_fails(self):
        for path in (self.prompt, self.runtime, self.generation):
            with self.subTest(file=path.name):
                path.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    self.verify()
                path.write_bytes(b"fixture")
        self.generation.unlink()
        with self.assertRaises(ValueError):
            self.verify()
