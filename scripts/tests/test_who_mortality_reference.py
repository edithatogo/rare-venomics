"""Check a fabricated public listing without contacting a service."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import runpy
import signal
import sys
import tempfile
import unittest
import zipfile
import zlib
from http.client import IncompleteRead
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import who_mortality_reference as who

SENTINEL = "never include this source text"


class PublicReference(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.files = {}
        self.entries = []
        rows = []
        for index, name in enumerate([*who.SUPPORT, *(f"other-{i}.zip" for i in range(11))]):
            member = f"document-{index}"
            size = 0
            if index == 0:
                size = 1_083_315 - sum(len(self.padded(f"document-{k}", 0)) for k in (1, 2, 3))
            data = self.padded(member, size)
            self.entry(name, data, lfs=index % 2 == 1)
            rows.append(
                dict(
                    file=name,
                    members=[member],
                    bytes=len(data),
                    sha256=who.acquisition.digest(data),
                )
            )
        self.manifest = json.dumps({"artifacts": rows}).encode().ljust(5683)
        self.entry("manifest.json", self.manifest)
        self.entry("README.md", SENTINEL.encode())
        self.pin = patch.object(who, "MANIFEST", who.acquisition.digest(self.manifest))
        self.pin.start()
        self.addCleanup(self.pin.stop)
        self.api = Mock()
        self.info = SimpleNamespace(
            id=who.REPO, sha=who.REVISION, private=False, gated=False, disabled=False
        )
        self.api.dataset_info.return_value = self.info
        self.api.list_repo_tree.return_value = self.entries
        self.download = self.enterContext(
            patch.object(who.publisher, "public_download", side_effect=self.transfer)
        )

    @staticmethod
    def padded(member, size):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            z.writestr(member, SENTINEL)
        if size:
            total = size - len(data.getvalue())
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as z:
                z.writestr(member, SENTINEL + "x" * total)
        return data.getvalue()

    def entry(self, name, data, lfs=False):
        oid = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
        path = who.DIRECTORY + "/" + name
        remote = (
            dict(size=len(data), oid=who.acquisition.digest(data), pointerSize=130) if lfs else None
        )
        self.entries.append(who.RepoFile(path=path, oid=oid, size=len(data), lfs=remote))
        if name in who.SUPPORT or not name.endswith(".zip"):
            file = self.root / name
            file.write_bytes(data)
            self.files[path] = file

    def transfer(self, repo, path, revision):
        self.assertEqual((repo, revision), (who.REPO, who.REVISION))
        self.assertIn(path, self.files)
        return self.files[path]

    def review(self, stage="complete"):
        result = who.observe(self.api)
        self.assertEqual(result["stage"], stage)
        self.assertEqual(result["status"], "reference_checked" if stage == "complete" else "held")
        self.assertNotIn(SENTINEL, json.dumps(result))
        for flag in (
            "all_archives_downloaded",
            "rights_cleared_for_publication",
            "scientific_admission",
            "derived_use_approved",
            "raw_payload_retained",
            "fixed_18_denominator_changed",
            "publication",
        ):
            self.assertIs(result[flag], False)
        return result

    def test_provider_errors_do_not_copy_source_text(self):
        request = who.httpx2.Request("GET", "https://fixtures.invalid")
        denied = who.HfHubHTTPError(SENTINEL, response=who.httpx2.Response(403, request=request))
        wrapped = FileNotFoundError(SENTINEL)
        wrapped.__cause__ = denied
        for error, code in (
            (denied, 403),
            (wrapped, 403),
            (who.httpx2.ReadTimeout(SENTINEL), None),
            (
                who.httpx2.HTTPStatusError(
                    SENTINEL, request=request, response=who.httpx2.Response(503)
                ),
                503,
            ),
            (
                who.httpx2.HTTPStatusError(
                    SENTINEL, request=request, response=who.httpx2.Response(302)
                ),
                None,
            ),
        ):
            with self.subTest(code=code), patch.object(self.api, "dataset_info", side_effect=error):
                result = self.review("public_listing")
                self.assertEqual(result["http_status"], code)
                self.assertEqual(result["matched_manifest_rows"], 0)
                self.assertEqual(result["reason"], "provider_or_file_error")
                self.download.assert_not_called()

    def test_failure_keeps_only_previously_verified_documentation(self):
        def fail_second(repo, path, revision):
            if path.endswith("/" + who.SUPPORT[1]):
                raise who.httpx2.ConnectError(SENTINEL)
            return self.transfer(repo, path, revision)

        self.download.side_effect = fail_second
        failed = self.review(who.SUPPORT[1])
        self.assertIsNone(failed["http_status"])
        self.assertEqual(failed["reason"], "provider_or_file_error")
        self.assertEqual(failed["matched_manifest_rows"], 15)
        self.assertEqual([row["file"] for row in failed["files"]], [who.SUPPORT[0]])
        self.assertEqual(self.download.call_count, 4)
        self.download.side_effect = self.transfer
        with patch.object(who, "member_digest", side_effect=NotImplementedError(SENTINEL)):
            malformed = self.review(who.SUPPORT[0])
            self.assertEqual(malformed["reason"], "reference_validation_failed")
            self.assertEqual(malformed["files"], [])

    def test_documentation_only(self):
        record = self.review()
        self.assertIsNone(record["http_status"])
        self.assertIsNone(record["reason"])
        self.assertEqual(record["matched_manifest_rows"], 15)
        self.assertEqual(self.download.call_count, 6)
        self.assertEqual({c.args[1] for c in self.download.call_args_list}, set(self.files))
        self.assertEqual(len(record["files"]), 15)
        self.assertEqual(record["notice_sha256"], who.acquisition.digest(SENTINEL.encode()))
        self.api.dataset_info.assert_called_once_with(
            who.REPO,
            revision=who.REVISION,
            expand=["sha", "private", "gated", "disabled"],
            timeout=30,
            token=False,
        )
        self.api.list_repo_tree.assert_called_once_with(
            who.REPO,
            who.DIRECTORY,
            recursive=False,
            revision=who.REVISION,
            repo_type="dataset",
            token=False,
        )
        for index, item in enumerate(record["files"]):
            self.assertEqual(
                item["listed_lfs_sha256"], item["declared_sha256"] if index % 2 else None
            )
            selected = item["file"] in who.SUPPORT
            self.assertEqual("observed_sha256" in item, selected)
            self.assertEqual("member_sha256" in item, selected)
            if selected:
                self.assertEqual(item["observed_sha256"], item["declared_sha256"])
                path = self.files[who.DIRECTORY + "/" + item["file"]]
                with zipfile.ZipFile(path) as z:
                    self.assertEqual(
                        item["member_sha256"], who.acquisition.digest(z.read(z.namelist()[0]))
                    )

    def test_broken_transfers_and_compression_leave_receipts(self):
        with patch.object(
            self.api, "list_repo_tree", side_effect=IncompleteRead(SENTINEL.encode())
        ):
            self.assertEqual(self.review("public_listing")["reason"], "provider_or_file_error")
        with patch.object(who, "member_digest", side_effect=zlib.error(SENTINEL)):
            held = self.review(who.SUPPORT[0])
            self.assertEqual(held["reason"], "reference_validation_failed")
            self.assertEqual(held["files"], [])

    def test_interrupted_listing_preserves_timer_and_privacy(self):
        previous = signal.getsignal(signal.SIGALRM)

        def interrupt(*args, **kwargs):
            self.assertGreater(signal.getitimer(signal.ITIMER_REAL)[0], 0)
            handler = signal.getsignal(signal.SIGALRM)
            self.assertIs(handler, who._expired)
            handler(signal.SIGALRM, None)

        output = self.root / "timeout.json"
        with (
            patch.object(self.api, "list_repo_tree", side_effect=interrupt),
            patch.object(who.review, "identity", return_value={"source_revision": "0" * 40}),
            patch.object(who, "HfApi", return_value=self.api),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(who.main(["--output", str(output)]), 1)
        evidence = json.loads(output.read_bytes())
        self.assertEqual(evidence["reason"], "provider_timeout")
        self.assertEqual(evidence["status"], "held")
        self.assertEqual(evidence["files"], [])
        self.assertNotIn(SENTINEL, output.read_text())
        self.assertIs(signal.getsignal(signal.SIGALRM), previous)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.download.assert_not_called()

    def test_overdue_result_cannot_pass(self):
        with patch.object(who, "time") as clock:
            clock.monotonic.side_effect = [0, who.READ_SECONDS]
            self.assertEqual(self.review(who.SUPPORT[-1])["reason"], "provider_timeout")

    def test_existing_timer_is_left_alone(self):
        with (
            patch.object(signal, "getitimer", return_value=(18.0, 0.0)),
            patch.object(signal, "setitimer") as setter,
        ):
            self.assertEqual(self.review("public_listing")["reason"], "active_timer")
            setter.assert_not_called()
        self.api.dataset_info.assert_not_called()

    def test_public_revision(self):
        for field, value in [
            ("id", "elsewhere"),
            ("sha", "0" * 40),
            ("private", True),
            ("private", 0),
            ("gated", "manual"),
            ("gated", None),
            ("disabled", True),
            ("disabled", None),
            ("disabled", 0),
        ]:
            with self.subTest(field=field), patch.object(self.info, field, value):
                self.review("public_listing")
        self.api.list_repo_tree.assert_not_called()
        self.download.assert_not_called()

    def test_file_set(self):
        for invalid in (
            self.entries[:-1],
            [*self.entries, self.entries[-1]],
            [None, *self.entries[1:]],
            [self.entries[1], *self.entries[1:]],
        ):
            with patch.object(self.api, "list_repo_tree", return_value=invalid):
                self.review("public_listing")
        for i, field, value in [
            (0, "path", "other/name"),
            (0, "path", None),
            (0, "path", 3),
            (0, "path", who.DIRECTORY + "/.."),
            (0, "size", True),
            (1, "path", who.DIRECTORY + "/sub/object.zip"),
            (-1, "size", 65537),
            (-2, "size", 5684),
        ]:
            with self.subTest(i=i, field=field), patch.object(self.entries[i], field, value):
                self.review("public_listing")
        self.download.assert_not_called()
        for i, field, value in [
            (0, "size", 1),
            (9, "size", 31),
            (8, "path", who.DIRECTORY + "/unlisted.zip"),
        ]:
            with self.subTest(i=i, field=field), patch.object(self.entries[i], field, value):
                self.review("manifest")
        for key, value in (("sha256", "a" * 64), ("size", 1)):
            with patch.object(self.entries[9].lfs, key, value):
                self.review("manifest")
        self.assertEqual(
            {c.args[1] for c in self.download.call_args_list}, {who.DIRECTORY + "/manifest.json"}
        )

    def test_bytes_and_identity(self):
        with patch.object(who, "MANIFEST", "0" * 64):
            self.review("manifest")
        with patch.object(self.entries[-1], "blob_id", "f" * 40):
            self.review("notice")
        for i, name in enumerate(who.SUPPORT):
            path = self.files[who.DIRECTORY + "/" + name]
            raw = path.read_bytes()
            for damaged in (raw[:-1], raw[:-1] + bytes([raw[-1] ^ 1])):
                path.write_bytes(damaged)
                failed = self.review(name)
                self.assertEqual(len(failed["files"]), i)
                self.assertFalse(any(row["file"] == name for row in failed["files"]))
                path.write_bytes(raw)
        with patch.object(self.entries[0], "blob_id", "0" * 40):
            self.review(who.SUPPORT[0])
        self.download.side_effect = OSError(SENTINEL)
        self.review("manifest")

    def test_member_inventory(self):
        path = self.root / "fixture.zip"
        for names in ([], ["two", "members"], ["items/"], ["different"]):
            with zipfile.ZipFile(path, "w") as z:
                for name in names:
                    z.writestr(name, SENTINEL)
            with self.assertRaises(ValueError):
                who.member_digest(path, {"members": ["items/"]})
        path.write_bytes(b"not a ZIP")
        with self.assertRaises(zipfile.BadZipFile):
            who.member_digest(path, {"members": []})
        with patch.object(who, "member_digest", side_effect=zipfile.BadZipFile(SENTINEL)):
            self.review(who.SUPPORT[0])
        with (
            patch.object(self.entries[1].lfs, "size", 1),
            self.assertRaisesRegex(ValueError, "storage"),
        ):
            who.fetch(self.entries[1], self.entries[1].lfs.sha256)

    def test_census(self):
        with patch.object(
            who.acquisition,
            "record",
            return_value={"records": [{"id": "WHO-MORTALITY", "provider": "elsewhere"}]},
        ):
            with self.assertRaisesRegex(ValueError, "source census"):
                who.observe(self.api)
        self.api.dataset_info.assert_not_called()

    def test_only_protected_manual_reference_job_reads_the_snapshot(self):
        workflow = (who.acquisition.ROOT / ".github/workflows/v01-public-source.yml").read_text()
        self.assertIn("permissions:\n  contents: read\n\njobs:", workflow)
        self.assertIn("options: [pubmed, qisu, who-reference]\n        default: pubmed", workflow)
        before, after = workflow.split("\n  who-reference:\n")
        job, later = after.split("\n  public-source-replay:", 1)
        guard = job.split("    if: >-\n", 1)[1].split("\n    runs-on:", 1)[0]
        self.assertEqual(
            " ".join(guard.split()),
            "github.event_name == 'workflow_dispatch' && inputs.source == 'who-reference' && "
            "github.repository == 'edithatogo/rare-venomics' && github.repository_id == '1467227964' && "
            "github.ref == 'refs/heads/main' && github.ref_protected",
        )
        self.assertNotIn("scripts/who_mortality_reference.py", before + later)
        self.assertIn("persist-credentials: false", job)
        self.assertNotIn("secrets.", job)
        self.assertNotIn("id-token:", job)
        self.assertNotIn("permissions:", job)
        self.assertIn("HF_HUB_DISABLE_IMPLICIT_TOKEN: '1'", job)
        self.assertIn('test "$(git rev-parse HEAD)" = "$GITHUB_SHA"', job)
        self.assertEqual(job.count("uses: actions/upload-artifact@"), 1)
        self.assertIn("path: ${{ runner.temp }}/who-reference.json\n", job)

    def test_manual_receipt(self):
        out = self.root / "review.json"
        fixed = {"source_revision": "a" * 40, "run_id": "33", "attempt": "1"}
        with (
            patch.object(who.review, "identity", return_value=fixed),
            patch.object(who, "HfApi", return_value=self.api) as client,
            contextlib.redirect_stdout(io.StringIO()) as log,
        ):
            args = ["--output", str(out)]
            self.assertEqual(who.main(args), 0)
            client.assert_called_once_with(token=False)
            body = json.loads(out.read_bytes())
            self.assertEqual(body["source_revision"], fixed["source_revision"])
            self.assertEqual(body["status"], "reference_checked")
            with self.assertRaisesRegex(ValueError, "fresh"):
                who.main(args)
            self.info.private = True
            other = self.root / "hold.json"
            self.assertEqual(who.main(["--output", str(other)]), 1)
            self.assertEqual(json.loads(other.read_bytes())["status"], "held")
            self.assertNotIn(SENTINEL, log.getvalue())

    def test_no_local_download(self):
        with (
            patch.object(who.review, "identity", side_effect=ValueError("protected")),
            patch.object(
                sys,
                "argv",
                ["who_mortality_reference.py", "--output", str(self.root / "missing.json")],
            ),
            self.assertRaisesRegex(ValueError, "protected"),
        ):
            runpy.run_path(who.__file__, run_name="__main__")
        self.download.assert_not_called()
