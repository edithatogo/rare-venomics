"""Advisory completion must not mask a tool failure or claim another source."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import assurance_fair as fair

SHA = "6074b9fb3fa28931b7521069782aab98ae49dde1"
ACTUAL_LOG = (
    Path(__file__).resolve().parents[2]
    / "research/qualification/assurance-2026-12-11/fair-hub-howfairis-exact.log"
)


def transport_receipt(code: int = 1, events: list[dict] | None = None) -> dict:
    return {
        "schema_version": 1,
        "source_revision": SHA,
        "completed": True,
        "cli_exit_code": code,
        "requests": events
        if events is not None
        else [{"endpoint": "repository", "status_code": 200, "disposition": "response_received"}],
    }


def response(status: int, body: bytes = b"", headers: dict | None = None) -> requests.Response:
    result = requests.Response()
    result.status_code = status
    result._content = body
    result._content_consumed = True
    result.headers.update(headers or {})
    result.url = fair.REPOSITORY_API
    return result


class ClassificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.log = ACTUAL_LOG.read_text()

    def test_actual_missing_badge_is_complete_with_raw_failure_retained(self) -> None:
        result = fair.classify(self.log, "", 1, SHA, transport_receipt())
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
                result = fair.classify(
                    self.log.replace(prefix, message), "", code, SHA, transport_receipt(code)
                )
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
                result = fair.classify(log, stderr, code, SHA, transport_receipt(code))
                self.assertEqual(result["status"], "operational_failure")
                self.assertIsNone(result["categories"])
                self.assertIsNone(result["calculated_parts"])

    def test_mutable_or_malformed_revision_is_rejected(self) -> None:
        for revision in ("main", "6074b9", SHA.upper(), "-option", "../main"):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                fair.classify(self.log, "", 1, revision)

    def test_plausible_score_does_not_hide_swallowed_http_errors(self) -> None:
        for evidence in (
            None,
            {},
            transport_receipt(events=[]),
            {**transport_receipt(), "source_revision": "0" * 40},
            {**transport_receipt(), "completed": False},
            {**transport_receipt(), "cli_exit_code": 0},
            {**transport_receipt(), "requests": "not-a-list"},
            transport_receipt(events=[None]),
            transport_receipt(events=[{"disposition": "retry"}]),
            transport_receipt(events=[{"status_code": 403, "disposition": "operational_failure"}]),
        ):
            with self.subTest(evidence=evidence):
                result = fair.classify(self.log, "", 1, SHA, evidence)
                self.assertEqual(result["status"], "operational_failure")
                self.assertIsNone(result["categories"])
                self.assertIsNone(result["calculated_parts"])


class HttpObservationTests(unittest.TestCase):
    def request(self, send, url=fair.REPOSITORY_API, token="", **kwargs):
        return fair.request_with_evidence(
            send, "GET", url, events=self.events, token=token, revision=SHA, **kwargs
        )

    def setUp(self) -> None:
        self.events = []

    def test_auth_is_bound_to_exact_api_get_and_license_revision(self) -> None:
        calls = []

        def send(method, url, **kwargs):
            calls.append((method, url, kwargs))
            return response(200, json.dumps({"id": fair.REPOSITORY_ID, "private": False}).encode())

        self.request(send, token="invented-token")
        self.request(send, fair.REPOSITORY_API + "/license", token="invented-token")
        for url in (
            fair.REPOSITORY,
            "https://raw.githubusercontent.com/edithatogo/rare-venomics/" + SHA + "/README.md",
            "https://api.github.com.evil.invalid/repos/edithatogo/rare-venomics",
            fair.REPOSITORY_API + "-other",
            "http://api.github.com/repos/edithatogo/rare-venomics",
        ):
            self.request(send, url, token="invented-token")
        for _, _, options in calls[:2]:
            self.assertEqual(options["headers"]["Authorization"], "Bearer invented-token")
            self.assertFalse(options["allow_redirects"])
            self.assertEqual(options["timeout"], 10)
        self.assertEqual(calls[1][2]["params"], {"ref": SHA})
        self.assertTrue(self.events[0]["public_repository_identity_verified"])
        for _, _, options in calls[2:]:
            self.assertNotIn("Authorization", options.get("headers", {}))
        self.assertNotIn("invented-token", json.dumps(self.events))
        with self.assertRaises(ValueError):
            fair.request_with_evidence(
                send, "POST", fair.REPOSITORY_API, events=[], token="", revision=SHA
            )

    def test_transient_status_retries_are_bounded_and_remain_in_evidence(self) -> None:
        for status in (429, 500, 502, 503, 504, 403):
            self.events = []
            replies = [
                response(status, headers={"X-RateLimit-Remaining": "0", "Retry-After": "2"}),
                response(200),
            ]
            with patch.object(fair.time, "sleep") as sleep:
                result = self.request(
                    lambda *args, replies=replies, **kw: replies.pop(0),
                    fair.REPOSITORY_API + "/license",
                )
            self.assertEqual(result.status_code, 200)
            self.assertEqual(
                [x["disposition"] for x in self.events], ["retry", "response_received"]
            )
            sleep.assert_called_once_with(2)
        self.events = []
        with patch.object(fair.time, "sleep") as sleep:
            self.request(lambda *args, **kw: response(429), fair.REPOSITORY_API + "/license")
        self.assertEqual(len(self.events), 3)
        self.assertEqual(self.events[-1]["disposition"], "operational_failure")
        self.assertEqual(sleep.call_count, 2)
        for retry_after in ("60", "Wed, 16 Dec 2026 12:00:00 GMT", "invalid"):
            self.events = []
            with patch.object(fair.time, "sleep") as sleep:
                self.request(
                    lambda *args, retry_after=retry_after, **kw: response(
                        429, headers={"Retry-After": retry_after}
                    )
                )
            self.assertEqual(len(self.events), 1)
            self.assertEqual(self.events[-1]["disposition"], "operational_failure")
            sleep.assert_not_called()

    def test_failures_do_not_become_absent_metadata_or_public_repository(self) -> None:
        for status in (301, 401, 403, 404, 422):
            self.events = []
            self.request(lambda *args, status=status, **kw: response(status))
            self.assertEqual(self.events[-1]["disposition"], "operational_failure")
        for body in (
            b"invalid-json",
            b"[]",
            b'{"id": 1, "private": false}',
            json.dumps({"id": fair.REPOSITORY_ID, "private": True}).encode(),
        ):
            self.events = []
            self.request(lambda *args, body=body, **kw: response(200, body))
            self.assertEqual(self.events[-1]["disposition"], "operational_failure")
        self.events = []
        self.request(lambda *args, **kw: response(404), fair.REPOSITORY_API + "/license")
        self.assertEqual(self.events[-1]["disposition"], "metadata_absent")
        self.events = []
        self.request(lambda *args, **kw: response(404), fair.REPOSITORY_API + "/commits")
        self.assertEqual(self.events[-1]["disposition"], "operational_failure")

    def test_transport_exception_is_retained_without_private_message(self) -> None:
        def failing(*args, **kwargs):
            raise requests.ConnectionError("private-url-or-token")

        with patch.object(fair.time, "sleep"), self.assertRaises(requests.ConnectionError):
            self.request(failing)
        self.assertEqual(len(self.events), 3)
        self.assertEqual(self.events[-1]["error_type"], "ConnectionError")
        self.assertEqual(self.events[-1]["disposition"], "operational_failure")
        self.assertNotIn("private-url-or-token", json.dumps(self.events))


class ObservedEntrypointTests(unittest.TestCase):
    def test_observer_preserves_raw_exit_and_restores_requests(self) -> None:
        def cli(**kwargs):
            self.assertEqual(kwargs["args"], ["--branch", SHA, fair.REPOSITORY])
            requests.get(fair.REPOSITORY_API + "/license", timeout=10).raise_for_status()
            raise SystemExit(1)

        entrypoint = SimpleNamespace(group="console_scripts", name="howfairis", load=lambda: cli)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / fair.HTTP_EVIDENCE
            with (
                patch.object(fair.importlib.metadata, "version", return_value=fair.TOOL_VERSION),
                patch.object(
                    fair.importlib.metadata,
                    "distribution",
                    return_value=SimpleNamespace(entry_points=[entrypoint]),
                ),
                patch.object(
                    requests.sessions.Session, "request", return_value=response(200)
                ) as send,
                patch.dict(fair.os.environ, {"FAIR_GITHUB_TOKEN": "invented-token"}),
            ):
                self.assertEqual(fair.observe_cli(SHA, output), 1)
                self.assertIs(requests.sessions.Session.request, send)
            receipt = json.loads(output.read_text())
            self.assertTrue(receipt["completed"])
            self.assertEqual(receipt["cli_exit_code"], 1)
            self.assertTrue(receipt["requests"][0]["authenticated"])
            self.assertNotIn("invented-token", output.read_text())

    def test_entrypoint_return_failure_and_missing_entrypoint(self) -> None:
        def failed(**kwargs):
            raise RuntimeError("private-detail")

        for cli, entries, expected in (
            (lambda **kwargs: None, 1, 0),
            (failed, 1, 2),
            (lambda **kwargs: None, 0, 2),
            (lambda **kwargs: None, 2, 2),
            (lambda **kwargs: sys.exit("private-detail"), 1, 2),
        ):
            entrypoint = SimpleNamespace(
                group="console_scripts", name="howfairis", load=lambda cli=cli: cli
            )
            with tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / fair.HTTP_EVIDENCE
                err = io.StringIO()
                with (
                    patch.object(
                        fair.importlib.metadata, "version", return_value=fair.TOOL_VERSION
                    ),
                    patch.object(
                        fair.importlib.metadata,
                        "distribution",
                        return_value=SimpleNamespace(entry_points=[entrypoint] * entries),
                    ),
                    contextlib.redirect_stderr(err),
                ):
                    self.assertEqual(fair.observe_cli(SHA, output), expected)
                self.assertNotIn("private-detail", err.getvalue())
        with self.assertRaises(ValueError):
            fair.observe_cli("main", Path("unused"))
        with (
            patch.object(fair.importlib.metadata, "version", return_value="0.0.0"),
            self.assertRaises(ValueError),
        ):
            fair.observe_cli(SHA, Path("unused"))


class ToolSourceTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.wheel = self.base / "howfairis-0.14.2+rv.1-py3-none-any.whl"
        self.wheel_bytes = b"reviewed derivative wheel fixture\n"
        self.wheel.write_bytes(self.wheel_bytes)
        self.wheel_digest = hashlib.sha256(self.wheel_bytes).hexdigest()
        self.module = self.base / "checklist_mixin.py"
        self.parser = self.base / "readme.py"
        self.version_module = self.base / "__version__.py"
        self.module.write_bytes(b"reviewed upstream checklist fixture\n")
        self.parser.write_bytes(b"reviewed parser fixture\n")
        self.version_module.write_bytes(b'__version__ = "0.14.2+rv.1"\n')
        self.modules = {
            "howfairis/mixins/checklist_mixin.py": self.module,
            "howfairis/readme.py": self.parser,
            "howfairis/__version__.py": self.version_module,
        }
        self.expected_digest = hashlib.sha256(self.module.read_bytes()).hexdigest()
        self.url = self.wheel.as_uri()
        self.raw = json.dumps({"url": self.url, "archive_info": {}})
        self.distribution = SimpleNamespace(
            version=fair.TOOL_VERSION,
            read_text=lambda name: self.raw,
            locate_file=lambda name: self.modules[name],
        )
        mocks = [
            patch.object(
                fair.importlib.metadata, "distribution", return_value=self.distribution
            ),
            patch.dict(fair.os.environ, {"FAIR_DERIVATIVE_WHEEL": str(self.wheel)}),
            patch.object(fair, "TOOL_WHEEL_SHA256", self.wheel_digest, create=True),
            patch.object(fair, "TOOL_WHEEL_SIZE", len(self.wheel_bytes), create=True),
            patch.object(fair, "TOOL_CHECKLIST_SHA256", self.expected_digest),
            patch.object(
                fair,
                "TOOL_README_SHA256",
                hashlib.sha256(self.parser.read_bytes()).hexdigest(),
                create=True,
            ),
            patch.object(
                fair,
                "TOOL_VERSION_MODULE_SHA256",
                hashlib.sha256(self.version_module.read_bytes()).hexdigest(),
                create=True,
            ),
        ]
        for mocked in mocks:
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_exact_derivative_url_wheel_and_module_hashes(self) -> None:
        for info in (
            {},
            {"hashes": {"sha256": self.wheel_digest}},
            {"hash": "sha256=" + self.wheel_digest},
        ):
            self.raw = json.dumps({"url": self.url, "archive_info": info})
            result = fair.verified_tool_source()
            self.assertEqual(result["revision"], fair.TOOL_SOURCE_REVISION)
            self.assertEqual(result["upstream_source_url"], fair.TOOL_SOURCE_URL)
            self.assertEqual(result["upstream_archive_sha256"], fair.TOOL_ARCHIVE_SHA256)
            self.assertEqual(result["wheel_sha256"], self.wheel_digest)
            self.assertEqual(result["checklist_module_sha256"], self.expected_digest)
            self.assertEqual(result["archive_hash_present_in_installation_metadata"], bool(info))
            self.assertEqual(set(result["module_sha256"]), set(self.modules))

    def test_missing_malformed_wrong_source_and_digest_are_rejected(self) -> None:
        for raw in (
            None,
            "x" * 8193,
            "not-json",
            "[]",
            "{}",
            json.dumps({"url": fair.TOOL_SOURCE_URL, "archive_info": {}}),
            json.dumps({"url": self.url + "?changed=1", "archive_info": {}}),
            json.dumps({"url": (self.base / "other.whl").as_uri(), "archive_info": {}}),
            json.dumps({"url": self.url, "archive_info": []}),
            json.dumps({"url": self.url, "archive_info": {"hashes": []}}),
            json.dumps({"url": self.url, "archive_info": {"hashes": {"sha256": None}}}),
            json.dumps({"url": self.url, "archive_info": {"hashes": {"sha256": "0" * 64}}}),
            json.dumps({"url": self.url, "archive_info": {"hash": "sha256=" + "0" * 64}}),
        ):
            self.raw = raw
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                fair.verified_tool_source()

    def test_changed_missing_symlink_or_oversized_module_is_rejected(self) -> None:
        for module in self.modules.values():
            original = module.read_bytes()
            with self.subTest(module=module.name):
                module.write_bytes(b"changed module\n")
                with self.assertRaisesRegex(ValueError, "module differs"):
                    fair.verified_tool_source()
                module.unlink()
                with self.assertRaises(ValueError):
                    fair.verified_tool_source()
                target = self.base / "target.py"
                target.write_bytes(original)
                module.symlink_to(target)
                with self.assertRaises(ValueError):
                    fair.verified_tool_source()
                module.unlink()
                module.write_bytes(b"x" * (64 * 1024 + 1))
                with self.assertRaises(ValueError):
                    fair.verified_tool_source()
                module.write_bytes(original)

    def test_wheel_path_bytes_and_distribution_version_are_required(self) -> None:
        for value in ("", "relative.whl", str(self.base / "other.whl")):
            with (
                self.subTest(value=value),
                patch.dict(fair.os.environ, {"FAIR_DERIVATIVE_WHEEL": value}),
                self.assertRaises(ValueError),
            ):
                fair.verified_tool_source()
        for changed in (b"x", b"x" * len(self.wheel_bytes)):
            self.wheel.write_bytes(changed)
            with self.assertRaises(ValueError):
                fair.verified_tool_source()
        self.wheel.write_bytes(self.wheel_bytes)
        target = self.base / "wheel-copy.whl"
        self.wheel.rename(target)
        self.wheel.symlink_to(target)
        with self.assertRaises(ValueError):
            fair.verified_tool_source()
        self.wheel.unlink()
        target.rename(self.wheel)
        self.distribution.version = "0.0.0"
        with self.assertRaises(ValueError):
            fair.verified_tool_source()

    def test_old_same_version_installation_cannot_launch_or_claim_fixed_revision(self) -> None:
        self.raw = None
        root = self.base / "repo"
        root.mkdir()
        output = self.base / "result"
        with (
            patch.object(fair, "source_bindings", return_value=[]),
            patch.object(fair.importlib.metadata, "version", return_value=fair.TOOL_VERSION),
            patch.object(fair.subprocess, "run") as launch,
            self.assertRaisesRegex(ValueError, "installation metadata is missing"),
        ):
            fair.run(root, SHA, output)
        launch.assert_not_called()
        self.assertFalse(output.exists())

class CaptureTests(unittest.TestCase):
    def setUp(self) -> None:
        source = patch.object(
            fair, "verified_tool_source", return_value={"revision": fair.TOOL_SOURCE_REVISION}
        )
        source.start()
        self.addCleanup(source.stop)

    def test_source_mismatch_or_mutable_ref_blocks_execution(self) -> None:
        for revision in ("main", SHA):
            with (
                patch.object(fair.subprocess, "check_output", return_value="0" * 40),
                self.assertRaises(ValueError),
            ):
                fair.source_bindings(Path("."), revision)

    def test_source_present_absent_and_git_error_are_distinct(self) -> None:
        replies = [SHA, "README.md", b"# Source\n", "", "", "", ""]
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

            def execute(*args, **kwargs):
                (Path(kwargs["cwd"]) / fair.HTTP_EVIDENCE).write_text(
                    json.dumps(transport_receipt())
                )
                return completed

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
                patch.object(fair.importlib.metadata, "version", return_value=fair.TOOL_VERSION),
                patch.object(fair.subprocess, "run", side_effect=execute) as run,
            ):
                result = fair.run(root, SHA, output)
            self.assertEqual(result["status"], "assessment_completed_advisory")
            self.assertEqual((output / "stdout.log").read_bytes(), completed.stdout)
            self.assertEqual(json.loads((output / "assessment.json").read_text()), result)
            args, kwargs = run.call_args
            self.assertEqual(args[0][1], "-I")
            self.assertEqual(args[0][-2:], ["--observe-howfairis", SHA])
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

    def test_capture_requires_actual_transport_receipt_and_minimises_token(self) -> None:
        for contents in (
            None,
            "not-json",
            "[]",
            "x" * (1024 * 1024 + 1),
            json.dumps(transport_receipt()),
        ):
            with (
                self.subTest(contents_length=len(contents or "")),
                tempfile.TemporaryDirectory() as folder,
            ):
                base = Path(folder)
                root = base / "repo"
                root.mkdir()
                output = base / "result"

                def execute(*args, contents=contents, output=output, **kwargs):
                    self.assertEqual(kwargs["env"]["FAIR_GITHUB_TOKEN"], "invented-token")
                    self.assertNotIn("APIKEY_GITHUB", kwargs["env"])
                    if contents is not None:
                        (output / fair.HTTP_EVIDENCE).write_text(contents)
                    return subprocess.CompletedProcess([], 1, ACTUAL_LOG.read_bytes(), b"")

                with (
                    patch.object(fair, "source_bindings", return_value=[]),
                    patch.object(
                        fair.importlib.metadata, "version", return_value=fair.TOOL_VERSION
                    ),
                    patch.dict(fair.os.environ, {"FAIR_GITHUB_TOKEN": "invented-token"}),
                    patch.object(fair.subprocess, "run", side_effect=execute),
                ):
                    result = fair.run(root, SHA, output)
                expected = (
                    "assessment_completed_advisory"
                    if contents == json.dumps(transport_receipt())
                    else "operational_failure"
                )
                self.assertEqual(result["status"], expected)
                self.assertTrue(result["github_or_gitlab_credentials_supplied"])
                self.assertNotIn("invented-token", json.dumps(result))

    def test_timeout_retains_partial_evidence_and_fails(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "repo"
            root.mkdir()
            error = subprocess.TimeoutExpired([], 300, output=b"partial", stderr=b"timeout")
            with (
                patch.object(fair, "source_bindings", return_value=[]),
                patch.object(fair.importlib.metadata, "version", return_value=fair.TOOL_VERSION),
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
                    patch.object(
                        fair.importlib.metadata, "version", return_value=fair.TOOL_VERSION
                    ),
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


class PreassessmentFailureTests(unittest.TestCase):
    def setUp(self) -> None:
        environment = patch.dict(
            fair.os.environ,
            {
                "GITHUB_ACTIONS": "true",
                "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
                "GITHUB_REPOSITORY_ID": str(fair.REPOSITORY_ID),
                "GITHUB_RUN_ID": "123456789",
                "GITHUB_RUN_ATTEMPT": "2",
                "GITHUB_JOB": "howfairis",
            },
            clear=True,
        )
        environment.start()
        self.addCleanup(environment.stop)

    def test_failure_receipt_has_no_assessment_or_tool_verification(self) -> None:
        for stage in ("setup_uv", "install_cli", "environment_check", "qualify_cli"):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                root = base / "repo"
                root.mkdir()
                output = base / "result"
                bindings = [{"path": "README.md", "present": False}]
                with (
                    patch.object(fair, "source_bindings", return_value=bindings),
                    patch.object(
                        fair, "verified_tool_source", side_effect=AssertionError("not verified")
                    ),
                    patch.object(
                        fair, "observe_cli", side_effect=AssertionError("not assessed")
                    ),
                    patch.dict(fair.os.environ, {"FAIR_GITHUB_TOKEN": "invented-token"}),
                ):
                    result = fair.record_preassessment_failure(root, SHA, output, stage)
                self.assertEqual(result["status"], "operational_failure")
                self.assertEqual(result["execution_outcome"], "preassessment_failed")
                self.assertEqual(result["failed_stage"], stage)
                self.assertEqual(
                    result["workflow_execution"],
                    {
                        "repository_id": fair.REPOSITORY_ID,
                        "run_id": "123456789",
                        "run_attempt": 2,
                        "job_key": "howfairis",
                        "identity_source": "github_actions_runner_environment",
                    },
                )
                self.assertEqual(result["source_files"], bindings)
                self.assertEqual(result["source_revision"], SHA)
                self.assertFalse(result["assessment_executed"])
                self.assertFalse(result["owner_acceptance"])
                for field in (
                    "raw_exit_code",
                    "categories",
                    "calculated_parts",
                    "badge_call_to_action",
                    "tool_version",
                    "tool_source_identity",
                ):
                    self.assertIsNone(result[field])
                self.assertEqual(
                    json.loads((output / "assessment.json").read_text()), result
                )
                self.assertNotIn("invented-token", json.dumps(result))
                self.assertEqual(
                    sorted(path.name for path in output.iterdir()), ["assessment.json"]
                )

    def test_failure_receipt_rejects_invalid_stage_source_and_output(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "repo"
            root.mkdir()
            output = base / "result"
            with (
                patch.object(fair, "source_bindings", return_value=[]),
                self.assertRaises(ValueError),
            ):
                fair.record_preassessment_failure(root, SHA, output, "arbitrary")
            self.assertFalse(output.exists())
            with (
                patch.object(fair, "source_bindings", side_effect=ValueError("wrong source")),
                self.assertRaises(ValueError),
            ):
                fair.record_preassessment_failure(root, SHA, output, "environment_check")
            self.assertFalse(output.exists())
            with patch.object(fair, "source_bindings", return_value=[]):
                for invalid in (base, root / "result"):
                    with self.subTest(output=invalid), self.assertRaises(ValueError):
                        fair.record_preassessment_failure(
                            root, SHA, invalid, "environment_check"
                        )
                fair.record_preassessment_failure(root, SHA, output, "environment_check")
                first = (output / "assessment.json").read_bytes()
                with self.assertRaises(ValueError):
                    fair.record_preassessment_failure(root, SHA, output, "install_cli")
                self.assertEqual((output / "assessment.json").read_bytes(), first)

    def test_failure_receipt_requires_valid_workflow_execution_identity(self) -> None:
        for key, value in (
            ("GITHUB_ACTIONS", ""),
            ("GITHUB_REPOSITORY", "example/other"),
            ("GITHUB_REPOSITORY_ID", "1"),
            ("GITHUB_RUN_ID", ""),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ID", "not-a-run"),
            ("GITHUB_RUN_ATTEMPT", "0"),
            ("GITHUB_RUN_ATTEMPT", "2.0"),
            ("GITHUB_JOB", "other"),
        ):
            with (
                self.subTest(key=key, value=value),
                tempfile.TemporaryDirectory() as folder,
                patch.dict(fair.os.environ, {key: value}),
            ):
                base = Path(folder)
                root = base / "repo"
                root.mkdir()
                output = base / "result"
                with (
                    patch.object(fair, "source_bindings", return_value=[]),
                    self.assertRaises(ValueError),
                ):
                    fair.record_preassessment_failure(root, SHA, output, "environment_check")
                self.assertFalse(output.exists())


    def test_capture_preflight_rejection_retains_no_assessment(self) -> None:
        for version, identity_error in (
            ("0.0.0", None),
            (fair.TOOL_VERSION, ValueError("private-detail")),
            (fair.TOOL_VERSION, OSError("private-detail")),
        ):
            with (
                self.subTest(version=version, error=type(identity_error).__name__),
                tempfile.TemporaryDirectory() as folder,
            ):
                base = Path(folder)
                root = base / "repo"
                root.mkdir()
                output = base / "result"
                bindings = [{"path": "README.md", "present": False}]
                with (
                    patch.object(fair, "source_bindings", return_value=bindings),
                    patch.object(fair.importlib.metadata, "version", return_value=version),
                    patch.object(fair, "verified_tool_source", side_effect=identity_error),
                    patch.object(fair.subprocess, "run") as launch,
                ):
                    result = fair.run(root, SHA, output, retain_preflight_failure=True)
                launch.assert_not_called()
                self.assertEqual(result["status"], "operational_failure")
                self.assertEqual(result["execution_outcome"], "capture_preflight_failed")
                self.assertEqual(result["failed_stage"], "capture_preflight")
                self.assertEqual(result["workflow_step_outcome"], "failure")
                self.assertEqual(result["source_files"], bindings)
                self.assertEqual(result["workflow_execution"]["run_id"], "123456789")
                self.assertFalse(result["assessment_executed"])
                for field in (
                    "categories",
                    "calculated_parts",
                    "raw_exit_code",
                    "tool_version",
                    "tool_source_identity",
                    "badge_call_to_action",
                ):
                    self.assertIsNone(result[field])
                self.assertEqual(list(output.iterdir()), [output / "assessment.json"])
                self.assertEqual(json.loads((output / "assessment.json").read_text()), result)
                self.assertNotIn("private-detail", json.dumps(result))

    def test_capture_preflight_cli_preserves_failing_exit(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "repo"
            root.mkdir()
            output = base / "result"
            argv = [
                "assurance_fair.py",
                "--root",
                str(root),
                "--source-revision",
                SHA,
                "--out",
                str(output),
            ]
            with (
                patch.object(fair.sys, "argv", argv),
                patch.object(fair, "source_bindings", return_value=[]),
                patch.object(fair.importlib.metadata, "version", return_value="0.0.0"),
                patch.object(fair.subprocess, "run") as launch,
                contextlib.redirect_stdout(io.StringIO()),
                self.assertRaises(SystemExit) as raised,
            ):
                fair.main()
            self.assertEqual(raised.exception.code, 1)
            launch.assert_not_called()
            self.assertEqual(
                json.loads((output / "assessment.json").read_text())["execution_outcome"],
                "capture_preflight_failed",
            )

    def test_preflight_does_not_overwrite_or_accept_invalid_source(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            root = base / "repo"
            root.mkdir()
            output = base / "result"
            with (
                patch.object(fair, "source_bindings", side_effect=ValueError("wrong source")),
                self.assertRaises(ValueError),
            ):
                fair.run(root, SHA, output, retain_preflight_failure=True)
            self.assertFalse(output.exists())
            output.mkdir()
            retained = output / "assessment.json"
            retained.write_bytes(b"prior evidence")
            with self.assertRaises(ValueError):
                fair.run(root, SHA, output, retain_preflight_failure=True)
            self.assertEqual(retained.read_bytes(), b"prior evidence")
            with (
                patch.object(fair, "source_bindings", return_value=[]),
                self.assertRaises(ValueError),
            ):
                fair.record_preassessment_failure(root, SHA, base / "new", "capture_preflight")
            self.assertFalse((base / "new").exists())


def run_pinned_upstream_regressions() -> None:
    """Exercise the real installed CLI and its HTTPError-catching mixins offline.

    This suite runs in the workflow's existing isolated FAIR environment, so the
    publisher runtime gains neither a new dependency nor a conditional test skip.
    """

    class PinnedUpstreamTests(unittest.TestCase):
        def test_actual_checklist_recognizes_current_provider_url(self) -> None:
            from howfairis.mixins.checklist_mixin import ChecklistMixin

            class ReadmeChecklist(ChecklistMixin):
                def __init__(self, readme: str) -> None:
                    self.readme = readme

                def _eval_regexes(self, regexes: list[str]) -> bool:
                    return any(re.search(pattern, self.readme) for pattern in regexes)

            self.assertEqual(fair.importlib.metadata.version("howfairis"), fair.TOOL_VERSION)
            current = "https://www.bestpractices.dev/projects/18196/badge"
            self.assertTrue(ReadmeChecklist(current).has_core_infrastructures_badge())
            self.assertFalse(
                ReadmeChecklist("# No checklist badge").has_core_infrastructures_badge()
            )

        def test_actual_cli_preserves_findings_but_rejects_swallowed_api_failures(self) -> None:
            self.assertEqual(fair.importlib.metadata.version("howfairis"), fair.TOOL_VERSION)
            for repository_status, license_status, private, expected_parts in (
                (200, 200, False, 3),
                (200, 404, False, 2),
                (403, 403, False, None),
                (429, 429, False, None),
                (200, 500, False, None),
                (200, 200, True, None),
            ):
                with (
                    self.subTest(
                        repository_status=repository_status,
                        license_status=license_status,
                        private=private,
                    ),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    output = Path(folder) / fair.HTTP_EVIDENCE
                    out, err = io.StringIO(), io.StringIO()

                    def send(
                        session,
                        method,
                        url,
                        repository_status=repository_status,
                        license_status=license_status,
                        private=private,
                        **kwargs,
                    ):
                        if url.startswith(fair.REPOSITORY_API):
                            self.assertEqual(
                                kwargs["headers"]["Authorization"], "Bearer invented-token"
                            )
                            self.assertFalse(kwargs["allow_redirects"])
                        else:
                            self.assertNotIn("Authorization", kwargs.get("headers", {}))
                        if url == fair.REPOSITORY_API:
                            return response(
                                repository_status,
                                json.dumps({"id": fair.REPOSITORY_ID, "private": private}).encode(),
                            )
                        if url == fair.REPOSITORY_API + "/license":
                            self.assertEqual(kwargs["params"]["ref"], SHA)
                            return response(license_status, b"{}")
                        if url == fair.REPOSITORY_API + "/commits":
                            return response(200, b"[]")
                        if url.endswith("/README.md"):
                            return response(200, b"# Rare Venomics\n")
                        if url.endswith("/CITATION.cff") or url.endswith("/codemeta.json"):
                            return response(200, b"{}")
                        return response(404)

                    with (
                        patch.dict(
                            fair.os.environ,
                            {"FAIR_GITHUB_TOKEN": "invented-token", "LANG": "C.UTF-8"},
                            clear=True,
                        ),
                        patch.object(requests.sessions.Session, "request", new=send),
                        patch.object(fair.time, "sleep"),
                        patch("howfairis.cli.cli.init_terminal_colors"),
                        contextlib.redirect_stdout(out),
                        contextlib.redirect_stderr(err),
                    ):
                        code = fair.observe_cli(SHA, output)
                    evidence = json.loads(output.read_text())
                    result = fair.classify(out.getvalue(), err.getvalue(), code, SHA, evidence)
                    self.assertEqual(result["calculated_parts"], expected_parts, result)
                    self.assertEqual(code, 1, err.getvalue())
                    self.assertIn("Calculated compliance:", out.getvalue())
                    self.assertEqual(
                        result["status"],
                        "operational_failure"
                        if expected_parts is None
                        else "assessment_completed_advisory",
                    )
                    self.assertNotIn("invented-token", output.read_text())
                    if repository_status in (403, 429):
                        plain_log = re.sub(r"\x1b\[[0-9;]*m", "", out.getvalue())
                        self.assertIn("× has_open_repository", plain_log)
                        self.assertIn("× has_license", plain_log)
                        self.assertIsNone(result["categories"])

    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(PinnedUpstreamTests)
    )
    raise SystemExit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--pinned-upstream"]:
        run_pinned_upstream_regressions()
    else:
        unittest.main()
