"""Offline transport regressions; Hub commits and HTTP are explicit test doubles."""

from __future__ import annotations

import copy
import errno
import hashlib
import importlib.util
import io
import json
import socket
import ssl
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from http.client import IncompleteRead
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch
from urllib.error import HTTPError, URLError

from httpx2 import Request, Response
from huggingface_hub.errors import HfHubHTTPError
from huggingface_hub.hf_api import RepoFile, RepoFolder

TOOL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOL_ROOT))
spec = importlib.util.spec_from_file_location("pipeline_transport", TOOL_ROOT / "pipeline.py")
transport = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = transport
spec.loader.exec_module(transport)
pub = transport.pub
SOURCE = "a" * 40


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


class Hub:
    """Immutable fake revisions with the same parent guard and blob identities."""

    def __init__(self, cache):
        self.cache = cache
        self.head = "1" * 40
        self.snapshots = {self.head: {}}
        self.calls = []
        self.reads = []
        self.downloads = []
        self.lfs = set()
        self.private = False
        self.corrupt_readback = False
        self.conflict = False

    def seed(self, values):
        self.snapshots[self.head].update(values)

    def seed_payloads(self, payloads):
        self.seed(
            {
                p.path_in_repo: p.content
                if isinstance(p.content, bytes)
                else p.content.read_bytes()
                for p in payloads
            }
        )

    def repo_info(self, *_args, **_kwargs):
        return SimpleNamespace(private=self.private, sha=self.head)

    def get_paths_info(self, repo_id, paths, *, revision, repo_type):
        assert repo_id == pub.HUB_REPOSITORY and repo_type == "dataset"
        self.reads.append(revision)
        files = self.snapshots[revision]
        result = []
        for name in paths:
            if name in files:
                data = files[name]
                row = {
                    "path": name,
                    "size": len(data),
                    "oid": pub.bytes_payload(name, data).git_blob_sha1,
                }
                if self.corrupt_readback and self.calls and revision == self.head:
                    row["oid"] = "0" * 40
                if name in self.lfs:
                    row["lfs"] = {
                        "oid": transport.digest(data),
                        "size": len(data),
                        "pointerSize": 132,
                    }
                result.append(RepoFile(**row))
            elif any(path.startswith(name + "/") for path in files):
                result.append(SimpleNamespace(path=name))
        return result

    def list_repo_tree(self, repo_id, *, path_in_repo, revision, repo_type, recursive):
        assert recursive
        return self.get_paths_info(
            repo_id,
            [p for p in self.snapshots[revision] if p.startswith(path_in_repo + "/")],
            revision=revision,
            repo_type=repo_type,
        )

    def create_commit(self, **kwargs):
        if self.conflict or kwargs["parent_commit"] != self.head:
            raise pub.ReleaseError("parent changed")
        assert kwargs["revision"] == "main" and kwargs["repo_type"] == "dataset"
        values = dict(self.snapshots[self.head])
        for operation in kwargs["operations"]:
            value = operation.path_or_fileobj
            values[operation.path_in_repo] = (
                value if isinstance(value, bytes) else Path(value).read_bytes()
            )
        self.calls.append(kwargs)
        self.head = f"{len(self.calls) + 1:040x}"
        self.snapshots[self.head] = values
        return SimpleNamespace(oid=self.head, commit_url="https://example.invalid/" + self.head)

    def download(self, repo_id, path, revision):
        assert repo_id == pub.HUB_REPOSITORY
        self.downloads.append((revision, path))
        target = self.cache / transport.digest((revision + path).encode())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.snapshots[revision][path])
        return target


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.root = self.work / "source"
        self.root.mkdir()
        self.cache = self.work / "sources"
        self.hub = Hub(self.work / "hub-cache")
        self.data = b"id\tvalue\na\t1\n"
        (self.root / "input.tsv").write_bytes(self.data)
        self.row = {
            "kind": "retained_artifact",
            "source_path": "input.tsv",
            "local_path": "native-named/summary.tsv",
            "path_in_repo": "bronze/test/input.tsv",
            "size_bytes": len(self.data),
            "sha256": transport.digest(self.data),
            "redistribution_basis": "Synthetic regression fixture",
        }
        self.manifest = {
            "schema_version": 1,
            "repo_id": pub.HUB_REPOSITORY,
            "release_id": "test",
            "objects": [self.row],
        }
        self.config = {
            "schema_version": 1,
            "dataset_repo_id": pub.HUB_REPOSITORY,
            "experiment_id": "test-experiment",
            "input_releases": [
                {
                    "id": "test",
                    "manifest": "manifest.json",
                    "manifest_sha256": "0" * 64,
                    "mode": "publish",
                    "consumer_stages": ["Receiving"],
                }
            ],
            "stages": [
                {"id": "Receiving", "input_release": "test", "adapter": "synthetic-receiving"}
            ],
        }
        self.sync()
        self.addCleanup(patch.stopall)
        patch.object(pub, "public_download", side_effect=self.hub.download).start()

    def sync(self):
        raw = encoded(self.manifest)
        (self.root / "manifest.json").write_bytes(raw)
        self.config["input_releases"][0]["manifest_sha256"] = transport.digest(raw)
        (self.root / "plan.json").write_bytes(encoded(self.config))
        self.plan = transport.read_plan(self.root, "plan.json")
        self.release = self.plan.releases[0]

    def payloads(self, source=SOURCE):
        return pub.prepare(
            self.release.manifest, self.release.content, self.root, self.cache, False, source
        )

    def publish(self, *, source=SOURCE, fetch=False, upload=True, receipt=None, discard=False):
        with patch.object(pub, "assert_source_checkout"):
            return transport.publish_input(
                self.hub,
                self.hub,
                self.plan,
                self.release,
                source,
                self.cache,
                fetch,
                upload,
                receipt,
                discard_verified_source_cache=discard,
            )

    def fetch_owned(self, path, obj):
        if path.exists():
            pub.verify_file(path, obj)
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.data)
        return True

    def inventory(self):
        return {
            "plan_sha256": self.plan.sha256,
            "releases": [
                transport.inspect_input(self.hub, self.plan, self.release, self.hub.head, SOURCE)
            ],
        }

    def external(self, *, zenodo=False):
        row = {k: v for k, v in self.row.items() if k not in {"kind", "source_path"}}
        row.update(kind="external_source", cache_path="external/input.tsv")
        if zenodo:
            row.update(
                source_url=pub.ZENODO_SOURCES[0],
                md5=hashlib.md5(self.data, usedforsecurity=False).hexdigest(),
            )
        else:
            row.update(
                source_url=pub.CPIC_PREFIX + "data.tsv",
                git_blob=pub.bytes_payload("input", self.data).git_blob_sha1,
            )
        self.manifest["objects"] = [row]
        self.sync()
        return row

    def test_registered_plan_and_manifests_fit_the_study_reader(self):
        import experiment_pipeline as consumer

        manifest = self.root / "manifest.json"
        config = self.root / "plan.json"
        for size in (consumer.MAX_JSON, consumer.MAX_JSON + 1):
            with self.subTest(manifest_size=size):
                raw = encoded(self.manifest).ljust(size)
                manifest.write_bytes(raw)
                self.config["input_releases"][0]["manifest_sha256"] = transport.digest(raw)
                config.write_bytes(encoded(self.config))
                if size == consumer.MAX_JSON:
                    self.assertEqual(
                        transport.read_plan(self.root, "plan.json").releases[0].content, raw
                    )
                else:
                    with self.assertRaises(pub.ReleaseError):
                        transport.read_plan(self.root, "plan.json")
        self.sync()
        raw = encoded(self.config).ljust(consumer.MAX_JSON)
        config.write_bytes(raw)
        self.assertEqual(transport.read_plan(self.root, "plan.json").content, raw)
        config.write_bytes(raw + b" ")
        with self.assertRaises(pub.ReleaseError):
            transport.read_plan(self.root, "plan.json")

    def test_new_input_provenance_cannot_exceed_the_readback_limit(self):
        build = pub.release_payloads

        def padded(*args):
            payloads = build(*args)
            last = payloads[-1]
            payloads[-1] = pub.bytes_payload(last.path_in_repo, last.content.ljust(size))
            return payloads

        with patch.object(pub, "release_payloads", side_effect=padded):
            size = transport.MAX_RECORD + 1
            with self.assertRaisesRegex(pub.ReleaseError, "provenance"):
                self.publish()
            self.assertEqual(self.hub.calls, [])
            size -= 1
            self.assertEqual(self.publish()["status"], "published_verified")
            self.assertEqual(self.publish()["status"], "already_published_verified")
        self.assertEqual(len(self.hub.calls), 1)

    def test_registered_plan_rejects_bad_identity_paths_pins_and_consumers(self):
        for change in (
            {"schema_version": True},
            {"dataset_repo_id": "other/repo"},
            {"experiment_id": "../escape"},
            {"input_releases": [dict(self.config["input_releases"][0], mode="arbitrary")]},
            {"input_releases": [dict(self.config["input_releases"][0], id="wrong")]},
            {"input_releases": [dict(self.config["input_releases"][0], consumer_stages=[1])]},
            {"input_releases": [dict(self.config["input_releases"][0], manifest_sha256="0" * 64)]},
            {"input_releases": self.config["input_releases"] * 2},
        ):
            (self.root / "plan.json").write_bytes(encoded({**self.config, **change}))
            with self.subTest(change=change), self.assertRaises(pub.ReleaseError):
                transport.read_plan(self.root, "plan.json")
        self.manifest["objects"].append({**self.row, "path_in_repo": "bronze/test/second.tsv"})
        with self.assertRaisesRegex(pub.ReleaseError, "duplicate local"):
            self.sync()

    def test_publication_never_infers_permission_from_an_omitted_mode_or_reuse_pin(self):
        entry = self.config["input_releases"][0]
        no_mode = {key: value for key, value in entry.items() if key != "mode"}
        for ambiguous in (
            no_mode,
            {**no_mode, "revision": self.hub.head},
            {**entry, "revision": self.hub.head},
        ):
            (self.root / "plan.json").write_bytes(
                encoded({**self.config, "input_releases": [ambiguous]})
            )
            with self.subTest(entry=ambiguous), self.assertRaises(pub.ReleaseError):
                transport.read_plan(self.root, "plan.json")

    def test_an_empty_plan_or_empty_reuse_pin_fails_before_any_hub_operation(self):
        reuse = dict(self.config["input_releases"][0], mode="reuse", revision="0" * 40)
        for entries in ([], [reuse]):
            (self.root / "plan.json").write_bytes(
                encoded({**self.config, "input_releases": entries})
            )
            for command in ("publish-inputs", "inventory-inputs", "download-input"):
                with self.subTest(command=command, entries=entries):
                    code, receipt = self.invoke(command)
                    self.assertEqual((code, receipt["status"]), (1, "failed"))
                    self.assertIn(
                        "empty immutable revision" if entries else "empty registered",
                        receipt["failure_message"],
                    )
        self.assertEqual(self.hub.calls, [])
        self.assertEqual(self.hub.reads, [])

    def test_invalid_explicit_or_discovered_batch_revision_cannot_start_a_release(self):
        for command in ("publish-inputs", "inventory-inputs"):
            for flags in (("--revision", ""), ("--revision", "0" * 40), ()):
                with (
                    self.subTest(command=command, flags=flags),
                    patch.object(transport, "known_outputs", return_value=[]),
                    patch.object(
                        self.hub, "repo_info", return_value=SimpleNamespace(sha="0" * 40)
                    ) as lookup,
                    patch.object(transport, "inspect_input", return_value={}) as inspect,
                    patch.object(transport, "publish_input", return_value={}) as publish,
                ):
                    code, receipt = self.invoke(command, *flags)
                    self.assertEqual((code, receipt["status"]), (1, "failed"))
                    self.assertEqual(lookup.call_count, 0 if flags else 1)
                    self.assertIn("revision", receipt["failure_message"])
                    self.assertNotIn("hub_revision", receipt)
                    inspect.assert_not_called()
                    publish.assert_not_called()

    def test_metadata_replay_uses_pinned_receipts_without_replacing_live_files(self):
        pinned = self.hub.head
        self.config["input_releases"][0].update(mode="reuse", revision=pinned, consumer_stages=[])
        self.sync()
        self.hub.seed_payloads(self.payloads(source="b" * 40))
        original = self.hub.snapshots[pinned]
        self.hub.head = "2" * 40
        self.hub.snapshots[self.hub.head] = {self.row["path_in_repo"]: b"superseded"}
        code, receipt = self.invoke("publish-inputs", "--revision", pinned)
        self.assertEqual((code, receipt["status"]), (0, "complete"))
        self.assertEqual(receipt["hub_revision"], pinned)
        self.assertEqual(receipt["plan_sha256"], self.plan.sha256)
        self.assertEqual(receipt["source_revision"], SOURCE)
        checked = transport.inspect_input(self.hub, self.plan, self.release, pinned, SOURCE)
        self.assertEqual(receipt["releases"], [checked])
        self.assertEqual(checked["status"], "remote_verified")
        self.assertEqual(checked["hub_revision"], pinned)
        self.assertEqual(len(checked["remote_objects"]), 2)

        def verify(value, readback=checked):
            transport.verify_publication_receipt(
                json.dumps(value).encode(), self.plan, SOURCE, pinned, readback
            )

        verify(receipt)
        for field in receipt:
            with self.subTest(missing=field), self.assertRaises(pub.ReleaseError):
                verify({k: v for k, v in receipt.items() if k != field})
        for value in (True, 1.0):
            with self.subTest(version=value), self.assertRaises(pub.ReleaseError):
                verify({**receipt, "schema_version": value})
            nested = copy.deepcopy(receipt)
            nested["releases"][0]["schema_version"] = value
            with self.subTest(inner=value), self.assertRaises(pub.ReleaseError):
                verify(nested)
        for change in (
            {"record_type": "pipeline_inventory"},
            {"source_revision": "c" * 40},
            {"extra": None},
            {"releases": [checked, checked]},
        ):
            with self.subTest(change=change), self.assertRaises(pub.ReleaseError):
                verify({**receipt, **change})
        for change in ({"status": "failed"}, {"hub_revision": self.hub.head}):
            invalid = {**checked, **change}
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(pub.ReleaseError, "unverified metadata release"),
            ):
                verify({**receipt, "releases": [invalid]}, invalid)
        for path in original:
            for changed in (False, True):
                with self.subTest(path=path, changed=changed):
                    modified = original.copy()
                    if changed:
                        modified[path] = b"{}"
                    else:
                        del modified[path]
                    self.hub.snapshots[pinned] = modified
                    code, receipt = self.invoke("publish-inputs", "--revision", pinned)
                    self.assertEqual((code, receipt["status"]), (1, "failed"))
                    self.assertEqual(
                        receipt["releases"][0]["status"], "failed" if changed else "unavailable"
                    )
        self.assertEqual(set(self.hub.reads), {pinned})
        self.assertEqual(self.hub.calls, [])
        self.assertEqual(self.hub.snapshots[self.hub.head][self.row["path_in_repo"]], b"superseded")

    def test_legacy_catalogue_can_only_be_reused_at_a_pinned_revision(self):
        self.manifest["stage_id"] = "2026-11-22-metadata-subset"
        del self.manifest["release_id"]
        self.config["input_releases"][0].update(
            id="2026-11-22-metadata-subset", mode="reuse", revision=self.hub.head
        )
        self.sync()
        self.assertTrue(self.release.legacy)
        self.hub.seed({self.row["path_in_repo"]: self.data})
        result = self.publish()
        self.assertEqual(result["status"], "remote_verified")
        self.assertEqual(self.hub.calls, [])
        self.config["input_releases"][0]["mode"] = "publish"
        with self.assertRaisesRegex(pub.ReleaseError, "read-only"):
            self.sync()

    def test_strict_json_and_digests_fail_closed(self):
        for raw in (b"[]", b'{"a":1,"a":2}', b'{"outer":{"a":1,"a":1}}'):
            with self.subTest(raw=raw), self.assertRaises(pub.ReleaseError):
                transport.load_json(raw)
        for value in (None, "A" * 64, "../unsafe"):
            with self.assertRaises(pub.ReleaseError):
                transport.hex_value(value)
        for value in (None, {}, [1]):
            with self.assertRaises(pub.ReleaseError):
                transport.records(value)

    def test_source_checkout_requires_exact_identity_and_clean_tracked_sources(self):
        with self.assertRaisesRegex(pub.ReleaseError, "source checkout"):
            transport.assert_checkout(self.plan, SOURCE)
        real = transport.Plan(TOOL_ROOT.parents[1], self.plan.path, b"{}", {}, [])
        for answer in (
            [SimpleNamespace(returncode=1, stdout="")],
            [SimpleNamespace(returncode=0, stdout="b" * 40)],
            [
                SimpleNamespace(returncode=0, stdout=SOURCE),
                SimpleNamespace(returncode=0, stdout=""),
                SimpleNamespace(returncode=0, stdout=" M pipeline.py"),
            ],
        ):
            with patch.object(transport.subprocess, "run", side_effect=answer):
                with self.assertRaises(pub.ReleaseError):
                    transport.assert_checkout(real, SOURCE)
        with patch.object(
            transport.subprocess,
            "run",
            side_effect=[
                SimpleNamespace(returncode=0, stdout=SOURCE),
                SimpleNamespace(returncode=0, stdout=""),
                SimpleNamespace(returncode=0, stdout=""),
            ],
        ):
            transport.assert_checkout(real, SOURCE)

    def test_new_release_then_new_source_head_preserves_original_provenance(self):
        result = self.publish()
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(self.hub.calls[0]["parent_commit"], "1" * 40)
        previous = self.hub.snapshots[self.hub.head]["releases/test/provenance.json"]
        result = self.publish(source="b" * 40)
        self.assertEqual(result["status"], "already_published_verified")
        self.assertEqual(len(self.hub.calls), 1)
        self.assertEqual(
            self.hub.snapshots[self.hub.head]["releases/test/provenance.json"], previous
        )
        self.assertEqual(json.loads(previous)["source_revision"], SOURCE)

    def test_equal_length_inventory_cannot_substitute_an_unexpected_path(self):
        self.publish()
        extra = "other-release/unrelated.json"
        self.hub.seed({extra: b"{}"})
        original = self.hub.get_paths_info

        def substitute(repo, paths, **kwargs):
            returned = [extra if path == missing else path for path in paths]
            return original(repo, returned, **kwargs)

        for missing in (
            self.row["path_in_repo"],
            "releases/test/manifest.json",
            "releases/test/provenance.json",
        ):
            receipt = {}
            with (
                self.subTest(missing=missing),
                patch.object(self.hub, "get_paths_info", side_effect=substitute),
                self.assertRaisesRegex(pub.ReleaseError, "unexpected object"),
            ):
                self.publish(receipt=receipt)
            self.assertEqual(receipt["status"], "started")
            self.assertEqual(len(self.hub.calls), 1)

    def test_partial_exact_release_adds_only_missing_paths(self):
        self.hub.seed({self.row["path_in_repo"]: self.data})
        result = self.publish()
        self.assertEqual(result["status"], "published_verified")
        added = {operation.path_in_repo for operation in self.hub.calls[0]["operations"]}
        self.assertEqual(added, {"releases/test/manifest.json", "releases/test/provenance.json"})
        self.assertEqual(self.hub.snapshots[self.hub.head][self.row["path_in_repo"]], self.data)

    def test_partial_conflict_and_unavailable_input_are_distinct(self):
        with self.assertRaises(transport.InputUnavailable):
            transport.inspect_input(self.hub, self.plan, self.release, self.hub.head, SOURCE)
        self.hub.seed({self.row["path_in_repo"]: b"different"})
        with self.assertRaises(pub.ReleaseError):
            self.publish()
        with self.assertRaises(pub.ReleaseError) as error:
            transport.inspect_input(self.hub, self.plan, self.release, self.hub.head, SOURCE)
        self.assertNotIsInstance(error.exception, transport.InputUnavailable)
        self.assertEqual(self.hub.calls, [])

    def test_provenance_and_manifest_conflicts_never_get_rewritten(self):
        payloads = self.payloads()
        for field, value in (
            ("release_id", "other"),
            ("schema_version", True),
            ("manifest_sha256", "0" * 64),
            ("objects", []),
            ("publisher_sha256", None),
            ("source_commit_url", "https://example.invalid/other"),
        ):
            self.hub.seed_payloads(payloads)
            provenance = json.loads(payloads[-1].content)
            provenance[field] = value
            self.hub.seed({payloads[-1].path_in_repo: encoded(provenance)})
            with self.subTest(field=field), self.assertRaises(pub.ReleaseError):
                self.publish()
        self.hub.seed_payloads(payloads)
        self.hub.seed({payloads[-2].path_in_repo: b"{}"})
        with self.assertRaises(pub.ReleaseError):
            self.publish()
        self.assertEqual(self.hub.calls, [])

    def test_parent_conflict_private_repo_and_postcommit_failure_are_retained(self):
        self.hub.private = True
        with self.assertRaisesRegex(pub.ReleaseError, "public"):
            self.publish()
        self.hub.private = False
        self.hub.conflict = True
        with self.assertRaisesRegex(pub.ReleaseError, "parent"):
            self.publish()
        self.hub.conflict = False
        self.hub.corrupt_readback = True
        receipt = {}
        with self.assertRaisesRegex(pub.ReleaseError, "hash mismatch"):
            self.publish(receipt=receipt)
        self.assertEqual(receipt["hub_commit"], self.hub.head)
        self.assertNotEqual(receipt["status"], "published_verified")

    def test_dry_run_does_not_commit_and_input_mutation_fails_before_commit(self):
        self.assertEqual(self.publish(upload=False)["status"], "dry_run_verified")
        self.assertEqual(self.hub.calls, [])
        original = pub.release_payloads

        def mutate(*args):
            (self.root / "input.tsv").write_bytes(b"x" * len(self.data))
            return original(*args)

        with patch.object(pub, "release_payloads", side_effect=mutate):
            with self.assertRaisesRegex(pub.ReleaseError, "changed after validation"):
                self.publish()
        self.assertEqual(self.hub.calls, [])

    def test_external_sources_accept_only_fixed_urls_and_provider_checksums(self):
        row = self.external()
        path = self.cache / row["cache_path"]
        path.parent.mkdir(parents=True)
        path.write_bytes(self.data)
        self.assertEqual(pub.verify_file(path, row).sha256, row["sha256"])
        for field, value in (("git_blob", "0" * 40), ("md5", "0" * 32)):
            with self.subTest(field=field), self.assertRaises(pub.ReleaseError):
                pub.verify_file(path, {**row, field: value})
        candidates = []
        for changes in (
            {"source_url": "https://example.invalid/input"},
            {"source_url": pub.CPIC_PREFIX + "another.tsv"},
            {"source_url": pub.ZENODO_SOURCES[0]},
            {"local_path": "../escape"},
            {"git_blob": "invalid"},
            {"md5": True},
            {"accession": "GSE1"},
            {"source_path": "input.tsv"},
        ):
            candidates.append({**self.manifest, "objects": [{**row, **changes}]})
        for candidate in candidates:
            with self.subTest(candidate=candidate), self.assertRaises(pub.ReleaseError):
                pub.validate_manifest(candidate)
        self.external(zenodo=True)
        self.assertEqual(len(pub.ZENODO_SOURCES), 19)

    def test_reviewed_source_files_require_exact_url_size_and_sha256(self):
        row = self.external()
        del row["git_blob"]
        with self.assertRaises(pub.ReleaseError):
            pub.validate_manifest(self.manifest)
        for url in (*pub.CPIC_WORKBOOK_SOURCES, *pub.REVIEWED_DATA_SOURCES):
            row["source_url"] = url
            pub.validate_manifest(self.manifest)
            for changed in (url.replace("https://", "http://"), url + "#other", url + "&token=x"):
                with self.subTest(url=changed), self.assertRaises(pub.ReleaseError):
                    pub.validate_external_source(changed)
            for field in ("sha256", "size_bytes"):
                candidate = copy.deepcopy(self.manifest)
                del candidate["objects"][0][field]
                with self.subTest(field=field), self.assertRaises(pub.ReleaseError):
                    pub.validate_manifest(candidate)
        for url in (
            pub.CPIC_TABLE_PREFIX + "CYP4F2_Diplotype_Phenotype_Table.xlsx",
            pub.CPIC_WORKBOOK_SOURCES[0].replace("2026-10-26", "2026-10-27"),
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE126nnn/GSE126576/suppl/"
            "GSE126576_venomseq_25venoms-vs-imr32_counts.csv.gz",
            "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?"
            "acc=GSE126575&targ=gsm&form=text&view=full",
            "https://www.mdpi.com/article/10.3390/toxins16060276/s1/other",
        ):
            with self.subTest(url=url), self.assertRaises(pub.ReleaseError):
                pub.validate_external_source(url)

    def test_missing_external_source_is_fetched_once_and_regular_blob_is_reverified(self):
        row = self.external(zenodo=True)

        def fetch(path, obj):
            self.assertEqual(obj, row)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.data)

        with patch.object(pub, "fetch_archive", side_effect=fetch) as download:
            self.assertEqual(self.publish(fetch=True)["status"], "published_verified")
            self.assertEqual(
                self.publish(source="b" * 40, fetch=True)["status"], "already_published_verified"
            )
        self.assertEqual(download.call_count, 1)
        self.assertIn((self.hub.head, row["path_in_repo"]), self.hub.downloads)
        (self.cache / row["cache_path"]).unlink()
        self.assertEqual(self.inventory()["releases"][0]["status"], "remote_verified")

    def test_lfs_inventory_uses_declared_hash_without_refetching_archives(self):
        row = self.external(zenodo=True)
        path = self.cache / row["cache_path"]
        path.parent.mkdir(parents=True)
        path.write_bytes(self.data)
        self.hub.seed_payloads(self.payloads())
        self.hub.lfs.add(row["path_in_repo"])
        path.unlink()
        self.assertEqual(self.inventory()["releases"][0]["status"], "remote_verified")
        self.assertNotIn((self.hub.head, row["path_in_repo"]), self.hub.downloads)

    def test_external_fetch_uses_the_same_exclusive_bounded_downloader(self):
        row = self.external()
        response = io.BytesIO(self.data)
        response.status = 200
        with patch.object(pub, "build_opener") as opener:
            opener.return_value.open.return_value = response
            path = self.cache / row["cache_path"]
            pub.fetch_archive(path, row)
            self.assertEqual(path.read_bytes(), self.data)
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, row["source_url"])
            self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"], 90)

    def test_transient_source_failure_restarts_only_its_own_partial_and_preserves_cleanup(self):
        row = self.external()

        class InterruptedResponse(io.BytesIO):
            status = 200

            def read(self, size):
                if self.tell():
                    raise ConnectionResetError(errno.ECONNRESET, "unsafe-network-detail")
                return super().read(4)

        broken = InterruptedResponse(self.data)
        complete = io.BytesIO(self.data)
        complete.status = 200
        with (
            patch.object(pub, "build_opener") as opener,
            patch.object(transport.time, "sleep") as wait,
        ):
            opener.return_value.open.side_effect = [broken, complete]
            result = self.publish(fetch=True, discard=True)
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(opener.return_value.open.call_count, 2)
        wait.assert_called_once_with(1)
        self.assertTrue(broken.closed)
        self.assertEqual(
            result["source_fetches"],
            [
                {
                    "cache_path": row["cache_path"],
                    "attempts": [
                        {
                            "attempt": 1,
                            "status": "failed",
                            "failure_type": "ConnectionResetError",
                            "errno": errno.ECONNRESET,
                            "retry_scheduled": True,
                            "retry_delay_seconds": 1,
                        },
                        {"attempt": 2, "status": "verified", "created_cache_file": True},
                    ],
                }
            ],
        )
        self.assertEqual(result["source_cache_cleanup"]["newly_fetched_files"], 1)
        self.assertEqual(result["source_cache_cleanup"]["removed_files"], 1)
        self.assertFalse((self.cache / row["cache_path"]).exists())
        self.assertFalse((self.cache / (row["cache_path"] + ".part")).exists())
        self.assertEqual(self.hub.snapshots[self.hub.head][row["path_in_repo"]], self.data)
        self.assertNotIn("unsafe-", json.dumps(result))

    def test_known_transient_source_errors_retry_once_and_return_created_identity(self):
        self.external()
        failures = [
            TimeoutError("unsafe-timeout"),
            URLError(TimeoutError("unsafe-wrapped-timeout")),
            URLError(ConnectionRefusedError(errno.ECONNREFUSED, "unsafe-connection")),
            URLError(socket.gaierror(socket.EAI_AGAIN, "unsafe-dns")),
            IncompleteRead(b"unsafe-partial"),
        ]
        for code in (429, 500, 502, 503, 504):
            failure = HTTPError(
                "https://example.invalid/unsafe-url", code, "unsafe-message", {}, None
            )
            self.addCleanup(failure.close)
            failures.append(failure)
        for number, failure in enumerate(failures):
            with self.subTest(failure=type(failure).__name__, number=number):
                self.cache = self.work / f"retry-{number}"
                attempts = 0

                def fetch(path, obj, failure=failure):
                    nonlocal attempts
                    attempts += 1
                    if attempts == 1:
                        raise failure
                    return self.fetch_owned(path, obj)

                with (
                    patch.object(pub, "fetch_archive", side_effect=fetch),
                    patch.object(transport.time, "sleep") as wait,
                ):
                    result = self.publish(fetch=True, upload=False)
                self.assertEqual(result["status"], "dry_run_verified")
                self.assertEqual(attempts, 2)
                wait.assert_called_once_with(1)
                self.assertEqual(
                    result["source_fetches"][0]["attempts"][-1],
                    {"attempt": 2, "status": "verified", "created_cache_file": True},
                )
                self.assertNotIn("unsafe-", json.dumps(result))
        self.assertEqual(self.hub.calls, [])

    def test_nontransient_source_errors_do_not_retry_or_expose_details(self):
        self.external()
        failures = [
            ssl.SSLCertVerificationError(1, "unsafe-certificate"),
            URLError(ssl.SSLCertVerificationError(1, "unsafe-wrapped-certificate")),
            ssl.SSLError(1, "unsafe-tls"),
            URLError("unsafe-unknown-reason"),
            URLError(socket.gaierror(socket.EAI_NONAME, "unsafe-dns")),
            OSError(errno.EIO, "unsafe-local-io"),
            PermissionError(errno.EACCES, "unsafe-local-permission"),
            FileExistsError("unsafe-existing-partial"),
            pub.ReleaseError("unsafe-hash-mismatch"),
            pub.ReleaseError("unsafe-size-mismatch"),
            pub.ReleaseError("unsafe-source-url"),
        ]
        for code in (301, 302, 400, 401, 403, 404, 501):
            failure = HTTPError(
                "https://example.invalid/unsafe-url", code, "unsafe-message", {}, None
            )
            self.addCleanup(failure.close)
            failures.append(failure)
        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                receipt = {}
                with (
                    patch.object(pub, "fetch_archive", side_effect=failure) as fetch,
                    patch.object(transport.time, "sleep") as wait,
                    self.assertRaises(type(failure)),
                ):
                    self.publish(fetch=True, receipt=receipt)
                fetch.assert_called_once()
                wait.assert_not_called()
                attempts = receipt["source_fetches"][0]["attempts"]
                self.assertEqual(len(attempts), 1)
                self.assertFalse(attempts[0]["retry_scheduled"])
                self.assertNotIn("retry_delay_seconds", attempts[0])
                self.assertNotIn("unsafe-", json.dumps(receipt))
        self.assertEqual(self.hub.calls, [])

    def test_source_retries_never_overwrite_an_existing_partial_or_mismatched_cache(self):
        row = self.external()
        path = self.cache / row["cache_path"]
        path.parent.mkdir(parents=True)
        for candidate in (path.with_name(path.name + ".part"), path):
            with self.subTest(candidate=candidate.name):
                candidate.write_bytes(b"existing bytes")
                receipt = {}
                with (
                    patch.object(pub, "build_opener") as opener,
                    patch.object(transport.time, "sleep") as wait,
                    self.assertRaises(pub.ReleaseError),
                ):
                    self.publish(fetch=True, receipt=receipt)
                opener.assert_not_called()
                wait.assert_not_called()
                self.assertEqual(candidate.read_bytes(), b"existing bytes")
                self.assertEqual(len(receipt["source_fetches"][0]["attempts"]), 1)
                candidate.unlink()
        self.assertEqual(self.hub.calls, [])

    def test_transient_hub_commit_failure_is_never_retried_by_source_retry(self):
        self.external()
        failure = HTTPError("https://example.invalid/unsafe-hub", 503, "unsafe-message", {}, None)
        self.addCleanup(failure.close)
        receipt = {}
        with (
            patch.object(pub, "fetch_archive", side_effect=self.fetch_owned) as fetch,
            patch.object(self.hub, "create_commit", side_effect=failure) as commit,
            patch.object(transport.time, "sleep") as wait,
            self.assertRaises(HTTPError),
        ):
            self.publish(fetch=True, receipt=receipt)
        fetch.assert_called_once()
        commit.assert_called_once()
        wait.assert_not_called()
        self.assertEqual(len(receipt["source_fetches"][0]["attempts"]), 1)
        self.assertEqual(receipt["source_fetches"][0]["attempts"][0]["status"], "verified")

    def test_notice_replacement_requires_exact_reviewed_preimage(self):
        old = b"previous availability notice\n"
        self.row.update(
            kind="metadata",
            path_in_repo="README.md",
            replace_if_size_bytes=len(old),
            replace_if_sha256=transport.digest(old),
        )
        self.sync()
        with self.assertRaisesRegex(pub.ReleaseError, "guarded notice route"):
            pub.publish(self.hub, self.release.manifest, self.payloads(), {})
        self.assertEqual(self.hub.calls, [])
        self.hub.seed({"README.md": b"unexpected notice"})
        with self.assertRaisesRegex(pub.ReleaseError, "preimage"):
            self.publish()

        self.assertEqual(self.hub.calls, [])
        self.hub.seed({"README.md": old})
        self.assertEqual(self.publish()["status"], "published_verified")
        self.assertEqual(self.hub.snapshots[self.hub.head]["README.md"], self.data)
        self.assertEqual(self.publish()["status"], "already_published_verified")
        self.assertEqual(len(self.hub.calls), 1)
        for changes in (
            {"kind": "retained_artifact"},
            {"path_in_repo": "bronze/test/other.md"},
            {"replace_if_size_bytes": True},
            {"replace_if_sha256": "bad"},
        ):
            with self.subTest(changes=changes), self.assertRaises(pub.ReleaseError):
                pub.validate_manifest({**self.manifest, "objects": [{**self.row, **changes}]})

    def test_source_disk_budget_rejects_whole_release_before_any_fetch(self):
        row = self.external()
        self.manifest["objects"].append(
            {
                **row,
                "cache_path": "external/second.tsv",
                "local_path": "native-named/second.tsv",
                "path_in_repo": "bronze/test/second.tsv",
            }
        )
        self.sync()
        required = 2 * len(self.data)
        free = 2_000_000_000 + required - 1
        receipt = {}
        with (
            patch("shutil.disk_usage", return_value=SimpleNamespace(free=free)) as usage,
            patch.object(pub, "fetch_archive") as fetch,
            self.assertRaisesRegex(pub.ReleaseError, "disk space"),
        ):
            self.publish(fetch=True, receipt=receipt)
        self.assertEqual(
            receipt["source_disk_budget"],
            {
                "pending_source_bytes": required,
                "reserve_bytes": 2_000_000_000,
                "free_bytes_before": free,
            },
        )
        self.assertTrue(self.cache.is_dir())
        usage.assert_called_once_with(self.cache)
        fetch.assert_not_called()
        self.assertEqual(self.hub.calls, [])

    def test_source_disk_budget_counts_only_uncached_files_and_retains_them(self):
        row = self.external()
        cached = self.cache / row["cache_path"]
        cached.parent.mkdir(parents=True)
        cached.write_bytes(self.data)
        second = {
            **row,
            "cache_path": "external/second.tsv",
            "local_path": "native-named/second.tsv",
            "path_in_repo": "bronze/test/second.tsv",
        }
        self.manifest["objects"].append(second)
        self.sync()
        original_fetch = pub.fetch_archive

        def fetch(path, obj):
            if path.exists():
                return original_fetch(path, obj)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.data)

        free = 2_000_000_000 + len(self.data)
        with (
            patch(
                "shutil.disk_usage",
                side_effect=[SimpleNamespace(free=free), SimpleNamespace(free=2_000_000_000)],
            ) as usage,
            patch.object(pub, "fetch_archive", side_effect=fetch),
        ):
            result = self.publish(fetch=True)
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(
            result["source_disk_budget"],
            {
                "pending_source_bytes": len(self.data),
                "reserve_bytes": 2_000_000_000,
                "free_bytes_before": free,
                "free_bytes_after_publication": 2_000_000_000,
            },
        )
        self.assertEqual(usage.call_count, 2)
        self.assertEqual(cached.read_bytes(), self.data)
        self.assertEqual((self.cache / second["cache_path"]).read_bytes(), self.data)

    def test_source_disk_budget_leaves_no_fetch_and_warm_paths_unchanged(self):
        with patch("shutil.disk_usage", side_effect=AssertionError("unexpected disk query")):
            metadata = self.publish(fetch=True, upload=False)
            row = self.external()
            path = self.cache / row["cache_path"]
            path.parent.mkdir(parents=True)
            path.write_bytes(self.data)
            no_fetch = self.publish(upload=False)
            cached = self.publish(fetch=True)
            remote = self.publish(fetch=True)
        for receipt in (metadata, no_fetch, cached, remote):
            self.assertNotIn("source_disk_budget", receipt)
        self.assertEqual(cached["status"], "published_verified")
        self.assertEqual(remote["status"], "already_published_verified")
        self.assertEqual(path.read_bytes(), self.data)

    def test_source_disk_budget_retains_dry_run_and_failed_publication_cache(self):
        row = self.external()

        def fetch(path, _obj):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.data)

        with (
            patch(
                "shutil.disk_usage",
                return_value=SimpleNamespace(free=2_000_000_000 + len(self.data)),
            ) as usage,
            patch.object(pub, "fetch_archive", side_effect=fetch),
        ):
            result = self.publish(fetch=True, upload=False)
            self.assertEqual(result["status"], "dry_run_verified")
            self.assertNotIn("free_bytes_after_publication", result["source_disk_budget"])
            self.assertEqual((self.cache / row["cache_path"]).read_bytes(), self.data)
            self.assertEqual(self.hub.calls, [])
            self.cache = self.work / "failed-publication-cache"
            self.hub.conflict = True
            receipt = {}
            with self.assertRaisesRegex(pub.ReleaseError, "parent"):
                self.publish(fetch=True, receipt=receipt)
            self.assertNotIn("free_bytes_after_publication", receipt["source_disk_budget"])
            self.assertEqual((self.cache / row["cache_path"]).read_bytes(), self.data)
            self.assertEqual(usage.call_count, 2)

    def test_post_publication_disk_measurement_failure_preserves_verified_result(self):
        row = self.external()

        def fetch(path, _obj):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.data)

        with (
            patch(
                "shutil.disk_usage",
                side_effect=[
                    SimpleNamespace(free=2_000_000_000 + len(self.data)),
                    OSError("disk measurement unavailable"),
                ],
            ),
            patch.object(pub, "fetch_archive", side_effect=fetch),
        ):
            result = self.publish(fetch=True)
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(result["source_disk_budget"]["after_measurement_error"], "OSError")
        self.assertNotIn("free_bytes_after_publication", result["source_disk_budget"])
        self.assertEqual((self.cache / row["cache_path"]).read_bytes(), self.data)

    def test_opt_in_cleanup_preserves_existing_files_and_deduplicates_new_cache(self):
        row = self.external()
        cached = self.cache / row["cache_path"]
        cached.parent.mkdir(parents=True)
        cached.write_bytes(self.data)
        for name in ("second", "third"):
            self.manifest["objects"].append(
                {
                    **row,
                    "cache_path": "external/new.tsv",
                    "local_path": f"native-named/{name}.tsv",
                    "path_in_repo": f"bronze/test/{name}.tsv",
                }
            )
        self.sync()
        with patch.object(pub, "fetch_archive", side_effect=self.fetch_owned):
            result = self.publish(fetch=True, discard=True)
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(cached.read_bytes(), self.data)
        self.assertFalse((self.cache / "external/new.tsv").exists())
        cleanup = result["source_cache_cleanup"]
        self.assertEqual(cleanup["status"], "complete")
        self.assertEqual(cleanup["newly_fetched_files"], 1)
        self.assertEqual(cleanup["removed_files"], 1)
        self.assertEqual(cleanup["removed_bytes"], len(self.data))
        self.assertEqual(cleanup["retained"], [])
        self.assertGreater(cleanup["free_bytes_after_cleanup"], 0)
        self.assertEqual(len(result["remote_objects"]), 5)
        self.assertTrue(all(r == self.hub.head for r in self.hub.reads if r != "1" * 40))

    def test_real_bounded_downloader_reports_ownership_for_verified_cleanup(self):
        row = self.external()
        response = io.BytesIO(self.data)
        response.status = 200
        with patch.object(pub, "build_opener") as opener:
            opener.return_value.open.return_value = response
            result = self.publish(fetch=True, discard=True)
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(result["source_cache_cleanup"]["newly_fetched_files"], 1)
        self.assertEqual(result["source_cache_cleanup"]["removed_files"], 1)
        self.assertFalse((self.cache / row["cache_path"]).exists())
        self.assertEqual(self.hub.snapshots[self.hub.head][row["path_in_repo"]], self.data)
        opener.return_value.open.assert_called_once()

    def test_opt_in_cleanup_retains_dry_run_and_failed_commit_or_readback(self):
        row = self.external()
        for outcome in ("dry_run", "conflict", "readback"):
            with self.subTest(outcome=outcome):
                self.cache = self.work / outcome
                self.hub.conflict = outcome == "conflict"
                self.hub.corrupt_readback = outcome == "readback"
                receipt = {}
                with patch.object(pub, "fetch_archive", side_effect=self.fetch_owned):
                    if outcome == "dry_run":
                        self.publish(fetch=True, upload=False, discard=True, receipt=receipt)
                    else:
                        with self.assertRaises(pub.ReleaseError):
                            self.publish(fetch=True, discard=True, receipt=receipt)
                self.assertEqual((self.cache / row["cache_path"]).read_bytes(), self.data)
                self.assertEqual(receipt["source_cache_cleanup"]["removed_files"], 0)
                self.assertEqual(receipt["source_cache_cleanup"]["newly_fetched_files"], 1)
                self.assertNotEqual(receipt["source_cache_cleanup"]["status"], "complete")
                self.assertNotEqual(receipt["status"], "published_verified")

    def test_cleanup_cli_is_scoped_to_input_publication(self):
        for command in ("inventory-inputs", "download-input", "publish-bundle"):
            with self.subTest(command=command):
                code, receipt = self.invoke(command, "--discard-verified-source-cache")
                self.assertEqual(code, 1)
                self.assertEqual(receipt["failure_type"], "ReleaseError")
                self.assertIn("publish-inputs", receipt["failure_message"])
        self.external()
        with patch.object(pub, "fetch_archive", side_effect=self.fetch_owned):
            code, receipt = self.invoke(
                "publish-inputs", "--fetch-sources", "--upload", "--discard-verified-source-cache"
            )
        self.assertEqual(code, 0)
        self.assertEqual(receipt["releases"][0]["source_cache_cleanup"]["removed_files"], 1)

    def test_cleanup_retains_changed_files_and_symlinks_after_verified_publication(self):
        row = self.external()
        original = pub.commit_verified_payloads
        for change in ("modified", "replaced", "symlink", "directory", "missing"):
            with self.subTest(change=change):
                self.cache = self.work / change
                self.hub = Hub(self.work / (change + "-hub"))
                path = self.cache / row["cache_path"]

                def commit(*args, change=change, path=path):
                    original(*args)
                    if change == "modified":
                        time.sleep(0.01)
                        path.write_bytes(b"x" * len(self.data))
                    else:
                        # Keeping the old inode live prevents inode reuse in this fixture.
                        path.rename(path.with_suffix(".original"))
                        if change == "replaced":
                            path.write_bytes(self.data)
                        elif change == "symlink":
                            path.symlink_to(self.root / "input.tsv")
                        elif change == "directory":
                            path.mkdir()

                with (
                    patch.object(pub, "public_download", side_effect=self.hub.download),
                    patch.object(pub, "fetch_archive", side_effect=self.fetch_owned),
                    patch.object(pub, "commit_verified_payloads", side_effect=commit),
                ):
                    result = self.publish(fetch=True, discard=True)
                self.assertEqual(result["status"], "published_verified")
                cleanup = result["source_cache_cleanup"]
                self.assertEqual(cleanup["status"], "partial")
                self.assertEqual(cleanup["removed_files"], 0)
                self.assertEqual(cleanup["retained"][0]["cache_path"], row["cache_path"])
                if change != "missing":
                    self.assertTrue(path.exists())
                self.assertEqual((self.root / "input.tsv").read_bytes(), self.data)

    def test_historical_release_verifies_existing_objects_without_republication(self):
        self.assertEqual(self.publish()["status"], "published_verified")
        (self.root / "input.tsv").write_bytes(b"repaired fixture")
        with (
            patch.object(transport, "frozen_source", return_value=self.data),
            patch.object(transport, "frozen_release", return_value=True),
        ):
            self.assertEqual(self.publish()["status"], "already_published_verified")

    def test_historical_release_missing_or_unavailable_is_held(self):
        with (
            patch.object(transport, "frozen_source", return_value=self.data),
            patch.object(transport, "frozen_release", return_value=True),
            self.assertRaisesRegex(pub.ReleaseError, "historical release is incomplete"),
        ):
            self.publish()
        with (
            patch.object(transport, "frozen_source", side_effect=ValueError("historical source")),
            self.assertRaisesRegex(pub.ReleaseError, "historical source"),
        ):
            transport.expectations(self.plan, self.release, self.cache)

    def test_cleanup_keeps_no_fetch_and_already_published_cache(self):
        row = self.external()
        path = self.cache / row["cache_path"]
        path.parent.mkdir(parents=True)
        path.write_bytes(self.data)
        with (
            patch.object(pub, "fetch_archive", side_effect=AssertionError("unexpected fetch")),
            patch("shutil.disk_usage", side_effect=AssertionError("unexpected disk query")),
        ):
            first = self.publish(discard=True)
            repeated = self.publish(fetch=True, discard=True)
        self.assertEqual(first["status"], "published_verified")
        self.assertEqual(repeated["status"], "already_published_verified")
        for result in (first, repeated):
            self.assertEqual(result["source_cache_cleanup"]["status"], "complete")
            self.assertEqual(result["source_cache_cleanup"]["newly_fetched_files"], 0)
            self.assertNotIn("source_fetches", result)
        self.assertEqual(path.read_bytes(), self.data)

    def test_cleanup_unlink_and_measurement_errors_do_not_hide_remote_success(self):
        row = self.external()
        original_unlink = Path.unlink
        path = self.cache / row["cache_path"]

        def unlink(candidate, *args, **kwargs):
            if candidate == path:
                raise PermissionError("private filesystem detail")
            return original_unlink(candidate, *args, **kwargs)

        with (
            patch.object(pub, "fetch_archive", side_effect=self.fetch_owned),
            patch.object(Path, "unlink", unlink),
            patch(
                "shutil.disk_usage",
                side_effect=[
                    SimpleNamespace(free=2_000_000_000 + len(self.data)),
                    SimpleNamespace(free=2_000_000_000),
                    OSError("private filesystem detail"),
                ],
            ),
        ):
            result = self.publish(fetch=True, discard=True)
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(path.read_bytes(), self.data)
        cleanup = result["source_cache_cleanup"]
        self.assertEqual(cleanup["status"], "partial")
        self.assertEqual(cleanup["retained"][0]["failure_type"], "PermissionError")
        self.assertEqual(cleanup["measurement_error"], "OSError")
        self.assertNotIn("private filesystem detail", json.dumps(result))

    def test_cleanup_releases_budget_before_the_next_registered_release(self):
        row = self.external()
        second = {
            **self.manifest,
            "release_id": "second",
            "objects": [
                {
                    **row,
                    "path_in_repo": "bronze/second/input.tsv",
                    "cache_path": "external/second.tsv",
                }
            ],
        }
        (self.root / "second.json").write_bytes(encoded(second))
        self.config["input_releases"].append(
            {
                "id": "second",
                "manifest": "second.json",
                "manifest_sha256": transport.digest(encoded(second)),
                "mode": "publish",
                "consumer_stages": [],
            }
        )
        self.sync()
        available = 2_000_000_000 + len(self.data)

        def disk_usage(root):
            used = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
            return SimpleNamespace(free=available - used)

        with (
            patch.object(pub, "fetch_archive", side_effect=self.fetch_owned),
            patch("shutil.disk_usage", side_effect=disk_usage),
        ):
            code, receipt = self.invoke(
                "publish-inputs", "--fetch-sources", "--upload", "--discard-verified-source-cache"
            )
        self.assertEqual(code, 0)
        self.assertEqual(len(self.hub.calls), 2)
        for release in receipt["releases"]:
            self.assertEqual(release["status"], "published_verified")
            self.assertEqual(release["source_disk_budget"]["free_bytes_before"], available)
            self.assertEqual(release["source_cache_cleanup"]["free_bytes_after_cleanup"], available)
        self.assertFalse(any(p.is_file() for p in self.cache.rglob("*")))

    def test_small_non_lfs_download_checks_expected_size_hash_and_blob(self):
        row = self.external(zenodo=True)
        self.hub.seed({row["path_in_repo"]: self.data})
        payload = transport.expectations(self.plan, self.release, self.cache)[0]
        verified = pub.verify_remote(self.hub, pub.HUB_REPOSITORY, self.hub.head, [payload])
        self.assertEqual(verified[0]["verification_method"], "download_sha256")
        with patch.object(pub, "public_download", return_value=self.root / "input.tsv"):
            for data in (b"bad", b"x" * len(self.data)):
                (self.root / "input.tsv").write_bytes(data)
                with self.assertRaises(pub.ReleaseError):
                    pub.verify_remote(self.hub, pub.HUB_REPOSITORY, self.hub.head, [payload])

    def test_remote_record_bounds_are_checked_before_and_after_download(self):
        with self.assertRaisesRegex(pub.ReleaseError, "missing or oversized"):
            transport.remote_bytes(self.hub, self.hub.head, "missing.json")
        self.hub.seed({"record.json": b"{}"})
        with self.assertRaisesRegex(pub.ReleaseError, "missing or oversized"):
            transport.remote_bytes(self.hub, self.hub.head, "record.json", 1)
        large = self.root / "input.tsv"
        with patch.object(pub, "public_download", return_value=large):
            with self.assertRaisesRegex(pub.ReleaseError, "declared bound"):
                transport.remote_bytes(self.hub, self.hub.head, "record.json", 2)

    def test_selected_download_rechecks_remote_and_preserves_existing_exact_files(self):
        self.hub.seed_payloads(self.payloads())
        inventory = self.inventory()
        inventory["releases"][0]["objects"] = []
        destination = self.work / "inputs" / "test"
        result = transport.download_input(
            self.hub, self.plan, inventory, self.release, destination, SOURCE
        )
        self.assertEqual(result["consumer"], "synthetic-receiving")
        self.assertEqual(result["objects"][0]["sha256"], self.row["sha256"])
        self.assertEqual(result["status"], "downloaded_verified")
        self.assertEqual((destination / self.row["local_path"]).read_bytes(), self.data)
        self.assertEqual(
            transport.download_input(
                self.hub, self.plan, inventory, self.release, destination, SOURCE
            ),
            result,
        )
        (destination / self.row["local_path"]).write_bytes(b"do not overwrite")
        with self.assertRaises(pub.ReleaseError):
            transport.download_input(
                self.hub, self.plan, inventory, self.release, destination, SOURCE
            )

    def test_selected_download_uses_verified_release_pin_not_repeated_remote_metadata(self):
        self.hub.seed_payloads(self.payloads())
        inventory = self.inventory()
        received = transport.inspect_input(self.hub, self.plan, self.release, self.hub.head, SOURCE)
        with (
            patch.object(transport, "inspect_input", return_value=received),
            patch.object(self.hub, "get_paths_info", side_effect=AssertionError),
        ):
            result = transport.download_input(
                self.hub, self.plan, inventory, self.release, self.work / "new", SOURCE
            )
        self.assertEqual(result["status"], "downloaded_verified")
        self.assertEqual((self.work / "new/native-named/summary.tsv").read_bytes(), self.data)
        corrupt = self.work / "corrupt"
        corrupt.write_bytes(self.data + b"extra")
        with (
            patch.object(transport, "inspect_input", return_value=received),
            patch.object(pub, "public_download", return_value=corrupt),
            self.assertRaisesRegex(pub.ReleaseError, "downloaded input hash mismatch"),
        ):
            transport.download_input(
                self.hub, self.plan, inventory, self.release, self.work / "bad", SOURCE
            )

    def test_download_rejects_unverified_selection_revision_and_consumer(self):
        self.hub.seed_payloads(self.payloads())
        inventory = self.inventory()
        destination = self.work / "inputs"
        for altered in (
            {**inventory, "plan_sha256": "0" * 64},
            {**inventory, "releases": []},
            {**inventory, "releases": inventory["releases"] * 2},
        ):
            with self.assertRaises(pub.ReleaseError):
                transport.download_input(
                    self.hub, self.plan, altered, self.release, destination, SOURCE
                )
        self.plan.value["stages"] = []
        with self.assertRaisesRegex(pub.ReleaseError, "consumer"):
            transport.download_input(
                self.hub, self.plan, inventory, self.release, destination, SOURCE
            )
        self.assertFalse(destination.exists())

    def invoke(self, command, *extra):
        receipt = self.work / "receipt.json"
        args = [
            "pipeline.py",
            command,
            "--root",
            str(self.root),
            "--config",
            "plan.json",
            "--source-revision",
            SOURCE,
            "--receipt",
            str(receipt),
            "--data-root",
            str(self.cache),
            *extra,
        ]
        with (
            patch.object(sys, "argv", args),
            patch.object(transport, "assert_checkout"),
            patch.object(transport, "HfApi", return_value=self.hub),
            patch.object(pub, "assert_source_checkout"),
        ):
            code = transport.main()
        return code, json.loads(receipt.read_bytes()) if receipt.is_file() else None

    def test_remote_record_reuses_immutable_metadata_and_checks_bytes(self):
        path = "record.json"
        self.hub.seed({path: b"{}"})
        self.hub.reads.clear()
        self.assertEqual(transport.remote_bytes(self.hub, self.hub.head, path), b"{}")
        self.assertEqual(len(self.hub.reads), 1)
        info = self.hub.get_paths_info(
            pub.HUB_REPOSITORY, [path], revision=self.hub.head, repo_type="dataset"
        )[0]
        self.hub.reads.clear()
        self.assertEqual(transport.remote_bytes(self.hub, self.hub.head, path, info=info), b"{}")
        self.assertEqual(self.hub.reads, [])
        self.hub.seed({path: b"[]"})
        with self.assertRaises(pub.ReleaseError):
            transport.remote_bytes(self.hub, self.hub.head, path, info=info)
        self.hub.lfs.add(path)
        info = self.hub.get_paths_info(
            pub.HUB_REPOSITORY, [path], revision=self.hub.head, repo_type="dataset"
        )[0]
        self.assertEqual(transport.remote_bytes(self.hub, self.hub.head, path, info=info), b"[]")
        self.hub.seed({path: b"{}"})
        with self.assertRaises(pub.ReleaseError):
            transport.remote_bytes(self.hub, self.hub.head, path, info=info)
        with self.assertRaises(pub.ReleaseError):
            transport.remote_bytes(self.hub, self.hub.head, "wrong.json", info=info)

    def test_inventory_marks_absent_without_hiding_a_conflict(self):
        code, receipt = self.invoke("inventory-inputs")
        self.assertEqual(code, 0)
        self.assertEqual(receipt["releases"][0]["status"], "unavailable")
        self.assertEqual(receipt["known_outputs"], [])
        self.hub.seed({self.row["path_in_repo"]: b"conflict"})
        code, receipt = self.invoke("inventory-inputs")
        self.assertEqual(code, 1)
        self.assertEqual(receipt["releases"][0]["status"], "failed")

    @staticmethod
    def lookup_error(code=429, **headers):
        return HfHubHTTPError(
            "unsafe-message",
            response=Response(
                code,
                request=Request("GET", "https://example.invalid/unsafe-path"),
                headers={"X-Error-Message": "unsafe-header", **headers},
                content=b"unsafe-body",
            ),
        )

    def test_batch_head_recovers_once_without_repeating_a_release(self):
        for headers, seconds in (
            ({}, 301),
            ({"Retry-After": "0"}, 1),
            ({"RateLimit": '"api";r=0;t=120'}, 121),
            ({"RateLimit": '"api";r=0;t=5', "Retry-After": "30"}, 31),
            ({"RateLimit": '"api";r=0;t=31', "Retry-After": "30"}, 32),
            ({"RateLimit": '"api";r=4;t=31', "Retry-After": "2"}, 3),
        ):
            expected = {"http_status": 429, "wait_seconds": seconds}
            head = self.hub.repo_info()
            with (
                self.subTest(seconds=seconds),
                patch.object(transport.time, "sleep") as wait,
                patch.object(
                    self.hub, "repo_info", side_effect=[self.lookup_error(**headers), head]
                ) as lookup,
            ):
                code, receipt = self.invoke("inventory-inputs")
                wait.assert_called_once_with(seconds)
                self.assertEqual(
                    lookup.call_args_list,
                    [call(pub.HUB_REPOSITORY, repo_type="dataset", timeout=30)] * 2,
                )
                self.assertEqual(code, 0)
                self.assertEqual(receipt["status"], "complete")
                self.assertEqual(receipt["hub_revision_retry"], expected)
                self.assertEqual(receipt["hub_revision"], head.sha)
                self.assertEqual(len(receipt["releases"]), 1)
                self.assertNotIn("unsafe-", json.dumps(receipt))
        head = self.hub.repo_info()
        with (
            patch.object(self.hub, "repo_info", side_effect=[self.lookup_error(), head, head]),
            patch.object(transport.time, "sleep") as wait,
        ):
            code, receipt = self.invoke("publish-inputs", "--upload")
        self.assertEqual(code, 0)
        wait.assert_called_once_with(301)
        self.assertEqual(len(self.hub.calls), 1)
        self.assertEqual(receipt["releases"][0]["status"], "published_verified")
        self.assertEqual(receipt["hub_revision"], head.sha)
        self.assertNotIn("unsafe-", json.dumps(receipt))

    def test_batch_head_rejects_unusable_hints_and_other_errors(self):
        for error in (
            self.lookup_error(403),
            self.lookup_error(503),
            self.lookup_error(**{"Retry-After": "301"}),
            self.lookup_error(**{"Retry-After": "bad"}),
            self.lookup_error(RateLimit="unsafe-invalid"),
            self.lookup_error(RateLimit='"api";r=0;t=1, "api";r=0;t=900'),
            self.lookup_error(RateLimit='"api";r=0;t=1 invalid'),
            self.lookup_error(RateLimit='invalid "api";r=0;t=1'),
            self.lookup_error(**{"Retry-After": "1, 900"}),
            self.lookup_error(RateLimit='"api";r=0;t=301'),
        ):
            with (
                self.subTest(error=error.response.status_code),
                patch.object(self.hub, "repo_info", side_effect=error) as lookup,
                patch.object(transport.time, "sleep") as wait,
            ):
                code, receipt = self.invoke("publish-inputs", "--upload")
                self.assertEqual(code, 1)
                lookup.assert_called_once()
                wait.assert_not_called()
                self.assertNotIn("hub_revision_retry", receipt)
                self.assertEqual(receipt["http_status"], error.response.status_code)
                self.assertEqual(receipt["releases"], [])
                self.assertNotIn("unsafe-", json.dumps(receipt))
        self.assertEqual(self.hub.calls, [])

    def test_batch_head_retry_keeps_interruptions_and_exhaustion_failed(self):
        with (
            patch.object(self.hub, "repo_info", side_effect=self.lookup_error()) as lookup,
            patch.object(transport.time, "sleep", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.invoke("publish-inputs", "--upload")
        lookup.assert_called_once()
        stopped = json.loads((self.work / "receipt.json").read_bytes())
        self.assertEqual(stopped["status"], "failed")
        self.assertEqual(stopped["releases"], [])
        self.assertEqual(stopped["hub_revision_retry"], {"http_status": 429, "wait_seconds": 301})
        for last in (self.lookup_error(), self.lookup_error(503), SimpleNamespace(sha="bad")):
            with (
                patch.object(transport.time, "sleep") as wait,
                patch.object(self.hub, "repo_info", side_effect=[self.lookup_error(), last]) as get,
            ):
                code, receipt = self.invoke("inventory-inputs")
                self.assertEqual(code, 1)
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["hub_revision_retry"], stopped["hub_revision_retry"])
                self.assertNotIn("hub_revision", receipt)
                self.assertEqual(receipt["releases"], [])
                self.assertNotIn("unsafe-", json.dumps(receipt))
                if isinstance(last, HfHubHTTPError):
                    self.assertEqual(receipt["http_status"], last.response.status_code)
                self.assertEqual(get.call_count, 2)
                wait.assert_called_once_with(301)

    def test_batch_head_never_retries_a_release_lookup_or_a_pinned_read(self):
        with (
            patch.object(transport.time, "sleep") as wait,
            patch.object(
                self.hub, "repo_info", side_effect=[self.hub.repo_info(), self.lookup_error()]
            ) as get,
        ):
            code, receipt = self.invoke("publish-inputs", "--upload")
            self.assertEqual(code, 1)
            self.assertEqual(receipt["releases"][0]["http_status"], 429)
            self.assertNotIn("hub_revision_retry", receipt)
            self.assertEqual(get.call_count, 2)
            get.reset_mock()
            code, receipt = self.invoke("inventory-inputs", "--revision", self.hub.head)
            self.assertEqual(code, 0)
            get.assert_not_called()
            wait.assert_not_called()
            self.assertNotIn("hub_revision_retry", receipt)
        self.assertEqual(self.hub.calls, [])

    def test_hub_throttle_status_is_preserved_at_both_inventory_boundaries(self):
        failure = self.lookup_error()
        with patch.object(transport, "inspect_input", side_effect=failure):
            code, receipt = self.invoke("inventory-inputs")
        self.assertEqual(code, 1)
        self.assertEqual(receipt["status"], "failed")
        item = receipt["releases"][0]
        self.assertEqual(item["status"], "failed")
        self.assertEqual(item["failure_type"], "HfHubHTTPError")
        self.assertEqual(item["http_status"], 429)
        self.assertIs(type(item["http_status"]), int)
        self.assertNotIn("unsafe-", json.dumps(receipt))
        self.hub.seed_payloads(self.payloads())
        with patch.object(transport, "known_outputs", side_effect=failure):
            code, receipt = self.invoke("inventory-inputs")
        self.assertEqual(code, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["releases"][0]["status"], "remote_verified")
        self.assertEqual(receipt["failure_type"], "HfHubHTTPError")
        self.assertEqual(receipt["http_status"], 429)
        self.assertIs(type(receipt["http_status"]), int)
        self.assertNotIn("unsafe-", json.dumps(receipt))

    def study_inputs(self, count=1):
        data = self.data
        urls = [x for x in pub.REVIEWED_DATA_SOURCES if "/FILES/RAW_FILES/" in x]
        sources = [
            transport.study.StudyFile(
                "MTBLS9306", url.split("MTBLS9306/")[-1], url, len(data), transport.digest(data)
            )
            for url in urls
            if "/MTBLS9306/" in url
        ][:count]
        self.assertEqual(len(sources), count)
        patch.object(transport.study, "plan", return_value=[sources]).start()
        self.manifest["objects"] = [
            {
                "cache_path": f"study/{i}.raw",
                "kind": "external_source",
                "path_in_repo": f"bronze/test/{i}.raw",
                "source_url": source.url,
                "sha256": source.expected_sha256,
                "size_bytes": len(data),
                "redistribution_basis": "Synthetic regression fixture",
                "review_binding": {
                    "native_algorithm": "SHA-256",
                    "native_checksum": source.expected_sha256,
                    "locator_sha256": transport.digest(source.url.encode()),
                    "decision": "approved_for_unchanged_public_preservation",
                    "provider_revision": 2,
                    "scientific_admission": False,
                },
            }
            for i, source in enumerate(sources)
        ]
        self.sync()
        return self.manifest["objects"]

    def test_study_resume_uses_the_exact_remaining_bytes_and_verifies_the_whole(self):
        [row] = self.study_inputs()
        data = self.data
        source = row["source_url"]
        expected = f"bytes 3-{len(data) - 1}/{len(data)}"

        def response(code, value, content_range=None):
            incoming = io.BytesIO(value)
            incoming.getcode = lambda: code
            incoming.getheader = lambda name: content_range if name == "Content-Range" else None
            incoming.geturl = lambda: source
            return incoming

        with patch.object(transport.acq.urllib.request, "build_opener") as opener:
            opened = opener.return_value.open
            opened.side_effect = [response(200, data[:3]), response(206, data[3:], expected)]
            result = self.publish(fetch=True, discard=True)
            self.assertEqual(opened.call_count, 2)
            self.assertEqual(opened.call_args_list[0].args[0], source)
            continuation = opened.call_args.args[0]
            self.assertEqual(continuation.full_url, source)
            self.assertEqual(continuation.get_header("Range"), "bytes=3-")
            self.assertEqual(self.publish(fetch=True)["status"], "already_published_verified")
            self.assertEqual(opened.call_count, 2)
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(self.hub.snapshots[self.hub.head][row["path_in_repo"]], data)
        self.assertFalse((self.cache / row["cache_path"]).exists())
        self.assertEqual(result["source_cache_cleanup"]["removed_files"], 1)
        [fetch] = result["source_fetches"]
        self.assertEqual(fetch["status"], "verified")
        self.assertEqual([v["received_bytes"] for v in fetch["attempts"]], [3, len(data) - 3])
        self.assertNotIn(source, json.dumps(fetch))

    def test_study_integrity_and_missing_review_are_never_retried(self):
        [row] = self.study_inputs()
        cache = self.cache / row["cache_path"]
        original = self.hub.head

        def altered(source, target, batch, **kwargs):
            target.write_bytes(b"x" * len(self.data))
            return source.url

        with patch.object(transport.acq, "download", side_effect=altered) as download:
            receipt = {}
            with self.assertRaises(pub.ReleaseError):
                self.publish(fetch=True, receipt=receipt, discard=True)
            self.assertEqual(download.call_count, 1)
            self.assertFalse(cache.exists())
            self.assertEqual(receipt["source_fetches"][0]["stage"], "verification")
            download.reset_mock()
            for key, value in (
                ("decision", "held"),
                ("provider_revision", 3),
                ("provider_revision", 2.0),
                ("native_algorithm", "unknown"),
                ("native_checksum", "a" * 64),
                ("scientific_admission", True),
                ("locator_sha256", "a" * 64),
            ):
                with self.subTest(key=key), patch.dict(row["review_binding"], {key: value}):
                    self.sync()
                    with self.assertRaises(pub.ReleaseError):
                        self.publish(fetch=True)
            for key, value in (
                ("review_binding", {}),
                ("review_binding", None),
                ("size_bytes", 42),
                ("sha256", "a" * 64),
            ):
                with self.subTest(key=key), patch.dict(row, {key: value}):
                    self.sync()
                    with self.assertRaises(pub.ReleaseError):
                        self.publish(fetch=True)
            download.assert_not_called()
        self.assertEqual(self.hub.head, original)

    def test_study_preexisting_partial_and_existing_cache_are_untouched(self):
        [row] = self.study_inputs()
        path = self.cache / row["cache_path"]
        path.parent.mkdir(parents=True)
        part = path.with_name(path.name + ".part")
        part.write_bytes(b"other")
        with patch.object(transport.acq, "download") as fetch:
            with self.assertRaises(pub.ReleaseError):
                self.publish(fetch=True)
            self.assertEqual(part.read_bytes(), b"other")
            part.unlink()
            path.write_bytes(b"mismatched")
            with self.assertRaises(pub.ReleaseError):
                self.publish(fetch=True)
            self.assertEqual(path.read_bytes(), b"mismatched")
            path.write_bytes(self.data)
            result = self.publish(fetch=True, discard=True)
            self.assertEqual(result["status"], "published_verified")
            self.assertEqual(path.read_bytes(), self.data)
            fetch.assert_not_called()

    def test_study_cache_never_supplies_missing_approval_or_provider_identity(self):
        [row] = self.study_inputs()
        path = self.cache / row["cache_path"]
        path.parent.mkdir(parents=True)
        path.write_bytes(self.data)
        head = self.hub.head
        with patch.object(transport.acq, "download") as download:
            for fetch in (False, True):
                with (
                    self.subTest(fetch=fetch),
                    patch.dict(row["review_binding"], {"decision": "held"}),
                ):
                    self.sync()
                    with self.assertRaises(pub.ReleaseError):
                        self.publish(fetch=fetch, discard=True)
                self.sync()
                with patch.object(transport.study, "plan", return_value=[]):
                    with self.assertRaises(pub.ReleaseError):
                        self.publish(fetch=fetch, discard=True)
            download.assert_not_called()
        self.assertEqual(self.hub.head, head)
        self.assertEqual(path.read_bytes(), self.data)

    def test_study_restart_from_zero_retains_the_unpublished_dry_cache(self):
        [row] = self.study_inputs()
        head = self.hub.head

        def response(payload):
            incoming = io.BytesIO(payload)
            incoming.geturl = lambda: row["source_url"]
            incoming.getcode = lambda: 200
            return incoming

        with patch.object(transport.acq.urllib.request, "build_opener") as opener:
            opened = opener.return_value.open
            opened.side_effect = [response(b"xx"), response(self.data)]
            result = self.publish(fetch=True, upload=False)
            self.assertEqual(opened.call_count, 2)
            self.assertEqual(opened.call_args.args[0].get_header("Range"), "bytes=2-")
            self.assertEqual(result["status"], "dry_run_verified")
            self.assertNotIn("source_cache_cleanup", result)
        self.assertEqual((self.cache / row["cache_path"]).read_bytes(), self.data)
        self.assertEqual(self.hub.head, head)

    def test_study_retry_exhaustion_rejects_a_final_short_response(self):
        [row] = self.study_inputs()
        head = self.hub.head

        def reply(request, **kwargs):
            first = isinstance(request, str)
            if not first:
                self.assertEqual(request.get_header("Range"), "bytes=2-")
            response = io.BytesIO(self.data[:2] if first else b"")
            response.geturl = lambda: row["source_url"]
            response.getcode = lambda: 200 if first else 206
            response.getheader = lambda name: f"bytes 2-{len(self.data) - 1}/{len(self.data)}"
            return response

        receipt = {}
        with patch.object(transport.acq.urllib.request, "build_opener") as opener:
            opener.return_value.open.side_effect = reply
            with self.assertRaisesRegex(pub.ReleaseError, "size mismatch"):
                self.publish(fetch=True, receipt=receipt)
            self.assertEqual(opener.return_value.open.call_count, 13)
        [fetch] = receipt["source_fetches"]
        self.assertEqual((fetch["status"], fetch["stage"]), ("failed", "verification"))
        self.assertEqual([t["received_bytes"] for t in fetch["attempts"]], [2] + [0] * 12)
        self.assertEqual(self.hub.head, head)
        self.assertFalse((self.cache / row["cache_path"]).exists())

    def test_study_wrong_resume_offset_never_promotes_or_commits(self):
        [row] = self.study_inputs()
        head = self.hub.head
        first = io.BytesIO(self.data[:3])
        first.geturl = lambda: row["source_url"]
        first.getcode = lambda: 200
        second = io.BytesIO(self.data[3:])
        second.geturl = first.geturl
        second.getcode = lambda: 206
        second.getheader = lambda name: f"bytes 2-{len(self.data) - 1}/{len(self.data)}"
        with patch.object(transport.acq.urllib.request, "build_opener") as opener:
            opener.return_value.open.side_effect = [first, second]
            with self.assertRaises(ValueError):
                self.publish(fetch=True)
            self.assertEqual(opener.return_value.open.call_count, 2)
        self.assertEqual(self.hub.head, head)
        self.assertFalse((self.cache / row["cache_path"]).exists())

    def test_study_changed_response_location_fails_before_cache_or_publication(self):
        [row] = self.study_inputs()
        original = self.hub.head

        def changed(source, target, batch, **kwargs):
            target.write_bytes(self.data)
            return "https://example.invalid/other"

        with patch.object(transport.acq, "download", side_effect=changed):
            with self.assertRaises(pub.ReleaseError):
                self.publish(fetch=True)
        self.assertFalse((self.cache / row["cache_path"]).exists())
        self.assertEqual(self.hub.head, original)

    def test_study_same_destination_race_fails_without_overwriting(self):
        [row] = self.study_inputs()
        existing = self.cache / row["cache_path"]

        def race(source, target, batch, **kwargs):
            existing.write_bytes(b"first")
            target.write_bytes(self.data)
            return source.url

        with patch.object(transport.acq, "download", side_effect=race):
            with self.assertRaises(FileExistsError):
                self.publish(fetch=True)
        self.assertEqual(existing.read_bytes(), b"first")

    def test_study_readers_refill_a_free_slot_and_keep_manifest_order(self):
        import threading

        rows = self.study_inputs(5)
        urls = [r["source_url"] for r in rows]
        first_pair = threading.Barrier(2, timeout=5)
        third = threading.Event()
        lock = threading.Lock()
        active = peak = 0

        def simulate(source, target, batch, **kwargs):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(active, peak)
            try:
                index = urls.index(source.url)
                if index < 2:
                    first_pair.wait()
                if index == 0:
                    self.assertTrue(third.wait(5), "reader waited for the whole pair")
                if index == 2:
                    third.set()
                target.write_bytes(self.data)
                return source.url
            finally:
                with lock:
                    active -= 1

        with patch.object(transport.acq, "download", side_effect=simulate) as fetch:
            result = self.publish(fetch=True, discard=True)
            self.assertEqual(fetch.call_count, len(rows))
        self.assertEqual((peak, active), (2, 0))
        self.assertEqual(result["status"], "published_verified")
        self.assertEqual(
            [(r["cache_path"], r["status"]) for r in result["source_fetches"]],
            [(r["cache_path"], "verified") for r in rows],
        )
        self.assertEqual(result["source_cache_cleanup"]["removed_files"], len(rows))

    def test_study_later_failure_drains_busy_reader_without_refilling(self):
        import threading

        rows = self.study_inputs(5)
        urls = [r["source_url"] for r in rows]
        observed = threading.Event()
        start = self.hub.head
        original = transport.record_http_status

        def record(entry, exc):
            original(entry, exc)
            if isinstance(exc, TimeoutError):
                observed.set()

        def simulate(source, target, batch, **kwargs):
            index = urls.index(source.url)
            if index == 0:
                self.assertTrue(observed.wait(5), "failure went unobserved")
            if index == 2:
                raise TimeoutError("provider detail")
            target.write_bytes(self.data)
            return source.url

        receipt = {}
        with (
            patch.object(transport, "record_http_status", side_effect=record),
            patch.object(transport.acq, "download", side_effect=simulate) as fetch,
            self.assertRaises(TimeoutError),
        ):
            self.publish(fetch=True, receipt=receipt, discard=True)
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(self.hub.head, start)
        self.assertEqual(
            [r["status"] for r in receipt["source_fetches"]], ["verified", "verified", "failed"]
        )
        self.assertEqual(receipt["source_cache_cleanup"]["newly_fetched_files"], 2)
        self.assertEqual(receipt["source_cache_cleanup"]["removed_files"], 0)
        self.assertNotIn("provider detail", json.dumps(receipt))
        for i, row in enumerate(rows):
            self.assertEqual((self.cache / row["cache_path"]).exists(), i < 2)

    def test_study_failure_stops_after_one_pair_without_publishing(self):
        import threading

        rows = self.study_inputs(3)
        start = self.hub.head
        barrier = threading.Barrier(2, timeout=5)
        observed = threading.Event()
        original = transport.record_http_status

        def record(entry, exc):
            original(entry, exc)
            observed.set()

        def simulate(source, target, batch, **kwargs):
            self.assertEqual(batch.limits, {"retries": 12, "timeout_seconds": 1200})
            self.assertEqual(batch.batch_id, "public-study-check")
            barrier.wait()
            if source.url == rows[0]["source_url"]:
                raise TimeoutError("provider detail")
            self.assertTrue(observed.wait(5))
            target.write_bytes(self.data)
            return source.url

        receipt = {}
        with (
            patch.object(transport, "record_http_status", side_effect=record),
            patch.object(transport.acq, "download", side_effect=simulate) as fetch,
        ):
            with self.assertRaises(TimeoutError):
                self.publish(fetch=True, receipt=receipt, discard=True)
            self.assertEqual(fetch.call_count, 2)
        self.assertEqual(self.hub.head, start)
        self.assertEqual([r["status"] for r in receipt["source_fetches"]], ["failed", "verified"])
        self.assertEqual(receipt["source_cache_cleanup"]["newly_fetched_files"], 1)
        self.assertEqual((self.cache / rows[1]["cache_path"]).read_bytes(), self.data)
        self.assertFalse((self.cache / rows[0]["cache_path"]).exists())
        self.assertFalse((self.cache / rows[2]["cache_path"]).exists())
        self.assertNotIn("provider detail", json.dumps(receipt))

    def test_study_duplicate_cache_or_insufficient_space_never_downloads(self):
        rows = self.study_inputs(2)
        with patch.object(transport.acq, "download") as fetch:
            with patch.dict(rows[1], {"cache_path": rows[0]["cache_path"]}):
                self.sync()
                with self.assertRaises(pub.ReleaseError):
                    self.publish(fetch=True)
            self.sync()
            with patch.object(transport.shutil, "disk_usage", return_value=SimpleNamespace(free=1)):
                with self.assertRaises(pub.ReleaseError):
                    self.publish(fetch=True)
            fetch.assert_not_called()

    def add_second_release(self):
        second = {
            **self.manifest,
            "release_id": "second",
            "objects": [{**self.row, "path_in_repo": "bronze/second/input.tsv"}],
        }
        (self.root / "second.json").write_bytes(encoded(second))
        self.config["input_releases"].append(
            {
                "id": "second",
                "manifest": "second.json",
                "manifest_sha256": transport.digest(encoded(second)),
                "mode": "publish",
                "consumer_stages": [],
            }
        )
        self.sync()

    def test_default_batch_picks_up_a_new_registration_once(self):
        self.add_second_release()
        releases = self.config["input_releases"]
        pending = releases.pop()
        self.sync()  # second.json exists on disk, outside the registered plan.
        flags = ("--fetch-sources", "--upload", "--discard-verified-source-cache")

        def check(command, expected):
            code, receipt = self.invoke(command, *(flags if command == "publish-inputs" else ()))
            self.assertEqual(code, 0)
            self.assertEqual(receipt["status"], "complete")
            self.assertEqual(receipt["plan_sha256"], self.plan.sha256)
            self.assertCountEqual(
                [(item["release_id"], item["status"]) for item in receipt["releases"]], expected
            )

        new = "published_verified"
        present = "already_published_verified"
        path = "bronze/second/input.tsv"
        check("publish-inputs", [("test", new)])
        self.assertNotIn(path, self.hub.snapshots[self.hub.head])
        self.assertEqual(len(self.hub.calls), 1)

        releases.append(pending)
        self.sync()
        check("publish-inputs", [("test", present), ("second", new)])
        self.assertEqual(self.hub.snapshots[self.hub.head][path], self.data)
        self.assertEqual(len(self.hub.calls), 2)
        check("inventory-inputs", [("test", "remote_verified"), ("second", "remote_verified")])
        check("publish-inputs", [("test", present), ("second", present)])
        self.assertEqual(len(self.hub.calls), 2)

    def study_plan(self):
        return transport.read_plan(TOOL_ROOT.parents[1], "research/experiments/pipeline.json")

    def test_queued_bronze_manifests_are_registered(self):
        # The plan reader already checks the ID, digest and any reuse revision.
        # Also check in the other direction for releases missing from the plan.
        plan = self.study_plan()
        registered = {release.path for release in plan.releases}
        for path in sorted((plan.root / "research/releases").glob("*/manifest.json")):
            name = path.relative_to(plan.root).as_posix()
            with self.subTest(manifest=name):
                manifest = transport.load_json(pub.local_path(plan.root, name).read_bytes())
                queued = (
                    manifest.get("preparation_status") == "source_qualified_awaiting_publication"
                )
                if "release_registered" not in manifest and not queued:
                    continue
                if not any(
                    obj.get("path_in_repo", "").startswith("bronze/")
                    for obj in transport.records(manifest.get("objects"))
                ):
                    continue
                if queued:
                    self.assertTrue(
                        name in registered, "Queued Bronze release missing from pipeline"
                    )
                if "release_registered" in manifest:
                    self.assertIs(
                        manifest["release_registered"],
                        name in registered,
                        "Bronze registration flag disagrees with pipeline",
                    )

    def study_groups(self, plan):
        return [r for r in plan.releases if r.id.startswith("2026-12-27-mtbls5430-raw-batch-")]

    def test_study_turn_reaches_all_groups_without_changing_the_selection(self):
        plan = self.study_plan()
        groups = self.study_groups(plan)
        prefix = [r for r in plan.releases if r not in groups]
        releases = prefix + groups
        self.assertEqual(
            [r.id for r in groups],
            [f"2026-12-27-mtbls5430-raw-batch-{i:02d}" for i in range(3, 17)],
        )
        # With no listed groups, each group leads once in 14 consecutive
        # workflow numbers. An unrelated approval still goes first.
        selected = [*releases, self.release]
        first = []
        for turn in range(1, 15):
            queue = transport.publication_order(selected, set(), str(turn))
            self.assertEqual(queue[:-14], [*prefix, self.release])
            self.assertCountEqual([id(r) for r in queue], [id(r) for r in selected])
            first.append(queue[-14].id)
            self.assertEqual(queue, transport.publication_order(selected, set(), str(turn + 14)))
        self.assertCountEqual(first, [r.id for r in groups])
        self.assertEqual(selected, [*prefix, *groups, self.release])

    def test_study_turn_stays_in_scope(self):
        groups = self.study_groups(self.study_plan())
        for number in ("", "0", "+4", "4 ", "１２", "9" * 100):
            self.assertEqual(transport.publication_order(groups, set(), number), groups)
        for changed in (
            groups[:-1],
            [replace(groups[0], mode="reuse"), *groups[1:]],
            [replace(groups[0], consumers=["Other"]), *groups[1:]],
            [replace(groups[0], content=b"changed"), *groups[1:]],
            [*groups, replace(self.release, manifest=groups[0].manifest)],
        ):
            self.assertEqual(transport.publication_order(changed, set(), "1"), changed)

    def test_study_turn_preserves_order_on_cache_only_or_output_only_overlap(self):
        groups = self.study_groups(self.study_plan())
        original = groups[0].manifest["objects"][0]
        for field in ("cache_path", "path_in_repo"):
            with self.subTest(field=field):
                extra = copy.deepcopy(original)
                extra["path_in_repo"] = "bronze/test/separate.raw"
                extra["cache_path"] = "inputs/test/separate.raw"
                extra[field] = original[field]
                manifest = {**self.manifest, "objects": [extra]}
                release = replace(self.release, manifest=manifest, content=encoded(manifest))
                self.assertTrue(
                    set(pub.generated_paths(manifest)).isdisjoint(
                        pub.generated_paths(groups[0].manifest)
                    )
                )
                selected = [*groups, release]
                self.assertEqual(transport.publication_order(selected, set(), "1"), selected)

    def test_study_turn_rechecks_hints_then_records_the_actual_interrupted_order(self):
        plan = self.study_plan()
        groups = self.study_groups(plan)
        selected = [*groups, self.release]
        marker = pub.generated_paths(groups[4].manifest)[1]
        listing = [SimpleNamespace(rfilename=marker), SimpleNamespace(rfilename="irrelevant")]
        head = SimpleNamespace(sha=self.hub.head, private=False, siblings=listing)
        observed = []

        def stop(_read, _write, _plan, release, *_args, **_kwargs):
            observed.append(release.id)
            if len(observed) == 3:
                raise KeyboardInterrupt
            raise pub.ReleaseError("listing alone grants no credit")

        direct = replace(plan, releases=selected)
        with (
            patch.dict("os.environ", GITHUB_RUN_NUMBER="1"),
            patch.object(transport, "read_plan", return_value=direct),
            patch.object(self.hub, "repo_info", return_value=head) as lookup,
            patch.object(transport, "publish_input", side_effect=stop),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.invoke("publish-inputs", "--upload", "--fetch-sources")
        lookup.assert_called_once()
        self.assertEqual(observed, [groups[4].id, self.release.id, groups[5].id])
        partial = json.loads((self.work / "receipt.json").read_bytes())
        self.assertEqual(partial["status"], "failed")
        self.assertEqual([r["release_id"] for r in partial["releases"]], observed[:2])
        self.assertEqual([r["status"] for r in partial["releases"]], ["failed", "failed"])
        self.assertNotIn("irrelevant", json.dumps(partial))
        self.assertNotIn(marker, json.dumps(partial))

    def test_study_turn_preserves_inventory_dry_run_and_explicit_revision_order(self):
        plan = self.study_plan()
        groups = self.study_groups(plan)
        direct = replace(plan, releases=groups)
        for command, flags in (
            ("inventory-inputs", ["--fetch-sources", "--upload"]),
            ("publish-inputs", ["--fetch-sources"]),
            ("publish-inputs", ["--upload"]),
            ("publish-inputs", ["--upload", "--fetch-sources", "--revision", self.hub.head]),
        ):
            observed = []

            def record(release, observed=observed):
                observed.append(release.id)
                return {"release_id": release.id, "status": "test"}

            with (
                self.subTest(command=command, flags=flags),
                patch.dict("os.environ", GITHUB_RUN_NUMBER="1"),
                patch.object(transport, "read_plan", return_value=direct),
                patch.object(transport, "known_outputs", return_value=[]),
                patch.object(transport, "inspect_input", side_effect=lambda *a: record(a[2])),
                patch.object(transport, "publish_input", side_effect=lambda *a, **kw: record(a[3])),
            ):
                code, receipt = self.invoke(command, *flags)
                self.assertEqual(code, 0)
                self.assertEqual(observed, [r.id for r in groups])
                self.assertEqual([r["release_id"] for r in receipt["releases"]], observed)

    def test_interrupt_keeps_only_finished_releases_and_never_reuses_the_receipt(self):
        self.add_second_release()
        dest = self.work / "receipt.json"
        for command, operation in (
            ("publish-inputs", "publish_input"),
            ("inventory-inputs", "inspect_input"),
        ):
            with self.subTest(command=command):
                dest.write_bytes(encoded({"status": "complete", "releases": ["unrelated"]}))
                fn = getattr(transport, operation)
                calls = 0

                def interrupt(*args, fn=fn, **kwargs):
                    nonlocal calls
                    calls += 1
                    if calls == 2:
                        raise KeyboardInterrupt
                    return fn(*args, **kwargs)

                with patch.object(transport, operation, side_effect=interrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        self.invoke(command, "--upload")
                partial = json.loads(dest.read_bytes())
                self.assertEqual(partial["status"], "failed")
                self.assertEqual(partial["source_revision"], SOURCE)
                self.assertEqual(partial["plan_sha256"], self.plan.sha256)
                self.assertEqual(partial["command"], command)
                self.assertEqual([r["release_id"] for r in partial["releases"]], ["test"])
                head = self.hub.head
                if command == "publish-inputs":
                    self.assertEqual(partial["releases"][0]["hub_commit"], head)
                    partial["releases"][0]["hub_commit"] = "f" * 40
                    dest.write_bytes(encoded(partial))
                    code, complete = self.invoke(command, "--upload")
                    self.assertEqual(code, 0)
                    first, last = complete["releases"]
                    self.assertEqual(first["status"], "already_published_verified")
                    self.assertEqual(first["hub_verified_revision"], head)
                    self.assertEqual(last["status"], "published_verified")
                    self.assertEqual(last["hub_parent_commit"], head)
                else:
                    self.assertEqual(partial["hub_revision"], head)
                    self.assertEqual(self.invoke(command)[0], 0)

    def test_interrupted_receipt_write_keeps_the_last_failed_snapshot(self):
        dest = self.work / "receipt.json"
        original = pub.write_receipt

        def stop(path, doc):
            if doc["status"] == "complete":
                path.write_bytes(b"{")
                raise KeyboardInterrupt
            original(path, doc)

        with patch.object(pub, "write_receipt", side_effect=stop):
            with self.assertRaises(KeyboardInterrupt):
                self.invoke("publish-inputs", "--upload")
        failed = json.loads(dest.read_bytes())
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["releases"][0]["hub_commit"], self.hub.head)
        self.assertEqual(list(self.work.glob(".receipt-*")), [])

    def test_initial_lookup_stop_leaves_failed_receipts_on_new_and_repeat_runs(self):
        dest = self.work / "receipt.json"
        for command in ("publish-inputs", "inventory-inputs"):
            for previous in (False, True):
                with self.subTest(command=command, previous=previous):
                    dest.unlink(missing_ok=True)
                    if previous:
                        dest.write_bytes(encoded({"status": "complete", "releases": ["old"]}))
                    with patch.object(self.hub, "repo_info", side_effect=KeyboardInterrupt):
                        with self.assertRaises(KeyboardInterrupt):
                            self.invoke(command)
                    self.assertEqual(
                        json.loads(dest.read_bytes()),
                        {"command": command, "schema_version": 1, "status": "failed"},
                    )

    def test_first_snapshot_interruption_cannot_leave_a_stale_success(self):
        dest = self.work / "receipt.json"
        for command in ("publish-inputs", "inventory-inputs"):
            with self.subTest(command=command):
                dest.write_bytes(encoded({"status": "complete", "source_revision": SOURCE}))
                with patch.object(pub, "write_receipt", side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        self.invoke(command)
                self.assertFalse(dest.exists())

    def test_batch_never_removes_a_directory_to_make_room_for_receipts(self):
        dest = self.work / "receipt.json"
        dest.mkdir()
        with patch.object(self.hub, "repo_info") as lookup:
            self.assertEqual(self.invoke("publish-inputs", "--upload"), (1, None))
            lookup.assert_not_called()
        self.assertTrue(dest.is_dir())

    def test_replaced_destination_is_rechecked_before_progress_rename(self):
        target = self.work / "untouched"
        target.write_bytes(b"preserve")
        path = self.work / "evidence" / "receipt.json"
        original = pub.write_receipt

        def write(staged, doc):
            original(staged, doc)
            path.symlink_to(target)

        with patch.object(pub, "write_receipt", side_effect=write):
            with self.assertRaises(pub.ReleaseError):
                transport.write_input_receipt(path, {"status": "failed"})
        self.assertTrue(path.is_symlink())
        self.assertEqual(target.read_bytes(), b"preserve")
        self.assertEqual(list(path.parent.glob(".receipt-*")), [])

    def test_early_stop_discards_stale_success_before_the_first_release(self):
        dest = self.work / "receipt.json"
        dest.write_bytes(encoded({"status": "complete"}))
        with patch.object(transport, "publish_input", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.invoke("publish-inputs", "--upload")
        snapshot = json.loads(dest.read_bytes())
        self.assertEqual(snapshot["status"], "failed")
        self.assertEqual(snapshot["releases"], [])
        self.assertEqual(snapshot["hub_revision"], self.hub.head)

    def test_source_http_failure_is_safe_and_independent_releases_continue(self):
        self.add_second_release()
        self.external()
        failure = HTTPError(
            "https://example.invalid/private?credential=unsafe-url-detail",
            403,
            "unsafe-exception-detail",
            {"Authorization": "unsafe-header-detail"},
            io.BytesIO(b"unsafe-response-body"),
        )
        self.addCleanup(failure.close)
        with patch.object(pub, "build_opener") as opener:
            opener.return_value.open.side_effect = failure
            code, receipt = self.invoke("publish-inputs", "--fetch-sources", "--upload")
        self.assertEqual(code, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(
            [r["status"] for r in receipt["releases"]], ["failed", "published_verified"]
        )
        self.assertEqual(receipt["releases"][0]["failure_type"], "HTTPError")
        self.assertEqual(receipt["releases"][0]["http_status"], 403)
        self.assertIs(type(receipt["releases"][0]["http_status"]), int)
        self.assertNotIn("unsafe-", json.dumps(receipt))
        self.assertFalse((self.cache / "external/input.tsv").exists())
        self.assertIn("releases/second/provenance.json", self.hub.snapshots[self.hub.head])
        with patch.object(self.hub, "repo_info", side_effect=failure):
            code, receipt = self.invoke("inventory-inputs")
        self.assertEqual(code, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["failure_type"], "HTTPError")
        self.assertEqual(receipt["http_status"], 403)
        self.assertNotIn("unsafe-", json.dumps(receipt))

    def test_source_retry_exhaustion_retains_all_attempts_and_next_release_continues(self):
        second = {
            **self.manifest,
            "release_id": "second",
            "objects": [{**self.row, "path_in_repo": "bronze/second/input.tsv"}],
        }
        (self.root / "second.json").write_bytes(encoded(second))
        self.config["input_releases"].append(
            {
                "id": "second",
                "manifest": "second.json",
                "manifest_sha256": transport.digest(encoded(second)),
                "mode": "publish",
                "consumer_stages": [],
            }
        )
        row = self.external()
        failures = [
            URLError(socket.gaierror(socket.EAI_AGAIN, "unsafe-dns")),
            HTTPError("https://example.invalid/unsafe-url", 503, "unsafe-message", {}, None),
            URLError(TimeoutError("unsafe-timeout")),
        ]
        self.addCleanup(failures[1].close)
        with (
            patch.object(pub, "build_opener") as opener,
            patch.object(transport.time, "sleep") as wait,
        ):
            opener.return_value.open.side_effect = failures
            code, receipt = self.invoke("publish-inputs", "--fetch-sources", "--upload")
        self.assertEqual(code, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(
            [r["status"] for r in receipt["releases"]], ["failed", "published_verified"]
        )
        self.assertEqual(opener.return_value.open.call_count, 3)
        self.assertEqual(wait.call_args_list, [call(1), call(2)])
        failed = receipt["releases"][0]
        self.assertEqual(failed["failure_type"], "URLError")
        self.assertEqual(failed["source_fetches"][0]["cache_path"], row["cache_path"])
        attempts = failed["source_fetches"][0]["attempts"]
        self.assertEqual([a["attempt"] for a in attempts], [1, 2, 3])
        self.assertEqual([a["retry_scheduled"] for a in attempts], [True, True, False])
        self.assertEqual(attempts[0]["reason_type"], "gaierror")
        self.assertEqual(attempts[0]["errno"], socket.EAI_AGAIN)
        self.assertEqual(attempts[1]["http_status"], 503)
        self.assertEqual(attempts[2]["reason_type"], "TimeoutError")
        self.assertNotIn("retry_delay_seconds", attempts[2])
        self.assertNotIn("unsafe-", json.dumps(receipt))
        self.assertFalse((self.cache / row["cache_path"]).exists())
        self.assertFalse((self.cache / (row["cache_path"] + ".part")).exists())
        self.assertEqual(len(self.hub.calls), 1)
        self.assertIn("releases/second/provenance.json", self.hub.snapshots[self.hub.head])

    def test_cli_reports_selection_errors_and_does_not_overwrite_sources(self):
        code, receipt = self.invoke("publish-inputs", "--release", "unregistered")
        self.assertEqual(code, 1)
        self.assertEqual(receipt["failure_type"], "ReleaseError")
        code, _ = self.invoke("download-input")
        self.assertEqual(code, 1)
        code, _ = self.invoke("publish-bundle")
        self.assertEqual(code, 1)
        previous = (self.root / "plan.json").read_bytes()
        code, _ = self.invoke("publish-inputs", "--receipt", str(self.root / "plan.json"))
        self.assertEqual(code, 1)
        self.assertEqual((self.root / "plan.json").read_bytes(), previous)


class PublicReadTests(unittest.TestCase):
    def test_official_download_is_explicitly_public_and_pinned(self):
        with patch("huggingface_hub.hf_hub_download", return_value="/tmp/pinned-cache") as fetch:
            self.assertEqual(
                pub.public_download(pub.HUB_REPOSITORY, "input.tsv", SOURCE),
                Path("/tmp/pinned-cache"),
            )
        self.assertEqual(
            fetch.call_args.kwargs, {"repo_type": "dataset", "revision": SOURCE, "token": False}
        )


class OutputTransportTests(unittest.TestCase):
    setUp = TransportTests.setUp
    sync = TransportTests.sync
    invoke = TransportTests.invoke

    def bundle(self, *, name="bundle", source=SOURCE, failed=0, provenance="first"):
        root = self.work / name
        root.mkdir()
        for filename in transport.TOP_OUTPUTS:
            (root / filename).write_bytes(encoded({"fixture": filename}))
        (root / "config.json").write_bytes(self.plan.content)
        (root / "arrivals.json").write_bytes(encoded({"inputs": [], "provenance": provenance}))
        (root / "run.json").write_bytes(encoded({"run_id": "sha256:" + "b" * 64}))
        (root / "result.json").write_bytes(encoded({"counts": {"failed": failed}}))
        manifest = {
            "schema_version": 1,
            "role": "output",
            "analysis_id": "c" * 64,
            "source_revision": source,
            "plan_sha256": self.plan.sha256,
            "input_receipts_sha256": transport.digest((root / "arrivals.json").read_bytes()),
            "run_id": "sha256:" + "b" * 64,
            "run_sha256": transport.digest((root / "run.json").read_bytes()),
            "execution_code_sha256": {},
            "objects": [
                {
                    "relative_path": path.name,
                    "size_bytes": path.stat().st_size,
                    "sha256": transport.digest(path.read_bytes()),
                }
                for path in sorted(root.iterdir())
            ],
        }
        (root / "output-manifest.json").write_bytes(encoded(manifest))
        return root, manifest

    def publish(self, bundle, *, source=SOURCE, upload=True, receipt=None):
        with patch.object(transport, "validate_semantics"):
            return transport.publish_bundle(
                self.hub, self.hub, self.plan, bundle, [], source, upload, receipt
            )

    def test_output_allowlist_rejects_invalid_types_duplicates_paths_and_limits(self):
        _, manifest = self.bundle()
        transport.output_rows(manifest)
        for changes in (
            {"schema_version": True},
            {"role": "input"},
            {"run_id": "unbound"},
            {"objects": manifest["objects"][:-1]},
            {"objects": manifest["objects"] + [manifest["objects"][0]]},
            {"objects": [{**row, "size_bytes": pub.SMALL_FILE} for row in manifest["objects"]]},
            {"objects": [manifest["objects"][0]] * 601},
        ):
            with self.subTest(changes=changes), self.assertRaises(pub.ReleaseError):
                transport.output_rows({**manifest, **changes})
        for field, value in (
            ("relative_path", "uploaded.py"),
            ("relative_path", "../outside"),
            ("size_bytes", True),
            ("sha256", "invalid"),
        ):
            rows = copy.deepcopy(manifest["objects"])
            rows[0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(pub.ReleaseError):
                transport.output_rows({**manifest, "objects": rows})

    def test_output_manifest_fits_the_inventory_reader_before_upload(self):
        bundle, _ = self.bundle()
        path = bundle / "output-manifest.json"
        raw = path.read_bytes().ljust(transport.MAX_RECORD)
        path.write_bytes(raw + b" ")
        with patch.object(self.hub, "repo_info", wraps=self.hub.repo_info) as contact:
            with self.assertRaises(pub.ReleaseError):
                self.publish(bundle)
            contact.assert_not_called()
        self.assertEqual(self.hub.calls, [])
        path.write_bytes(raw)
        self.assertEqual(self.publish(bundle)["status"], "published_verified")
        with patch.object(transport, "validate_semantics"):
            known = transport.known_outputs(self.hub, self.plan, self.hub.head)
        self.assertEqual(len(known), 1)
        self.assertTrue(known[0]["completion_eligible"])

    def test_bundle_snapshots_are_bytes_and_require_current_semantic_validation(self):
        bundle, manifest = self.bundle()
        with patch.object(transport, "validate_semantics") as validate:
            observed, payloads = transport.validate_bundle(self.plan, bundle, [], SOURCE)
        self.assertEqual(observed, manifest)
        validate.assert_called_once_with(self.plan.root, bundle, [], require_current=True)
        self.assertTrue(all(isinstance(p.content, bytes) for p in payloads))
        preserved = {p.path_in_repo: p.content for p in payloads}
        (bundle / "report.md").write_bytes(b"changed after snapshot")
        self.assertEqual({p.path_in_repo: p.content for p in payloads}, preserved)

    def test_bundle_rejects_extra_missing_or_mutated_files_and_source_bindings(self):
        bundle, manifest = self.bundle()
        with self.assertRaisesRegex(pub.ReleaseError, "clean source"):
            transport.validate_bundle(self.plan, bundle, [], "d" * 40)
        (bundle / "unexpected.txt").write_bytes(b"extra")
        with self.assertRaisesRegex(pub.ReleaseError, "inventory"):
            transport.validate_bundle(self.plan, bundle, [], SOURCE)
        (bundle / "unexpected.txt").unlink()
        (bundle / "report.md").write_bytes(b"mutated")
        with self.assertRaises(pub.ReleaseError):
            transport.validate_bundle(self.plan, bundle, [], SOURCE)
        # Rehashing a changed arrival file cannot bypass the explicit receipt binding.
        for name in ("report.md", "arrivals.json"):
            (bundle / name).write_bytes(encoded({"changed": name}))
        for row in manifest["objects"]:
            data = (bundle / row["relative_path"]).read_bytes()
            row.update(size_bytes=len(data), sha256=transport.digest(data))
        (bundle / "output-manifest.json").write_bytes(encoded(manifest))
        with self.assertRaisesRegex(pub.ReleaseError, "hash binding"):
            transport.validate_bundle(self.plan, bundle, [], SOURCE)

    def test_immutable_output_publication_and_new_source_retry_preserve_original_run(self):
        bundle, _ = self.bundle()
        first = self.publish(bundle)
        self.assertEqual(first["status"], "published_verified")
        self.assertTrue(first["completion_eligible"])
        original = dict(self.hub.snapshots[self.hub.head])
        second, _ = self.bundle(
            name="new-source", source="d" * 40, provenance="different Git and Hub snapshot"
        )
        again = self.publish(second, source="d" * 40)
        self.assertEqual(again["status"], "already_published_verified")
        self.assertEqual(self.hub.snapshots[self.hub.head], original)
        self.assertEqual(len(self.hub.calls), 1)
        with patch.object(transport, "validate_semantics"):
            known = transport.known_outputs(self.hub, self.plan, self.hub.head)
        self.assertEqual(len(known), 1)
        self.assertEqual(known[0]["source_revision"], SOURCE)
        self.assertTrue(known[0]["completion_eligible"])

    def test_output_failure_count_is_a_nonnegative_integer_before_publication(self):
        for number, counts in enumerate(
            (None, [], {}, {"failed": False}, {"failed": 0.0}, {"failed": -1}, {"failed": "0"})
        ):
            bundle, manifest = self.bundle(name=f"bad-count-{number}")
            raw = encoded({"counts": counts})
            (bundle / "result.json").write_bytes(raw)
            row = next(r for r in manifest["objects"] if r["relative_path"] == "result.json")
            row.update(size_bytes=len(raw), sha256=transport.digest(raw))
            (bundle / "output-manifest.json").write_bytes(encoded(manifest))
            with (
                self.subTest(counts=counts),
                self.assertRaisesRegex(pub.ReleaseError, "failure count"),
            ):
                self.publish(bundle)
        self.assertEqual(self.hub.calls, [])
        self.assertEqual(self.hub.reads, [])

    def test_failed_attempts_are_retained_separately_without_blocking_retry(self):
        failed, _ = self.bundle(failed=1)
        receipt = self.publish(failed)
        self.assertFalse(receipt["completion_eligible"])
        self.assertTrue(receipt["prefix"].startswith("gold/experiment-attempts/"))
        self.assertEqual(transport.known_outputs(self.hub, self.plan, self.hub.head), [])
        passed, _ = self.bundle(name="retry", provenance="later retry")
        good = self.publish(passed)
        self.assertTrue(good["completion_eligible"])
        self.assertEqual(len(self.hub.calls), 2)
        self.assertEqual(self.publish(failed)["status"], "already_published_verified")

    def test_output_orphans_extra_files_and_partial_commits_fail_closed(self):
        bundle, manifest = self.bundle()
        prefix = f"gold/experiments/test-experiment/{manifest['analysis_id']}"
        self.hub.seed({prefix + "/orphan.txt": b"do not overwrite"})
        with self.assertRaises(pub.ReleaseError):
            self.publish(bundle)
        with self.assertRaises(pub.ReleaseError):
            transport.known_outputs(self.hub, self.plan, self.hub.head)
        self.assertEqual(self.hub.calls, [])
        self.hub.snapshots[self.hub.head].clear()
        self.publish(bundle)
        self.hub.seed({prefix + "/unregistered.py": b"never executable"})
        with patch.object(transport, "validate_semantics"):
            with self.assertRaisesRegex(pub.ReleaseError, "inventory"):
                transport.inspect_output(self.hub, self.plan, self.hub.head, prefix)
        self.assertEqual(len(self.hub.calls), 1)

    def test_new_completed_output_cannot_overfill_the_receiving_inventory(self):
        bundle, _ = self.bundle()
        previous = self.publish(bundle)
        self.hub.seed(
            {
                f"gold/experiments/test-experiment/{i:064x}/output-manifest.json": b"{}"
                for i in range(99)
            }
        )
        self.assertEqual(self.publish(bundle)["status"], "already_published_verified")
        new, manifest = self.bundle(name="next-analysis")
        self.assertNotEqual(previous["analysis_id"], "f" * 64)
        (new / "output-manifest.json").write_bytes(encoded({**manifest, "analysis_id": "f" * 64}))
        for upload in (False, True):
            with self.subTest(upload=upload), self.assertRaisesRegex(pub.ReleaseError, "capacity"):
                self.publish(new, upload=upload)
        self.assertEqual(len(self.hub.calls), 1)
        failed, _ = self.bundle(name="attempt", failed=1)
        self.assertFalse(self.publish(failed)["completion_eligible"])
        self.assertEqual(len(self.hub.calls), 2)
        # The 100th addition remains within the original read bound.
        del self.hub.snapshots[self.hub.head][
            f"gold/experiments/test-experiment/{0:064x}/output-manifest.json"
        ]
        self.assertTrue(self.publish(new)["completion_eligible"])
        with patch.object(transport, "_inspect_output_files", return_value={}):
            self.assertEqual(len(transport.known_outputs(self.hub, self.plan, self.hub.head)), 100)

    def test_output_inventory_rejects_unregistered_paths_and_excessive_batches(self):
        self.hub.seed({"gold/experiments/test-experiment/foreign.txt": b"x"})
        with self.assertRaisesRegex(pub.ReleaseError, "unregistered"):
            transport.known_outputs(self.hub, self.plan, self.hub.head)
        self.hub.snapshots[self.hub.head].clear()
        self.hub.seed(
            {
                f"gold/experiments/test-experiment/{i:064x}/output-manifest.json": b"{}"
                for i in range(101)
            }
        )
        with self.assertRaisesRegex(pub.ReleaseError, "bounded"):
            transport.known_outputs(self.hub, self.plan, self.hub.head)

    def test_output_inventory_lists_once_and_verifies_every_analysis_at_that_revision(self):
        bundle, manifest = self.bundle()
        first = self.publish(bundle)
        (bundle / "output-manifest.json").write_bytes(
            encoded({**manifest, "analysis_id": "a" * 64})
        )
        second = self.publish(bundle)
        revision = self.hub.head
        self.hub.lfs.add(first["prefix"] + "/report.md")
        self.hub.reads.clear()
        self.hub.downloads.clear()
        with (
            patch.object(self.hub, "list_repo_tree", wraps=self.hub.list_repo_tree) as listing,
            patch.object(transport, "validate_semantics") as validate,
        ):
            outputs = transport.known_outputs(self.hub, self.plan, revision)
        listing.assert_called_once_with(
            pub.HUB_REPOSITORY,
            path_in_repo="gold/experiments/test-experiment",
            recursive=True,
            repo_type="dataset",
            revision=revision,
        )
        self.assertEqual(self.hub.reads, [revision, revision])
        self.assertEqual([o["prefix"] for o in outputs], [second["prefix"], first["prefix"]])
        self.assertEqual([o["hub_revision"] for o in outputs], [revision, revision])
        self.assertCountEqual(
            self.hub.downloads, [(revision, p) for p in self.hub.snapshots[revision]]
        )
        self.assertEqual(validate.call_count, 2)

    def test_output_inventory_rejects_bad_parent_entries_before_download(self):
        bundle, manifest = self.bundle()
        prefix = self.publish(bundle)["prefix"]
        revision = self.hub.head
        self.hub.downloads.clear()

        def entry(path):
            return RepoFile(path=path, size=0, oid="0" * 40)

        row = entry(prefix + "/output-manifest.json")
        for entries, error in (
            ([], "empty"),
            ([RepoFolder(path=prefix, oid="1" * 40)], "empty"),
            ([entry(manifest["analysis_id"] + "/report.md")], "unregistered"),
            ([entry(prefix + "/")], "unregistered"),
            ([row, row], "missing or duplicate"),
            ([entry(f"{prefix}/{i}") for i in range(602)], "bounded"),
        ):
            with (
                self.subTest(error=error, count=len(entries)),
                patch.object(self.hub, "list_repo_tree", return_value=iter(entries)),
                self.assertRaisesRegex(pub.ReleaseError, error),
            ):
                transport.known_outputs(self.hub, self.plan, revision)
        self.assertEqual(self.hub.downloads, [])

    def test_output_readback_reuses_single_immutable_inventory(self):
        bundle, manifest = self.bundle()
        published = self.publish(bundle)
        self.hub.reads.clear()
        self.hub.downloads.clear()
        with patch.object(transport, "validate_semantics") as validator:
            receipt = transport.inspect_output(
                self.hub, self.plan, self.hub.head, published["prefix"]
            )
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(self.hub.reads, [self.hub.head])
        self.assertEqual(len(self.hub.downloads), len(manifest["objects"]) + 1)
        self.assertEqual(
            set(self.hub.downloads),
            {
                (self.hub.head, published["prefix"] + "/" + name)
                for name in ["output-manifest.json"]
                + [row["relative_path"] for row in manifest["objects"]]
            },
        )
        validator.assert_called_once()

    def test_output_remote_hash_identity_and_semantics_are_verified_before_dedup(self):
        bundle, manifest = self.bundle()
        result = self.publish(bundle)
        prefix = result["prefix"]
        self.hub.seed({prefix + "/report.md": b"forged report"})
        with self.assertRaisesRegex(pub.ReleaseError, "output hash"):
            transport.inspect_output(self.hub, self.plan, self.hub.head, prefix)
        self.hub.seed({prefix + "/report.md": (bundle / "report.md").read_bytes()})
        with patch.object(transport, "validate_semantics", side_effect=ValueError("forged claim")):
            with self.assertRaisesRegex(ValueError, "forged claim"):
                transport.inspect_output(self.hub, self.plan, self.hub.head, prefix)
        altered = dict(manifest, analysis_id="e" * 64)
        self.hub.seed({prefix + "/output-manifest.json": encoded(altered)})
        with patch.object(transport, "validate_semantics"):
            with self.assertRaisesRegex(pub.ReleaseError, "immutable destination"):
                transport.inspect_output(self.hub, self.plan, self.hub.head, prefix)

    def test_output_dry_run_private_repo_and_failed_readback_receipt(self):
        bundle, _ = self.bundle()
        self.assertEqual(self.publish(bundle, upload=False)["status"], "dry_run_verified")
        self.assertEqual(self.hub.calls, [])
        self.hub.private = True
        with self.assertRaisesRegex(pub.ReleaseError, "public"):
            self.publish(bundle)
        self.hub.private = False
        self.hub.corrupt_readback = True
        receipt = {}
        with self.assertRaises(pub.ReleaseError):
            self.publish(bundle, receipt=receipt)
        self.assertEqual(receipt["hub_commit"], self.hub.head)

    def test_cli_can_publish_all_held_bundle_with_no_input_receipts(self):
        bundle, _ = self.bundle()
        with patch.object(transport, "validate_semantics") as validator:
            code, receipt = self.invoke("publish-bundle", "--bundle", str(bundle), "--upload")
        self.assertEqual(code, 0)
        self.assertEqual(receipt["status"], "published_verified")
        validator.assert_called_once_with(self.plan.root, bundle, [], require_current=True)


class RealValidatorTransportTests(unittest.TestCase):
    """Use the real all-held planner; only the isolated central rendering boundary is faked."""

    def test_published_venom_identity_rejects_changed_and_missing_remote_objects(self):
        root = TOOL_ROOT.parents[1]
        plan = transport.read_plan(root, "research/experiments/pipeline.json")
        release = next(r for r in plan.releases if r.id == "2026-12-13-venom-source-contracts")
        revision = "4cdaf92ff3c20d8e1145cb48c9a365aba1511623"
        self.assertEqual(release.consumers, [])
        original_provenance = (
            root
            / "research/qualification/study-pipeline-2026-12-18/published-venom-provenance.json"
        ).read_bytes()
        self.assertEqual(
            transport.digest(original_provenance),
            "e99fa506feff530d3fc18153cfca92cc8afc01ef791bbbe52942640f6c9f93b8",
        )
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            hub = Hub(work / "hub-cache")
            hub.head = revision
            hub.snapshots = {hub.head: {}}
            hub.seed_payloads(transport.expectations(plan, release, work / "unused"))
            manifest_path, provenance_path = pub.generated_paths(release.manifest)
            hub.seed({provenance_path: original_provenance})
            with patch.object(pub, "public_download", side_effect=hub.download):
                receipt = transport.inspect_input(hub, plan, release, revision, SOURCE)
                self.assertEqual(receipt["status"], "remote_verified")
                self.assertEqual(receipt["hub_revision"], revision)
                for name in (
                    manifest_path,
                    "releases/2026-12-13-venom-source-contracts/code/t06_toxicology_reference_audit.py",
                    "releases/2026-12-13-venom-source-contracts/code/test_t06_toxicology_reference_audit.py",
                    provenance_path,
                ):
                    with self.subTest(changed=name):
                        original = hub.snapshots[hub.head][name]
                        if name == provenance_path:
                            changed = json.loads(original)
                            changed["manifest_sha256"] = "0" * 64
                            hub.snapshots[hub.head][name] = encoded(changed)
                        else:
                            hub.snapshots[hub.head][name] = original + b"changed"
                        with self.assertRaises(pub.ReleaseError):
                            transport.inspect_input(hub, plan, release, hub.head, SOURCE)
                        hub.snapshots[hub.head][name] = original
                del hub.snapshots[hub.head][manifest_path]
                with self.assertRaises(transport.InputUnavailable):
                    transport.inspect_input(hub, plan, release, hub.head, SOURCE)
            self.assertEqual(hub.calls, [])
            self.assertFalse((work / "unused").exists())

    def test_committed_plan_pins_all_source_manifests_and_tracked_payloads(self):
        source_root = TOOL_ROOT.parents[1]
        sys.path.insert(0, str(source_root / "scripts"))
        import experiment_pipeline as ep

        config_path = "research/experiments/pipeline.json"
        plan = transport.read_plan(source_root, config_path)
        self.assertTrue(plan.releases)
        with tempfile.TemporaryDirectory() as temporary:
            unused_cache = Path(temporary) / "no-source-downloads"
            with patch.object(pub, "fetch_archive", side_effect=AssertionError("unexpected fetch")):
                for release in plan.releases:
                    with self.subTest(release=release.id):
                        # expectations verifies tracked metadata and retained artifacts;
                        # large external payloads stay as reviewed size/hash declarations.
                        payloads = transport.expectations(plan, release, unused_cache)
                        wanted = [obj["path_in_repo"] for obj in release.manifest["objects"]]
                        if not release.legacy:
                            wanted.append(pub.generated_paths(release.manifest)[0])
                        self.assertEqual([payload.path_in_repo for payload in payloads], wanted)
            self.assertFalse(unused_cache.exists())
        config = ep.read_config(source_root / config_path)
        gates = ep.milestone_snapshot(source_root, config)
        code = {name: transport.digest((source_root / name).read_bytes()) for name in ep.CODE_PATHS}
        expanded = ep.expand(config, {}, gates, code)
        self.assertTrue(expanded["cells"])
        self.assertTrue(all(cell["status"] == "held" for cell in expanded["cells"]))

    def test_current_and_historical_validation_bind_real_all_held_bundle(self):
        source_root = TOOL_ROOT.parents[1]
        sys.path.insert(0, str(source_root / "scripts"))
        import experiment_pipeline as ep

        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            inputs = work / "inputs"
            inputs.mkdir()

            def central(_config, _root, _python, command):
                if command[0] == "render":
                    for name in ("pipeline.bpmn", "pipeline.mmd", "lineage.mmd"):
                        (Path(command[2]) / name).write_bytes(b"offline central test double\n")

            config = "research/experiments/pipeline.json"
            plan = transport.read_plan(source_root, config)
            bundle = work / "bundle"
            with patch.object(ep, "central", side_effect=central):
                ep.pipeline(
                    source_root / config,
                    [],
                    source_root,
                    inputs,
                    bundle,
                    SOURCE,
                    standards_root=work,
                )
            manifest, payloads = transport.validate_bundle(plan, bundle, [], SOURCE)
            self.assertTrue(payloads)
            result = json.loads((bundle / "result.json").read_bytes())
            self.assertEqual(result["counts"]["passed"], 0)
            self.assertEqual(result["counts"]["failed"], 0)
            self.assertEqual(result["counts"]["held"], result["registered_cells"])
            hub = Hub(work / "cache")
            hub.seed_payloads(payloads)
            prefix = payloads[-1].path_in_repo.removesuffix("/output-manifest.json")
            with patch.object(pub, "public_download", side_effect=hub.download):
                known = transport.inspect_output(hub, plan, hub.head, prefix)
                self.assertEqual(transport.known_outputs(hub, plan, hub.head), [known])
            self.assertEqual(known["analysis_id"], manifest["analysis_id"])
            self.assertTrue(known["completion_eligible"])
            # Rehashing an invented analysis identity does not make a forged plan valid.
            forged = json.loads((bundle / "output-manifest.json").read_bytes())
            forged["analysis_id"] = "0" * 64
            (bundle / "output-manifest.json").write_bytes(encoded(forged))
            with self.assertRaisesRegex(ValueError, "analysis identity"):
                transport.validate_bundle(plan, bundle, [], SOURCE)


if __name__ == "__main__":
    unittest.main()
