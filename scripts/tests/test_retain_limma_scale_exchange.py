"""Check exact artifact bytes, fixed members and retained failures on invented files."""

import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import retain_limma_scale_exchange as retain

REVISION = "1" * 40
EXPECTED = (
    "fixture/input_log2.csv",
    "fixture/design.csv",
    "fixture/contrasts.csv",
    "fixture/oracle.csv",
    "received/estimates.csv",
    "received/metadata.json",
)


class MutatingWriter:
    def __init__(self, target, source):
        self.target = target
        self.source = source
        self.changed = False

    def __enter__(self):
        self.target.__enter__()
        return self

    def __exit__(self, *args):
        return self.target.__exit__(*args)

    def write(self, block):
        result = self.target.write(block)
        if not self.changed:
            with self.source.open("ab") as stream:
                stream.write(b"e")
            self.changed = True
        return result


class RetainScaleExchangeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.work, self.output = self.root / "work", self.root / "output"
        self.work.mkdir()
        self.output.mkdir()
        self.payloads = {
            member: (f"invented-byte-fixture:{member}\n" * 11).encode() for member in EXPECTED
        }
        for member, data in self.payloads.items():
            path = self.work / member
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        self.numerical = b'{"all_existing_tolerances_met":false,"mismatches":{"t":761}}\n'
        (self.output / "receipt.json").write_bytes(self.numerical)

    def run_retention(self):
        return retain.retain_exchange(self.work, self.output, 22, REVISION)

    def arguments(self):
        return [
            "--work",
            str(self.work),
            "--output",
            str(self.output),
            "--samples",
            "22",
            "--source-revision",
            REVISION,
        ]

    def assert_archive(self, receipt):
        data = (self.output / "full-exchange.zip").read_bytes()
        self.assertEqual(receipt["archive"]["bytes"], len(data))
        self.assertEqual(receipt["archive"]["sha256"], hashlib.sha256(data).hexdigest())
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(receipt["archived_members"], archive.namelist())
            self.assertTrue(set(archive.namelist()) <= set(EXPECTED))
            self.assertEqual(len(archive.namelist()), len(set(archive.namelist())))
            self.assertEqual(
                receipt["uncompressed_bytes"], sum(entry.file_size for entry in archive.infolist())
            )
            self.assertLessEqual(receipt["uncompressed_bytes"], receipt["max_total_bytes"])
            for entry in archive.infolist():
                self.assertEqual(entry.compress_type, zipfile.ZIP_DEFLATED)
                self.assertLessEqual(entry.file_size, receipt["max_file_bytes"])
                captured = archive.read(entry)
                record = receipt["files"][entry.filename]
                self.assertEqual(record["bytes"], len(captured))
                self.assertEqual(record["sha256"], hashlib.sha256(captured).hexdigest())
        self.assertEqual((self.output / "receipt.json").read_bytes(), self.numerical)
        self.assertEqual(
            json.loads((self.output / "full-exchange-retention.json").read_text()), receipt
        )

    def test_complete_byte_retention_is_separate_from_failed_numerical_acceptance(self):
        (self.work / "unselected.txt").write_text("not an approved archive member")
        with patch.object(retain, "CHUNK_BYTES", 7):
            receipt = self.run_retention()
        self.assertTrue(receipt["complete"])
        self.assertEqual(receipt["expected_members"], list(EXPECTED))
        self.assertEqual(receipt["archived_members"], list(EXPECTED))
        self.assertFalse(receipt["numerical_acceptance_inferred"])
        self.assertFalse(receipt["scientific_admission"])
        self.assertFalse(receipt["production_accepted"])
        self.assert_archive(receipt)
        with zipfile.ZipFile(self.output / "full-exchange.zip") as archive:
            for member, data in self.payloads.items():
                self.assertEqual(archive.read(member), data)

    def test_missing_native_export_preserves_other_actual_files(self):
        (self.work / "received/estimates.csv").unlink()
        receipt = self.run_retention()
        self.assertEqual(receipt["missing_files"], ["received/estimates.csv"])
        self.assertFalse(receipt["complete"])
        self.assert_archive(receipt)

    def test_empty_and_nonregular_files_are_incomplete(self):
        (self.work / "fixture/design.csv").write_bytes(b"")
        path = self.work / "received/metadata.json"
        path.unlink()
        path.mkdir()
        receipt = self.run_retention()
        self.assertEqual(
            set(receipt["invalid_files"]), {"fixture/design.csv", "received/metadata.json"}
        )
        self.assertFalse(receipt["complete"])
        self.assert_archive(receipt)

    def test_symlink_file_is_never_archived(self):
        path = self.work / "fixture/oracle.csv"
        path.unlink()
        path.symlink_to(self.work / "fixture/input_log2.csv")
        receipt = self.run_retention()
        self.assertIn("fixture/oracle.csv", receipt["invalid_files"])
        self.assertNotIn("fixture/oracle.csv", receipt["archived_members"])
        self.assert_archive(receipt)

    def test_symlink_source_directory_is_never_followed(self):
        (self.work / "fixture").rename(self.work / "hidden-fixture")
        (self.work / "fixture").symlink_to(self.work / "hidden-fixture", target_is_directory=True)
        receipt = self.run_retention()
        self.assertEqual(len(receipt["invalid_files"]), 4)
        self.assertEqual(receipt["archived_members"], list(EXPECTED[4:]))
        self.assert_archive(receipt)

    def test_root_symlink_missing_root_and_file_root_are_rejected(self):
        alias = self.root / "alias"
        alias.symlink_to(self.work, target_is_directory=True)
        for path in [alias, alias / "fixture", self.root / "absent", self.work / EXPECTED[0]]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                retain.retain_exchange(path, self.output, 22, REVISION)
        with self.assertRaises(ValueError):
            retain.retain_exchange(self.work, alias, 22, REVISION)

    def test_existing_outputs_are_preserved_including_dangling_symlink(self):
        for name in [retain.ARCHIVE, retain.MANIFEST]:
            path = self.output / name
            path.write_bytes(b"earlier attempt")
            with self.assertRaises(ValueError):
                self.run_retention()
            self.assertEqual(path.read_bytes(), b"earlier attempt")
            path.unlink()
        path = self.output / retain.ARCHIVE
        path.symlink_to(self.root / "absent")
        with self.assertRaises(ValueError):
            self.run_retention()
        self.assertTrue(path.is_symlink())

    def test_invalid_source_binding_or_family_is_rejected(self):
        for samples, revision in [(True, REVISION), (20, REVISION), (18, "a" * 39), (18, "G" * 40)]:
            with self.subTest(samples=samples, revision=revision), self.assertRaises(ValueError):
                retain.retain_exchange(self.work, self.output, samples, revision)

    def test_per_file_budget_and_total_budget_are_independent(self):
        for member in EXPECTED:
            (self.work / member).write_bytes(b"abcd")
        (self.work / EXPECTED[0]).write_bytes(b"abcde")
        with patch.object(retain, "MAX_FILE_BYTES", 4), patch.object(retain, "MAX_TOTAL_BYTES", 8):
            receipt = self.run_retention()
        self.assertFalse(receipt["complete"])
        self.assertEqual(receipt["uncompressed_bytes"], 8)
        self.assertEqual(len(receipt["archived_members"]), 2)
        self.assert_archive(receipt)

    def mutate_first_member(self):
        original = zipfile.ZipFile.open

        def wrapper(archive, member, mode="r", *args, **kwargs):
            stream = original(archive, member, mode, *args, **kwargs)
            if mode == "w" and member == EXPECTED[0]:
                return MutatingWriter(stream, self.work / EXPECTED[0])
            return stream

        return patch.object(zipfile.ZipFile, "open", wrapper)

    def test_partial_growth_counts_against_later_members_and_is_hash_bound(self):
        for member in EXPECTED:
            (self.work / member).write_bytes(b"abcd")
        with (
            self.mutate_first_member(),
            patch.object(retain, "CHUNK_BYTES", 4),
            patch.object(retain, "MAX_FILE_BYTES", 4),
            patch.object(retain, "MAX_TOTAL_BYTES", 8),
        ):
            receipt = self.run_retention()
        self.assertFalse(receipt["complete"])
        self.assertEqual(receipt["uncompressed_bytes"], 8)
        self.assertEqual(receipt["archived_members"], list(EXPECTED[:2]))
        self.assertIn("partial member retained", receipt["invalid_files"][EXPECTED[0]])
        self.assertFalse(receipt["files"][EXPECTED[0]]["source_unchanged"])
        self.assert_archive(receipt)

    def test_changed_source_within_budget_is_retained_but_never_complete(self):
        (self.work / EXPECTED[0]).write_bytes(b"abcd")
        with self.mutate_first_member(), patch.object(retain, "CHUNK_BYTES", 4):
            receipt = self.run_retention()
        self.assertFalse(receipt["complete"])
        self.assertEqual(receipt["files"][EXPECTED[0]]["bytes"], 5)
        self.assertFalse(receipt["files"][EXPECTED[0]]["source_unchanged"])
        self.assert_archive(receipt)

    def test_io_errors_remain_explicit_incomplete_attempts(self):
        with patch.object(retain, "copy_member", side_effect=PermissionError):
            receipt = self.run_retention()
        self.assertFalse(receipt["complete"])
        self.assertEqual(len(receipt["invalid_files"]), 6)
        self.assertEqual(receipt["archived_members"], [])
        self.assert_archive(receipt)

    def test_cli_reports_complete_incomplete_and_rejected_attempts(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(retain.main(self.arguments()), 0)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(retain.main(self.arguments()), 1)
        for name in [retain.ARCHIVE, retain.MANIFEST]:
            (self.output / name).unlink()
        (self.work / EXPECTED[0]).unlink()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(retain.main(self.arguments()), 1)


if __name__ == "__main__":
    unittest.main()
