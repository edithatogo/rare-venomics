"""Offline fixtures for fixed-source metadata qualification and private failure paths."""

import copy
import hashlib
import io
import json
import os
import subprocess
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
# Invented, noncredential marker detects accidental disclosure in fixture outputs.
SYNTHETIC_OPAQUE_MARKER = "PRIVATE-FIXTURE-NAME-AND-PATH"
RUNTIME = "rustc 1.95.0 (012345678 2026-04-01)"


def line(value):
    return (json.dumps(value, sort_keys=True) + "\n").encode()


class NativeProcess:
    pid = 9876

    def __init__(self, code, timed_out):
        self.code, self.timed_out, self.calls = code, timed_out, 0

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def wait(self, timeout):
        self.calls += 1
        if self.timed_out and self.calls == 1:
            raise subprocess.TimeoutExpired(["cargo"], timeout, stderr=SYNTHETIC_OPAQUE_MARKER)
        return self.code


class BronzeSourceInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.work = self.base / "private-work"
        self.sources = inv.load_input(ROOT)
        self.datasets, self.files, self.requests = [], [], []

    def fixture(self, accession, failed=False):
        self.work.mkdir(exist_ok=True)
        (self.work / "cache").mkdir(exist_ok=True)
        urls = [inv.endpoint(accession), inv.endpoint(accession, True)]
        dataset = {
            "accession": accession,
            "repository": "PRIDE",
            "status": "failed" if failed else "catalogued",
            "analysis_admitted": False,
            "source_file_count": 1,
            "source_request_ids": sorted(inv.acquisition.digest(url.encode()) for url in urls),
            "error": SYNTHETIC_OPAQUE_MARKER if failed else None,
        }
        self.datasets.append(dataset)
        if failed:
            self.requests.append(
                {"url": urls[0], "error": SYNTHETIC_OPAQUE_MARKER, "http_status": None}
            )
            return
        source = {
            "projectAccessions": [accession],
            "fileName": SYNTHETIC_OPAQUE_MARKER + ".raw",
            "publicFileLocations": [{"value": "ftp://example.invalid/" + SYNTHETIC_OPAQUE_MARKER}],
            "fileSizeBytes": None,
            "checksum": "f" * 40,
            "fileCategory": {"value": "RAW"},
            "contacts": [SYNTHETIC_OPAQUE_MARKER],
        }
        project = {
            "accession": accession,
            "license": "CC0",
            "publicationDate": "2026-01-01",
            "submissionDate": None,
            "contacts": [SYNTHETIC_OPAQUE_MARKER],
        }
        for url, value in zip(urls, (project, [source]), strict=True):
            key = inv.acquisition.digest(url.encode())
            raw = inv.encoded(value)
            (self.work / "cache" / (key + ".body")).write_bytes(raw)
            self.requests.append(
                {
                    "url": url,
                    "final_url": url,
                    "request_id": key,
                    "http_status": 200,
                    "error": None,
                    "cache_object": key + ".body",
                    "cache_reused": False,
                    "bytes": len(raw),
                    "sha256": inv.acquisition.digest(raw),
                }
            )
        self.files.append(
            {
                "dataset_accession": accession,
                "file_name": source["fileName"],
                "source_urls": [source["publicFileLocations"][0]["value"]],
                "source_size_bytes": None,
                "source_checksum": "f" * 40,
                "source_checksum_algorithm": None,
                "source_file_category": "RAW",
                "download_verified": False,
            }
        )

    def write(self):
        out = self.work / "native-output"
        out.mkdir(exist_ok=True)
        for name, rows in (
            ("datasets", self.datasets),
            ("files", self.files),
            ("requests", self.requests),
        ):
            (out / f"{name}.jsonl").write_bytes(b"".join(map(line, rows)))

    def receive(self):
        self.write()
        return {row["source_id"]: row for row in inv.receive_checkpoints(self.work, self.sources)}

    def change_response(self, accession, files, mutate):
        url = inv.endpoint(accession, files)
        request = next(row for row in self.requests if row["url"] == url)
        path = self.work / "cache" / request["cache_object"]
        value = json.loads(path.read_bytes())
        result = mutate(value)
        raw = inv.encoded(value if result is None else result)
        path.write_bytes(raw)
        request.update(bytes=len(raw), sha256=inv.acquisition.digest(raw))

    def test_real_input_fixed_scope_and_changed_contract(self):
        self.assertEqual([row["source_id"] for row in self.sources], list(inv.SOURCE_IDS))
        self.assertEqual((len(self.sources), len(inv.PRIDE_IDS)), (18, 7))
        self.assertIn("MTBLS11304", self.sources[12]["accessions"])
        with self.assertRaises(ValueError):
            inv.endpoint("PXD040300")
        root = self.base / "source"
        input_path = root / inv.INPUT_PATH
        input_path.parent.mkdir(parents=True)
        catalogue = root / inv.CATALOGUE_PATH
        catalogue.parent.mkdir(parents=True)
        catalogue.write_bytes((ROOT / inv.CATALOGUE_PATH).read_bytes())
        for key, value in (
            ("source_ids", []),
            ("native_pride_ids", ["PXD040300"]),
            ("publication", True),
            ("schema_version", True),
            ("limits", {}),
        ):
            with self.subTest(key=key):
                changed = copy.deepcopy(inv.INPUT)
                changed[key] = value
                input_path.write_bytes(inv.encoded(changed))
                with self.assertRaisesRegex(ValueError, "fixed metadata input"):
                    inv.load_input(root)
        input_path.write_bytes(inv.encoded(inv.INPUT))
        catalogue.write_bytes(b"{}")
        with self.assertRaises(ValueError):
            inv.load_input(root)

    def test_complete_seven_is_not_backup_rights_or_primary_total_acceptance(self):
        for accession in inv.PRIDE_IDS:
            self.fixture(accession)
        rows = self.receive()
        self.assertEqual(len(rows), 18)
        for accession in inv.PRIDE_IDS:
            row = rows[accession]
            self.assertEqual(row["status"], "complete_primary_response_enumerated")
            self.assertEqual(row["source_file_count"], 1)
            self.assertFalse(row["full_source_backup_complete"])
            self.assertFalse(row["rights_review_complete"])
            self.assertFalse(row["scientific_admission"])
            self.assertIsNone(row["files"][0]["source_size_bytes"])
            self.assertIsNone(row["files"][0]["source_checksum_algorithm"])
            self.assertEqual(row["files"][0]["source_checksum"], "f" * 40)
            self.assertEqual(row["source_license_label"], "CC0")
            self.assertEqual(len(row["metadata_responses"]), 2)
            self.assertNotIn("failure_stage", row)
            self.assertNotIn("error_code", row)
        other = [row for key, row in rows.items() if key not in inv.PRIDE_IDS]
        self.assertTrue(all(row["status"] == "not_enumerated_by_this_adapter" for row in other))
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(rows).decode())
        self.assertNotIn("example.invalid", inv.encoded(rows).decode())

    def test_failure_and_truncation_preserve_complete_successful_checkpoints(self):
        self.fixture(inv.PRIDE_IDS[0])
        self.fixture(inv.PRIDE_IDS[1], failed=True)
        self.write()
        with (self.work / "native-output/datasets.jsonl").open("ab") as stream:
            stream.write(b'{"accession":')
        rows = {row["source_id"]: row for row in inv.receive_checkpoints(self.work, self.sources)}
        self.assertEqual(rows[inv.PRIDE_IDS[0]]["status"], "complete_primary_response_enumerated")
        self.assertFalse(rows[inv.PRIDE_IDS[0]]["checkpoint_files_complete"]["datasets"])
        self.assertEqual(rows[inv.PRIDE_IDS[1]]["status"], "provider_attempt_failed")
        self.assertEqual(rows[inv.PRIDE_IDS[1]]["failure_stage"], "provider_attempt")
        self.assertEqual(rows[inv.PRIDE_IDS[1]]["error_code"], "native_provider_attempt_failed")
        self.assertEqual(rows[inv.PRIDE_IDS[2]]["status"], "not_observed_in_checkpoint")
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(rows).decode())

    def bad_case(self, change):
        self.datasets.clear()
        self.files.clear()
        self.requests.clear()
        self.fixture(inv.PRIDE_IDS[0])
        accession = inv.PRIDE_IDS[1]
        self.fixture(accession)
        if change == "project":
            self.change_response(accession, False, lambda v: v.update(accession="PXD000000"))
        elif change == "paginated":
            self.change_response(accession, True, lambda v: {"content": v})
        elif change == "membership":
            self.change_response(accession, True, lambda v: v[0].update(projectAccessions=[]))
        elif change == "duplicate-file":
            self.change_response(accession, True, lambda v: v.append(v[0]))
            self.files.append(dict(self.files[-1]))
            self.datasets[-1]["source_file_count"] = 2
        elif change == "size":
            self.change_response(accession, True, lambda v: v[0].update(fileSizeBytes=True))
        elif change == "checksum":
            self.change_response(
                accession, True, lambda v: v[0].update(checksum=SYNTHETIC_OPAQUE_MARKER)
            )
        elif change == "locations":
            self.change_response(accession, True, lambda v: v[0].update(publicFileLocations=None))
        elif change == "native":
            self.files[-1]["source_size_bytes"] = 123
        elif change == "count":
            self.datasets[-1]["source_file_count"] = 2
        elif change == "duplicate-source":
            self.datasets.append(dict(self.datasets[-1]))
        elif change == "redirect":
            self.requests[-1]["final_url"] = "https://example.invalid/" + SYNTHETIC_OPAQUE_MARKER
        elif change == "duplicate-response":
            self.requests.append(dict(self.requests[-1]))
        elif change == "cache-reused":
            self.requests[-1]["cache_reused"] = True
        elif change == "hash":
            self.requests[-1]["sha256"] = "0" * 64
        elif change == "bytes":
            self.requests[-1]["bytes"] += 1
        elif change == "request-binding":
            self.datasets[-1]["source_request_ids"] = []
        else:
            raise AssertionError(change)
        rows = self.receive()
        self.assertEqual(rows[inv.PRIDE_IDS[0]]["status"], "complete_primary_response_enumerated")
        failed = rows[accession]
        self.assertEqual(failed["status"], "metadata_qualification_failed")
        expected = {
            "project": ("source_structure", "project_accession_mismatch", 2),
            "paginated": ("source_structure", "source_response_shape_mismatch", 2),
            "membership": ("file_projection", "file_membership_shape_mismatch", 2),
            "duplicate-file": ("file_projection", "source_object_duplicate", 2),
            "size": ("file_projection", "file_size_invalid", 2),
            "checksum": ("file_projection", "file_checksum_invalid", 2),
            "locations": ("file_projection", "file_metadata_shape_mismatch", 2),
            "native": ("file_projection", "native_file_projection_mismatch", 2),
            "count": ("native_projection", "native_denominator_or_request_mismatch", 2),
            "duplicate-source": ("source_checkpoint", "source_checkpoint_duplicate", 0),
            "redirect": ("file_response", "response_identity_mismatch", 1),
            "duplicate-response": ("file_response", "response_missing_or_duplicate", 1),
            "cache-reused": ("file_response", "response_identity_mismatch", 1),
            "hash": ("file_response", "response_hash_mismatch", 1),
            "bytes": ("file_response", "response_size_mismatch", 1),
            "request-binding": ("native_projection", "native_denominator_or_request_mismatch", 2),
        }
        stage, code, response_count = expected[change]
        self.assertEqual((failed["failure_stage"], failed["error_code"]), (stage, code))
        responses = failed.get("metadata_responses", [])
        self.assertEqual(len(responses), response_count)
        for response in responses:
            request = next(row for row in self.requests if row["url"] == response["source_url"])
            self.assertEqual(response["sha256"], request["sha256"])
            self.assertEqual(response["size_bytes"], request["bytes"])
            self.assertFalse(response["redirect_observed"])
            self.assertFalse(response["cache_reused"])
        self.assertIsNone(failed["source_file_count"])
        self.assertEqual(failed["files"], [])
        self.assertEqual(len(rows), 18)
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(rows).decode())

    def test_changed_or_ambiguous_source_is_rejected_without_losing_other_sources(self):
        for change in (
            "project",
            "paginated",
            "membership",
            "duplicate-file",
            "size",
            "checksum",
            "locations",
            "native",
            "count",
            "duplicate-source",
            "redirect",
            "duplicate-response",
            "cache-reused",
            "hash",
            "bytes",
            "request-binding",
        ):
            with self.subTest(change=change):
                self.bad_case(change)

    def test_decode_failures_retain_only_verified_response_identity_and_closed_codes(self):
        marker = SYNTHETIC_OPAQUE_MARKER.encode()
        cases = (
            (b'{"' + marker + b'":', "metadata_json_invalid"),
            (b"\xff" + marker, "metadata_encoding_invalid"),
            (b'{"a":1,"a":2}', "metadata_duplicate_key"),
            (b'{"a":NaN}', "metadata_nonfinite_value"),
        )
        accession = inv.PRIDE_IDS[0]
        for files in (False, True):
            for raw, code in cases:
                with self.subTest(files=files, code=code):
                    self.datasets.clear()
                    self.files.clear()
                    self.requests.clear()
                    self.fixture(accession)
                    request = next(
                        row for row in self.requests if row["url"] == inv.endpoint(accession, files)
                    )
                    (self.work / "cache" / request["cache_object"]).write_bytes(raw)
                    request.update(bytes=len(raw), sha256=inv.acquisition.digest(raw))
                    row = self.receive()[accession]
                    self.assertEqual(row["status"], "metadata_qualification_failed")
                    self.assertEqual(
                        row["failure_stage"], "file_response" if files else "project_response"
                    )
                    self.assertEqual(row["error_code"], code)
                    responses = row["metadata_responses"]
                    self.assertEqual(len(responses), 2 if files else 1)
                    self.assertEqual(responses[-1]["sha256"], inv.acquisition.digest(raw))
                    self.assertEqual(responses[-1]["size_bytes"], len(raw))
                    self.assertEqual(row["files"], [])
                    self.assertIsNone(row["source_file_count"])
                    self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(row).decode())

    def test_failed_project_hash_does_not_claim_unverified_response_receiving(self):
        accession = inv.PRIDE_IDS[0]
        self.fixture(accession)
        self.requests[0]["sha256"] = "0" * 64
        row = self.receive()[accession]
        self.assertEqual(row["status"], "metadata_qualification_failed")
        self.assertEqual(row["failure_stage"], "project_response")
        self.assertEqual(row["error_code"], "response_hash_mismatch")
        self.assertEqual(row["metadata_responses"], [])
        self.assertIsNone(row["source_file_count"])

    def test_unowned_error_text_cannot_impersonate_a_projection_validator(self):
        accession = inv.PRIDE_IDS[0]
        self.fixture(accession)
        with patch.object(
            inv, "file_projection", side_effect=ValueError("declared checksum shape differs")
        ):
            row = self.receive()[accession]
        self.assertEqual(row["status"], "metadata_qualification_failed")
        self.assertEqual(row["failure_stage"], "file_projection")
        self.assertEqual(row["error_code"], "unexpected_error")
        self.assertEqual(len(row["metadata_responses"]), 2)
        self.assertEqual(row["files"], [])
        self.assertNotIn("declared checksum shape differs", inv.encoded(row).decode())
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(row).decode())

    def test_unknown_diagnostic_stage_and_code_are_closed(self):
        error = inv.InventoryValidationError(SYNTHETIC_OPAQUE_MARKER)
        self.assertEqual(
            inv.failure_fields(error, SYNTHETIC_OPAQUE_MARKER),
            {"failure_stage": "unknown", "error_code": "unexpected_error"},
        )
        error.error_code = SYNTHETIC_OPAQUE_MARKER
        self.assertEqual(
            inv.failure_fields(error, "file_projection"),
            {"failure_stage": "file_projection", "error_code": "unexpected_error"},
        )

    def checksum_row(self, source_checksum, native_checksum):
        self.datasets.clear()
        self.files.clear()
        self.requests.clear()
        accession = inv.PRIDE_IDS[0]
        self.fixture(accession)
        self.change_response(
            accession, True, lambda value: value[0].update(checksum=source_checksum)
        )
        self.files[-1]["source_checksum"] = native_checksum
        return self.receive()[accession]

    def test_empty_null_and_hex_checksums_preserve_declared_values_and_holds(self):
        for checksum, declared in (("", False), (None, False), ("A" * 40, True), ("f" * 128, True)):
            with self.subTest(checksum=checksum):
                row = self.checksum_row(checksum, checksum)
                self.assertEqual(row["status"], "complete_primary_response_enumerated")
                self.assertEqual(row["source_file_count"], 1)
                item = row["files"][0]
                self.assertEqual(item["source_checksum"], checksum)
                self.assertIs(item["source_checksum_declared"], declared)
                self.assertIsNone(item["source_checksum_algorithm"])
                self.assertFalse(item["download_verified"])
                self.assertFalse(item["filename_and_locations_disclosed"])
                for key in (
                    "full_source_backup_complete",
                    "rights_review_complete",
                    "scientific_admission",
                    "payloads_downloaded",
                ):
                    self.assertFalse(row[key])
                self.assertEqual(len(row["metadata_responses"]), 2)
                self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(row).decode())

    def test_missing_checksum_still_requires_exact_native_literal_agreement(self):
        for source_checksum, native_checksum in (
            ("", None),
            (None, ""),
            ("", "a" * 40),
            ("a" * 40, ""),
        ):
            with self.subTest(source_checksum=source_checksum, native_checksum=native_checksum):
                row = self.checksum_row(source_checksum, native_checksum)
                self.assertEqual(row["status"], "metadata_qualification_failed")
                self.assertEqual(row["failure_stage"], "file_projection")
                self.assertEqual(row["error_code"], "native_file_projection_mismatch")
                self.assertEqual(row["files"], [])
                self.assertIsNone(row["source_file_count"])
                self.assertEqual(len(row["metadata_responses"]), 2)

    def test_missing_checksum_does_not_admit_whitespace_nonhex_or_oversized_values(self):
        for checksum in (" ", "\t", "\n", " f", "f ", "not-hex", "f" * 129, 0, False, [], {}):
            with self.subTest(checksum=checksum):
                row = self.checksum_row(checksum, checksum)
                self.assertEqual(row["status"], "metadata_qualification_failed")
                self.assertEqual(row["failure_stage"], "file_projection")
                self.assertEqual(row["error_code"], "file_checksum_invalid")
                self.assertEqual(row["files"], [])
                self.assertIsNone(row["source_file_count"])

    def test_shared_project_membership_matches_native_without_new_requests(self):
        accession = inv.PRIDE_IDS[0]
        self.fixture(accession)
        self.change_response(
            accession,
            True,
            lambda value: value[0].update(projectAccessions=[accession, "PXD999999"]),
        )
        row = self.receive()[accession]
        self.assertEqual(row["status"], "complete_primary_response_enumerated")
        self.assertEqual(row["source_file_count"], 1)
        self.assertEqual(len(self.requests), 2)
        self.assertNotIn("PXD999999", inv.encoded(row).decode())
        self.assertFalse(row["rights_review_complete"])
        self.assertFalse(row["full_source_backup_complete"])

    def test_missing_duplicate_or_malformed_project_memberships_are_rejected(self):
        accession = inv.PRIDE_IDS[0]
        self.fixture(accession)
        for memberships in (None, [], ["PXD999999"], [accession, accession], [accession, 1]):
            with self.subTest(memberships=memberships):
                self.change_response(
                    accession,
                    True,
                    lambda value, members=memberships: value[0].update(projectAccessions=members),
                )
                self.assertEqual(
                    self.receive()[accession]["status"], "metadata_qualification_failed"
                )

    def test_foreign_checkpoint_and_unrecognized_license_are_not_exported(self):
        accession = inv.PRIDE_IDS[0]
        self.fixture(accession)
        self.change_response(
            accession,
            False,
            lambda v: v.update(
                license={"name": SYNTHETIC_OPAQUE_MARKER}, publicationDate=SYNTHETIC_OPAQUE_MARKER
            ),
        )
        row = self.receive()[accession]
        self.assertIsNone(row["source_license_label"])
        self.assertIsNone(row["source_dates"]["publicationDate"])
        self.requests.append({"url": "https://example.invalid/" + SYNTHETIC_OPAQUE_MARKER})
        with self.assertRaisesRegex(ValueError, "^native checkpoint contains a foreign source$"):
            self.receive()

    def test_checkpoint_json_and_resource_bounds(self):
        path = self.base / "rows.jsonl"
        for raw in (b'{"a":1,"a":2}\n', b'{"a":NaN}\n', b"[]\n", b'{"a":'):
            with self.subTest(raw=raw):
                path.write_bytes(raw)
                self.assertEqual(inv.read_rows(path), ([], False))
        self.assertEqual(inv.read_rows(self.base / "missing"), ([], False))
        path.write_bytes(b"{}\n{}\n")
        with patch.dict(inv.LIMITS, max_checkpoint_bytes=1):
            with self.assertRaises(ValueError):
                inv.read_rows(path)
        with patch.dict(inv.LIMITS, max_rows=1):
            with self.assertRaises(ValueError):
                inv.read_rows(path)
        with patch.dict(inv.LIMITS, max_line_bytes=1):
            self.assertEqual(inv.read_rows(path), ([], False))

    def native_case(
        self,
        exit_code,
        timed_out,
        all_sources,
        *,
        qualify_payloads=False,
        qualify_pxd021561_bytes=False,
        pxd016503_recovery_index=None,
    ):
        process = NativeProcess(exit_code, timed_out)

        def start(command, **kwargs):
            self.assertEqual(command[:5], ["cargo", "+1.95.0", "run", "--locked", "--release"])
            self.assertNotIn("--extra", command)
            self.assertTrue(kwargs["start_new_session"])
            self.assertEqual(kwargs["env"]["CARGO_TARGET_DIR"], str(self.work / "native-target"))
            registry = json.loads((self.work / "registry.json").read_bytes())
            self.assertEqual(registry, {"datasets": [{"accession": a} for a in inv.PRIDE_IDS]})
            for accession in inv.PRIDE_IDS if all_sources else inv.PRIDE_IDS[:1]:
                self.fixture(accession)
            self.write()
            kwargs["stdout"].write(SYNTHETIC_OPAQUE_MARKER.encode())
            kwargs["stderr"].write(SYNTHETIC_OPAQUE_MARKER.encode())
            return process

        receipt = {}
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(inv.subprocess, "check_output", return_value=RUNTIME) as compiler,
            patch.object(inv.subprocess, "Popen", side_effect=start),
            patch.object(inv.os, "killpg") as kill,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            inv.enumerate_sources(
                ROOT,
                self.work,
                self.sources,
                receipt,
                qualify_payloads=qualify_payloads,
                qualify_pxd021561_bytes=qualify_pxd021561_bytes,
                pxd016503_recovery_index=pxd016503_recovery_index,
            )
        compiler.assert_called_once_with(
            ["rustc", "+1.95.0", "--version"], text=True, timeout=30, stderr=subprocess.PIPE
        )
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(receipt).decode())
        self.assertFalse(self.work.exists())
        self.assertTrue(receipt["raw_metadata_cleanup_complete"])
        if timed_out:
            kill.assert_called_once_with(process.pid, inv.signal.SIGKILL)
            self.assertTrue(receipt["native_timed_out"])
            self.assertIsNone(receipt["native_exit_code"])
        else:
            kill.assert_not_called()
            self.assertEqual(receipt["native_exit_code"], exit_code)
        return receipt

    def test_native_success_nonzero_and_timeout_are_received_with_cleanup(self):
        receipt = self.native_case(0, False, True)
        self.assertEqual(receipt["status"], "fixed_native_subset_enumerated")
        for timed_out in (False, True):
            with self.subTest(timed_out=timed_out):
                self.datasets.clear()
                self.files.clear()
                self.requests.clear()
                receipt = self.native_case(2, timed_out, False)
                self.assertEqual(receipt["status"], "partial_metadata_inventory")
                self.assertEqual(receipt["complete_primary_response_count"], 1)

    def test_default_native_inventory_never_requests_payload_qualification(self):
        with (
            patch.object(inv, "qualify_pxd016503") as qualify,
            patch.object(inv, "qualify_pxd021561") as new_qualification,
        ):
            receipt = self.native_case(0, False, True)
        qualify.assert_not_called()
        new_qualification.assert_not_called()
        self.assertNotIn("pxd021561_qualification", receipt)
        self.assertNotIn("payload_qualification", receipt)
        self.assertNotIn("companion_qualification", receipt)
        self.assertNotIn("temporary_originals_cleanup_complete", receipt)

    def test_optional_qualification_reuses_live_native_cache_before_cleanup(self):
        def qualify(work, metadata, receipt):
            self.assertEqual(work, self.work)
            self.assertTrue((work / "cache").is_dir())
            self.assertTrue((work / "native-output" / "requests.jsonl").is_file())
            self.assertEqual(metadata["source_id"], "PXD016503")
            self.assertEqual(metadata["status"], "complete_primary_response_enumerated")
            self.assertIs(
                metadata,
                next(row for row in receipt["records"] if row["source_id"] == "PXD016503"),
            )
            (work / "temporary-object").write_bytes(SYNTHETIC_OPAQUE_MARKER.encode())
            receipt["payload_qualification"] = {"status": "qualified"}

        with patch.object(inv, "qualify_pxd016503", side_effect=qualify) as requested:
            receipt = self.native_case(0, False, False, qualify_payloads=True)
        requested.assert_called_once()
        self.assertEqual(receipt["status"], "partial_metadata_inventory")
        self.assertEqual(receipt["complete_primary_response_count"], 1)
        self.assertEqual(receipt["payload_qualification"]["status"], "qualified")
        self.assertTrue(receipt["temporary_originals_cleanup_complete"])

    def test_new_optional_deposit_reuses_native_cache_and_outer_cleanup(self):
        def qualify(work, metadata, receipt):
            self.assertTrue((work / "cache").is_dir())
            self.assertTrue((work / "native-output" / "requests.jsonl").is_file())
            self.assertEqual(metadata["source_id"], "PXD021561")
            self.assertEqual(metadata["status"], "complete_primary_response_enumerated")
            for name in ("temporary-object", "checksum-metadata"):
                (work / name).write_bytes(SYNTHETIC_OPAQUE_MARKER.encode())
            receipt["pxd021561_qualification"] = {"status": "failed"}

        with (
            patch.object(inv, "qualify_pxd021561", side_effect=qualify) as requested,
            patch.object(inv, "qualify_pxd016503") as old,
        ):
            receipt = self.native_case(0, False, True, qualify_pxd021561_bytes=True)
        requested.assert_called_once()
        old.assert_not_called()
        self.assertEqual(receipt["status"], "fixed_native_subset_enumerated")
        self.assertEqual(receipt["pxd021561_qualification"]["status"], "failed")
        self.assertTrue(receipt["temporary_originals_cleanup_complete"])
        self.assertFalse(self.work.exists())

    def test_outer_cleanup_preserves_failed_companion_receipt_and_removes_its_temporary_file(self):
        contract = inv.load_pxd016503_companion_contract(ROOT)
        payload = SYNTHETIC_OPAQUE_MARKER.encode().ljust(1330, b"x")
        contract["declared_checksum"] = hashlib.md5(payload, usedforsecurity=False).hexdigest()
        original_unlink = Path.unlink

        def download(source, path, _batch, *, observations):
            observations.append({"number": 1, "received_bytes": len(payload)})
            path.write_bytes(payload)
            return source.url

        def fail_file_cleanup(path, *args, **kwargs):
            if path == self.work / "temporary-object" and path.exists():
                raise OSError(SYNTHETIC_OPAQUE_MARKER)
            return original_unlink(path, *args, **kwargs)

        def qualify(work, _metadata, receipt):
            receipt["payload_qualification"] = {"status": "qualified"}
            inv.qualify_pxd016503_companion(work, receipt, selection_verified=True)

        with (
            patch.object(inv, "qualify_pxd016503", side_effect=qualify),
            patch.object(inv, "load_pxd016503_companion_contract", return_value=contract),
            patch.object(inv.acquisition, "download", side_effect=download),
            patch.object(inv.shutil, "disk_usage") as disk,
            patch.object(Path, "unlink", fail_file_cleanup),
        ):
            disk.return_value.free = 10_000_000_000
            receipt = self.native_case(0, False, False, qualify_payloads=True)
        companion = receipt["companion_qualification"]
        self.assertEqual(companion["status"], "failed")
        self.assertEqual(companion["failure_stage"], "companion_cleanup")
        self.assertEqual(companion["transferred_bytes"], len(payload))
        self.assertFalse(companion["temporary_object_removed"])
        self.assertTrue(receipt["temporary_originals_cleanup_complete"])
        self.assertEqual(receipt["payload_qualification"]["status"], "qualified")
        self.assertFalse(self.work.exists())

    def test_runtime_and_launch_failures_clean_private_work(self):
        for runtime in (SYNTHETIC_OPAQUE_MARKER, RUNTIME):
            with self.subTest(runtime=runtime):
                receipt = {}
                with (
                    patch.object(inv.subprocess, "check_output", return_value=runtime),
                    patch.object(
                        inv.subprocess, "Popen", side_effect=OSError(SYNTHETIC_OPAQUE_MARKER)
                    ),
                ):
                    with self.assertRaises((ValueError, OSError)):
                        inv.enumerate_sources(ROOT, self.work, self.sources, receipt)
                self.assertFalse(self.work.exists())
                self.assertTrue(receipt["raw_metadata_cleanup_complete"])

    def test_complete_metadata_fails_if_owned_work_remains_after_cleanup(self):
        original = inv.shutil.rmtree

        def start(*_args, **_kwargs):
            for accession in inv.PRIDE_IDS:
                self.fixture(accession)
            self.write()
            return NativeProcess(0, False)

        for kind in ("directory", "dangling-symlink"):
            with self.subTest(kind=kind):
                self.datasets.clear()
                self.files.clear()
                self.requests.clear()
                destination = self.base / f"{kind}-receipt.json"

                def cleanup(path, *, case=kind):
                    if case == "dangling-symlink":
                        original(path)
                        path.symlink_to(self.base / "absent-cleanup-target")

                command = [
                    "--source-revision",
                    REVISION,
                    "--work-dir",
                    str(self.work),
                    "--receipt",
                    str(destination),
                ]
                with (
                    patch.object(inv, "require_source"),
                    patch.object(inv.subprocess, "check_output", return_value=RUNTIME),
                    patch.object(inv.subprocess, "Popen", side_effect=start),
                    patch.object(inv.shutil, "rmtree", side_effect=cleanup),
                ):
                    self.assertEqual(inv.main(command), 1)
                receipt = json.loads(destination.read_bytes())
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["complete_primary_response_count"], 7)
                self.assertFalse(receipt["raw_metadata_cleanup_complete"])
                self.assertTrue(self.work.exists() or self.work.is_symlink())
                self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, destination.read_text())
                if self.work.is_symlink():
                    self.work.unlink()
                else:
                    original(self.work)

    def context(self):
        return {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "GITHUB_REPOSITORY": inv.REPOSITORY,
            "GITHUB_REPOSITORY_ID": "1467227964",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": REVISION,
            "GITHUB_WORKFLOW_REF": f"{inv.REPOSITORY}/{inv.WORKFLOW}@refs/heads/main",
            "GITHUB_RUN_ID": "1",
            "GITHUB_RUN_ATTEMPT": "1",
        }

    def test_manual_current_source_and_tracked_closure_are_required(self):
        env = self.context()
        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(
                inv.subprocess,
                "check_output",
                side_effect=[REVISION, REVISION + "\trefs/heads/main"],
            ),
            patch.object(inv.subprocess, "run") as run,
        ):
            inv.require_source(ROOT, REVISION)
        self.assertTrue(all(call.kwargs["check"] for call in run.call_args_list))
        self.assertTrue(all(call.kwargs["capture_output"] for call in run.call_args_list))
        self.assertIn("tools/catalogue/Cargo.lock", run.call_args_list[0].args[0])
        for key in env:
            with (
                self.subTest(key=key),
                patch.dict(os.environ, {**env, key: SYNTHETIC_OPAQUE_MARKER}, clear=True),
            ):
                with self.assertRaises(ValueError):
                    inv.require_source(ROOT, REVISION)
        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(inv.subprocess, "check_output", side_effect=[REVISION, "b" * 40]),
        ):
            with self.assertRaisesRegex(ValueError, "current main"):
                inv.require_source(ROOT, REVISION)

    def test_main_failure_is_quiet_and_existing_receipt_is_not_overwritten(self):
        destination = self.base / "receipt.json"
        command = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(destination),
        ]
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(inv, "require_source"),
            patch.object(inv, "enumerate_sources", side_effect=ValueError(SYNTHETIC_OPAQUE_MARKER)),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            self.assertEqual(inv.main(command), 1)
        self.assertNotIn(
            SYNTHETIC_OPAQUE_MARKER, destination.read_text() + stdout.getvalue() + stderr.getvalue()
        )
        observed = json.loads(destination.read_bytes())
        self.assertEqual(observed["failure_stage"], "native_inventory")
        self.assertEqual(observed["error_code"], "unexpected_error")
        original = destination.read_bytes()
        with patch.object(inv, "require_source") as guard:
            self.assertEqual(inv.main(command), 1)
            guard.assert_not_called()
        self.assertEqual(destination.read_bytes(), original)

    def test_input_validation_failure_is_closed_and_precedes_native_execution(self):
        destination = self.base / "input-failure.json"
        command = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(destination),
        ]
        with (
            patch.object(inv, "require_source"),
            patch.object(
                inv,
                "load_input",
                side_effect=inv.InventoryValidationError("fixed metadata input differs"),
            ),
            patch.object(inv, "enumerate_sources") as native,
        ):
            self.assertEqual(inv.main(command), 1)
        native.assert_not_called()
        observed = json.loads(destination.read_bytes())
        self.assertEqual(observed["status"], "failed")
        self.assertEqual(observed["failure"], "fixed_metadata_boundary_failed")
        self.assertEqual(observed["failure_stage"], "input_contract")
        self.assertEqual(observed["error_code"], "input_contract_mismatch")
        self.assertFalse(self.work.exists())

    def test_receipt_work_symlink_race_and_size_bounds(self):
        destination = self.base / "receipt.json"
        destination.write_text("keep")
        with self.assertRaises(ValueError):
            inv.write_receipt(destination, self.work, {})
        self.assertEqual(destination.read_text(), "keep")
        destination.unlink()
        target = self.base / "target"
        target.mkdir()
        link = self.base / "link"
        link.symlink_to(target, target_is_directory=True)
        with self.assertRaises(ValueError):
            inv.write_receipt(link / "receipt.json", self.work, {})
        with self.assertRaises(ValueError):
            inv.write_receipt(self.work / "receipt.json", self.work, {})
        with patch.dict(inv.LIMITS, max_receipt_bytes=1):
            with self.assertRaises(ValueError):
                inv.write_receipt(destination, self.work, {})
        parent = self.base / "parent"
        original = Path.mkdir

        def mkdir(path, *args, **kwargs):
            result = original(path, *args, **kwargs)
            if path == parent:
                path.rmdir()
                path.symlink_to(target, target_is_directory=True)
            return result

        with patch.object(Path, "mkdir", mkdir):
            with self.assertRaises(ValueError):
                inv.write_receipt(parent / "receipt.json", self.work, {})
        self.assertFalse((target / "receipt.json").exists())

    def test_recovery_reuses_native_cache_and_owned_cleanup_before_source_receiving(self):
        def recover(work, metadata, receipt, index):
            self.assertEqual(index, 3)
            self.assertTrue((work / "native-output" / "requests.jsonl").is_file())
            self.assertEqual(metadata["source_id"], "PXD016503")
            (work / "temporary-object").write_bytes(b"invented leftover")
            receipt["pxd016503_recovery"] = {"status": "qualified"}

        with patch.object(inv, "qualify_pxd016503_recovery", side_effect=recover) as recover:
            receipt = self.native_case(0, False, False, pxd016503_recovery_index=3)
        recover.assert_called_once()
        self.assertTrue(receipt["temporary_originals_cleanup_complete"])
        self.assertFalse(self.work.exists())


class Pxd016503QualificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.work = self.base / "private-work"
        self.fixture()

    def fixture(self):
        """Invent tiny originals and original metadata; never contact a provider."""
        self.work.mkdir(exist_ok=True)
        (self.work / "cache").mkdir(exist_ok=True)
        (self.work / "native-output").mkdir(exist_ok=True)
        self.project = {
            "accession": "PXD016503",
            "license": "Creative Commons Public Domain (CC0)",
            "contacts": [SYNTHETIC_OPAQUE_MARKER],
        }
        self.raw_files, self.payloads, selection = [], {}, []
        for index in range(12):
            payload = f"invented original {index:02d}\n".encode()
            name = f"{SYNTHETIC_OPAQUE_MARKER}-{index:02d}.raw"
            url = "ftp://ftp.pride.ebi.ac.uk/pride/data/archive/2020/01/PXD016503/" + name
            checksum = hashlib.sha1(payload, usedforsecurity=False).hexdigest()
            if index == 0:
                checksum = checksum.upper()
            source = {
                "projectAccessions": ["PXD016503"],
                "fileName": name,
                "publicFileLocations": [{"value": url}],
                "fileSizeBytes": len(payload),
                "checksum": checksum,
                "fileCategory": {"value": "RAW" if index < 6 else "SEARCH"},
            }
            opaque = inv.acquisition.digest(inv.encoded(["PXD016503", name, [url]]))
            selection.append(
                {
                    "opaque_object_id": opaque,
                    "source_record_sha256": inv.acquisition.digest(inv.encoded(source)),
                    "source_size_bytes": len(payload),
                    "source_checksum": checksum,
                    "source_checksum_declared": True,
                    "source_checksum_algorithm": None,
                    "source_file_category": source["fileCategory"]["value"],
                    "filename_and_locations_disclosed": False,
                    "download_verified": False,
                }
            )
            self.raw_files.append(source)
            self.payloads[opaque] = payload
        self.contract = {
            "source_id": "PXD016503",
            "selection": selection,
            "selected_count": 12,
            "selected_bytes": sum(map(len, self.payloads.values())),
            "project_response": {
                "size_bytes": len(inv.encoded(self.project)),
                "sha256": inv.acquisition.digest(inv.encoded(self.project)),
            },
            "rights": {
                "source_license_value_sha256": inv.acquisition.digest(
                    inv.encoded(self.project["license"])
                ),
            },
            "prior_evidence": {
                "projection_sha256": inv.acquisition.digest(
                    json.dumps(selection, sort_keys=True, separators=(",", ":")).encode()
                ),
            },
            "limits": {
                "max_selected_bytes": 4_000_000_000,
                "max_object_bytes": 279_922_303,
                "reserve_bytes": 2_000_000_000,
                "qualification_timeout_seconds": 900,
                "object_timeout_seconds": 480,
                "retries": 1,
            },
        }
        self.metadata = {
            "source_id": "PXD016503",
            "status": "complete_primary_response_enumerated",
            "files": copy.deepcopy(selection),
            "payloads_downloaded": False,
        }
        self.write_responses()

    def write_responses(self):
        requests = []
        for url, value in (
            (inv.endpoint("PXD016503"), self.project),
            (inv.endpoint("PXD016503", True), self.raw_files),
        ):
            raw = inv.encoded(value)
            key = inv.acquisition.digest(url.encode())
            (self.work / "cache" / (key + ".body")).write_bytes(raw)
            requests.append(
                {
                    "url": url,
                    "final_url": url,
                    "request_id": key,
                    "http_status": 200,
                    "error": None,
                    "cache_object": key + ".body",
                    "cache_reused": False,
                    "bytes": len(raw),
                    "sha256": inv.acquisition.digest(raw),
                }
            )
        (self.work / "native-output" / "requests.jsonl").write_bytes(b"".join(map(line, requests)))

    def download(self, source, path, batch, *, observations=None):
        self.assertEqual(source.accession, "PXD016503")
        self.assertEqual(path, self.work / "temporary-object")
        self.assertFalse(path.exists())
        self.assertEqual(batch.batch_id, "pxd016503-byte-qualification")
        self.assertEqual(batch.adapter, "fixed-pride-object")
        self.assertEqual(batch.sources, (source,))
        self.assertEqual(batch.batch_sha256, inv.PXD016503_CONTRACT_SHA256)
        self.assertEqual(batch.ledger_sha256, self.contract["prior_evidence"]["projection_sha256"])
        self.assertIsNone(source.expected_sha256)
        self.assertEqual(
            batch.limits,
            {"max_object_bytes": 279_922_303, "timeout_seconds": 480, "retries": 1},
        )
        payload = self.payloads[source.name]
        self.assertIsInstance(observations, list)
        observations.append({"number": 1, "received_bytes": len(payload)})
        path.write_bytes(payload)
        return source.url

    def qualify(self, *, downloader=None, free=10_000_000_000, clock=None):
        report = {}
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(inv, "load_pxd016503_contract", return_value=self.contract),
            patch.object(inv, "qualify_pxd016503_companion"),
            patch.object(
                inv.acquisition, "download", side_effect=downloader or self.download
            ) as get,
            patch.object(inv.shutil, "disk_usage") as disk,
            patch.object(inv.time, "monotonic", return_value=100, side_effect=clock),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            disk.return_value.free = free
            inv.qualify_pxd016503(self.work, self.metadata, report)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())
        self.assertFalse((self.work / "temporary-object").exists())
        return report["payload_qualification"], get

    def test_real_contract_binds_complete_selection_and_separate_checksum_evidence(self):
        contract = inv.load_pxd016503_contract(ROOT)
        self.assertEqual(contract["source_id"], "PXD016503")
        self.assertEqual((contract["selected_count"], len(contract["selection"])), (12, 12))
        self.assertEqual(contract["selected_bytes"], 1_900_055_265)
        self.assertEqual(
            sum(row["source_size_bytes"] for row in contract["selection"]), 1_900_055_265
        )
        self.assertEqual(len({row["opaque_object_id"] for row in contract["selection"]}), 12)
        compact = json.dumps(contract["selection"], sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(
            inv.acquisition.digest(compact),
            "1ab1aa6e98294abf956c6c1454adc77bdc5bdd9d34b9349409428a0c0689f5e4",
        )
        self.assertNotEqual(
            inv.acquisition.digest(inv.encoded(contract["selection"])),
            inv.acquisition.digest(compact),
        )
        self.assertIn(inv.PXD016503_CONTRACT, inv.CODE)
        self.assertEqual(contract["prior_evidence"]["artifact_id"], 17850522824)
        self.assertIsNone(contract["checksum_comparison"]["provider_checksum_algorithm"])
        self.assertFalse(contract["checksum_comparison"]["provider_checksum_algorithm_explicit"])
        self.assertEqual(contract["limits"]["max_object_bytes"], 279_922_303)
        for row in contract["selection"]:
            self.assertIsNone(row["source_checksum_algorithm"])
            self.assertFalse(row["download_verified"])
            self.assertFalse(row["filename_and_locations_disclosed"])
            self.assertNotIn("fileName", row)
            self.assertNotIn("publicFileLocations", row)
        for key in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "full_source_backup_complete",
            "scientific_admission",
        ):
            self.assertFalse(contract[key])

    def test_contract_byte_change_is_rejected_before_dependent_records(self):
        root = self.base / "source"
        path = root / inv.PXD016503_CONTRACT
        path.parent.mkdir(parents=True)
        path.write_bytes((ROOT / inv.PXD016503_CONTRACT).read_bytes() + b" ")
        with patch.object(inv, "load_input") as inputs:
            with self.assertRaisesRegex(ValueError, "reviewed receipt changed"):
                inv.load_pxd016503_contract(root)
        inputs.assert_not_called()

    def test_contract_selection_rights_and_venom_classification_fail_closed(self):
        original = json.loads((ROOT / inv.PXD016503_CONTRACT).read_bytes())
        terms = {
            "matched_accession": "PXD016503",
            "label": original["rights"]["label"],
            "sha256": original["project_response"]["sha256"],
            "url": inv.endpoint("PXD016503"),
            "status": 200,
        }
        changes = (
            ("count", "fixed payload contract differs"),
            ("duplicate", "fixed payload contract differs"),
            ("bytes", "fixed payload contract differs"),
            ("source", "fixed payload contract differs"),
            ("rights-label", "fixed payload rights binding differs"),
            ("rights-response", "fixed payload rights binding differs"),
            ("rights-status", "fixed payload rights binding differs"),
            ("human", "fixed payload source classification differs"),
            ("cohort", "fixed payload source classification differs"),
        )
        for change, message in changes:
            with self.subTest(change=change):
                contract, declaration = copy.deepcopy(original), copy.deepcopy(terms)
                source = {
                    "source_id": "PXD016503",
                    "human_clinical_source": False,
                    "cohort_class": "venom_only",
                }
                if change == "count":
                    contract["selected_count"] = 11
                elif change == "duplicate":
                    contract["selection"][1] = copy.deepcopy(contract["selection"][0])
                elif change == "bytes":
                    contract["selected_bytes"] += 1
                elif change == "source":
                    contract["source_id"] = "PXD021060"
                elif change == "rights-label":
                    declaration["label"] = "unknown"
                elif change == "rights-response":
                    declaration["sha256"] = "0" * 64
                elif change == "rights-status":
                    declaration["status"] = 404
                elif change == "human":
                    source["human_clinical_source"] = True
                else:
                    source["cohort_class"] = "clinical"
                rights = {"records": [{"source_id": "PXD016503", "project_terms": declaration}]}
                with (
                    patch.object(inv.acquisition, "record", side_effect=[contract, rights]),
                    patch.object(inv, "load_input", return_value=[source]),
                ):
                    with self.assertRaisesRegex(ValueError, message):
                        inv.load_pxd016503_contract(ROOT)

    def test_exact_selection_resolves_only_opaque_local_names_and_bound_https_routes(self):
        selected = inv.select_pxd016503(self.work, self.metadata, self.contract)
        self.assertEqual(len(selected), 12)
        self.assertEqual(
            sum(source.expected_bytes or 0 for source, _ in selected),
            self.contract["selected_bytes"],
        )
        for index, (source, pin) in enumerate(selected):
            self.assertEqual(source.name, self.contract["selection"][index]["opaque_object_id"])
            self.assertEqual(source.expected_bytes, len(self.payloads[source.name]))
            self.assertIsNone(source.expected_sha256)
            self.assertEqual(
                source.url,
                self.raw_files[index]["publicFileLocations"][0]["value"].replace(
                    "ftp://", "https://", 1
                ),
            )
            self.assertEqual(pin, self.contract["selection"][index])

    def test_routes_require_one_exact_provider_object(self):
        row = copy.deepcopy(self.raw_files[0])
        original = row["publicFileLocations"][0]["value"]
        row["publicFileLocations"].append({"value": original.replace("ftp://", "https://", 1)})
        self.assertEqual(inv.pxd016503_url(row), original.replace("ftp://", "https://", 1))
        invalid = (
            [],
            [{"value": original.replace("ftp.pride.ebi.ac.uk", "example.invalid")}],
            [{"value": original.replace("ftp://", "http://", 1)}],
            [{"value": original.replace("PXD016503", "PXD021060")}],
            [{"value": original + "?download=1"}],
            [{"value": original + "#fragment"}],
            [{"value": original.replace("ftp.pride.ebi.ac.uk", "ftp.pride.ebi.ac.uk:443")}],
            [{"value": original.replace("/2020/01/", "/2020/../")}],
            [{"value": original + ".different"}],
            [{"value": original}, {"value": original.replace("/2020/01/", "/2020/02/")}],
        )
        for locations in invalid:
            with self.subTest(locations=locations):
                row["publicFileLocations"] = locations
                with self.assertRaisesRegex(ValueError, "fixed payload route differs"):
                    inv.pxd016503_url(row)
        for name in ("", ".", "..", "parent/file.raw", "parent\\file.raw"):
            with self.subTest(name=name):
                row = copy.deepcopy(self.raw_files[0])
                row["fileName"] = name
                with self.assertRaisesRegex(ValueError, "fixed payload route differs"):
                    inv.pxd016503_url(row)

    def test_selection_rejects_changed_metadata_project_and_original_rows(self):
        for change in (
            "status",
            "accession",
            "pin",
            "project",
            "license",
            "raw-row",
            "missing-file",
            "byte-total",
            "object-bound",
        ):
            with self.subTest(change=change):
                self.fixture()
                if change == "status":
                    self.metadata["status"] = "metadata_qualification_failed"
                elif change == "accession":
                    self.metadata["source_id"] = "PXD021060"
                elif change == "pin":
                    self.metadata["files"][0]["source_size_bytes"] += 1
                elif change == "project":
                    self.project["accession"] = "PXD021060"
                elif change == "license":
                    self.contract["rights"]["source_license_value_sha256"] = "0" * 64
                elif change == "raw-row":
                    self.raw_files[0]["fileSizeBytes"] += 1
                elif change == "missing-file":
                    self.raw_files.pop()
                elif change == "byte-total":
                    self.contract["selected_bytes"] += 1
                else:
                    self.contract["limits"]["max_object_bytes"] = 1
                self.write_responses()
                with patch.object(inv.acquisition, "download") as get:
                    with self.assertRaises(ValueError):
                        inv.select_pxd016503(self.work, self.metadata, self.contract)
                get.assert_not_called()

    def test_truncated_native_request_checkpoint_prevents_selection(self):
        path = self.work / "native-output" / "requests.jsonl"
        with path.open("ab") as stream:
            stream.write(b'{"unfinished":')
        with self.assertRaisesRegex(ValueError, "fixed payload request checkpoint incomplete"):
            inv.select_pxd016503(self.work, self.metadata, self.contract)

    def test_twelve_byte_observations_keep_unknown_algorithm_and_all_admission_holds(self):
        original_projection = copy.deepcopy(self.metadata["files"])
        qualification, get = self.qualify()
        self.assertEqual(get.call_count, 12)
        self.assertEqual(qualification["status"], "qualified")
        self.assertEqual(qualification["qualified_count"], 12)
        self.assertEqual(qualification["qualified_bytes"], self.contract["selected_bytes"])
        self.assertEqual(self.metadata["files"], original_projection)
        self.assertTrue(self.metadata["payloads_downloaded"])
        for index, row in enumerate(qualification["attempts"]):
            payload = self.payloads[row["opaque_object_id"]]
            self.assertEqual(row["observed_sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(
                row["computed_sha1"], hashlib.sha1(payload, usedforsecurity=False).hexdigest()
            )
            self.assertEqual(row["file_bytes_at_cleanup"], len(payload))
            self.assertEqual(row["transferred_bytes"], len(payload))
            self.assertEqual(
                row["transfer_attempts"], [{"number": 1, "received_bytes": len(payload)}]
            )
            self.assertEqual(row["source_checksum"], original_projection[index]["source_checksum"])
            self.assertTrue(row["provider_literal_matches_computed_sha1"])
            self.assertIsNone(row["source_checksum_algorithm"])
            self.assertTrue(row["download_attempted"])
            self.assertTrue(row["temporary_object_removed"])
            self.assertNotIn("expected_sha256", row)
            self.assertNotIn("independent_hash_match", row)
        for key in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "full_source_backup_complete",
            "scientific_admission",
            "provider_checksum_algorithm_explicit",
        ):
            self.assertFalse(qualification[key])

    def test_one_failed_transfer_or_comparison_preserves_other_eleven_receipts(self):
        first = self.contract["selection"][0]["opaque_object_id"]
        for failure, expected_code in (
            ("transport", "unexpected_error"),
            ("size", "payload_size_mismatch"),
            ("checksum", "payload_checksum_comparison_mismatch"),
        ):
            with self.subTest(failure=failure):
                self.fixture()

                def download(source, path, batch, *, observations=None, failure_kind=failure):
                    if source.name != first:
                        return self.download(source, path, batch, observations=observations)
                    payload = self.payloads[source.name]
                    if failure_kind == "transport":
                        observations.append({"number": 1, "received_bytes": 3})
                        path.write_bytes(payload[:3])
                        raise OSError(SYNTHETIC_OPAQUE_MARKER)
                    raw = payload[:-1] if failure_kind == "size" else b"X" + payload[1:]
                    observations.append({"number": 1, "received_bytes": len(raw)})
                    path.write_bytes(raw)
                    return source.url

                qualification, get = self.qualify(downloader=download)
                self.assertEqual(get.call_count, 12)
                self.assertEqual(qualification["status"], "incomplete")
                self.assertEqual(qualification["qualified_count"], 11)
                self.assertEqual(
                    qualification["qualified_bytes"],
                    self.contract["selected_bytes"] - len(self.payloads[first]),
                )
                failed, *succeeded = qualification["attempts"]
                self.assertEqual(failed["error_code"], expected_code)
                self.assertEqual(failed["failure_stage"], "payload_measurement")
                self.assertEqual(failed["status"], "failed")
                self.assertTrue(all(row["status"] == "qualified" for row in succeeded))
                self.assertTrue(
                    all(row["temporary_object_removed"] for row in qualification["attempts"])
                )
                self.assertTrue(self.metadata["payloads_downloaded"])
                if failure == "checksum":
                    self.assertFalse(failed["provider_literal_matches_computed_sha1"])
                    self.assertIn("observed_sha256", failed)
                else:
                    self.assertNotIn("observed_sha256", failed)

    def test_disk_and_elapsed_time_holds_do_not_start_any_transfer(self):
        for failure in ("disk", "deadline"):
            with self.subTest(failure=failure):
                self.fixture()
                qualification, get = self.qualify(
                    free=0 if failure == "disk" else 10_000_000_000,
                    clock=[100] + [1001] * 12 if failure == "deadline" else None,
                )
                get.assert_not_called()
                self.assertEqual(qualification["status"], "incomplete")
                self.assertEqual(qualification["qualified_count"], 0)
                self.assertEqual(qualification["qualified_bytes"], 0)
                self.assertEqual(len(qualification["attempts"]), 12)
                expected = "payload_disk_reserve" if failure == "disk" else "payload_time_budget"
                self.assertTrue(
                    all(row["error_code"] == expected for row in qualification["attempts"])
                )
                self.assertTrue(
                    all(not row["download_attempted"] for row in qualification["attempts"])
                )
                self.assertFalse(self.metadata["payloads_downloaded"])

    def test_hashing_deadline_removes_received_object_and_records_remaining_holds(self):
        qualification, get = self.qualify(clock=[100, 100] + [1001] * 12)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(qualification["status"], "incomplete")
        self.assertEqual(qualification["qualified_count"], 0)
        self.assertTrue(self.metadata["payloads_downloaded"])
        first, *remaining = qualification["attempts"]
        self.assertTrue(first["download_attempted"])
        self.assertEqual(first["error_code"], "payload_time_budget")
        self.assertTrue(first["temporary_object_removed"])
        self.assertNotIn("observed_sha256", first)
        self.assertTrue(all(not row["download_attempted"] for row in remaining))

    def test_contract_and_selection_failures_preserve_closed_receipts_without_transfer(self):
        for target, message, stage, code in (
            (
                "load_pxd016503_contract",
                "fixed payload contract differs",
                "payload_contract",
                "payload_contract_mismatch",
            ),
            (
                "select_pxd016503",
                "fixed payload selection differs",
                "payload_selection",
                "payload_selection_mismatch",
            ),
        ):
            with self.subTest(stage=stage):
                report = {}
                with (
                    patch.object(inv, "load_pxd016503_contract", return_value=self.contract),
                    patch.object(inv, target, side_effect=inv.InventoryValidationError(message)),
                    patch.object(inv.acquisition, "download") as get,
                ):
                    inv.qualify_pxd016503(self.work, self.metadata, report)
                get.assert_not_called()
                qualification = report["payload_qualification"]
                self.assertEqual(qualification["status"], "failed")
                self.assertEqual(qualification["attempts"], [])
                self.assertEqual(qualification["failure_stage"], stage)
                self.assertEqual(qualification["error_code"], code)
                self.assertFalse(self.metadata["payloads_downloaded"])
                companion = report["companion_qualification"]
                self.assertEqual(companion["status"], "held")
                self.assertFalse(companion["source_selection_verified"])
                self.assertFalse(companion["download_attempted"])

    def test_real_transport_preserves_retry_bytes_after_deleted_or_empty_output(self):
        for mode in ("partial-retry", "oversize"):
            with self.subTest(mode=mode):
                self.fixture()
                first_pin = self.contract["selection"][0]
                first_url = self.raw_files[0]["publicFileLocations"][0]["value"].replace(
                    "ftp://", "https://", 1
                )
                transferred = (
                    b"part"
                    if mode == "partial-retry"
                    else self.payloads[first_pin["opaque_object_id"]] + b"x"
                )
                response = io.BytesIO(b"" if mode == "partial-retry" else transferred)
                response.geturl = lambda url=first_url: url
                response.getcode = lambda: 200
                if mode == "partial-retry":
                    response.read = Mock(
                        side_effect=[transferred, OSError(SYNTHETIC_OPAQUE_MARKER)]
                    )
                seen = {}

                def request(url, *, timeout, first=first_url, body=response, counts=seen):
                    self.assertIsInstance(url, str)
                    self.assertGreater(timeout, 0)
                    counts[url] = counts.get(url, 0) + 1
                    if url == first and counts[url] == 1:
                        return body
                    raise OSError(SYNTHETIC_OPAQUE_MARKER)

                report = {}
                stdout, stderr = io.StringIO(), io.StringIO()
                with (
                    patch.object(inv, "load_pxd016503_contract", return_value=self.contract),
                    patch.object(inv, "qualify_pxd016503_companion"),
                    patch.object(inv.acquisition.urllib.request, "build_opener") as build,
                    patch.object(inv.shutil, "disk_usage") as disk,
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    build.return_value.open.side_effect = request
                    disk.return_value.free = 10_000_000_000
                    inv.qualify_pxd016503(self.work, self.metadata, report)
                self.assertEqual(build.call_count, 12)
                self.assertTrue(
                    all(
                        isinstance(call.args[0], inv.acquisition.NoRedirect)
                        for call in build.call_args_list
                    )
                )
                expected_calls = 24 if mode == "partial-retry" else 23
                self.assertEqual(build.return_value.open.call_count, expected_calls)
                qualification = report["payload_qualification"]
                self.assertEqual(qualification["status"], "incomplete")
                self.assertEqual(qualification["qualified_count"], 0)
                self.assertEqual(qualification["qualified_bytes"], 0)
                first, *remaining = qualification["attempts"]
                expected_transfers = [{"number": 1, "received_bytes": len(transferred)}]
                if mode == "partial-retry":
                    expected_transfers.append({"number": 2, "received_bytes": 0})
                    self.assertNotIn("file_bytes_at_cleanup", first)
                else:
                    self.assertEqual(first["file_bytes_at_cleanup"], 0)
                self.assertEqual(first["transfer_attempts"], expected_transfers)
                self.assertEqual(first["transferred_bytes"], len(transferred))
                self.assertTrue(first["temporary_object_removed"])
                self.assertTrue(all(row["transferred_bytes"] == 0 for row in remaining))
                self.assertTrue(self.metadata["payloads_downloaded"])
                self.assertTrue(response.closed)
                self.assertFalse((self.work / "temporary-object").exists())
                self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
                self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires hosted Linux signal timers")
    def test_wall_deadline_interrupts_blocking_io_and_restores_the_previous_handler(self):
        self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))

        def previous_handler(_number, _frame):
            self.fail("the previous handler must not receive the qualification deadline")

        previous = inv.signal.signal(inv.signal.SIGALRM, previous_handler)
        try:
            with inv.payload_deadline(5):
                self.assertIs(inv.signal.getsignal(inv.signal.SIGALRM), inv.payload_timeout)
            self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
            self.assertIs(inv.signal.getsignal(inv.signal.SIGALRM), previous_handler)
            with self.assertRaisesRegex(RuntimeError, SYNTHETIC_OPAQUE_MARKER):
                with inv.payload_deadline(5):
                    raise RuntimeError(SYNTHETIC_OPAQUE_MARKER)
            self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
            self.assertIs(inv.signal.getsignal(inv.signal.SIGALRM), previous_handler)
            with self.assertRaisesRegex(ValueError, "fixed payload time budget exhausted"):
                with inv.payload_deadline(0.02):
                    inv.time.sleep(1)
            self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
            self.assertIs(inv.signal.getsignal(inv.signal.SIGALRM), previous_handler)
        finally:
            inv.signal.setitimer(inv.signal.ITIMER_REAL, 0)
            inv.signal.signal(inv.signal.SIGALRM, previous)

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires hosted Linux signal timers")
    def test_deadline_rejects_an_active_timer_or_missing_handler_without_changing_them(self):
        cases = (
            (0, (0.0, 0.0), inv.signal.SIG_DFL, "fixed payload time budget exhausted"),
            (1, (0.5, 0.0), inv.signal.SIG_DFL, "fixed payload timer unavailable"),
            (1, (0.0, 0.5), inv.signal.SIG_DFL, "fixed payload timer unavailable"),
            (1, (0.0, 0.0), None, "fixed payload timer unavailable"),
        )
        for seconds, timer, handler, message in cases:
            with (
                self.subTest(seconds=seconds, timer=timer, handler=handler),
                patch.object(inv.signal, "getitimer", return_value=timer),
                patch.object(inv.signal, "getsignal", return_value=handler),
                patch.object(inv.signal, "setitimer") as set_timer,
                patch.object(inv.signal, "signal") as set_handler,
            ):
                with self.assertRaisesRegex(ValueError, message):
                    with inv.payload_deadline(seconds):
                        self.fail("unavailable deadline must not enter the payload body")
                set_timer.assert_not_called()
                set_handler.assert_not_called()

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires hosted Linux signal timers")
    def test_actual_wall_timeout_keeps_partial_transfer_evidence_and_cleans_the_original(self):
        self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
        previous = inv.signal.getsignal(inv.signal.SIGALRM)
        self.contract["limits"]["qualification_timeout_seconds"] = 1.5

        def blocked_download(source, path, batch, *, observations=None):
            self.assertGreater(batch.limits["timeout_seconds"], 0)
            observations.append({"number": 1, "received_bytes": 4})
            path.write_bytes(b"part")
            inv.time.sleep(5)
            return source.url

        report = {}
        stdout, stderr = io.StringIO(), io.StringIO()
        try:
            with (
                patch.object(inv, "load_pxd016503_contract", return_value=self.contract),
                patch.object(inv, "qualify_pxd016503_companion"),
                patch.object(inv.acquisition, "download", side_effect=blocked_download) as get,
                patch.object(inv.shutil, "disk_usage") as disk,
                redirect_stdout(stdout),
                redirect_stderr(stderr),
            ):
                disk.return_value.free = 10_000_000_000
                inv.qualify_pxd016503(self.work, self.metadata, report)
            get.assert_called_once()
            self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
            self.assertEqual(inv.signal.getsignal(inv.signal.SIGALRM), previous)
            qualification = report["payload_qualification"]
            self.assertEqual(qualification["status"], "incomplete")
            self.assertEqual(qualification["qualified_count"], 0)
            self.assertEqual(len(qualification["attempts"]), 12)
            first, *remaining = qualification["attempts"]
            self.assertEqual(first["error_code"], "payload_time_budget")
            self.assertEqual(first["transferred_bytes"], 4)
            self.assertEqual(first["file_bytes_at_cleanup"], 4)
            self.assertTrue(first["temporary_object_removed"])
            self.assertTrue(all(not row["download_attempted"] for row in remaining))
            self.assertTrue(self.metadata["payloads_downloaded"])
            self.assertFalse((self.work / "temporary-object").exists())
            self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
            self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())
        finally:
            inv.signal.setitimer(inv.signal.ITIMER_REAL, 0)
            inv.signal.signal(inv.signal.SIGALRM, previous)

    def companion_fixture(self):
        contract = inv.load_pxd016503_companion_contract(ROOT)
        payload = SYNTHETIC_OPAQUE_MARKER.encode().ljust(1330, b"x")
        contract["declared_checksum"] = hashlib.md5(payload, usedforsecurity=False).hexdigest()
        return contract, payload

    @staticmethod
    def companion_response(payload, url=None):
        response = io.BytesIO(payload)
        response.geturl = lambda: url or inv.PXD016503_COMPANION_URL
        response.getcode = lambda: 200
        return response

    def observe_companion(self, responses, *, contract=None, verified=True, free=10_000_000_000):
        if contract is None:
            contract, _ = self.companion_fixture()
        report = {}
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(inv, "load_pxd016503_companion_contract", return_value=contract),
            patch.object(inv.acquisition.urllib.request, "build_opener") as build,
            patch.object(inv.shutil, "disk_usage") as disk,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            disk.return_value.free = free
            build.return_value.open.side_effect = responses
            inv.qualify_pxd016503_companion(self.work, report, selection_verified=verified)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        text = inv.encoded(report).decode()
        for private in (SYNTHETIC_OPAQUE_MARKER, inv.PXD016503_COMPANION_URL, "README.txt"):
            self.assertNotIn(private, text)
        return report["companion_qualification"], build

    def test_companion_contract_binds_provider_notice_without_data_file_credit(self):
        contract = inv.load_pxd016503_companion_contract(ROOT)
        self.assertIn(inv.PXD016503_COMPANION_CONTRACT, inv.CODE)
        self.assertEqual(contract["source_url"], inv.PXD016503_COMPANION_URL)
        self.assertEqual(contract["declared_bytes"], 1330)
        self.assertEqual(contract["declared_checksum_algorithm"], "MD5")
        self.assertEqual(contract["declared_checksum"], "d33a73f7ca8250b3c79be407f4da89e8")
        self.assertEqual(contract["data_contract_sha256"], inv.PXD016503_CONTRACT_SHA256)
        self.assertEqual(contract["source_file_credit"], 0)
        self.assertEqual(contract["provider_metadata"]["indexed_data_files"], 12)
        self.assertEqual(contract["provider_metadata"]["checksum_listed_deposit_objects"], 13)
        self.assertEqual(contract["prior_notice_review"]["size_bytes"], 1329)
        self.assertFalse(contract["prior_notice_review"]["matches_declared_bytes"])
        self.assertEqual(contract["limits"]["timeout_seconds"], 60)
        original = inv.load_pxd016503_contract(ROOT)
        self.assertEqual(
            (original["selected_count"], original["selected_bytes"]), (12, 1_900_055_265)
        )

    def test_companion_contract_tampering_and_changed_declarations_prevent_transfer(self):
        root = self.base / "changed-companion-contract"
        path = root / inv.PXD016503_COMPANION_CONTRACT
        path.parent.mkdir(parents=True)
        path.write_bytes((ROOT / inv.PXD016503_COMPANION_CONTRACT).read_bytes() + b" ")
        report = {}
        with patch.object(inv, "ROOT", root), patch.object(inv.acquisition, "download") as get:
            inv.qualify_pxd016503_companion(self.work, report, selection_verified=True)
        get.assert_not_called()
        self.assertEqual(report["companion_qualification"]["failure_stage"], "companion_contract")
        original = inv.load_pxd016503_companion_contract(ROOT)
        changes = (
            ("schema_version", True),
            ("source_id", "PXD021060"),
            ("source_url", "https://example.invalid/" + SYNTHETIC_OPAQUE_MARKER),
            ("declared_bytes", 1331),
            ("declared_checksum_algorithm", None),
            ("declared_checksum", "0" * 32),
            ("data_contract_sha256", "0" * 64),
            ("opaque_object_id", SYNTHETIC_OPAQUE_MARKER),
            ("limits", {"timeout_seconds": 61, "retries": 1, "reserve_bytes": 2_000_000_000}),
            ("limits", {"timeout_seconds": 60, "retries": True, "reserve_bytes": 2_000_000_000}),
            ("source_file_credit", 1),
            ("publication", True),
        )
        for key, value in changes:
            with self.subTest(key=key, value=value):
                contract = copy.deepcopy(original)
                contract[key] = value
                report = {}
                with (
                    patch.object(inv.acquisition, "record", return_value=contract),
                    patch.object(inv.acquisition, "download") as get,
                ):
                    inv.qualify_pxd016503_companion(self.work, report, selection_verified=True)
                get.assert_not_called()
                companion = report["companion_qualification"]
                self.assertEqual(companion["status"], "failed")
                self.assertEqual(companion["failure_stage"], "companion_contract")
                self.assertFalse(companion["download_attempted"])
                self.assertTrue(companion["temporary_object_removed"])
                self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())

    def test_unverified_selection_and_existing_original_prevent_companion_request(self):
        report = {}
        with (
            patch.object(inv, "load_pxd016503_companion_contract") as contract,
            patch.object(inv.acquisition, "download") as get,
        ):
            inv.qualify_pxd016503_companion(self.work, report, selection_verified=False)
        contract.assert_not_called()
        get.assert_not_called()
        companion = report["companion_qualification"]
        self.assertEqual(companion["status"], "held")
        self.assertEqual(companion["reason"], "source_selection_not_validated")
        self.assertFalse(companion["download_attempted"])
        path = self.work / "temporary-object"
        original = b"invented original retained after earlier cleanup failure"
        path.write_bytes(original)
        companion, build = self.observe_companion([])
        build.assert_not_called()
        self.assertEqual(companion["status"], "failed")
        self.assertEqual(companion["error_code"], "companion_temporary_path_occupied")
        self.assertFalse(companion["download_attempted"])
        self.assertFalse(companion["temporary_object_removed"])
        self.assertNotIn("file_bytes_at_cleanup", companion)
        self.assertEqual(path.read_bytes(), original)

    def test_companion_success_uses_explicit_md5_and_actual_transport_without_disclosure(self):
        contract, payload = self.companion_fixture()
        response = self.companion_response(payload)
        with patch.object(inv.hashlib, "md5", wraps=hashlib.md5) as md5:
            companion, build = self.observe_companion([response], contract=contract)
        md5.assert_called_once_with(payload, usedforsecurity=False)
        build.assert_called_once()
        self.assertIsInstance(build.call_args.args[0], inv.acquisition.NoRedirect)
        build.return_value.open.assert_called_once_with(inv.PXD016503_COMPANION_URL, timeout=60)
        self.assertTrue(response.closed)
        self.assertEqual(companion["status"], "qualified")
        self.assertEqual(companion["observed_bytes"], len(payload))
        self.assertEqual(companion["observed_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(companion["computed_md5"], contract["declared_checksum"])
        self.assertEqual(companion["source_checksum_algorithm"], "MD5")
        self.assertTrue(companion["declared_md5_matches"])
        self.assertEqual(companion["transfer_attempts"], [{"number": 1, "received_bytes": 1330}])
        self.assertEqual(companion["transferred_bytes"], 1330)
        self.assertEqual(companion["file_bytes_at_cleanup"], 1330)
        self.assertTrue(companion["temporary_object_removed"])
        self.assertFalse((self.work / "temporary-object").exists())
        self.assertEqual(companion["source_file_credit"], 0)
        self.assertNotIn("qualified_count", companion)
        for key in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "full_source_backup_complete",
            "scientific_admission",
        ):
            self.assertFalse(companion[key])

    def test_companion_changed_or_truncated_originals_fail_with_cleanup(self):
        contract, payload = self.companion_fixture()
        cases = (
            (payload[:-1], "companion_size_mismatch"),
            (b"z" + payload[1:], "companion_checksum_mismatch"),
            (payload + b"x", "unexpected_error"),
        )
        for body, code in cases:
            with self.subTest(size=len(body), code=code):
                response = self.companion_response(body)
                companion, _ = self.observe_companion([response], contract=contract)
                self.assertEqual(companion["status"], "failed")
                self.assertEqual(companion["error_code"], code)
                self.assertEqual(companion["failure_stage"], "companion_measurement")
                self.assertEqual(companion["transferred_bytes"], len(body))
                self.assertTrue(companion["temporary_object_removed"])
                self.assertFalse((self.work / "temporary-object").exists())
                self.assertTrue(response.closed)
                if code == "companion_checksum_mismatch":
                    self.assertFalse(companion["declared_md5_matches"])
                    self.assertEqual(companion["observed_sha256"], hashlib.sha256(body).hexdigest())

    def test_companion_transport_refuses_redirects_before_reading_body(self):
        _, payload = self.companion_fixture()
        response = self.companion_response(
            payload, "https://example.invalid/" + SYNTHETIC_OPAQUE_MARKER
        )
        response.read = Mock(side_effect=AssertionError("redirected body must not be read"))
        companion, build = self.observe_companion([response])
        handler = build.call_args.args[0]
        self.assertIsInstance(handler, inv.acquisition.NoRedirect)
        self.assertIsNone(handler.redirect_request(None, None, 302, "", {}, response.geturl()))
        build.return_value.open.assert_called_once_with(inv.PXD016503_COMPANION_URL, timeout=60)
        response.read.assert_not_called()
        self.assertEqual(companion["status"], "failed")
        self.assertEqual(companion["transferred_bytes"], 0)
        self.assertTrue(companion["temporary_object_removed"])
        self.assertTrue(response.closed)

    def test_companion_retry_accounts_for_deleted_partial_bytes(self):
        response = self.companion_response(b"")
        response.read = Mock(side_effect=[b"part", OSError(SYNTHETIC_OPAQUE_MARKER)])
        companion, build = self.observe_companion([response, OSError(SYNTHETIC_OPAQUE_MARKER)])
        self.assertEqual(build.return_value.open.call_count, 2)
        self.assertEqual(companion["status"], "failed")
        self.assertEqual(
            companion["transfer_attempts"],
            [{"number": 1, "received_bytes": 4}, {"number": 2, "received_bytes": 0}],
        )
        self.assertEqual(companion["transferred_bytes"], 4)
        self.assertNotIn("file_bytes_at_cleanup", companion)
        self.assertTrue(companion["temporary_object_removed"])
        self.assertFalse((self.work / "temporary-object").exists())
        self.assertTrue(response.closed)

    def test_companion_disk_hold_does_not_request_object(self):
        companion, build = self.observe_companion([], free=0)
        build.assert_not_called()
        self.assertEqual(companion["status"], "failed")
        self.assertEqual(companion["error_code"], "payload_disk_reserve")
        self.assertFalse(companion["download_attempted"])
        self.assertEqual(companion["transferred_bytes"], 0)
        self.assertTrue(companion["temporary_object_removed"])

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires hosted Linux signal timers")
    def test_companion_alarm_interrupts_blocking_reads_and_restores_handler(self):
        self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
        previous = inv.signal.getsignal(inv.signal.SIGALRM)
        response = self.companion_response(b"")
        reads = 0

        def blocked_read(_size):
            nonlocal reads
            reads += 1
            if reads == 1:
                return b"part"
            inv.time.sleep(1)
            return b""

        response.read = blocked_read
        deadline = inv.payload_deadline
        with patch.object(
            inv, "payload_deadline", side_effect=lambda _seconds: deadline(0.02)
        ) as alarm:
            companion, _ = self.observe_companion([response])
        alarm.assert_called_once_with(60)
        self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(inv.signal.getsignal(inv.signal.SIGALRM), previous)
        self.assertEqual(companion["status"], "failed")
        self.assertEqual(companion["error_code"], "payload_time_budget")
        self.assertEqual(companion["transferred_bytes"], 4)
        self.assertEqual(companion["file_bytes_at_cleanup"], 4)
        self.assertTrue(companion["temporary_object_removed"])
        self.assertTrue(response.closed)

    def test_companion_outcome_preserves_twelve_original_results(self):
        for outcome in ("success", "companion-checksum", "data-transfer"):
            with self.subTest(outcome=outcome):
                self.fixture()
                contract, payload = self.companion_fixture()
                report, data_before = {}, {}
                projection = copy.deepcopy(self.metadata["files"])

                def download(
                    source,
                    path,
                    batch,
                    *,
                    observations,
                    mode=outcome,
                    companion_body=payload,
                    previous=data_before,
                    receipt=report,
                ):
                    if batch.batch_id == "pxd016503-byte-qualification":
                        if mode == "data-transfer":
                            observations.append({"number": 1, "received_bytes": 0})
                            raise OSError(SYNTHETIC_OPAQUE_MARKER)
                        return self.download(source, path, batch, observations=observations)
                    self.assertEqual(batch.batch_id, "pxd016503-companion-byte-qualification")
                    self.assertEqual(len(receipt["payload_qualification"]["attempts"]), 12)
                    previous.update(copy.deepcopy(receipt["payload_qualification"]))
                    self.assertFalse(path.exists())
                    body = companion_body
                    if mode == "companion-checksum":
                        body = b"z" + body[1:]
                    observations.append({"number": 1, "received_bytes": len(body)})
                    path.write_bytes(body)
                    return source.url

                with (
                    patch.object(inv, "load_pxd016503_contract", return_value=self.contract),
                    patch.object(inv, "load_pxd016503_companion_contract", return_value=contract),
                    patch.object(inv.acquisition, "download", side_effect=download) as get,
                    patch.object(inv.shutil, "disk_usage") as disk,
                    patch.object(inv.time, "monotonic", return_value=100),
                ):
                    disk.return_value.free = 10_000_000_000
                    inv.qualify_pxd016503(self.work, self.metadata, report)
                self.assertEqual(get.call_count, 13)
                self.assertEqual(report["payload_qualification"], data_before)
                self.assertEqual(self.metadata["files"], projection)
                expected_count = 0 if outcome == "data-transfer" else 12
                self.assertEqual(report["payload_qualification"]["qualified_count"], expected_count)
                self.assertEqual(
                    report["payload_qualification"]["qualified_bytes"],
                    0 if outcome == "data-transfer" else self.contract["selected_bytes"],
                )
                companion = report["companion_qualification"]
                expected = "failed" if outcome == "companion-checksum" else "qualified"
                self.assertEqual(companion["status"], expected)
                self.assertEqual(companion["source_file_credit"], 0)
                self.assertEqual(companion["transferred_bytes"], 1330)
                self.assertTrue(self.metadata["payloads_downloaded"])
                self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())

    def test_main_default_and_optional_result_are_separate_from_metadata_success(self):
        cases = (
            (False, None, None, "fixed_native_subset_enumerated", 0),
            (True, "qualified", "qualified", "fixed_native_subset_enumerated", 0),
            (True, "qualified", "failed", "fixed_native_subset_enumerated", 1),
            (True, "qualified", "held", "fixed_native_subset_enumerated", 1),
            (True, "qualified", None, "fixed_native_subset_enumerated", 1),
            (True, "incomplete", "qualified", "fixed_native_subset_enumerated", 1),
            (True, "failed", "qualified", "fixed_native_subset_enumerated", 1),
            (True, None, "qualified", "fixed_native_subset_enumerated", 1),
            (True, "qualified", "qualified", "partial_metadata_inventory", 1),
        )
        for index, case in enumerate(cases):
            requested, payload_status, companion_status, metadata_status, expected = case
            with self.subTest(
                requested=requested,
                payload=payload_status,
                companion=companion_status,
                metadata=metadata_status,
            ):
                destination = self.base / f"main-{index}.json"
                command = [
                    "--source-revision",
                    REVISION,
                    "--work-dir",
                    str(self.base / f"main-work-{index}"),
                    "--receipt",
                    str(destination),
                ]
                if requested:
                    command.append("--qualify-pxd016503")

                def enumerate_sources(
                    root,
                    work,
                    sources,
                    receipt,
                    *,
                    qualify_payloads=False,
                    expected_request=requested,
                    result=payload_status,
                    companion_result=companion_status,
                    metadata_result=metadata_status,
                ):
                    self.assertEqual(root, ROOT)
                    self.assertEqual(qualify_payloads, expected_request)
                    self.assertEqual([row["source_id"] for row in sources], list(inv.SOURCE_IDS))
                    receipt["status"] = metadata_result
                    if result is not None:
                        receipt["payload_qualification"] = {"status": result}
                    if companion_result is not None:
                        receipt["companion_qualification"] = {"status": companion_result}

                with (
                    patch.object(inv, "require_source") as guard,
                    patch.object(inv, "enumerate_sources", side_effect=enumerate_sources) as native,
                ):
                    self.assertEqual(inv.main(command), expected)
                native.assert_called_once()
                self.assertEqual(guard.call_count, 2)
                receipt = json.loads(destination.read_bytes())
                self.assertEqual(receipt["status"], metadata_status)
                self.assertIn(inv.PXD016503_CONTRACT, receipt["source_bindings"])
                self.assertIn(inv.PXD016503_COMPANION_CONTRACT, receipt["source_bindings"])
                self.assertFalse(receipt["publication"])
                self.assertFalse(receipt["scientific_admission"])
                self.assertFalse(receipt["full_source_backup_complete"])


class Pxd021561QualificationTests(unittest.TestCase):
    """Tiny synthetic bytes exercise receiving; real contract tests remain unmocked."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.work = self.base / "private-work"
        (self.work / "cache").mkdir(parents=True)
        (self.work / "native-output").mkdir()
        self.fixture()

    def fixture(self):
        self.contract = json.loads((ROOT / inv.PXD021561_CONTRACT).read_bytes())
        self.project = copy.deepcopy(self.contract["project_selection"])
        self.raw_files, self.payloads, self.names, objects = [], {}, {}, []
        categories = ("RAW", "SEARCH", "OTHER", "EXPERIMENTAL DESIGN", None, None)
        roles = (
            "raw_original",
            "search_original",
            "indexed_metadata",
            "community_metadata",
            "provider_manifest",
            "provider_manifest",
        )
        for index, (category, role) in enumerate(zip(categories, roles, strict=True)):
            name = f"{SYNTHETIC_OPAQUE_MARKER}-{index}.dat"
            payload = b"tiny synthetic original " + bytes([index])
            key = inv.acquisition.digest(inv.encoded(["PXD021561", name]))
            self.payloads[key], self.names[key] = payload, name
            pin = {
                "opaque_object_id": key,
                "name_sha256": inv.acquisition.digest(name.encode()),
                "source_size_bytes": len(payload),
                "declared_md5": hashlib.md5(payload, usedforsecurity=False).hexdigest(),
                "role": role,
                "source_file_category": category,
                "source_identity_sha256": None,
            }
            if category is not None:
                raw = {
                    "projectAccessions": ["PXD021561"],
                    "fileName": name,
                    "fileSizeBytes": len(payload),
                    "fileCategory": {"value": category},
                    "checksum": None if role == "community_metadata" else "a" * 40,
                    "publicFileLocations": [{"value": inv.PXD021561_BASE + name}],
                    "downloadCount": 1,
                }
                pin["source_identity_sha256"] = inv.acquisition.digest(
                    inv.encoded(inv.pxd021561_identity(raw))
                )
                self.raw_files.append(raw)
            objects.append(pin)
        self.contract.update(
            objects=objects,
            indexed_count=4,
            selected_count=6,
            selected_bytes=sum(len(value) for value in self.payloads.values()),
            role_counts={role: roles.count(role) for role in roles},
            groups=[
                {
                    "group_id": f"group-0{index + 1}",
                    "opaque_object_ids": [row["opaque_object_id"] for row in members],
                    "selected_count": len(members),
                    "selected_bytes": sum(row["source_size_bytes"] for row in members),
                }
                for index, members in enumerate((objects[:3], objects[3:]))
            ],
        )
        self.checksums = (
            "File-Name File-MD5Checksum File-Size\n"
            + "".join(
                f"{self.names[row['opaque_object_id']]} "
                f"{row['declared_md5']} {row['source_size_bytes']}\n"
                for row in objects
            )
        ).encode()
        self.metadata = {
            "source_id": "PXD021561",
            "status": "complete_primary_response_enumerated",
            "source_file_count": 4,
        }
        self.write_responses()

    def write_responses(self):
        # The qualifier receives this hash projection from the separately tested native receiver.
        self.metadata["files"] = [
            {"source_record_sha256": inv.acquisition.digest(inv.encoded(row))}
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
        (self.work / "native-output" / "requests.jsonl").write_bytes(b"".join(map(line, requests)))

    def download(self, source, path, batch, *, observations):
        self.assertEqual(source.accession, "PXD021561")
        self.assertEqual(batch.adapter, "fixed-pride-object")
        self.assertEqual(batch.sources, (source,))
        self.assertEqual(batch.limits["retries"], 1)
        self.assertEqual(batch.batch_sha256, inv.PXD021561_CONTRACT_SHA256)
        self.assertEqual(batch.ledger_sha256, inv.PXD021561_CONTRACT_SHA256)
        self.assertIsNone(source.expected_sha256)
        self.assertFalse(path.exists())
        if source.name == "checksum-metadata":
            self.assertEqual(source.url, inv.PXD021561_CHECKSUM_URL)
            self.assertEqual(path, self.work / "checksum-metadata")
            self.assertEqual(batch.limits["max_object_bytes"], 16_384)
            self.assertEqual(batch.limits["timeout_seconds"], 60)
            payload = self.checksums
        else:
            self.assertEqual(path, self.work / "temporary-object")
            self.assertEqual(source.url, inv.PXD021561_BASE + self.names[source.name])
            self.assertEqual(source.expected_bytes, len(self.payloads[source.name]))
            self.assertEqual(batch.limits["max_object_bytes"], 530_636_432)
            self.assertGreater(batch.limits["timeout_seconds"], 0)
            self.assertLessEqual(batch.limits["timeout_seconds"], 420)
            payload = self.payloads[source.name]
        observations.append({"number": 1, "received_bytes": len(payload)})
        path.write_bytes(payload)
        return source.url

    def qualify(self, *, downloader=None, free=10_000_000_000, clock=None, clean=True):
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
            disk.return_value.free = free
            inv.qualify_pxd021561(self.work, self.metadata, report)
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())
        if clean:
            self.assertFalse((self.work / "temporary-object").exists())
            self.assertFalse((self.work / "checksum-metadata").exists())
        return report["pxd021561_qualification"], get

    def test_real_contract_and_deterministic_groups_use_actual_tracked_bytes(self):
        contract = inv.load_pxd021561_contract(ROOT)
        self.assertEqual(
            inv.acquisition.digest((ROOT / inv.PXD021561_CONTRACT).read_bytes()),
            inv.PXD021561_CONTRACT_SHA256,
        )
        self.assertEqual(contract["source_id"], "PXD021561")
        self.assertEqual((contract["indexed_count"], contract["selected_count"]), (32, 34))
        self.assertEqual(contract["selected_bytes"], 5_325_693_582)
        self.assertEqual(contract["declared_checksum_algorithm"], "MD5")
        self.assertEqual(
            contract["role_counts"],
            {
                "raw_original": 21,
                "search_original": 9,
                "indexed_metadata": 1,
                "community_metadata": 1,
                "provider_manifest": 2,
            },
        )
        totals, groups = [0, 0], [[], []]
        for row in sorted(
            contract["objects"],
            key=lambda item: (-item["source_size_bytes"], item["opaque_object_id"]),
        ):
            group = 0 if totals[0] <= totals[1] else 1
            totals[group] += row["source_size_bytes"]
            groups[group].append(row["opaque_object_id"])
            self.assertRegex(row["declared_md5"], r"^[0-9a-f]{32}$")
        self.assertEqual(totals, [2_597_537_052, 2_728_156_530])
        self.assertEqual([row["opaque_object_ids"] for row in contract["groups"]], groups)
        self.assertEqual([len(group) for group in groups], [23, 11])
        self.assertTrue(all(total < 4_000_000_000 for total in totals))
        self.assertEqual(max(row["source_size_bytes"] for row in contract["objects"]), 530_636_432)
        self.assertEqual(contract["limits"], inv.PXD021561_LIMITS)
        self.assertFalse(contract["metadata_reference"]["wire_bytes_verified"])
        self.assertEqual(contract["project_selection"]["organisms"][0]["accession"], "NEWT:320549")
        self.assertIn(inv.PXD021561_CONTRACT, inv.CODE)
        old = inv.load_pxd016503_contract(ROOT)
        self.assertEqual(old["selected_bytes"], 1_900_055_265)
        self.assertEqual(old["limits"]["max_object_bytes"], 279_922_303)
        self.assertEqual(
            inv.PXD016503_CONTRACT_SHA256,
            "c3e9ef4fb7610d8ad8b8aa011cdf501780379a729dc58bdffe39a0009141861f",
        )

    def test_changed_contract_bytes_fail_before_rights_or_source_receiving(self):
        root = self.base / "changed-source"
        path = root / inv.PXD021561_CONTRACT
        path.parent.mkdir(parents=True)
        path.write_bytes((ROOT / inv.PXD021561_CONTRACT).read_bytes() + b" ")
        with patch.object(inv, "load_input") as inputs:
            with self.assertRaisesRegex(ValueError, "reviewed receipt changed"):
                inv.load_pxd021561_contract(root)
        inputs.assert_not_called()

    def test_checksum_table_requires_label_and_exact_unique_membership(self):
        rows = self.checksums.decode().splitlines()
        cases = (
            "\n".join(rows).replace("File-MD5Checksum", "File-Checksum"),
            "\n".join(rows[:-1]),
            "\n".join([*rows, rows[-1]]),
            "\n".join([*rows[:-1], rows[1]]),
            "\n".join(rows).replace(rows[1].split()[1], "0" * 32),
            "\n".join(rows).replace(rows[1].split()[0], "../outside.dat"),
            "\n".join(rows).replace(rows[1], rows[1].rsplit(" ", 1)[0] + " 999"),
        )
        self.assertEqual(inv.pxd021561_checksum_names(self.checksums, self.contract), self.names)
        for value in cases:
            with self.subTest(value=hashlib.sha256(value.encode()).hexdigest()):
                with self.assertRaisesRegex(ValueError, "fixed deposit checksum inventory differs"):
                    inv.pxd021561_checksum_names(value.encode(), self.contract)

    def test_current_source_drift_prevents_checksum_request_and_all_payloads(self):
        changes = (
            "status",
            "accession",
            "license",
            "organism",
            "file-name",
            "file-size",
            "checksum",
            "category",
            "route",
            "membership",
            "native-hash",
            "checkpoint",
        )
        for change in changes:
            with self.subTest(change=change):
                self.fixture()
                if change == "status":
                    self.metadata["status"] = "metadata_qualification_failed"
                elif change in ("accession", "license"):
                    self.project[change] = "different"
                elif change == "organism":
                    self.project["organisms"][0]["accession"] = "NEWT:9606"
                elif change == "file-name":
                    self.raw_files[0]["fileName"] = "different.dat"
                elif change == "file-size":
                    self.raw_files[0]["fileSizeBytes"] += 1
                elif change == "checksum":
                    self.raw_files[0]["checksum"] = "b" * 40
                elif change == "category":
                    self.raw_files[0]["fileCategory"]["value"] = "OTHER"
                elif change == "route":
                    self.raw_files[0]["publicFileLocations"][0]["value"] = (
                        "https://example.invalid/x"
                    )
                elif change == "membership":
                    self.raw_files[0]["projectAccessions"].append("PXD021060")
                self.write_responses()
                if change == "native-hash":
                    self.metadata["files"][0]["source_record_sha256"] = "0" * 64
                elif change == "checkpoint":
                    with (self.work / "native-output" / "requests.jsonl").open("ab") as stream:
                        stream.write(b"{")
                qualification, get = self.qualify()
                get.assert_not_called()
                self.assertEqual(qualification["status"], "failed")
                self.assertFalse(qualification["source_selection_verified"])
                self.assertTrue(all(row["status"] == "held" for row in qualification["groups"]))

    def test_mutable_counters_keep_identity_but_actual_response_hashes_change(self):
        before = inv.acquisition.digest(inv.encoded(self.raw_files))
        self.raw_files[0]["downloadCount"] += 1
        self.write_responses()
        qualification, get = self.qualify()
        self.assertEqual(qualification["status"], "qualified")
        self.assertEqual(get.call_count, 7)
        actual = qualification["metadata_responses"][1]
        self.assertNotEqual(actual["sha256"], before)
        self.assertEqual(actual["sha256"], inv.acquisition.digest(inv.encoded(self.raw_files)))
        checksum = qualification["checksum_inventory_response"]
        self.assertEqual(checksum["sha256"], inv.acquisition.digest(self.checksums))
        self.assertEqual(checksum["size_bytes"], len(self.checksums))
        self.assertTrue(checksum["wire_bytes_verified"])
        self.assertTrue(qualification["metadata_cleanup_complete"])

    def test_changed_checksum_metadata_stops_before_payloads_with_cleanup(self):
        self.checksums = self.checksums.replace(b"File-MD5Checksum", b"File-SHA1Checksum")
        qualification, get = self.qualify()
        self.assertEqual(get.call_count, 1)
        self.assertEqual(qualification["status"], "failed")
        self.assertEqual(qualification["error_code"], "deposit_inventory_mismatch")
        self.assertFalse(qualification["source_selection_verified"])
        self.assertTrue(qualification["metadata_cleanup_complete"])
        self.assertFalse(self.metadata["payloads_downloaded"])

    def test_success_separates_each_group_data_and_companion_roles(self):
        qualification, get = self.qualify()
        self.assertEqual(get.call_count, 7)
        self.assertEqual(qualification["status"], "qualified")
        self.assertEqual(qualification["qualified_count"], 6)
        self.assertEqual(qualification["qualified_bytes"], self.contract["selected_bytes"])
        self.assertEqual([row["status"] for row in qualification["groups"]], ["qualified"] * 2)
        attempts = [row for group in qualification["groups"] for row in group["attempts"]]
        self.assertEqual(len(attempts), 6)
        for row in attempts:
            payload = self.payloads[row["opaque_object_id"]]
            self.assertEqual(row["observed_sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(
                row["computed_md5"], hashlib.md5(payload, usedforsecurity=False).hexdigest()
            )
            self.assertEqual(row["source_checksum_algorithm"], "MD5")
            self.assertTrue(row["declared_md5_matches"])
            self.assertEqual(row["transferred_bytes"], len(payload))
            self.assertTrue(row["temporary_object_removed"])
        self.assertEqual(qualification["groups"][0]["qualified_role_counts"]["raw_original"], 1)
        self.assertEqual(
            qualification["groups"][1]["qualified_role_counts"]["provider_manifest"], 2
        )
        self.assertTrue(self.metadata["payloads_downloaded"])
        for key in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "full_source_backup_complete",
            "scientific_admission",
        ):
            self.assertFalse(qualification[key])

    def test_failed_data_or_companion_keeps_other_group_success_and_partial_bytes(self):
        for index, mode in ((0, "transfer"), (1, "short"), (4, "checksum")):
            with self.subTest(index=index, mode=mode):
                self.fixture()
                bad = self.contract["objects"][index]["opaque_object_id"]

                def download(source, path, batch, *, observations, bad_key=bad, failure_mode=mode):
                    if source.name != bad_key:
                        return self.download(source, path, batch, observations=observations)
                    payload = self.payloads[bad_key]
                    partial = (
                        payload[:2]
                        if failure_mode in ("transfer", "short")
                        else b"x" * len(payload)
                    )
                    observations.append({"number": 1, "received_bytes": len(partial)})
                    path.write_bytes(partial)
                    if failure_mode == "transfer":
                        raise OSError(SYNTHETIC_OPAQUE_MARKER)
                    return source.url

                qualification, get = self.qualify(downloader=download)
                self.assertEqual(get.call_count, 7)
                self.assertEqual(qualification["status"], "incomplete")
                self.assertEqual(qualification["qualified_count"], 5)
                bad_group = 0 if index < 3 else 1
                self.assertEqual(qualification["groups"][bad_group]["status"], "incomplete")
                self.assertEqual(qualification["groups"][1 - bad_group]["status"], "qualified")
                failed = next(
                    row
                    for row in qualification["groups"][bad_group]["attempts"]
                    if row["opaque_object_id"] == bad
                )
                self.assertEqual(failed["status"], "failed")
                self.assertEqual(failed["failure_stage"], "deposit_measurement")
                self.assertGreater(failed["transferred_bytes"], 0)
                self.assertTrue(failed["temporary_object_removed"])

    def test_disk_hold_and_occupied_paths_never_overwrite_existing_bytes(self):
        qualification, get = self.qualify(free=0)
        get.assert_not_called()
        self.assertEqual(qualification["error_code"], "payload_disk_reserve")
        for filename, expected_calls in (("checksum-metadata", 0), ("temporary-object", 1)):
            with self.subTest(filename=filename):
                self.fixture()
                occupied = self.work / filename
                occupied.write_bytes(b"owned elsewhere")
                qualification, get = self.qualify(clean=False)
                self.assertEqual(get.call_count, expected_calls)
                self.assertEqual(occupied.read_bytes(), b"owned elsewhere")
                self.assertNotEqual(qualification["status"], "qualified")
                occupied.unlink()

    def test_group_deadline_preserves_the_next_group_within_total_budget(self):
        clock = [100, 100, 521, 521, 521, 521, 521, 521, 521]
        qualification, get = self.qualify(clock=clock)
        self.assertEqual(get.call_count, 4)
        self.assertEqual(qualification["status"], "incomplete")
        self.assertEqual([row["qualified_count"] for row in qualification["groups"]], [0, 3])
        first = qualification["groups"][0]
        self.assertTrue(
            all(row["error_code"] == "payload_time_budget" for row in first["attempts"])
        )
        self.assertTrue(all(not row["download_attempted"] for row in first["attempts"]))

    def test_cleanup_failure_prevents_reuse_and_remains_failed(self):
        original = Path.unlink

        def fail_owned(path, *args, **kwargs):
            if path == self.work / "temporary-object" and path.exists():
                raise OSError(SYNTHETIC_OPAQUE_MARKER)
            return original(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_owned):
            qualification, get = self.qualify(clean=False)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(qualification["status"], "incomplete")
        self.assertEqual(qualification["qualified_count"], 0)
        first = qualification["groups"][0]["attempts"][0]
        self.assertEqual(first["failure_stage"], "deposit_cleanup")
        self.assertFalse(first["temporary_object_removed"])
        self.assertTrue((self.work / "temporary-object").exists())

    def test_actual_transport_retry_records_both_attempts_without_retaining_originals(self):
        first = self.contract["groups"][0]["opaque_object_ids"][0]
        first_url = inv.PXD021561_BASE + self.names[first]
        by_url = {
            inv.PXD021561_BASE + self.names[key]: payload for key, payload in self.payloads.items()
        }
        by_url[inv.PXD021561_CHECKSUM_URL] = self.checksums
        calls = {}

        def request(url, *, timeout):
            self.assertGreater(timeout, 0)
            calls[url] = calls.get(url, 0) + 1
            response = io.BytesIO(by_url[url])
            response.geturl = lambda: url
            response.getcode = lambda: 200
            if url == first_url and calls[url] == 1:
                response.read = Mock(side_effect=[b"xy", OSError(SYNTHETIC_OPAQUE_MARKER)])
            return response

        real_download = inv.acquisition.download
        with patch.object(inv.acquisition.urllib.request, "build_opener") as build:
            build.return_value.open.side_effect = request
            qualification, get = self.qualify(downloader=real_download)
        self.assertEqual(qualification["status"], "qualified")
        self.assertEqual(get.call_count, 7)
        self.assertEqual(build.return_value.open.call_count, 8)
        self.assertTrue(
            all(
                isinstance(call.args[0], inv.acquisition.NoRedirect)
                for call in build.call_args_list
            )
        )
        attempt = qualification["groups"][0]["attempts"][0]
        self.assertEqual(
            attempt["transfer_attempts"],
            [
                {"number": 1, "received_bytes": 2},
                {"number": 2, "received_bytes": len(self.payloads[first])},
            ],
        )
        self.assertEqual(attempt["transferred_bytes"], len(self.payloads[first]) + 2)

    def test_checksum_metadata_redirect_is_rejected_before_reading_body(self):
        response = io.BytesIO(self.checksums)
        response.geturl = lambda: "https://example.invalid/different"
        response.getcode = lambda: 200
        response.read = Mock(side_effect=AssertionError("redirect body must remain unread"))
        real_download = inv.acquisition.download
        with patch.object(inv.acquisition.urllib.request, "build_opener") as build:
            build.return_value.open.return_value = response
            qualification, get = self.qualify(downloader=real_download)
        get.assert_called_once()
        response.read.assert_not_called()
        self.assertEqual(qualification["status"], "failed")
        self.assertFalse(qualification["source_selection_verified"])
        self.assertFalse(self.metadata["payloads_downloaded"])

    def test_contract_failure_retains_closed_receipt_before_any_request(self):
        report = {}
        with (
            patch.object(
                inv, "load_pxd021561_contract", side_effect=ValueError(SYNTHETIC_OPAQUE_MARKER)
            ),
            patch.object(inv.acquisition, "download") as get,
        ):
            inv.qualify_pxd021561(self.work, self.metadata, report)
        get.assert_not_called()
        qualification = report["pxd021561_qualification"]
        self.assertEqual(qualification["status"], "failed")
        self.assertEqual(qualification["failure_stage"], "deposit_contract")
        self.assertEqual(qualification["error_code"], "unexpected_error")
        self.assertEqual(qualification["groups"], [])
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())

    def test_metadata_cleanup_failure_holds_both_groups_without_payloads(self):
        original = Path.unlink

        def fail_owned(path, *args, **kwargs):
            if path == self.work / "checksum-metadata" and path.exists():
                raise OSError(SYNTHETIC_OPAQUE_MARKER)
            return original(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_owned):
            qualification, get = self.qualify(clean=False)
        get.assert_called_once()
        self.assertEqual(qualification["status"], "failed")
        self.assertFalse(qualification["source_selection_verified"])
        self.assertFalse(qualification["metadata_cleanup_complete"])
        self.assertTrue(all(row["status"] == "held" for row in qualification["groups"]))
        self.assertFalse(self.metadata["payloads_downloaded"])

    def test_metadata_transfer_bound_records_rejected_bytes_before_payloads(self):
        response = io.BytesIO(b"x" * (inv.PXD021561_LIMITS["max_metadata_bytes"] + 1))
        response.geturl = lambda: inv.PXD021561_CHECKSUM_URL
        response.getcode = lambda: 200
        real_download = inv.acquisition.download
        with patch.object(inv.acquisition.urllib.request, "build_opener") as build:
            build.return_value.open.return_value = response
            qualification, get = self.qualify(downloader=real_download)
        get.assert_called_once()
        self.assertEqual(qualification["status"], "failed")
        self.assertEqual(qualification["metadata_transferred_bytes"], 16_385)
        self.assertTrue(qualification["metadata_cleanup_complete"])
        self.assertNotIn("checksum_inventory_response", qualification)
        self.assertFalse(self.metadata["payloads_downloaded"])

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires hosted Linux signal timers")
    def test_actual_object_alarm_preserves_partial_bytes_and_next_group(self):
        self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
        previous = inv.signal.getsignal(inv.signal.SIGALRM)
        first = self.contract["groups"][0]["opaque_object_ids"][0]
        first_url = inv.PXD021561_BASE + self.names[first]
        by_url = {
            inv.PXD021561_BASE + self.names[key]: payload for key, payload in self.payloads.items()
        }
        by_url[inv.PXD021561_CHECKSUM_URL] = self.checksums
        reads = 0

        def blocked_read(_size):
            nonlocal reads
            reads += 1
            if reads == 1:
                return b"part"
            inv.time.sleep(1)
            return b""

        def request(url, *, timeout):
            response = io.BytesIO(by_url[url])
            response.geturl = lambda: url
            response.getcode = lambda: 200
            if url == first_url:
                response.read = blocked_read
            return response

        real_download, deadline = inv.acquisition.download, inv.payload_deadline
        with (
            patch.object(inv.acquisition.urllib.request, "build_opener") as build,
            patch.object(
                inv,
                "payload_deadline",
                side_effect=lambda seconds: deadline(60 if seconds == 60 else 0.02),
            ) as alarm,
        ):
            build.return_value.open.side_effect = request
            qualification, get = self.qualify(downloader=real_download)
        self.assertEqual(get.call_count, 7)
        self.assertEqual(alarm.call_count, 7)
        self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(inv.signal.getsignal(inv.signal.SIGALRM), previous)
        first_attempt = qualification["groups"][0]["attempts"][0]
        self.assertEqual(first_attempt["error_code"], "payload_time_budget")
        self.assertEqual(first_attempt["transferred_bytes"], 4)
        self.assertTrue(first_attempt["temporary_object_removed"])
        self.assertEqual(qualification["status"], "incomplete")
        self.assertEqual(qualification["qualified_count"], 5)
        self.assertEqual(qualification["groups"][1]["status"], "qualified")

    def test_direct_combined_selectors_stop_before_work_or_native_execution(self):
        destination = self.base / "uncreated-work"
        with patch.object(inv.subprocess, "Popen") as native:
            with self.assertRaisesRegex(ValueError, "fixed payload selectors conflict"):
                inv.enumerate_sources(
                    ROOT, destination, [], {}, qualify_payloads=True, qualify_pxd021561_bytes=True
                )
        native.assert_not_called()
        self.assertFalse(destination.exists())

    def test_main_requires_new_qualification_success_and_rejects_combined_selectors(self):
        cases = (
            ("qualified", "fixed_native_subset_enumerated", 0),
            ("incomplete", "fixed_native_subset_enumerated", 1),
            (None, "fixed_native_subset_enumerated", 1),
            ("qualified", "partial_metadata_inventory", 1),
        )
        for index, (result, metadata_status, expected) in enumerate(cases):
            with self.subTest(result=result, metadata=metadata_status):
                destination = self.base / f"new-main-{index}.json"

                def enumerate_sources(
                    root,
                    work,
                    sources,
                    receipt,
                    *,
                    expected_status=metadata_status,
                    qualification_status=result,
                    **kwargs,
                ):
                    self.assertEqual(kwargs, {"qualify_pxd021561_bytes": True})
                    receipt["status"] = expected_status
                    if qualification_status is not None:
                        receipt["pxd021561_qualification"] = {"status": qualification_status}

                with (
                    patch.object(inv, "require_source"),
                    patch.object(inv, "enumerate_sources", side_effect=enumerate_sources) as native,
                ):
                    code = inv.main(
                        [
                            "--source-revision",
                            REVISION,
                            "--qualify-pxd021561",
                            "--work-dir",
                            str(self.base / f"main-work-{index}"),
                            "--receipt",
                            str(destination),
                        ]
                    )
                self.assertEqual(code, expected)
                native.assert_called_once()
                receipt = json.loads(destination.read_bytes())
                self.assertIn(inv.PXD021561_CONTRACT, receipt["source_bindings"])
                self.assertFalse(receipt["publication"])
        destination = self.base / "conflict.json"
        with patch.object(inv, "enumerate_sources") as native, patch.object(inv, "require_source"):
            code = inv.main(
                [
                    "--source-revision",
                    REVISION,
                    "--qualify-pxd016503",
                    "--qualify-pxd021561",
                    "--work-dir",
                    str(self.base / "conflict-work"),
                    "--receipt",
                    str(destination),
                ]
            )
        self.assertEqual(code, 1)
        native.assert_not_called()
        self.assertEqual(
            json.loads(destination.read_bytes())["error_code"], "payload_selectors_conflict"
        )


class TestBronzeSourceWorkflowBoundaries(unittest.TestCase):
    @staticmethod
    def workflow_job(job_id: str) -> tuple[str, str]:
        import re
        from pathlib import Path

        root = Path(__file__).resolve().parents[2]
        workflow = (root / ".github/workflows/reusable-discovery-intake.yml").read_text(
            encoding="utf-8"
        )
        tail = workflow.split(f"\n  {job_id}:\n", 1)[1]
        return workflow, re.split(r"\n  [a-z][a-z0-9-]*:\n", tail, maxsplit=1)[0]

    def test_manual_receivers_preserve_source_and_receipt_boundaries(self) -> None:
        import re

        contracts = (
            (
                "ena-source-metadata",
                "inspect_ena_source_metadata",
                "scripts/ena_source_inventory.py",
                "ena-source-inventory",
            ),
            (
                "bronze-source-metadata",
                "inspect_bronze_source_metadata",
                "scripts/bronze_source_inventory.py",
                "bronze-source-inventory",
            ),
            (
                "bronze-source-metadata",
                "qualify_pxd016503_bytes",
                "scripts/bronze_source_inventory.py",
                "bronze-source-inventory",
            ),
            (
                "bronze-source-metadata",
                "qualify_pxd021561_bytes",
                "scripts/bronze_source_inventory.py",
                "bronze-source-inventory",
            ),
            (
                "pride-search-evidence",
                "inspect_pride_search_evidence",
                "tools/hf-release/pride_search_evidence.py",
                "pride-search-evidence",
            ),
        )
        for job_id, option, consumer, stem in contracts:
            with self.subTest(job=job_id):
                workflow, job = self.workflow_job(job_id)
                call = workflow.split("  workflow_call:\n", 1)[1].split(
                    "\n  workflow_dispatch:\n", 1
                )[0]
                dispatch = workflow.split("  workflow_dispatch:\n", 1)[1].split(
                    "\npermissions:\n", 1
                )[0]
                option_block = re.split(
                    r"\n      [a-z_]+:\n",
                    dispatch.split(f"      {option}:\n", 1)[1],
                    maxsplit=1,
                )[0]
                self.assertNotIn(option, call)
                self.assertIn("type: boolean", option_block)
                self.assertIn("default: false", option_block)
                condition = " ".join(
                    job.split("    if: >-\n", 1)[1].split("\n    runs-on:", 1)[0].split()
                )
                selector = (
                    "(inputs.inspect_bronze_source_metadata || inputs.qualify_pxd016503_bytes || "
                    "inputs.qualify_pxd021561_bytes || "
                    "(inputs.recover_pxd016503_object && "
                    "inputs.recover_pxd016503_object != 'disabled') || "
                    "(inputs.qualify_pxd021060_object && "
                    "inputs.qualify_pxd021060_object != 'disabled') || "
                    "(inputs.qualify_pxd056368_object && "
                    "inputs.qualify_pxd056368_object != 'disabled') || "
                    "(inputs.qualify_pxd066016_object && "
                    "inputs.qualify_pxd066016_object != 'disabled') || "
                    "(inputs.qualify_pxd073641_object && "
                    "inputs.qualify_pxd073641_object != 'disabled'))"
                    if job_id == "bronze-source-metadata"
                    else f"inputs.{option}"
                )
                self.assertEqual(
                    condition,
                    selector + " && "
                    "github.repository_id == '1467227964' && "
                    "github.ref == 'refs/heads/main' && "
                    "github.event_name == 'workflow_dispatch'",
                )
                self.assertIn("runs-on: ubuntu-24.04", job)
                self.assertIn("permissions:\n      contents: read", job)
                self.assertNotIn("contents: write", job)
                self.assertNotIn("id-token:", job)
                self.assertNotIn("HF_TOKEN", job)
                self.assertNotIn("--upload", job)
                self.assertIn("persist-credentials: false", job)
                self.assertIn("submodules: false", job)
                self.assertIn("ref: ${{ github.sha }}", job)
                self.assertIn("--frozen --python 3.15.2", job)
                self.assertIn(f"python {consumer}", job)
                self.assertIn(f'--work-dir "$RUNNER_TEMP/{stem}-work"', job)
                self.assertIn(f'--receipt "$RUNNER_TEMP/{stem}-receipt.json"', job)
                self.assertLess(
                    job.index("Require the exact current main checkout"),
                    job.index("      - uses: astral-sh/setup-uv@"),
                )
                if job_id == "pride-search-evidence":
                    for key, suffix in (
                        ("HF_HOME", "hf"),
                        ("HF_HUB_CACHE", "hf/hub"),
                        ("HF_XET_CACHE", "hf/xet"),
                    ):
                        self.assertIn(
                            f"{key}: ${{{{ runner.temp }}}}/pride-search-evidence-work/{suffix}",
                            job,
                        )
                    self.assertLess(job.index("HF_HUB_CACHE:"), job.index("python " + consumer))
                upload = job.split("uses: actions/upload-artifact@", 1)[1]
                paths = [
                    line.strip() for line in upload.splitlines() if line.strip().startswith("path:")
                ]
                self.assertEqual(paths, [f"path: ${{{{ runner.temp }}}}/{stem}-receipt.json"])
                self.assertIn("if: always()", job)
                self.assertIn("if-no-files-found: error", upload)
                self.assertIn("retention-days: 14", upload)
                self.assertIn("github.sha", upload)
                self.assertIn("github.run_id", upload)
                self.assertIn("github.run_attempt", upload)

    def test_fixed_payload_option_reuses_one_manual_read_only_metadata_job(self):
        workflow, job = self.workflow_job("bronze-source-metadata")
        self.assertEqual(workflow.count("\n  bronze-source-metadata:\n"), 1)
        self.assertEqual(workflow.count("python scripts/bronze_source_inventory.py"), 1)
        self.assertIn("timeout-minutes: 55", job)
        self.assertIn("PXD016503_BYTES: ${{ inputs.qualify_pxd016503_bytes }}", job)
        self.assertIn("qualification=()", job)
        self.assertIn('if [[ "$PXD016503_BYTES" == "true" ]]; then', job)
        self.assertIn("qualification=(--qualify-pxd016503)", job)
        self.assertIn("PXD021561_BYTES: ${{ inputs.qualify_pxd021561_bytes }}", job)
        self.assertIn('if [[ "$PXD021561_BYTES" == "true" ]]; then', job)
        self.assertIn('qualification+=(--recover-pxd021561-object "$RECOVERY_OBJECT")', job)
        self.assertIn('"${qualification[@]}"', job)
        self.assertNotIn("--url", job)
        self.assertNotIn("--accession", job)
        self.assertNotIn("--upload", job)

    def test_actual_current_source_shell_stops_on_stale_or_failed_git(self) -> None:
        import os
        import subprocess
        import tempfile
        import textwrap
        from pathlib import Path

        expected = "a" * 40
        changed = "b" * 40
        current = expected + "\trefs/heads/main"
        moved = changed + "\trefs/heads/main"
        cases = (
            (expected, expected, current, "0", "0", None),
            (expected, changed, current, "0", "0", "checkout_mismatch"),
            (expected, expected, moved, "0", "0", "main_mismatch"),
            (expected, changed, moved, "0", "0", "checkout_mismatch"),
            (expected, expected, current, "1", "0", "checkout_lookup"),
            (expected, expected, current, "0", "1", "main_lookup"),
            (expected, "", current, "0", "0", "checkout_format"),
            (expected, expected, "", "0", "0", "main_format"),
            (expected, SYNTHETIC_OPAQUE_MARKER, current, "0", "0", "checkout_format"),
            (expected, expected, SYNTHETIC_OPAQUE_MARKER, "0", "0", "main_format"),
            (expected, expected, expected, "0", "0", "main_format"),
            (expected, expected, expected + "\trefs/heads/other", "0", "0", "main_format"),
            (expected, expected, current + "\textra", "0", "0", "main_format"),
            (expected, expected, current + "\n" + moved, "0", "0", "main_format"),
            ("", "", "", "0", "0", "request_format"),
            ("short", "short", "short", "0", "0", "request_format"),
            (None, expected, current, "0", "0", "request_format"),
        )
        for job_id in (
            "bronze-source-metadata",
            "pride-search-evidence",
            "ena-source-metadata",
            "proteomexchange-source-metadata",
        ):
            _, job = self.workflow_job(job_id)
            gate = job.split("      - name: Require the exact current main checkout\n", 1)[1].split(
                "\n      - ", 1
            )[0]
            script = textwrap.dedent(gate.split("        run: |\n", 1)[1])
            with tempfile.TemporaryDirectory() as temporary:
                directory = Path(temporary)
                fake_git = directory / "git"
                fake_git.write_text(
                    "#!/bin/sh\n"
                    'printf "%s\\n" "$BRONZE_TEST_DIAGNOSTIC" >&2\n'
                    'case "$1" in\n'
                    '  rev-parse) [ "$#" = 2 ] && [ "$2" = HEAD ] || exit 2\n'
                    '    printf "%s\\n" "$BRONZE_TEST_HEAD"; '
                    'exit "$BRONZE_TEST_HEAD_STATUS" ;;\n'
                    '  ls-remote) [ "$#" = 4 ] && [ "$2" = --exit-code ] && '
                    '[ "$3" = origin ] && [ "$4" = refs/heads/main ] || exit 2\n'
                    '    printf "%s\\n" "$BRONZE_TEST_REMOTE"; '
                    'exit "$BRONZE_TEST_REMOTE_STATUS" ;;\n'
                    "  *) exit 2 ;;\n"
                    "esac\n",
                    encoding="utf-8",
                )
                fake_git.chmod(0o700)
                sentinel = directory / "consumer-reached"
                for request, head, remote, head_status, remote_status, reason in cases:
                    with self.subTest(
                        job=job_id,
                        expected_reason=reason,
                        head=head,
                        remote=remote,
                        head_status=head_status,
                        remote_status=remote_status,
                    ):
                        sentinel.unlink(missing_ok=True)
                        env = os.environ.copy()
                        env.pop("GITHUB_SHA", None)
                        if request is not None:
                            env["GITHUB_SHA"] = request
                        result = subprocess.run(
                            [
                                "bash",
                                "-c",
                                script + '\nprintf reached > "$BRONZE_TEST_SENTINEL"\n',
                            ],
                            cwd=directory,
                            env={
                                **env,
                                "PATH": str(directory) + os.pathsep + os.environ["PATH"],
                                "BRONZE_TEST_DIAGNOSTIC": SYNTHETIC_OPAQUE_MARKER,
                                "BRONZE_TEST_HEAD": head,
                                "BRONZE_TEST_REMOTE": remote,
                                "BRONZE_TEST_HEAD_STATUS": head_status,
                                "BRONZE_TEST_REMOTE_STATUS": remote_status,
                                "BRONZE_TEST_SENTINEL": str(sentinel),
                            },
                            capture_output=True,
                            check=False,
                            timeout=10,
                        )
                        expected_error = (
                            f"::error::Bronze source check failed at {reason}\n" if reason else ""
                        )
                        self.assertEqual(result.stderr.decode(), expected_error)
                        self.assertEqual(result.stdout, b"")
                        self.assertEqual(result.returncode, int(reason is not None))
                        self.assertEqual(sentinel.exists(), reason is None)

    def test_recovery_workflow_uses_only_fixed_choices_and_two_independent_workers(self):
        workflow, job = self.workflow_job("bronze-source-metadata")
        choice = workflow.split("      recover_pxd016503_object:\n", 1)[1].split(
            "      qualify_pxd021561_bytes:\n", 1
        )[0]
        self.assertIn("type: choice", choice)
        self.assertIn("default: disabled", choice)
        self.assertIn("          - all", choice)
        for index in range(12):
            self.assertIn(f"          - '{index}'", choice)
            self.assertIn(f"inputs.recover_pxd016503_object == '{index}' && '[{index}]'", job)
        self.assertIn("'[-1]'", job)
        self.assertIn("fail-fast: false", job)
        self.assertIn("max-parallel: 2", job)
        self.assertIn("timeout-minutes: 55", job)
        self.assertNotIn("format('[{0}]'", job)
        self.assertIn('qualification+=(--recover-pxd016503-object "$RECOVERY_OBJECT")', job)
        self.assertIn("if: always()", job)
        self.assertIn("format('-pxd016503-{0}', matrix.object)", job)
        self.assertIn("persist-credentials: false", job)
        self.assertNotIn("--url", job)


class Pxd016503RecoveryTests(unittest.TestCase):
    fixture = Pxd016503QualificationTests.fixture
    write_responses = Pxd016503QualificationTests.write_responses

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.work = self.base / "private-work"
        self.fixture()
        self.recovery_contract = inv.load_pxd016503_recovery_contract(ROOT)

    def response(self, payload, index=3):
        pin = self.contract["selection"][index]
        source = inv.acquisition.Source(
            "PXD016503", pin["opaque_object_id"], inv.pxd016503_url(self.raw_files[index])
        )
        response = io.BytesIO(payload)
        response.geturl = lambda: source.url
        response.getcode = lambda: 200
        response.getheader = lambda _name: str(pin["source_size_bytes"])
        return response

    def recover(self, responses, *, index=3, free=10_000_000_000):
        report = {}
        with (
            patch.object(inv, "load_pxd016503_contract", return_value=self.contract),
            patch.object(
                inv, "load_pxd016503_recovery_contract", return_value=self.recovery_contract
            ),
            patch.object(inv, "qualify_pxd016503_companion") as companion,
            patch.object(inv.acquisition.urllib.request, "build_opener") as build,
            patch.object(inv.shutil, "disk_usage") as disk,
        ):
            disk.return_value.free = free
            self.request = build.return_value.open
            self.request.side_effect = responses
            inv.qualify_pxd016503_recovery(self.work, self.metadata, report, index)
        self.companion_call = companion.call_args
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(report).decode())
        return report["pxd016503_recovery"]

    def test_real_contract_pins_indices_failed_history_bounds_and_unknown_algorithm(self):
        contract = inv.load_pxd016503_recovery_contract(ROOT)
        self.assertEqual(contract["selection"]["indices"], list(range(12)))
        self.assertEqual(contract["selection"]["diagnostic_index"], 3)
        self.assertEqual(contract["limits"]["object_timeout_seconds"], 480)
        self.assertEqual(contract["limits"]["retries"], 1)
        self.assertEqual(contract["limits"]["max_parallel"], 2)
        self.assertEqual(contract["initial_failed_observation"]["accepted_recovery_objects"], 0)
        self.assertIsNone(contract["transport"]["provider_checksum_algorithm"])
        self.assertFalse(contract["transport"]["range_requests"])
        path = self.base / inv.PXD016503_RECOVERY_CONTRACT
        path.parent.mkdir(parents=True)
        path.write_bytes((ROOT / inv.PXD016503_RECOVERY_CONTRACT).read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "reviewed receipt changed"):
            inv.load_pxd016503_recovery_contract(self.base)
        for mutate in (
            lambda c: c.update(schema_version=True),
            lambda c: c["limits"].update(retries=2),
            lambda c: c["selection"].update(indices=[0]),
            lambda c: c.update(publication=True),
        ):
            changed = copy.deepcopy(contract)
            mutate(changed)
            with patch.object(inv.acquisition, "record", return_value=changed):
                with self.assertRaisesRegex(ValueError, "fixed recovery contract differs"):
                    inv.load_pxd016503_recovery_contract(ROOT)

    def test_success_qualifies_only_one_of_twelve_and_keeps_opaque_evidence(self):
        pin = self.contract["selection"][3]
        payload = self.payloads[pin["opaque_object_id"]]
        result = self.recover([self.response(payload)])
        self.assertEqual(result["status"], "qualified")
        self.assertEqual((result["indexed_objects"], result["selected_count"]), (12, 1))
        self.assertEqual((result["qualified_count"], result["qualified_bytes"]), (1, len(payload)))
        self.assertEqual(len(result["attempts"]), 1)
        row = result["attempts"][0]
        self.assertEqual(row["opaque_object_id"], pin["opaque_object_id"])
        self.assertEqual(row["observed_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertIsNone(row["source_checksum_algorithm"])
        self.assertTrue(row["provider_literal_matches_computed_sha1"])
        self.assertFalse(result["provider_checksum_algorithm_explicit"])
        self.assertTrue(row["temporary_object_removed"])
        self.assertFalse((self.work / "temporary-object").exists())
        self.assertEqual(self.companion_call.kwargs, {"selection_verified": True})
        self.assertEqual(self.request.call_count, 1)
        for flag in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "full_source_backup_complete",
            "scientific_admission",
        ):
            self.assertFalse(result[flag])

    def test_real_short_response_restart_keeps_actual_retry_bytes_and_cleans_output(self):
        pin = self.contract["selection"][3]
        payload = self.payloads[pin["opaque_object_id"]]
        result = self.recover([self.response(payload[:5]), self.response(payload)])
        row = result["attempts"][0]
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(row["transferred_bytes"], len(payload) + 5)
        self.assertEqual(row["file_bytes_at_cleanup"], len(payload))
        self.assertEqual(
            [x["outcome"] for x in row["transfer_attempts"]], ["short_response", "complete"]
        )
        self.assertTrue(row["temporary_object_removed"])
        self.assertTrue(self.metadata["payloads_downloaded"])

    def test_partial_first_attempt_and_empty_failed_retry_remain_accounted(self):
        first = self.response(b"")
        first.read = Mock(side_effect=[b"part", OSError(SYNTHETIC_OPAQUE_MARKER)])
        result = self.recover([first, OSError(SYNTHETIC_OPAQUE_MARKER)])
        row = result["attempts"][0]
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["qualified_count"], 0)
        self.assertEqual(row["error_code"], "payload_transport_error")
        self.assertEqual([x["received_bytes"] for x in row["transfer_attempts"]], [4, 0])
        self.assertEqual(row["transferred_bytes"], 4)
        self.assertNotIn("file_bytes_at_cleanup", row)
        self.assertTrue(row["temporary_object_removed"])
        self.assertTrue(self.metadata["payloads_downloaded"])

    def test_final_short_read_or_checksum_mismatch_cannot_qualify(self):
        pin = self.contract["selection"][3]
        payload = self.payloads[pin["opaque_object_id"]]
        cases = [
            ([self.response(b"short"), self.response(b"short")], "payload_short_response"),
            ([self.response(b"x" * len(payload))], "payload_checksum_comparison_mismatch"),
            ([TimeoutError(SYNTHETIC_OPAQUE_MARKER)] * 2, "payload_socket_timeout"),
            (
                [
                    inv.urllib.error.HTTPError(
                        "https://example.invalid",
                        404,
                        SYNTHETIC_OPAQUE_MARKER,
                        {},
                        io.BytesIO(),
                    )
                ],
                "payload_http_error",
            ),
            ([self.response(payload + b"extra")], "payload_transfer_byte_budget"),
        ]
        for responses, code in cases:
            with self.subTest(code=code):
                if code == "payload_transfer_byte_budget":
                    responses[0].getheader = lambda _name: None
                result = self.recover(responses)
                row = result["attempts"][0]
                self.assertEqual(result["status"], "failed")
                self.assertEqual(row["error_code"], code)
                self.assertTrue(row["temporary_object_removed"])
                self.assertFalse((self.work / "temporary-object").exists())

    def test_invalid_index_contract_and_selection_stop_before_transport(self):
        for index in (-1, 12, True):
            with self.subTest(index=index):
                result = self.recover([], index=index)
                self.assertEqual(result["error_code"], "recovery_index_mismatch")
                self.assertEqual(result["attempts"], [])
                self.request.assert_not_called()
                self.assertEqual(self.companion_call.kwargs, {"selection_verified": False})
        for target, code in (
            ("load_pxd016503_recovery_contract", "recovery_contract_mismatch"),
            ("select_pxd016503", "payload_selection_mismatch"),
        ):
            report = {}
            message = (
                "fixed recovery contract differs"
                if target.startswith("load")
                else "fixed payload selection differs"
            )
            with (
                patch.object(inv, target, side_effect=inv.InventoryValidationError(message)),
                patch.object(inv, "load_pxd016503_contract", return_value=self.contract),
                patch.object(inv, "qualify_pxd016503_companion") as companion,
                patch.object(inv.acquisition, "download") as get,
            ):
                inv.qualify_pxd016503_recovery(self.work, self.metadata, report, 3)
            self.assertEqual(report["pxd016503_recovery"]["error_code"], code)
            get.assert_not_called()
            self.assertEqual(companion.call_args.kwargs, {"selection_verified": False})

    def test_disk_hold_and_preexisting_path_do_not_start_or_overwrite(self):
        result = self.recover([], free=0)
        row = result["attempts"][0]
        self.assertFalse(row["download_attempted"])
        self.assertEqual(row["error_code"], "payload_disk_reserve")
        self.request.assert_not_called()
        path = self.work / "temporary-object"
        path.write_bytes(b"unowned")
        try:
            result = self.recover([])
            row = result["attempts"][0]
            self.assertEqual(row["error_code"], "recovery_temporary_path_occupied")
            self.assertFalse(row["temporary_object_removed"])
            self.assertEqual(path.read_bytes(), b"unowned")
            self.request.assert_not_called()
        finally:
            path.unlink()

    def test_cleanup_failure_cannot_leave_a_qualified_record(self):
        pin = self.contract["selection"][3]
        payload = self.payloads[pin["opaque_object_id"]]
        path = self.work / "temporary-object"
        original = Path.unlink

        def unlink(file, *args, **kwargs):
            if file == path and file.exists() and not kwargs.get("missing_ok"):
                raise OSError(SYNTHETIC_OPAQUE_MARKER)
            return original(file, *args, **kwargs)

        try:
            with patch.object(Path, "unlink", new=unlink):
                result = self.recover([self.response(payload)])
            row = result["attempts"][0]
            self.assertEqual(result["status"], "failed")
            self.assertEqual(row["error_code"], "payload_cleanup_failed")
            self.assertFalse(row["temporary_object_removed"])
            self.assertEqual(path.read_bytes(), payload)
        finally:
            path.unlink(missing_ok=True)

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires hosted Linux signal timers")
    def test_actual_object_alarm_interrupts_io_cleans_partial_bytes_and_restores_handler(self):
        self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
        previous = inv.signal.getsignal(inv.signal.SIGALRM)
        self.recovery_contract["limits"]["object_timeout_seconds"] = 0.02
        response = self.response(b"")
        calls = 0

        def read(_size):
            nonlocal calls
            calls += 1
            if calls == 1:
                return b"part"
            inv.time.sleep(1)
            return b""

        response.read = read
        try:
            result = self.recover([response])
            row = result["attempts"][0]
            self.assertEqual(row["error_code"], "payload_time_budget")
            self.assertEqual(row["transfer_attempts"][0]["outcome"], "interrupted")
            self.assertEqual((row["transferred_bytes"], row["file_bytes_at_cleanup"]), (4, 4))
            self.assertTrue(row["temporary_object_removed"])
            self.assertTrue(response.closed)
            self.assertEqual(inv.signal.getitimer(inv.signal.ITIMER_REAL), (0.0, 0.0))
            self.assertEqual(inv.signal.getsignal(inv.signal.SIGALRM), previous)
        finally:
            inv.signal.setitimer(inv.signal.ITIMER_REAL, 0)
            inv.signal.signal(inv.signal.SIGALRM, previous)

    def test_main_requires_both_successes_and_explicit_before_after_source_guards(self):
        for index, (data, companion, stale, expected) in enumerate(
            (
                ("qualified", "qualified", False, 0),
                ("failed", "qualified", False, 1),
                ("qualified", "failed", False, 1),
                ("qualified", "qualified", True, 1),
            )
        ):
            destination = self.base / f"recovery-main-{index}.json"

            def enumerate_sources(
                root,
                work,
                sources,
                receipt,
                *,
                pxd016503_recovery_index,
                data_status=data,
                companion_status=companion,
            ):
                self.assertEqual(pxd016503_recovery_index, 3)
                receipt.update(
                    status="fixed_native_subset_enumerated",
                    pxd016503_recovery={"status": data_status},
                    companion_qualification={"status": companion_status},
                )

            with (
                self.subTest(data=data, companion=companion, stale=stale),
                patch.object(inv, "require_source") as guard,
                patch.object(inv, "enumerate_sources", side_effect=enumerate_sources),
            ):
                if stale:
                    guard.side_effect = [None, inv.InventoryValidationError("current main differs")]
                code = inv.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work-dir",
                        str(self.base / f"main-work-{index}"),
                        "--receipt",
                        str(destination),
                        "--recover-pxd016503-object",
                        "3",
                    ]
                )
            self.assertEqual(code, expected)
            received = json.loads(destination.read_bytes())
            self.assertTrue(received["source_before_validated"])
            self.assertEqual(received["source_after_validated"], not stale)
            self.assertEqual(guard.call_count, 2)
            self.assertEqual(
                set(received["source_bindings"]), {*inv.CODE, inv.PXD016503_RECOVERY_CONTRACT}
            )
            if stale:
                self.assertEqual(received["error_code"], "current_main_mismatch")
                self.assertEqual(received["pxd016503_recovery"]["status"], "qualified")

    def test_recovery_cannot_combine_with_either_existing_payload_selector(self):
        for index, selector in enumerate(("--qualify-pxd016503", "--qualify-pxd021561")):
            with (
                self.subTest(selector=selector),
                patch.object(inv, "require_source") as guard,
                patch.object(inv, "enumerate_sources") as native,
            ):
                code = inv.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work-dir",
                        str(self.base / f"conflict-work-{index}"),
                        "--receipt",
                        str(self.base / f"conflict-{index}.json"),
                        "--recover-pxd016503-object",
                        "3",
                        selector,
                    ]
                )
            self.assertEqual(code, 1)
            guard.assert_not_called()
            native.assert_not_called()
        with patch.object(inv, "require_source") as guard:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                inv.main(
                    [
                        "--source-revision",
                        REVISION,
                        "--work-dir",
                        str(self.work),
                        "--receipt",
                        str(self.base / "invalid.json"),
                        "--recover-pxd016503-object",
                        "12",
                    ]
                )
            guard.assert_not_called()

    def test_controlled_transport_categories_never_disclose_arbitrary_error_text(self):
        error = inv.acquisition.ExactTransferError("time_budget")
        self.assertEqual(
            inv.failure_fields(error, "payload_measurement"),
            {"failure_stage": "payload_measurement", "error_code": "payload_transfer_time_budget"},
        )
        error.error_code = SYNTHETIC_OPAQUE_MARKER
        result = inv.failure_fields(error, "payload_measurement")
        self.assertEqual(result["error_code"], "unexpected_error")
        self.assertNotIn(SYNTHETIC_OPAQUE_MARKER, inv.encoded(result).decode())


if __name__ == "__main__":
    unittest.main()
