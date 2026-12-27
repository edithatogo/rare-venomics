"""Synthetic controls for three fixed PRIDE listed subsets and their retained holds."""

import copy
import hashlib
import io
import json
import shutil
import signal
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import bronze_source_inventory as inv  # noqa: E402

REVISION = "a" * 40
MARKER = "UNPUBLISHED-SYNTHETIC-OBJECT"


class Response(io.BytesIO):
    def __init__(self, payload, url, declared=None):
        super().__init__(payload)
        self.url = url
        self.declared = len(payload) if declared is None else declared

    def geturl(self):
        return self.url

    def getcode(self):
        return 200

    def getheader(self, name):
        return str(self.declared) if name == "Content-Length" else None


class PrideListedQualificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.work = self.base / "owned-work"
        self.configure("PXD056368")

    def configure(self, accession):
        if self.work.exists():
            shutil.rmtree(self.work)
        (self.work / "cache").mkdir(parents=True)
        (self.work / "native-output").mkdir()
        self.source_id = accession
        self.spec = inv.PRIDE_LISTED_SUBSETS[accession]
        self.contract = json.loads((ROOT / self.spec["contract"]).read_bytes())
        self.project = copy.deepcopy(self.contract["project_selection"])
        self.raw_files, self.payloads, self.names = [], {}, {}
        for index, pin in enumerate(self.contract["objects"]):
            name = f"{MARKER}-{index}.dat"
            payload = b"synthetic source bytes " + bytes([index])
            category = pin["source_file_category"]
            urls = [self.spec["base_url"] + name]
            key = inv.acquisition.digest(
                inv.encoded(
                    [accession, name, urls]
                    if category is not None
                    else [accession, "provider_checksum_inventory", name]
                )
            )
            pin.update(
                opaque_object_id=key,
                name_sha256=inv.acquisition.digest(name.encode()),
                source_size_bytes=len(payload),
                declared_md5=hashlib.md5(payload, usedforsecurity=False).hexdigest(),
            )
            self.payloads[key], self.names[key] = payload, name
            if category is not None:
                row = {
                    "projectAccessions": [accession],
                    "fileName": name,
                    "fileSizeBytes": len(payload),
                    "fileCategory": {"value": category},
                    "checksum": "b" * 40,
                    "publicFileLocations": [{"value": url} for url in urls],
                    "downloadCount": 1,
                }
                pin["source_identity_sha256"] = inv.acquisition.digest(
                    inv.encoded(inv.pxd021561_identity(row))
                )
                self.raw_files.append(row)
        self.byte_count = len(next(iter(self.payloads.values())))
        for group in self.contract["groups"]:
            members = [self.contract["objects"][index] for index in group["object_indices"]]
            group["opaque_object_ids"] = [pin["opaque_object_id"] for pin in members]
            group["selected_bytes"] = sum(pin["source_size_bytes"] for pin in members)
        self.contract["selected_bytes"] = sum(len(payload) for payload in self.payloads.values())
        self.held_name = f"{MARKER}-held.px"
        (held,) = self.contract["held_checksum_declarations"]
        held.update(
            opaque_object_id=inv.acquisition.digest(
                inv.encoded([accession, "unlocated_checksum_declaration", self.held_name])
            ),
            name_sha256=inv.acquisition.digest(self.held_name.encode()),
            source_size_bytes=7,
            declared_md5=hashlib.md5(b"unread!", usedforsecurity=False).hexdigest(),
        )
        self.contract["checksum_declared_bytes"] = self.contract["selected_bytes"] + 7
        self.checksums = (
            "File-Name File-MD5Checksum File-Size\n"
            + "".join(
                f"{self.names[pin['opaque_object_id']]} "
                f"{pin['declared_md5']} {pin['source_size_bytes']}\n"
                for pin in self.contract["objects"]
            )
            + f"{self.held_name} {held['declared_md5']} {held['source_size_bytes']}\n"
        ).encode()
        self.metadata = {
            "source_id": accession,
            "status": "complete_primary_response_enumerated",
            "source_file_count": self.spec["indexed_count"],
        }
        self.write_responses()

    def write_responses(self):
        self.metadata["files"] = [
            {
                "source_record_sha256": inv.acquisition.digest(inv.encoded(row)),
                "opaque_object_id": inv.acquisition.digest(
                    inv.encoded(
                        [
                            self.source_id,
                            row["fileName"],
                            [value["value"] for value in row["publicFileLocations"]],
                        ]
                    )
                ),
            }
            for row in self.raw_files
        ]
        requests = []
        for url, value in (
            (inv.endpoint(self.source_id), self.project),
            (inv.endpoint(self.source_id, True), self.raw_files),
        ):
            raw = inv.encoded(value)
            key = inv.acquisition.digest(url.encode())
            (self.work / "cache" / f"{key}.body").write_bytes(raw)
            requests.append(
                {
                    "url": url,
                    "final_url": url,
                    "request_id": key,
                    "http_status": 200,
                    "error": None,
                    "cache_object": f"{key}.body",
                    "cache_reused": False,
                    "bytes": len(raw),
                    "sha256": inv.acquisition.digest(raw),
                }
            )
        (self.work / "native-output" / "requests.jsonl").write_bytes(
            b"".join((json.dumps(row, sort_keys=True) + "\n").encode() for row in requests)
        )

    def download(self, source, path, batch, *, observations, exact_size_restart=False):
        self.assertEqual(source.accession, self.source_id)
        self.assertEqual(batch.adapter, "fixed-pride-object")
        self.assertEqual(batch.sources, (source,))
        self.assertEqual(batch.limits["retries"], 1)
        self.assertEqual(batch.batch_sha256, self.spec["sha256"])
        self.assertIsNone(source.expected_sha256)
        self.assertFalse(path.exists())
        if source.name == "checksum-metadata":
            self.assertFalse(exact_size_restart)
            self.assertEqual(source.url, self.spec["checksum_url"])
            self.assertEqual(batch.limits["max_object_bytes"], 16_384)
            self.assertEqual(batch.limits["timeout_seconds"], 60)
            payload = self.checksums
        else:
            self.assertTrue(exact_size_restart)
            self.assertEqual(
                batch.batch_id, f"{self.source_id.lower()}-listed-object-qualification"
            )
            self.assertEqual(source.url, self.spec["base_url"] + self.names[source.name])
            self.assertEqual(source.expected_bytes, len(self.payloads[source.name]))
            self.assertEqual(batch.limits["max_object_bytes"], self.spec["max_object_bytes"])
            self.assertGreater(batch.limits["timeout_seconds"], 0)
            self.assertLessEqual(batch.limits["timeout_seconds"], 900)
            payload = self.payloads[source.name]
        observations.append({"number": 1, "received_bytes": len(payload)})
        path.write_bytes(payload)
        return source.url

    def qualify(self, index=0, *, downloader=None, free=None, clock=None, clean=True):
        report = {}
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(inv, "load_pride_listed_contract", return_value=self.contract),
            patch.object(
                inv.acquisition, "download", side_effect=downloader or self.download
            ) as get,
            patch.object(inv.shutil, "disk_usage") as disk,
            patch.object(inv.time, "monotonic", return_value=100, side_effect=clock),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            if free is None:
                disk.return_value.free = 10_000_000_000
            else:
                disk.side_effect = [Mock(free=value) for value in free]
            inv.qualify_pride_listed_object(self.work, self.metadata, report, self.source_id, index)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertNotIn(MARKER, inv.encoded(report).decode())
        self.assertFalse((self.work / "checksum-metadata").exists())
        if clean:
            self.assertFalse((self.work / "temporary-object").exists())
        return report["listed_subset_qualification"], get

    def test_real_contracts_preserve_all_listed_objects_and_unlocated_declarations(self):
        expected = {
            "PXD056368": (35, 35, 36, 5_704_471_862, 2, 3976),
            "PXD066016": (27, 27, 28, 28_222_763_663, 9, 5175),
            "PXD073641": (41, 42, 43, 11_323_829_425, 4, 10369),
        }
        self.assertEqual(set(inv.PRIDE_LISTED_SUBSETS), set(expected))
        for accession, values in expected.items():
            with self.subTest(source=accession):
                spec = inv.PRIDE_LISTED_SUBSETS[accession]
                contract = inv.load_pride_listed_contract(ROOT, accession)
                self.assertEqual(
                    inv.acquisition.digest((ROOT / spec["contract"]).read_bytes()), spec["sha256"]
                )
                indexed, selected, declared, size, groups, held_size = values
                self.assertEqual(
                    (contract["indexed_count"], contract["selected_count"]),
                    (indexed, selected),
                )
                self.assertEqual(contract["checksum_declared_count"], declared)
                self.assertEqual(contract["selected_bytes"], size)
                self.assertEqual(contract["checksum_declared_bytes"], size + held_size)
                self.assertEqual(len(contract["groups"]), groups)
                self.assertEqual(
                    [i for group in contract["groups"] for i in group["object_indices"]],
                    list(range(selected)),
                )
                self.assertTrue(
                    all(group["selected_bytes"] <= 4_000_000_000 for group in contract["groups"])
                )
                self.assertEqual(sum(contract["role_counts"].values()), selected)
                self.assertEqual(
                    contract["project_selection"]["license"], "Creative Commons Public Domain (CC0)"
                )
                self.assertFalse(contract["rights"]["human_clinical_source"])
                (held,) = contract["held_checksum_declarations"]
                self.assertIsNone(held["confirmed_public_locator"])
                self.assertFalse(held["selected_for_bytes"])
                self.assertFalse(held["original_bytes_verified"])
                self.assertNotIn(
                    held["opaque_object_id"],
                    [key for group in contract["groups"] for key in group["opaque_object_ids"]],
                )
                self.assertFalse(contract["publication"])
                self.assertFalse(contract["full_source_backup_complete"])
                self.assertFalse(contract["scientific_admission"])
        cobra = inv.load_pride_listed_contract(ROOT, "PXD073641")
        self.assertEqual(
            [item["accession"] for item in cobra["project_selection"]["organisms"]],
            ["NEWT:3123106", "NEWT:8764"],
        )
        self.assertIsNotNone(cobra["retained_holds"]["taxonomy"])
        wasp = inv.load_pride_listed_contract(ROOT, "PXD056368")
        self.assertEqual(wasp["retained_holds"]["linked_modality"]["source_id"], "MTBLS11304")

    def test_each_source_qualifies_only_its_selected_object(self):
        for accession in inv.PRIDE_LISTED_SUBSETS:
            with self.subTest(source=accession):
                self.configure(accession)
                result, get = self.qualify()
                pin = self.contract["objects"][0]
                self.assertEqual(result["source_id"], accession)
                self.assertEqual(result["status"], "qualified")
                self.assertEqual(result["qualified_count"], 1)
                self.assertEqual(result["qualified_bytes"], self.byte_count)
                self.assertEqual(get.call_count, 2)
                self.assertTrue(result["source_selection_verified"])
                self.assertTrue(result["metadata_cleanup_complete"])
                self.assertEqual(
                    result["checksum_declarations_verified"], self.spec["selected_count"] + 1
                )
                self.assertEqual(result["unlocated_declarations_verified"], 1)
                self.assertEqual(result["unlocated_declaration_count"], 1)
                self.assertEqual(result["unlocated_declared_bytes"], 7)
                self.assertEqual(result["unlocated_qualified_count"], 0)
                self.assertFalse(result["group_qualified"])
                self.assertFalse(result["full_source_backup_complete"])
                self.assertFalse(result["publication"])
                self.assertFalse(result["scientific_admission"])
                self.assertFalse(result["contents_reviewed"])
                self.assertFalse(result["disclosure_approved"])
                self.assertEqual(result["qualified_role_counts"][pin["role"]], 1)
                (attempt,) = result["attempts"]
                self.assertEqual(attempt["observed_bytes"], self.byte_count)
                self.assertEqual(
                    attempt["observed_sha256"],
                    hashlib.sha256(self.payloads[pin["opaque_object_id"]]).hexdigest(),
                )
                self.assertEqual(attempt["computed_md5"], pin["declared_md5"])
                self.assertTrue(attempt["declared_md5_matches"])
                self.assertEqual(attempt["source_checksum_algorithm"], "MD5")
                self.assertTrue(attempt["temporary_object_removed"])

    def test_checksum_companion_keeps_separate_role_and_no_native_identity(self):
        self.configure("PXD073641")
        result, get = self.qualify(41)
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(get.call_count, 2)
        self.assertEqual(result["indexed_objects"], 41)
        self.assertEqual(result["listed_objects"], 42)
        self.assertEqual(result["checksum_declared_objects"], 43)
        (attempt,) = result["attempts"]
        self.assertEqual(attempt["role"], "provider_checksum_inventory")
        self.assertIsNone(attempt["source_identity_sha256"])
        self.assertIsNone(attempt["source_file_category"])
        self.assertEqual(result["qualified_role_counts"]["provider_checksum_inventory"], 1)
        self.assertEqual(result["qualified_role_counts"]["raw_original"], 0)
        self.assertEqual(sum(result["qualified_role_counts"].values()), 1)
        self.assertEqual(result["unlocated_qualified_count"], 0)
        self.assertFalse(result["full_source_backup_complete"])

    def test_changed_terms_taxonomy_or_accession_stop_before_requests(self):
        original = copy.deepcopy(self.project)
        for changes in (
            {"license": "unreviewed"},
            {"accession": "PXD000000"},
            {"organisms": []},
        ):
            with self.subTest(change=changes):
                self.project = {**original, **changes}
                self.write_responses()
                result, get = self.qualify()
                get.assert_not_called()
                self.assertFalse(result["source_selection_verified"])
                self.assertEqual(result["error_code"], "payload_current_declaration_mismatch")
        self.project = original

    def test_changed_native_identity_stops_before_checksum_or_original_request(self):
        originals = copy.deepcopy(self.raw_files)
        for field, value in (
            ("fileSizeBytes", 99),
            ("checksum", "c" * 40),
            ("projectAccessions", [self.source_id, "PXD000000"]),
            ("publicFileLocations", [{"value": self.spec["base_url"] + "different.raw"}]),
        ):
            with self.subTest(field=field):
                self.raw_files = copy.deepcopy(originals)
                self.raw_files[0][field] = value
                self.write_responses()
                result, get = self.qualify()
                get.assert_not_called()
                self.assertEqual(result["qualified_count"], 0)
        self.raw_files = originals
        self.raw_files.append(copy.deepcopy(originals[0]))
        self.write_responses()
        result, get = self.qualify()
        get.assert_not_called()
        self.assertEqual(result["error_code"], "deposit_selection_mismatch")

    def test_mutable_counter_is_received_without_changing_frozen_identity(self):
        self.raw_files[0]["downloadCount"] += 1
        self.write_responses()
        result, _ = self.qualify()
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(len(result["metadata_responses"]), 2)

    def test_explicit_md5_inventory_requires_every_fixed_name_size_and_checksum(self):
        original = self.checksums
        lines = original.splitlines(keepends=True)
        invalid = (
            b"Unknown-Algorithm Header Bytes\n" + b"".join(lines[1:]),
            b"".join(lines[:-1]),
            original + lines[-1],
            original.replace(
                f" {self.byte_count}\n".encode(), f" {self.byte_count + 1}\n".encode(), 1
            ),
            original.replace(self.contract["objects"][0]["declared_md5"].encode(), b"0" * 32, 1),
        )
        for body in invalid:
            with self.subTest(body_hash=hashlib.sha256(body).hexdigest()):
                self.checksums = body
                result, get = self.qualify()
                self.assertEqual(get.call_count, 1)
                self.assertFalse(result["source_selection_verified"])
                self.assertEqual(result["error_code"], "deposit_inventory_mismatch")
                self.assertTrue(result["metadata_cleanup_complete"])
        self.checksums = original

    def test_wrong_size_and_wrong_md5_fail_and_cleanup(self):
        for body in (b"x", b"x" * self.byte_count):

            def download(source, path, batch, *, observations, exact_size_restart=False, body=body):
                if source.name == "checksum-metadata":
                    return self.download(source, path, batch, observations=observations)
                observations.append({"number": 1, "received_bytes": len(body)})
                path.write_bytes(body)
                return source.url

            with self.subTest(size=len(body)):
                result, _ = self.qualify(downloader=download)
                self.assertEqual(result["qualified_count"], 0)
                self.assertEqual(result["status"], "failed")
                (attempt,) = result["attempts"]
                expected = (
                    "payload_size_mismatch"
                    if len(body) != self.byte_count
                    else "deposit_checksum_mismatch"
                )
                self.assertEqual(attempt["error_code"], expected)
                self.assertTrue(attempt["temporary_object_removed"])
                self.assertEqual(attempt["transferred_bytes"], len(body))

    def test_existing_helper_restarts_short_object_without_range_or_losing_bytes(self):
        real_download = inv.acquisition.download
        pin = self.contract["objects"][0]
        payload = self.payloads[pin["opaque_object_id"]]
        original_calls = 0
        requests = []

        def open_source(request, *, timeout):
            nonlocal original_calls
            requests.append(request)
            self.assertIsInstance(request, str)
            if request == self.spec["checksum_url"]:
                return Response(self.checksums, request)
            original_calls += 1
            self.assertEqual(request, self.spec["base_url"] + self.names[pin["opaque_object_id"]])
            body = payload[:4] if original_calls == 1 else payload
            return Response(body, request, len(payload))

        with patch.object(inv.acquisition.urllib.request, "build_opener") as build:
            build.return_value.open.side_effect = open_source
            result, _ = self.qualify(downloader=real_download)
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(original_calls, 2)
        self.assertTrue(all(isinstance(request, str) for request in requests))
        self.assertTrue(
            all(
                isinstance(call.args[0], inv.acquisition.NoRedirect)
                for call in build.call_args_list
            )
        )
        (attempt,) = result["attempts"]
        self.assertEqual(attempt["transferred_bytes"], 4 + len(payload))
        self.assertEqual(
            [row["outcome"] for row in attempt["transfer_attempts"]],
            ["short_response", "complete"],
        )
        self.assertEqual(len(attempt["transfer_attempts"]), 2)
        self.assertTrue(
            all(type(row["elapsed_milliseconds"]) is int for row in attempt["transfer_attempts"])
        )

    def test_existing_transport_rejects_redirected_original_without_retry(self):
        real_download = inv.acquisition.download

        def open_source(request, *, timeout):
            if request == self.spec["checksum_url"]:
                return Response(self.checksums, request)
            return Response(b"unread", "https://example.invalid/" + MARKER, self.byte_count)

        with patch.object(inv.acquisition.urllib.request, "build_opener") as build:
            build.return_value.open.side_effect = open_source
            result, _ = self.qualify(downloader=real_download)
        (attempt,) = result["attempts"]
        self.assertEqual(attempt["error_code"], "payload_transfer_response_route")
        self.assertEqual(len(attempt["transfer_attempts"]), 1)
        self.assertEqual(attempt["transferred_bytes"], 0)
        self.assertTrue(attempt["temporary_object_removed"])

    @unittest.skipUnless(hasattr(signal, "setitimer"), "Hosted qualifier requires Linux timers")
    def test_real_alarm_interrupts_blocked_object_and_preserves_cleanup(self):
        deadline = inv.payload_deadline
        previous = signal.getsignal(signal.SIGALRM)

        def download(source, path, batch, *, observations, exact_size_restart=False):
            if source.name == "checksum-metadata":
                return self.download(source, path, batch, observations=observations)
            path.write_bytes(b"part")
            observations.append({"number": 1, "received_bytes": 4})
            signal.pause()
            raise AssertionError("alarm did not interrupt the synthetic wait")

        with patch.object(
            inv,
            "payload_deadline",
            side_effect=lambda seconds: deadline(60 if seconds == 60 else 0.02),
        ):
            result, _ = self.qualify(downloader=download)
        self.assertEqual(result["attempts"][0]["error_code"], "payload_time_budget")
        self.assertEqual(result["attempts"][0]["transferred_bytes"], 4)
        self.assertTrue(result["attempts"][0]["temporary_object_removed"])
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)

    def test_disk_reserve_and_remaining_deadline_stop_before_original(self):
        result, get = self.qualify(free=[10_000_000_000, 2_000_000_000 + self.byte_count - 1])
        self.assertEqual(get.call_count, 1)
        self.assertEqual(result["attempts"][0]["error_code"], "payload_disk_reserve")
        result, get = self.qualify(clock=[100, 1061])
        self.assertEqual(get.call_count, 1)
        self.assertEqual(result["attempts"][0]["error_code"], "payload_time_budget")

    def test_preexisting_original_is_not_overwritten_or_attributed(self):
        path = self.work / "temporary-object"
        path.write_bytes(b"preexisting")
        result, get = self.qualify(clean=False)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(path.read_bytes(), b"preexisting")
        self.assertFalse(result["attempts"][0]["download_attempted"])
        self.assertFalse(result["attempts"][0]["temporary_object_removed"])
        self.assertEqual(result["qualified_count"], 0)

    def test_cleanup_failure_prevents_object_credit(self):
        unlink = Path.unlink

        def refuse_original(path, *args, **kwargs):
            if path == self.work / "temporary-object":
                raise OSError(MARKER)
            return unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", refuse_original):
            result, _ = self.qualify(clean=False)
        self.assertEqual(result["qualified_count"], 0)
        self.assertEqual(result["attempts"][0]["error_code"], "payload_cleanup_failed")
        self.assertFalse(result["attempts"][0]["temporary_object_removed"])

    def test_independent_success_does_not_rewrite_prior_failed_receipt(self):
        def fail_original(source, path, batch, *, observations, exact_size_restart=False):
            if source.name == "checksum-metadata":
                return self.download(source, path, batch, observations=observations)
            observations.append({"number": 1, "received_bytes": 4})
            path.write_bytes(b"part")
            raise OSError(MARKER)

        first, _ = self.qualify(0, downloader=fail_original)
        retained = copy.deepcopy(first)
        second, _ = self.qualify(1)
        self.assertEqual(first, retained)
        self.assertEqual(first["status"], "failed")
        self.assertEqual(second["status"], "qualified")
        self.assertEqual(second["qualified_count"], 1)
        self.assertFalse(second["group_qualified"])

    def test_three_restart_identities_reject_cross_source_routes_and_limits(self):
        for accession in inv.PRIDE_LISTED_SUBSETS:
            self.configure(accession)
            source = inv.acquisition.Source(
                accession, "object", self.spec["base_url"] + "fixed.raw", self.byte_count
            )
            limits = {
                "max_object_bytes": self.spec["max_object_bytes"],
                "timeout_seconds": 900,
                "retries": 1,
            }
            invalid = (
                (
                    inv.acquisition.Source("PXD000000", source.name, source.url, self.byte_count),
                    limits,
                ),
                (
                    inv.acquisition.Source(
                        accession, source.name, "https://example.invalid/file", self.byte_count
                    ),
                    limits,
                ),
                (source, {**limits, "max_object_bytes": self.spec["max_object_bytes"] - 1}),
                (source, {**limits, "timeout_seconds": 0}),
                (source, {**limits, "timeout_seconds": 901}),
                (source, {**limits, "timeout_seconds": True}),
                (source, {**limits, "retries": 0}),
            )
            for selected, bound in invalid:
                batch = inv.acquisition.Batch(
                    f"{accession.lower()}-listed-object-qualification",
                    "fixed-pride-object",
                    self.spec["contract"],
                    self.spec["sha256"],
                    self.spec["sha256"],
                    (selected,),
                    bound,
                )
                with (
                    self.subTest(source=accession, limit=bound, url=selected.url),
                    patch.object(inv.acquisition.urllib.request, "build_opener") as opener,
                    self.assertRaisesRegex(ValueError, "fixed bounded object"),
                ):
                    inv.acquisition.download(
                        selected, self.work / "rejected", batch, exact_size_restart=True
                    )
                opener.assert_not_called()
            batch = inv.acquisition.Batch(
                f"{accession.lower()}-listed-object-qualification",
                "fixed-pride-object",
                self.spec["contract"],
                self.spec["sha256"],
                self.spec["sha256"],
                (source,),
                limits,
            )
            payload = b"x" * self.byte_count
            opener = Mock()
            opener.open.return_value = Response(payload, source.url)
            target = self.work / "accepted"
            with patch.object(inv.acquisition.urllib.request, "build_opener", return_value=opener):
                self.assertEqual(
                    inv.acquisition.download(source, target, batch, exact_size_restart=True),
                    source.url,
                )
            self.assertEqual(target.read_bytes(), payload)
            target.unlink()

    def test_default_off_and_conflicting_modes_cannot_enter_any_listed_qualification(self):
        destination = self.base / "default.json"
        work = self.base / "cli-work"
        with (
            patch.object(inv, "require_source"),
            patch.object(inv, "load_input", return_value=[]),
            patch.object(inv, "enumerate_sources") as enumeration,
            patch.object(inv, "qualify_pride_listed_object") as payload,
        ):
            enumeration.side_effect = lambda root, work, sources, receipt, **kwargs: receipt.update(
                status="fixed_native_subset_enumerated"
            )
            self.assertEqual(
                inv.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work-dir",
                        str(work),
                        "--receipt",
                        str(destination),
                    ]
                ),
                0,
            )
        payload.assert_not_called()
        receipt = json.loads(destination.read_bytes())
        self.assertNotIn("listed_subset_qualification", receipt)
        for spec in inv.PRIDE_LISTED_SUBSETS.values():
            self.assertNotIn(spec["contract"], receipt["source_bindings"])
        for accession, spec in inv.PRIDE_LISTED_SUBSETS.items():
            option = f"--qualify-{accession.lower()}-object"
            conflicts = [
                ["--qualify-pxd016503"],
                ["--qualify-pxd021561"],
                ["--recover-pxd016503-object", "0"],
                ["--qualify-pxd021060-object", "0"],
                *[
                    [f"--qualify-{other.lower()}-object", "0"]
                    for other in inv.PRIDE_LISTED_SUBSETS
                    if other != accession
                ],
            ]
            for case, extra in enumerate(conflicts):
                destination = self.base / f"conflict-{accession}-{case}.json"
                with (
                    self.subTest(source=accession, conflicting=extra),
                    patch.object(inv, "require_source") as guard,
                    patch.object(inv, "enumerate_sources") as native,
                ):
                    self.assertEqual(
                        inv.main(
                            [
                                "--source-revision",
                                REVISION,
                                "--work-dir",
                                str(work),
                                "--receipt",
                                str(destination),
                                option,
                                "0",
                                *extra,
                            ]
                        ),
                        1,
                    )
                guard.assert_not_called()
                native.assert_not_called()
                receipt = json.loads(destination.read_bytes())
                self.assertEqual(receipt["error_code"], "payload_selectors_conflict")
            for index in ("-1", str(spec["selected_count"])):
                with (
                    self.subTest(source=accession, invalid=index),
                    redirect_stderr(io.StringIO()),
                    self.assertRaises(SystemExit),
                ):
                    inv.main(
                        [
                            "--source-revision",
                            REVISION,
                            "--work-dir",
                            str(work),
                            "--receipt",
                            str(self.base / "invalid.json"),
                            option,
                            index,
                        ]
                    )

    def test_main_requires_selected_success_and_both_current_source_checks(self):
        cases = (
            ("qualified", False, 0),
            ("failed", False, 1),
            (None, False, 1),
            ("qualified", True, 1),
        )
        for accession, spec in inv.PRIDE_LISTED_SUBSETS.items():
            selected_index = spec["selected_count"] - 1
            for case, (status, stale, expected) in enumerate(cases):

                def enumeration(
                    root,
                    work,
                    sources,
                    receipt,
                    *,
                    result=status,
                    source_id=accession,
                    chosen=selected_index,
                    **kwargs,
                ):
                    self.assertEqual(kwargs, {"listed_subset_selection": (source_id, chosen)})
                    receipt["status"] = "fixed_native_subset_enumerated"
                    if result is not None:
                        receipt["listed_subset_qualification"] = {"status": result}

                destination = self.base / f"{accession}-{case}.json"
                work = self.base / f"cli-work-{accession}-{case}"
                with (
                    patch.object(inv, "require_source") as guard,
                    patch.object(inv, "enumerate_sources", side_effect=enumeration),
                ):
                    if stale:
                        guard.side_effect = [
                            None,
                            inv.InventoryValidationError("current main differs"),
                        ]
                    code = inv.main(
                        [
                            "--source-revision",
                            REVISION,
                            "--work-dir",
                            str(work),
                            "--receipt",
                            str(destination),
                            f"--qualify-{accession.lower()}-object",
                            str(selected_index),
                        ]
                    )
                self.assertEqual(code, expected)
                self.assertEqual(guard.call_count, 2)
                receipt = json.loads(destination.read_bytes())
                self.assertEqual(receipt["listed_subset_source_id"], accession)
                self.assertEqual(receipt["listed_subset_contract_sha256"], spec["sha256"])
                self.assertTrue(receipt["source_before_validated"])
                self.assertEqual(receipt["source_after_validated"], not stale)
                self.assertEqual(set(receipt["source_bindings"]), {*inv.CODE, spec["contract"]})
                self.assertFalse(receipt["publication"])
                if stale:
                    self.assertEqual(receipt["error_code"], "current_main_mismatch")
                    self.assertEqual(receipt["listed_subset_qualification"]["status"], "qualified")

    def test_native_wrapper_cleans_owned_originals_after_selected_failure(self):
        work = self.base / "native-owned"
        report = {}

        def fail_selected(directory, metadata, receipt, accession, index):
            self.assertEqual(
                (metadata["source_id"], accession, index), ("PXD056368", "PXD056368", 3)
            )
            (directory / "temporary-object").write_bytes(b"synthetic")
            raise RuntimeError(MARKER)

        process = Mock()
        process.__enter__ = Mock(return_value=process)
        process.__exit__ = Mock(return_value=False)
        process.wait.return_value = 0
        with (
            patch.object(
                inv.subprocess, "check_output", return_value="rustc 1.95.0 (abcdef0 2026-03-05)"
            ),
            patch.object(inv.subprocess, "Popen", return_value=process),
            patch.object(inv, "receive_checkpoints", return_value=[self.metadata]),
            patch.object(inv, "qualify_pride_listed_object", side_effect=fail_selected),
            self.assertRaises(RuntimeError),
        ):
            inv.enumerate_sources(ROOT, work, [], report, listed_subset_selection=("PXD056368", 3))
        self.assertFalse(work.exists())
        self.assertTrue(report["raw_metadata_cleanup_complete"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_fixed_workflow_choices_keep_manual_scope_and_distinct_receipts(self):
        workflow = (ROOT / inv.WORKFLOW).read_text(encoding="utf-8")
        call = workflow.split("  workflow_call:\n", 1)[1].split("  workflow_dispatch:\n", 1)[0]
        job = workflow.split("\n  bronze-source-metadata:\n", 1)[1].split(
            "\n  pride-search-evidence:\n", 1
        )[0]
        ordered = [*inv.PRIDE_LISTED_SUBSETS]
        for position, accession in enumerate(ordered):
            option = f"qualify_{accession.lower()}_object"
            next_option = (
                f"qualify_{ordered[position + 1].lower()}_object"
                if position + 1 < len(ordered)
                else "inspect_bronze_source_metadata"
            )
            block = workflow.split(f"      {option}:\n", 1)[1].split(f"      {next_option}:\n", 1)[
                0
            ]
            self.assertNotIn(option, call)
            self.assertIn("type: choice", block)
            self.assertIn("default: disabled", block)
            count = inv.PRIDE_LISTED_SUBSETS[accession]["selected_count"]
            for index in range(count):
                self.assertIn(f"          - '{index}'", block)
                self.assertIn(f"inputs.{option} == '{index}' && '[{index}]'", job)
            self.assertNotIn(f"          - '{count}'", block)
            self.assertIn(
                f'qualification+=(--qualify-{accession.lower()}-object "$RECOVERY_OBJECT")', job
            )
            self.assertIn(f"format('-{accession.lower()}-{{0}}', matrix.object)", job)
        self.assertIn("github.event_name == 'workflow_dispatch'", job)
        self.assertIn("github.ref == 'refs/heads/main'", job)
        self.assertIn("max-parallel: 2", job)
        self.assertIn("fail-fast: false", job)
        self.assertIn("timeout-minutes: 55", job)
        self.assertIn("contents: read", job)
        self.assertIn("format('-pxd021060-{0}', matrix.object)", job)
        self.assertIn("format('-pxd016503-{0}', matrix.object)", job)
        self.assertIn("if: always()", job)
        self.assertIn("path: $" + "{{ runner.temp }}/bronze-source-inventory-receipt.json", job)
        self.assertNotIn("id-token:", job)
        self.assertNotIn("--url", job)
        self.assertNotIn("--upload", job)

    def test_complete_declarations_do_not_construct_unlocated_routes(self):
        for accession in inv.PRIDE_LISTED_SUBSETS:
            self.configure(accession)
            receipt = {}
            with (
                patch.object(inv.acquisition, "download", side_effect=self.download) as get,
                patch.object(inv.shutil, "disk_usage", return_value=Mock(free=10_000_000_000)),
            ):
                sources = inv.select_pride_listed_source(
                    self.work, self.metadata, self.contract, receipt
                )
            self.assertEqual(get.call_count, 1)
            self.assertEqual(len(sources), self.spec["selected_count"])
            (held,) = self.contract["held_checksum_declarations"]
            self.assertNotIn(held["opaque_object_id"], sources)
            self.assertTrue(all(self.held_name not in source.url for source in sources.values()))
            self.assertEqual(receipt["checksum_declarations_verified"], len(sources) + 1)
            self.assertEqual(receipt["unlocated_declarations_verified"], 1)
            self.assertTrue(receipt["metadata_cleanup_complete"])

    def test_missing_or_changed_unlocated_declaration_stops_original_request(self):
        for accession in inv.PRIDE_LISTED_SUBSETS:
            self.configure(accession)
            original = self.checksums
            (held,) = self.contract["held_checksum_declarations"]
            held_line = (
                f"{self.held_name} {held['declared_md5']} {held['source_size_bytes']}\n"
            ).encode()
            invalid = (
                original.replace(held_line, b""),
                original + held_line,
                original.replace(held["declared_md5"].encode(), b"0" * 32),
                original.replace(held_line, held_line.replace(b" 7\n", b" 8\n")),
            )
            for body in invalid:
                with self.subTest(source=accession, altered=body):
                    self.checksums = body
                    result, get = self.qualify()
                    self.assertEqual(get.call_count, 1)
                    self.assertEqual(result["status"], "failed")
                    self.assertEqual(result["qualified_count"], 0)
                    self.assertEqual(result["unlocated_qualified_count"], 0)
                    self.assertEqual(result["attempts"], [])
                    self.assertEqual(result["error_code"], "deposit_inventory_mismatch")
                    self.assertTrue(result["metadata_cleanup_complete"])
            self.checksums = original

    def test_scientific_and_linked_modality_holds_do_not_grant_or_remove_byte_credit(self):
        for accession in inv.PRIDE_LISTED_SUBSETS:
            self.configure(accession)
            result, _ = self.qualify()
            self.assertEqual(result["status"], "qualified")
            self.assertEqual(result["qualified_count"], 1)
            self.assertEqual(result["taxonomy_discrepancy_retained"], accession == "PXD073641")
            self.assertEqual(result["linked_modality_unresolved"], accession == "PXD056368")
            self.assertEqual(result["unlocated_qualified_count"], 0)
            self.assertFalse(result["scientific_admission"])
            self.assertFalse(result["disclosure_approved"])
            self.assertFalse(result["full_source_backup_complete"])
            self.assertFalse(result["publication"])

    def test_source_and_indices_are_finite_before_any_acquisition(self):
        for accession, spec in inv.PRIDE_LISTED_SUBSETS.items():
            self.configure(accession)
            for index in (-1, spec["selected_count"], True, "0"):
                with self.subTest(source=accession, invalid=index):
                    result, get = self.qualify(index)
                    get.assert_not_called()
                    self.assertEqual(result["qualified_count"], 0)
                    self.assertEqual(result["error_code"], "deposit_object_index_mismatch")
        with (
            patch.object(inv.acquisition, "download") as get,
            self.assertRaisesRegex(inv.InventoryValidationError, "listed subset source"),
        ):
            inv.qualify_pride_listed_object(self.work, self.metadata, {}, "PXD000000", 0)
        get.assert_not_called()

    def test_metadata_cleanup_failure_prevents_original_request(self):
        original_unlink = Path.unlink

        def unlink(path, *args, **kwargs):
            if path.name == "checksum-metadata":
                raise OSError(MARKER)
            return original_unlink(path, *args, **kwargs)

        report = {}
        with (
            patch.object(inv, "load_pride_listed_contract", return_value=self.contract),
            patch.object(inv.acquisition, "download", side_effect=self.download) as get,
            patch.object(inv.shutil, "disk_usage", return_value=Mock(free=10_000_000_000)),
            patch.object(Path, "unlink", unlink),
        ):
            inv.qualify_pride_listed_object(self.work, self.metadata, report, self.source_id, 0)
        result = report["listed_subset_qualification"]
        self.assertEqual(get.call_count, 1)
        self.assertFalse(result["metadata_cleanup_complete"])
        self.assertFalse(result["source_selection_verified"])
        self.assertEqual(result["attempts"], [])
        self.assertEqual(result["qualified_count"], 0)
        self.assertFalse((self.work / "temporary-object").exists())
        self.assertNotIn(MARKER, inv.encoded(report).decode())
        (self.work / "checksum-metadata").unlink()


if __name__ == "__main__":
    unittest.main()
