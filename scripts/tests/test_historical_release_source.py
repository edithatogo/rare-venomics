"""Local synthetic Git object and manifest integrity controls."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import historical_release_source as history


class HistoricalReleaseSourceTests(unittest.TestCase):
    def test_frozen_source_verifies_original_bytes_after_worktree_change(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            source = root / "fixture.py"
            raw = b"original fixture\n"
            source.write_bytes(raw)
            subprocess.run(["git", "-C", str(root), "add", "fixture.py"], check=True)
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.invalid",
                    "-c",
                    "commit.gpgsign=false",
                    "commit",
                    "-qm",
                    "synthetic fixture",
                ],
                check=True,
            )
            revision = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
            ).strip()
            source.write_bytes(b"repaired fixture\n")
            manifest = "research/releases/synthetic/manifest.json"
            digest = hashlib.sha256(b"synthetic manifest").hexdigest()
            sha = hashlib.sha256(raw).hexdigest()
            blob = hashlib.sha1(
                f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False
            ).hexdigest()
            key = (manifest, "fixture.py")
            pin = (digest, revision, len(raw), sha, blob)
            with patch.dict(history.PINS, {key: pin}, clear=True):
                self.assertTrue(history.frozen_release(manifest))
                self.assertFalse(history.frozen_release("unregistered"))
                self.assertIsNone(history.frozen_source(root, manifest, digest, None))
                self.assertIsNone(history.frozen_source(root, manifest, digest, "other.py"))
                self.assertEqual(history.frozen_source(root, manifest, digest, "fixture.py"), raw)
                with self.assertRaisesRegex(ValueError, "manifest identity"):
                    history.frozen_source(root, manifest, "0" * 64, "fixture.py")
                for bad in (
                    (digest, "0" * 40, len(raw), sha, blob),
                    (digest, revision, len(raw) + 1, sha, blob),
                    (digest, revision, len(raw), "0" * 64, blob),
                    (digest, revision, len(raw), sha, "0" * 40),
                ):
                    with (
                        patch.dict(history.PINS, {key: bad}, clear=True),
                        self.assertRaises(ValueError),
                    ):
                        history.frozen_source(root, manifest, digest, "fixture.py")

    def test_registered_release_preserves_actual_published_manifest_and_sources(self):
        root = Path(__file__).resolve().parents[2]
        manifest_path = "research/releases/2026-12-13-venom-source-contracts/manifest.json"
        # Independent publication provenance identifies this source commit. The
        # later live-code repair must not substitute a new release under its ID.
        published_revision = "8f0fbe9ae27120325a006c78bed83d1f714f1ec6"
        published = subprocess.check_output(
            [
                "git",
                "--no-replace-objects",
                "cat-file",
                "blob",
                f"{published_revision}:{manifest_path}",
            ],
            cwd=root,
        )
        current = (root / manifest_path).read_bytes()
        self.assertEqual(current, published)
        manifest = json.loads(current)
        manifest_sha256 = hashlib.sha256(current).hexdigest()
        plan = json.loads((root / "research/experiments/pipeline.json").read_bytes())
        entry = next(row for row in plan["input_releases"] if row["manifest"] == manifest_path)
        self.assertEqual(entry["manifest_sha256"], manifest_sha256)
        packaging_path = str(Path(manifest_path).with_name("packaging.json"))
        packaging_bytes = (root / packaging_path).read_bytes()
        packaging = json.loads(packaging_bytes)
        packaging_object = next(
            obj for obj in manifest["objects"] if obj["source_path"] == packaging_path
        )
        self.assertEqual(len(packaging_bytes), packaging_object["size_bytes"])
        self.assertEqual(hashlib.sha256(packaging_bytes).hexdigest(), packaging_object["sha256"])
        self.assertEqual(
            packaging["selected_source_objects"],
            [obj for obj in manifest["objects"] if obj["source_path"] != packaging_path],
        )
        selected = {
            "scripts/t06_toxicology_reference_audit.py",
            "scripts/tests/test_t06_toxicology_reference_audit.py",
        }
        for obj in manifest["objects"]:
            if obj["source_path"] not in selected:
                continue
            with self.subTest(source=obj["source_path"]):
                frozen = history.frozen_source(
                    root, manifest_path, manifest_sha256, obj["source_path"]
                )
                self.assertIsNotNone(frozen)
                assert frozen is not None
                expected = subprocess.check_output(
                    [
                        "git",
                        "--no-replace-objects",
                        "cat-file",
                        "blob",
                        f"{published_revision}:{obj['source_path']}",
                    ],
                    cwd=root,
                )
                self.assertEqual(frozen, expected)
                self.assertEqual(len(frozen), obj["size_bytes"])
                self.assertEqual(hashlib.sha256(frozen).hexdigest(), obj["sha256"])
                blob = hashlib.sha1(
                    f"blob {len(frozen)}\0".encode() + frozen, usedforsecurity=False
                )
                self.assertEqual(blob.hexdigest(), obj["git_blob"])

    def test_post_publication_manifest_rebinding_is_rejected_before_git_access(self):
        manifest_path = "research/releases/2026-12-13-venom-source-contracts/manifest.json"
        replaced_manifest = "a6b0bcbd64b451bdf86a5eaf0dc6d9a9e76f5f4b2e317c816f65fede8f70b1d9"
        for source in (
            "scripts/t06_toxicology_reference_audit.py",
            "scripts/tests/test_t06_toxicology_reference_audit.py",
        ):
            with (
                self.subTest(source=source),
                patch.object(
                    history.subprocess, "run", side_effect=AssertionError("unexpected Git read")
                ),
                self.assertRaisesRegex(ValueError, "manifest identity"),
            ):
                history.frozen_source(Path("."), manifest_path, replaced_manifest, source)


if __name__ == "__main__":
    unittest.main()
