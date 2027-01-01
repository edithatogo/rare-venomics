"""Simulate hosted receipts from the current immutable registrations, with no Hub client."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bronze_reconcile as archive

pipeline = archive.pipeline
SOURCE, HEAD = "a" * 40, "b" * 40


def fixtures(plan):
    common = dict(
        schema_version=1,
        status="complete",
        plan_sha256=plan.sha256,
        source_revision=SOURCE,
        hub_revision=HEAD,
    )
    publication = dict(
        common, command="publish-inputs", record_type="pipeline_publication", releases=[]
    )
    inventory = dict(
        common, command="inventory-inputs", record_type="pipeline_inventory", releases=[]
    )
    for release in plan.releases:
        row = pipeline.input_receipt(plan, release, release.revision or HEAD, SOURCE)
        objects = row["objects"].copy()
        if not release.legacy:
            objects.append(
                dict(
                    path_in_repo=archive.pub.generated_paths(release.manifest)[0],
                    sha256=pipeline.digest(release.content),
                    size_bytes=len(release.content),
                )
            )
        row["remote_objects"] = [
            dict(
                path_in_repo=o["path_in_repo"],
                size_bytes=o["size_bytes"],
                local_sha256=o["sha256"],
                observed_hash=o["sha256"],
                verification_method="lfs_sha256"
                if o["size_bytes"] > archive.pub.SMALL_FILE
                else "download_sha256",
                status="verified",
            )
            for o in objects
        ]
        inventory["releases"].append(row)
        publication["releases"].append(
            copy.deepcopy(row)
            if release.mode == "reuse"
            else dict(
                release_id=release.id,
                role="input",
                status="already_published_verified",
                hub_parent_commit=HEAD,
                hub_verified_revision=HEAD,
                source_cache_cleanup={"status": "complete", "retained": []},
                manifest_sha256=row["manifest_sha256"],
            )
        )
    return publication, inventory


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = pipeline.read_plan(archive.ROOT, archive.CONFIG)
        cls.receipts = fixtures(cls.plan)
        cls.published = next(i for i, r in enumerate(cls.plan.releases) if r.mode == "publish")
        cls.reused = next(i for i, r in enumerate(cls.plan.releases) if r.mode == "reuse")
        cls.total = sum(len(r.manifest["objects"]) for r in cls.plan.releases)
        coverage = json.loads((archive.ROOT / archive.external.COVERAGE_PATH).read_bytes())
        cls.pxd_complete = archive.index(coverage["records"], "source_id")["PXD016503"][
            "inventory"
        ]["complete"]

    def check(self, pair):
        return archive.reconcile(self.plan, SOURCE, *pair)

    def test_rotated_publication_is_reconciled_by_id_in_registered_order(self):
        expected = [r.id for r in self.plan.releases]
        turn = pipeline.publication_order(self.plan.releases, set(), "1")
        order = [r.id for r in turn]
        self.assertNotEqual(order, expected)
        publication, inventory = copy.deepcopy(self.receipts)
        by_id = {r["release_id"]: r for r in publication["releases"]}
        publication["releases"] = [by_id[k] for k in order]
        report = self.check((publication, inventory))
        self.assertEqual(report["status"], "verified")
        self.assertEqual([r["release_id"] for r in report["releases"]], expected)
        publication["status"] = "failed"
        kept = len(order) - 8
        publication["releases"] = publication["releases"][:kept]
        stopped = self.check((publication, inventory))
        self.assertEqual(stopped["status"], "held")
        self.assertEqual(stopped["verified_releases"], kept)
        self.assertEqual(stopped["missing_publication"], sorted(order[kept:]))
        self.assertNotEqual(stopped["missing_publication"], sorted(expected[kept:]))
        self.assertFalse(stopped["whole_archive_complete"])

    def test_full_plan_and_new_publication(self):
        report = self.check(self.receipts)
        self.assertEqual(report["status"], "verified")
        self.assertEqual(report["verified_releases"], len(self.plan.releases))
        self.assertEqual(report["verified_entries"], self.total)
        self.assertEqual(sum(report["object_kinds"].values()), self.total)
        self.assertFalse(report["scientific_admission"])
        pair = copy.deepcopy(self.receipts)
        row = pair[0]["releases"][self.published]
        del row["hub_verified_revision"]
        row.update(status="published_verified", hub_commit="c" * 40)
        self.assertEqual(self.check(pair)["status"], "held")
        release = self.plan.releases[self.published]
        descriptors = [
            archive.pub.Payload(
                o["path_in_repo"], Path("unused"), o["size_bytes"], o["sha256"], None
            )
            for o in release.manifest["objects"]
        ]
        provenance = archive.pub.release_payloads(
            release.manifest, release.content, descriptors, SOURCE
        )[-1]
        remote = copy.deepcopy(pair[1]["releases"][self.published]["remote_objects"])
        remote.append(
            dict(
                path_in_repo=provenance.path_in_repo,
                size_bytes=provenance.size_bytes,
                observed_hash=provenance.sha256,
                local_sha256=provenance.sha256,
                status="verified",
                verification_method="download_sha256",
            )
        )
        row.update(remote_objects=remote, missing_paths=[obj["path_in_repo"] for obj in remote])
        # Inventory at the pre-upload parent cannot attest an addition.
        self.assertEqual(self.check(pair)["status"], "held")
        row["hub_parent_commit"] = "d" * 40
        pair[0]["hub_revision"] = row["hub_parent_commit"]
        report = self.check(pair)
        self.assertEqual(report["publication_start_revision"], row["hub_parent_commit"])
        self.assertEqual(report["releases"][self.published]["publication_revision"], "c" * 40)
        self.assertEqual(report["releases"][self.published]["revision"], HEAD)
        self.assertEqual(report["published"], 1)
        self.assertEqual(report["status"], "verified")
        for bad in (
            [],
            remote[:-1],
            [*remote[:-1], dict(remote[-1], status="failed")],
            [*remote[:-1], dict(remote[-1], observed_hash="a" * 64, local_sha256="a" * 64)],
        ):
            row["remote_objects"] = bad
            self.assertEqual(self.check(pair)["status"], "held")
        for paths in (None, [], ["unregistered"], [remote[0]["path_in_repo"]] * 2):
            row.update(remote_objects=remote, missing_paths=paths)
            self.assertEqual(self.check(pair)["status"], "held")
        row.update(remote_objects=remote, missing_paths=[remote[0]["path_in_repo"]])
        self.assertEqual(self.check(pair)["status"], "verified")
        remote[-1].update(size_bytes=0)
        self.assertEqual(self.check(pair)["status"], "held")
        remote[-1].update(size_bytes=provenance.size_bytes)
        row["hub_commit"] = row["hub_parent_commit"]
        self.assertEqual(self.check(pair)["status"], "held")

    def test_registered_archive_and_gap_counts_are_separate(self):
        report = self.check(self.receipts)
        immutable = {
            (r.revision or HEAD, o["path_in_repo"]): o["size_bytes"]
            for r in self.plan.releases
            for o in r.manifest["objects"]
        }
        self.assertEqual(report["distinct_objects"], len(immutable))
        self.assertEqual(report["distinct_bytes"], sum(immutable.values()))
        self.assertEqual(report["verified_distinct_objects"], len(immutable))
        self.assertEqual(report["verified_distinct_bytes"], sum(immutable.values()))
        self.assertGreater(report["declared_entries"], len(immutable))
        subset = {key: size for key, size in immutable.items() if key[1].startswith("bronze/")}
        bronze = report["bronze"]
        self.assertTrue(0 < bronze["verified_distinct_objects"] < report["distinct_objects"])
        self.assertEqual(bronze["distinct_objects"], len(subset))
        self.assertEqual(bronze["verified_distinct_bytes"], sum(subset.values()))
        self.assertEqual(bronze["verified_entries"], bronze["declared_entries"])
        self.assertEqual(bronze["verified_releases"], bronze["registered"])
        self.assertFalse(report["whole_archive_complete"])
        self.assertEqual(report["status"], "verified")
        coverage = report["coverage"]
        self.assertEqual(coverage["status"], "incomplete")
        rights = json.loads((archive.ROOT / "research/registries/dataset-rights.json").read_bytes())
        self.assertEqual(len(coverage["core"]), rights["counts"]["accession_records"])
        self.assertTrue(any(x["scope"] == "conditional_source_linked" for x in coverage["core"]))
        self.assertTrue(any(x["state"] == "reference_only" for x in coverage["additional"]))
        self.assertTrue(any(x["state"] == "unselected" for x in coverage["additional"]))
        self.assertEqual(len(coverage["fixed_sources"]["sources"]), 18)
        self.assertFalse(coverage["fixed_sources"]["complete"])
        self.assertTrue(bronze["transfer_complete"])
        self.assertEqual(coverage["releases_outside_disposition_index"], [])
        frozen = json.loads(
            (archive.ROOT / "research/experiments/source-dispositions.json").read_bytes()
        )
        historical = {r["id"] for r in frozen["registered_releases"]}
        self.assertEqual(coverage["historical_release_count"], len(historical))
        self.assertEqual(
            set(coverage["supplemental_releases"]), {r.id for r in self.plan.releases} - historical
        )
        self.assertIn("2026-12-25-cpic-storage", coverage["supplemental_releases"])
        self.assertEqual(coverage["outstanding"]["registered_releases_outstanding"], 0)
        self.assertEqual(
            coverage["outstanding"]["unknown_fixed_file_totals"], 18 - int(self.pxd_complete)
        )
        self.assertEqual(coverage["outstanding"]["reference_members_unresolved"], 2)
        for snap in coverage["cpic"].values():
            self.assertEqual(snap["verified"], snap["selected"])
            self.assertEqual(snap["selected"] + snap["held"], snap["declared"])
            self.assertGreater(snap["held"], 0)
            self.assertFalse(snap["scientific_acceptance"])
        self.assertNotEqual(
            coverage["cpic"]["current"]["release_id"], coverage["cpic"]["pending"]["release_id"]
        )

    def test_wrong_binding_duplicate_and_absent(self):
        for side in (0, 1):
            for key, value in (
                ("source_revision", "d" * 40),
                ("plan_sha256", "e" * 64),
                ("command", "other"),
                ("hub_revision", "0" * 40),
                ("schema_version", True),
                ("record_type", "wrong"),
            ):
                with self.subTest(side=side, key=key):
                    pair = copy.deepcopy(self.receipts)
                    pair[side][key] = value
                    with self.assertRaises(ValueError):
                        self.check(pair)
            pair = copy.deepcopy(self.receipts)
            pair[side]["releases"].append(pair[side]["releases"][0])
            report = self.check(pair)
            self.assertEqual(report["status"], "held")
            self.assertEqual(report["verified_releases"], report["registered"] - 1)
            held = report["releases"][0]
            self.assertEqual(held["failure_stage"], ("publication", "inventory")[side])
            self.assertEqual(held["disposition"], "duplicate")
            pair[side]["releases"].pop()
            pair[side]["releases"].pop()
            report = self.check(pair)
            self.assertEqual(report["status"], "held")
            self.assertLess(report["verified_entries"], self.total)
            self.assertEqual(report["releases"][-1]["disposition"], "missing")
            pair = copy.deepcopy(self.receipts)
            pair[side]["status"] = "failed"
            self.assertEqual(self.check(pair)["status"], "held")

    def test_false_inventory_success_unavailable_wrong_revision_and_dry_run(self):
        for side, which, key, value in (
            (1, self.published, "status", "unavailable"),
            (1, self.published, "source_revision", "c" * 40),
            (1, self.reused, "hub_revision", HEAD),
            (0, self.reused, "hub_revision", HEAD),
            (0, self.published, "status", "dry_run_verified"),
            (0, self.published, "manifest_sha256", "c" * 64),
            (0, self.published, "hub_verified_revision", "c" * 40),
        ):
            with self.subTest(key=key, side=side):
                pair = copy.deepcopy(self.receipts)
                pair[side]["releases"][which][key] = value
                result = self.check(pair)
                self.assertEqual(result["status"], "held")
                self.assertEqual(result["verified_releases"], result["registered"] - 1)

    def test_interrupted_input_receipts_can_never_complete_the_archive(self):
        for side in (0, 1):
            for cut in (0, 1, len(self.plan.releases)):
                with self.subTest(side=side, cut=cut):
                    pair = copy.deepcopy(self.receipts)
                    pair[side]["status"] = "failed"
                    added = pair[side]["releases"][cut:]
                    del pair[side]["releases"][cut:]
                    result = self.check(pair)
                    self.assertEqual(result["registered_status"], "held")
                    self.assertEqual(result["verified_releases"], cut)
                    key = "missing_inventory" if side else "missing_publication"
                    self.assertEqual(result[key], sorted(x["release_id"] for x in added))
                    self.assertFalse(result["bronze"]["transfer_complete"])
                    self.assertFalse(result["whole_archive_complete"])
                    self.assertFalse(result["scientific_admission"])

    def test_malformed_identity_and_partial_failure(self):
        pair = copy.deepcopy(self.receipts)
        del pair[0]["releases"][self.published]["source_cache_cleanup"]
        self.assertEqual(self.check(pair)["status"], "verified")
        for state in ("failed", "unavailable", "unverified detail"):
            pair[1]["releases"][self.published]["status"] = state
            row = self.check(pair)["releases"][self.published]
            expected = state if state in {"failed", "unavailable"} else "invalid_evidence"
            self.assertEqual(row["disposition"], expected)
        pair[0]["releases"][0]["release_id"] = False
        with self.assertRaises(ValueError):
            self.check(pair)

    def test_large_objects_require_lfs(self):
        pair = copy.deepcopy(self.receipts)
        large = next(
            o
            for row in pair[1]["releases"]
            for o in row["remote_objects"]
            if o["size_bytes"] > archive.pub.SMALL_FILE
        )
        large["verification_method"] = "download_sha256"
        self.assertEqual(self.check(pair)["status"], "held")

    def test_missing_extra_or_changed_remote_readback(self):
        for change in (
            lambda row: row["objects"].pop(),
            lambda row: row["objects"][0].update(sha256="c" * 64),
            lambda row: row["remote_objects"].pop(),
            lambda row: row["remote_objects"].append(row["remote_objects"][0]),
            lambda row: row["remote_objects"][0].update(size_bytes=True),
            lambda row: row["remote_objects"][0].update(status="failed"),
            lambda row: row["remote_objects"][0].update(verification_method="unchecked"),
            lambda row: row["remote_objects"][0].update(observed_hash="a" * 64),
            lambda row: row["remote_objects"][0].update(local_sha256="d" * 64),
            lambda row: row["remote_objects"][0].update(path_in_repo="other"),
        ):
            pair = copy.deepcopy(self.receipts)
            change(pair[1]["releases"][self.published])
            self.assertEqual(self.check(pair)["status"], "held")

    def test_shared_paths_and_conflicting_bytes(self):
        from dataclasses import replace

        release = self.plan.releases[self.published]
        other = copy.deepcopy(release)
        other.manifest["objects"][0]["sha256"] = "9" * 64
        with self.assertRaisesRegex(ValueError, "conflicting"):
            archive.object_totals(replace(self.plan, releases=[release, other]), HEAD, set())
        old = replace(other, id="older", revision="c" * 40)
        expected = len(release.manifest["objects"])
        summary = archive.object_totals(replace(self.plan, releases=[release, old]), HEAD, {old.id})
        self.assertEqual(summary["distinct_objects"], 2 * expected)
        self.assertEqual(summary["distinct_paths"], expected)
        self.assertEqual(summary["verified_distinct_objects"], expected)

    def test_out_of_plan_release_and_unavailable_metadata(self):
        for side in (0, 1):
            pair = copy.deepcopy(self.receipts)
            pair[side]["releases"].append(dict(release_id="unregistered"))
            report = self.check(pair)
            self.assertEqual(report["status"], "held")
            self.assertEqual(report["verified_releases"], len(self.plan.releases))
        pair = copy.deepcopy(self.receipts)
        plan = self.check(pair)["coverage"]
        selected = next(x for x in plan["core"] if x["state"] == "selection_verified")
        for row in pair[1]["releases"]:
            if row["release_id"] in {selected["release_id"], selected["metadata_release"]}:
                row["status"] = "unavailable"
        report = self.check(pair)
        held = next(
            x for x in report["coverage"]["core"] if x["accession"] == selected["accession"]
        )
        self.assertFalse(held["metadata_verified"])
        self.assertEqual(held["state"], "transfer_held")
        self.assertEqual(report["status"], "held")

    def test_contradictory_success(self):
        for side, key, value in (
            (0, "failure_type", "failed"),
            (0, "hub_commit", "c" * 40),
            (0, "missing_paths", ["lost"]),
            (0, "remote_objects", [{"status": "failed"}]),
            (0, "source_cache_cleanup", {"status": "partial"}),
            (1, "failure_type", "failed"),
            (1, "http_status", 404),
        ):
            with self.subTest(side=side, key=key):
                pair = copy.deepcopy(self.receipts)
                pair[side]["releases"][self.published][key] = value
                report = self.check(pair)
                self.assertEqual(report["verified_releases"], report["registered"] - 1)
                self.assertEqual(report["status"], "held")
        pair = copy.deepcopy(self.receipts)
        pair[0]["failure_message"] = "stale"
        with self.assertRaises(ValueError):
            self.check(pair)

    def test_failed_shared_metadata_is_visible_even_when_originals_verify(self):
        pair = copy.deepcopy(self.receipts)
        coverage = self.check(pair)["coverage"]
        meta = coverage["core"][0]["metadata_release"]
        next(r for r in pair[1]["releases"] if r["release_id"] == meta)["status"] = "failed"
        report = self.check(pair)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            archive.summary(report)
        self.assertIn(f"Metadata release links verified 0/{len(coverage['core'])}", log.getvalue())
        self.assertIn("Source–file references verified", log.getvalue())
        links = {
            row["release_id"]
            for row in coverage["additional"]
            if row["state"] == "release_verified"
        }
        self.assertIn(meta, links)
        self.assertIn(f"{len(links - {meta})} distinct releases", log.getvalue())
        self.assertTrue(all(not row["metadata_verified"] for row in report["coverage"]["core"]))

    def test_reviewed_control_inputs_must_be_tracked_and_clean(self):
        with patch.object(archive.subprocess, "run") as run:
            archive.check_tracked(archive.ROOT, {"other.json": "a" * 64})
        self.assertEqual(len(run.call_args_list), 2)
        for call in run.call_args_list:
            self.assertIn("other.json", call.args[0])
            self.assertIn("scripts/bronze_reconcile.py", call.args[0])
            self.assertTrue(call.kwargs["check"])
        self.assertIn("--error-unmatch", run.call_args_list[0].args[0])
        self.assertIn("HEAD", run.call_args_list[1].args[0])
        with patch.object(archive, "pinned", return_value=b'{"schema_version":true}'):
            with self.assertRaises(ValueError):
                archive.checked_document(archive.ROOT, "registry", {})
        with patch.object(
            archive.reference,
            "read_contract",
            return_value=(None, {"decision": "accepted_exact_members"}),
        ):
            with self.assertRaises(ValueError):
                archive.reference_members(archive.ROOT, {})

    def test_wrong_disposition_bindings_keep_separate_transfer_counts(self):
        def selection(d):
            return next(
                r["originals"]
                for r in d["datasets"]
                if r["originals"]["selection"] == "registered_publish"
            )

        def unregistered(d):
            return next(
                r for r in d["additional_sources"] if r["release_selection"] == "not_selected"
            )

        for change in (
            lambda d: d["registered_releases"][0].update(manifest_sha256="0" * 64),
            lambda d: next(r for r in d["registered_releases"] if r["mode"] == "reuse").update(
                revision="a" * 40
            ),
            lambda d: d["datasets"].pop(),
            lambda d: d["rights_registry"].update(sha256="0" * 64),
            lambda d: d["datasets"][0].update(rights_registry_pointer="/wrong"),
            lambda d: d["datasets"][0].update(source_url="wrong"),
            lambda d: d["datasets"][0].update(metadata_release="wrong"),
            lambda d: d["datasets"][0].update(
                metadata_release=self.plan.releases[self.published].id
            ),
            lambda d: d["additional_sources"].clear(),
            lambda d: d["additional_sources"].pop(),
            lambda d: selection(d).update(release_id="wrong"),
            lambda d: selection(d).update(selected_original_files=True),
            lambda d: selection(d).update(selected_original_bytes=0),
            lambda d: selection(d).update(selection="metadata_only_selected"),
            lambda d: unregistered(d).update(registered_release="missing"),
            lambda d: unregistered(d).update(registered_release=self.plan.releases[0].id),
            lambda d: unregistered(d).update(release_selection="registered_publish"),
            lambda d: unregistered(d).update(release_selection="unknown"),
        ):
            self.check_crosswalk_failure("research/experiments/source-dispositions.json", change)

    def check_crosswalk_failure(self, target, change):
        read = archive.checked_document

        def changed(root, path, pins):
            doc = read(root, path, pins)
            if path == target:
                change(doc)
            return doc

        with patch.object(archive, "checked_document", side_effect=changed):
            report = self.check(self.receipts)
        self.assertEqual(report["registered_status"], "verified")
        self.assertEqual(report["status"], "held")
        self.assertEqual(report["failure_stage"], "source_coverage")
        self.assertNotIn("coverage", report)

    def test_snapshot_denominators_and_prior_pins(self):
        path = archive.inventory_registry.INVENTORY_PATH
        for change in (
            lambda i: i.update(hub_repository="different"),
            lambda i: i["external_snapshots"].update(other={}),
            lambda i: i["external_snapshots"]["cpic_corpus"]["pending_snapshot"].update(
                scientific_acceptance=True
            ),
            lambda i: i["external_snapshots"]["cpic_corpus"]["pending_snapshot"].update(
                release_id="unknown"
            ),
            lambda i: i["external_snapshots"]["cpic_corpus"].update(current_pin="not-found.json"),
        ):
            self.check_crosswalk_failure(path, change)
        pins = self.check(self.receipts)["coverage"]["cpic"]
        for change in (
            lambda s: s.update(scientific_acceptance=0),
            lambda s: s["files"].append(s["files"][0]),
            lambda s: s["files"][0].update(status="wrong"),
            lambda s: s["files"].pop(),
            lambda s: s["status_counts"].update(held_reference_identity=0),
            lambda s: next(x for x in s["files"] if "sha256" in x and x["sha256"]).update(
                sha256="0" * 64
            ),
        ):
            self.check_crosswalk_failure(pins["pending"]["pin"], change)
        pair = copy.deepcopy(self.receipts)
        pair[1]["releases"] = [
            row for row in pair[1]["releases"] if row["release_id"] != pins["pending"]["release_id"]
        ]
        held = self.check(pair)["coverage"]["cpic"]
        self.assertEqual(held["pending"]["verified"], 0)
        self.assertEqual(held["current"], pins["current"])

    def test_reference_holds_and_unknown_denominators(self):
        coverage = self.check(self.receipts)["coverage"]
        members = coverage["reference_members"]
        self.assertEqual(members["public_disposition"], "rights_hold")
        self.assertEqual(members["declared"], 2)
        self.assertIsNone(members["private_readback"])
        self.assertEqual(coverage["outstanding"]["private_reference_readback_unverified"], 2)
        self.assertFalse(coverage["whole_archive_complete"])
        rows = coverage["fixed_sources"]["sources"]
        partial = [r for r in rows if r["status"] == "partially_archived"]
        self.assertTrue(partial)
        self.assertTrue(all(r["expected_files"] is None for r in partial))
        self.assertTrue(all(r["verified_files"] > 0 for r in partial))
        with patch.object(archive.external, "read_coverage", return_value=([], [])):
            self.assertEqual(self.check(self.receipts)["status"], "held")

    def test_register_checks_each_selection_without_crediting_linked_files(self):
        path = "research/releases/2026-12-26-bronze-inventory/source-status.json"
        prior = archive.reference.DIRECTORY + "/administrative-review-2026-12-26.json"
        coverage = self.check(self.receipts)["coverage"]
        fixed = coverage["fixed_sources"]
        self.assertEqual(fixed["register_sources_checked"], 18)
        self.assertEqual(sum(r["unverified_selections"] for r in fixed["sources"]), 0)
        self.assertEqual(
            sum(
                group["source_linked_only"]
                for row in fixed["sources"]
                for group in row.get("study_inventory", {}).values()
            ),
            229,
        )
        register = json.loads((self.plan.root / path).read_bytes())
        for ref in register["further_review"]:
            self.assertEqual(coverage["input_sha256"][ref["path"]], ref["sha256"])
        self.assertEqual(coverage["input_sha256"][prior], register["prior_register_sha256"])

        def row(doc, source):
            return archive.index(doc["records"], "source_id")[source]

        for change in (
            lambda d: d.update(prior_register_sha256="a" * 64),
            lambda d: d["further_review"][0].update(sha256="0" * 64),
            lambda d: d["further_review"].pop(),
            lambda d: d["records"].pop(),
            lambda d: d["records"].append(d["records"][0]),
            lambda d: row(d, "PMC6563188").update(selected_objects=True),
            lambda d: row(d, "PXD041548").update(whole_source_files=61),
            lambda d: row(d, "MTBLS9306").update(registered_supplements_at_parent=3),
            lambda d: row(d, "MTBLS5430").update(additional_files_selected=14),
            lambda d: row(d, "MTBLS5430")["current_deposit"].update(files=179),
            lambda d: row(d, "PMC8473211").update(current_deposit={}),
            lambda d: row(d, "PXD021561")["prior_declarations"].update(files_missing_checksum=0),
        ):
            self.check_crosswalk_failure(path, change)
        for change in (
            lambda d: d.update(whole_archive_complete=True),
            lambda d: row(d, "PXD041548")["earlier_listing"].update(projection_sha256="1" * 64),
            lambda d: row(d, "PMC6563188").update(complete_source_inventory=True),
        ):
            self.check_crosswalk_failure(prior, change)

    def test_unqualified_pxd_retains_zero_credit_in_both_receiving_scopes(self):
        register_path = "research/releases/2026-12-26-bronze-inventory/source-status.json"
        historical = json.loads((archive.ROOT / register_path).read_bytes())
        frozen = archive.index(historical["records"], "source_id")["PXD016503"]
        self.assertEqual(frozen["selected_objects"], 0)
        self.assertFalse(frozen["whole_source_complete"])
        self.assertIsNone(frozen["whole_source_files"])
        for archive_only in (False, True):
            with self.subTest(archive_only=archive_only):
                receipts = copy.deepcopy(self.receipts)
                if archive_only:
                    for doc in receipts:
                        doc["releases"] = [
                            row
                            for row in doc["releases"]
                            if row["release_id"] in archive.external.HOSTED_MANIFESTS
                        ]
                result = archive.reconcile(self.plan, SOURCE, *receipts, archive_only=archive_only)
                self.assertEqual(result["status"], "verified")
                coverage = result["coverage"]
                fixed = coverage["fixed_sources"]
                row = archive.index(fixed["sources"], "source_id")["PXD016503"]
                self.assertEqual(row["qualified_files"], 0)
                self.assertEqual(row["verified_files"], 0)
                self.assertIsNone(row["expected_files"])
                self.assertNotIn("deposit_preservation", row)
                self.assertEqual(row["status"], "inventory_pending")
                self.assertFalse(self.pxd_complete)
                self.assertEqual(fixed["register_sources_checked"], 18)
                self.assertFalse(result["whole_archive_complete"])
                self.assertFalse(result["scientific_admission"])
                self.assertIn(register_path, coverage["input_sha256"])
                self.assertNotIn(
                    "research/qualification/pxd016503-publication-2026-12-27/byte-receiving.json",
                    coverage["input_sha256"],
                )
                if not archive_only:
                    self.assertEqual(
                        (fixed["article_media_declared"], fixed["article_media_unqualified"]),
                        (47, 36),
                    )
        self.assertEqual(
            archive.index(
                json.loads((archive.ROOT / register_path).read_bytes())["records"], "source_id"
            )["PXD016503"],
            frozen,
        )

    def test_unregistered_pxd_receipts_cannot_supply_source_credit(self):
        pair = copy.deepcopy(self.receipts)
        for document in pair:
            unregistered = copy.deepcopy(document["releases"][0])
            unregistered["release_id"] = "2026-12-27-pxd016503-originals"
            document["releases"].append(unregistered)
        result = self.check(pair)
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["whole_archive_complete"])
        fixed = result["coverage"]["fixed_sources"]
        rows = archive.index(fixed["sources"], "source_id")
        self.assertEqual(fixed["register_sources_checked"], 18)
        self.assertEqual(rows["PXD016503"]["qualified_files"], 0)
        self.assertEqual(rows["PXD016503"]["verified_files"], 0)
        self.assertEqual(rows["PXD016503"]["status"], "inventory_pending")
        self.assertNotIn("deposit_preservation", rows["PXD016503"])
        self.assertEqual(
            sum(row["verified_files"] for key, row in rows.items() if key != "PXD016503"),
            255,
        )
        self.assertEqual(
            (fixed["article_media_declared"], fixed["article_media_unqualified"]), (47, 36)
        )

    def test_raw_successor_keeps_the_historical_study_projection_and_current_total(self):
        for archive_only in (False, True):
            pair = copy.deepcopy(self.receipts)
            if archive_only:
                for doc in pair:
                    doc["releases"] = [
                        row
                        for row in doc["releases"]
                        if row["release_id"] in archive.external.HOSTED_MANIFESTS
                    ]
            with self.subTest(archive_only=archive_only):
                result = archive.reconcile(self.plan, SOURCE, *pair, archive_only=archive_only)
                self.assertEqual(result["status"], "verified")
                fixed = result["coverage"]["fixed_sources"]
                row = archive.index(fixed["sources"], "source_id")["MTBLS9306"]
                self.assertEqual(row["qualified_files"], 70)
                self.assertEqual(row["verified_files"], 70)
                self.assertIsNone(row["expected_files"])
                self.assertEqual(row["status"], "partially_archived")
                self.assertEqual(
                    row["deposit_preservation"],
                    {
                        "data_originals": 60,
                        "provider_manifest_companions": 0,
                        "selected": 60,
                        "selected_bytes": 5_588_731_771,
                        "hub_verified": 60,
                    },
                )
                self.assertEqual(
                    row["study_inventory"]["current_deposit"],
                    {
                        "matched_native_digest": 70,
                        "selected": 7,
                        "source_linked_only": 63,
                        "hub_verified": 7,
                    },
                )
                self.assertEqual(
                    row["current_deposit_selection"],
                    {
                        "matched_native_digest": 70,
                        "selected": 67,
                        "source_linked_only": 3,
                        "hub_verified": 67,
                    },
                )
                self.assertEqual(row["study_inventory"]["article"]["selected"], 3)
                self.assertEqual(fixed["register_sources_checked"], 18)
                self.assertFalse(result["whole_archive_complete"])
                if not archive_only:
                    self.assertEqual(row["article_listing"]["unqualified_media"], 1)
                    self.assertEqual(
                        (fixed["article_media_declared"], fixed["article_media_unqualified"]),
                        (47, 36),
                    )

    def test_independent_raw_and_historical_study_publication_failures_keep_actual_credit(self):
        for missing, total, old_data, new_raw, current_data in (
            (("2026-12-27-mtbls9306-raw-originals",), 220, 7, 25, 32),
            (("2026-12-27-mtbls9306-raw-remaining",), 230, 7, 35, 42),
            (("2026-12-26-bronze-inventory",), 232, 0, 60, 60),
            (
                (
                    "2026-12-27-mtbls9306-raw-originals",
                    "2026-12-27-mtbls9306-raw-remaining",
                ),
                195,
                7,
                0,
                7,
            ),
        ):
            with self.subTest(missing_releases=missing):
                pair = copy.deepcopy(self.receipts)
                pair[1]["releases"] = [
                    row for row in pair[1]["releases"] if row["release_id"] not in missing
                ]
                result = self.check(pair)
                self.assertEqual(result["status"], "held")
                fixed = result["coverage"]["fixed_sources"]
                row = archive.index(fixed["sources"], "source_id")["MTBLS9306"]
                self.assertEqual(sum(item["verified_files"] for item in fixed["sources"]), total)
                self.assertEqual(row["qualified_files"], 70)
                self.assertEqual(row["status"], "transfer_failed")
                self.assertEqual(
                    row["study_inventory"]["current_deposit"]["hub_verified"], old_data
                )
                self.assertEqual(row["deposit_preservation"]["hub_verified"], new_raw)
                self.assertEqual(row["current_deposit_selection"]["hub_verified"], current_data)
                self.assertEqual(row["current_deposit_selection"]["selected"], 67)
                self.assertEqual(row["current_deposit_selection"]["source_linked_only"], 3)
                self.assertFalse(result["whole_archive_complete"])
                self.assertEqual(fixed["register_sources_checked"], 18)
                self.assertEqual(
                    (fixed["article_media_declared"], fixed["article_media_unqualified"]), (47, 36)
                )

    def test_grouped_raw_preservation_keeps_the_article_and_historical_projection_separate(self):
        for archive_only in (False, True):
            pair = copy.deepcopy(self.receipts)
            if archive_only:
                for doc in pair:
                    doc["releases"] = [
                        row
                        for row in doc["releases"]
                        if row["release_id"] in archive.external.HOSTED_MANIFESTS
                    ]
            with self.subTest(archive_only=archive_only):
                result = archive.reconcile(self.plan, SOURCE, *pair, archive_only=archive_only)
                self.assertEqual(result["status"], "verified")
                fixed = result["coverage"]["fixed_sources"]
                row = archive.index(fixed["sources"], "source_id")["MTBLS5430"]
                self.assertEqual(row["qualified_files"], 178)
                self.assertEqual(row["verified_files"], 178)
                self.assertIsNone(row["expected_files"])
                self.assertEqual(row["status"], "partially_archived")
                self.assertEqual(
                    row["deposit_preservation"],
                    {
                        "data_originals": 164,
                        "provider_manifest_companions": 0,
                        "selected": 164,
                        "selected_bytes": 51_490_431_664,
                        "hub_verified": 164,
                    },
                )
                self.assertEqual(
                    row["study_inventory"]["current_deposit"],
                    {
                        "matched_native_digest": 178,
                        "selected": 13,
                        "source_linked_only": 165,
                        "hub_verified": 13,
                    },
                )
                self.assertEqual(
                    row["current_deposit_selection"],
                    {
                        "matched_native_digest": 178,
                        "selected": 177,
                        "source_linked_only": 1,
                        "hub_verified": 177,
                    },
                )
                self.assertEqual(fixed["register_sources_checked"], 18)
                self.assertFalse(result["whole_archive_complete"])
                self.assertFalse(result["scientific_admission"])
                prefix = "research/qualification/mtbls5430-raw-preservation-2026-12-27/"
                self.assertIn(prefix + "release-map.json", result["coverage"]["input_sha256"])
                self.assertIn(
                    prefix + "file-release-review.json", result["coverage"]["input_sha256"]
                )
                if not archive_only:
                    self.assertEqual(row["article_listing"]["unqualified_media"], 0)
                    self.assertEqual(
                        (fixed["article_media_declared"], fixed["article_media_unqualified"]),
                        (47, 36),
                    )

    def test_grouped_raw_failures_keep_each_independently_verified_release(self):
        for batches, missing_files in (((3,), 9), ((10, 11), 37), (tuple(range(3, 17)), 164)):
            missing = {f"2026-12-27-mtbls5430-raw-batch-{batch:02d}" for batch in batches}
            for archive_only in (False, True):
                with self.subTest(batches=batches, archive_only=archive_only):
                    pair = copy.deepcopy(self.receipts)
                    if archive_only:
                        for doc in pair:
                            doc["releases"] = [
                                row
                                for row in doc["releases"]
                                if row["release_id"] in archive.external.HOSTED_MANIFESTS
                            ]
                    pair[1]["releases"] = [
                        row for row in pair[1]["releases"] if row["release_id"] not in missing
                    ]
                    result = archive.reconcile(self.plan, SOURCE, *pair, archive_only=archive_only)
                    self.assertEqual(result["status"], "held")
                    fixed = result["coverage"]["fixed_sources"]
                    rows = archive.index(fixed["sources"], "source_id")
                    row = rows["MTBLS5430"]
                    self.assertEqual(
                        sum(item["verified_files"] for item in fixed["sources"]),
                        255 - missing_files,
                    )
                    self.assertEqual(row["qualified_files"], 178)
                    self.assertEqual(row["verified_files"], 178 - missing_files)
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        archive.summary(result)
                    self.assertIn(
                        f"Selected 244, with {244 - missing_files} verified on the Hub. "
                        f"Unverified selections {missing_files}. Source-linked only 4.",
                        output.getvalue(),
                    )
                    self.assertEqual(row["status"], "transfer_failed")
                    self.assertEqual(row["deposit_preservation"]["selected"], 164)
                    self.assertEqual(
                        row["deposit_preservation"]["hub_verified"], 164 - missing_files
                    )
                    self.assertEqual(row["study_inventory"]["current_deposit"]["hub_verified"], 13)
                    self.assertEqual(
                        row["current_deposit_selection"]["hub_verified"], 177 - missing_files
                    )
                    self.assertEqual(row["current_deposit_selection"]["source_linked_only"], 1)
                    self.assertEqual(rows["MTBLS9306"]["deposit_preservation"]["hub_verified"], 60)
                    self.assertEqual(rows["PXD016503"]["verified_files"], 0)
                    self.assertFalse(result["whole_archive_complete"])

    def test_old_study_and_article_failures_cannot_be_counted_as_new_grouped_raw_failures(self):
        for missing, total, old_data, source_objects in (
            (("2026-12-26-bronze-inventory",), 232, 0, 165),
            (("2026-12-25-pmc-supplements",), 252, 13, 177),
            (
                ("2026-12-26-bronze-inventory", "2026-12-25-pmc-supplements"),
                229,
                0,
                164,
            ),
        ):
            with self.subTest(missing_releases=missing):
                pair = copy.deepcopy(self.receipts)
                pair[1]["releases"] = [
                    row for row in pair[1]["releases"] if row["release_id"] not in missing
                ]
                result = self.check(pair)
                self.assertEqual(result["status"], "held")
                fixed = result["coverage"]["fixed_sources"]
                row = archive.index(fixed["sources"], "source_id")["MTBLS5430"]
                self.assertEqual(sum(item["verified_files"] for item in fixed["sources"]), total)
                self.assertEqual(row["verified_files"], source_objects)
                self.assertEqual(row["deposit_preservation"]["hub_verified"], 164)
                self.assertEqual(
                    row["study_inventory"]["current_deposit"]["hub_verified"], old_data
                )
                self.assertEqual(row["current_deposit_selection"]["hub_verified"], old_data + 164)
                self.assertIsNone(row["expected_files"])
                self.assertFalse(result["whole_archive_complete"])

    def test_both_scopes_hold_inventory_changes_that_contradict_the_register(self):
        read = archive.external.read_coverage

        def inconsistent(*args):
            # Validate predecessors unchanged before altering the current result.
            with patch.object(archive.external, "read_coverage", read):
                rows, evidence = read(*args)
            target = archive.index(rows, "source_id")[key]
            target["state"] = state
            target["inventory"].update(complete=count is not None, expected_files=count)
            return rows, evidence

        for archive_only in (False, True):
            receipts = copy.deepcopy(self.receipts)
            if archive_only:
                for doc in receipts:
                    doc["releases"] = [
                        r
                        for r in doc["releases"]
                        if r["release_id"] in archive.external.HOSTED_MANIFESTS
                    ]
            for key, state, count in (
                ("10.1021/pr101208f", "pending", None),
                ("PMC6563188", "complete", 1),
                ("PMC6563188", "pending", 1),
            ):
                with (
                    self.subTest(
                        archive_only=archive_only, key=key, state=state, expected_files=count
                    ),
                    patch.object(archive.external, "read_coverage", side_effect=inconsistent),
                ):
                    report = archive.reconcile(
                        self.plan, SOURCE, *receipts, archive_only=archive_only
                    )
                    self.assertEqual(report["registered_status"], "verified")
                    self.assertEqual(report["failure_stage"], "source_coverage")
                    self.assertEqual(report["status"], "held")
                    self.assertNotIn("coverage", report)
                    self.assertFalse(report["whole_archive_complete"])

    def test_next_registered_release_requires_its_own_disposition(self):
        # Add only a synthetic, storage-only notice to the real registered plan.
        inventory = archive.inventory_registry.INVENTORY_PATH
        registry = json.loads((archive.ROOT / inventory).read_bytes())
        notice = b"Synthetic registration test\n"
        manifest = {
            "schema_version": 1,
            "repo_id": archive.pub.HUB_REPOSITORY,
            "release_id": "test-next-registration",
            "objects": [
                {
                    "kind": "metadata",
                    "source_path": "notice.txt",
                    "path_in_repo": "bronze/test-next-registration/notice.txt",
                    "size_bytes": len(notice),
                    "sha256": pipeline.digest(notice),
                    "redistribution_basis": "synthetic fixture",
                }
            ],
        }
        raw = json.dumps(manifest).encode()
        entry = {
            "id": manifest["release_id"],
            "manifest": "test-next-registration.json",
            "manifest_sha256": pipeline.digest(raw),
            "mode": "publish",
        }
        config = copy.deepcopy(self.plan.value)
        config["input_releases"].append(
            dict(entry, owner_milestone="T09.complete_dataset_backup", consumer_stages=[])
        )
        original = archive.pub.local_path
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            files = {
                archive.CONFIG: "plan.json",
                inventory: "registry.json",
                entry["manifest"]: entry["manifest"],
                "notice.txt": "notice.txt",
            }
            (root / files[archive.CONFIG]).write_text(json.dumps(config), encoding="utf-8")
            (root / entry["manifest"]).write_bytes(raw)
            (root / "notice.txt").write_bytes(notice)

            def locate(base, path):
                if base == archive.ROOT and path in files:
                    return original(root, files[path])
                return original(base, path)

            with patch.object(archive.pub, "local_path", new=locate):
                plan = pipeline.read_plan(archive.ROOT, archive.CONFIG)
                payloads = pipeline.expectations(plan, plan.releases[-1], root)
                self.assertEqual(payloads[0].sha256, pipeline.digest(notice))
                receipts = fixtures(plan)
                (root / files[inventory]).write_text(json.dumps(registry), encoding="utf-8")
                held = archive.reconcile(plan, SOURCE, *receipts)
                self.assertEqual(held["status"], "held")
                self.assertEqual(held["failure_stage"], "source_coverage")
                registry["disposition_index"]["additional_releases"].append(
                    dict(entry, registered_objects=1, bronze_objects=1)
                )
                (root / files[inventory]).write_text(json.dumps(registry), encoding="utf-8")
                report = archive.reconcile(plan, SOURCE, *receipts)
                self.assertEqual(report["status"], "verified")
                self.assertEqual(report["registered"], len(self.plan.releases) + 1)
                self.assertEqual(report["verified_entries"], self.total + 1)
                self.assertIn(entry["id"], report["coverage"]["supplemental_releases"])
                self.assertFalse(report["whole_archive_complete"])
                self.assertFalse(report["scientific_admission"])
                self.assertEqual(
                    archive.fixed_selection(plan, {}), archive.fixed_selection(self.plan, {})
                )

    def test_complete_dispositions_require_the_historical_and_supplemental_rows(self):
        def supplement(d):
            return d["disposition_index"]["additional_releases"]

        for change in (
            lambda d: d["disposition_index"].update(sha256="a" * 64),
            lambda d: d["disposition_index"].update(additional_count=True),
            lambda d: supplement(d).pop(),
            lambda d: supplement(d).append(supplement(d)[0]),
            lambda d: supplement(d)[0].update(manifest_sha256="0" * 64),
            lambda d: supplement(d)[0].update(bronze_objects=False),
            lambda d: next(row for row in supplement(d) if row["mode"] == "reuse").update(
                revision="f" * 40
            ),
            lambda d: d.update(envenomation_coverage="wrong"),
            lambda d: d["provider_listings"].update(sha256="a" * 64),
        ):
            self.check_crosswalk_failure(archive.inventory_registry.INVENTORY_PATH, change)

    def test_provider_declarations_never_supply_missing_totals_or_rights(self):
        fixed = self.check(self.receipts)["coverage"]["fixed_sources"]
        rows = [r for r in fixed["sources"] if "provider_listing" in r]
        self.assertEqual(len(rows), fixed["provider_listing_count"])
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertEqual(
                row["expected_files"],
                13 if row["source_id"] == "PXD016503" and self.pxd_complete else None,
            )
        self.assertFalse(fixed["complete"])
        self.assertTrue(fixed["qualified_transfers_complete"])
        listings = [r["provider_listing"] for r in rows]
        for scope, count, files in [
            ("primary_provider_listing", 7, 241),
            ("public_run_catalogue", 1, 50),
            ("historical_announcement", 1, 33),
        ]:
            selected = [o for o in listings if o["scope"] == scope]
            self.assertEqual(len(selected), count)
            self.assertEqual(sum(o["declared_files"] for o in selected), files)
        for change in (
            lambda d: d.update(scientific_admission=True),
            lambda d: d.update(publication=True),
            lambda d: d.update(source_catalogue_sha256="0" * 64),
            lambda d: d["observations"].pop(),
            lambda d: d["observations"][0]["records"][0].update(complete_source_inventory=True),
            lambda d: d["observations"][0]["records"][0].update(source_id="unknown"),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/provider-listings-2026-12-25.json",
                change,
            )

    def test_catalogue_counts_are_not_transfer_or_denominator_credit(self):
        report = self.check(self.receipts)
        coverage = report["coverage"]
        fixed = coverage["fixed_sources"]
        observations = fixed["supplemental_catalogues"]
        self.assertEqual(observations["MSV000096324"]["declared_files"], 8)
        self.assertEqual(observations["MSV000096324"]["source_id"], "PXD057613")
        self.assertEqual(observations["MTBLS9306"]["visible_file_links"], 93)
        self.assertEqual(observations["MTBLS5430"]["visible_file_links"], 209)
        self.assertIsNone(observations["MTBLS11304"]["visible_file_links"])
        self.assertEqual(observations["MTBLS11304"]["source_id"], "PXD056368")
        self.assertEqual(len(fixed["sources"]), 18)
        self.assertTrue(
            all(
                s["expected_files"] is None
                for s in fixed["sources"]
                if s["source_id"] != "PXD016503"
            )
        )
        self.assertEqual(sum(s["verified_files"] for s in fixed["sources"]), 255)
        self.assertFalse(fixed["complete"])
        self.assertEqual(
            coverage["outstanding"]["unknown_fixed_file_totals"], 18 - int(self.pxd_complete)
        )
        self.assertEqual(
            report["registered"],
            coverage["historical_release_count"] + len(coverage["supplemental_releases"]),
        )
        self.assertNotIn("scope_limit", json.dumps(observations))
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            archive.summary(report)
        self.assertIn("Visible file links in directory indexes", text.getvalue())
        self.assertIn("MTBLS11304 unknown", text.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as replay:
            archive.summary(json.loads(json.dumps(report, sort_keys=True)))
        self.assertEqual(replay.getvalue(), text.getvalue())

    def test_public_catalogue_receipt_requires_matching_identity_and_separate_scope(self):
        self.check_crosswalk_failure(
            archive.inventory_registry.INVENTORY_PATH,
            lambda d: d["supplemental_catalogues"].update(sha256="0" * 64),
        )
        for change in (
            lambda d: d.update(publication=True),
            lambda d: d.update(newly_qualified_files=1),
            lambda d: d.update(prior_sources=[]),
            lambda d: d["prior_sources"][0].update(sha256="f" * 64),
            lambda d: d["massive"].update(file_list_received=True),
            lambda d: d["massive"].update(provider_id="other"),
            lambda d: d["massive"].update(provider_file_count=True),
            lambda d: d["massive"]["followup"].update(selected_fields_match=False),
            lambda d: d["metabolights"].pop(),
            lambda d: d["metabolights"][1].update(complete_source_inventory=True),
            lambda d: d["metabolights"][0].update(publication_approved=True),
            lambda d: d["metabolights"][1].update(visible_file_links=0),
            lambda d: d["metabolights"][0]["followup"].update(listing_index_hash="1" * 64),
            lambda d: d["metabolights"][1].update(unvisited_pages=1),
            lambda d: d["metabolights"][2].update(visible_file_links=0),
            lambda d: d["metabolights"][2].update(companion_to="PXD016503"),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/"
                "public-directory-counts-2026-12-25.json",
                change,
            )

    def test_official_export_observation_remains_excluded(self):
        def alter_measurement(doc):
            doc["measurements"]["size_bytes"] = -4
            raw = (json.dumps(doc["measurements"], indent=2) + "\n").encode()
            doc["receipt_sha256"] = pipeline.digest(raw)

        coverage = self.check(self.receipts)["coverage"]
        observation = coverage["cpic_export"]
        self.assertEqual(observation["status"], "observed_pending_review")
        self.assertEqual(observation["size_bytes"], 3_862_754)
        self.assertEqual(observation["run_id"], 51808172263)
        self.assertFalse(observation["publication"])
        historical = archive.index(coverage["additional"], "source_id")["CPIC_SQL_database_dump"]
        self.assertEqual(historical["state"], "unselected")
        self.assertIsNone(historical["release_id"])
        self.assertEqual(coverage["outstanding"]["additional_unselected"], 8)
        self.assertEqual(coverage["cpic_storage"]["verified"], 32)
        self.check_crosswalk_failure(
            archive.inventory_registry.INVENTORY_PATH,
            lambda d: d["cpic_export"].update(sha256="a" * 64),
        )
        for change in (
            alter_measurement,
            lambda d: d.update(run_attempt=2),
            lambda d: d.update(artifact_member="other.json"),
            lambda d: d.update(artifact_digest="sha256:" + "a" * 64),
            lambda d: d.update(transfer_credit=True),
            lambda d: d.update(publication_approved=True),
            lambda d: d.update(event="pull_request"),
            lambda d: d.update(source_manifest="research/experiments/pipeline.json"),
            lambda d: d["measurements"].update(sql_executed=True),
            lambda d: d["measurements"].update(scientific_admission=True),
            lambda d: d["measurements"].update(publication=True),
            lambda d: d["measurements"].update(manifest_sha256="e" * 64),
            lambda d: d["measurements"].update(source_tag="v0.0.0"),
            lambda d: d["measurements"].update(status="approved"),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/"
                "cpic-export-observation-2026-12-25.json",
                change,
            )

    def test_earlier_summaries_use_only_the_review_fields_recorded_at_the_time(self):
        result = self.check(self.receipts)
        coverage = result["coverage"]
        fixed = coverage["fixed_sources"]
        for row in fixed["sources"]:
            row.pop("current_deposit_selection", None)
            row.pop("deposit_preservation", None)
        with contextlib.redirect_stdout(io.StringIO()) as dated:
            archive.summary(result)
        self.assertIn(
            "Selected 20, with 20 verified on the Hub. Unverified selections 0. Source-linked only 228.",
            dated.getvalue(),
        )

        del fixed["register_sources_checked"]
        del coverage["reference_members"]["matched_in_distinct_carrier"]
        for row in fixed["sources"]:
            del row["unverified_selections"]
            row.pop("study_inventory", None)
        with contextlib.redirect_stdout(io.StringIO()) as earlier:
            archive.summary(result)
        text = earlier.getvalue()
        self.assertIn("Source–file references verified", text)
        self.assertIn("Private retention was not checked.", text)
        self.assertNotIn("Selections checked against", text)
        self.assertNotIn("Unverified selections", text)
        self.assertNotIn("matched to provider checksums", text)
        self.assertNotIn("different public archive", text)

    def test_current_checksums_are_distinct_from_transfers_and_article_counts(self):
        fixed = self.check(self.receipts)["coverage"]["fixed_sources"]
        by_id = archive.index(fixed["sources"], "source_id")
        for key, declared, selected in [("MTBLS9306", 70, 7), ("MTBLS5430", 178, 13)]:
            row = by_id[key]
            self.assertEqual(
                row["study_inventory"]["current_deposit"],
                {
                    "matched_native_digest": declared,
                    "selected": selected,
                    "source_linked_only": declared - selected,
                    "hub_verified": selected,
                },
            )
            self.assertIsNone(row["expected_files"])
            self.assertEqual(row["status"], "partially_archived")
        self.assertEqual(by_id["MTBLS9306"]["article_listing"]["unqualified_media"], 1)
        self.assertEqual(by_id["MTBLS5430"]["article_listing"]["unqualified_media"], 0)
        result = self.check(self.receipts)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            archive.summary(result)
        self.assertIn(
            "Current public study files matched to provider checksums 248. "
            "Selected 244, with 244 verified on the Hub. Unverified selections 0. Source-linked only 4.",
            output.getvalue(),
        )
        self.assertIn(
            "Article attachments matched to provider checksums 4. "
            "Selected 3, with 3 verified on the Hub. Unverified selections 0. Source-linked only 1.",
            output.getvalue(),
        )
        for row in result["coverage"]["fixed_sources"]["sources"]:
            row.pop("study_inventory", None)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            archive.summary(result)
        self.assertNotIn("matched to provider checksums", output.getvalue())
        pair = copy.deepcopy(self.receipts)
        pair[1]["releases"] = [
            row for row in pair[1]["releases"] if row["release_id"] != "2026-12-26-bronze-inventory"
        ]
        short = self.check(pair)
        self.assertEqual(short["status"], "held")
        fixed = short["coverage"]["fixed_sources"]
        self.assertEqual(fixed["register_sources_checked"], 18)
        self.assertEqual(sum(r["unverified_selections"] for r in fixed["sources"]), 23)
        self.assertEqual(sum(r["verified_files"] for r in fixed["sources"]), 232)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            archive.summary(short)
        self.assertIn(
            "Selected 244, with 224 verified on the Hub. Unverified selections 20. Source-linked only 4.",
            output.getvalue(),
        )
        self.assertIn(
            "Selected 3, with 0 verified on the Hub. Unverified selections 3. Source-linked only 1.",
            output.getvalue(),
        )
        for row in fixed["sources"]:
            for group in row.get("study_inventory", {}).values():
                self.assertEqual(group["hub_verified"], 0)

    def test_document_screen_requires_complete_empty_or_noncontact_fields(self):
        screen = dict(
            container="text", restricted_markers=0, email_markers=0, local_paths=0, notice_markers=0
        )
        admin = dict(contact_fields=2, contact_fields_with_values=0)
        self.assertTrue(archive.clear_study_document(screen, admin))
        for bad in (
            dict(admin, contact_fields_with_values=1),
            dict(admin, contact_fields=-1),
            dict(admin, contact_fields=False),
            dict(admin, contact_fields_with_values=False),
            {},
            dict(contact_review_incomplete=1),
        ):
            self.assertFalse(archive.clear_study_document(screen, bad))
        self.assertFalse(archive.clear_study_document(dict(screen, container="opaque"), admin))
        self.assertFalse(archive.clear_study_document(dict(screen, restricted_markers=1), admin))
        self.assertFalse(archive.clear_study_document(dict(screen, container=".xlsx"), {}))
        self.assertFalse(
            archive.clear_study_document(
                dict(screen, container=".xlsx"), dict(external_file_links=1)
            )
        )

    def test_public_copy_requires_exact_source_scope_hash_and_decision(self):
        path = "research/releases/2026-12-26-bronze-inventory/study-files.json"

        def article(d):
            return next(
                r for r in d["files"] if r["origin"] == "article" and r["public_copy_approved"]
            )

        def linked(d):
            return next(r for r in d["files"] if r["public_copy_approved"] is False)

        for change in (
            lambda d: d.update(scientific_admission=True),
            lambda d: d["studies"].pop(),
            lambda d: d["studies"].append(d["studies"][0]),
            lambda d: d["studies"][0].update(distinct_provider_sha256=d["studies"][0]["count"]),
            lambda d: d["studies"][1].update(declared_bytes=0),
            lambda d: d["studies"][0].update(count=64),
            lambda d: d["studies"][1].update(provider_revision=1),
            lambda d: d["files"].pop(),
            lambda d: d["files"].append(d["files"][0]),
            lambda d: d["measurement_record"].update(sha256="a" * 64),
            lambda d: linked(d).update(path_in_repo="bronze/forged"),
            lambda d: next(r for r in d["files"] if r["format"] == "raw").update(
                public_copy_approved=True
            ),
            lambda d: next(r for r in d["files"] if r["format"] == "docx").update(
                public_copy_approved=True
            ),
            lambda d: linked(d).update(archive_disposition="approved_for_preservation"),
            lambda d: linked(d).update(native_checksum="a" * 64),
            lambda d: article(d).update(native_checksum="a" * 32),
            lambda d: article(d).update(observed_sha256="a" * 64),
            lambda d: article(d).update(native_algorithm="SHA-256"),
            lambda d: article(d).update(size_bytes=True),
            lambda d: article(d).update(source_id="MTBLS5430"),
            lambda d: article(d).update(public_copy_approved=1),
            lambda d: article(d).update(archive_disposition="source_linked"),
            lambda d: article(d).update(url="https://example.invalid/unreviewed"),
            lambda d: article(d).update(batch=False),
            lambda d: article(d).update(format="raw"),
            lambda d: article(d).update(receipt_run_id=False),
            lambda d: article(d).update(receipt_artifact_id=123),
            lambda d: article(d).update(receipt_job_id=0),
            lambda d: article(d).update(receipt_run_attempt=True),
        ):
            with self.subTest(change=change):
                self.check_crosswalk_failure(path, change)
        checked = article(json.loads((archive.ROOT / path).read_bytes()))
        locator = pipeline.digest(checked["url"].encode())

        def observable(d):
            return next(r for r in d["files"] if r["locator_sha256"] == locator)["screen"]

        for change in (
            lambda d: d.update(transfer_credit=False),
            lambda d: d.update(publication=True),
            lambda d: d.update(source_revision="b" * 40),
            lambda d: d["files"][0].update(sha256="a" * 64),
            lambda d: d["files"][0].update(size_bytes=0),
            lambda d: d["files"][0].update(group=False),
            lambda d: d["files"][0].update(matched_publisher_md5="b" * 32),
            lambda d: observable(d).update(container="opaque"),
            lambda d: observable(d).update(local_paths=1),
            lambda d: observable(d).update(notice_markers=1),
            lambda d: observable(d).update(hidden_sheets=1),
            lambda d: observable(d).update(external_relationships=1),
            lambda d: observable(d).update(embedded_media=2),
            lambda d: observable(d).update(comment_parts=1),
            lambda d: observable(d).pop("notice_markers"),
            lambda d: observable(d).update(email_markers=False),
            lambda d: observable(d).update(restricted_markers=1),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/source-file-measurements-2026-12-26.json",
                change,
            )

    def test_retry_rejects_carried_queued_and_missing_results(self):
        def drop_failure(receipt):
            packet = receipt["earlier_recovery_attempts"][0]
            for k in tuple(packet):
                if k not in (
                    "batch",
                    "selector",
                    "original_batch",
                    "job_status",
                    "job_id",
                    "run_attempt",
                    "conclusion",
                    "status",
                ):
                    del packet[k]
            packet["status"] = "missing_receipt"

        def fake_execution(doc):
            # Even a self-consistent substitution of the receipt and file row cannot
            # turn a queued row without a runner into the successful retry.
            r = doc["retry_accounting"]
            before = r["retry_job_id"]
            after = r["queued_row_ids"][0]
            r["retry_job_id"] = after
            for item in doc["batches"] + [e["receipt"] for e in doc["files"]]:
                if item["job_id"] == before:
                    item["job_id"] = after

        def corrupt(field):
            return lambda doc: doc["retry_accounting"].update(field)

        for change in (
            lambda doc: doc.update(temporary_objects_retained=True),
            lambda doc: doc.pop("retry_accounting"),
            lambda doc: doc["earlier_recovery_attempts"].clear(),
            drop_failure,
            fake_execution,
            corrupt({"separate_credited_measurements": 3}),
            corrupt({"separate_credited_measurements": False}),
            corrupt({"retry_job_id": 1}),
            corrupt({"failed_job_id": 1}),
            corrupt({"second_attempt_conclusion": "failure"}),
            corrupt({"first_attempt_rows": 70}),
            corrupt({"second_attempt_rows": 71}),
            corrupt({"plan_job_ids": [1, 1]}),
            corrupt({"plan_job_ids": [True, 2]}),
            corrupt({"queued_row_ids": []}),
            corrupt({"second_attempt_started_at": "2026-12-01T00:00:00Z"}),
            lambda doc: doc["retry_accounting"]["carried"].pop(),
            lambda doc: doc["retry_accounting"]["carried"][0].update(job_id=1),
            lambda doc: doc["retry_accounting"]["carried"][0].update(
                completed_at="2027-01-01T00:00:00Z"
            ),
            lambda doc: doc["retry_accounting"]["carried"][1].update(
                carried_job_id=doc["batches"][0]["job_id"]
            ),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/source-file-measurements-2026-12-26.json",
                change,
            )

    def test_recovery_preserves_original_failures_and_credits_each_success_once(self):
        def duplicate_id(d):
            d["batches"][1]["artifact_id"] = d["batches"][0]["artifact_id"]

        def seal(packet):
            payload = (
                json.dumps(packet["receipt"], indent=2, sort_keys=True, allow_nan=False) + "\n"
            ).encode()
            packet["member_sha256"]["study-receipt.json"] = pipeline.digest(payload)

        def change_report(d):
            p = d["batches"][0]
            p["receipt"]["attempts"][0]["size_bytes"] += 1
            seal(p)

        def false_failure(d):
            p = next(p for p in d["batches"] if p["status"] == "incomplete")
            row = next(r for r in p["receipt"]["attempts"] if r["status"] == "failed")
            row["sha256"] = "a" * 64
            seal(p)

        def duplicate_locator(d):
            p = d["batches"][0]
            attempts = p["receipt"]["attempts"]
            attempts[1] = copy.deepcopy(attempts[0])
            seal(p)

        def fake_clearance(d):
            p = next(p for p in d["batches"] if p["receipt"]["document_review"])
            p["receipt"]["document_review"] = False
            seal(p)

        def reseal_size(d):
            row = next(
                r
                for r in d["files"]
                if r["receipt"]["run_id"] == d["run_id"] and "previous_receipt" not in r
            )
            packet = next(p for p in d["batches"] if p["batch"] == row["receipt"]["batch"])
            row["size_bytes"] += 1
            packet["receipt"]["attempts"][0]["size_bytes"] += 1
            seal(packet)

        def substitute_job(d):
            p = d["batches"][0]
            p["job_id"] = d["batches"][1]["job_id"]

        for change in (
            lambda d: d.update(conclusion="success"),
            lambda d: d.update(missing_file_count=1),
            lambda d: d.update(verified_count=120),
            lambda d: d.update(verified_bytes=0),
            lambda d: d.update(failed_count=0),
            lambda d: d.update(additional_review_count=0),
            lambda d: d["batches"][0].update(verified_files=3),
            lambda d: d["batches"][1].update(bytes_verified=1),
            lambda d: d["batches"][1].update(files=1),
            lambda d: d.update(publication=True),
            lambda d: d["batches"].pop(),
            lambda d: d["batches"][0].update(status="missing_receipt"),
            lambda d: d["batches"][0].update(conclusion="failure"),
            lambda d: d["batches"][0]["receipt"].update(run_attempt=3),
            false_failure,
            duplicate_locator,
            change_report,
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/study-attempt-2026-12-26.json",
                change,
            )
        for change in (
            lambda d: d.update(conclusion="success"),
            lambda d: d.update(whole_archive_complete=True),
            lambda d: d.update(start_index=86),
            lambda d: d.update(plan_length=85),
            lambda d: d.update(previous_run=100),
            lambda d: d.update(prior_sha256="0" * 64),
            lambda d: d.update(cumulative_verified_count=204),
            lambda d: d.update(pending_unmatched_count=74),
            lambda d: d.update(rechecked_count=0),
            lambda d: d["missing_receipts"].pop(),
            lambda d: d["missing_receipts"].reverse(),
            lambda d: d["missing_receipts"][0].update(artifact_id=123),
            lambda d: d["missing_receipts"][0].update(receipt={}),
            lambda d: d["missing_receipts"][0].update(conclusion="success"),
            lambda d: d["missing_receipts"][1].update(job_id=d["batches"][0]["job_id"]),
            lambda d: d["batches"][0].update(selector="r85"),
            lambda d: d["batches"].pop(),
            duplicate_id,
            substitute_job,
            change_report,
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/study-checkpoint-2026-12-26.json",
                change,
            )

        def unrelated_retry(d):
            d["run_attempt"] += 1
            d["batches"][0]["run_attempt"] = d["run_attempt"]
            d["earlier_recovery_attempts"].insert(0, d["interrupted_continuation"]["batches"][0])

        def change_failed_receipt(d):
            packet = d["unverified_jobs"][0]
            packet["receipt"]["attempts"][0]["sha256"] = "1" * 64
            seal(packet)

        def misbind_failure(d):
            packet = d["unverified_jobs"][0]
            packet["receipt"]["attempts"][0]["locator_sha256"] = "2" * 64
            seal(packet)

        for change in (
            lambda d: d.update(checkpoint_sha256="a" * 64),
            lambda d: d.update(conclusion="success"),
            lambda d: d.update(raw_retained=True),
            lambda d: d.update(start_index=84),
            lambda d: d.update(remaining_unmatched_count=53),
            lambda d: d["batches"].pop(),
            lambda d: d["unverified_jobs"].pop(),
            lambda d: d["unverified_jobs"][0].update(status="missing_receipt"),
            lambda d: d["unverified_jobs"][0].update(artifact_id=d["batches"][0]["artifact_id"]),
            lambda d: d["unverified_jobs"][1].update(conclusion="success"),
            lambda d: d["unverified_jobs"][1].update(selector="r95"),
            lambda d: d["unverified_jobs"][2].update(job_id=d["batches"][0]["job_id"]),
            change_failed_receipt,
            misbind_failure,
            change_report,
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/source-file-measurements-2026-12-26.json",
                lambda doc, change=change: change(doc["interrupted_continuation"]),
            )
        for change in (
            unrelated_retry,
            lambda d: d.update(verified_count=251),
            lambda d: d.update(run_attempt=d["run_attempt"] + 1),
            lambda d: d["earlier_recovery_attempts"].append(
                d["interrupted_continuation"]["unverified_jobs"][0]
            ),
            lambda d: d["interrupted_continuation"].update(run_id=d["run_id"]),
            lambda d: d["recovery_checkpoint"].update(sha256="0" * 64),
            lambda d: d["batches"][0].update(batch=0),
            lambda d: d["batches"][0].update(run_attempt=0),
            lambda d: d["batches"][0]["receipt"].update(batch_count=74),
            lambda d: d.update(verified_bytes=0),
            lambda d: d.update(disclosure_approved=True),
            lambda d: d.update(event="pull_request"),
            lambda d: d["batches"].pop(),
            lambda d: d["batches"][0].update(original_batch=-1),
            lambda d: d["batches"][0].update(selector="r999"),
            lambda d: d["batches"][0].update(conclusion="failure"),
            lambda d: d["batches"][0].update(job_status="in_progress"),
            lambda d: d["batches"][0].update(artifact_name="another-job"),
            lambda d: d["files"][0]["receipt"].update(run_id=100),
            lambda d: d["initial_attempt"].update(sha256="f" * 64),
            lambda d: d["batches"].clear(),
            duplicate_id,
            fake_clearance,
            substitute_job,
            reseal_size,
            change_report,
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/source-file-measurements-2026-12-26.json",
                change,
            )

    def test_technical_repeat_measurements_cannot_change_authority(self):
        coverage = self.check(self.receipts)["coverage"]
        export = coverage["cpic_export"]
        self.assertTrue(export["repeat_hash_matched"])
        self.assertFalse(export["public_copy_approved"])
        row = archive.index(coverage["additional"], "source_id")["CPIC_SQL_database_dump"]
        self.assertEqual(row["historical_scope"], "not_selected_unverified_bytes")
        self.assertEqual(row["scope"], "held_full_export_rights_and_disclosure")
        self.assertIsNone(row["release_id"])
        self.assertNotEqual(export["run_id"], export["repeat_run"])
        self.assertEqual(len({export[k] for k in ("run_id", "first_repeat_run", "repeat_run")}), 3)
        members = coverage["reference_members"]
        self.assertNotEqual(members["first_comparison_run"], members["comparison_run"])
        self.assertEqual(members["matched_in_distinct_carrier"], 2)
        self.assertIsNone(members["private_readback"])
        self.assertEqual(coverage["outstanding"]["reference_members_unresolved"], 2)

        def recalculate_review(doc):
            profile = doc["measurements"]
            profile["administrative_indicators"]["standard_service_labels"] = 999
            raw = (json.dumps(profile, indent=2) + "\n").encode()
            doc["artifact"]["member_sha256"]["cpic-export.json"] = pipeline.digest(raw)

        self.check_crosswalk_failure(
            "research/qualification/bronze-backup-reconciliation-2026-12-19/cpic-export-measurements-2026-12-26.json",
            recalculate_review,
        )
        for path in (
            "research/qualification/bronze-backup-reconciliation-2026-12-19/cpic-export-measurements-2026-12-26.json",
            "research/qualification/bronze-backup-reconciliation-2026-12-19/reference-comparison-2026-12-26.json",
        ):
            self.check_crosswalk_failure(
                path, lambda d: d["additional_policy_review"].update(public_copy_approved=True)
            )
        for change in (
            lambda d: d["records"][0].update(administrative_indicators={}),
            lambda d: d["records"].pop(),
            lambda d: d["records"][0].update(public_copy_approved=True),
            lambda d: d["records"][-1].update(observed_sha256="b" * 64),
            lambda d: d["observations"]["reference"].update(sha256="f" * 64),
        ):
            self.check_crosswalk_failure(
                "research/releases/2026-12-26-bronze-inventory/reference-status.json", change
            )
        for change in (
            lambda d: d.update(run_id=export["run_id"]),
            lambda d: d["earlier_comparison"].update(run_id=d["run_id"]),
            lambda d: d["earlier_comparison"].update(workflow=d["url"]),
            lambda d: d["earlier_comparison"].update(conclusion="failure"),
            lambda d: d["earlier_comparison"]["measurements"].update(expanded_bytes=0),
            lambda d: d["earlier_comparison"]["artifact"].update(
                artifact_id=d["artifact"]["artifact_id"]
            ),
            lambda d: d["measurements"].update(expanded_sha256="a" * 64),
            lambda d: d["measurements"].update(expanded_bytes=0),
            lambda d: d["measurements"].update(source_revision="b" * 40),
            lambda d: d.update(repository="example/elsewhere"),
            lambda d: d.update(url="https://example.invalid/untrusted"),
            lambda d: d.update(run_attempt=0),
            lambda d: d["artifact"].update(artifact_name="altered"),
            lambda d: d["artifact"]["member_sha256"].update({"cpic-export.json": "a" * 64}),
            lambda d: d.update(transfer_credit=False),
            lambda d: d["measurements"].update(sha256="b" * 64),
            lambda d: d["measurements"].update(sql_executed=True),
            lambda d: d["measurements"].update(provider_version="other"),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/cpic-export-measurements-2026-12-26.json",
                change,
            )

        def resealed_export(doc):
            values = doc["measurements"]
            values["expanded_sha256"] = "c" * 64
            member = (json.dumps(values, indent=2) + "\n").encode()
            doc["artifact"]["member_sha256"]["cpic-export.json"] = pipeline.digest(member)

        self.check_crosswalk_failure(
            "research/qualification/bronze-backup-reconciliation-2026-12-19/cpic-export-measurements-2026-12-26.json",
            resealed_export,
        )
        self.check_crosswalk_failure(
            "research/qualification/bronze-backup-reconciliation-2026-12-19/cpic-export-measurements-2026-12-26.json",
            lambda d: d.update(record_type="other"),
        )

        def resealed_other_carrier(d):
            payload = d["measurements"]
            payload["compared_artifact"]["artifact_id"] = payload["original_artifact_id"]
            raw = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode()
            d["artifact"]["member_sha256"]["reference-members.json"] = pipeline.digest(raw)

        def same_forgery_twice(d):
            resealed_other_carrier(d)
            resealed_other_carrier(d["earlier_comparison"])

        for change in (
            lambda d: d.update(record_type="different"),
            same_forgery_twice,
            resealed_other_carrier,
            lambda d: d["earlier_comparison"].update(event="push"),
            lambda d: d["earlier_comparison"].update(source_revision=d["source_revision"]),
            lambda d: d["earlier_comparison"]["measurements"].update(private_archive_verified=True),
            lambda d: d.update(event="pull_request"),
            lambda d: d.update(publication=True),
            lambda d: d["measurements"].update(private_archive_verified=True),
            lambda d: d.update(scientific_admission=True),
            lambda d: d["measurements"].update(scientific_admission=True),
            lambda d: d["measurements"].update(whole_archive_publication=True),
            lambda d: d["measurements"].update(production_accepted=True),
            lambda d: d["measurements"].update(review_decision="accepted_exact_members"),
            lambda d: d["measurements"]["members"].pop(),
            lambda d: d["measurements"]["members"][0].update(size_bytes=0),
            lambda d: d["measurements"]["compared_artifact"].update(artifact_id=0),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/reference-comparison-2026-12-26.json",
                change,
            )

    def test_article_metadata_does_not_change_the_transfer_denominator(self):
        report = self.check(self.receipts)
        fixed = report["coverage"]["fixed_sources"]
        self.assertEqual(
            (fixed["article_media_declared"], fixed["article_media_unqualified"]), (47, 36)
        )
        self.assertEqual(sum(r["verified_files"] for r in fixed["sources"]), 255)
        self.assertEqual(
            sum("non_image_media" in r["article_listing"] for r in fixed["sources"]), 12
        )
        self.assertFalse(fixed["complete"])
        self.assertTrue(
            all(
                r["expected_files"] is None
                for r in fixed["sources"]
                if r["source_id"] != "PXD016503"
            )
        )

        def outside(d):
            return next(
                item
                for item in d["records"]
                if not item["previously_qualified"] and "extensions" in item
            )

        def inflate(d):
            item = outside(d)
            item.update(
                non_image_media=500,
                unqualified_media_count=500,
                extensions={".docx": 500},
                md5_declared=500,
                media_count=500 + item["image_files_excluded"],
            )

        for change in (
            lambda d: outside(d).update(status="no_article_identifier_in_catalogue"),
            lambda d: outside(d).update(non_image_media=500, unqualified_media_count=500),
            lambda d: outside(d)["extensions"].update({".png": 1}),
            lambda d: outside(d).update(extensions=[]),
            lambda d: outside(d).update(extensions={".zip": True}),
            lambda d: outside(d).update(extensions={".xlsx": 444}),
            lambda d: outside(d).update(media_count=0),
            lambda d: outside(d).update(image_files_excluded=-1),
            lambda d: outside(d).update(article_version="wrong"),
            lambda d: outside(d).update(doi="wrong"),
            lambda d: outside(d).update(md5_declared=0),
            lambda d: next(r for r in d["records"] if "doi_metadata_url" in r).update(
                media_count=0
            ),
            inflate,
            lambda d: d.update(complete_source_inventory=True),
            lambda d: d.update(attachment_downloads=False),
            lambda d: d["records"].pop(),
            lambda d: d["records"][0].update(previously_qualified=True),
            lambda d: d["records"][0].update(unqualified_media_count=10),
            lambda d: d["records"][0].update(non_image_media=True),
            lambda d: d["records"][0].update(registered_source_paths_and_sizes_matched=0),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/article-listings-2026-12-25.json",
                change,
            )

    def test_storage_completion_is_per_edition_and_never_changes_scientific_pins(self):
        coverage = self.check(self.receipts)["coverage"]
        storage = coverage["cpic_storage"]
        self.assertTrue(storage["complete"])
        self.assertFalse(storage["scientific_admission"])
        self.assertEqual((storage["verified"], storage["declared"]), (32, 32))
        for snapshot in coverage["cpic"].values():
            self.assertEqual(snapshot["held_ids"], [1405723])
            self.assertEqual(snapshot["selected"], 15)
            self.assertEqual(
                storage["editions"][snapshot["edition"]], {"verified": 16, "declared": 16}
            )
        pair = copy.deepcopy(self.receipts)
        row = next(o for o in pair[1]["releases"] if o["release_id"] == storage["release_id"])
        row["remote_objects"][0]["observed_hash"] = "a" * 64
        report = self.check(pair)
        self.assertFalse(report["bronze"]["transfer_complete"])
        held = report["coverage"]["cpic_storage"]
        self.assertFalse(held["complete"])
        self.assertEqual(held["verified"], 30)
        self.assertEqual(report["coverage"]["outstanding"]["cpic_storage_outstanding"], 2)
        self.assertEqual(report["coverage"]["cpic"], coverage["cpic"])
        for change in (
            lambda d: d.update(scientific_admission=True),
            lambda d: d.update(published_by_qualification=True),
            lambda d: d["files"].pop(),
            lambda d: d["files"][0].update(edition=d["files"][1]["edition"]),
            lambda d: d["files"][0].update(embedded_assets=True),
            lambda d: d["files"][1].update(sha256="f" * 64),
            lambda d: d["files"][0].update(url=d["files"][1]["url"]),
            lambda d: d["provider_record"].update(id=1405722),
        ):
            self.check_crosswalk_failure(
                "research/qualification/bronze-backup-reconciliation-2026-12-19/cpic-storage-2026-12-25.json",
                change,
            )
        for change in (
            lambda d: d["external_snapshots"]["cpic_corpus"]["storage_supplement"].update(
                scientific_acceptance=True
            ),
            lambda d: d["external_snapshots"]["cpic_corpus"].pop("storage_supplement"),
            lambda d: d["external_snapshots"]["cpic_corpus"]["storage_supplement"][
                "evidence"
            ].update(sha256="a" * 64),
        ):
            self.check_crosswalk_failure(archive.inventory_registry.INVENTORY_PATH, change)

    def test_archive_batch_readback_keeps_independent_successes_and_unknown_totals(self):
        def targeted(pair):
            return archive.reconcile(self.plan, SOURCE, *pair, archive_only=True)

        ids = set(archive.external.HOSTED_MANIFESTS)
        receipts = copy.deepcopy(self.receipts)
        for doc in receipts:
            doc["releases"] = [r for r in doc["releases"] if r["release_id"] in ids]
        result = targeted(receipts)
        self.assertEqual(result["verification_scope"], "reviewed_archive_batch")
        self.assertEqual(result["registered"], 21)
        self.assertEqual(result["verified_releases"], 21)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["plan_sha256"], self.plan.sha256)
        self.assertTrue(result["bronze"]["transfer_complete"])
        self.assertFalse(result["whole_archive_complete"])
        self.assertNotIn("core", result["coverage"])
        fixed = result["coverage"]["fixed_sources"]
        self.assertTrue(fixed["qualified_transfers_complete"])
        self.assertEqual(fixed["register_sources_checked"], 18)
        self.assertFalse(fixed["complete"])
        self.assertEqual(sum(r["verified_files"] for r in fixed["sources"]), 255)
        self.assertEqual(
            sum(r["status"] == "partially_archived" for r in fixed["sources"]),
            8,
        )
        self.assertEqual(
            sum(r["status"] == "fully_archived" for r in fixed["sources"]), int(self.pxd_complete)
        )
        self.assertEqual(sum(r["status"] == "rights_hold" for r in fixed["sources"]), 1)
        self.assertEqual(sum(r["status"] == "inventory_pending" for r in fixed["sources"]), 9)
        self.assertEqual(targeted(self.receipts)["status"], "held")
        self.assertEqual(self.check(receipts)["status"], "held")
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            archive.summary(result)
        self.assertIn("Scope limited", stream.getvalue())
        self.assertIn("Article attachments matched to provider checksums 4.", stream.getvalue())
        self.assertIn("Selected 244, with 244 verified on the Hub.", stream.getvalue())
        self.assertNotIn("Core selections", stream.getvalue())
        for side in [0, 1]:
            for failure in ("missing", "duplicate", "unavailable", "failed", "wrong"):
                pair = copy.deepcopy(receipts)
                entries = pair[side]["releases"]
                if failure == "missing":
                    entries.pop()
                elif failure == "duplicate":
                    entries.append(entries[-1])
                elif failure == "wrong":
                    entries[-1]["manifest_sha256"] = "f" * 64
                else:
                    entries[-1]["status"] = failure
                held = targeted(pair)
                self.assertEqual(held["status"], "held")
                self.assertEqual(held["verified_releases"], 20)
                self.assertFalse(held["bronze"]["transfer_complete"])
                short = held["coverage"]["fixed_sources"]
                self.assertFalse(short["qualified_transfers_complete"])
                self.assertTrue(any(r["status"] == "transfer_failed" for r in short["sources"]))
                self.assertTrue(any(r["verified_files"] for r in short["sources"]))
        self.assertTrue(targeted(receipts)["bronze"]["transfer_complete"])

    def test_archive_workflow_never_expands_an_empty_selection_or_runs_consumers(self):
        workflow = (archive.ROOT / ".github/workflows/publish-hf.yml").read_text()
        before, other = workflow.split("\n  hosted-pipeline:\n")
        job = other.split("\n  hosted-v01:\n")[0]
        self.assertIn("options: [hosted-pipeline, hosted-archive,", before)
        self.assertIn(
            "inputs.target == 'hosted-archive'", before.split("  catalogue-discovery:")[0]
        )
        self.assertNotIn("hosted-archive", before.split("  catalogue-discovery:")[1])
        self.assertIn(
            "github.event_name == 'workflow_dispatch' && (inputs.target == 'hosted-pipeline' || inputs.target == 'hosted-archive')",
            job,
        )
        self.assertIn("envenomation_archive.py", job)
        self.assertIn("--hosted-releases", job)
        self.assertIn('--scope "$BRONZE_SCOPE"', job)
        self.assertIn("--discard-verified-source-cache", job)
        self.assertEqual(
            job.count("ARCHIVE_RELEASES: ${{ steps.environment.outputs.releases }}"), 2
        )
        self.assertEqual(job.count("flags=$(jq -er"), 2)
        self.assertEqual(job.count('mapfile -t selection <<< "$flags"'), 2)
        self.assertEqual(job.count('test "$BRONZE_SCOPE" = registered'), 2)
        self.assertEqual(job.count("inputs.target != 'hosted-archive'"), 5)
        for command in ("publish-inputs", "inventory-inputs"):
            self.assertIn("pipeline.py " + command + ' "$' + '{selection[@]}"', job)
        for step in ("receive", "analysis", "outputs"):
            block = job.split("id: " + step + "\n")[1].split("      - name:")[0]
            self.assertIn("inputs.target != 'hosted-archive'", block)

    @unittest.skipUnless(
        shutil.which("bash") and shutil.which("awk") and shutil.which("tee"), "POSIX tools"
    )
    def test_publisher_log_keeps_only_totals_and_preserves_failure(self):
        workflow = (archive.ROOT / ".github/workflows/publish-hf.yml").read_text()
        step = workflow.split("id: bronze\n")[1].split("id: bronze_artifact")[0]
        capture = 'tee -a "$GITHUB_STEP_SUMMARY" |'
        selection = (
            "awk '/^[*][*](Scope limited|Registered transfers) / || /^Newly published / "
            "|| /^Actions step outcomes / "
            r"|| /^\[Inventory revision /'"
        )
        self.assertIn("set -euo pipefail", step)
        self.assertIn(' --run-attempt "$GITHUB_RUN_ATTEMPT" |', step)
        self.assertEqual(step.count(capture), 1)
        self.assertEqual(step.split(capture)[1].strip().splitlines()[0].strip(), selection)
        totals = "**Registered transfers held** — 1/2 releases"
        counts = "Newly published 0 · Already present 1 · Pinned reuse 0."
        revision = "[Inventory revision fixture](example)"
        limited = "**Scope limited to the reviewed preservation batch.**"
        steps = "Actions step outcomes — acquisition failure · inventory success."
        body = [steps, totals, "- Held release fixture", counts, revision, "unrelated details"]
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / "summary"
            for code, prefix in ((0, []), (0, [limited]), (1, []), (1, [limited])):
                target.write_text("earlier summary\n")
                result = subprocess.run(
                    [
                        "bash",
                        "-c",
                        'set -euo pipefail; (cat; exit "$1") | ' + capture + " " + selection,
                        "fixture",
                        str(code),
                    ],
                    input="\n".join(prefix + body) + "\n",
                    capture_output=True,
                    text=True,
                    env={"PATH": os.environ["PATH"], "GITHUB_STEP_SUMMARY": str(target)},
                    check=False,
                    timeout=10,
                )
                self.assertEqual(result.returncode, code)
                self.assertEqual(
                    result.stdout.splitlines(), [*prefix, steps, totals, counts, revision]
                )
                self.assertEqual(
                    target.read_text().splitlines(), ["earlier summary", *prefix, *body]
                )

    def test_publisher_preserves_early_receipt_and_fails_on_bad_evidence(self):
        workflow = (archive.ROOT / ".github/workflows/publish-hf.yml").read_text()
        lane = workflow.split("\n  hosted-pipeline:\n")[1].split("\n  hosted-v01:\n")[0]
        before, after = lane.split("id: bronze\n")
        self.assertIn("id: inventory", before)
        early, rest = after.split("id: receive")
        self.assertIn("if: always() && steps.environment.outcome == 'success'", early)
        self.assertIn("scripts/bronze_reconcile.py", early)
        self.assertIn("ACQUISITION_OUTCOME: ${{ steps.inputs.outcome }}", early)
        self.assertIn("INVENTORY_OUTCOME: ${{ steps.inventory.outcome }}", early)
        self.assertIn('--step-outcomes "$ACQUISITION_OUTCOME" "$INVENTORY_OUTCOME"', early)
        self.assertIn("steps.inputs.outcome == 'failure'", rest)
        self.assertIn(' --run-attempt "$GITHUB_RUN_ATTEMPT"', early)
        self.assertIn('"$GITHUB_STEP_SUMMARY"', early)
        self.assertNotIn("GH_TOKEN", early)
        self.assertNotIn("HF_OIDC_RESOURCE", early)
        self.assertIn(
            "bronze-reconciliation-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}",
            early,
        )
        self.assertIn("retention-days: 90", early)
        self.assertIn("if-no-files-found: error", early)
        self.assertEqual(
            [x.split("/receipts/")[1] for x in early.splitlines() if "/receipts/" in x],
            ["bronze-reconciliation.json", "input-publication.json", "inventory.json"],
        )
        reconcile, upload = early.split("id: bronze_artifact")
        for step in (reconcile, upload):
            self.assertIn("continue-on-error: true", step)
            self.assertIn("if: always() && steps.environment.outcome == 'success'", step)
        self.assertIn("steps.bronze.outcome != 'success'", rest)
        self.assertIn("steps.bronze_artifact.outcome != 'success'", rest)

    def test_cli_summary_and_failure_receipts(self):
        with (
            tempfile.TemporaryDirectory() as work,
            contextlib.redirect_stdout(io.StringIO()) as log,
            patch.object(pipeline, "assert_checkout") as checkout,
            patch.object(archive, "check_tracked") as tracked,
        ):
            directory = Path(work)
            args = [
                "--source-revision",
                SOURCE,
                "--receipts",
                work,
                "--run-id",
                "42",
                "--run-attempt",
                "2",
            ]
            result = directory / "bronze-reconciliation.json"
            with contextlib.redirect_stderr(io.StringIO()):
                for invalid in (["success"], ["held", "success"], ["success", "failed"]):
                    with self.assertRaises(SystemExit) as error:
                        archive.main([*args, "--step-outcomes", *invalid])
                    self.assertEqual(error.exception.code, 2)
            self.assertFalse(result.exists())
            self.assertEqual(archive.main([*args, "--step-outcomes", "cancelled", "skipped"]), 1)
            missing = json.loads(result.read_bytes())
            self.assertEqual(missing["status"], "held")
            self.assertEqual(
                missing["step_outcomes"], {"acquisition": "cancelled", "inventory": "skipped"}
            )
            self.assertIn("acquisition cancelled · inventory skipped", log.getvalue())
            self.assertEqual(archive.main([*args, "--step-outcomes", "success", "success"]), 1)
            self.assertEqual(json.loads(result.read_bytes())["status"], "held")
            self.assertEqual(archive.main(args), 1)
            self.assertEqual(json.loads(result.read_bytes())["status"], "held")
            for filename, record in zip(
                ("input-publication", "inventory"), self.receipts, strict=True
            ):
                archive.pub.write_receipt(directory / (filename + ".json"), record)
            self.assertEqual(archive.main(args), 0)
            self.assertIn(f"{self.total}/{self.total}", log.getvalue())
            self.assertIn(f"{archive.pub.HUB_REPOSITORY}/tree/{HEAD}", log.getvalue())
            self.assertEqual(json.loads(result.read_bytes())["inventory_revision"], HEAD)
            body = json.loads(result.read_bytes())
            self.assertEqual((body["run_id"], body["run_attempt"]), (42, 2))
            self.assertEqual(body["record_type"], "bronze_reconciliation")
            self.assertNotIn("step_outcomes", body)
            # A later failure cannot undo a verified transfer. The workflow still fails.
            self.assertEqual(archive.main([*args, "--step-outcomes", "failure", "success"]), 0)
            mixed = json.loads(result.read_bytes())
            self.assertEqual(
                mixed.pop("step_outcomes"), {"acquisition": "failure", "inventory": "success"}
            )
            self.assertEqual(mixed, body)
            self.assertIn("acquisition failure · inventory success", log.getvalue())
            self.assertIn("incomplete", log.getvalue())
            self.assertIn("pinned objects", log.getvalue())
            self.assertIn("held", log.getvalue())
            checkout.assert_called_with(self.plan, SOURCE)
            self.assertEqual(archive.main([*args, "--scope", "archive"]), 1)
            self.assertEqual(
                json.loads(result.read_bytes())["verification_scope"], "reviewed_archive_batch"
            )
            tracked.assert_called()
            self.assertEqual(archive.main([*args[:-1], "0"]), 1)
            self.assertNotIn("source_revision", json.loads(result.read_bytes()))
            tracked.side_effect = ValueError("private error detail")
            self.assertEqual(archive.main(args), 1)
            self.assertNotIn("private error detail", result.read_text() + log.getvalue())
            tracked.side_effect = None
            with patch.object(archive, "source_coverage", side_effect=ValueError("discarded")):
                self.assertEqual(archive.main(args), 1)
            self.assertIn("source registers", log.getvalue())
            self.assertEqual(json.loads(result.read_bytes())["registered_status"], "verified")
            inventory = copy.deepcopy(self.receipts[1])
            inventory["releases"].pop()
            archive.pub.write_receipt(directory / "inventory.json", inventory)
            self.assertEqual(archive.main(args), 1)
            self.assertIn("Held release", log.getvalue())
            self.assertEqual(json.loads(result.read_bytes())["status"], "held")


if __name__ == "__main__":
    unittest.main()
