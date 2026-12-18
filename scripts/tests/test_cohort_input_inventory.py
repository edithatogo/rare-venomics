"""Invented mixed-release fixtures exercise the unchanged Hub validators."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_input_inventory as inventory

transport = inventory.transport
pub = inventory.pub
SOURCE = "a" * 40
HUB_REVISION = "b" * 40
PUBLICATION_SOURCE = "c" * 40
ACCESSIONS = ("GSE97362", "GSE116300", "GSE218186")
UNSELECTED = "GSE104812"


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


class FakeHub:
    """Only immutable path metadata and bounded public control readbacks."""

    def __init__(self, cache, payloads, source_paths):
        self.cache = cache
        self.source_paths = set(source_paths)
        self.rows = {}
        self.content = {}
        self.queries = []
        self.readbacks = []
        self.duplicates = set()
        self.http_failure = None
        for payload in payloads:
            row = {
                "path": payload.path_in_repo,
                "size": payload.size_bytes,
                "oid": payload.git_blob_sha1 or "d" * 40,
            }
            if payload.path_in_repo in self.source_paths:
                row["lfs"] = {
                    "oid": payload.sha256,
                    "size": payload.size_bytes,
                    "pointerSize": 132,
                }
            else:
                data = payload.content
                self.content[payload.path_in_repo] = (
                    data if isinstance(data, bytes) else data.read_bytes()
                )
            self.rows[payload.path_in_repo] = row

    def get_paths_info(self, repo_id, paths, *, revision, repo_type):
        assert repo_id == pub.HUB_REPOSITORY and repo_type == "dataset"
        assert revision == HUB_REVISION
        self.queries.append((revision, tuple(paths)))
        if self.http_failure in paths:
            error = HTTPError("https://example.invalid/control", 503, "invented", None, None)
            error.close()
            raise error
        result = []
        for path in paths:
            if path in self.rows:
                result.append(inventory.RepoFile(**self.rows[path]))
                if path in self.duplicates:
                    result.append(inventory.RepoFile(**self.rows[path]))
        return result

    def download(self, repo_id, path, revision):
        assert repo_id == pub.HUB_REPOSITORY and revision == HUB_REVISION
        assert path not in self.source_paths, "source payload acquisition is forbidden"
        self.readbacks.append(path)
        self.cache.mkdir(exist_ok=True)
        target = self.cache / transport.digest(path.encode())
        target.write_bytes(self.content[path])
        return target

    def replace_control(self, path, data):
        payload = pub.bytes_payload(path, data)
        self.content[path] = data
        self.rows[path] = {
            "path": path,
            "size": payload.size_bytes,
            "oid": payload.git_blob_sha1,
        }


class CohortInputInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.manifest_path = "research/releases/mixed/manifest.json"
        self.plan_path = self.root / inventory.PLAN
        self.manifest = {
            "schema_version": 1,
            "repo_id": pub.HUB_REPOSITORY,
            "release_id": "mixed",
            "source_repository": pub.REPOSITORY,
            "objects": [],
        }
        self.paths = {}
        for accession in (*ACCESSIONS, UNSELECTED):
            data = f"Invented archive identity for {accession}; not an actual tar.\n".encode()
            path = f"bronze/geo/{accession}/{accession}_RAW.tar"
            self.paths[accession] = path
            self.manifest["objects"].append(
                {
                    "kind": "source_archive",
                    "accession": accession,
                    "cache_path": f"{accession}_RAW.tar",
                    "source_url": (
                        f"https://ftp.ncbi.nlm.nih.gov/geo/series/{accession[:-3]}nnn/"
                        f"{accession}/suppl/{accession}_RAW.tar"
                    ),
                    "path_in_repo": path,
                    "size_bytes": len(data),
                    "sha256": transport.digest(data),
                    "redistribution_basis": "Invented offline regression fixture",
                }
            )
        for name in ("NOTICE.md", "input-record.json"):
            relative = f"research/releases/mixed/{name}"
            data = f"Invented shared control {name}.\n".encode()
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.manifest["objects"].append(
                {
                    "kind": "metadata",
                    "source_path": relative,
                    "path_in_repo": f"releases/mixed/{name}",
                    "size_bytes": len(data),
                    "sha256": transport.digest(data),
                    "redistribution_basis": "Invented offline regression fixture",
                }
            )
        self.config = {
            "schema_version": 1,
            "dataset_repo_id": pub.HUB_REPOSITORY,
            "experiment_id": "cohort-inventory-fixture",
            "input_releases": [
                {
                    "id": "mixed",
                    "manifest": self.manifest_path,
                    "manifest_sha256": "0" * 64,
                    "mode": "publish",
                    "consumer_stages": ["E0"],
                }
            ],
        }
        self.cohorts = dict.fromkeys(ACCESSIONS, "mixed")
        self.sync()
        self.checkout = self.enterContext(patch.object(transport, "assert_checkout"))
        self.enterContext(patch.object(pub, "public_download", side_effect=self.download))
        self.reset_hub()

    def sync(self):
        raw = encoded(self.manifest)
        (self.root / self.manifest_path).write_bytes(raw)
        self.config["input_releases"][0]["manifest_sha256"] = transport.digest(raw)
        self.plan_path.parent.mkdir(parents=True, exist_ok=True)
        self.plan_path.write_bytes(encoded(self.config))
        self.plan = transport.read_plan(self.root, inventory.PLAN)
        self.release = self.plan.releases[0]
        self.expected = transport.expectations(self.plan, self.release, self.root / "unused")
        self.payloads = pub.release_payloads(
            self.release.manifest,
            self.release.content,
            self.expected[:-1],
            PUBLICATION_SOURCE,
        )

    def reset_hub(self):
        self.hub = FakeHub(self.root / "cache", self.payloads, self.paths.values())

    def download(self, *args):
        return self.hub.download(*args)

    def inspect(self, cohorts=None):
        return inventory.inspect_cohorts(
            self.root,
            HUB_REVISION,
            self.cohorts if cohorts is None else cohorts,
            source_revision=SOURCE,
            api=self.hub,
        )

    def verify(self, records, **changes):
        arguments = {
            "root": self.root,
            "hub_revision": HUB_REVISION,
            "cohort_releases": self.cohorts,
            "records": records,
            "source_revision": SOURCE,
        }
        return inventory.verify_receipts(**{**arguments, **changes})

    def test_complete_release_preserves_full_provenance_and_scoped_success(self):
        original = transport.inspect_input(self.hub, self.plan, self.release, HUB_REVISION, SOURCE)
        self.assertEqual(original["status"], "remote_verified")
        self.hub.queries.clear()
        records = self.inspect()
        calls_before_offline_parse = len(self.hub.queries)
        parsed = self.verify(records)
        self.assertEqual(len(self.hub.queries), calls_before_offline_parse)
        self.assertEqual(set(parsed), set(ACCESSIONS))
        for accession, record in parsed.items():
            self.assertEqual(record["status"], "cohort_verified")
            self.assertFalse(record["scientific_admission"])
            self.assertFalse(record["publication_enabled"])
            self.assertEqual(record["record_type"], "verified_pipeline_cohort_input")
            self.assertEqual(
                [obj["path_in_repo"] for obj in record["objects"]], [self.paths[accession]]
            )
            original_provenance = json.loads(record["provenance"]["content"])
            self.assertEqual(original_provenance["objects"], inventory.pins(self.expected))
            self.assertEqual(original_provenance["source_revision"], PUBLICATION_SOURCE)
        for path in self.paths.values():
            queries = sum(path in paths for _, paths in self.hub.queries)
            self.assertEqual(queries, 0 if path == self.paths[UNSELECTED] else 1)
        self.assertFalse(set(self.hub.readbacks) & set(self.paths.values()))
        self.assertGreaterEqual(self.checkout.call_count, 3)

    def test_optional_missing_or_wrong_hash_does_not_block_required_archives(self):
        optional = self.paths["GSE218186"]
        for fault in ("missing", "hash"):
            with self.subTest(fault=fault):
                self.reset_hub()
                if fault == "missing":
                    del self.hub.rows[optional]
                else:
                    self.hub.rows[optional]["lfs"]["oid"] = "0" * 64
                with self.assertRaises(pub.ReleaseError):
                    transport.inspect_input(self.hub, self.plan, self.release, HUB_REVISION, SOURCE)
                records = self.verify(self.inspect())
                for accession in ACCESSIONS[:2]:
                    self.assertEqual(records[accession]["status"], "cohort_verified")
                self.assertEqual(records["GSE218186"]["status"], "held")
                self.assertEqual(
                    records["GSE218186"]["reason"], "cohort_payload_verification_failed"
                )
                self.assertNotIn("remote_objects", records["GSE218186"])

    def test_unselected_missing_archive_is_not_inspected_but_remains_in_provenance(self):
        del self.hub.rows[self.paths[UNSELECTED]]
        records = self.inspect()
        self.assertTrue(all(row["status"] == "cohort_verified" for row in records))
        self.assertTrue(all(self.paths[UNSELECTED] not in paths for _, paths in self.hub.queries))
        self.assertIn(self.paths[UNSELECTED], records[0]["provenance"]["content"])

    def test_required_payload_failure_stays_local_and_never_acquires_source_bytes(self):
        path = self.paths["GSE97362"]
        for fault in ("missing", "size", "lfs_size", "hash", "ordinary", "duplicate"):
            with self.subTest(fault=fault):
                self.reset_hub()
                if fault == "missing":
                    del self.hub.rows[path]
                elif fault == "size":
                    self.hub.rows[path]["size"] += 1
                elif fault == "lfs_size":
                    self.hub.rows[path]["lfs"]["size"] += 1
                elif fault == "hash":
                    self.hub.rows[path]["lfs"]["oid"] = "0" * 64
                elif fault == "ordinary":
                    del self.hub.rows[path]["lfs"]
                else:
                    self.hub.duplicates.add(path)
                parsed = self.verify(self.inspect())
                self.assertEqual(parsed["GSE97362"]["status"], "held")
                self.assertEqual(parsed["GSE116300"]["status"], "cohort_verified")
                self.assertFalse(set(self.hub.readbacks) & set(self.paths.values()))

    def test_each_shared_control_missing_or_corrupt_holds_every_cohort(self):
        for path in (
            "releases/mixed/NOTICE.md",
            "releases/mixed/input-record.json",
            "releases/mixed/manifest.json",
            "releases/mixed/provenance.json",
        ):
            for fault in ("missing", "corrupt"):
                with self.subTest(path=path, fault=fault):
                    self.reset_hub()
                    if fault == "missing":
                        del self.hub.rows[path]
                    else:
                        self.hub.replace_control(path, b"{}\n")
                    parsed = self.verify(self.inspect())
                    self.assertTrue(all(row["status"] == "held" for row in parsed.values()))
                    self.assertTrue(
                        all(
                            row["reason"] == "shared_input_control_failed"
                            for row in parsed.values()
                        )
                    )
                    self.assertFalse(
                        any(set(paths) & set(self.paths.values()) for _, paths in self.hub.queries)
                    )

    def test_shared_and_payload_http_failures_retain_status_and_scope(self):
        for path, all_held in (
            ("releases/mixed/provenance.json", True),
            (self.paths["GSE218186"], False),
        ):
            with self.subTest(path=path):
                self.reset_hub()
                self.hub.http_failure = path
                parsed = self.verify(self.inspect())
                optional = parsed["GSE218186"]
                self.assertEqual(optional["http_status"], 503)
                self.assertEqual(optional["failure_type"], "HTTPError")
                self.assertEqual(parsed["GSE97362"]["status"] == "held", all_held)

    def test_full_provenance_binding_cannot_omit_unselected_payload(self):
        path = "releases/mixed/provenance.json"
        provenance = json.loads(self.hub.content[path])
        provenance["objects"] = [
            row for row in provenance["objects"] if row["path_in_repo"] != self.paths[UNSELECTED]
        ]
        self.hub.replace_control(path, encoded(provenance))
        self.assertTrue(all(row["status"] == "held" for row in self.inspect()))

    def test_default_client_is_anonymous_and_source_is_checked_after_reads(self):
        with patch.object(inventory, "HfApi", return_value=self.hub) as factory:
            records = inventory.inspect_cohorts(
                self.root, HUB_REVISION, self.cohorts, source_revision=SOURCE
            )
        factory.assert_called_once_with(token=False)
        self.assertEqual(len(records), 3)
        with (
            patch.object(
                transport, "assert_checkout", side_effect=[None, pub.ReleaseError("source drift")]
            ),
            self.assertRaisesRegex(pub.ReleaseError, "source drift"),
        ):
            self.inspect()

    def test_reuse_revision_must_match_the_explicit_immutable_revision(self):
        self.config["input_releases"][0].update(mode="reuse", revision=HUB_REVISION)
        self.sync()
        self.reset_hub()
        self.assertTrue(all(row["status"] == "cohort_verified" for row in self.inspect()))
        self.config["input_releases"][0]["revision"] = "e" * 40
        self.sync()
        with self.assertRaisesRegex(pub.ReleaseError, "reuse revision"):
            self.inspect()

    def test_invalid_selections_and_source_pins_fail_before_hub_reads(self):
        for cohorts in ({}, {"bad": "mixed"}, {"GSE97362": "unregistered"}, {"GSE999": "mixed"}):
            with self.subTest(cohorts=cohorts), self.assertRaises(pub.ReleaseError):
                self.inspect(cohorts)
        for revision in ("main", "b" * 39):
            with self.subTest(revision=revision), self.assertRaises(pub.ReleaseError):
                inventory.inspect_cohorts(
                    self.root, revision, self.cohorts, source_revision=SOURCE, api=self.hub
                )
        with patch.object(transport, "assert_checkout", side_effect=pub.ReleaseError("source")):
            with self.assertRaises(pub.ReleaseError):
                self.inspect()
        self.assertEqual(self.hub.queries, [])

    def test_tampered_base_bindings_and_inventory_membership_are_rejected(self):
        records = self.inspect()
        changes = (
            {"schema_version": True},
            {"record_type": "verified_pipeline_input"},
            {"dataset_repo_id": "other/repo"},
            {"source_revision": "e" * 40},
            {"plan_sha256": "e" * 64},
            {"hub_revision": "e" * 40},
            {"source_manifest": {"path": self.manifest_path, "sha256": "e" * 64}},
            {"release_id": "other"},
            {"objects": []},
            {"shared_objects": []},
            {"scientific_admission": True},
            {"publication_enabled": True},
            {"unexpected": True},
            {"status": "remote_verified"},
        )
        for change in changes:
            with self.subTest(change=change), self.assertRaises(pub.ReleaseError):
                altered = copy.deepcopy(records)
                altered[0].update(change)
                self.verify(altered)
        for changed in (
            records[:-1],
            records + [records[0]],
            [{**records[0], "accession": "GSE0"}],
        ):
            with self.subTest(records=changed), self.assertRaises(pub.ReleaseError):
                self.verify(changed)
        with self.assertRaises(pub.ReleaseError):
            self.verify(records, source_revision="f" * 40)
        with self.assertRaises(pub.ReleaseError):
            self.verify(records, hub_revision="f" * 40)

    def test_observed_paths_hashes_sizes_and_methods_are_checked(self):
        records = self.inspect()
        for key in ("remote_objects", "shared_remote_objects"):
            for change in (
                {"path_in_repo": "unexpected"},
                {"size_bytes": True},
                {"local_sha256": "e" * 64},
                {"observed_hash": "e" * 64},
                {"status": "started"},
                {"verification_method": "claimed"},
                {"unexpected": True},
            ):
                with self.subTest(key=key, change=change), self.assertRaises(pub.ReleaseError):
                    altered = copy.deepcopy(records)
                    altered[0][key][0].update(change)
                    self.verify(altered)
            for replacement in ([], records[0][key] * 2):
                with (
                    self.subTest(key=key, replacement=replacement),
                    self.assertRaises(pub.ReleaseError),
                ):
                    altered = copy.deepcopy(records)
                    altered[0][key] = replacement
                    self.verify(altered)
        altered = copy.deepcopy(records)
        altered[0]["remote_objects"][0]["verification_method"] = "download_sha256"
        with self.assertRaisesRegex(pub.ReleaseError, "payload download"):
            self.verify(altered)

    def test_provenance_bytes_and_full_source_binding_are_checked_when_consumed(self):
        records = self.inspect()
        for change in (
            {"schema_version": True},
            {"source_repository": "other"},
            {"release_id": "other"},
            {"manifest_sha256": "e" * 64},
            {"objects": []},
            {"source_revision": "main"},
            {"source_commit_url": "https://example.invalid/other"},
            {"publisher_sha256": None},
        ):
            with self.subTest(change=change), self.assertRaises(pub.ReleaseError):
                altered = copy.deepcopy(records)
                row = altered[0]
                original = json.loads(row["provenance"]["content"])
                original.update(change)
                content = encoded(original)
                payload = pub.bytes_payload("releases/mixed/provenance.json", content)
                row["provenance"] = {**inventory.pins([payload])[0], "content": content.decode()}
                row["shared_remote_objects"][-1].update(
                    size_bytes=payload.size_bytes,
                    local_sha256=payload.sha256,
                    observed_hash=payload.sha256,
                )
                self.verify(altered)
        for provenance in (None, {}, {"content": "x" * (transport.MAX_RECORD + 1)}):
            with (
                self.subTest(provenance_type=type(provenance)),
                self.assertRaises(pub.ReleaseError),
            ):
                altered = copy.deepcopy(records)
                altered[0]["provenance"] = provenance
                self.verify(altered)
        altered = copy.deepcopy(records)
        altered[0]["provenance"]["content"] += " "
        with self.assertRaisesRegex(pub.ReleaseError, "provenance bytes"):
            self.verify(altered)

    def test_conflicting_shared_receipts_cannot_be_combined(self):
        records = self.inspect()
        original = json.loads(records[0]["provenance"]["content"])
        original["note"] = "Different retained serialization; still a valid record alone."
        content = encoded(original)
        payload = pub.bytes_payload("releases/mixed/provenance.json", content)
        records[0]["provenance"] = {**inventory.pins([payload])[0], "content": content.decode()}
        records[0]["shared_remote_objects"][-1].update(
            size_bytes=payload.size_bytes, local_sha256=payload.sha256, observed_hash=payload.sha256
        )
        with self.assertRaisesRegex(pub.ReleaseError, "disagree about shared controls"):
            self.verify(records)

    def test_held_records_cannot_carry_success_observations_or_unsafe_flags(self):
        del self.hub.rows[self.paths["GSE218186"]]
        records = self.inspect()
        index = next(i for i, row in enumerate(records) if row["status"] == "held")
        for change in (
            {"remote_objects": []},
            {"reason": "accepted"},
            {"failure_type": None},
            {"failure_type": "not an exception"},
            {"http_status": True},
            {"http_status": 99},
            {"http_status": 600},
            {"reason": "shared_input_control_failed"},
        ):
            with self.subTest(change=change), self.assertRaises(pub.ReleaseError):
                altered = copy.deepcopy(records)
                altered[index].update(change)
                self.verify(altered)

    def test_local_manifest_and_shared_file_drift_are_not_optional_failures(self):
        records = self.inspect()
        (self.root / self.manifest_path).write_text("{}\n")
        with self.assertRaisesRegex(pub.ReleaseError, "manifest changed"):
            self.verify(records)
        self.sync()
        (self.root / "research/releases/mixed/input-record.json").write_text("changed\n")
        with self.assertRaises(pub.ReleaseError):
            self.inspect()


if __name__ == "__main__":
    unittest.main()
