"""Exercise archive inclusion, content identity and hostile-member rejection."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import software_release as release


class SoftwareReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "src").mkdir()
        (self.root / "src/tool.py").write_bytes(b"print('invented fixture')\n")
        self.manifest_path = self.root / release.MANIFEST
        self.manifest = {
            "schema_version": 1,
            "version": "0.1.0-alpha.1",
            "scope": "invented release fixture",
            "files": [
                {
                    "path": release.MANIFEST,
                    "mode": "100644",
                    "bytes": None,
                    "sha256": None,
                    "rights": "invented fixture",
                },
                {
                    "path": "src/tool.py",
                    "mode": "100644",
                    "bytes": 0,
                    "sha256": "0" * 64,
                    "rights": "invented fixture",
                },
            ],
        }
        self.write_manifest(self.manifest)
        release.refresh(self.root, self.manifest_path, self.manifest)
        self.manifest, self.raw = release.load_manifest(self.manifest_path)
        self.archive = self.root / "fixture.zip"

    def write_manifest(self, data) -> None:
        self.manifest_path.write_text(json.dumps(data) + "\n", encoding="utf-8")

    def members(self):
        return [
            (
                "snapshot/" + item["path"],
                (self.root / item["path"]).read_bytes(),
                stat.S_IFREG | 0o644,
            )
            for item in self.manifest["files"]
        ]

    def write_zip(self, members=None) -> None:
        with zipfile.ZipFile(self.archive, "w") as destination:
            for name, content, mode in self.members() if members is None else members:
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = mode << 16
                destination.writestr(info, content)

    def test_positive_identity_self_entry_and_executable_mode(self) -> None:
        release.check_tree(self.root, self.manifest, self.raw)
        (self.root / "src/tool.py").chmod(0o755)
        release.refresh(self.root, self.manifest_path, self.manifest)
        self.manifest, self.raw = release.load_manifest(self.manifest_path)
        members = self.members()
        members[-1] = (*members[-1][:2], stat.S_IFREG | 0o755)
        members.insert(0, ("snapshot/", b"", stat.S_IFDIR | 0o755))
        members.insert(1, ("snapshot/src/", b"", stat.S_IFDIR | 0o755))
        self.write_zip(members)
        result = release.check_zip(self.archive, self.manifest, self.raw)
        self.assertEqual(result["file_count"], 2)
        self.assertEqual(result["manifest_bytes"], len(self.raw))
        self.assertEqual(result["manifest_sha256"], hashlib.sha256(self.raw).hexdigest())
        self.assertFalse(result["source_commit_verified"])
        self.assertFalse(result["rights_or_scientific_admission_verified"])
        release.check_tree(self.root, self.manifest, self.raw)

    def test_manifest_schema_content_bounds_and_duplicate_keys(self) -> None:
        invalid = [[], {}, {**self.manifest, "extra": 1}]
        for key, value in [
            ("schema_version", 2),
            ("version", "latest"),
            ("scope", ""),
            ("scope", 7),
            ("files", {}),
            ("files", []),
        ]:
            invalid.append({**self.manifest, key: value})
        for key, value in [
            ("path", 4),
            ("mode", "120000"),
            ("rights", 4),
            ("rights", " "),
            ("bytes", True),
            ("bytes", -1),
            ("bytes", release.MAX_FILE_BYTES + 1),
            ("sha256", "bad"),
            ("sha256", 4),
        ]:
            item = copy.deepcopy(self.manifest)
            item["files"][1][key] = value
            invalid.append(item)
        for mutation in ("extra", "self", "reverse", "duplicate", "missing-self", "not-object"):
            item = copy.deepcopy(self.manifest)
            if mutation == "extra":
                item["files"][0]["extra"] = 1
            elif mutation == "self":
                item["files"][0]["sha256"] = "0" * 64
            elif mutation == "reverse":
                item["files"].reverse()
            elif mutation == "duplicate":
                item["files"].append(item["files"][1])
            elif mutation == "missing-self":
                item["files"].pop(0)
            else:
                item["files"][1] = "invalid"
            invalid.append(item)
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.write_manifest(data)
                release.load_manifest(self.manifest_path)
        self.manifest_path.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            release.load_manifest(self.manifest_path)
        with patch.object(release, "MAX_FILE_BYTES", 1), self.assertRaises(ValueError):
            release.load_manifest(self.manifest_path)

    def test_bad_names_and_source_symlinks_are_rejected(self) -> None:
        for name in (
            "",
            "/absolute",
            "../escape",
            "src/../tool",
            "src/./tool",
            "src//tool",
            "src\\tool",
            "C:tool",
            "src/\x00tool",
            "src/\ntool",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                release.safe_name(name)
        (self.root / "src/tool.py").unlink()
        (self.root / "src/tool.py").symlink_to(self.manifest_path)
        with self.assertRaisesRegex(ValueError, "symlink"):
            release.check_tree(self.root, self.manifest, self.raw)
        with self.assertRaises(ValueError):
            release.load_manifest(self.root / "src/tool.py")
        with self.assertRaises(ValueError):
            release.read_regular(self.root, "src")
        with self.assertRaises(ValueError):
            release.load_manifest(self.root / "src")

    def test_tree_change_missing_file_and_parent_symlink_fail(self) -> None:
        (self.root / "src/tool.py").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            release.check_tree(self.root, self.manifest, self.raw)
        with patch.object(release, "MAX_FILE_BYTES", 1), self.assertRaises(ValueError):
            release.read_regular(self.root, "src/tool.py")
        (self.root / "src/tool.py").unlink()
        with self.assertRaises(OSError):
            release.check_tree(self.root, self.manifest, self.raw)
        (self.root / "src").rmdir()
        (self.root / "src").symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            release.read_regular(self.root, "src/tool.py")

    def test_extra_missing_duplicate_paths_and_nonregular_members_fail(self) -> None:
        original = self.members()
        cases = [
            original[:-1],
            original + [("snapshot/unreviewed.txt", b"extra", stat.S_IFREG | 0o644)],
            original + [("snapshot/empty/", b"", stat.S_IFDIR | 0o755)],
            original + [("snapshot/src/", b"", stat.S_IFLNK | 0o777)],
            original + [("other/", b"", stat.S_IFDIR | 0o755)],
            [(release.MANIFEST, self.raw, stat.S_IFREG | 0o644)],
            original[:1] + [("snapshot/src/tool.py", b"target", stat.S_IFLNK | 0o777)],
            original[:1] + [("snapshot/../escape", b"x", stat.S_IFREG | 0o644)],
            original + [("snapshot/" + str(i), b"x", stat.S_IFREG | 0o644) for i in range(10)],
        ]
        for members in cases:
            with self.subTest(members=members), self.assertRaises(ValueError):
                self.write_zip(members)
                release.check_zip(self.archive, self.manifest, self.raw)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.write_zip(original + [original[-1]])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            release.check_zip(self.archive, self.manifest, self.raw)

    def test_digest_size_mode_and_embedded_manifest_changes_fail(self) -> None:
        for index, contents, mode in [
            (1, b"x", stat.S_IFREG | 0o644),
            (1, b"x" * len(self.members()[1][1]), stat.S_IFREG | 0o644),
            (1, self.members()[1][1], stat.S_IFREG | 0o755),
            (0, self.raw.replace(b"fixture", b"altered"), stat.S_IFREG | 0o644),
        ]:
            members = self.members()
            members[index] = (members[index][0], contents, mode)
            self.write_zip(members)
            with self.assertRaises(ValueError):
                release.check_zip(self.archive, self.manifest, self.raw)

    def test_encrypted_rewritten_and_invalid_archives_fail(self) -> None:
        self.write_zip()
        original = zipfile.ZipFile.infolist
        for kind in ("encrypted", "rewritten"):

            def altered(source, kind=kind):
                members = original(source)
                if kind == "encrypted":
                    members[0].flag_bits |= 1
                else:
                    members[0].orig_filename += "different"
                return members

            with patch.object(zipfile.ZipFile, "infolist", altered), self.assertRaises(ValueError):
                release.check_zip(self.archive, self.manifest, self.raw)
            self.write_zip()
        with patch.object(release, "MAX_ARCHIVE_BYTES", 1), self.assertRaises(ValueError):
            release.check_zip(self.archive, self.manifest, self.raw)
        self.archive.unlink()
        self.archive.symlink_to(self.manifest_path)
        with self.assertRaises(ValueError):
            release.check_zip(self.archive, self.manifest, self.raw)
        with self.assertRaises(ValueError):
            release.check_zip(self.root, self.manifest, self.raw)

    def test_git_archive_honours_exact_file_and_parent_allowlist(self) -> None:
        (self.root / ".gitattributes").write_text(
            "* export-ignore\n/src -export-ignore\n/src/tool.py -export-ignore\n"
            "/software-release-manifest.json -export-ignore\n"
        )
        (self.root / "src/unreviewed.txt").write_text("unreviewed")
        (self.root / "outside.txt").write_text("outside")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        tree = subprocess.check_output(["git", "write-tree"], cwd=self.root, text=True).strip()
        subprocess.run(
            ["git", "archive", "--format=zip", "--prefix=snapshot/", "-o", str(self.archive), tree],
            cwd=self.root,
            check=True,
        )
        self.assertEqual(release.check_zip(self.archive, self.manifest, self.raw)["file_count"], 2)

    def test_cli_success_and_failures(self) -> None:
        common = ["--root", str(self.root)]
        self.assertEqual(release.main(["check-tree", *common]), 0)
        self.assertEqual(release.main(["refresh", *common]), 0)
        self.manifest, self.raw = release.load_manifest(self.manifest_path)
        self.write_zip()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(
                release.main(["check-zip", *common, "--archive", str(self.archive)]), 0
            )
        self.assertEqual(json.loads(output.getvalue())["status"], "verified")
        for args in (
            ["check-zip", *common],
            ["check-tree", "--manifest", str(self.root / "missing")],
        ):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(release.main(args), 1)
        self.archive.write_bytes(b"not a zip")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                release.main(["check-zip", *common, "--archive", str(self.archive)]), 1
            )


if __name__ == "__main__":
    unittest.main()
