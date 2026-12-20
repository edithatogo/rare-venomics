"""Offline controls for fixed ENA metadata, technical counts and safe receiving."""

from __future__ import annotations

import copy
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ena_source_inventory as ena

REVISION = "a" * 40
PRIVATE_A = "ftp.sra.ebi.ac.uk/vol1/fixture/private-file-a.fastq.gz"
PRIVATE_B = "ftp.sra.ebi.ac.uk/vol1/fixture/private-file-b.fastq.gz"
# Actual observed provider header order; all fixture row values remain invented.
OBSERVED_HEADER = (
    "run_accession",
    "study_accession",
    "secondary_study_accession",
    *ena.FIELDS[3:],
)


def fixture_row(**changes):
    row = dict.fromkeys(ena.FIELDS, "")
    row.update(
        study_accession=ena.PROJECT,
        secondary_study_accession=ena.SECONDARY_PROJECT,
        run_accession="SRR123456",
        fastq_ftp=PRIVATE_A + ";" + PRIVATE_B,
        fastq_md5="a" * 32 + ";" + "b" * 32,
        fastq_bytes="12;34",
    )
    row.update(changes)
    return row


def report(rows=None, header=None):
    if rows is None:
        rows = [fixture_row()]
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE)
    order = ena.FIELDS if header is None else header
    writer.writerow(order)
    for row in rows:
        writer.writerow([row.get(name, "") for name in order])
    return stream.getvalue().encode()


def context():
    return {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux",
        "GITHUB_REPOSITORY": ena.REPOSITORY,
        "GITHUB_REPOSITORY_ID": "1467227964",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": REVISION,
        "GITHUB_WORKFLOW_REF": f"{ena.REPOSITORY}/{ena.WORKFLOW_PATH}@refs/heads/main",
        "GITHUB_RUN_ID": "1234",
        "GITHUB_RUN_ATTEMPT": "2",
    }


class EnaReportTests(unittest.TestCase):
    def test_technical_files_are_opaque_and_provider_md5_is_explicit(self):
        row = fixture_row(submitted_ftp=PRIVATE_A, submitted_md5="A" * 32, submitted_bytes="12")
        value = ena.parse_report(report([row]))
        self.assertEqual(value["technical_run_count"], 1)
        self.assertEqual(value["unique_declared_file_count"], 2)
        self.assertEqual(value["known_declared_bytes"], 46)
        self.assertEqual(value["historical_observation"]["current_comparison"], "differs")
        by_id = {item["file_id"]: item for item in value["files"]}
        self.assertEqual(by_id[ena.file_identity(PRIVATE_A)]["categories"], ["fastq", "submitted"])
        for item in value["files"]:
            self.assertEqual(item["checksum_algorithm"], "MD5")
            self.assertEqual(item["technical_run_accessions"], ["SRR123456"])
            self.assertRegex(item["file_id"], r"^[0-9a-f]{64}$")
        self.assertNotIn("private-file", json.dumps(value))
        self.assertNotIn("ftp.sra.ebi.ac.uk", json.dumps(value))

    def test_missing_values_remain_unknown_with_aligned_positions(self):
        row = fixture_row(fastq_md5="a" * 32 + ";", fastq_bytes=";34")
        value = ena.parse_report(report([row]))
        self.assertEqual(value["files_missing_md5"], 1)
        self.assertEqual(value["files_missing_size"], 1)
        self.assertEqual(value["known_declared_bytes"], 34)
        all_missing = ena.parse_report(report([fixture_row(fastq_md5="", fastq_bytes="")]))
        self.assertEqual(all_missing["files_missing_md5"], 2)
        self.assertEqual(all_missing["files_missing_size"], 2)
        no_files = fixture_row(fastq_ftp="", fastq_md5="", fastq_bytes="")
        absent = ena.parse_report(report([no_files]))
        self.assertEqual(absent["technical_run_count"], 1)
        self.assertEqual(absent["unique_declared_file_count"], 0)
        self.assertEqual(
            absent["technical_runs"][0]["file_categories_not_reported"], list(ena.FAMILIES)
        )

    def test_historical_25_is_a_comparison_and_not_an_admission_threshold(self):
        rows = [fixture_row(run_accession=f"SRR{123456 + index}") for index in range(25)]
        value = ena.parse_report(report(rows))
        self.assertEqual(value["historical_observation"]["current_comparison"], "matches")
        self.assertFalse(value["historical_observation"]["is_completeness_gate"])
        self.assertEqual(value["technical_run_count"], 25)
        self.assertEqual(value["unique_declared_file_count"], 2)
        self.assertEqual(len(value["files"][0]["technical_run_accessions"]), 25)
        self.assertEqual(ena.parse_report(report(rows[:-1]))["technical_run_count"], 24)

    def test_exact_field_set_and_row_width_are_required(self):
        original = report()
        cases = [
            b"",
            b"<html>not a report</html>",
            report([], list(ena.FIELDS[:-1])),
            report([], [ena.FIELDS[0], *ena.FIELDS[1:-1], ena.FIELDS[0]]),
            original + b"\n",
            original.replace(b"\n", b"\tunexpected\n", 1),
            original[:-1] + b"\textra\n",
            b"\xef\xbb\xbf" + original,
            original + b"\x00",
            original + b"\xff",
            report([]),
        ]
        for raw in cases:
            with self.subTest(raw=raw[:40]), self.assertRaises((ValueError, UnicodeError)):
                ena.parse_report(raw)

    def test_observed_header_order_maps_values_by_field_name(self):
        rows = [fixture_row(), fixture_row(run_accession="SRR123457")]
        diagnostics = {}
        actual = ena.parse_report(report(rows, OBSERVED_HEADER), diagnostics=diagnostics)
        self.assertEqual(actual, ena.parse_report(report(rows)))
        self.assertEqual(
            diagnostics,
            {
                "header": {
                    "field_count": 12,
                    "duplicate_field_present": False,
                    "expected_field_membership": True,
                    "expected_field_order": False,
                },
            },
        )

    def test_missing_extra_duplicate_and_unknown_header_fields_remain_rejected(self):
        headers = (
            [],
            list(OBSERVED_HEADER[:-1]),
            [*OBSERVED_HEADER, "extra_field"],
            [*OBSERVED_HEADER[:-1], OBSERVED_HEADER[0]],
            [*OBSERVED_HEADER[:-1], PRIVATE_A],
        )
        for header in headers:
            with self.subTest(header=header):
                diagnostics = {}
                with self.assertRaisesRegex(ValueError, "^ENA TSV header differs$"):
                    ena.parse_report(report(header=header), diagnostics=diagnostics)
                self.assertFalse(diagnostics["header"]["expected_field_membership"])
                self.assertNotIn(PRIVATE_A, json.dumps(diagnostics))

    def test_reordered_header_keeps_both_study_identity_requirements(self):
        for changed in (
            {"study_accession": ena.SECONDARY_PROJECT},
            {"secondary_study_accession": ena.PROJECT},
            {"study_accession": "PRJNA999999"},
            {"secondary_study_accession": ""},
        ):
            with self.subTest(changed=changed):
                with self.assertRaisesRegex(ValueError, "^ENA study identity differs$"):
                    ena.parse_report(report([fixture_row(**changed)], OBSERVED_HEADER))

    def test_exact_projects_unique_runs_and_valid_accessions_are_required(self):
        cases = [
            {"study_accession": "PRJNA999999"},
            {"secondary_study_accession": ""},
            {"secondary_study_accession": "SRP999999"},
            {"run_accession": "SAMN123456"},
            {"run_accession": "SRR1"},
            {"run_accession": "../private"},
        ]
        for changed in cases:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                ena.parse_report(report([fixture_row(**changed)]))
        with self.assertRaises(ValueError):
            ena.parse_report(report([fixture_row(), fixture_row()]))

    def test_file_lists_reject_missing_locators_conflicts_and_truncation(self):
        cases = [
            {"fastq_md5": "a" * 32},
            {"fastq_bytes": "12"},
            {"fastq_md5": "a" * 32 + ";" + "c" * 64},
            {"fastq_bytes": "12;-1"},
            {"fastq_bytes": "12;01"},
            {"fastq_bytes": "12;1e9"},
            {"fastq_bytes": "12;9223372036854775808"},
            {"fastq_ftp": ""},
            {"fastq_ftp": PRIVATE_A + ";"},
            {"fastq_ftp": PRIVATE_A + ";" + PRIVATE_A},
            {"fastq_ftp": PRIVATE_A + ";ftp://user:password@host.example/file"},
            {"fastq_ftp": PRIVATE_A + ";https://host.example/file?secret=yes"},
            {"fastq_ftp": PRIVATE_A + ";https://host.example/file#private"},
            {"fastq_ftp": PRIVATE_A + ";file:///private"},
            {"fastq_ftp": PRIVATE_A + ";ftp.sra.ebi.ac.uk"},
            {"fastq_ftp": PRIVATE_A + ";ftp.sra.ebi.ac.uk/private file"},
        ]
        for changed in cases:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                ena.parse_report(report([fixture_row(**changed)]))
        for changed in ({"fastq_md5": "c" * 32 + ";" + "b" * 32}, {"fastq_bytes": "13;34"}):
            second = fixture_row(run_accession="SRR123457", **changed)
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                ena.parse_report(report([fixture_row(), second]))

    def test_agreed_declarations_can_fill_explicit_unknowns(self):
        unknown = fixture_row(fastq_md5="", fastq_bytes="")
        known = fixture_row(run_accession="SRR123457")
        result = ena.parse_report(report([unknown, known]))
        self.assertEqual(result["files_missing_md5"], 0)
        self.assertEqual(result["files_missing_size"], 0)
        self.assertEqual(result["unique_declared_file_count"], 2)

    def test_fixed_byte_run_file_cell_and_locator_budgets(self):
        cases = [
            ("max_object_bytes", 1),
            ("max_runs", 0),
            ("max_unique_files", 1),
            ("max_files_per_run_family", 1),
            ("max_cell_chars", 8),
            ("max_locator_chars", 8),
        ]
        for key, value in cases:
            with (
                self.subTest(key=key),
                patch.dict(ena.LIMITS, {key: value}),
                self.assertRaises(ValueError),
            ):
                ena.parse_report(report())

    def test_request_is_one_fixed_metadata_api_with_unlimited_report_selection(self):
        request = ena.urlsplit(ena.request_url())
        self.assertEqual(request.scheme, "https")
        self.assertEqual(request.netloc, "www.ebi.ac.uk")
        self.assertEqual(request.path, "/ena/portal/api/filereport")
        self.assertIn("accession=PRJNA855360", request.query)
        self.assertIn("result=read_run", request.query)
        self.assertIn("format=tsv", request.query)
        self.assertIn("limit=0", request.query)
        self.assertNotIn("private-file", request.query)


class EnaReceivingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()
        self.work = self.base / "new-work"
        self.receipt = self.base / "receipt.json"

    def argv(self):
        return [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.receipt),
        ]

    def invoke(self, raw=None, error=None, source_error=None):
        if raw is None:
            raw = report()

        def download(source, target, batch):
            self.assertEqual(source.url, ena.request_url())
            self.assertEqual(source.accession, ena.PROJECT)
            self.assertEqual(batch.sources, (source,))
            self.assertEqual(batch.adapter, "ena-file-report")
            if error:
                raise error
            target.write_bytes(raw)
            return source.url

        identity = {"contract_sha256": "c" * 64, "files": []}
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(ena, "require_source", side_effect=source_error) as guard,
            patch.object(ena, "source_identity", return_value=identity),
            patch.object(ena.acquisition, "download", side_effect=download) as fetch,
        ):
            code = ena.main(self.argv())
        return code, json.loads(self.receipt.read_bytes()), fetch, guard

    def test_success_has_source_response_and_payload_bindings_without_raw_retention(self):
        code, value, fetch, guard = self.invoke()
        self.assertEqual(code, 0)
        self.assertEqual(value["status"], "metadata_received")
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(value["metadata_response"]["sha256"], ena.acquisition.digest(report()))
        self.assertEqual(value["source_revision"], REVISION)
        self.assertEqual(value["run_attempt"], "2")
        self.assertFalse(self.work.exists())
        self.assertEqual(value["raw_files_downloaded"], 0)
        for key in (
            "publication",
            "raw_metadata_retained",
            "provider_file_paths_retained",
            "scientific_admission",
            "production_accepted",
            "source_inventory_complete",
            "provider_checksums_verified_against_raw_bytes",
        ):
            self.assertIs(value[key], False)
        self.assertNotIn("private-file", json.dumps(value))
        digest = value.pop("payload_sha256")
        self.assertEqual(digest, ena.acquisition.digest(ena.canonical(value)))

    def test_observed_header_receipt_records_safe_shape_without_false_failure(self):
        code, value, _fetch, _guard = self.invoke(raw=report(header=OBSERVED_HEADER))
        self.assertEqual(code, 0)
        self.assertEqual(value["observation"], ena.parse_report(report()))
        self.assertEqual(value["metadata_diagnostics"]["header"]["field_count"], 12)
        self.assertTrue(value["metadata_diagnostics"]["header"]["expected_field_membership"])
        self.assertFalse(value["metadata_diagnostics"]["header"]["expected_field_order"])
        self.assertNotIn("failure_stage", value)
        self.assertNotIn("error_code", value)
        self.assertNotIn(PRIVATE_A, json.dumps(value))
        self.assertFalse(self.work.exists())

    def test_failed_metadata_keeps_response_identity_and_closed_parser_diagnostics(self):
        original_limit = csv.field_size_limit(131072)
        self.addCleanup(csv.field_size_limit, original_limit)
        cases = (
            (report(header=[*OBSERVED_HEADER[:-1], PRIVATE_A]), "tsv_header_mismatch"),
            (report([fixture_row(study_accession=PRIVATE_A)]), "study_identity_mismatch"),
            (report([fixture_row(fastq_md5="invalid;invalid")]), "file_md5_invalid"),
            (report([fixture_row(fastq_bytes="12;-1")]), "file_byte_count_invalid"),
            (b"\xff", "metadata_encoding_invalid"),
            (b"x" * (csv.field_size_limit() + 1), "tsv_syntax_invalid"),
        )
        for index, (raw, error_code) in enumerate(cases):
            with self.subTest(error_code=error_code):
                self.receipt = self.base / f"diagnostic-{index}.json"
                code, value, _fetch, _guard = self.invoke(raw=raw)
                self.assertEqual(code, 1)
                self.assertEqual(value["status"], "failed")
                self.assertEqual(value["failure_stage"], "metadata_parse")
                self.assertEqual(value["error_code"], error_code)
                self.assertEqual(value["metadata_response"]["sha256"], ena.acquisition.digest(raw))
                self.assertEqual(value["metadata_response"]["size_bytes"], len(raw))
                self.assertNotIn("observation", value)
                self.assertNotIn(PRIVATE_A, json.dumps(value))
                self.assertFalse(value["raw_metadata_retained"])
                self.assertFalse(self.work.exists())

    def test_unowned_error_text_cannot_impersonate_a_validator_diagnostic(self):
        code, value, _fetch, _guard = self.invoke(error=ValueError("ENA TSV header differs"))
        self.assertEqual(code, 1)
        self.assertEqual(value["failure_stage"], "metadata_download")
        self.assertEqual(value["error_code"], "unexpected_error")
        self.assertNotIn("ENA TSV header differs", json.dumps(value))
        self.assertNotIn("metadata_response", value)
        self.assertFalse(self.work.exists())

    def test_unknown_diagnostic_stage_and_code_are_closed(self):
        error = ena.InventoryValidationError(PRIVATE_A)
        self.assertEqual(
            ena.failure_fields(error, PRIVATE_A),
            {"failure_stage": "unknown", "error_code": "unexpected_error"},
        )
        error.error_code = PRIVATE_B
        self.assertEqual(
            ena.failure_fields(error, "metadata_parse"),
            {"failure_stage": "metadata_parse", "error_code": "unexpected_error"},
        )

    def test_source_failure_precedes_network_and_work_creation(self):
        code, value, fetch, _guard = self.invoke(source_error=ValueError(PRIVATE_A))
        self.assertEqual(code, 1)
        self.assertEqual(value["failure_type"], "ValueError")
        self.assertEqual(value["failure_stage"], "source_before")
        self.assertEqual(value["error_code"], "unexpected_error")
        fetch.assert_not_called()
        self.assertFalse(self.work.exists())
        self.assertNotIn(PRIVATE_A, json.dumps(value))

    def test_source_drift_after_receiving_prevents_success(self):
        code, value, fetch, guard = self.invoke(source_error=[None, ValueError("stale")])
        self.assertEqual(code, 1)
        self.assertEqual(value["status"], "failed")
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(value["failure_stage"], "source_after")
        self.assertEqual(value["error_code"], "unexpected_error")
        self.assertFalse(self.work.exists())

    def test_transport_and_tsv_failures_are_sanitized_and_cleaned(self):
        for index, (raw, error) in enumerate(
            [(b"<html>provider error</html>", None), (None, OSError(PRIVATE_A))]
        ):
            self.receipt = self.base / f"receipt-{index}.json"
            code, value, _fetch, _guard = self.invoke(raw=raw, error=error)
            self.assertEqual(code, 1)
            self.assertEqual(value["status"], "failed")
            self.assertFalse(self.work.exists())
            self.assertFalse(value["raw_metadata_retained"])
            self.assertNotIn(PRIVATE_A, json.dumps(value))
            self.assertNotIn("provider error", json.dumps(value))

    def test_existing_and_noncanonical_paths_are_rejected_without_deletion(self):
        self.work.mkdir()
        (self.work / "sentinel").write_text("unchanged")
        with patch.object(ena.acquisition, "download") as fetch:
            self.assertEqual(ena.main(self.argv()), 1)
        fetch.assert_not_called()
        self.assertEqual((self.work / "sentinel").read_text(), "unchanged")
        self.assertFalse(self.receipt.exists())
        with self.assertRaises(ValueError):
            ena.new_external(ena.ROOT / "ena-must-not-be-created")
        with self.assertRaises(ValueError):
            ena.new_external(self.base / "missing-parent" / "new")
        link = self.base / "alias"
        link.symlink_to(self.base, target_is_directory=True)
        with self.assertRaises(ValueError):
            ena.new_external(link / "new")

    def test_receipt_is_exclusive_and_never_overwrites_a_symlink(self):
        sentinel = self.base / "sentinel"
        sentinel.write_text("unchanged")
        self.receipt.symlink_to(sentinel)
        with patch.object(ena.acquisition, "download") as fetch:
            self.assertEqual(ena.main(self.argv()), 1)
        fetch.assert_not_called()
        self.assertEqual(sentinel.read_text(), "unchanged")
        with self.assertRaises(ValueError):
            ena.write_receipt(self.receipt, {"status": "synthetic"})

    def test_final_receipt_path_race_is_rechecked_after_receiving(self):
        sentinel = self.base / "sentinel"
        sentinel.write_text("unchanged")

        def download(source, target, batch):
            target.write_bytes(report())
            self.receipt.symlink_to(sentinel)
            return source.url

        with (
            patch.object(ena, "require_source"),
            patch.object(ena, "source_identity", return_value={"contract_sha256": "c" * 64}),
            patch.object(ena.acquisition, "download", side_effect=download),
        ):
            self.assertEqual(ena.main(self.argv()), 1)
        self.assertEqual(sentinel.read_text(), "unchanged")
        self.assertFalse(self.work.exists())

    def test_unsafe_provider_output_path_is_rejected_without_reading_its_target(self):
        sentinel = self.base / "private-provider-target"
        sentinel.write_bytes(b"private metadata must not be inspected")

        def download(source, target, batch):
            target.symlink_to(sentinel)
            return source.url

        with (
            patch.object(ena, "require_source"),
            patch.object(ena, "source_identity", return_value={"contract_sha256": "c" * 64}),
            patch.object(ena.acquisition, "download", side_effect=download),
        ):
            self.assertEqual(ena.main(self.argv()), 1)
        value = json.loads(self.receipt.read_bytes())
        self.assertEqual(value["failure_type"], "ValueError")
        self.assertNotIn("metadata_response", value)
        self.assertEqual(sentinel.read_bytes(), b"private metadata must not be inspected")
        self.assertFalse(self.work.exists())

    def test_same_work_and_receipt_path_is_rejected(self):
        self.receipt = self.work
        with patch.object(ena.acquisition, "download") as fetch:
            self.assertEqual(ena.main(self.argv()), 1)
        fetch.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_cleanup_failure_is_a_failed_receipt_with_retention_visible(self):
        with patch.object(ena.shutil, "rmtree", side_effect=OSError("cleanup")):
            code, value, _fetch, _guard = self.invoke()
        self.assertEqual(code, 1)
        self.assertTrue(value["cleanup_failed"])
        self.assertTrue(value["raw_metadata_retained"])
        self.assertEqual(value["failure_stage"], "cleanup")
        self.assertEqual(value["error_code"], "cleanup_failed")

    def test_cleanup_failure_preserves_the_original_parser_failure(self):
        with patch.object(ena.shutil, "rmtree", side_effect=OSError(PRIVATE_A)):
            code, value, _fetch, _guard = self.invoke(raw=report([], header=[PRIVATE_B]))
        self.assertEqual(code, 1)
        self.assertEqual(value["failure_stage"], "metadata_parse")
        self.assertEqual(value["error_code"], "tsv_header_mismatch")
        self.assertTrue(value["cleanup_failed"])
        self.assertTrue(value["raw_metadata_retained"])
        self.assertNotIn(PRIVATE_A, json.dumps(value))
        self.assertNotIn(PRIVATE_B, json.dumps(value))

    def test_remaining_work_after_cleanup_cannot_be_reported_as_success(self):
        with patch.object(ena.shutil, "rmtree"):
            code, value, _fetch, _guard = self.invoke()
        self.assertEqual(code, 1)
        self.assertEqual(value["status"], "failed")
        self.assertTrue(value["cleanup_failed"])
        self.assertTrue(value["raw_metadata_retained"])
        self.assertEqual(value["failure_stage"], "cleanup")
        self.assertEqual(value["error_code"], "cleanup_incomplete")

    def test_receipt_budget_failure_does_not_leave_private_work(self):
        with (
            patch.dict(ena.LIMITS, {"max_receipt_bytes": 1}),
            patch.object(ena, "require_source"),
            patch.object(ena, "source_identity", return_value={"contract_sha256": "c" * 64}),
            patch.object(
                ena.acquisition,
                "download",
                side_effect=lambda source, target, batch: target.write_bytes(report()),
            ),
        ):
            self.assertEqual(ena.main(self.argv()), 1)
        self.assertFalse(self.receipt.exists())
        self.assertFalse(self.work.exists())

    def test_cli_does_not_accept_accessions_urls_or_publication(self):
        for option in ("--accession", "--source-url", "--upload"):
            with self.subTest(option=option), patch("sys.stderr", new=io.StringIO()):
                with self.assertRaises(SystemExit):
                    ena.main([*self.argv(), option, "unreviewed"])

    def test_source_identity_binds_complete_fixed_contract_and_code(self):
        root = self.base / "checkout"
        for name in ena.CODE:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic source binding\n")
        contract = {
            "schema_version": 1,
            "inventory_id": ena.INVENTORY_ID,
            "spec": copy.deepcopy(ena.SPEC),
        }
        path = root / ena.CONTRACT_PATH
        path.write_text(json.dumps(contract))
        identity = ena.source_identity(root)
        self.assertEqual([item["path"] for item in identity["files"]], list(ena.CODE))
        self.assertEqual(identity["contract_sha256"], ena.acquisition.digest(path.read_bytes()))
        contract["spec"]["project"] = "PRJNA999999"
        path.write_text(json.dumps(contract))
        with self.assertRaises(ValueError):
            ena.source_identity(root)

    def test_contract_rejects_boolean_and_float_aliases_for_fixed_integers(self):
        root = self.base / "typed-checkout"
        for name in ena.CODE:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic source binding\n")
        original = {
            "schema_version": 1,
            "inventory_id": ena.INVENTORY_ID,
            "spec": copy.deepcopy(ena.SPEC),
        }
        mutations = []
        boolean_schema = copy.deepcopy(original)
        boolean_schema["schema_version"] = True
        mutations.append(boolean_schema)
        float_schema = copy.deepcopy(original)
        float_schema["schema_version"] = 1.0
        mutations.append(float_schema)
        for value in (False, 0.0):
            changed = copy.deepcopy(original)
            changed["spec"]["limit"] = value
            mutations.append(changed)
        float_retries = copy.deepcopy(original)
        float_retries["spec"]["limits"]["retries"] = 1.0
        mutations.append(float_retries)
        path = root / ena.CONTRACT_PATH
        for changed in mutations:
            with self.subTest(changed=changed):
                path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    ena.source_identity(root)


class EnaSourceGuardTests(unittest.TestCase):
    def invoke(self, env=None, head=REVISION, remote=None):
        if remote is None:
            remote = REVISION + "\trefs/heads/main"
        with (
            patch.dict(os.environ, context() if env is None else env, clear=True),
            patch.object(ena.platform, "python_version", return_value="3.15.2"),
            patch.object(ena.subprocess, "check_output", side_effect=[head, remote]),
            patch.object(ena.subprocess, "run") as run,
        ):
            ena.require_source(ena.ROOT, REVISION)
        return run

    def test_current_source_must_be_tracked_and_clean(self):
        run = self.invoke()
        self.assertEqual(run.call_count, 2)
        self.assertIn("--error-unmatch", run.call_args_list[0].args[0])
        self.assertIn("--quiet", run.call_args_list[1].args[0])
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(ena.platform, "python_version", return_value="3.15.2"),
            patch.object(
                ena.subprocess,
                "check_output",
                side_effect=[REVISION, REVISION + "\trefs/heads/main"],
            ),
            patch.object(
                ena.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "git")
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            ena.require_source(ena.ROOT, REVISION)

    def test_non_manual_fork_stale_runtime_and_run_identity_are_rejected(self):
        for key, value in (
            ("GITHUB_EVENT_NAME", "pull_request"),
            ("GITHUB_EVENT_NAME", "schedule"),
            ("GITHUB_REPOSITORY_ID", "1"),
            ("GITHUB_REF", "refs/heads/other"),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ATTEMPT", ""),
        ):
            changed = {**context(), key: value}
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.invoke(changed)
        for head, remote in (
            ("b" * 40, REVISION + "\trefs/heads/main"),
            (REVISION, "b" * 40 + "\trefs/heads/main"),
        ):
            with self.subTest(head=head, remote=remote), self.assertRaises(ValueError):
                self.invoke(head=head, remote=remote)
        with patch.dict(os.environ, context(), clear=True), self.assertRaises(ValueError):
            with patch.object(ena.platform, "python_version", return_value="3.12.0"):
                ena.require_source(ena.ROOT, REVISION)

    def test_wrong_module_root_and_revision_are_rejected(self):
        with self.assertRaises(ValueError):
            ena.require_source(ena.ROOT, "not-a-revision")
        with self.assertRaises(ValueError):
            ena.require_source(ena.ROOT.parent, REVISION)
        with patch.object(ena.acquisition, "__file__", "/unreviewed/acquisition_batch.py"):
            with self.assertRaises(ValueError):
                ena.require_source(ena.ROOT, REVISION)


if __name__ == "__main__":
    unittest.main()
