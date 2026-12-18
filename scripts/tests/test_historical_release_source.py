"""Local synthetic Git object and manifest integrity controls."""

from __future__ import annotations

import hashlib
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


if __name__ == "__main__":
    unittest.main()
