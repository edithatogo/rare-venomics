"""Offline fixtures for fixed-source metadata qualification and private failure paths."""

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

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

    def native_case(self, exit_code, timed_out, all_sources):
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
            inv.enumerate_sources(ROOT, self.work, self.sources, receipt)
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
                self.assertEqual(
                    condition,
                    f"inputs.{option} && "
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

    def test_actual_current_source_shell_stops_on_stale_or_failed_git(self) -> None:
        import os
        import subprocess
        import tempfile
        import textwrap
        from pathlib import Path

        expected = "a" * 40
        changed = "b" * 40
        cases = (
            (expected, expected, "0", "0", True),
            (changed, expected, "0", "0", False),
            (expected, changed, "0", "0", False),
            (expected, expected, "1", "0", False),
            (expected, expected, "0", "1", False),
            ("", expected, "0", "0", False),
            (expected, "", "0", "0", False),
        )
        for job_id in ("bronze-source-metadata", "pride-search-evidence", "ena-source-metadata"):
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
                    'case "$1" in\n'
                    '  rev-parse) printf "%s\\n" "$BRONZE_TEST_HEAD"; '
                    'exit "$BRONZE_TEST_HEAD_STATUS" ;;\n'
                    '  ls-remote) printf "%s\\trefs/heads/main\\n" "$BRONZE_TEST_REMOTE"; '
                    'exit "$BRONZE_TEST_REMOTE_STATUS" ;;\n'
                    "  *) exit 2 ;;\n"
                    "esac\n",
                    encoding="utf-8",
                )
                fake_git.chmod(0o700)
                sentinel = directory / "consumer-reached"
                for head, remote, head_status, remote_status, accepted in cases:
                    with self.subTest(
                        job=job_id,
                        head=head,
                        remote=remote,
                        head_status=head_status,
                        remote_status=remote_status,
                    ):
                        sentinel.unlink(missing_ok=True)
                        result = subprocess.run(
                            [
                                "bash",
                                "-c",
                                script + '\nprintf reached > "$BRONZE_TEST_SENTINEL"\n',
                            ],
                            cwd=directory,
                            env={
                                **os.environ,
                                "PATH": str(directory) + os.pathsep + os.environ["PATH"],
                                "GITHUB_SHA": expected,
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
                        self.assertEqual(result.returncode == 0, accepted)
                        self.assertEqual(sentinel.exists(), accepted)


if __name__ == "__main__":
    unittest.main()
