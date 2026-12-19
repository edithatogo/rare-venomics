#!/usr/bin/env python3
"""Tests for dataset_backup_inventory."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import dataset_backup_inventory as dbi  # noqa: E402


class TestDatasetBackupInventory(unittest.TestCase):
    def test_real_repository_audit_and_plan(self) -> None:
        summary = dbi.audit_backup_inventory(ROOT)
        self.assertEqual(summary["hub_repository"], "edithatogo/rare-omics-atlas")
        self.assertGreaterEqual(summary["total_registered_releases"], 47)
        self.assertGreaterEqual(summary["unpiped_release_count"], 44)
        self.assertEqual(summary["core_dataset_count"], 29)
        self.assertEqual(summary["pending_envenomation_sources"], 18)
        self.assertIn("cpic_corpus", summary["external_snapshots"])
        self.assertGreater(summary["work_packages_total"], 0)
        self.assertEqual(
            summary["work_packages_total"],
            summary["work_packages_received"] + summary["work_packages_unfinished"],
        )
        self.assertGreater(summary["work_packages_registry_bytes"], 0)
        self.assertTrue(summary["zero_local_retention"])

        plan = dbi.plan_backup_batch(ROOT)
        self.assertEqual(plan["target_mode"], "hosted-pipeline")
        self.assertEqual(
            len(plan["publish_releases"]) + len(plan["reuse_releases"]),
            summary["total_registered_releases"],
        )

    def test_cli_outputs_and_error_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "nested" / "plan.json"
            self.assertEqual(dbi.main(["audit", "--root", str(ROOT)]), 0)
            self.assertEqual(
                dbi.main(["plan-backup", "--root", str(ROOT), "--out", str(out_file)]), 0
            )
            written = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(written["target_workflow"], ".github/workflows/publish-hf.yml")
            self.assertEqual(dbi.main(["audit", "--root", str(Path(tmp) / "missing")]), 1)

    def test_validation_rejects_malformed_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp)
            (fake / "research/registries").mkdir(parents=True)
            (fake / "research/experiments").mkdir(parents=True)
            (fake / "research/qualification/envenomation-archive-2026-12-18").mkdir(parents=True)
            (fake / "conductor/work-packages").mkdir(parents=True)
            shutil.copy(
                ROOT / "research/registries/dataset-backup-inventory.json",
                fake / "research/registries/dataset-backup-inventory.json",
            )
            shutil.copy(
                ROOT / "research/registries/t06-cpic-corpus-pins-2026-12-06.json",
                fake / "research/registries/t06-cpic-corpus-pins-2026-12-06.json",
            )
            (fake / "research/experiments/pipeline.json").write_text(
                json.dumps(
                    {
                        "dataset_repo_id": "edithatogo/rare-omics-atlas",
                        "input_releases": [
                            {"id": "rel-1", "mode": "publish", "consumer_stages": []},
                            {"id": "rel-2", "mode": "reuse", "consumer_stages": ["E0"]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (fake / "research/experiments/source-dispositions.json").write_text(
                json.dumps({"datasets": [{}], "additional_sources": []}), encoding="utf-8"
            )
            (
                fake / "research/qualification/envenomation-archive-2026-12-18/coverage.json"
            ).write_text(json.dumps({"records": [{"state": "complete"}]}), encoding="utf-8")
            (fake / "conductor/work-packages/WP-ONE.json").write_text(
                json.dumps({"status": "received"}), encoding="utf-8"
            )
            res = dbi.audit_backup_inventory(fake)
            self.assertEqual(res["pending_envenomation_sources"], 17)
            self.assertEqual(res["received_work_packages_archivable"], 1)

            # Mismatched dataset_repo_id
            (fake / "research/experiments/pipeline.json").write_text(
                json.dumps(
                    {
                        "dataset_repo_id": "other/repo",
                        "input_releases": [{"id": "rel-1", "mode": "publish"}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "dataset_repo_id"):
                dbi.audit_backup_inventory(fake)

            # Duplicate release id
            (fake / "research/experiments/pipeline.json").write_text(
                json.dumps(
                    {
                        "dataset_repo_id": "edithatogo/rare-omics-atlas",
                        "input_releases": [
                            {"id": "rel-1", "mode": "publish", "consumer_stages": []},
                            {"id": "rel-1", "mode": "reuse", "consumer_stages": []},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate"):
                dbi.audit_backup_inventory(fake)

            # Unsupported release mode
            (fake / "research/experiments/pipeline.json").write_text(
                json.dumps(
                    {
                        "dataset_repo_id": "edithatogo/rare-omics-atlas",
                        "input_releases": [{"id": "rel-1", "mode": "bad"}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Unsupported release mode"):
                dbi.audit_backup_inventory(fake)

            # Non-object JSON root
            (fake / "research/experiments/pipeline.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "object"):
                dbi.audit_backup_inventory(fake)

            # Missing snapshot pin
            (fake / "research/registries/t06-cpic-corpus-pins-2026-12-06.json").unlink()
            (fake / "research/experiments/pipeline.json").write_text(
                json.dumps(
                    {
                        "dataset_repo_id": "edithatogo/rare-omics-atlas",
                        "input_releases": [{"id": "rel-1", "mode": "publish"}],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Missing external snapshot pin"):
                dbi.audit_backup_inventory(fake)

            # Restore pin and cover remaining error branches
            shutil.copy(
                ROOT / "research/registries/t06-cpic-corpus-pins-2026-12-06.json",
                fake / "research/registries/t06-cpic-corpus-pins-2026-12-06.json",
            )
            inv_path = fake / "research/registries/dataset-backup-inventory.json"
            good_inv = json.loads(inv_path.read_text(encoding="utf-8"))

            for mutator, pattern in [
                (lambda d: d.update({"schema_version": 2}), "schema"),
                (lambda d: d.update({"pipeline_manifest": 123}), "paths must be strings"),
                (lambda d: d.update({"external_snapshots": {}}), "non-empty mapping"),
                (
                    lambda d: d.update({"external_snapshots": {"x": "bad"}}),
                    "Invalid external snapshot",
                ),
            ]:
                bad = dict(good_inv)
                mutator(bad)
                inv_path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, pattern):
                    dbi.audit_backup_inventory(fake)
            inv_path.write_text(json.dumps(good_inv), encoding="utf-8")

            # Empty input_releases, bad dispositions, bad coverage, missing WP dir
            (fake / "research/experiments/pipeline.json").write_text(
                json.dumps(
                    {
                        "dataset_repo_id": "edithatogo/rare-omics-atlas",
                        "input_releases": [],
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "non-empty list"):
                dbi.audit_backup_inventory(fake)
            (fake / "research/experiments/pipeline.json").write_text(
                json.dumps(
                    {
                        "dataset_repo_id": "edithatogo/rare-omics-atlas",
                        "input_releases": [{"id": "rel-1", "mode": "publish"}],
                    }
                ),
                encoding="utf-8",
            )
            (fake / "research/experiments/source-dispositions.json").write_text(
                json.dumps({"datasets": "bad"}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "missing datasets"):
                dbi.audit_backup_inventory(fake)
            (fake / "research/experiments/source-dispositions.json").write_text(
                json.dumps({"datasets": [], "additional_sources": []}), encoding="utf-8"
            )
            (
                fake / "research/qualification/envenomation-archive-2026-12-18/coverage.json"
            ).write_text(json.dumps({"records": "bad"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "records must be a list"):
                dbi.audit_backup_inventory(fake)
            (
                fake / "research/qualification/envenomation-archive-2026-12-18/coverage.json"
            ).write_text(json.dumps({"records": []}), encoding="utf-8")
            (fake / "conductor/work-packages/WP-TWO.json").write_text(
                json.dumps({"status": "active"}), encoding="utf-8"
            )
            res2 = dbi.audit_backup_inventory(fake)
            self.assertEqual(res2["pending_envenomation_sources"], 18)
            self.assertEqual(res2["received_work_packages_archivable"], 1)
            self.assertEqual(res2["work_packages_received"], 1)
            self.assertEqual(res2["work_packages_unfinished"], 1)
            self.assertEqual(res2["work_packages_total"], 2)
            self.assertNotIn("work_packages_cap", res2)

            shutil.rmtree(fake / "conductor/work-packages")
            with self.assertRaisesRegex(ValueError, "work-packages directory missing"):
                dbi.audit_backup_inventory(fake)


if __name__ == "__main__":
    unittest.main()
