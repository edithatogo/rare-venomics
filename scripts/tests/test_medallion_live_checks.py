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
        no_files["layers"]["layer_2_study_context"]["nodes"] = [
            n
            for n in no_files["layers"]["layer_2_study_context"]["nodes"]
            if n.get("kind") != "file"
        ]
        no_files["snapshot_id"] = lhg._canonical_sha256(
            {
                "schema_version": no_files["schema_version"],
                "hub_repository": no_files["hub_repository"],
                "layers": no_files["layers"],
            }
        )
        with self.assertRaisesRegex(ValueError, "No public immutable HF file nodes"):
            mlc.verify_hf_range_read(no_files, opener=fake_ok)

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
        self.assertEqual(report["pending_envenomation_sources"], 18)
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
            from unittest import mock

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


if __name__ == "__main__":
    unittest.main()
