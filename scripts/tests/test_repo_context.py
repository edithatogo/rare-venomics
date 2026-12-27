"""Pinned shared-engine loading, deterministic views and closed failure modes."""

import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from http.client import HTTPMessage
from pathlib import Path
from unittest.mock import call, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import repo_context


class ContextAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        (self.root / "conductor").mkdir()
        self.payload = b"import json\nprint(json.dumps({'valid': True}))\n"
        self.lock = {
            "schema_version": 1,
            "repository": "edithatogo/repository-standards",
            "revision": "a" * 40,
            "path": "scripts/work_packages.py",
            "sha256": hashlib.sha256(self.payload).hexdigest(),
            "size_bytes": len(self.payload),
        }
        self.write_lock()
        (self.root / repo_context.DAG_PATH).write_text(
            json.dumps(
                {"milestones": [{"id": "T00.context", "status": "complete", "requires": []}]}
            ),
            encoding="utf-8",
        )
        (self.root / repo_context.MANIFEST_PATH).write_text('{"packages": []}', encoding="utf-8")
        (self.root / "conductor/tracks.md").write_text(
            repo_context.render_tracks(self.root), encoding="utf-8"
        )

    def write_lock(self):
        (self.root / repo_context.LOCK_PATH).write_text(json.dumps(self.lock), encoding="utf-8")

    def install(self, payload=None):
        with patch.object(
            repo_context, "urlopen", return_value=io.BytesIO(payload or self.payload)
        ):
            return repo_context.install_engine(self.root)

    def test_pinned_install_is_idempotent_and_run_is_isolated(self):
        target = self.install()
        self.assertEqual(target.read_bytes(), self.payload)
        with patch.object(repo_context, "urlopen", side_effect=AssertionError("must be offline")):
            self.assertEqual(repo_context.install_engine(self.root), target)
        self.assertEqual(repo_context.run_engine(self.root, "validate"), {"valid": True})
        result = subprocess.CompletedProcess([], 0, '{"valid":true}')
        with patch.object(repo_context.subprocess, "run", return_value=result) as run:
            repo_context.run_engine(
                self.root,
                "context",
                "WP-1",
                snapshot=self.root / "snapshot.json",
                changed=["source.py"],
            )
        argv = run.call_args.args[0]
        self.assertEqual(argv[1:3], ["-I", "-S"])
        self.assertEqual(argv[-2:], ["context", "WP-1"])
        self.assertIn("--snapshot", argv)
        self.assertEqual(argv[argv.index("--changed-path") + 1], "source.py")

    def test_candidate_paths_include_deletions_and_untracked_files(self):
        outputs = ["a" * 40 + "\n", "changed.py\0deleted.py\0", "new.py\0changed.py\0"]
        with patch.object(repo_context.subprocess, "check_output", side_effect=outputs) as git:
            self.assertEqual(
                repo_context.changed_paths(self.root, "origin/main"),
                ["changed.py", "deleted.py", "new.py"],
            )
        self.assertIn("--end-of-options", git.call_args_list[0].args[0])
        for base in ["--help", "main; echo unsafe", "", "a" * 201]:
            with self.subTest(base=base), self.assertRaises(ValueError):
                repo_context.changed_paths(self.root, base)
        with patch.object(repo_context.subprocess, "check_output", return_value="unknown"):
            with self.assertRaisesRegex(ValueError, "exact commit"):
                repo_context.changed_paths(self.root, "main")

    def test_cli_forwards_candidate_scope_to_central_checker(self):
        with (
            patch.object(repo_context, "changed_paths", return_value=["new.py"]),
            patch.object(repo_context, "run_engine", return_value={"errors": []}) as engine,
            redirect_stdout(io.StringIO()),
        ):
            repo_context.main(
                ["--root", str(self.root), "--changed-from", "origin/main", "conflicts", "WP-1"]
            )
        self.assertEqual(engine.call_args.kwargs["changed"], ["new.py"])
        with self.assertRaises(SystemExit):
            repo_context.main(["--changed-from", "main", "conflicts"])

    def test_rename_keeps_the_deleted_source_in_ownership_checks(self):
        def git(*args):
            return subprocess.run(
                ["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True
            )

        git("init", "--initial-branch=main")
        original = self.root / "elsewhere/original.txt"
        original.parent.mkdir()
        original.write_text("Synthetic ownership fixture\n" * 40, encoding="utf-8")
        git("add", "elsewhere/original.txt")
        git(
            "-c",
            "user.name=Ownership fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "Fixture baseline",
        )
        renamed = self.root / "owned/renamed.txt"
        renamed.parent.mkdir()
        original.rename(renamed)
        git("add", "elsewhere", "owned")
        self.assertIn("R100", git("diff", "--cached", "--name-status", "HEAD").stdout)
        observed = repo_context.changed_paths(self.root, "HEAD")
        self.assertIn("elsewhere/original.txt", observed)
        self.assertIn("owned/renamed.txt", observed)

    @staticmethod
    def http_error(code=503, retry_after=None):
        headers = HTTPMessage()
        if retry_after is not None:
            headers["Retry-After"] = retry_after
        return HTTPError("https://example.invalid", code, "unavailable", headers, io.BytesIO())

    def test_engine_retries_the_same_pinned_get_after_temporary_503(self):
        errors = [self.http_error(), self.http_error(retry_after="4")]
        with (
            patch.object(
                repo_context, "urlopen", side_effect=[*errors, io.BytesIO(self.payload)]
            ) as get,
            patch("time.sleep") as sleep,
        ):
            target = repo_context.install_engine(self.root)
        self.assertEqual(target.read_bytes(), self.payload)
        url = (
            "https://raw.githubusercontent.com/edithatogo/repository-standards/"
            + self.lock["revision"]
            + "/scripts/work_packages.py"
        )
        self.assertEqual(get.call_args_list, [call(url, timeout=30)] * 3)
        self.assertEqual(sleep.call_args_list, [call(1), call(120)])
        self.assertTrue(all(error.closed for error in errors))

    def test_last_permitted_get_can_survive_a_longer_provider_outage(self):
        # All three former request times (0, 1, 3) failed on 27 December.
        # This clock models recovery by the next observed success at 109s.
        clock = 0
        request_times = []

        def pause(seconds):
            nonlocal clock
            clock += seconds

        def provider(url, *, timeout):
            request_times.append(clock)
            if clock < 109:
                raise self.http_error()
            return io.BytesIO(self.payload)

        with (
            patch.object(repo_context, "urlopen", side_effect=provider) as get,
            patch("time.sleep", side_effect=pause),
        ):
            target = repo_context.install_engine(self.root)
            self.assertEqual(repo_context.install_engine(self.root), target)
        self.assertEqual(request_times, [0, 1, 121])
        self.assertEqual(get.call_args_list, [get.call_args_list[0]] * 3)
        self.assertEqual(target.read_bytes(), self.payload)

    def test_final_response_still_requires_the_pinned_bytes_after_the_maximum_wait(self):
        with (
            patch.object(
                repo_context,
                "urlopen",
                side_effect=[
                    self.http_error(retry_after="5"),
                    self.http_error(),
                    io.BytesIO(b"bad"),
                ],
            ),
            patch("time.sleep") as sleep,
            self.assertRaisesRegex(ValueError, "bytes differ"),
        ):
            repo_context.install_engine(self.root)
        self.assertEqual(sleep.call_args_list, [call(5), call(120)])
        self.assertFalse(repo_context.cache_path(self.root, self.lock).exists())

    def test_engine_stops_after_three_503s_or_an_unsupported_response(self):
        for code, wait, attempts in [
            (503, None, 3),
            (404, None, 1),
            (503, "6", 1),
            (503, "later", 1),
        ]:
            errors = [self.http_error(code, wait) for _ in range(attempts)]
            with (
                self.subTest(code=code, wait=wait),
                patch.object(repo_context, "urlopen", side_effect=errors) as get,
                patch("time.sleep") as sleep,
            ):
                with self.assertRaises(HTTPError) as raised:
                    repo_context.install_engine(self.root)
                self.assertIs(raised.exception, errors[-1])
                self.assertTrue(all(error.closed for error in errors))
                self.assertEqual(get.call_count, attempts)
                self.assertEqual(sleep.call_args_list, [call(1), call(120)][: attempts - 1])
                self.assertFalse(repo_context.cache_path(self.root, self.lock).exists())

    def test_engine_refuses_ambiguous_retry_after_headers(self):
        error = self.http_error(retry_after="5")
        error.headers["Retry-After"] = "120"
        with (
            patch.object(
                repo_context, "urlopen", side_effect=[error, io.BytesIO(self.payload)]
            ) as get,
            patch("time.sleep") as sleep,
            self.assertRaises(HTTPError),
        ):
            repo_context.install_engine(self.root)
        get.assert_called_once()
        sleep.assert_not_called()
        self.assertTrue(error.closed)
        self.assertFalse(repo_context.cache_path(self.root, self.lock).exists())

    def test_engine_never_retries_or_caches_changed_bytes_after_a_503(self):
        changed = io.BytesIO(b"x" * len(self.payload))
        with (
            patch.object(repo_context, "urlopen", side_effect=[self.http_error(), changed]) as get,
            patch("time.sleep") as sleep,
            self.assertRaisesRegex(ValueError, "bytes differ"),
        ):
            repo_context.install_engine(self.root)
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once_with(1)
        self.assertTrue(changed.closed)
        self.assertFalse(repo_context.cache_path(self.root, self.lock).exists())

    def test_changed_or_oversized_download_never_installed(self):
        for payload in [b"changed", b"x" * (repo_context.MAX_ENGINE_BYTES + 1)]:
            with self.subTest(size=len(payload)), self.assertRaises(ValueError):
                self.install(payload)
            self.assertFalse(repo_context.cache_path(self.root, self.lock).exists())

    def test_malformed_pins_fail_closed(self):
        original = self.lock.copy()
        for key, value in [
            ("schema_version", True),
            ("repository", "unknown/other"),
            ("path", "../arbitrary.py"),
            ("revision", "main"),
            ("sha256", "0"),
            ("size_bytes", True),
            ("size_bytes", 0),
            ("size_bytes", repo_context.MAX_ENGINE_BYTES + 1),
            ("unexpected", "field"),
        ]:
            with self.subTest(key=key, value=value):
                self.lock = original | {key: value}
                self.write_lock()
                with self.assertRaises(ValueError):
                    repo_context.read_lock(self.root)
        (self.root / repo_context.LOCK_PATH).write_text("[]", encoding="utf-8")
        with self.assertRaises(ValueError):
            repo_context.read_lock(self.root)

    def test_missing_changed_and_linked_engines_rejected(self):
        with self.assertRaises(ValueError):
            repo_context.engine_path(self.root)
        target = self.install()
        target.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            repo_context.engine_path(self.root)
        with self.assertRaises(ValueError):
            repo_context.install_engine(self.root)
        other = self.root / "engine.py"
        other.write_bytes(self.payload)
        self.assertEqual(repo_context.engine_path(self.root, other), other)
        target.unlink()
        target.symlink_to(other)
        with self.assertRaises(ValueError):
            repo_context.cache_path(self.root, self.lock)
        with self.assertRaises(ValueError):
            repo_context.engine_path(self.root, target)

    def test_lock_link_and_engine_failure_rejected(self):
        target = self.root / repo_context.LOCK_PATH
        other = self.root / "pin.json"
        target.rename(other)
        target.symlink_to(other)
        with self.assertRaises(ValueError):
            repo_context.read_lock(self.root)
        target.unlink()
        other.rename(target)
        self.install()
        with patch.object(
            repo_context.subprocess,
            "run",
            return_value=subprocess.CompletedProcess([], 1, "rejected"),
        ):
            with self.assertRaisesRegex(ValueError, "failed: rejected"):
                repo_context.run_engine(self.root, "validate")

    def test_linked_conductor_parent_cannot_supply_engine_pin(self):
        parent = self.root / "conductor"
        moved = self.root / "elsewhere"
        parent.rename(moved)
        parent.symlink_to(moved, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "repository file"):
            repo_context.read_lock(self.root)

    def test_malformed_graph_cannot_be_rendered(self):
        original = {"id": "M", "status": "pending", "requires": []}
        for data in [
            [],
            {},
            {"milestones": {}},
            {"milestones": [None]},
            {"milestones": [original, original]},
            {"milestones": [original | {"id": "M|injected"}]},
            {"milestones": [original | {"requires": [None]}]},
            {"milestones": [original] * 10001},
        ]:
            with self.subTest(data=str(data)[:100]):
                (self.root / repo_context.DAG_PATH).write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    repo_context.render_tracks(self.root)
        (self.root / repo_context.DAG_PATH).write_bytes(b"x" * (repo_context.MAX_ENGINE_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "byte limit"):
            repo_context.render_tracks(self.root)

    def test_rendered_state_is_derived_and_staleness_fails(self):
        rendered = repo_context.render_tracks(self.root)
        self.assertIn("## `T00.context`\n\nRecorded status: complete.", rendered)
        tracks = self.root / "conductor/tracks.md"
        tracks.write_text(rendered, encoding="utf-8")
        self.install()
        repo_context.validate_repository(self.root)
        tracks.write_text(rendered.replace("complete", "pending"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "stale"):
            repo_context.validate_repository(self.root)
        for command in ("validate", "status"):
            with self.subTest(command=command), self.assertRaises(SystemExit):
                repo_context.main(["--root", str(self.root), command])

    def test_cli_does_not_invent_remote_freshness_or_write_state(self):
        self.install()
        before = (self.root / repo_context.DAG_PATH).read_bytes()
        for command in [
            "status",
            "validate",
            "ready",
            "conflicts",
            "reconcile",
            "render-tracks",
            "bootstrap",
        ]:
            with self.subTest(command=command), redirect_stdout(io.StringIO()) as output:
                repo_context.main(["--root", str(self.root), command])
            if command == "status":
                row = json.loads(output.getvalue())
                self.assertIn("unknown", row["remote_freshness"])
                self.assertFalse(row["writes_performed"])
        with redirect_stdout(io.StringIO()):
            repo_context.main(["--root", str(self.root), "package", "WP-1"])
        self.assertEqual((self.root / repo_context.DAG_PATH).read_bytes(), before)
        for argv in [["package"], ["validate", "WP-1"]]:
            with self.assertRaises(SystemExit):
                repo_context.main(argv)
        with patch.object(repo_context, "run_engine", side_effect=ValueError("missing")):
            with self.assertRaises(SystemExit):
                repo_context.main(["--root", str(self.root), "ready"])

    def test_load_manifest_supports_packages_dir_and_rejects_bad_entries(self):
        pkg = {"id": "WP-01", "status": "planned"}
        wp_dir = self.root / "conductor/work-packages"
        wp_dir.mkdir()
        (wp_dir / "WP-01.json").write_text(json.dumps(pkg), encoding="utf-8")
        (self.root / repo_context.MANIFEST_PATH).write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "repository": "edithatogo/rare-venomics",
                    "packages_dir": "conductor/work-packages",
                }
            ),
            encoding="utf-8",
        )
        loaded = repo_context.load_manifest(self.root)
        self.assertEqual(loaded["packages"], [pkg])

        (wp_dir / "WRONG.json").write_text(json.dumps(pkg), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Package filename mismatch"):
            repo_context.load_manifest(self.root)
        (wp_dir / "WRONG.json").unlink()

        (wp_dir / "README.md").write_text("# stray\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Invalid work-package file"):
            repo_context.load_manifest(self.root)
        (wp_dir / "README.md").unlink()

        (self.root / repo_context.MANIFEST_PATH).write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "repository": "edithatogo/rare-venomics",
                    "packages_dir": "conductor/missing",
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "Invalid work-package directory"):
            repo_context.load_manifest(self.root)
