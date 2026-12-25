"""Simulate hosted receipts from the current immutable registrations, with no Hub client."""

from __future__ import annotations

import contextlib
import copy
import io
import json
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

    def check(self, pair):
        return archive.reconcile(self.plan, SOURCE, *pair)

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
        self.assertTrue(coverage["releases_outside_disposition_index"])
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
        self.assertFalse(coverage["whole_archive_complete"])
        rows = coverage["fixed_sources"]["sources"]
        partial = [r for r in rows if r["status"] == "partially_archived"]
        self.assertTrue(partial)
        self.assertTrue(all(r["expected_files"] is None for r in partial))
        self.assertTrue(all(r["verified_files"] > 0 for r in partial))
        with patch.object(archive.external, "read_coverage", return_value=([], [])):
            self.assertEqual(self.check(self.receipts)["status"], "held")

    def test_publisher_preserves_early_receipt_and_fails_on_bad_evidence(self):
        workflow = (archive.ROOT / ".github/workflows/publish-hf.yml").read_text()
        lane = workflow.split("\n  hosted-pipeline:\n")[1].split("\n  hosted-v01:\n")[0]
        before, after = lane.split("id: bronze\n")
        self.assertIn("id: inventory", before)
        early, rest = after.split("id: receive")
        self.assertIn("if: always() && steps.environment.outcome == 'success'", early)
        self.assertIn("scripts/bronze_reconcile.py", early)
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
            self.assertIn("incomplete", log.getvalue())
            self.assertIn("pinned objects", log.getvalue())
            self.assertIn("held", log.getvalue())
            checkout.assert_called_with(self.plan, SOURCE)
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
