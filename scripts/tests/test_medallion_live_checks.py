#!/usr/bin/env python3
"""Tests for scripts/medallion_live_checks.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import layered_hybrid_graphrag as lhg  # noqa: E402
import medallion_live_checks as mlc  # noqa: E402


class TestMedallionLiveChecks(unittest.TestCase):
    def test_verify_hf_range_read_and_errors(self) -> None:
        snap = lhg.build_layered_graphrag(ROOT)

        def fake_ok(_req: urllib.request.Request, _timeout: float) -> mlc._RangeResponse:
            return mlc._RangeResponse(
                206,
                {"Content-Range": "bytes 0-63/4175499"},
                b"x" * 64,
            )

        res = mlc.verify_hf_range_read(snap, max_objects=2, byte_count=64, opener=fake_ok)
        self.assertEqual(res["objects_checked"], 2)
        self.assertTrue(res["zero_local_retention"])
        self.assertEqual(res["checks"][0]["status"], 206)
        self.assertEqual(res["checks"][0]["bytes_read"], 64)

        bad_snap: dict[str, Any] = json.loads(json.dumps(snap))
        bad_snap["graph_complete"] = False
        with self.assertRaisesRegex(ValueError, "Graph gate failed"):
            mlc.verify_hf_range_read(bad_snap, opener=fake_ok)

        with self.assertRaisesRegex(ValueError, "positive"):
            mlc.verify_hf_range_read(snap, max_objects=0, opener=fake_ok)

        def fake_404(_req: urllib.request.Request, _timeout: float) -> mlc._RangeResponse:
            return mlc._RangeResponse(404, {}, b"")

        with self.assertRaisesRegex(ValueError, "Unexpected HF range response"):
            mlc.verify_hf_range_read(snap, max_objects=1, opener=fake_404)

        def fake_err(_req: urllib.request.Request, _timeout: float) -> mlc._RangeResponse:
            raise urllib.error.URLError("offline")

        with self.assertRaisesRegex(ValueError, "HF range read failed"):
            mlc.verify_hf_range_read(snap, max_objects=1, opener=fake_err)

        with self.assertRaisesRegex(ValueError, "Invalid HF object reference"):
            mlc._hf_resolve_url("repo", "rev", "../secret")

        # Empty public file list triggers explicit error
        no_files: dict[str, Any] = json.loads(json.dumps(snap))
        for node in no_files["layers"]["layer_2_study_context"]["nodes"]:
            if node.get("kind") == "file":
                node["attrs"]["access"] = "restricted"
        no_files["snapshot_id"] = lhg._canonical_sha256(
            {
                "schema_version": no_files["schema_version"],
                "hub_repository": no_files["hub_repository"],
                "layers": no_files["layers"],
            }
        )
        opener = mock.Mock(side_effect=AssertionError("unexpected range read"))
        with self.assertRaisesRegex(ValueError, "study evidence"):
            mlc.verify_hf_range_read(no_files, opener=opener)

        # An unchanged source with no public files still reaches the selection check.
        catalogue = lhg._study_context(ROOT)
        for node in catalogue["nodes"]:
            if node["kind"] == "file":
                node["attrs"]["access"] = "restricted"
        with mock.patch.object(lhg, "_study_context", return_value=catalogue):
            restricted = lhg.build_layered_graphrag(ROOT)
            with self.assertRaisesRegex(ValueError, "No public immutable HF file nodes"):
                mlc.verify_hf_range_read(restricted, opener=opener)
        opener.assert_not_called()

    def test_range_requires_server_proof(self) -> None:
        snap = lhg.build_layered_graphrag(ROOT)

        def check(status: int, content_range: str, body: bytes) -> dict[str, Any]:
            def opener(req: urllib.request.Request, _timeout: float) -> mlc._RangeResponse:
                self.assertEqual(req.get_header("Range"), "bytes=0-63")
                headers = {"Content-Range": content_range} if content_range else {}
                return mlc._RangeResponse(status, headers, body)

            return mlc.verify_hf_range_read(snap, max_objects=1, byte_count=64, opener=opener)

        for status, header, body in (
            (200, "", b"x" * 100),
            (206, "", b"x" * 64),
            (206, "bytes 1-64/100", b"x" * 64),
            (206, "bytes 0-62/100", b"x" * 63),
            (206, "bytes 0-63/*", b"x" * 64),
            (206, "bytes 0-63/32", b"x" * 64),
            (206, "bytes 0-63/100", b"x" * 63),
            (206, "bytes 0-63/100", b"x" * 65),
        ):
            with self.subTest(status=status, header=header, length=len(body)):
                with self.assertRaisesRegex(ValueError, "Unexpected HF range response"):
                    check(status, header, body)

        short = check(206, "bytes 0-15/16", b"x" * 16)
        self.assertEqual(short["checks"][0]["bytes_read"], 16)
        exact = check(206, "bytes 0-63/64", b"x" * 64)
        self.assertEqual(exact["checks"][0]["bytes_read"], 64)

    def test_discovery_report_and_cli(self) -> None:
        report = mlc.build_discovery_intake_report(ROOT)
        self.assertEqual(report["hub_repository"], "edithatogo/rare-omics-atlas")
        self.assertEqual(report["pending_envenomation_sources"], 17)
        self.assertEqual(report["envenomation_source_count"], 18)
        self.assertEqual(report["unresolved_envenomation_sources"], 18)
        self.assertEqual(report["envenomation_state_counts"]["rights_hold"], 1)
        self.assertEqual(report["envenomation_state_counts"]["complete"], 0)
        self.assertEqual(report["envenomation_coverage_path"], mlc.dbi.archive.COVERAGE_PATH)
        self.assertTrue(report["pr_recommended"])
        self.assertTrue(report["zero_local_retention"])

        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "discovery-report.json"
            self.assertEqual(
                mlc.main(["discovery-report", "--root", str(ROOT), "--out", str(out_file)]),
                0,
            )
            self.assertTrue(out_file.is_file())
            self.assertEqual(
                mlc.main(["verify-hf-range", "--snapshot", str(Path(tmp) / "missing.json")]),
                1,
            )
            self.assertEqual(
                mlc.main(["discovery-report", "--root", str(ROOT)]),
                0,
            )
            snap_file = Path(tmp) / "snap.json"
            self.assertEqual(lhg.main(["build", "--root", str(ROOT), "--out", str(snap_file)]), 0)
            with mock.patch(
                "urllib.request.urlopen",
                return_value=mlc._RangeResponse(206, {"Content-Range": "bytes 0-63/99"}, b"a" * 64),
            ):
                self.assertEqual(
                    mlc.main(
                        ["verify-hf-range", "--snapshot", str(snap_file), "--max-objects", "1"]
                    ),
                    0,
                )
            with self.assertRaisesRegex(ValueError, "Missing or invalid JSON file"):
                mlc.build_discovery_intake_report(Path(tmp))

    def test_held_sources_recommend_review_without_reopening_legacy_coverage(self) -> None:
        audit = mlc.dbi.audit_backup_inventory(ROOT)
        plan = mlc.dbi.plan_backup_batch(ROOT)
        audit.update(
            pending_envenomation_sources=0,
            envenomation_state_counts={
                "pending": 0,
                "rights_hold": 17,
                "source_unavailable": 1,
                "complete": 0,
            },
            unresolved_envenomation_sources=18,
        )
        with (
            mock.patch.object(mlc.dbi, "audit_backup_inventory", return_value=audit),
            mock.patch.object(mlc.dbi, "plan_backup_batch", return_value=plan),
            mock.patch.object(
                Path, "read_text", side_effect=AssertionError("duplicate coverage read")
            ),
        ):
            report = mlc.build_discovery_intake_report(ROOT)
        self.assertTrue(report["pr_recommended"])
        self.assertEqual(report["pending_envenomation_sources"], 0)
        self.assertEqual(report["unresolved_envenomation_sources"], 18)
        for field in mlc.dbi.ENVENOMATION_FIELDS:
            self.assertEqual(report[field], audit[field])


if __name__ == "__main__":
    unittest.main()
