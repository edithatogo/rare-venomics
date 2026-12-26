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


def copy_coverage_inputs(root: Path) -> None:
    """Copy only committed public metadata needed by the actual coverage validator."""
    paths = (
        dbi.archive.CATALOGUE_PATH,
        dbi.archive.COVERAGE_PATH,
        "research/qualification/envenomation-archive-2026-12-18/coverage.json",
        "research/qualification/envenomation-archive-2026-12-18/"
        "source-inventory-review-2026-12-19.json",
        "research/qualification/envenomation-archive-2026-12-18/"
        "source-inventory-review-2026-12-25.json",
        "research/qualification/envenomation-archive-2026-12-18/source-inventory-review-2026-12-26.json",
    )
    for relative in paths:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / relative, target)


class TestDatasetBackupInventory(unittest.TestCase):
    def test_real_repository_audit_and_plan(self) -> None:
        summary = dbi.audit_backup_inventory(ROOT)
        self.assertEqual(summary["hub_repository"], "edithatogo/rare-omics-atlas")
        self.assertGreaterEqual(summary["total_registered_releases"], 47)
        self.assertGreaterEqual(summary["unpiped_release_count"], 44)
        self.assertEqual(summary["core_dataset_count"], 29)
        self.assertEqual(summary["pending_envenomation_sources"], 17)
        self.assertEqual(summary["envenomation_source_count"], 18)
        self.assertEqual(summary["unresolved_envenomation_sources"], 18)
        self.assertEqual(
            summary["envenomation_state_counts"],
            {"pending": 17, "rights_hold": 1, "source_unavailable": 0, "complete": 0},
        )
        self.assertEqual(summary["envenomation_coverage_path"], dbi.archive.COVERAGE_PATH)
        self.assertEqual(
            summary["envenomation_catalogue_sha256"],
            "47cd33b39d48b46286a43e4b81e60943ec5d8e541a1e4a6cb8c8bdd6c825772a",
        )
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
        for field in dbi.ENVENOMATION_FIELDS:
            self.assertEqual(plan[field], summary[field])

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
            copy_coverage_inputs(fake)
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
            coverage_path = fake / dbi.archive.COVERAGE_PATH
            good_coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
            bad_coverage = dict(good_coverage)
            bad_coverage["records"] = "bad"
            coverage_path.write_text(json.dumps(bad_coverage), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "coverage structure"):
                dbi.audit_backup_inventory(fake)
            coverage_path.write_text(json.dumps(good_coverage), encoding="utf-8")
            (fake / "conductor/work-packages/WP-TWO.json").write_text(
                json.dumps({"status": "active"}), encoding="utf-8"
            )
            res2 = dbi.audit_backup_inventory(fake)
            self.assertEqual(res2["pending_envenomation_sources"], 17)
            self.assertEqual(res2["received_work_packages_archivable"], 1)
            self.assertEqual(res2["work_packages_received"], 1)
            self.assertEqual(res2["work_packages_unfinished"], 1)
            self.assertEqual(res2["work_packages_total"], 2)
            self.assertNotIn("work_packages_cap", res2)

            shutil.rmtree(fake / "conductor/work-packages")
            with self.assertRaisesRegex(ValueError, "work-packages directory missing"):
                dbi.audit_backup_inventory(fake)

    def test_coverage_rejects_stale_identity_and_false_completeness(self) -> None:
        cases = (
            "legacy",
            "catalogue_bytes",
            "catalogue_hash",
            "missing",
            "duplicate",
            "unknown_id",
            "unknown_state",
            "nonstring_state",
            "false_complete",
            "false_denominator",
            "unsupported_unavailability",
            "evidence_bytes",
            "linked_coverage",
        )
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                copy_coverage_inputs(root)
                relative = dbi.archive.COVERAGE_PATH
                path = root / relative
                coverage = json.loads(path.read_text(encoding="utf-8"))
                if case == "legacy":
                    relative = (
                        "research/qualification/envenomation-archive-2026-12-18/coverage.json"
                    )
                elif case == "catalogue_bytes":
                    catalogue = root / dbi.archive.CATALOGUE_PATH
                    catalogue.write_bytes(catalogue.read_bytes() + b"\n")
                elif case == "catalogue_hash":
                    coverage["catalogue_sha256"] = "0" * 64
                elif case == "missing":
                    coverage["records"].pop()
                elif case == "duplicate":
                    coverage["records"].append(dict(coverage["records"][0]))
                elif case == "unknown_id":
                    coverage["records"][0]["source_id"] = "UNREGISTERED-SOURCE"
                elif case == "unknown_state":
                    coverage["records"][0]["state"] = "published"
                elif case == "nonstring_state":
                    coverage["records"][0]["state"] = True
                elif case == "false_complete":
                    coverage["records"][0]["state"] = "complete"
                elif case == "false_denominator":
                    coverage["records"][0]["inventory"]["complete"] = True
                    coverage["records"][0]["inventory"]["expected_files"] = 1
                elif case == "unsupported_unavailability":
                    unresolved = next(
                        row
                        for row in coverage["records"]
                        if not row["files"] and row["state"] == "pending"
                    )
                    unresolved["state"] = "source_unavailable"
                elif case == "evidence_bytes":
                    evidence = root / coverage["evidence_files"][0]["path"]
                    evidence.write_bytes(evidence.read_bytes() + b"\n")
                elif case == "linked_coverage":
                    original = path.with_suffix(".original")
                    path.rename(original)
                    path.symlink_to(original)
                if case != "linked_coverage":
                    path.write_text(json.dumps(coverage), encoding="utf-8")
                with self.assertRaises(ValueError):
                    dbi._envenomation_coverage(root, relative)

    def test_held_and_unavailable_sources_stay_unresolved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_coverage_inputs(root)
            path = root / dbi.archive.COVERAGE_PATH
            coverage = json.loads(path.read_text(encoding="utf-8"))
            # Give one unselected source an explicit synthetic provider disposition.
            selected = next(
                row for row in coverage["records"] if not row["files"] and row["state"] == "pending"
            )
            selected["state"] = "source_unavailable"
            evidence = root / selected["evidence"]
            review = json.loads(evidence.read_bytes())
            for record in review["source_coverage"]:
                if record["source_id"] == selected["source_id"]:
                    record["state"] = selected["state"]
            evidence.write_text(json.dumps(review), encoding="utf-8")
            digest = dbi._sha256_file(evidence)
            for ref in coverage["evidence_files"]:
                if ref["path"] == selected["evidence"]:
                    ref["sha256"] = digest
            for record in coverage["records"]:
                if record["evidence"] == selected["evidence"]:
                    record["evidence_sha256"] = digest
            path.write_text(json.dumps(coverage), encoding="utf-8")
            summary = dbi._envenomation_coverage(root, dbi.archive.COVERAGE_PATH)
            self.assertEqual(summary["pending_envenomation_sources"], 16)
            self.assertEqual(summary["envenomation_source_count"], 18)
            self.assertEqual(summary["unresolved_envenomation_sources"], 18)
            self.assertEqual(
                summary["envenomation_state_counts"],
                {"pending": 16, "rights_hold": 1, "source_unavailable": 1, "complete": 0},
            )


if __name__ == "__main__":
    unittest.main()
