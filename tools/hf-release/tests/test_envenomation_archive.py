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


def coverage_fixture(root, catalogue_bytes, choices=None):
    catalogue = json.loads(catalogue_bytes)
    evidence_path = "research/qualification/invented-coverage-review.json"
    digest = hashlib.sha256(catalogue_bytes).hexdigest()
    evidence = {
        "source_catalogue": {"sha256": digest},
        "source_coverage": [],
        "published_supplement_inventories": [],
        "reviewed_pending_supplements": [],
    }
    rows = []
    for source in catalogue["records"]:
        chosen = (choices or {}).get(source["source_id"], {})
        complete = chosen.get("state") == "complete"
        files = chosen.get("files", [])
        row = {
            "source_id": source["source_id"],
            "state": chosen.get("state", "pending"),
            "evidence": evidence_path,
            "files": files,
            "inventory": {
                "complete": complete,
                "expected_files": len(files) if complete else None,
                "known_registered_files": len(
                    {item["path_in_repo"] for item in source["archive_objects"] + files}
                ),
                "rights_scope": {"fixture": "invented bytes only"},
                "unresolved": "Invented fixture evidence; no real dataset claim",
                "published_supplement_inventory": None,
                "pending_supplement_qualification": [],
            },
        }
        rows.append(row)
        evidence["source_coverage"].append(
            {
                "source_id": source["source_id"],
                "full_source_inventory_complete": complete,
                "selected_files": files,
                "source_file_count": len(files) if complete else None,
                "rights_scope": row["inventory"]["rights_scope"],
                "unresolved": row["inventory"]["unresolved"],
            }
        )
        if "state" in chosen:
            evidence["source_coverage"][-1]["state"] = row["state"]
    path = root / evidence_path
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(evidence, indent=2) + "\n").encode()
    path.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    for row in rows:
        row["evidence_sha256"] = sha
    value = {
        "schema_version": 2,
        "catalogue_sha256": digest,
        "inventory_scope": "whole_source_raw_processed_and_supplements",
        "scientific_admission": False,
        "evidence_files": [{"path": evidence_path, "sha256": sha}],
        "records": rows,
    }
    destination = root / gate.COVERAGE_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(value), encoding="utf-8")
    return value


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

    def test_pending_inventory_does_not_mask_missing_or_unverified_transfers(self):
        plan = gate.plan_archive(
            CATALOGUE, [{**COVERAGE[0], "state": "pending"}], {"raw-1": RELEASE}
        )
        for receipts in ([], [receipt(status="unavailable")], [receipt(remote_objects=[])]):
            result = gate.reconcile(plan, receipts, REVISION)
            self.assertEqual(result["sources"][0]["status"], "transfer_failed")
            self.assertEqual(result["sources"][0]["inventory_state"], "pending")
            self.assertFalse(result["complete"])
        with self.assertRaises(ValueError):
            gate.reconcile(plan, [receipt()], "0" * 40)
        for state in ("rights_hold", "source_unavailable"):
            with self.assertRaises(ValueError):
                gate.plan_archive(CATALOGUE, [{**COVERAGE[0], "state": state}], {"raw-1": RELEASE})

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
            coverage_fixture(root, catalogue.read_bytes())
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
                with self.assertRaises(ValueError):
                    gate.main([*args, "--hosted-releases"])
                self.assertEqual(gate.main([*args, "--inventory", str(inventory)]), 1)
                manifest = json.dumps(RELEASE).encode()
                plan.releases = [
                    SimpleNamespace(
                        id="raw-1", manifest=RELEASE, consumers=[], mode="publish", content=manifest
                    )
                ]
                coverage_fixture(
                    root, catalogue.read_bytes(), {"0": {"state": "complete", "files": [FILE]}}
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


class SourceBoundCoverageTests(unittest.TestCase):
    def test_ordered_deposits_preserve_each_frozen_source_disposition(self):
        import pipeline

        root = Path(__file__).resolve().parents[3]
        raw = (root / gate.CATALOGUE_PATH).read_bytes()
        coverage_bytes = (root / gate.COVERAGE_PATH).read_bytes()
        coverage = json.loads(coverage_bytes)
        rows, paths = gate.read_coverage(root, raw, coverage_bytes)
        self.assertEqual(len(rows), 18)
        self.assertEqual(sum(len(row["files"]) for row in rows), 268)
        prior_path = (root / gate.COVERAGE_PATH).with_name("coverage-2026-12-26.json")
        prior_bytes = prior_path.read_bytes()
        self.assertEqual(
            hashlib.sha256(prior_bytes).hexdigest(),
            "2f81424c8b9012c2cda63d603b1b0e279280989e81e30a3f3c267f6f93371dad",
        )
        prior = {row["source_id"]: row for row in json.loads(prior_bytes)["records"]}
        current = {row["source_id"]: row for row in rows}
        self.assertEqual(current.keys(), prior.keys())
        self.assertEqual(sum(len(row["files"]) for row in prior.values()), 31)
        pxd_path = prior_path.with_name("coverage-2026-12-27.json")
        pxd_bytes = pxd_path.read_bytes()
        pxd_coverage = json.loads(pxd_bytes)
        pxd_rows, pxd_paths = gate.read_coverage(root, raw, pxd_bytes)
        pxd_stage = {row["source_id"]: row for row in pxd_rows}
        self.assertEqual(sum(len(row["files"]) for row in pxd_rows), 44)
        pxd_others = [row for row in pxd_rows if row["source_id"] != "PXD016503"]
        self.assertEqual(len(pxd_others), 17)
        for row in pxd_others:
            self.assertEqual(row, prior[row["source_id"]])
        first_path = prior_path.with_name("coverage-pxd016503-mtbls9306-2026-12-27.json")
        first_bytes = first_path.read_bytes()
        first_coverage = json.loads(first_bytes)
        first_rows, first_paths = gate.read_coverage(root, raw, first_bytes)
        first_stage = {row["source_id"]: row for row in first_rows}
        self.assertEqual(sum(len(row["files"]) for row in first_rows), 79)
        remaining_path = prior_path.with_name(
            "coverage-pxd016503-mtbls9306-all-raw-2026-12-27.json"
        )
        remaining_bytes = remaining_path.read_bytes()
        remaining_coverage = json.loads(remaining_bytes)
        remaining_rows, remaining_paths = gate.read_coverage(root, raw, remaining_bytes)
        remaining_stage = {row["source_id"]: row for row in remaining_rows}
        self.assertEqual(sum(len(row["files"]) for row in remaining_rows), 104)
        for stage, predecessor in ((first_rows, pxd_stage), (remaining_rows, first_stage)):
            unchanged = [row for row in stage if row["source_id"] != "MTBLS9306"]
            self.assertEqual(len(unchanged), 17)
            for row in unchanged:
                self.assertEqual(row, predecessor[row["source_id"]])
        grouped_others = [row for row in rows if row["source_id"] != "MTBLS5430"]
        self.assertEqual(len(grouped_others), 17)
        for row in grouped_others:
            self.assertEqual(row, remaining_stage[row["source_id"]])
        frozen = [
            row
            for row in rows
            if row["source_id"] not in ("PXD016503", "MTBLS9306", "MTBLS5430")
        ]
        self.assertEqual(len(frozen), 15)
        for row in frozen:
            self.assertEqual(row, prior[row["source_id"]])
            self.assertNotEqual(row["state"], "complete")
            self.assertIsNone(row["inventory"]["expected_files"])
        mouse = current["MTBLS9306"]
        previous_mouse = pxd_stage["MTBLS9306"]
        first_mouse = first_stage["MTBLS9306"]
        self.assertEqual(len(previous_mouse["files"]), 10)
        self.assertEqual(len(first_mouse["files"]), 45)
        self.assertEqual(first_mouse["files"][:10], previous_mouse["files"])
        self.assertEqual(len(mouse["files"]), 70)
        self.assertEqual(mouse["files"][:45], first_mouse["files"])
        added = first_mouse["files"][10:]
        self.assertEqual(len({row["path_in_repo"] for row in added}), 35)
        self.assertEqual(len({row["sha256"] for row in added}), 32)
        self.assertEqual(sum(row["size_bytes"] for row in added), 3_171_514_960)
        remaining = mouse["files"][45:]
        self.assertEqual(len({row["path_in_repo"] for row in remaining}), 25)
        self.assertEqual(len({row["sha256"] for row in remaining}), 22)
        self.assertEqual(sum(row["size_bytes"] for row in remaining), 2_417_216_811)
        self.assertTrue(
            {row["sha256"] for row in added}.isdisjoint(row["sha256"] for row in remaining)
        )
        self.assertEqual(mouse["state"], "pending")
        self.assertIsNone(mouse["inventory"]["expected_files"])
        self.assertFalse(mouse["inventory"]["complete"])
        for key in ("published_supplement_inventory", "pending_supplement_qualification"):
            self.assertEqual(mouse["inventory"][key], previous_mouse["inventory"][key])
        self.assertEqual(sum(row["state"] == "rights_hold" for row in rows), 1)
        grouped = current["MTBLS5430"]
        previous_grouped = remaining_stage["MTBLS5430"]
        self.assertEqual(len(previous_grouped["files"]), 14)
        self.assertEqual(len(grouped["files"]), 178)
        self.assertEqual(grouped["files"][:14], previous_grouped["files"])
        grouped_additions = grouped["files"][14:]
        self.assertEqual(len({row["path_in_repo"] for row in grouped_additions}), 164)
        self.assertEqual(len({row["sha256"] for row in grouped_additions}), 164)
        self.assertEqual(sum(row["size_bytes"] for row in grouped_additions), 51_490_431_664)
        self.assertEqual(grouped["state"], "pending")
        self.assertIsNone(grouped["inventory"]["expected_files"])
        self.assertFalse(grouped["inventory"]["complete"])
        self.assertIn("contact TXT", grouped["inventory"]["unresolved"])
        for field in ("published_supplement_inventory", "pending_supplement_qualification"):
            self.assertEqual(grouped["inventory"][field], previous_grouped["inventory"][field])

        pxd = current["PXD016503"]
        complete = pxd["inventory"]["complete"]
        self.assertIs(type(complete), bool)
        self.assertEqual(len(pxd["files"]), 13)
        self.assertEqual(pxd["state"], "complete" if complete else "pending")
        self.assertEqual(pxd["inventory"]["expected_files"], 13 if complete else None)
        self.assertEqual(pxd["inventory"]["known_registered_files"], 13)
        review = json.loads((root / pxd["evidence"]).read_bytes())
        receiving = json.loads((root / review["byte_receiving"]["path"]).read_bytes())
        pxd_nested = [
            review["prior_coverage"],
            review["contracts"]["data"],
            review["contracts"]["companion"],
            review["source_map"],
            review["manifest"],
            review["file_review"],
            review["byte_receiving"],
            receiving["receipt"],
        ]
        self.assertEqual(
            set(pxd_paths),
            {ref["path"] for ref in pxd_coverage["evidence_files"]}
            | {binding["path"] for binding in pxd_nested},
        )
        raw_review = json.loads((root / first_mouse["evidence"]).read_bytes())
        raw_manifest = json.loads((root / raw_review["manifest"]["path"]).read_bytes())
        (notice,) = [obj for obj in raw_manifest["objects"] if obj["kind"] == "metadata"]
        raw_nested = [
            raw_review["prior_coverage"],
            raw_review["file_review"],
            raw_review["manifest"],
            *raw_review["metadata"].values(),
            {
                "path": notice["source_path"],
                "size_bytes": notice["size_bytes"],
                "sha256": notice["sha256"],
            },
        ]
        self.assertEqual(
            set(first_paths),
            set(pxd_paths)
            | {ref["path"] for ref in first_coverage["evidence_files"]}
            | {binding["path"] for binding in raw_nested},
        )
        remaining_review = json.loads((root / mouse["evidence"]).read_bytes())
        remaining_manifest = json.loads((root / remaining_review["manifest"]["path"]).read_bytes())
        (remaining_notice,) = [
            obj for obj in remaining_manifest["objects"] if obj["kind"] == "metadata"
        ]
        remaining_nested = [
            remaining_review["prior_coverage"],
            remaining_review["file_review"],
            remaining_review["manifest"],
            *remaining_review["metadata"].values(),
            {
                "path": remaining_notice["source_path"],
                "size_bytes": remaining_notice["size_bytes"],
                "sha256": remaining_notice["sha256"],
            },
        ]
        self.assertEqual(
            set(remaining_paths),
            set(first_paths)
            | {ref["path"] for ref in remaining_coverage["evidence_files"]}
            | {binding["path"] for binding in remaining_nested},
        )
        grouped_review = json.loads((root / grouped["evidence"]).read_bytes())
        grouped_map = json.loads((root / grouped_review["release_map"]["path"]).read_bytes())
        grouped_approval = json.loads((root / grouped_review["file_review"]["path"]).read_bytes())
        grouped_nested = [
            grouped_review["prior_coverage"],
            grouped_review["file_review"],
            grouped_review["release_map"],
            grouped_map["provider_announcement_projection"],
            *grouped_approval["source_evidence"],
            *(group["manifest"] for group in grouped_map["groups"]),
            *(group["notice"] for group in grouped_map["groups"]),
        ]
        self.assertEqual(
            set(paths),
            set(remaining_paths)
            | {ref["path"] for ref in coverage["evidence_files"]}
            | {binding["path"] for binding in grouped_nested},
        )
        self.assertEqual(len(paths), len(set(paths)))
        for binding in [*pxd_nested, *raw_nested, *remaining_nested, *grouped_nested]:
            bound_bytes = (root / binding["path"]).read_bytes()
            self.assertEqual(len(bound_bytes), binding["size_bytes"])
            self.assertEqual(hashlib.sha256(bound_bytes).hexdigest(), binding["sha256"])
        subsets = [row for row in rows if row["inventory"]["published_supplement_inventory"]]
        self.assertEqual(
            {row["source_id"] for row in subsets},
            {
                "PMC6563188",
                "PMC8618272",
                "PMC8473211",
                "PMC9503785",
                "MTBLS5430",
                "MTBLS9306",
                "PXD041548",
            },
        )
        pending = sum(len(row["inventory"]["pending_supplement_qualification"]) for row in rows)
        self.assertEqual(pending, 1)
        registered = pipeline.read_plan(root, "research/experiments/pipeline.json")
        releases = {
            release.id: {
                "objects": release.manifest["objects"],
                "consumers": release.consumers,
                "mode": release.mode,
            }
            for release in registered.releases
        }
        self.assertEqual(len(registered.releases), 68)
        grouped_ids = {group["release_id"] for group in grouped_map["groups"]}
        self.assertEqual(len(grouped_ids), 14)
        pxd_plan = gate.plan_archive(json.loads(raw), pxd_rows, releases)
        self.assertEqual(len(pxd_plan["release_ids"]), 6)
        self.assertEqual(
            set(pxd_plan["release_ids"]),
            set(gate.HOSTED_MANIFESTS)
            - grouped_ids
            - {"2026-12-27-mtbls9306-raw-originals", "2026-12-27-mtbls9306-raw-remaining"},
        )
        first_plan = gate.plan_archive(json.loads(raw), first_rows, releases)
        self.assertEqual(len(first_plan["release_ids"]), 7)
        self.assertEqual(
            set(first_plan["release_ids"]),
            set(gate.HOSTED_MANIFESTS)
            - grouped_ids
            - {"2026-12-27-mtbls9306-raw-remaining"},
        )
        remaining_plan = gate.plan_archive(json.loads(raw), remaining_rows, releases)
        self.assertEqual(len(remaining_plan["release_ids"]), 8)
        self.assertEqual(
            set(remaining_plan["release_ids"]), set(gate.HOSTED_MANIFESTS) - grouped_ids
        )
        plan = gate.plan_archive(json.loads(raw), rows, releases)
        manifests = {r.id: pipeline.digest(r.content) for r in registered.releases}
        self.assertEqual(gate.hosted_selection(plan, manifests), sorted(gate.HOSTED_MANIFESTS))
        self.assertEqual(len(gate.hosted_selection(plan, manifests)), 22)
        with self.assertRaises(ValueError):
            gate.hosted_selection(plan, {**manifests, plan["release_ids"][0]: "f" * 64})
        for changed in (
            {**plan, "release_ids": []},
            {**plan, "release_ids": plan["release_ids"][1:]},
            {**plan, "release_ids": [*plan["release_ids"], "unrelated"]},
            {**plan, "sources": plan["sources"][:-1]},
        ):
            with self.assertRaises(ValueError):
                gate.hosted_selection(changed, manifests)
        by_release = {}
        for source in plan["sources"]:
            for obj in source["files"]:
                row = by_release.setdefault(
                    obj["release_id"],
                    {
                        "release_id": obj["release_id"],
                        "status": "remote_verified",
                        "hub_revision": REVISION,
                        "remote_objects": [],
                    },
                )
                row["remote_objects"].append(
                    {
                        "path_in_repo": obj["path_in_repo"],
                        "size_bytes": obj["size_bytes"],
                        "observed_hash": obj["sha256"],
                        "status": "verified",
                    }
                )
        # Invented positive readback for all known files cannot complete the source census.
        result = gate.reconcile(plan, list(by_release.values()), REVISION)
        self.assertFalse(result["complete"])
        self.assertEqual(sum(row["verified_files"] for row in result["sources"]), 268)
        self.assertEqual(
            sum(row["status"] == "partially_archived" for row in result["sources"]),
            8 + int(not complete),
        )
        self.assertEqual(
            [row["source_id"] for row in result["sources"] if row["status"] == "fully_archived"],
            ["PXD016503"] if complete else [],
        )
        for row in result["sources"]:
            self.assertEqual(
                row["inventory"]["expected_files"],
                13 if row["source_id"] == "PXD016503" and complete else None,
            )
        historical = root / "research/qualification/envenomation-archive-2026-12-18/coverage.json"
        self.assertEqual(
            hashlib.sha256(historical.read_bytes()).hexdigest(),
            "c0d5a5e98fd3ce6f94756bf06ace895773e5cdf26375516bbdee2ffe8de175f7",
        )

    def test_three_supplements_preserve_prior_review_and_exact_hosted_identities(self):
        import pipeline
        import publisher

        root = Path(__file__).resolve().parents[3]
        raw = (root / gate.CATALOGUE_PATH).read_bytes()
        path = (root / gate.COVERAGE_PATH).with_name("coverage-2026-12-25.json")
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            "b479b3f58f9f93b7485a8bb0967a4aea9e05677fd0ada205fe63058bc5287669",
        )
        before = path.with_name("coverage-2026-12-19.json").read_bytes()
        self.assertEqual(
            hashlib.sha256(before).hexdigest(),
            "10bd6cd93aab3881019bf87cb16bc34683113ef65c4c9c21cf9c8caf69381df7",
        )
        old, _ = gate.read_coverage(root, raw, before)
        self.assertEqual(sum(len(r["files"]) for r in old), 5)
        self.assertEqual(
            sum(len(r["inventory"]["pending_supplement_qualification"]) for r in old), 3
        )
        rows, _ = gate.read_coverage(root, raw, path.read_bytes())
        additions = [r for r, prev in zip(rows, old, strict=True) if r != prev]
        ids = {"PMC8473211", "PMC9503785", "MTBLS5430"}
        self.assertEqual({r["source_id"] for r in additions}, ids)
        (release,) = [
            r
            for r in pipeline.read_plan(root, "research/experiments/pipeline.json").releases
            if r.id == "2026-12-25-pmc-supplements"
        ]
        self.assertFalse(release.consumers)
        self.assertEqual(release.mode, "publish")
        (notice,) = [o for o in release.manifest["objects"] if o["kind"] == "metadata"]
        publisher.verify_file(root / notice["source_path"], notice)
        text = (root / notice["source_path"]).read_text()
        sources = {
            o["path_in_repo"]: o
            for o in release.manifest["objects"]
            if o["kind"] == "external_source"
        }
        self.assertEqual(len(sources), 3)
        self.assertEqual(sum(o["size_bytes"] for o in sources.values()), 5_576_168)
        review = json.loads((root / additions[0]["evidence"]).read_bytes())
        self.assertEqual(review["manifest"]["sha256"], hashlib.sha256(release.content).hexdigest())
        inspection = (root / review["inspection"]["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(inspection).hexdigest(), review["inspection"]["sha256"])
        observed = json.loads(inspection)
        self.assertEqual(
            (observed["status"], observed["run_attempt"]), ("all_members_verified", "2")
        )
        self.assertEqual(sum(len(o["members"]) for o in observed["objects"]), 19)
        for record in additions:
            (obj,) = record["files"]
            (receipt,) = [o for o in review["objects"] if o["source_id"] == record["source_id"]]
            (seen,) = [o for o in observed["objects"] if o["pmcid"] == receipt["pmcid"]]
            source = sources[obj["path_in_repo"]]
            self.assertEqual(obj["release_id"], release.id)
            self.assertEqual(obj["sha256"], seen["observed_sha256"])
            self.assertEqual(source["sha256"], seen["observed_sha256"])
            self.assertEqual(source["size_bytes"], seen["observed_bytes"])
            self.assertEqual(source["md5"], receipt["md5"])
            self.assertEqual(source["source_url"], receipt["source_url"])
            self.assertEqual(
                receipt["version_of_record_license"], "https://creativecommons.org/licenses/by/4.0/"
            )
            self.assertIn(receipt["doi"], text)
            self.assertIn(receipt["name"], text)
            self.assertIn(receipt["source_url"], text)
            with self.assertRaises(publisher.ReleaseError):
                publisher.validate_external_source(source["source_url"] + "?other")

    def test_added_files_must_match_their_own_source_review(self):
        raw = json.dumps(CATALOGUE).encode()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            choices = {"A": {"files": [FILE]}}
            coverage = coverage_fixture(root, raw, choices)
            gate.read_coverage(root, raw, json.dumps(coverage).encode())
            for mutation in ({"release_id": "wrong"}, {"sha256": "f" * 64}, {"size_bytes": 4}):
                changed = json.loads(json.dumps(coverage))
                changed["records"][0]["files"][0].update(mutation)
                with (
                    self.subTest(mutation=mutation),
                    self.assertRaisesRegex(ValueError, "selection"),
                ):
                    gate.read_coverage(root, raw, json.dumps(changed).encode())
            coverage["records"][0]["files"] = []
            coverage["records"][0]["inventory"]["known_registered_files"] = 0
            with self.assertRaisesRegex(ValueError, "selection"):
                gate.read_coverage(root, raw, json.dumps(coverage).encode())

    def test_dispositions_and_denominators_require_current_evidence(self):
        raw = json.dumps(CATALOGUE).encode()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            coverage = coverage_fixture(root, raw)
            rows, paths = gate.read_coverage(root, raw, json.dumps(coverage).encode())
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(paths), 1)
            mutations = (
                lambda value: value.update(schema_version=True),
                lambda value: value.update(catalogue_sha256="0" * 64),
                lambda value: value.update(inventory_scope="published_supplements_only"),
                lambda value: value.update(scientific_admission=True),
                lambda value: value.update(records=[]),
                lambda value: value["records"].append(value["records"][0]),
                lambda value: value["records"][0].update(source_id="unknown"),
                lambda value: value["records"][0].update(evidence="unknown.json"),
                lambda value: value["records"][0].update(evidence_sha256="0" * 64),
                lambda value: value["records"][0].update(state="complete"),
                lambda value: value["records"][0].update(state="source_unavailable"),
                lambda value: value["records"][0]["inventory"].update(expected_files=1),
                lambda value: value["records"][0]["inventory"].update(known_registered_files=True),
                lambda value: value["records"][0]["inventory"].update(complete=True),
                lambda value: value["records"][0]["inventory"].update(rights_scope={}),
                lambda value: value["records"][0]["inventory"].update(unresolved="none"),
                lambda value: value["records"][0]["inventory"].update(
                    published_supplement_inventory={"complete": True}
                ),
                lambda value: value["records"][0]["inventory"].update(
                    pending_supplement_qualification=[{"name": "unobserved.zip"}]
                ),
                lambda value: value["evidence_files"][0].update(path="../escape.json"),
                lambda value: value["evidence_files"][0].update(sha256="0" * 64),
            )
            for mutate in mutations:
                value = json.loads(json.dumps(coverage))
                mutate(value)
                with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                    gate.read_coverage(root, raw, json.dumps(value).encode())

    def test_explicit_unavailability_cannot_be_changed_without_new_evidence(self):
        raw = json.dumps(CATALOGUE).encode()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            coverage = coverage_fixture(root, raw, {"A": {"state": "source_unavailable"}})
            rows, _ = gate.read_coverage(root, raw, json.dumps(coverage).encode())
            self.assertEqual(rows[0]["state"], "source_unavailable")
            coverage["records"][0]["state"] = "pending"
            with self.assertRaisesRegex(ValueError, "matching review"):
                gate.read_coverage(root, raw, json.dumps(coverage).encode())

    def test_changed_evidence_source_and_complete_file_denominator_fail_closed(self):
        raw = json.dumps(CATALOGUE).encode()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            coverage = coverage_fixture(root, raw, {"A": {"state": "complete", "files": [FILE]}})
            rows, _ = gate.read_coverage(root, raw, json.dumps(coverage).encode())
            self.assertEqual(rows[0]["inventory"]["expected_files"], 1)
            path = root / coverage["evidence_files"][0]["path"]
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            with self.assertRaisesRegex(ValueError, "digest differs"):
                gate.read_coverage(root, raw, json.dumps(coverage).encode())
            path.write_bytes(original)
            for expected in (None, True, 0, 2):
                value = json.loads(json.dumps(coverage))
                value["records"][0]["inventory"]["expected_files"] = expected
                with self.subTest(expected=expected), self.assertRaises(ValueError):
                    gate.read_coverage(root, raw, json.dumps(value).encode())
            for mutation in (
                lambda value: value["source_catalogue"].update(sha256="0" * 64),
                lambda value: value.update(source_coverage=[]),
                lambda value: value["source_coverage"].append(value["source_coverage"][0]),
                lambda value: value["source_coverage"][0].update(source_file_count=2),
                lambda value: value.update(
                    published_supplement_inventories=[{"source_id": "A"}, {"source_id": "A"}]
                ),
            ):
                value = json.loads(original)
                mutation(value)
                changed = json.dumps(value).encode()
                path.write_bytes(changed)
                pinned = json.loads(json.dumps(coverage))
                sha = hashlib.sha256(changed).hexdigest()
                pinned["evidence_files"][0]["sha256"] = sha
                pinned["records"][0]["evidence_sha256"] = sha
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    gate.read_coverage(root, raw, json.dumps(pinned).encode())


if __name__ == "__main__":
    unittest.main()
