"""Closed methylation source coverage and disclosure tests."""

from __future__ import annotations

import json
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import methylation_silver as ms  # noqa: E402


class TestMethylationSilver(unittest.TestCase):
    def test_observed_measurement_inventory(self) -> None:
        plan = ms.plan()
        sources = plan["objects"]
        self.assertEqual(len(sources), 50)
        self.assertEqual(len({r["path_in_repo"] for r in sources}), 50)
        self.assertEqual(plan["hub_revision"], "42f7d933dd0174238435f8d5727088e69a4681b9")
        self.assertEqual(sum(r["size_bytes"] for r in sources), 35_481_316_270)
        self.assertEqual(
            Counter(o["format"] for o in sources),
            {"array_matrix": 24, "array_raw": 20, "sequencing": 6},
        )
        arrays = [r for r in sources if r["format"] != "sequencing"]
        self.assertEqual(len({r["accession"] for r in arrays}), 23)
        self.assertEqual(sum(r["size_bytes"] for r in arrays), 31_513_029_240)
        self.assertEqual(sum(o["scope"] == "primary" for o in sources), 10)
        self.assertEqual(sum(o["scope"] == "additional" for o in sources), 12)
        self.assertNotIn("GSE301386", str(plan))
        self.assertNotIn("GSE152427_RAW.tar", str(plan))
        self.assertFalse(plan["scientific_admission"])
        self.assertNotIn("GSM", json.dumps(plan))
        self.assertEqual(len([s for s in sources if s["accession"] == "GSE218186"]), 2)
        for s in sources:
            self.assertFalse(s["publication_verified"])
            self.assertTrue(s["notice_sha256"])
            self.assertEqual(s["state"], "pending" if s["format"] == "array_matrix" else "held")
            self.assertTrue(s["source_url"].startswith("https://ftp.ncbi.nlm.nih.gov/"))

    def test_memberships_are_not_people_or_biological_links(self) -> None:
        records = ms.plan()["series"]
        self.assertEqual(len(records), 25)
        self.assertEqual(records["GSE299394"]["assay_memberships"], 17)
        self.assertEqual(records["GSE299394"]["platforms"], ["GPL21145"])
        self.assertEqual(records["GSE167230"]["platforms"], ["GPL13534", "GPL23976"])
        self.assertIsNone(records["GSE132181"]["assay_memberships"])
        self.assertNotIn("GSE154566", records)
        self.assertEqual(
            sum(
                r["assay_memberships"]
                for r in records.values()
                if r["scope"] in ("core", "primary")
            ),
            1039,
        )
        self.assertEqual(
            sum(r["assay_memberships"] for r in records.values() if r["scope"] == "primary"), 527
        )
        for record in records.values():
            self.assertIsNone(record["independent_participant_count"])

    def test_pinned_inputs_fail_closed(self) -> None:
        for file in (
            ms.REGISTRY,
            ms.BRONZE,
            "research/releases/2026-12-08-catalogue-refresh/tables/assays.jsonl",
            "research/releases/2026-12-08-geo-originals/NOTICE.md",
            "research/releases/2026-12-08-geo-originals/manifest.json",
        ):
            read = Path.read_bytes

            def altered(p, target=ROOT / file, read=read):
                return read(p) + (b" " if p == target else b"")

            with self.subTest(file=file), patch.object(Path, "read_bytes", altered):
                with self.assertRaisesRegex(ValueError, "identity"):
                    ms.plan()

    def test_unregistered_or_changed_manifest_rejected(self) -> None:
        pipeline = json.loads((ROOT / ms.PIPELINE).read_bytes())
        releases = pipeline["input_releases"]
        item = next(r for r in releases if r["id"] == "2026-12-08-geo-originals")
        for mutant in (
            [],
            [item, item],
            [item | {"mode": "reuse"}],
            [item | {"manifest": "untrusted.json"}],
            [item | {"manifest_sha256": "0" * 64}],
        ):
            with self.assertRaisesRegex(ValueError, "registration"):
                ms.manifest(ROOT, mutant, item["id"], item["manifest_sha256"])

    def test_incomplete_profile_and_wrong_repository_fail(self) -> None:
        registry = json.loads((ROOT / ms.REGISTRY).read_bytes())
        registry["tables"].popitem()
        original = ms.pinned

        def read_profile(path, expected):
            if path == ROOT / ms.REGISTRY:
                return json.dumps(registry).encode()
            return original(path, expected)

        with (
            patch.object(ms, "pinned", read_profile),
            self.assertRaisesRegex(ValueError, "coverage"),
        ):
            ms.plan()
        rows = json.loads((ROOT / ms.PIPELINE).read_bytes())["input_releases"]
        with patch.object(ms, "pinned", return_value=b'{"repo_id":"different"}'):
            with self.assertRaisesRegex(ValueError, "identity"):
                ms.manifest(ROOT, rows, *next(iter(registry["releases"].items())))

    def test_receipt_is_a_set_of_exact_members(self) -> None:
        rows = ms.plan()["objects"]
        for k in ("sha256", "size_bytes", "release_id", "path_in_repo"):
            with self.assertRaisesRegex(ValueError, "membership"):
                ms.check_members([rows[0] | {k: "changed"}, *rows[1:]], ms.plan()["selection"])
        with self.assertRaisesRegex(ValueError, "membership"):
            ms.check_members([rows[1], *rows[1:]], ms.plan()["selection"])

    def test_hosted_scope(self) -> None:
        workflow = (ROOT / ".github/workflows/reusable-silver-normalize.yml").read_text()
        self.assertIn("github.event.pull_request.head.repo.id == 1467227964", workflow)
        self.assertIn("methylation-silver-plan.json", workflow)
        self.assertNotIn("id-token:", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertNotIn("contents: write", workflow)
        self.assertNotIn("runner.temp }}/*", workflow)
