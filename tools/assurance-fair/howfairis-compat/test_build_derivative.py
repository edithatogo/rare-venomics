"""Test the local derivative builder without installing packages or contacting providers."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from build_derivative import (
    source_tree_sha1,
    verify_digest,
    verify_distribution_metadata,
)


class BuildDerivativeTests(unittest.TestCase):
    def test_empty_git_tree_has_known_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(
                source_tree_sha1(Path(directory)),
                "4b825dc642cb6eb9a060e54bf8d69288fbee4904",
            )

    def test_regular_file_tree_uses_original_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "example.txt"
            source.write_bytes(b"abc\n")
            source.chmod(0o644)
            blob = hashlib.sha1(
                b"blob 4\0abc\n", usedforsecurity=False
            ).digest()
            entry = b"100644 example.txt\0" + blob
            expected = hashlib.sha1(
                f"tree {len(entry)}\0".encode() + entry,
                usedforsecurity=False,
            ).hexdigest()
            self.assertEqual(source_tree_sha1(root), expected)
            source.write_bytes(b"changed\n")
            self.assertNotEqual(source_tree_sha1(root), expected)

    def test_hash_mismatch_cannot_be_reported_as_a_match(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.txt"
            path.write_bytes(b"abc")
            expected = hashlib.sha256(b"abc").hexdigest()
            self.assertEqual(verify_digest(path, expected), expected)
            with self.assertRaises(ValueError):
                verify_digest(path, "0" * 64)

    def test_distribution_requires_exact_version_and_runtime_dependencies(self) -> None:
        requirements = [
            "backoff==1.*",
            "beautifulsoup4==4.*",
            "click==7.*",
            "colorama==0.*",
            "docutils==0.23.1",
            "pygments==2.*",
            "ratelimit==2.*",
            "requests==2.*",
            "ruamel.yaml==0.16.*",
            "voluptuous==0.11.*",
        ]
        lines = [
            "Metadata-Version: 2.4",
            "Name: howfairis",
            "Version: 0.14.2+rv.1",
            *(f"Requires-Dist: {item}" for item in requirements),
            'Requires-Dist: pytest; extra == "dev"',
        ]
        metadata = "\n".join(lines) + "\n\n"
        self.assertEqual(
            verify_distribution_metadata(metadata.encode())["version"],
            "0.14.2+rv.1",
        )
        for incorrect in (
            metadata.replace("0.14.2+rv.1", "0.14.2"),
            metadata.replace("docutils==0.23.1", "docutils==0.16.*"),
            metadata.replace("Requires-Dist: requests==2.*\n", ""),
        ):
            with self.subTest(metadata=incorrect), self.assertRaises(ValueError):
                verify_distribution_metadata(incorrect.encode())


if __name__ == "__main__":
    unittest.main()
