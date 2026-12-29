"""Synthetic TXT diagnostics and fixed metadata joins; no provider payload fixtures."""

from __future__ import annotations

import copy
import io
import json
import os
import shutil
import signal
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bronze_study_check as study
import yaml

ROOT = Path(__file__).resolve().parents[2]
REVISION = "a" * 40
CONTACT = "synthetic-operator@example.invalid"
LABEL = "SYNTHETIC-INVESTIGATION"


class ContactStructureDiagnostics(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / "record.txt"

    def inspect(self, data):
        self.path.write_bytes(data)
        ordinary = study.document_review(self.path, ".txt")
        additional = study.document_review(self.path, ".txt", diagnostics=True)
        diagnostic = additional.pop("contact_diagnostics")
        self.assertEqual(additional, ordinary)
        serialized = json.dumps(diagnostic)
        self.assertNotIn(CONTACT, serialized)
        self.assertNotIn(LABEL, serialized)
        for key in (
            "raw_values_emitted",
            "raw_labels_emitted",
            "participant_information_assessed",
            "notice_terms_reviewed",
            "disclosure_approved",
        ):
            self.assertFalse(diagnostic[key])
        return ordinary, diagnostic

    def test_complete_row_contacts_preserve_counts_and_never_emit_values(self):
        body = f"Study Person First Name\t{LABEL}\nStudy Person Email\t{CONTACT}\n".encode()
        ordinary, diagnostic = self.inspect(body)
        self.assertEqual(ordinary, {"contact_fields": 2, "contact_fields_with_values": 2})
        self.assertEqual(diagnostic["reason"], "complete_contact_structure")
        self.assertEqual(diagnostic["isa_label_rows"], 2)
        self.assertEqual(diagnostic["distinct_isa_labels"], 2)
        self.assertEqual(diagnostic["isa_rows_with_values"], 2)
        self.assertTrue(diagnostic["scan_reached_eof"])
        self.assertEqual(diagnostic["first_nonempty_width"], 2)
        self.assertEqual(diagnostic["maximum_nonempty_width"], 2)

    def test_blank_values_remain_distinct_from_absent_value_cells(self):
        ordinary, diagnostic = self.inspect(
            b"Study Person First Name\t\nStudy Person Last Name\t\n"
        )
        self.assertEqual(ordinary, {"contact_fields": 2, "contact_fields_with_values": 0})
        self.assertEqual(diagnostic["reason"], "complete_contact_structure")
        ordinary, diagnostic = self.inspect(b"Study Person First Name\n")
        self.assertEqual(ordinary, {"contact_review_incomplete": 1})
        self.assertEqual(diagnostic["reason"], "isa_label_without_value_cell")
        self.assertEqual(diagnostic["last_nonempty_width"], 1)
        self.assertFalse(diagnostic["scan_reached_eof"])

    def test_isa_count_only_pass_preserves_partial_counts_and_finite_reasons(self):
        for tail, reason in (
            (b'"unterminated', "csv_parse_error"),
            (b"Study Person Email\t\x00", "nul_character"),
            (b"\xff", "unicode_decode_error"),
        ):
            with self.subTest(reason=reason):
                self.path.write_bytes(b"Study Person Email\n" + tail)
                counts = study.isa_value_counts(self.path)
                self.assertFalse(counts["scan_reached_eof"])
                self.assertEqual(counts["reason"], reason)
                if reason != "unicode_decode_error":
                    self.assertEqual(counts["missing_cell_rows"], 1)
                self.assertEqual(counts["blank_value_rows"], 0)
                self.assertEqual(counts["populated_rows"], 0)

    def test_count_only_pass_enforces_the_fixed_metadata_limit(self):
        limit = study.CONTACT_LIMITS["maximum_object_bytes"]
        self.path.write_bytes(b"x" * limit)
        self.assertTrue(study.isa_value_counts(self.path)["scan_reached_eof"])
        for width in (0, limit + 1):
            with self.subTest(width=width):
                self.path.write_bytes(b"x" * width)
                with self.assertRaisesRegex(ValueError, "size"):
                    study.isa_value_counts(self.path)

    def test_later_heading_reports_only_consumed_shape_without_reading_past_it(self):
        body = f"Study Title\t{LABEL}\noperator\t{CONTACT}\nUnread\tVALUE\n".encode()
        ordinary, diagnostic = self.inspect(body)
        self.assertEqual(ordinary, {"contact_review_incomplete": 1})
        self.assertEqual(diagnostic["reason"], "later_contact_heading")
        self.assertEqual(diagnostic["rows_seen"], 2)
        self.assertEqual(diagnostic["nonempty_rows"], 2)
        self.assertFalse(diagnostic["scan_reached_eof"])
        self.assertTrue(diagnostic["counts_cover_consumed_rows_only"])

    def test_column_width_change_and_header_only_are_distinct(self):
        ordinary, diagnostic = self.inspect(b"sample\toperator\nexample\tvalue\textra\n")
        self.assertEqual(ordinary, {"contact_review_incomplete": 1})
        self.assertEqual(diagnostic["reason"], "contact_column_width_changed")
        self.assertEqual(diagnostic["first_nonempty_width"], 2)
        self.assertEqual(diagnostic["last_nonempty_width"], 3)
        self.assertEqual(diagnostic["minimum_nonempty_width"], 2)
        self.assertEqual(diagnostic["maximum_nonempty_width"], 3)
        ordinary, diagnostic = self.inspect(b"sample\toperator\n")
        self.assertEqual(ordinary, {"contact_review_incomplete": 1})
        self.assertEqual(diagnostic["reason"], "contact_header_without_data")
        self.assertTrue(diagnostic["scan_reached_eof"])

    def test_repeated_single_isa_label_and_mixed_layout_keep_existing_holds(self):
        cases = (
            (
                b"Study Person Email\t\nStudy Person E-mail\t\n",
                "insufficient_distinct_isa_labels",
            ),
            (
                b"Study Person First Name\toperator\nStudy Person Last Name\texample\n",
                "mixed_isa_and_contact_columns",
            ),
        )
        for body, reason in cases:
            with self.subTest(reason=reason):
                ordinary, diagnostic = self.inspect(body)
                self.assertEqual(ordinary, {"contact_review_incomplete": 1})
                self.assertEqual(diagnostic["reason"], reason)
                self.assertTrue(diagnostic["scan_reached_eof"])

    def test_unreadable_text_conditions_have_finite_reasons_and_unchanged_acceptance(self):
        cases = (
            (b"Study Title\tvalue\0\n", "nul_character"),
            (b'Study Title\t"unfinished\n', "csv_parse_error"),
            (b"\xff", "unicode_decode_error"),
            (b"\n\t\n", "no_nonempty_rows"),
        )
        for body, reason in cases:
            with self.subTest(reason=reason):
                ordinary, diagnostic = self.inspect(body)
                self.assertEqual(ordinary, {"contact_review_incomplete": 1})
                self.assertEqual(diagnostic["reason"], reason)
        self.assertEqual(diagnostic["rows_seen"], 2)
        self.assertEqual(diagnostic["blank_rows"], 2)
        self.assertIsNone(diagnostic["first_nonempty_width"])

    def test_noncontact_rows_keep_zero_counts_without_participant_or_notice_claims(self):
        ordinary, diagnostic = self.inspect(
            b"\nStudy Title\tExample\nDescription\tUninterpreted study notice\n"
        )
        self.assertEqual(ordinary, {"contact_fields": 0, "contact_fields_with_values": 0})
        self.assertEqual(diagnostic["reason"], "complete_contact_structure")
        self.assertEqual(diagnostic["rows_seen"], 3)
        self.assertEqual(diagnostic["blank_rows"], 1)
        self.assertEqual(diagnostic["data_rows_seen"], 1)
        self.assertEqual(diagnostic["field_scope"], "investigation_metadata_contact_roles")

    def test_optional_mode_cannot_be_applied_to_other_document_types(self):
        self.path.write_bytes(b"feature,value\nx,1\n")
        self.assertEqual(
            study.document_review(self.path, ".csv"),
            {"contact_fields": 0, "contact_fields_with_values": 0},
        )
        with self.assertRaisesRegex(ValueError, "text record"):
            study.document_review(self.path, ".csv", diagnostics=True)


class FixedInvestigationContractTests(unittest.TestCase):
    def test_exact_two_slots_join_the_real_provider_and_all_retained_receipts(self):
        with patch.object(study.acq, "download") as download:
            contract, selected = study.investigation_contact_contract()
        download.assert_not_called()
        self.assertEqual(list(selected), ["r36", "r153"])
        self.assertEqual(
            [source.accession for source in selected.values()], ["MTBLS9306", "MTBLS5430"]
        )
        self.assertEqual([source.expected_bytes for source in selected.values()], [14_967, 18_996])
        self.assertEqual(sum(source.expected_bytes for source in selected.values()), 33_963)
        self.assertEqual(len(contract["upstream_bindings"]), 7)
        self.assertEqual(
            [row["stricter_contact_receipt"]["artifact_id"] for row in contract["files"]],
            [17_925_068_961, 17_926_190_821],
        )
        for pin, source in zip(contract["files"], selected.values(), strict=True):
            self.assertEqual(pin["sha256"], source.expected_sha256)
            self.assertEqual(pin["sha256"], source.previous_sha256)
            self.assertEqual(pin["locator_sha256"], study.acq.digest(source.url.encode()))
            self.assertEqual(pin["provider_checksum_algorithm"], "SHA-256")
            self.assertEqual(pin["stricter_administrative"], {"contact_review_incomplete": 1})
            self.assertEqual(pin["earlier_administrative"]["contact_fields_with_values"], 6)
            self.assertFalse(pin["public_copy_approved"])
            self.assertFalse(pin["disclosure_approved"])

    def test_changed_contract_is_held_before_any_original_request(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / study.CONTACT_CONTRACT
            target.parent.mkdir(parents=True)
            raw = (ROOT / study.CONTACT_CONTRACT).read_bytes()
            target.write_bytes(raw + b" ")
            with (
                patch.object(study, "ROOT", root),
                patch.object(study.acq, "download") as download,
                self.assertRaises(ValueError),
            ):
                study.investigation_contact_contract()
            download.assert_not_called()

    def test_missing_bound_receiving_is_not_replaced_by_old_numeric_contact_counts(self):
        contract, _ = study.investigation_contact_contract()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for path in (
                study.CONTACT_CONTRACT,
                *(binding["path"] for binding in contract["upstream_bindings"]),
            ):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, target)
            (root / study.CONTACT_RECEIVING).unlink()
            with (
                patch.object(study, "ROOT", root),
                patch.object(study.acq, "download") as download,
                self.assertRaisesRegex(ValueError, "record must be a bounded regular file"),
            ):
                study.investigation_contact_contract()
            download.assert_not_called()


class FixedInvestigationReceivingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.root = self.parent / "repo"
        self.root.mkdir()
        self.output = self.parent / "receipt.json"
        contract, sources = study.investigation_contact_contract()
        self.contract = copy.deepcopy(contract)
        self.sources = dict(sources)
        self.body = f"Study Title\t{LABEL}\noperator\t{CONTACT}\nUnread\tVALUE\n".encode()
        self.replace_body(self.body)
        names = {
            "scripts/bronze_study_check.py",
            "scripts/tests/test_bronze_study_check.py",
            "scripts/tests/test_metabolights_investigation_diagnostics.py",
            "scripts/acquisition_batch.py",
            "scripts/pmc_supplement_members.py",
            "tools/hf-release/pyproject.toml",
            "tools/hf-release/uv.lock",
            study.pmc.WORKFLOW_PATH,
            study.CONTACT_CONTRACT,
            *(binding["path"] for binding in self.contract["upstream_bindings"]),
        }
        for name in names:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        for patcher in (
            patch.object(study, "ROOT", self.root),
            patch.object(study.pmc, "ROOT", self.root),
            patch.dict(os.environ, {"GITHUB_RUN_ID": "4321", "GITHUB_RUN_ATTEMPT": "1"}),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def replace_body(self, body):
        self.body = body
        checksum = study.acq.digest(body)
        for pin in self.contract["files"]:
            slot = pin["slot"]
            self.sources[slot] = replace(
                self.sources[slot],
                expected_bytes=len(body),
                expected_sha256=checksum,
                previous_sha256=checksum,
            )
            pin["size_bytes"] = len(body)
            pin["sha256"] = checksum
            pin["prior_screen"] = {"container": "text", **study.markers(body)}

    def receive(self, slot="r36", *, change=None, guard=None, real_download=False):
        requests = []
        original_download = study.acq.download

        def download(source, path, batch, *, observations):
            requests.append(source.url)
            self.assertEqual(source, self.sources[slot])
            self.assertEqual(batch.batch_id, study.CONTACT_QUALIFICATION_ID)
            self.assertEqual(batch.limits, {"timeout_seconds": 60, "retries": 1})
            observation = {"number": 1, "received_bytes": 0}
            observations.append(observation)
            path.write_bytes(self.body)
            observation["received_bytes"] = len(self.body)
            if change is not None:
                change(source, path)

        with (
            patch.object(
                study, "investigation_contact_contract", return_value=(self.contract, self.sources)
            ),
            patch.object(study.pmc, "require_source", side_effect=guard) as checked,
            patch.object(study.subprocess, "run") as tracked,
            patch.object(study.subprocess, "check_output", return_value="b" * 40),
            patch.object(
                study.acq, "download", side_effect=original_download if real_download else download
            ),
        ):
            code = study.main(
                [
                    "--source-revision",
                    REVISION,
                    "--batch",
                    slot,
                    "--receipt",
                    str(self.output),
                    "--investigation-contact-diagnostics",
                ]
            )
        report = json.loads(self.output.read_bytes())
        return code, report, checked, tracked, requests

    def assert_safe(self, report):
        self.assertNotIn(CONTACT, json.dumps(report))
        self.assertNotIn(LABEL, json.dumps(report))
        for source in self.sources.values():
            self.assertNotIn(source.url, json.dumps(report))
        for flag in (
            "contact_role_identity_reviewed",
            "participant_information_assessed",
            "notice_terms_reviewed",
            "disclosure_approved",
            "publication",
            "scientific_admission",
            "complete_dataset_backup",
            "raw_retained",
        ):
            self.assertFalse(report[flag])
        self.assertEqual(report["new_byte_credit"], 0)

    def test_each_fixed_job_records_the_reason_without_clearing_its_incomplete_parser(self):
        for slot in ("r36", "r153"):
            with self.subTest(slot=slot):
                self.output.unlink(missing_ok=True)
                code, report, checked, tracked, requests = self.receive(slot)
                self.assertEqual(code, 0)
                self.assertEqual(report["status"], "diagnostic_received")
                self.assertTrue(report["bytes_verified"])
                self.assertTrue(report["diagnostic_received"])
                self.assertFalse(report["contact_structure_complete"])
                self.assertEqual(report["administrative"], {"contact_review_incomplete": 1})
                self.assertEqual(report["diagnostics"]["reason"], "later_contact_heading")
                self.assertEqual(report["diagnostics"]["rows_seen"], 2)
                self.assertEqual(requests, [self.sources[slot].url])
                self.assertEqual(report["transferred_bytes"], len(self.body))
                self.assertEqual(report["file_bytes_at_cleanup"], len(self.body))
                self.assertTrue(report["temporary_originals_cleanup_complete"])
                self.assertEqual(report["source_bindings_before"], report["source_bindings_after"])
                self.assertEqual(len(report["source_bindings_before"]), 16)
                self.assertEqual(checked.call_count, 2)
                self.assertEqual(tracked.call_args.kwargs["timeout"], 30)
                self.assertFalse(list(self.parent.glob("investigation-diagnostic-*")))
                self.assert_safe(report)

    def test_only_the_missing_cell_stop_adds_a_separate_row_count(self):
        body = (
            f"\ufeffStudy Title\t{LABEL}\r\nStudy Person Last Name\tfirst\n"
            "Study Person First Name\n\n INVESTIGATION Person E-mail \t \t\n"
            f'Study Person Email\t\t"{CONTACT}\nsecond line"\n'
            "Investigation Person Phone\nOther\tStudy Person Email\n"
        ).encode()
        self.replace_body(body)
        code, report, _, _, requests = self.receive()
        self.assertEqual(code, 0)
        self.assertEqual(len(requests), 1)
        self.assertEqual(report["administrative"], {"contact_review_incomplete": 1})
        self.assertFalse(report["contact_structure_complete"])
        self.assertEqual(report["diagnostics"]["reason"], "isa_label_without_value_cell")
        self.assertEqual(report["diagnostics"]["rows_seen"], 3)
        self.assertFalse(report["diagnostics"]["scan_reached_eof"])
        self.assertEqual(
            report["isa_value_counts"],
            {
                "rows_seen": 8,
                "missing_cell_rows": 2,
                "blank_value_rows": 1,
                "populated_rows": 2,
                "scan_reached_eof": True,
                "reason": "eof",
            },
        )
        self.assertNotIn("Study Person", json.dumps(report))
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assert_safe(report)

    def test_unrelated_stop_does_not_run_a_second_pass(self):
        with patch.object(study, "isa_value_counts", side_effect=AssertionError) as count:
            code, report, _, _, _ = self.receive()
        self.assertEqual(code, 0)
        count.assert_not_called()
        self.assertNotIn("isa_value_counts", report)

    def test_recount_must_cover_the_strict_stop_even_if_it_reports_eof(self):
        self.replace_body(b"Study Title\texample\nStudy Person Email\n")
        for rows, missing in ((1, 1), (2, 0)):
            with self.subTest(rows=rows, missing=missing):
                self.output.unlink(missing_ok=True)
                counts = {"scan_reached_eof": True, "rows_seen": rows, "missing_cell_rows": missing}
                with patch.object(study, "isa_value_counts", return_value=counts):
                    code, report, _, _, _ = self.receive()
                self.assertEqual(code, 1)
                self.assertFalse(report["diagnostic_received"])
                self.assertFalse(report["contact_structure_complete"])
                self.assertTrue(report["temporary_originals_cleanup_complete"])
                self.assert_safe(report)

    def test_recount_deadline_preserves_primary_result_and_cleans_up(self):
        self.replace_body(b"Study Person Last Name\n")
        with patch.object(study, "isa_value_counts", side_effect=study.InvestigationDeadline):
            code, report, _, _, requests = self.receive()
        self.assertEqual(code, 1)
        self.assertEqual(len(requests), 1)
        self.assertEqual(report["failure_type"], "InvestigationDeadline")
        self.assertEqual(report["administrative"], {"contact_review_incomplete": 1})
        self.assertFalse(report["diagnostic_received"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assert_safe(report)

    def test_malformed_tail_keeps_the_strict_stop_and_blocks_full_scan_acceptance(self):
        self.replace_body(b'Study Person Email\n"unterminated')
        code, report, _, _, _ = self.receive()
        self.assertEqual(code, 1)
        self.assertFalse(report["diagnostic_received"])
        self.assertEqual(report["administrative"], {"contact_review_incomplete": 1})
        counts = report["isa_value_counts"]
        self.assertEqual(counts["reason"], "csv_parse_error")
        self.assertFalse(counts["scan_reached_eof"])
        self.assertEqual(counts["rows_seen"], 1)
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assert_safe(report)

    def test_complete_synthetic_structure_still_does_not_approve_people_or_notices(self):
        self.replace_body(b"Study Person First Name\t\nStudy Person Last Name\t\n")
        code, report, _, _, _ = self.receive()
        self.assertEqual(code, 0)
        self.assertTrue(report["contact_structure_complete"])
        self.assertEqual(
            report["administrative"], {"contact_fields": 2, "contact_fields_with_values": 0}
        )
        self.assertEqual(report["diagnostics"]["reason"], "complete_contact_structure")
        self.assert_safe(report)

    def test_incomplete_size_and_wrong_digest_never_reach_document_diagnostics(self):
        for body, failure in (
            (self.body[:-1], "StudySizeMismatch"),
            (b"x" * len(self.body), "StudyDigestMismatch"),
        ):
            with self.subTest(failure=failure):
                self.output.unlink(missing_ok=True)

                def changed(_source, path, *, replacement=body):
                    path.write_bytes(replacement)

                code, report, _, _, requests = self.receive(change=changed)
                self.assertEqual(code, 1)
                self.assertEqual(report["failure_type"], failure)
                self.assertFalse(report["bytes_verified"])
                self.assertFalse(report["diagnostic_received"])
                self.assertIsNone(report["diagnostics"])
                self.assertEqual(len(requests), 1)
                self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_current_main_failure_before_and_after_preserves_distinct_outcomes(self):
        for guard, request_count in (
            ([ValueError("before")], 0),
            ([None, ValueError("after")], 1),
        ):
            with self.subTest(request_count=request_count):
                self.output.unlink(missing_ok=True)
                code, report, _, _, requests = self.receive(guard=guard)
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), request_count)
                self.assertEqual(report["diagnostic_received"], bool(request_count))
                self.assertFalse(report["source_after_validated"])
                self.assertTrue(report["temporary_originals_cleanup_complete"])
                self.assert_safe(report)

    def test_a_changed_tracked_source_is_not_accepted_after_measurement(self):
        def changed(_source, _path):
            target = self.root / "scripts/bronze_study_check.py"
            target.write_bytes(target.read_bytes() + b"\n")

        code, report, _, _, _ = self.receive(change=changed)
        self.assertEqual(code, 1)
        self.assertTrue(report["bytes_verified"])
        self.assertTrue(report["diagnostic_received"])
        self.assertFalse(report["source_after_validated"])
        self.assertEqual(report["source_after_failure_type"], "ValueError")
        self.assertNotEqual(report["source_bindings_before"], report["source_bindings_after"])

    def test_no_other_recovery_slot_or_insufficient_space_can_request_an_original(self):
        code, report, _, _, requests = self.receive("r35")
        self.assertEqual(code, 1)
        self.assertFalse(requests)
        self.assertFalse(report["selection_validated"])
        self.output.unlink()
        with patch.object(study.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            code, report, _, _, requests = self.receive()
        self.assertEqual(code, 1)
        self.assertFalse(requests)
        self.assertTrue(report["selection_validated"])
        self.assertFalse(report["payloads_downloaded"])

    def test_actual_alarm_escapes_real_helper_retries_and_cleans_partial_bytes(self):
        handler = signal.getsignal(signal.SIGALRM)
        source = self.sources["r36"]

        class SlowResponse(io.BytesIO):
            def geturl(self):
                return source.url

            def getcode(self):
                return 200

            def read(self, size=-1):
                if self.tell():
                    time.sleep(1)
                return super().read(size)

        response = SlowResponse(self.body[:5])
        opener = SimpleNamespace(open=Mock(return_value=response))
        with (
            patch.dict(study.CONTACT_LIMITS, {"total_wall_seconds": 0.05}),
            patch.object(study.acq.urllib.request, "build_opener", return_value=opener),
        ):
            code, report, _, _, _ = self.receive(real_download=True)
        self.assertEqual(code, 1)
        self.assertEqual(opener.open.call_count, 1)
        self.assertEqual(report["failure_type"], "InvestigationDeadline")
        self.assertEqual(len(report["transfer_attempts"]), 1)
        self.assertEqual(report["transfer_attempts"][0]["received_bytes"], 5)
        self.assertEqual(report["file_bytes_at_cleanup"], 5)
        self.assertFalse(report["diagnostic_received"])
        self.assertTrue(report["payloads_downloaded"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assertTrue(response.closed)
        self.assertEqual(signal.getsignal(signal.SIGALRM), handler)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertFalse(list(self.parent.glob("investigation-diagnostic-*")))

    def test_real_transport_retry_restarts_without_range_and_counts_both_attempts(self):
        source = self.sources["r36"]

        class Response(io.BytesIO):
            def geturl(self):
                return source.url

            def getcode(self):
                return 200

        class InterruptedResponse(Response):
            def read(self, size=-1):
                if self.tell():
                    raise OSError("synthetic interrupted transfer")
                return super().read(size)

        first = InterruptedResponse(self.body[:5])
        second = Response(self.body)
        opener = SimpleNamespace(open=Mock(side_effect=[first, second]))
        with patch.object(study.acq.urllib.request, "build_opener", return_value=opener):
            code, report, _, _, _ = self.receive(real_download=True)
        self.assertEqual(code, 0)
        self.assertEqual(opener.open.call_count, 2)
        self.assertEqual([call.args[0] for call in opener.open.call_args_list], [source.url] * 2)
        self.assertEqual(
            [row["received_bytes"] for row in report["transfer_attempts"]], [5, len(self.body)]
        )
        self.assertEqual(report["transferred_bytes"], 5 + len(self.body))
        self.assertEqual(report["file_bytes_at_cleanup"], len(self.body))
        self.assertEqual(report["observation"]["sha256"], source.expected_sha256)
        self.assertTrue(first.closed)
        self.assertTrue(second.closed)
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assert_safe(report)

    def test_existing_article_and_zip_outer_deadlines_bypass_real_transport_retries(self):
        source = self.sources["r36"]
        original_handler = signal.getsignal(signal.SIGALRM)

        class SlowResponse(io.BytesIO):
            def geturl(self):
                return source.url

            def getcode(self):
                return 200

            def read(self, size=-1):
                if self.tell():
                    time.sleep(1)
                return super().read(size)

        cases = (
            (study.article_timeout, study.ArticleDeadline, "pmc-remaining-article-files"),
            (study.zip_member_timeout, study.ZipMemberDeadline, "public-study-check"),
        )
        for handler, expected, batch_id in cases:
            with self.subTest(batch=batch_id):
                target = self.parent / "interrupted-object"
                response = SlowResponse(self.body[:5])
                opener = SimpleNamespace(open=Mock(return_value=response))
                observations = []
                batch = study.acq.Batch(
                    batch_id,
                    "fixed-version",
                    study.CONTACT_CONTRACT,
                    study.CONTACT_CONTRACT_SHA256,
                    study.CONTACT_CONTRACT_SHA256,
                    (source,),
                    {"timeout_seconds": 60, "retries": 1},
                )
                self.assertTrue(issubclass(expected, RuntimeError))
                self.assertFalse(issubclass(expected, OSError))
                try:
                    signal.signal(signal.SIGALRM, handler)
                    signal.setitimer(signal.ITIMER_REAL, 0.05)
                    with (
                        patch.object(study.acq.urllib.request, "build_opener", return_value=opener),
                        self.assertRaises(expected),
                    ):
                        study.acq.download(source, target, batch, observations=observations)
                    self.assertEqual(opener.open.call_count, 1)
                    self.assertEqual(len(observations), 1)
                    self.assertEqual(observations[0]["received_bytes"], 5)
                    self.assertEqual(target.stat().st_size, 5)
                    self.assertTrue(response.closed)
                finally:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    signal.signal(signal.SIGALRM, original_handler)
                    target.unlink(missing_ok=True)
                self.assertFalse(target.exists())
                self.assertEqual(signal.getsignal(signal.SIGALRM), original_handler)
                self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))

    def test_existing_timer_is_left_untouched_and_prevents_requests(self):
        handler = signal.getsignal(signal.SIGALRM)
        signal.setitimer(signal.ITIMER_REAL, 5)
        try:
            code, report, _, _, requests = self.receive()
            self.assertEqual(code, 1)
            self.assertFalse(requests)
            self.assertFalse(report["source_before_validated"])
            self.assertGreater(signal.getitimer(signal.ITIMER_REAL)[0], 0)
            self.assertEqual(signal.getsignal(signal.SIGALRM), handler)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)

    def test_cleanup_failure_cannot_be_reported_as_received(self):
        with patch.object(study.shutil, "rmtree", side_effect=OSError("synthetic cleanup")):
            code, report, _, _, _ = self.receive()
        self.assertEqual(code, 1)
        self.assertTrue(report["diagnostic_received"])
        self.assertFalse(report["temporary_originals_cleanup_complete"])
        self.assertTrue(report["raw_retained"])
        self.assertNotIn("synthetic cleanup", json.dumps(report))

    def test_existing_receipt_is_not_overwritten(self):
        self.output.write_bytes(b"retained")
        with patch.object(study.acq, "download") as download:
            result = study.main(
                [
                    "--source-revision",
                    REVISION,
                    "--batch",
                    "r36",
                    "--receipt",
                    str(self.output),
                    "--investigation-contact-diagnostics",
                ]
            )
        self.assertEqual(result, 1)
        self.assertEqual(self.output.read_bytes(), b"retained")
        download.assert_not_called()

    def test_default_disabled_finite_selector_reuses_only_the_existing_study_job(self):
        text = (ROOT / study.pmc.WORKFLOW_PATH).read_text()
        workflow = yaml.safe_load(text)
        triggers = workflow.get("on") or workflow[True]
        inputs = triggers["workflow_dispatch"]["inputs"]
        field = inputs["inspect_investigation_contacts"]
        self.assertEqual(
            field,
            {
                "description": "Diagnose only the held r36 and r153 investigation TXT structures",
                "required": False,
                "type": "choice",
                "default": "disabled",
                "options": ["disabled", "all", "r36", "r153"],
            },
        )
        self.assertLessEqual(len(inputs), 25)
        self.assertNotIn("inspect_investigation_contacts", triggers["workflow_call"]["inputs"])
        jobs = workflow["jobs"]
        self.assertEqual(
            [name for name, job in jobs.items() if "inspect_investigation_contacts" in str(job)],
            ["public-study-check"],
        )
        job = text.split("\n  public-study-check:\n", 1)[1]
        for selection, value in (
            ("all", '["r36", "r153"]'),
            ("r36", '["r36"]'),
            ("r153", '["r153"]'),
        ):
            self.assertIn(
                f"inputs.inspect_investigation_contacts == '{selection}' && '{value}'", job
            )
        for value in (
            "max-parallel: 2",
            "fail-fast: false",
            "timeout-minutes: 55",
            "contents: read",
            "github.event_name == 'workflow_dispatch'",
            "github.ref == 'refs/heads/main'",
            'case "$INVESTIGATION_CONTACTS" in disabled|all|r36|r153)',
            "diagnostic_args=(--investigation-contact-diagnostics)",
            '"$ARTICLE_FILES" != "disabled" || "$ZIP_MEMBERS" != "disabled"',
            '"$VERIFY_STUDY" == "true" || "$RETRY_STUDY" == "true"',
            "path: ${{ runner.temp }}/study-receipt.json",
            "if: always()",
        ):
            self.assertIn(value, job)
        self.assertEqual(job.count("path:"), 1)
        self.assertNotIn("id-token:", job)
        self.assertNotIn("write", job)
