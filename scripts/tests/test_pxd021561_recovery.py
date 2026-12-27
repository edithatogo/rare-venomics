"""Synthetic receiving controls for one frozen PXD021561 object per hosted job."""

import copy
import hashlib
import io
import json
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


class Pxd021561RecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.work = self.base / "owned-work"
        (self.work / "cache").mkdir(parents=True)
        (self.work / "native-output").mkdir()
        self.contract = json.loads((ROOT / inv.PXD021561_CONTRACT).read_bytes())
        self.project = copy.deepcopy(self.contract["project_selection"])
        old_indices = {
            pin["opaque_object_id"]: index for index, pin in enumerate(self.contract["objects"])
        }
        group_indices = [
            [old_indices[key] for key in group["opaque_object_ids"]]
            for group in self.contract["groups"]
        ]
        self.raw_files, self.payloads, self.names = [], {}, {}
        for index, pin in enumerate(self.contract["objects"]):
            name = f"{MARKER}-{index}.dat"
            payload = b"synthetic source bytes " + bytes([index])
            category = pin["source_file_category"]
            urls = [inv.PXD021561_BASE + name]
            key = inv.acquisition.digest(
                inv.encoded(
                    ["PXD021561", name, urls]
                    if category is not None
                    else ["PXD021561", "provider_manifest", name]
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
                    "projectAccessions": ["PXD021561"],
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
        for group, indices in zip(self.contract["groups"], group_indices, strict=True):
            members = [self.contract["objects"][index] for index in indices]
            group["opaque_object_ids"] = [pin["opaque_object_id"] for pin in members]
            group["selected_bytes"] = sum(pin["source_size_bytes"] for pin in members)
        self.contract["selected_bytes"] = sum(len(payload) for payload in self.payloads.values())
        self.checksums = (
            "File-Name File-MD5Checksum File-Size\n"
            + "".join(
                f"{self.names[pin['opaque_object_id']]} "
                f"{pin['declared_md5']} {pin['source_size_bytes']}\n"
                for pin in self.contract["objects"]
            )
        ).encode()
        self.metadata = {
            "source_id": "PXD021561",
            "status": "complete_primary_response_enumerated",
            "source_file_count": 32,
        }
        self.write_responses()

    def write_responses(self):
        self.metadata["files"] = [
            {
                "source_record_sha256": inv.acquisition.digest(inv.encoded(row)),
                "opaque_object_id": inv.acquisition.digest(
                    inv.encoded(
                        [
                            "PXD021561",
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
            (inv.endpoint("PXD021561"), self.project),
            (inv.endpoint("PXD021561", True), self.raw_files),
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
        self.assertEqual(source.accession, "PXD021561")
        self.assertEqual(batch.adapter, "fixed-pride-object")
        self.assertEqual(batch.sources, (source,))
        self.assertEqual(batch.limits["retries"], 1)
        self.assertEqual(batch.batch_sha256, inv.PXD021561_CONTRACT_SHA256)
        self.assertIsNone(source.expected_sha256)
        self.assertFalse(path.exists())
        if source.name == "checksum-metadata":
            self.assertFalse(exact_size_restart)
            self.assertEqual(source.url, inv.PXD021561_CHECKSUM_URL)
            self.assertEqual(batch.limits["max_object_bytes"], 16_384)
            self.assertEqual(batch.limits["timeout_seconds"], 60)
            payload = self.checksums
        else:
            self.assertTrue(exact_size_restart)
            self.assertEqual(batch.batch_id, "pxd021561-object-recovery")
            self.assertEqual(source.url, inv.PXD021561_BASE + self.names[source.name])
            self.assertEqual(source.expected_bytes, len(self.payloads[source.name]))
            self.assertEqual(batch.limits["max_object_bytes"], 530_636_432)
            self.assertGreater(batch.limits["timeout_seconds"], 0)
            self.assertLessEqual(batch.limits["timeout_seconds"], 420)
            payload = self.payloads[source.name]
        observations.append({"number": 1, "received_bytes": len(payload)})
        path.write_bytes(payload)
        return source.url

    def qualify(self, index=0, *, downloader=None, free=None, clock=None, clean=True):
        report = {}
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(inv, "load_pxd021561_contract", return_value=self.contract),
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
            inv.qualify_pxd021561_object(self.work, self.metadata, report, index)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertNotIn(MARKER, inv.encoded(report).decode())
        self.assertFalse((self.work / "checksum-metadata").exists())
        if clean:
            self.assertFalse((self.work / "temporary-object").exists())
        return report["pxd021561_recovery"], get

    def test_real_recovery_contract_retains_the_34_originals_and_two_groups(self):
        contract = inv.load_pxd021561_recovery_contract(ROOT)
        mode = json.loads((ROOT / inv.PXD021561_RECOVERY_CONTRACT).read_bytes())
        self.assertEqual(
            inv.acquisition.digest((ROOT / inv.PXD021561_RECOVERY_CONTRACT).read_bytes()),
            inv.PXD021561_RECOVERY_SHA256,
        )
        self.assertEqual((contract["indexed_count"], contract["selected_count"]), (32, 34))
        self.assertEqual(contract["selected_bytes"], 5_325_693_582)
        self.assertEqual(
            [group["selected_bytes"] for group in contract["groups"]],
            [2_597_537_052, 2_728_156_530],
        )
        self.assertEqual(
            [
                (index, row["source_size_bytes"])
                for index, row in enumerate(contract["objects"])
                if row["role"] == "provider_manifest"
            ],
            [(8, 4466), (21, 3896)],
        )
        self.assertEqual(mode["source_binding_paths"], inv.CODE + [inv.PXD021561_RECOVERY_CONTRACT])
        self.assertEqual(mode["object_indices"], list(range(34)))
        self.assertEqual(mode["limits"], inv.PXD021561_LIMITS)
        self.assertEqual(mode["initial_failure_provenance"]["qualified_count"], 0)
        self.assertEqual(contract["rights"]["cohort_class"], "venom_only")
        self.assertFalse(contract["publication"])

    def test_one_object_has_identity_without_group_or_deposit_credit(self):
        result, get = self.qualify(0)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(result["qualified_count"], 1)
        self.assertEqual(result["qualified_bytes"], self.byte_count)
        self.assertEqual(result["group_selected_count"], 23)
        self.assertFalse(result["group_qualified"])
        self.assertEqual(result["qualified_role_counts"]["raw_original"], 1)
        (attempt,) = result["attempts"]
        payload = self.payloads[attempt["opaque_object_id"]]
        self.assertEqual(attempt["observed_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(
            attempt["computed_md5"], hashlib.md5(payload, usedforsecurity=False).hexdigest()
        )
        self.assertTrue(attempt["declared_md5_matches"])
        self.assertTrue(attempt["temporary_object_removed"])
        self.assertTrue(self.metadata["payloads_downloaded"])
        for key in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "scientific_admission",
            "full_source_backup_complete",
        ):
            self.assertFalse(result[key])

    def test_both_provider_manifests_keep_their_distinct_identity_and_role(self):
        for index in (8, 21):
            with self.subTest(index=index):
                result, get = self.qualify(index)
                self.assertEqual(get.call_count, 2)
                self.assertEqual(result["status"], "qualified")
                self.assertEqual(result["object_index"], index)
                self.assertEqual(result["attempts"][0]["role"], "provider_manifest")
                self.assertIsNone(result["attempts"][0]["source_identity_sha256"])
                self.assertEqual(result["qualified_role_counts"]["provider_manifest"], 1)
                self.assertEqual(sum(result["qualified_role_counts"].values()), 1)
                self.assertFalse(result["group_qualified"])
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
            ("projectAccessions", ["PXD021561", "PXD000000"]),
            ("publicFileLocations", [{"value": inv.PXD021561_BASE + "different.raw"}]),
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
            if request == inv.PXD021561_CHECKSUM_URL:
                return Response(self.checksums, request)
            original_calls += 1
            self.assertEqual(request, inv.PXD021561_BASE + self.names[pin["opaque_object_id"]])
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
            if request == inv.PXD021561_CHECKSUM_URL:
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
    def test_real_alarm_interrupts_the_existing_helper_without_retry_and_cleans(self):
        deadline = inv.payload_deadline
        real_download = inv.acquisition.download
        previous = signal.getsignal(signal.SIGALRM)
        pin = self.contract["objects"][0]
        payload = self.payloads[pin["opaque_object_id"]]
        original_calls = 0
        requests = []

        class InterruptedResponse(Response):
            def read(self, size=-1):
                if self.tell() == 0:
                    return super().read(4)
                signal.pause()
                raise AssertionError("alarm did not interrupt the synthetic response")

        def open_source(request, *, timeout):
            nonlocal original_calls
            requests.append(request)
            self.assertIsInstance(request, str)
            if request == inv.PXD021561_CHECKSUM_URL:
                return Response(self.checksums, request)
            original_calls += 1
            self.assertEqual(request, inv.PXD021561_BASE + self.names[pin["opaque_object_id"]])
            return InterruptedResponse(payload, request)

        with (
            patch.object(inv.acquisition.urllib.request, "build_opener") as build,
            patch.object(
                inv,
                "payload_deadline",
                side_effect=lambda seconds: deadline(60 if seconds == 60 else 0.02),
            ),
        ):
            build.return_value.open.side_effect = open_source
            result, _ = self.qualify(downloader=real_download)
        (attempt,) = result["attempts"]
        self.assertEqual(original_calls, 1)
        self.assertEqual(len(requests), 2)
        self.assertEqual(len(attempt["transfer_attempts"]), 1)
        self.assertEqual(attempt["error_code"], "payload_time_budget")
        self.assertEqual(attempt["transferred_bytes"], 4)
        self.assertEqual(attempt["file_bytes_at_cleanup"], 4)
        self.assertTrue(attempt["temporary_object_removed"])
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)

    def test_disk_reserve_and_remaining_deadline_stop_before_original(self):
        result, get = self.qualify(free=[10_000_000_000, 2_000_000_000 + self.byte_count - 1])
        self.assertEqual(get.call_count, 1)
        self.assertEqual(result["attempts"][0]["error_code"], "payload_disk_reserve")
        result, get = self.qualify(clock=[100, 1001])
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

    def test_new_restart_identity_rejects_unreviewed_scope_before_opening(self):
        source = inv.acquisition.Source(
            "PXD021561", "object", inv.PXD021561_BASE + "fixed.raw", self.byte_count
        )
        limits = {"max_object_bytes": 530_636_432, "timeout_seconds": 420, "retries": 1}
        cases = (
            (inv.acquisition.Source("PXD000000", source.name, source.url, self.byte_count), limits),
            (
                inv.acquisition.Source(
                    "PXD021561", source.name, "https://example.invalid/file", self.byte_count
                ),
                limits,
            ),
            (source, {**limits, "max_object_bytes": 4_000_000_001}),
            (source, {**limits, "timeout_seconds": 421}),
            (source, {**limits, "retries": 2}),
        )
        for selected, settings in cases:
            batch = inv.acquisition.Batch(
                "pxd021561-object-recovery",
                "fixed-pride-object",
                inv.PXD021561_CONTRACT,
                inv.PXD021561_CONTRACT_SHA256,
                inv.PXD021561_CONTRACT_SHA256,
                (selected,),
                settings,
            )
            with (
                self.subTest(accession=selected.accession, limits=settings),
                patch.object(inv.acquisition.urllib.request, "build_opener") as opened,
                self.assertRaisesRegex(ValueError, "fixed bounded object"),
            ):
                inv.acquisition.download(
                    selected, self.work / "never-created", batch, exact_size_restart=True
                )
            opened.assert_not_called()
            self.assertFalse((self.work / "never-created").exists())

    def test_default_off_and_conflicting_modes_cannot_enter_new_qualification(self):
        destination = self.base / "default.json"

        def enumeration(root, work, sources, receipt, **kwargs):
            self.assertEqual(kwargs, {"qualify_payloads": False})
            receipt["status"] = "fixed_native_subset_enumerated"

        with (
            patch.object(inv, "require_source"),
            patch.object(inv, "enumerate_sources", side_effect=enumeration),
            patch.object(inv, "qualify_pxd021561_object") as payload,
        ):
            result = inv.main(
                [
                    "--source-revision",
                    REVISION,
                    "--work-dir",
                    str(self.base / "default-work"),
                    "--receipt",
                    str(destination),
                ]
            )
        self.assertEqual(result, 0)
        payload.assert_not_called()
        receipt = json.loads(destination.read_bytes())
        self.assertNotIn("pxd021561_recovery", receipt)
        self.assertNotIn(inv.PXD021561_RECOVERY_CONTRACT, receipt["source_bindings"])
        options = (
            ["--qualify-pxd016503"],
            ["--qualify-pxd021561"],
            ["--recover-pxd016503-object", "0"],
        )
        for number, option in enumerate(options):
            with (
                patch.object(inv, "require_source") as guard,
                patch.object(inv, "enumerate_sources") as native,
            ):
                result = inv.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work-dir",
                        str(self.base / f"conflict-{number}"),
                        "--receipt",
                        str(self.base / f"conflict-{number}.json"),
                        "--recover-pxd021561-object",
                        "0",
                        *option,
                    ]
                )
            self.assertEqual(result, 1)
            guard.assert_not_called()
            native.assert_not_called()
        with patch.object(inv, "enumerate_sources") as native:
            for index in ("-1", "34"):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    inv.main(
                        [
                            "--source-revision",
                            REVISION,
                            "--work-dir",
                            str(self.base / "invalid"),
                            "--receipt",
                            str(self.base / "invalid.json"),
                            "--recover-pxd021561-object",
                            index,
                        ]
                    )
            native.assert_not_called()

    def test_main_requires_selected_success_and_both_current_source_checks(self):
        cases = (
            ("qualified", False, 0),
            ("failed", False, 1),
            (None, False, 1),
            ("qualified", True, 1),
        )
        for index, (status, stale, expected) in enumerate(cases):

            def enumeration(root, work, sources, receipt, *, result=status, **kwargs):
                self.assertEqual(kwargs, {"pxd021561_recovery_index": 33})
                receipt["status"] = "fixed_native_subset_enumerated"
                if result is not None:
                    receipt["pxd021561_recovery"] = {"status": result}

            destination = self.base / f"selected-{index}.json"
            with (
                patch.object(inv, "require_source") as guard,
                patch.object(inv, "enumerate_sources", side_effect=enumeration),
            ):
                if stale:
                    guard.side_effect = [
                        None,
                        inv.InventoryValidationError("current main differs"),
                    ]
                result = inv.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work-dir",
                        str(self.base / f"selected-{index}"),
                        "--receipt",
                        str(destination),
                        "--recover-pxd021561-object",
                        "33",
                    ]
                )
            self.assertEqual(result, expected)
            self.assertEqual(guard.call_count, 2)
            receipt = json.loads(destination.read_bytes())
            self.assertTrue(receipt["source_before_validated"])
            self.assertEqual(receipt["source_after_validated"], not stale)
            self.assertEqual(
                set(receipt["source_bindings"]), {*inv.CODE, inv.PXD021561_RECOVERY_CONTRACT}
            )
            self.assertEqual(
                receipt["pxd021561_recovery_contract_sha256"], inv.PXD021561_RECOVERY_SHA256
            )
            self.assertFalse(receipt["publication"])
            if stale:
                self.assertEqual(receipt["error_code"], "current_main_mismatch")
                self.assertEqual(receipt["pxd021561_recovery"]["status"], "qualified")

    def test_native_wrapper_cleans_owned_originals_after_selected_failure(self):
        work = self.base / "native-work"
        rows = [
            {"source_id": accession, "status": "complete_primary_response_enumerated"}
            for accession in inv.PRIDE_IDS
        ]

        def fail_selected(owned, metadata, report, index):
            self.assertEqual((metadata["source_id"], index), ("PXD021561", 3))
            (owned / "temporary-object").write_bytes(b"partial")
            raise RuntimeError("synthetic qualification interruption")

        report = {}
        with (
            patch.object(
                inv.subprocess,
                "check_output",
                return_value="rustc 1.95.0 (012345678 2026-04-01)",
            ),
            patch.object(inv.subprocess, "Popen") as process,
            patch.object(inv, "receive_checkpoints", return_value=rows),
            patch.object(inv, "qualify_pxd021561_object", side_effect=fail_selected),
        ):
            process.return_value.__enter__.return_value.wait.return_value = 0
            with self.assertRaisesRegex(RuntimeError, "synthetic qualification interruption"):
                inv.enumerate_sources(ROOT, work, [], report, pxd021561_recovery_index=3)
        self.assertFalse(work.exists())
        self.assertTrue(report["raw_metadata_cleanup_complete"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_existing_boolean_selects_all_34_slots_without_another_input(self):
        workflow = (ROOT / inv.WORKFLOW).read_text()
        dispatch = workflow.split("  workflow_dispatch:", 1)[1].split("\npermissions:", 1)[0]
        inputs = [
            line
            for line in dispatch.splitlines()
            if line.startswith("      ") and not line.startswith("       ") and line.endswith(":")
        ]
        self.assertEqual(len(inputs), 25)
        option = dispatch.split("      qualify_pxd021561_bytes:\n", 1)[1].split(
            "      qualify_pxd021060_object:\n", 1
        )[0]
        self.assertIn("type: boolean", option)
        self.assertIn("default: false", option)
        job = workflow.split("\n  bronze-source-metadata:\n", 1)[1].split(
            "\n  pride-search-evidence:\n", 1
        )[0]
        slots = "[" + ",".join(str(index) for index in range(34)) + "]"
        self.assertIn("inputs.qualify_pxd021561_bytes &&\n            '" + slots + "'", job)
        self.assertIn("max-parallel: 2", job)
        self.assertIn("fail-fast: false", job)
        self.assertIn("timeout-minutes: 55", job)
        self.assertIn('--recover-pxd021561-object "$RECOVERY_OBJECT"', job)
        self.assertNotIn("qualification+=(--qualify-pxd021561)", job)
        self.assertIn("format('-pxd021561-{0}', matrix.object)", job)
        self.assertIn('test "$bronze_current_main_revision" = "$GITHUB_SHA"', job)
        self.assertIn("if: always()", job)
        self.assertNotIn("--url", job)
        self.assertNotIn("--upload", job)


if __name__ == "__main__":
    unittest.main()
