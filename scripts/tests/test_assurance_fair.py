"""Advisory completion must not mask a tool failure or claim another source."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import assurance_fair as fair

SHA = "6074b9fb3fa28931b7521069782aab98ae49dde1"
ACTUAL_LOG = (
    Path(__file__).resolve().parents[2]
    / "research/qualification/assurance-2026-12-11/fair-hub-howfairis-exact.log"
)


class ClassificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.log = ACTUAL_LOG.read_text()

    def test_actual_missing_badge_is_complete_with_raw_failure_retained(self) -> None:
        result = fair.classify(self.log, "", 1, SHA)
        self.assertEqual(result["status"], "assessment_completed_advisory")
        self.assertEqual(result["raw_exit_code"], 1)
        self.assertEqual(result["calculated_parts"], 3)
        self.assertEqual(
            result["categories"],
            dict(zip(fair.CATEGORIES, [True, True, False, True, False], strict=True)),
        )
        self.assertFalse(result["certification"])
        self.assertFalse(result["registry_acceptance"])
        self.assertFalse(result["owner_acceptance"])

    def test_other_upstream_badge_outcomes_remain_advisory(self) -> None:
        prefix = "It seems you have not yet added the fair-software.eu badge"
        for message, code, expected in (
            (
                "Expected badge is equal to the actual badge. It's all good.",
                0,
                "existing_badge_matches",
            ),
            (
                "Congratulations! The compliance of your repository exceeds",
                1,
                "badge_understates_result",
            ),
            (
                "The compliance of your repository is different from the current",
                1,
                "badge_differs",
            ),
        ):
            with self.subTest(expected=expected):
                result = fair.classify(self.log.replace(prefix, message), "", code, SHA)
                self.assertEqual(result["status"], "assessment_completed_advisory")
                self.assertEqual(result["badge_call_to_action"], expected)

    def test_source_missing_duplicate_partial_and_bad_codes_fail(self) -> None:
        for log, stderr, code in (
            (self.log.replace(SHA, "0" * 40), "", 1),
            (
                self.log.replace(fair.REPOSITORY, "https://github.com/example/other"),
                "",
                1,
            ),
            (self.log + "\nbranch: " + SHA + "\n", "", 1),
            (self.log.replace("(5/5) checklist", ""), "", 1),
            (self.log + "\n(5/5) checklist\n", "", 1),
            (
                self.log.replace(
                    "Calculated compliance: ● ● ○ ● ○", "Calculated compliance: ● ● ○ ●"
                ),
                "",
                1,
            ),
            (self.log + "\nCalculated compliance: ● ● ○ ● ○\n", "", 1),
            (self.log, "requests.exceptions.HTTPError:403 forbidden", 1),
            (self.log, "", 0),
            (self.log, "", 2),
            (self.log + "x" * (1024 * 1024), "", 1),
            ("", "HTTP403 asking default branch", 1),
        ):
            with self.subTest(code=code, stderr=stderr, length=len(log)):
                result = fair.classify(log, stderr, code, SHA)
                self.assertEqual(result["status"], "operational_failure")
                self.assertIsNone(result["categories"])
                self.assertIsNone(result["calculated_parts"])

    def test_mutable_or_malformed_revision_is_rejected(self) -> None:
        for revision in ("main", "6074b9", SHA.upper(), "-option", "../main"):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                fair.classify(self.log, "", 1, revision)


class CaptureTests(unittest.TestCase):
    def test_source_mismatch_or_mutable_ref_blocks_execution(self) -> None:
        for revision in ("main", SHA):
            with (
                patch.object(fair.subprocess, "check_output", return_value="0" * 40),
                self.assertRaises(ValueError),
            ):
                fair.source_bindings(Path("."), revision)

    def test_source_present_absent_and_git_error_are_distinct(self) -> None:
        replies = [SHA, "README.md", b"# Source\n", "", "", ""]
        with patch.object(fair.subprocess, "check_output", side_effect=replies):
            result = fair.source_bindings(Path("."), SHA)
        self.assertTrue(result[0]["present"])
        self.assertEqual(result[0]["size_bytes"], 9)
        self.assertTrue(all(not row["present"] for row in result[1:]))
        with (
            patch.object(
                fair.subprocess,
                "check_output",
                side_effect=subprocess.CalledProcessError(128, ["git"]),
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            fair.source_bindings(Path("."), SHA)

    def test_capture_preserves_bytes_and_has_no_ambient_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "repo"
            root.mkdir()
            output = base / "result"
            completed = subprocess.CompletedProcess([], 1, ACTUAL_LOG.read_bytes(), b"")
            with (
                patch.object(fair, "source_bindings", return_value=[]),
                patch.dict(
                    fair.os.environ,
                    {
                        "APIKEY_GITHUB": "invented:never-forwarded",
                        "HTTPS_PROXY": "http://proxy.invalid:3128",
                    },
                    clear=True,
                ),
                patch.object(fair.importlib.metadata, "version", return_value="0.14.2"),
                patch.object(fair.subprocess, "run", return_value=completed) as run,
            ):
                result = fair.run(root, SHA, output)
            self.assertEqual(result["status"], "assessment_completed_advisory")
            self.assertEqual((output / "stdout.log").read_bytes(), completed.stdout)
            self.assertEqual(json.loads((output / "assessment.json").read_text()), result)
            args, kwargs = run.call_args
            self.assertEqual(args[0][1:], ["--branch", SHA, fair.REPOSITORY])
            self.assertEqual(
                set(kwargs["env"]),
                {
                    "PATH",
                    "LANG",
                    "PYTHONIOENCODING",
                    "PYTHONNOUSERSITE",
                    "NETRC",
                    "HTTPS_PROXY",
                },
            )
            self.assertFalse(Path(kwargs["env"]["NETRC"]).exists())
            self.assertEqual(kwargs["timeout"], 300)

    def test_timeout_retains_partial_evidence_and_fails(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "repo"
            root.mkdir()
            error = subprocess.TimeoutExpired([], 300, output=b"partial", stderr=b"timeout")
            with (
                patch.object(fair, "source_bindings", return_value=[]),
                patch.object(fair.importlib.metadata, "version", return_value="0.14.2"),
                patch.object(fair.subprocess, "run", side_effect=error),
            ):
                result = fair.run(root, SHA, base / "result")
            self.assertEqual(result["status"], "operational_failure")
            self.assertEqual(result["raw_exit_code"], 124)
            self.assertEqual((base / "result/stdout.log").read_bytes(), b"partial")

    def test_output_and_tool_identity_guards(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "repo"
            root.mkdir()
            for output in (base, root / "result"):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    fair.run(root, SHA, output)
            link = base / "link"
            link.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                fair.run(root, SHA, link / "result")
            with (
                patch.object(fair, "source_bindings", return_value=[]),
                patch.object(fair.importlib.metadata, "version", return_value="0.0.0"),
                self.assertRaises(ValueError),
            ):
                fair.run(root, SHA, base / "result")

    def test_cli_launch_error_is_retained_without_exception_details(self) -> None:
        for error in (FileNotFoundError("private-detail"), PermissionError("private-detail")):
            with self.subTest(error=type(error).__name__), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                root = base / "repo"
                root.mkdir()
                output = base / "result"
                with (
                    patch.object(fair, "source_bindings", return_value=[]),
                    patch.object(fair.importlib.metadata, "version", return_value="0.14.2"),
                    patch.object(fair.subprocess, "run", side_effect=error),
                ):
                    result = fair.run(root, SHA, output)
                self.assertEqual(result["status"], "operational_failure")
                self.assertEqual(result["execution_outcome"], "launch_failed")
                self.assertIsNone(result["raw_exit_code"])
                self.assertEqual(result["launch_error_type"], type(error).__name__)
                self.assertIsNone(result["categories"])
                self.assertEqual((output / "stdout.log").read_bytes(), b"")
                self.assertNotIn("private-detail", (output / "stderr.log").read_text())
                self.assertEqual(json.loads((output / "assessment.json").read_text()), result)


if __name__ == "__main__":
    unittest.main()
