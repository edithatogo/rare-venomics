"""Contract tests for the targeted, read-only archive gate."""

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import envenomation_archive as gate  # noqa: E402

SHA = "a" * 64
REVISION = "b" * 40
PATH = "bronze/toxinology/example/raw.dat"
FILE = {"release_id": "raw-1", "path_in_repo": PATH, "size_bytes": 3, "sha256": SHA}
CATALOGUE = {"records": [{"source_id": "A", "archive_objects": []}]}
RELEASE = {"objects": [{**FILE, "kind": "external_source"}], "consumers": []}
COVERAGE = [
    {"source_id": "A", "state": "complete", "evidence": "reviewed inventory", "files": [FILE]}
]


def receipt(**changes):
    return {
        "release_id": "raw-1",
        "status": "remote_verified",
        "hub_revision": REVISION,
        "remote_objects": [
            {"path_in_repo": PATH, "size_bytes": 3, "observed_hash": SHA, "status": "verified"}
        ],
        **changes,
    }


class ArchiveTests(unittest.TestCase):
    def test_full_inventory_can_reconcile_exact_archive_subset(self):
        selected = ["raw-1"]
        registered = {"raw-1", "other"}
        rows = [receipt(), receipt(release_id="other")]
        self.assertEqual(gate.select_archive_receipts(selected, registered, rows), [receipt()])
        self.assertEqual(gate.select_archive_receipts(selected, registered, rows[:1]), rows[:1])
        with self.assertRaisesRegex(ValueError, "archive selection is not registered"):
            gate.select_archive_receipts(["unknown"], registered, rows)
        for invalid in (
            [receipt(release_id="other")],
            [*rows, receipt(release_id="unknown")],
            [receipt(), receipt()],
        ):
            with self.assertRaises(ValueError):
                gate.select_archive_receipts(selected, registered, invalid)

    def test_missing_review_cannot_complete(self):
        plan = gate.plan_archive(CATALOGUE, [], {"raw-1": RELEASE})
        result = gate.reconcile(plan, [], REVISION)
        self.assertFalse(result["complete"])
        self.assertEqual(result["sources"][0]["status"], "inventory_pending")

    def test_verified_exact_file_can_complete(self):
        plan = gate.plan_archive(CATALOGUE, COVERAGE, {"raw-1": RELEASE})
        self.assertEqual(plan["release_ids"], ["raw-1"])
        self.assertTrue(gate.reconcile(plan, [receipt()], REVISION)["complete"])
        for field, value in (("observed_hash", "0" * 64), ("size_bytes", 4), ("status", "failed")):
            row = receipt()
            row["remote_objects"][0][field] = value
            self.assertFalse(gate.reconcile(plan, [row], REVISION)["complete"])

    def test_wrong_manifest_hash_rejected(self):
        bad = {**FILE, "kind": "external_source", "sha256": "0" * 64}
        with self.assertRaises(ValueError):
            gate.plan_archive(CATALOGUE, COVERAGE, {"raw-1": {**RELEASE, "objects": [bad]}})

    def test_oversize_batch_and_consumers_rejected(self):
        with self.assertRaises(ValueError):
            gate.plan_archive(CATALOGUE, COVERAGE, {"raw-1": {**RELEASE, "consumers": ["science"]}})
        bad = {**FILE, "kind": "external_source", "size_bytes": 4_000_000_001}
        with self.assertRaises(ValueError):
            gate.plan_archive(CATALOGUE, COVERAGE, {"raw-1": {**RELEASE, "objects": [bad]}})
        with self.assertRaises(ValueError):
            gate.plan_archive(CATALOGUE, COVERAGE, {"raw-1": {**RELEASE, "mode": "reuse"}})

    def test_known_supplement_cannot_be_omitted_or_changed(self):
        catalogue = {"records": [{"source_id": "A", "archive_objects": [FILE]}]}
        with self.assertRaises(ValueError):
            gate.plan_archive(catalogue, [{**COVERAGE[0], "files": []}], {"raw-1": RELEASE})
        with self.assertRaises(ValueError):
            gate.plan_archive(
                catalogue,
                [{**COVERAGE[0], "state": "pending", "files": [{**FILE, "size_bytes": 4}]}],
                {"raw-1": RELEASE},
            )
        plan = gate.plan_archive(catalogue, [], {"raw-1": RELEASE})
        self.assertEqual(
            gate.reconcile(plan, [receipt()], REVISION)["sources"][0]["status"],
            "partially_archived",
        )
        self.assertTrue(
            gate.reconcile(
                gate.plan_archive(catalogue, COVERAGE, {"raw-1": RELEASE}),
                [receipt()],
                REVISION,
            )["complete"]
        )

    def test_duplicate_and_unknown_reviews_rejected(self):
        for rows in (COVERAGE + COVERAGE, [{**COVERAGE[0], "source_id": "B"}]):
            with self.assertRaises(ValueError):
                gate.plan_archive(CATALOGUE, rows, {"raw-1": RELEASE})
        with self.assertRaises(ValueError):
            gate.plan_archive({"records": []}, [], {})

    def test_unaccounted_release_file_rejected(self):
        extra = {**FILE, "kind": "external_source", "path_in_repo": "bronze/extra.dat"}
        with self.assertRaises(ValueError):
            gate.plan_archive(
                CATALOGUE, COVERAGE, {"raw-1": {**RELEASE, "objects": [*RELEASE["objects"], extra]}}
            )
        with self.assertRaises(ValueError):
            gate.plan_archive(CATALOGUE, COVERAGE, {})

    def test_wrong_revision_and_missing_receipt_never_complete(self):
        plan = gate.plan_archive(CATALOGUE, COVERAGE, {"raw-1": RELEASE})
        self.assertFalse(gate.reconcile(plan, [], REVISION)["complete"])
        self.assertFalse(
            gate.reconcile(plan, [receipt(hub_revision="0" * 40)], REVISION)["complete"]
        )
        with self.assertRaises(ValueError):
            gate.reconcile(plan, [receipt()], "main")
        with self.assertRaises(ValueError):
            gate.reconcile(plan, [receipt(release_id="other")], REVISION)
        with self.assertRaises(ValueError):
            gate.reconcile(plan, [receipt(), receipt()], REVISION)

    def test_holds_never_count_as_complete(self):
        for state in ("rights_hold", "source_unavailable"):
            plan = gate.plan_archive(CATALOGUE, [{**COVERAGE[0], "state": state, "files": []}], {})
            self.assertEqual(gate.reconcile(plan, [], REVISION)["sources"][0]["status"], state)
        for bad in ({"state": "unknown"}, {"evidence": ""}, {"evidence": None}):
            with self.assertRaises(ValueError):
                gate.plan_archive(CATALOGUE, [{**COVERAGE[0], **bad}], {"raw-1": RELEASE})

    def test_duplicate_hub_destination_in_different_releases_rejected(self):
        catalogue = {"records": [*CATALOGUE["records"], {"source_id": "B", "archive_objects": []}]}
        other = {**FILE, "release_id": "raw-2"}
        rows = [*COVERAGE, {**COVERAGE[0], "source_id": "B", "files": [other]}]
        with self.assertRaises(ValueError):
            gate.plan_archive(catalogue, rows, {"raw-1": RELEASE, "raw-2": RELEASE})

    def test_legacy_reference_and_bad_file_identity(self):
        obj = {**FILE, "hash_evidence": "research/releases/raw-1/manifest.json"}
        del obj["release_id"]
        self.assertEqual(gate.file_reference(obj), FILE)
        for bad in (
            {"release_id": None},
            {"release_id": 1},
            {"release_id": ""},
            {"path_in_repo": 4},
            {"path_in_repo": "metadata.json"},
            {"sha256": None},
            {"sha256": "invalid"},
            {"size_bytes": True},
            {"size_bytes": 0},
        ):
            with self.assertRaises(ValueError):
                gate.file_reference({**FILE, **bad})

    def test_cli_binding_and_incomplete_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalogue = root / gate.CATALOGUE_PATH
            coverage = root / gate.COVERAGE_PATH
            for path in (catalogue, coverage):
                path.parent.mkdir(parents=True, exist_ok=True)
            catalogue.write_text(
                json.dumps(
                    {"records": [{"source_id": str(i), "archive_objects": []} for i in range(18)]}
                ),
                encoding="utf-8",
            )
            digest = hashlib.sha256(catalogue.read_bytes()).hexdigest()
            coverage.write_text(
                json.dumps({"schema_version": 1, "catalogue_sha256": digest, "records": []}),
                encoding="utf-8",
            )
            plan = SimpleNamespace(releases=[], sha256=SHA)
            pipeline = SimpleNamespace(
                read_plan=lambda *_: plan,
                assert_checkout=lambda *_: None,
                load_json=json.loads,
                digest=lambda data: hashlib.sha256(data).hexdigest(),
            )
            args = ["--root", tmp, "--source-revision", REVISION]
            inventory = root / "inventory.json"
            row = {
                "record_type": "pipeline_inventory",
                "plan_sha256": SHA,
                "source_revision": REVISION,
                "status": "complete",
                "releases": [],
                "hub_revision": REVISION,
            }
            inventory.write_text(json.dumps(row), encoding="utf-8")
            with (
                patch.dict(sys.modules, {"pipeline": pipeline}),
                patch.object(
                    gate, "__file__", str(root / "tools/hf-release/envenomation_archive.py")
                ),
                patch.object(gate.subprocess, "run"),
                patch.object(gate.subprocess, "check_output", return_value=b"") as status,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(gate.main(args), 0)
                self.assertEqual(gate.main([*args, "--inventory", str(inventory)]), 1)
                manifest = json.dumps(RELEASE).encode()
                plan.releases = [
                    SimpleNamespace(
                        id="raw-1", manifest=RELEASE, consumers=[], mode="publish", content=manifest
                    )
                ]
                coverage.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "catalogue_sha256": digest,
                            "records": [{**COVERAGE[0], "source_id": "0"}],
                        }
                    ),
                    encoding="utf-8",
                )
                row["releases"] = [receipt(manifest_sha256=hashlib.sha256(manifest).hexdigest())]
                inventory.write_text(json.dumps(row), encoding="utf-8")
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    self.assertEqual(gate.main([*args, "--inventory", str(inventory)]), 1)
                result = json.loads(output.getvalue())
                self.assertEqual(result["sources"][0]["status"], "fully_archived")
                self.assertFalse(result["complete"])
                for bad_hash in ("0" * 64, None):
                    row["releases"] = [receipt(manifest_sha256=bad_hash)]
                    inventory.write_text(json.dumps(row), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "archive receipt manifest differs"):
                        gate.main([*args, "--inventory", str(inventory)])
                inventory.write_text(
                    json.dumps({**row, "source_revision": "wrong"}), encoding="utf-8"
                )
                with self.assertRaises(ValueError):
                    gate.main([*args, "--inventory", str(inventory)])
                status.return_value = b"dirty"
                with self.assertRaises(ValueError):
                    gate.main(args)
                status.return_value = b""
                coverage.write_text(
                    json.dumps({"schema_version": 1, "catalogue_sha256": "wrong"}),
                    encoding="utf-8",
                )
                with self.assertRaises(ValueError):
                    gate.main(args)
                catalogue.write_text('{"records": []}', encoding="utf-8")
                with self.assertRaises(ValueError):
                    gate.main(args)


if __name__ == "__main__":
    unittest.main()
