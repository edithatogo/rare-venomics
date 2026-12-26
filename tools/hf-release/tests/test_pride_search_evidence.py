"""Synthetic fixtures for the single opaque SEARCH acquisition and publisher handoff."""

import copy
import hashlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/hf-release"))
sys.path.insert(0, str(ROOT / "scripts"))
import pride_search_evidence as search  # noqa: E402

REVISION = "a" * 40
PARENT = "b" * 40
COMMIT = "c" * 40
# Invented, noncredential marker detects accidental disclosure in fixture outputs.
SYNTHETIC_OPAQUE_MARKER = "PRIVATE-SYNTHETIC-SOURCE-TOKEN"


class Response(io.BytesIO):
    def __init__(self, data, url, status=200):
        super().__init__(data)
        self.url, self.status = url, status

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status


class PrideSearchEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base / "source"
        self.root.mkdir()
        self.work = self.base / "private-work"
        self.receipt_path = self.base / "receipt.json"
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.cache_environment = {
            "HF_HOME": str(self.work / "hf"),
            "HF_HUB_CACHE": str(self.work / "hf/hub"),
            "HF_XET_CACHE": str(self.work / "hf/xet"),
        }
        self.stack.enter_context(patch.dict(os.environ, self.cache_environment))
        for key, value in self.cache_environment.items():
            self.stack.enter_context(patch.object(search.hf_constants, key, value))
        self.original_source = search.SOURCE
        self.source = dict(search.SOURCE)
        self.stack.enter_context(patch.object(search, "SOURCE", self.source))
        self.payload = (
            SYNTHETIC_OPAQUE_MARKER + "\nSynthetic unchanged payload, no source observations.\n"
        ).encode()
        self.name = SYNTHETIC_OPAQUE_MARKER + ".ctxt"
        self.url = search.DIRECTORY_URL + self.name
        self.source.update(
            payload_size_bytes=len(self.payload),
            payload_sha256=hashlib.sha256(self.payload).hexdigest(),
            payload_computed_sha1=hashlib.sha1(self.payload, usedforsecurity=False).hexdigest(),
            inventory_entries=2,
            raw_entries=1,
        )
        self.rows = [
            {
                "fileName": "raw-fixture.raw",
                "fileCategory": {"value": "RAW"},
                "projectAccessions": [search.PROJECT],
            },
            {
                "fileName": self.name,
                "fileCategory": {"value": "SEARCH"},
                "projectAccessions": [search.PROJECT],
                "fileSizeBytes": len(self.payload),
                "publicFileLocations": [
                    {"value": self.url.replace("https://", "ftp://", 1)},
                    {"value": "fasp://fasp.pride.ebi.ac.uk/ignored-private-fixture"},
                ],
            },
        ]
        self.refresh_metadata()
        self.checksums = (
            self.source["payload_computed_sha1"] + "  C:\\private\\" + self.name + "\n"
        ).encode()
        self.refresh_checksum()
        self.contract = {
            "schema_version": 1,
            "release_id": search.RELEASE_ID,
            "source": dict(self.source),
            "historical_bindings": search.HISTORY,
            "scientific_admission": False,
            "consumer_stages": [],
            "filename_and_locations_disclosed": False,
            "review": {
                "decision": "held_pending_actual_qualification_and_disclosure",
                "checks": {name: False for name in search.CHECKS},
                "execution_mode": "not_executed",
                "reviewer": None,
                "implementation_owner": "fixture-implementer",
                "actual_receiving": None,
            },
        }
        for path in search.CODE:
            if path == search.CONTRACT_PATH:
                continue
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / path).read_bytes())
        self.write_contract()

    def refresh_metadata(self, raw=None):
        self.metadata = search.encoded(self.rows) if raw is None else raw
        self.source.update(
            metadata_size_bytes=len(self.metadata),
            metadata_sha256=hashlib.sha256(self.metadata).hexdigest(),
        )

    def refresh_checksum(self):
        self.source.update(
            checksum_list_size_bytes=len(self.checksums),
            checksum_list_sha256=hashlib.sha256(self.checksums).hexdigest(),
        )

    def write_contract(self):
        self.contract["source"] = dict(self.source)
        path = self.root / search.CONTRACT_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(search.encoded(self.contract))

    def accept_fixture(self):
        receiving = {
            "source_revision": REVISION,
            "receipt_sha256": "d" * 64,
            "run_id": 123,
            "run_attempt": 1,
            "payload_sha256": self.source["payload_sha256"],
            "metadata_sha256": self.source["metadata_sha256"],
        }
        for key, path in (
            ("adapter_sha256", "tools/hf-release/pride_search_evidence.py"),
            ("acquisition_sha256", "scripts/acquisition_batch.py"),
            ("publisher_sha256", "tools/hf-release/publisher.py"),
        ):
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(b"Synthetic source binding only\n")
            receiving[key] = hashlib.sha256(destination.read_bytes()).hexdigest()
        self.contract["review"].update(
            decision="accepted_exact_object",
            execution_mode="actual_independent_review",
            reviewer="independent-fixture-reviewer",
            checks=dict.fromkeys(search.CHECKS, True),
            actual_receiving=receiving,
        )
        self.write_contract()

    def transfer(self, source, path, batch):
        self.assertEqual(batch.adapter, "pride-search")
        self.assertEqual(batch.limits["retries"], 1)
        choices = {
            search.METADATA_URL: self.metadata,
            search.CHECKSUM_URL: self.checksums,
            self.url: self.payload,
        }
        self.assertIn(source.url, choices)
        path.write_bytes(choices[source.url])
        return source.url

    def test_real_historical_contract_is_held_and_exactly_bound(self):
        with patch.object(search, "SOURCE", self.original_source):
            contract, raw = search.read_contract(ROOT)
            self.assertEqual(contract["source"]["payload_size_bytes"], 21493014)
            self.assertEqual(contract["source"]["inventory_entries"], 61)
            self.assertGreater(len(raw), 0)
            with self.assertRaisesRegex(search.pub.ReleaseError, "remains held"):
                search.require_approval(ROOT, contract)

    def test_contract_scope_types_review_and_history_cannot_drift(self):
        original = copy.deepcopy(self.contract)
        for field, value in (
            ("schema_version", True),
            ("release_id", "foreign"),
            ("source", {}),
            ("scientific_admission", True),
            ("consumer_stages", ["unreviewed"]),
            ("filename_and_locations_disclosed", True),
            ("historical_bindings", {}),
            ("review", {"decision": "accepted_exact_object", "checks": {}}),
        ):
            with self.subTest(field=field):
                changed = copy.deepcopy(original)
                changed[field] = value
                (self.root / search.CONTRACT_PATH).write_bytes(search.encoded(changed))
                with self.assertRaises(search.pub.ReleaseError):
                    search.read_contract(self.root)
        self.write_contract()
        (self.root / search.HISTORICAL_REVIEW).write_bytes(b"changed")
        with self.assertRaisesRegex(search.pub.ReleaseError, "historical"):
            search.read_contract(self.root)

    def test_selector_produces_one_opaque_identity_without_source_path(self):
        name, url, receipt = search.select_search(self.metadata)
        self.assertEqual((name, url), (self.name, self.url))
        self.assertEqual(receipt["search_entries"], 1)
        self.assertFalse(receipt["filename_and_locations_disclosed"])
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, search.encoded(receipt).decode())
        self.assertNotIn(self.url, search.encoded(receipt).decode())

    def malformed_selection(self, change):
        original = copy.deepcopy(self.rows)
        if change == "wrong-project":
            self.rows[-1]["projectAccessions"] = ["PXD000000"]
        elif change == "mixed-project":
            self.rows[-1]["projectAccessions"].append("PXD000000")
        elif change == "duplicate":
            self.rows[-1]["fileName"] = self.rows[0]["fileName"]
        elif change == "missing":
            self.rows[-1]["fileCategory"]["value"] = "RAW"
        elif change == "ambiguous":
            self.rows[0]["fileCategory"]["value"] = "SEARCH"
        elif change == "bad-category":
            self.rows[0]["fileCategory"]["value"] = "OTHER"
        elif change == "bad-name":
            self.rows[-1]["fileName"] = "../" + SYNTHETIC_OPAQUE_MARKER
        elif change == "size":
            self.rows[-1]["fileSizeBytes"] += 1
        elif change == "boolean-size":
            self.rows[-1]["fileSizeBytes"] = True
        elif change == "no-locations":
            self.rows[-1]["publicFileLocations"] = []
        else:
            routes = {
                "foreign-route": "https://example.invalid/" + SYNTHETIC_OPAQUE_MARKER,
                "foreign-project-route": self.url.replace("PXD041548", "PXD000000"),
                "credentials": self.url.replace("https://", "https://name:secret@"),
                "query": self.url + "?private=" + SYNTHETIC_OPAQUE_MARKER,
                "redirect-style": self.url.replace("/2024/03/", "/2024/03/../03/"),
                "no-https-route": "fasp://example.invalid/" + SYNTHETIC_OPAQUE_MARKER,
            }
            self.rows[-1]["publicFileLocations"] = [{"value": routes[change]}]
        self.refresh_metadata()
        with self.assertRaises((ValueError, search.pub.ReleaseError)):
            search.select_search(self.metadata)
        self.rows = original

    def test_wrong_project_ambiguous_object_or_foreign_route_is_rejected(self):
        for change in (
            "wrong-project",
            "mixed-project",
            "duplicate",
            "missing",
            "ambiguous",
            "bad-category",
            "bad-name",
            "size",
            "boolean-size",
            "no-locations",
            "foreign-route",
            "foreign-project-route",
            "credentials",
            "query",
            "redirect-style",
            "no-https-route",
        ):
            with self.subTest(change=change):
                self.malformed_selection(change)

    def test_metadata_truncation_duplicate_keys_nonfinite_hash_and_count(self):
        for raw in (
            self.metadata[:-2],
            b'{"a":1,"a":2}',
            b'[{"a":NaN}]',
            b'{"content":[]}',
            b"[]",
            b"[1,2]",
        ):
            with self.subTest(raw=raw[:40]):
                self.refresh_metadata(raw)
                with self.assertRaises((ValueError, search.pub.ReleaseError)):
                    search.select_search(raw)
        self.refresh_metadata()
        with self.assertRaises(search.pub.ReleaseError):
            search.select_search(self.metadata + b" ")
        self.source["metadata_sha256"] = "0" * 64
        with self.assertRaises(search.pub.ReleaseError):
            search.select_search(self.metadata)

    def test_named_provider_digest_preserves_algorithm_uncertainty(self):
        for checksum in (
            self.checksums,
            (self.name + "\t" + self.source["payload_computed_sha1"] + "\n").encode(),
        ):
            with self.subTest(checksum=checksum[:40]):
                self.checksums = checksum
                self.refresh_checksum()
                self.assertEqual(
                    search.provider_digest(checksum, self.name),
                    self.source["payload_computed_sha1"],
                )
                self.assertFalse(self.source["provider_checksum_algorithm_explicit"])

    def test_observed_first_line_header_and_path_tab_digest_are_accepted(self):
        record = "C:\\private\\" + self.name + "\t" + self.source["payload_computed_sha1"]
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                self.checksums = ("#Checksum File" + newline + record + newline).encode()
                self.refresh_checksum()
                self.assertEqual(
                    search.provider_digest(self.checksums, self.name),
                    self.source["payload_computed_sha1"],
                )
                self.assertFalse(self.source["provider_checksum_algorithm_explicit"])
        with self.assertRaisesRegex(search.pub.ReleaseError, "metadata identity differs"):
            search.provider_digest(
                self.checksums.replace(b"#Checksum File", b"#Checksum file"), self.name
            )

    def test_unknown_misplaced_repeated_and_disguised_headers_are_rejected(self):
        record = (self.name + "\t" + self.source["payload_computed_sha1"] + "\n").encode()
        header = b"#Checksum File\n"
        cases = (
            b"#Unknown header\n" + record,
            b"#Checksum File \n" + record,
            b" #Checksum File\n" + record,
            b"\n" + header + record,
            header + record + header,
            b"#Unknown header\t" + self.source["payload_computed_sha1"].encode() + b"\n" + record,
        )
        for index, raw in enumerate(cases):
            with self.subTest(case=index):
                self.checksums = raw
                self.refresh_checksum()
                with self.assertRaisesRegex(search.pub.ReleaseError, "metadata header differs"):
                    search.provider_digest(raw, self.name)
        self.checksums = header + record + record
        self.refresh_checksum()
        with self.assertRaisesRegex(search.pub.ReleaseError, "selected provider checksum entry"):
            search.provider_digest(self.checksums, self.name)

    def test_missing_duplicate_wrong_or_malformed_provider_entry_is_rejected(self):
        original = self.checksums
        for raw in (
            original + original,
            original.replace(self.name.encode(), b"other.ctxt"),
            original.replace(self.source["payload_computed_sha1"].encode(), b"0" * 40),
            b"invalid format\n",
            b"x" * 4097,
        ):
            with self.subTest(raw=raw[:40]):
                self.checksums = raw
                self.refresh_checksum()
                with self.assertRaises(search.pub.ReleaseError):
                    search.provider_digest(raw, self.name)
        self.checksums = original
        self.refresh_checksum()
        with self.assertRaises(search.pub.ReleaseError):
            search.provider_digest(original + b" ", self.name)

    def test_downloader_rejects_redirect_truncation_oversize_and_bad_hash(self):
        for kind in ("good", "redirect", "short", "long", "hash", "status"):
            with self.subTest(kind=kind):
                destination = self.base / (kind + ".ctxt")
                data = self.payload
                if kind == "short":
                    data = data[:-1]
                elif kind == "long":
                    data += b"x"
                elif kind == "hash":
                    data = b"x" * len(data)
                effective = (
                    "https://example.invalid/" + SYNTHETIC_OPAQUE_MARKER
                    if kind == "redirect"
                    else self.url
                )
                status = 500 if kind == "status" else 200
                opener = Mock()
                opener.open.side_effect = (
                    lambda *_args, data=data, route=effective, code=status, **_kwargs: Response(
                        data, route, code
                    )
                )
                with patch.object(
                    search.acquisition.urllib.request, "build_opener", return_value=opener
                ) as factory:
                    if kind == "good":
                        search.download(
                            self.url,
                            destination,
                            len(data),
                            self.source["payload_sha256"],
                            "e" * 64,
                        )
                        self.assertEqual(destination.read_bytes(), self.payload)
                    else:
                        with self.assertRaises(ValueError):
                            search.download(
                                self.url,
                                destination,
                                len(self.payload),
                                self.source["payload_sha256"],
                                "e" * 64,
                            )
                handler = factory.call_args.args[0]
                self.assertIsInstance(handler, search.acquisition.NoRedirect)
                self.assertIsNone(handler.redirect_request(None, None, 302, "", None, self.url))

    def test_approval_requires_independent_current_code_and_actual_receiving(self):
        self.accept_fixture()
        search.require_approval(self.root, self.contract)
        original = copy.deepcopy(self.contract["review"])
        for key, value in (
            ("reviewer", "fixture-implementer"),
            ("execution_mode", "simulated"),
            ("actual_receiving", None),
            ("checks", dict.fromkeys(search.CHECKS, False)),
        ):
            with self.subTest(key=key):
                self.contract["review"] = {**copy.deepcopy(original), key: value}
                with self.assertRaises(search.pub.ReleaseError):
                    search.require_approval(self.root, self.contract)
        for key, value in (
            ("run_id", True),
            ("source_revision", "main"),
            ("receipt_sha256", None),
            ("adapter_sha256", "0" * 64),
            ("payload_sha256", "0" * 64),
        ):
            with self.subTest(key=key):
                self.contract["review"] = copy.deepcopy(original)
                self.contract["review"]["actual_receiving"][key] = value
                with self.assertRaises(search.pub.ReleaseError):
                    search.require_approval(self.root, self.contract)

    def test_held_upload_stops_before_auth_strict_or_source_download(self):
        receipt = {}
        with (
            patch.object(search, "require_source"),
            patch.object(search.acquisition, "download") as transfer,
            patch.object(search.gate, "wait_for_strict") as strict,
            patch("huggingface_hub.HfApi") as api,
        ):
            with self.assertRaisesRegex(search.pub.ReleaseError, "remains held"):
                search.preserve(self.root, self.work, REVISION, True, receipt)
        transfer.assert_not_called()
        strict.assert_not_called()
        api.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_dry_run_rehashes_exact_object_and_prepares_only_opaque_retained_artifact(self):
        observed = {}
        original = search.pub.prepare

        def prepare(*args):
            payloads = original(*args)
            observed["manifest"] = args[0]
            observed["metadata"] = b"".join(
                item.content if isinstance(item.content, bytes) else item.content.read_bytes()
                for item in payloads
                if not item.path_in_repo.endswith(search.PAYLOAD_NAME)
            )
            self.assertEqual(len(payloads), 5)
            return payloads

        receipt = {}
        with (
            patch.object(search, "require_source") as guard,
            patch.object(search.acquisition, "download", side_effect=self.transfer) as transfer,
            patch.object(search.pub, "prepare", side_effect=prepare),
            patch("huggingface_hub.HfApi") as api,
        ):
            search.preserve(self.root, self.work, REVISION, False, receipt)
        self.assertEqual(transfer.call_count, 3)
        self.assertEqual(guard.call_count, 2)
        api.assert_not_called()
        self.assertEqual(receipt["status"], "dry_run_verified")
        self.assertEqual(receipt["payload_sha256"], self.source["payload_sha256"])
        self.assertEqual(receipt["computed_sha1"], self.source["payload_computed_sha1"])
        self.assertTrue(receipt["selected_provider_digest_match"])
        self.assertFalse(receipt["provider_checksum_algorithm_explicit"])
        self.assertTrue(receipt["temporary_bytes_cleanup_complete"])
        self.assertFalse(self.work.exists())
        self.assertEqual(
            [item["kind"] for item in observed["manifest"]["objects"]],
            ["retained_artifact", "metadata", "metadata"],
        )
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER.encode(), observed["metadata"])
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, search.encoded(receipt).decode())

    def test_byte_hash_failure_cleans_every_private_object_and_stops_preparation(self):
        def corrupt(source, path, batch):
            result = self.transfer(source, path, batch)
            if source.url == self.url:
                path.write_bytes(b"x" * len(self.payload))
            return result

        receipt = {}
        with (
            patch.object(search, "require_source"),
            patch.object(search.acquisition, "download", side_effect=corrupt),
            patch.object(search.pub, "prepare") as prepare,
        ):
            with self.assertRaises(search.pub.ReleaseError):
                search.preserve(self.root, self.work, REVISION, False, receipt)
        prepare.assert_not_called()
        self.assertFalse(self.work.exists())
        self.assertTrue(receipt["temporary_bytes_cleanup_complete"])

    def test_current_main_advance_after_strict_stops_before_transfer_or_auth(self):
        self.accept_fixture()
        with (
            patch.object(
                search,
                "require_source",
                side_effect=[None, search.pub.ReleaseError(SYNTHETIC_OPAQUE_MARKER)],
            ),
            patch.object(search.gate, "wait_for_strict", return_value={"status": "passed"}),
            patch.object(search.acquisition, "download") as transfer,
            patch("huggingface_hub.HfApi") as api,
        ):
            with self.assertRaises(search.pub.ReleaseError):
                search.preserve(self.root, self.work, REVISION, True, {})
        api.assert_not_called()
        transfer.assert_not_called()
        self.assertFalse(self.work.exists())

    def publication_fixture(self):
        self.accept_fixture()
        public = Mock()
        public.repo_info.return_value = types.SimpleNamespace(private=False, sha=PARENT)
        public.get_paths_info.return_value = []
        writer = Mock()
        writer.create_commit.return_value = types.SimpleNamespace(
            oid=COMMIT, commit_url="https://huggingface.co/fixture/" + COMMIT
        )
        self.stack.enter_context(patch.object(search, "require_source"))
        self.stack.enter_context(
            patch.object(search.gate, "wait_for_strict", return_value={"status": "passed"})
        )
        self.stack.enter_context(
            patch.object(search.acquisition, "download", side_effect=self.transfer)
        )
        factory = self.stack.enter_context(
            patch("huggingface_hub.HfApi", side_effect=[public, writer])
        )
        return public, writer, factory

    def remote_download_fixture(self, api, revision, raw=None, *, occupied=False):
        from huggingface_hub.hf_api import RepoFile

        data = self.payload if raw is None else raw
        expected_revision = revision
        selected = f"{search.PREFIX}/{search.PAYLOAD_NAME}"
        observed = search.pub.bytes_payload(selected, data)

        def paths(repo, names, *, repo_type, revision):
            self.assertEqual((repo, repo_type), (search.pub.HUB_REPOSITORY, "dataset"))
            if names != [selected]:
                self.assertEqual(len(names), 5)
                self.assertEqual(revision, PARENT)
                return [{"path": "occupied"}] if occupied else []
            self.assertEqual(revision, expected_revision)
            return [
                RepoFile(
                    path=selected,
                    size=observed.size_bytes,
                    oid=observed.git_blob_sha1,
                    lfs={
                        "size": observed.size_bytes,
                        "oid": observed.sha256,
                        "pointerSize": 100,
                    },
                )
            ]

        def download(repo, name, pin):
            self.assertEqual((repo, name, pin), (search.pub.HUB_REPOSITORY, selected, revision))
            target = self.work / "hf/hub/synthetic-selected-original"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return target

        api.get_paths_info.side_effect = paths
        return self.stack.enter_context(
            patch.object(search.pub, "public_download", side_effect=download)
        )

    def test_accepted_fixture_delegates_one_cas_commit_and_exact_remote_readback(self):
        public, writer, factory = self.publication_fixture()
        downloaded = self.remote_download_fixture(public, COMMIT)
        receipt = {}

        def readback(api, repo, revision, payloads):
            self.assertIs(api, writer)
            self.assertEqual((repo, revision), (search.pub.HUB_REPOSITORY, COMMIT))
            self.assertEqual(len(payloads), 5)
            self.assertFalse(receipt["publication_verified"])
            return [{"path_in_repo": item.path_in_repo, "sha256": item.sha256} for item in payloads]

        with patch.object(search.pub, "verify_remote", side_effect=readback):
            search.preserve(self.root, self.work, REVISION, True, receipt)
        self.assertEqual(factory.call_count, 2)
        self.assertEqual(factory.call_args_list[0].kwargs, {"token": False})
        public.repo_info.assert_called_once_with(search.pub.HUB_REPOSITORY, repo_type="dataset")
        commit = writer.create_commit.call_args.kwargs
        self.assertEqual(commit["parent_commit"], PARENT)
        self.assertEqual(commit["revision"], "main")
        self.assertEqual(commit["repo_id"], search.pub.HUB_REPOSITORY)
        self.assertEqual(len(commit["operations"]), 5)
        self.assertEqual(receipt["status"], "published_verified")
        self.assertTrue(receipt["publication_verified"])
        self.assertEqual(len(receipt["remote_objects"]), 5)
        downloaded.assert_called_once()
        self.assertEqual(receipt["original_byte_readback"]["revision"], COMMIT)
        self.assertEqual(receipt["original_byte_readback"]["sha256"], self.source["payload_sha256"])
        self.assertEqual(
            receipt["original_byte_readback"]["verification_method"], "download_sha256"
        )
        self.assertFalse(self.work.exists())

    def test_existing_release_requires_all_payloads_and_provenance_without_writer(self):
        public, writer, factory = self.publication_fixture()
        downloaded = self.remote_download_fixture(public, PARENT, occupied=True)
        prior = search.pub.bytes_payload(
            f"releases/{search.RELEASE_ID}/provenance.json", b"synthetic prior provenance"
        )
        receipt = {}
        with (
            patch.object(search.pipeline, "existing_provenance", return_value=prior) as provenance,
            patch.object(
                search.pub,
                "verify_remote",
                side_effect=lambda _api, _repo, _revision, payloads: [
                    {"path_in_repo": item.path_in_repo} for item in payloads
                ],
            ) as verify,
        ):
            search.preserve(self.root, self.work, REVISION, True, receipt)
        self.assertEqual(factory.call_count, 1)
        writer.create_commit.assert_not_called()
        self.assertEqual(verify.call_count, 2)
        provenance.assert_called_once()
        self.assertEqual(len(receipt["remote_objects"]), 5)
        self.assertEqual(receipt["status"], "already_published_verified")
        self.assertTrue(receipt["publication_verified"])
        downloaded.assert_called_once()
        self.assertEqual(receipt["original_byte_readback"]["revision"], PARENT)
        self.assertEqual(receipt["original_byte_readback"]["sha256"], self.source["payload_sha256"])
        self.assertFalse(self.work.exists())

    def test_one_occupied_object_fails_real_full_family_verification_before_writer(self):
        from huggingface_hub.hf_api import RepoFile

        public, writer, factory = self.publication_fixture()
        public.get_paths_info.return_value = [
            RepoFile(
                path=f"{search.PREFIX}/{search.PAYLOAD_NAME}",
                size=len(self.payload),
                oid="0" * 40,
            )
        ]
        with (
            patch.object(search.pub, "public_download") as download,
            patch.object(search.pipeline, "existing_provenance") as provenance,
        ):
            with self.assertRaisesRegex(search.pub.ReleaseError, "missing or duplicates"):
                search.preserve(self.root, self.work, REVISION, True, {})
        self.assertEqual(public.get_paths_info.call_count, 2)
        self.assertEqual(len(public.get_paths_info.call_args.kwargs["paths"]), 4)
        self.assertEqual(factory.call_count, 1)
        writer.create_commit.assert_not_called()
        download.assert_not_called()
        provenance.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_full_readback_checks_actual_bytes_beyond_matching_provider_metadata(self):
        self.work.mkdir()
        for kind, raw in (
            ("complete", self.payload),
            ("truncated", self.payload[:-1]),
            ("wrong-hash", b"x" * len(self.payload)),
            ("oversized", self.payload + b"x"),
        ):
            with self.subTest(kind=kind):
                api = Mock()
                download = self.remote_download_fixture(api, COMMIT, raw)
                if kind == "complete":
                    proof = search.verify_search_bytes(api, COMMIT, self.work)
                    self.assertEqual(proof["size_bytes"], len(self.payload))
                    self.assertEqual(proof["sha256"], self.source["payload_sha256"])
                    self.assertEqual(proof["verification_method"], "download_sha256")
                else:
                    with self.assertRaises(search.pub.ReleaseError):
                        search.verify_search_bytes(api, COMMIT, self.work)
                self.assertEqual(download.call_count, int(kind != "oversized"))
                self.assertEqual(api.get_paths_info.call_args.kwargs["revision"], COMMIT)

    def test_full_readback_rejects_mutable_revision_before_metadata_or_download(self):
        api = Mock()
        with patch.object(search.pub, "public_download") as download:
            for revision in ("main", "a" * 39, "A" * 40):
                with self.subTest(revision=revision), self.assertRaises(search.pub.ReleaseError):
                    search.verify_search_bytes(api, revision, self.work)
        api.get_paths_info.assert_not_called()
        download.assert_not_called()

    def test_full_byte_failure_after_commit_retains_commit_without_verified_claim(self):
        public, writer, _factory = self.publication_fixture()
        download = self.remote_download_fixture(public, COMMIT, b"x" * len(self.payload))
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(
                search.pub, "verify_remote", return_value=[{"status": "metadata_verified"}]
            ),
        ):
            self.assertEqual(search.main(self.command(True)), 1)
        writer.create_commit.assert_called_once()
        download.assert_called_once()
        receipt = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(receipt["hub_commit"], COMMIT)
        self.assertTrue(receipt["publication"])
        self.assertTrue(receipt["publication_attempted"])
        self.assertFalse(receipt["publication_verified"])
        self.assertEqual(receipt["status"], "failed")
        self.assertNotIn("original_byte_readback", receipt)
        self.assertTrue(receipt["temporary_bytes_cleanup_complete"])
        self.assertFalse(self.work.exists())
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, self.receipt_path.read_text())

    def test_download_failure_after_commit_preserves_commit_and_sanitizes_error(self):
        public, writer, _factory = self.publication_fixture()
        download = self.remote_download_fixture(public, COMMIT)
        download.side_effect = OSError(self.url)
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(search.pub, "verify_remote", return_value=[]),
        ):
            self.assertEqual(search.main(self.command(True)), 1)
        writer.create_commit.assert_called_once()
        receipt = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(receipt["hub_commit"], COMMIT)
        self.assertTrue(receipt["publication"])
        self.assertFalse(receipt["publication_verified"])
        self.assertNotIn("original_byte_readback", receipt)
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, self.receipt_path.read_text())
        self.assertFalse(self.work.exists())

    def test_occupied_release_still_requires_full_original_bytes_without_rewrite(self):
        public, writer, factory = self.publication_fixture()
        download = self.remote_download_fixture(public, PARENT, self.payload[:-1], occupied=True)
        prior = search.pub.bytes_payload(
            f"releases/{search.RELEASE_ID}/provenance.json", b"synthetic prior provenance"
        )
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(search.pipeline, "existing_provenance", return_value=prior),
            patch.object(search.pub, "verify_remote", return_value=[]),
        ):
            self.assertEqual(search.main(self.command(True)), 1)
        download.assert_called_once()
        self.assertEqual(factory.call_count, 1)
        writer.create_commit.assert_not_called()
        receipt = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(receipt["hub_verified_revision"], PARENT)
        self.assertTrue(receipt["publication"])
        self.assertFalse(receipt["publication_attempted"])
        self.assertFalse(receipt["publication_verified"])
        self.assertNotIn("hub_commit", receipt)
        self.assertNotIn("original_byte_readback", receipt)
        self.assertFalse(self.work.exists())

    def test_import_time_cache_constants_and_environment_must_match_before_transfer(self):
        self.accept_fixture()
        ambient = self.base / "ambient-cache"
        ambient.mkdir()
        sentinel = ambient / "sentinel"
        sentinel.write_text("ambient bytes must remain untouched")
        for key in self.cache_environment:
            for changed in ("environment", "imported-constant", "missing-environment"):
                with self.subTest(key=key, changed=changed), ExitStack() as local:
                    if changed == "environment":
                        local.enter_context(patch.dict(os.environ, {key: str(ambient)}))
                    elif changed == "imported-constant":
                        local.enter_context(patch.object(search.hf_constants, key, str(ambient)))
                    else:
                        local.enter_context(patch.dict(os.environ))
                        del os.environ[key]
                    local.enter_context(patch.object(search, "require_source"))
                    strict = local.enter_context(patch.object(search.gate, "wait_for_strict"))
                    fetch = local.enter_context(patch.object(search.acquisition, "download"))
                    api = local.enter_context(patch("huggingface_hub.HfApi"))
                    with self.assertRaisesRegex(search.pub.ReleaseError, "import-time cache"):
                        search.preserve(self.root, self.work, REVISION, True, {})
                    strict.assert_not_called()
                    fetch.assert_not_called()
                    api.assert_not_called()
                    self.assertFalse(self.work.exists())
                    self.assertEqual(sentinel.read_text(), "ambient bytes must remain untouched")

    def test_cache_symlink_cannot_escape_owned_work_before_full_download(self):
        self.work.mkdir()
        ambient = self.base / "ambient-cache"
        ambient.mkdir()
        (ambient / "sentinel").write_text("unchanged")
        (self.work / "hf").symlink_to(ambient, target_is_directory=True)
        api = Mock()
        with patch.object(search.pub, "public_download") as download:
            with self.assertRaisesRegex(search.pub.ReleaseError, "import-time cache"):
                search.verify_search_bytes(api, COMMIT, self.work)
        api.get_paths_info.assert_not_called()
        download.assert_not_called()
        self.assertEqual((ambient / "sentinel").read_text(), "unchanged")

    def test_cache_change_during_public_hub_read_stops_before_writer(self):
        public, writer, factory = self.publication_fixture()
        ambient = self.base / "ambient-cache"
        ambient.mkdir()
        (ambient / "sentinel").write_text("unchanged")

        def paths(*_args, **_kwargs):
            search.hf_constants.HF_HUB_CACHE = str(ambient)
            return []

        with patch.object(
            search.hf_constants, "HF_HUB_CACHE", self.cache_environment["HF_HUB_CACHE"]
        ):
            public.get_paths_info.side_effect = paths
            with self.assertRaisesRegex(search.pub.ReleaseError, "import-time cache"):
                search.preserve(self.root, self.work, REVISION, True, {})
        self.assertEqual(factory.call_count, 1)
        writer.create_commit.assert_not_called()
        self.assertFalse(self.work.exists())
        self.assertEqual((ambient / "sentinel").read_text(), "unchanged")

    def test_occupied_cache_drift_stops_before_existing_object_downloads(self):
        public, writer, factory = self.publication_fixture()
        ambient = self.base / "ambient-cache"
        ambient.mkdir()
        (ambient / "sentinel").write_text("unchanged")

        def paths(*_args, **_kwargs):
            search.hf_constants.HF_HUB_CACHE = str(ambient)
            return [{"path": "occupied"}]

        with (
            patch.object(
                search.hf_constants, "HF_HUB_CACHE", self.cache_environment["HF_HUB_CACHE"]
            ),
            patch.object(search.pub, "verify_remote") as verify,
            patch.object(search.pipeline, "existing_provenance") as provenance,
            patch.object(search.pub, "public_download") as download,
        ):
            public.get_paths_info.side_effect = paths
            with self.assertRaisesRegex(search.pub.ReleaseError, "import-time cache"):
                search.preserve(self.root, self.work, REVISION, True, {})
        self.assertEqual(factory.call_count, 1)
        self.assertEqual(public.get_paths_info.call_count, 1)
        verify.assert_not_called()
        provenance.assert_not_called()
        download.assert_not_called()
        writer.create_commit.assert_not_called()
        self.assertFalse(self.work.exists())
        self.assertEqual((ambient / "sentinel").read_text(), "unchanged")

    def test_source_failure_after_full_readback_cannot_leave_verified_publication(self):
        public, writer, _factory = self.publication_fixture()
        download = self.remote_download_fixture(public, COMMIT)

        def current(*_args):
            if download.call_count:
                raise search.pub.ReleaseError("source changed after byte readback")

        with (
            patch.object(search, "ROOT", self.root),
            patch.object(search, "require_source", side_effect=current),
            patch.object(search.pub, "verify_remote", return_value=[]),
        ):
            self.assertEqual(search.main(self.command(True)), 1)
        writer.create_commit.assert_called_once()
        receipt = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(receipt["hub_commit"], COMMIT)
        self.assertEqual(receipt["original_byte_readback"]["revision"], COMMIT)
        self.assertTrue(receipt["publication"])
        self.assertFalse(receipt["publication_verified"])
        self.assertEqual(receipt["status"], "failed")
        self.assertFalse(self.work.exists())

    def test_residual_work_cannot_leave_a_verified_publication_receipt(self):
        public, writer, _factory = self.publication_fixture()
        self.remote_download_fixture(public, COMMIT)
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(search.pub, "verify_remote", return_value=[]),
            patch.object(search.shutil, "rmtree"),
        ):
            self.assertEqual(search.main(self.command(True)), 1)
        writer.create_commit.assert_called_once()
        receipt = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(receipt["hub_commit"], COMMIT)
        self.assertTrue(receipt["publication"])
        self.assertFalse(receipt["publication_verified"])
        self.assertFalse(receipt["temporary_bytes_cleanup_complete"])
        self.assertEqual(receipt["status"], "failed")
        self.assertTrue(self.work.exists())

    def test_cleanup_error_after_removal_retains_accurate_stage_without_private_values(self):
        real_rmtree = search.shutil.rmtree

        def remove_then_fail(path):
            real_rmtree(path)
            raise OSError(SYNTHETIC_OPAQUE_MARKER)

        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(search, "require_source"),
            patch.object(search.acquisition, "download", side_effect=self.transfer),
            patch.object(search.shutil, "rmtree", side_effect=remove_then_fail),
            patch("huggingface_hub.HfApi") as api,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            self.assertEqual(search.main(self.command()), 1)
        api.assert_not_called()
        raw = self.receipt_path.read_text()
        receipt = json.loads(raw)
        self.assertEqual(receipt["stage"], "cleanup")
        self.assertEqual(receipt["failure_code"], "io_failed")
        self.assertEqual(receipt["failure"], "opaque_search_boundary_failed")
        self.assertEqual(receipt["status"], "failed")
        self.assertTrue(receipt["temporary_bytes_cleanup_complete"])
        self.assertFalse(receipt["publication_attempted"])
        self.assertFalse(receipt["publication_verified"])
        self.assertFalse(self.work.exists())
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, raw + stdout.getvalue() + stderr.getvalue())

    def test_private_hub_blocks_credentialed_writer(self):
        public, writer, factory = self.publication_fixture()
        public.repo_info.return_value.private = True
        with self.assertRaisesRegex(search.pub.ReleaseError, "existing public dataset"):
            search.preserve(self.root, self.work, REVISION, True, {})
        self.assertEqual(factory.call_count, 1)
        writer.create_commit.assert_not_called()
        self.assertFalse(self.work.exists())

    def context(self, upload=False):
        return {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "GITHUB_REPOSITORY": search.gate.REPOSITORY,
            "GITHUB_REPOSITORY_ID": str(search.gate.REPOSITORY_ID),
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": REVISION,
            "GITHUB_WORKFLOW_REF": (
                search.gate.PUBLISHER_REF
                if upload
                else f"{search.gate.REPOSITORY}/.github/workflows/"
                "reusable-discovery-intake.yml@refs/heads/main"
            ),
            "GITHUB_RUN_ID": "1",
            "GITHUB_RUN_ATTEMPT": "1",
        }

    def test_hosted_context_source_closure_and_sole_publisher_identity(self):
        for upload in (False, True):
            with (
                self.subTest(upload=upload),
                patch.dict(os.environ, self.context(upload), clear=True),
                patch.object(search.subprocess, "check_output", return_value=REVISION),
                patch.object(search.subprocess, "run") as run,
                patch.object(search.gate, "require_current_source") as current,
                patch.object(search.gate, "require_context") as publisher,
            ):
                search.require_source(ROOT, REVISION, upload)
                current.assert_called_once()
                self.assertEqual(publisher.call_count, int(upload))
                self.assertIn(search.CONTRACT_PATH, run.call_args_list[0].args[0])
                self.assertTrue(all(call.kwargs["check"] for call in run.call_args_list))
                self.assertTrue(all(call.kwargs["capture_output"] for call in run.call_args_list))
        for key in self.context():
            with (
                self.subTest(key=key),
                patch.dict(
                    os.environ, {**self.context(), key: SYNTHETIC_OPAQUE_MARKER}, clear=True
                ),
            ):
                with self.assertRaises(search.pub.ReleaseError):
                    search.require_source(ROOT, REVISION, False)
        with (
            patch.dict(os.environ, self.context(), clear=True),
            patch.object(search.subprocess, "check_output", return_value="b" * 40),
        ):
            with self.assertRaisesRegex(search.pub.ReleaseError, "revision differs"):
                search.require_source(ROOT, REVISION, False)
        with (
            patch.dict(os.environ, self.context(), clear=True),
            patch.object(search.subprocess, "check_output", return_value=REVISION),
            patch.object(search.subprocess, "run"),
            patch.object(search.gate, "require_current_source"),
        ):
            with self.assertRaises(search.gate.GateError):
                search.require_source(ROOT, REVISION, True)

    def command(self, upload=False):
        args = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.receipt_path),
        ]
        return args + (["--upload"] if upload else [])

    def test_cli_failure_never_exports_provider_error_or_retains_private_work(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(search, "require_source"),
            patch.object(search.acquisition, "download", side_effect=OSError(self.url)),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            self.assertEqual(search.main(self.command()), 1)
        raw = self.receipt_path.read_text()
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, raw + stdout.getvalue() + stderr.getvalue())
        receipt = json.loads(raw)
        self.assertEqual(receipt["failure"], "opaque_search_boundary_failed")
        self.assertEqual(receipt["stage"], "metadata_download")
        self.assertEqual(receipt["failure_code"], "io_failed")
        self.assertTrue(receipt["temporary_bytes_cleanup_complete"])
        self.assertFalse(self.work.exists())
        original = self.receipt_path.read_bytes()
        with patch.object(search, "require_source") as guard:
            self.assertEqual(search.main(self.command()), 1)
            guard.assert_not_called()
        self.assertEqual(self.receipt_path.read_bytes(), original)

    def test_checksum_failure_receipt_uses_only_fixed_stage_and_error_categories(self):
        cases = (
            (TimeoutError(self.url), "operation_timed_out"),
            (
                search.subprocess.TimeoutExpired([SYNTHETIC_OPAQUE_MARKER], 1),
                "operation_timed_out",
            ),
            (
                # HTTPError owns a response stream even for an invented 403.
                self.enterContext(
                    search.HTTPError(self.url, 403, SYNTHETIC_OPAQUE_MARKER, None, None)
                ),
                "http_response_rejected",
            ),
            (search.URLError(self.url), "transport_failed"),
            (search.gate.GateError(self.url), "source_check_failed"),
            (
                search.subprocess.CalledProcessError(1, [SYNTHETIC_OPAQUE_MARKER]),
                "source_check_failed",
            ),
            (search.pub.ReleaseError(self.url), "contract_rejected"),
            (OSError(self.url), "io_failed"),
            (ValueError(self.url), "value_rejected"),
            (RuntimeError(self.url), "unexpected_failure"),
        )
        for error, expected in cases:
            with self.subTest(category=expected, error_type=type(error).__name__):
                self.receipt_path.unlink(missing_ok=True)
                calls = []

                def transfer(source, path, batch, failure=error, observed=calls):
                    observed.append(source.url)
                    if source.url == search.CHECKSUM_URL:
                        raise failure
                    return self.transfer(source, path, batch)

                stdout, stderr = io.StringIO(), io.StringIO()
                with (
                    patch.object(search, "ROOT", self.root),
                    patch.object(search, "require_source"),
                    patch.object(search.acquisition, "download", side_effect=transfer),
                    patch("huggingface_hub.HfApi") as api,
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    self.assertEqual(search.main(self.command()), 1)
                self.assertEqual(calls, [search.METADATA_URL, search.CHECKSUM_URL])
                api.assert_not_called()
                raw = self.receipt_path.read_text()
                receipt = json.loads(raw)
                self.assertEqual(receipt["stage"], "checksum_download")
                self.assertEqual(receipt["failure_code"], expected)
                self.assertEqual(receipt["failure"], "opaque_search_boundary_failed")
                self.assertTrue(receipt["temporary_bytes_cleanup_complete"])
                self.assertFalse(receipt["publication_attempted"])
                self.assertFalse(receipt["publication_verified"])
                self.assertFalse(self.work.exists())
                self.assertNotIn(
                    SYNTHETIC_OPAQUE_MARKER, raw + stdout.getvalue() + stderr.getvalue()
                )

    def test_remote_readback_failure_preserves_observed_commit_without_verified_claim(self):
        _public, writer, _factory = self.publication_fixture()
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(
                search.pub, "verify_remote", side_effect=ValueError(SYNTHETIC_OPAQUE_MARKER)
            ),
        ):
            self.assertEqual(search.main(self.command(True)), 1)
        writer.create_commit.assert_called_once()
        receipt = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(receipt["hub_commit"], COMMIT)
        self.assertEqual(receipt["status"], "failed")
        self.assertTrue(receipt["publication"])
        self.assertFalse(receipt["publication_verified"])
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, self.receipt_path.read_text())
        self.assertFalse(self.work.exists())

    def test_source_advance_after_hub_read_prevents_writer_construction(self):
        public, writer, factory = self.publication_fixture()
        advanced = [False]

        def paths(*_args, **_kwargs):
            advanced[0] = True
            return []

        def current(*_args):
            if advanced[0]:
                raise search.pub.ReleaseError("current source changed")

        public.get_paths_info.side_effect = paths
        with patch.object(search, "require_source", side_effect=current):
            with self.assertRaisesRegex(search.pub.ReleaseError, "current source"):
                search.preserve(self.root, self.work, REVISION, True, {})
        self.assertEqual(factory.call_count, 1)
        writer.create_commit.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_sha1_comparison_is_over_actual_payload_not_only_metadata(self):
        self.source["payload_computed_sha1"] = "0" * 40
        self.checksums = ("0" * 40 + "  " + self.name + "\n").encode()
        self.refresh_checksum()
        self.write_contract()
        receipt = {}
        with (
            patch.object(search, "require_source"),
            patch.object(search.acquisition, "download", side_effect=self.transfer),
            patch.object(search.pub, "prepare") as prepare,
        ):
            with self.assertRaisesRegex(search.pub.ReleaseError, "computed selected-object"):
                search.preserve(self.root, self.work, REVISION, False, receipt)
        prepare.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_successful_cli_emits_only_aggregate_and_does_not_activate_publication(self):
        with (
            patch.object(search, "ROOT", self.root),
            patch.object(search, "require_source"),
            patch.object(search.acquisition, "download", side_effect=self.transfer),
        ):
            self.assertEqual(search.main(self.command()), 0)
        receipt = json.loads(self.receipt_path.read_bytes())
        self.assertEqual(receipt["status"], "dry_run_verified")
        self.assertEqual(receipt["stage"], "complete")
        self.assertNotIn("failure_code", receipt)
        self.assertFalse(receipt["publication"])
        self.assertFalse(receipt["scientific_admission"])
        self.assertFalse(receipt["publication_verified"])
        self.assertEqual(len(receipt["prepared_objects"]), 5)
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, self.receipt_path.read_text())

    def test_receipt_created_during_qualification_is_not_overwritten(self):
        def preserve(*_args):
            self.receipt_path.write_bytes(b"competing receipt")

        with patch.object(search, "preserve", side_effect=preserve):
            self.assertEqual(search.main(self.command()), 1)
        self.assertEqual(self.receipt_path.read_bytes(), b"competing receipt")

    def test_receipt_and_work_symlinks_size_bound_and_exclusive_write(self):
        target = self.base / "target"
        target.mkdir()
        link = self.base / "link"
        link.symlink_to(target, target_is_directory=True)
        with self.assertRaises(search.pub.ReleaseError):
            search.write_receipt(link / "receipt.json", self.work, {})
        with self.assertRaises(search.pub.ReleaseError):
            search.external_path(link / "work")
        with self.assertRaises(search.pub.ReleaseError):
            search.write_receipt(self.work / "receipt.json", self.work, {})
        with self.assertRaises(search.pub.ReleaseError):
            search.write_receipt(self.receipt_path, self.work, {"large": "x" * 65536})
        search.write_receipt(self.receipt_path, self.work, {"original": True})
        with self.assertRaises(search.pub.ReleaseError):
            search.write_receipt(self.receipt_path, self.work, {"original": False})
        self.assertEqual(json.loads(self.receipt_path.read_bytes()), {"original": True})

    def test_final_receipt_recheck_rejects_parent_symlink_introduced_during_mkdir(self):
        parent = self.base / "parent"
        target = self.base / "target"
        target.mkdir()
        original = Path.mkdir

        def mkdir(path, *args, **kwargs):
            result = original(path, *args, **kwargs)
            if path == parent:
                path.rmdir()
                path.symlink_to(target, target_is_directory=True)
            return result

        with patch.object(Path, "mkdir", mkdir):
            with self.assertRaises(search.pub.ReleaseError):
                search.write_receipt(parent / "receipt.json", self.work, {})
        self.assertFalse((target / "receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
