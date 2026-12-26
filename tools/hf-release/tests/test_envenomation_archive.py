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
    def test_all_eighteen_real_dispositions_keep_unknown_denominators(self):
        import pipeline

        root = Path(__file__).resolve().parents[3]
        raw = (root / gate.CATALOGUE_PATH).read_bytes()
        rows, paths = gate.read_coverage(root, raw, (root / gate.COVERAGE_PATH).read_bytes())
        self.assertEqual(len(rows), 18)
        self.assertEqual(len(paths), 3)
        self.assertEqual(sum(len(row["files"]) for row in rows), 31)
        self.assertEqual(sum(row["state"] == "rights_hold" for row in rows), 1)
        self.assertTrue(all(row["state"] != "complete" for row in rows))
        self.assertTrue(all(row["inventory"]["expected_files"] is None for row in rows))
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
        plan = gate.plan_archive(json.loads(raw), rows, releases)
        manifests = {r.id: pipeline.digest(r.content) for r in registered.releases}
        self.assertEqual(gate.hosted_selection(plan, manifests), sorted(gate.HOSTED_MANIFESTS))
        self.assertEqual(len(gate.hosted_selection(plan, manifests)), 5)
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
        self.assertEqual(sum(row["verified_files"] for row in result["sources"]), 31)
        self.assertEqual(sum(row["status"] == "partially_archived" for row in result["sources"]), 8)
        self.assertFalse(any(row["status"] == "fully_archived" for row in result["sources"]))
        self.assertTrue(
            all(row["inventory"]["expected_files"] is None for row in result["sources"])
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
