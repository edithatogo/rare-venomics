"""Diagnostic status checks for the native reader comparison, not parser tests."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import idat_reader_compare as reader
from idat_conformance_cases import cases
from idat_reader_compare import classify, observe, selected


class ReaderComparisonTests(unittest.TestCase):
    def setUp(self):
        self.by_name = {case.name: case for case in cases()}
        self.valid = self.by_name["numeric.idat"]
        self.invalid = self.by_name["missing_sd.idat"]
        self.tsv = b"11\t0\t1\t0\n23\t32768\t256\t3\n41\t65535\t65535\t255\n"

    def test_exact_ordered_integer_comparison(self):
        self.assertEqual(classify(self.valid, 0, self.tsv)[0], "numeric_match")
        reversed_rows = b"\n".join(reversed(self.tsv.splitlines())) + b"\n"
        self.assertEqual(classify(self.valid, 0, reversed_rows)[0], "numeric_mismatch")

    def test_defensive_rejection_is_not_reader_success(self):
        self.assertEqual(classify(self.invalid, 1, b"")[0], "rejected")
        self.assertEqual(classify(self.invalid, 0, self.tsv)[0], "unexpected_accept")
        self.assertEqual(classify(self.valid, 1, b"")[0], "unexpected_reject")
        self.assertEqual(classify(self.invalid, 1, self.tsv)[0], "adapter_error")

    def test_incomplete_output_and_process_failures_are_distinct(self):
        for data in (b"", b"11\t1\t1\n", b"11\t65536\t1\t1\n", b"bad\n"):
            self.assertEqual(classify(self.valid, 0, data)[0], "invalid_output")
        self.assertEqual(classify(self.valid, 65, b"")[0], "incomplete_output")
        self.assertEqual(classify(self.valid, 101, b"")[0], "adapter_error")
        self.assertEqual(classify(self.valid, -9, b"")[0], "signal")

    def test_explicit_engine_scope(self):
        self.assertTrue(selected("c", self.invalid))
        self.assertFalse(selected("r", self.invalid))
        self.assertTrue(selected("r", self.valid))
        self.assertFalse(selected("cyanea", self.by_name["numeric.idat.gz"]))
        with self.assertRaises(ValueError):
            selected("unknown", self.valid)

    def test_actual_child_process_and_retained_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / self.valid.name
            fixture.write_bytes(self.valid.payload)
            command = [sys.executable, "-c", f"import sys; sys.stdout.buffer.write({self.tsv!r})"]
            result = observe(self.valid, fixture, command, root / "result", timeout=5)
            self.assertEqual(result["status"], "numeric_match")
            self.assertEqual((root / "result" / "stdout.tsv").read_bytes(), self.tsv)
            with self.assertRaises(FileExistsError):
                observe(self.valid, fixture, command, root / "result", timeout=5)

    def test_timeout_is_not_a_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = root / self.invalid.name
            fixture.write_bytes(self.invalid.payload)
            command = [sys.executable, "-c", "import time; time.sleep(2)"]
            result = observe(self.invalid, fixture, command, root / "result", timeout=0.05)
            self.assertEqual(result["status"], "timeout")

    def test_sanitizer_findings_and_startup_failures_are_not_parser_rejections(self):
        for diagnostic in (
            "ERROR: AddressSanitizer: heap-buffer-overflow",
            "ERROR: AddressSanitizer failed to allocate shadow memory",
            "runtime error: signed integer overflow",
        ):
            with self.subTest(diagnostic=diagnostic), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                fixture = root / self.invalid.name
                fixture.write_bytes(self.invalid.payload)
                command = [
                    sys.executable,
                    "-c",
                    f"import sys; sys.stderr.write({diagnostic!r}); sys.exit(1)",
                ]
                result = observe(
                    self.invalid, fixture, command, root / "result", timeout=5, sanitizers=True
                )
                self.assertEqual(result["status"], "sanitizer_failure")
                self.assertEqual(result["exit_code"], 1)
                self.assertIsNone(result["rows"])

    def test_sanitizer_mode_preserves_resource_bounds_and_rejects_other_platforms(self):
        for enabled in (False, True):
            with patch.object(reader.resource, "setrlimit") as limit:
                reader.limits(sanitizers=enabled)
            resources = [call.args[0] for call in limit.call_args_list]
            self.assertEqual(reader.resource.RLIMIT_AS in resources, not enabled)
            self.assertIn(reader.resource.RLIMIT_CPU, resources)
            self.assertIn(reader.resource.RLIMIT_FSIZE, resources)
            self.assertIn(reader.resource.RLIMIT_CORE, resources)
        with (
            patch.object(reader.platform, "system", return_value="Darwin"),
            self.assertRaisesRegex(ValueError, "Linux reference runner"),
        ):
            observe(
                self.valid, Path("unused"), ["unused"], Path("unused"), timeout=1, sanitizers=True
            )

    def test_cli_records_explicit_sanitizer_scope_and_never_qualifies_the_reader(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled), tempfile.TemporaryDirectory() as directory:
                root = Path(directory) / "result"
                command = [
                    sys.executable,
                    "-c",
                    f"import sys; sys.stdout.buffer.write({self.tsv!r})",
                ]
                arguments = ["reader", "--engine", "c", "--output", str(root)]
                if enabled:
                    arguments.append("--sanitizers")
                with (
                    patch.object(sys, "argv", [*arguments, "--", *command]),
                    patch.object(reader, "cases", return_value=[self.valid]),
                    patch.object(reader.platform, "system", return_value="Linux"),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    self.assertEqual(reader.main(), 0)
                receipt = json.loads((root / "receipt.json").read_text())
                self.assertEqual(receipt["summary"], {"numeric_match": 1})
                self.assertEqual(
                    receipt["memory_limit"]["mechanism"],
                    "asan_hard_rss_limit" if enabled else "rlimit_as",
                )
                self.assertFalse(receipt["reader_qualified"])
                self.assertFalse(receipt["scientific_admission"])
        with (
            patch.object(
                sys,
                "argv",
                ["reader", "--engine", "r", "--output", "unused", "--sanitizers", "--", "unused"],
            ),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as rejected,
        ):
            reader.main()
        self.assertEqual(rejected.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
