"""Offline typed diagnostics for the existing fixed iProX HEAD transport."""

from __future__ import annotations

import errno
import io
import json
import signal
import socket
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import proteomexchange_source_inventory as px
import test_proteomexchange_source_inventory as header_fixture

# Invented markers check that exception attributes never become public receipt text.
MARKER = "SYNTHETIC-TRANSPORT-DETAIL"
CONTACT = "transport-fixture@example.invalid"
PRIVATE_PATH = "/invented/private/transport-fixture.raw"
DETAIL = MARKER + " " + CONTACT + " " + PRIVATE_PATH


class UnprintableReason:
    def __str__(self):
        raise AssertionError("transport diagnostics must not stringify unknown reasons")

    def __repr__(self):
        raise AssertionError("transport diagnostics must not repr unknown reasons")


class UnreadBody(io.BytesIO):
    def read(self, *_args, **_kwargs):
        raise AssertionError("HEAD failure handling must not read the response body")


class IproxTransportDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "accession": "MS:1002846",
            "name": "Associated raw file URI",
            "value": px.IPROX_LOCATOR_PREFIX + MARKER + ".raw",
        }

    def fail_head(self, error, *, row=None):
        selected = self.row if row is None else row
        observation = px.iprox_header_observation(selected)
        opener = Mock()
        opener.open.side_effect = error
        with patch.object(px.urllib.request, "build_opener", return_value=opener) as builder:
            px.head_iprox_object(selected, observation)
        opener.open.assert_called_once()
        self.assertEqual(len(builder.call_args.args), 1)
        self.assertEqual(builder.call_args.kwargs, {})
        self.assertIsInstance(builder.call_args.args[0], px.acquisition.NoRedirect)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "HEAD")
        self.assertEqual(request.full_url, selected["value"])
        self.assertEqual(request.get_header("Accept-encoding"), "identity")
        self.assertEqual(
            opener.open.call_args.kwargs, {"timeout": px.IPROX_LIMITS["head_timeout_seconds"]}
        )
        self.assertEqual(observation["head_requests"], 1)
        self.assertEqual(observation["status"], "held")
        self.assertFalse(observation["raw_bytes_verified"])
        self.assertFalse(observation["original_body_read"])
        self.assertIsNone(observation["provider_declared_size_bytes"])
        self.assertIsNone(observation["provider_declared_checksum"])
        self.assertIsNone(observation["provider_declared_checksum_algorithm"])
        rendered = json.dumps(observation, allow_nan=False)
        for forbidden in (MARKER, CONTACT, PRIVATE_PATH, selected["value"], DETAIL):
            self.assertNotIn(forbidden, rendered)
        return observation

    def test_wrapped_dns_reason_retains_only_type_and_namespaced_numeric_code(self):
        reason = socket.gaierror(socket.EAI_NONAME, DETAIL)
        observation = self.fail_head(px.urllib.error.URLError(reason))
        self.assertEqual(observation["failure_type"], "URLError")
        self.assertIsNone(observation["head_http_status"])
        self.assertEqual(
            observation["transport_failure"],
            {"category": "dns", "code_namespace": "gai_errno", "code": socket.EAI_NONAME},
        )

    def test_wrapped_timeout_reason_does_not_parse_or_expose_its_text(self):
        observation = self.fail_head(px.urllib.error.URLError(TimeoutError(DETAIL)))
        self.assertEqual(
            observation["transport_failure"],
            {"category": "timeout", "code_namespace": None, "code": None},
        )
        self.assertEqual(observation["failure_type"], "URLError")

    def test_certificate_failure_is_distinct_from_other_tls_failure(self):
        cases = (
            (ssl.SSLCertVerificationError(1, DETAIL), "tls_certificate", 1),
            (ssl.SSLError(ssl.SSL_ERROR_EOF, DETAIL), "tls", int(ssl.SSL_ERROR_EOF)),
        )
        for reason, category, code in cases:
            with self.subTest(category=category):
                observation = self.fail_head(px.urllib.error.URLError(reason))
                self.assertEqual(
                    observation["transport_failure"],
                    {"category": category, "code_namespace": "ssl_errno", "code": code},
                )
                self.assertIs(type(observation["transport_failure"]["code"]), int)
                self.assertEqual(observation["failure_type"], "URLError")

    def test_wrapped_os_error_preserves_errno_without_filename_or_filename2(self):
        reason = OSError(errno.ECONNREFUSED, DETAIL, PRIVATE_PATH)
        reason.filename2 = PRIVATE_PATH + ".second"
        observation = self.fail_head(px.urllib.error.URLError(reason))
        self.assertEqual(
            observation["transport_failure"],
            {
                "category": "os_error",
                "code_namespace": "os_errno",
                "code": errno.ECONNREFUSED,
            },
        )

    def test_direct_os_timeout_has_the_same_bounded_projection(self):
        observation = self.fail_head(TimeoutError(errno.ETIMEDOUT, DETAIL))
        self.assertEqual(observation["failure_type"], "TimeoutError")
        self.assertEqual(
            observation["transport_failure"],
            {"category": "timeout", "code_namespace": "os_errno", "code": errno.ETIMEDOUT},
        )

    def test_string_reason_cannot_guess_dns_tls_or_errno_from_provider_text(self):
        reason = "CERTIFICATE_VERIFY_FAILED DNS errno=111 " + DETAIL
        observation = self.fail_head(px.urllib.error.URLError(reason))
        self.assertEqual(
            observation["transport_failure"],
            {"category": "unknown", "code_namespace": None, "code": None},
        )

    def test_unknown_reason_is_never_stringified_or_walked(self):
        reason = UnprintableReason()
        observation = self.fail_head(px.urllib.error.URLError(reason))
        self.assertEqual(
            observation["transport_failure"],
            {"category": "unknown", "code_namespace": None, "code": None},
        )

    def test_non_integer_or_unbounded_errno_cannot_enter_the_receipt(self):
        for number in (True, False, 8.0, "8", 2**31, -(2**31) - 1, 2**40, -(2**40), DETAIL, None):
            reason = OSError(DETAIL)
            reason.errno = number
            with self.subTest(kind=type(number).__name__):
                observation = self.fail_head(px.urllib.error.URLError(reason))
                self.assertEqual(
                    observation["transport_failure"],
                    {"category": "os_error", "code_namespace": None, "code": None},
                )

    def test_integer_errno_bounds_emit_only_plain_numeric_codes(self):
        for number in (-(2**31), 0, 2**31 - 1):
            reason = OSError(DETAIL)
            reason.errno = number
            with self.subTest(number=number):
                observation = self.fail_head(px.urllib.error.URLError(reason))
                self.assertEqual(
                    observation["transport_failure"],
                    {"category": "os_error", "code_namespace": "os_errno", "code": number},
                )
                self.assertIs(type(observation["transport_failure"]["code"]), int)

    def test_http_status_handling_stays_separate_and_closes_without_reading(self):
        for status in (301, 405, 503):
            body = UnreadBody(DETAIL.encode())
            error = px.urllib.error.HTTPError(self.row["value"], status, DETAIL, {}, body)
            with self.subTest(status=status):
                observation = self.fail_head(error)
                self.assertEqual(observation["head_http_status"], status)
                self.assertEqual(observation["failure_type"], "HTTPError")
                self.assertNotIn("transport_failure", observation)
                self.assertTrue(body.closed)

    def test_header_validation_failure_is_not_labelled_as_a_transport_failure(self):
        response = header_fixture.IproxHeadResponse(self.row["value"], [])
        opener = Mock(open=Mock(return_value=response))
        observation = px.iprox_header_observation(self.row)
        with patch.object(px.urllib.request, "build_opener", return_value=opener):
            px.head_iprox_object(self.row, observation)
        opener.open.assert_called_once()
        self.assertTrue(response.closed)
        self.assertEqual(observation["failure_type"], "ValueError")
        self.assertEqual(observation["status"], "held")
        self.assertNotIn("transport_failure", observation)

    def test_success_adds_no_diagnostic_and_keeps_the_old_search_oversize_hold(self):
        row = dict(self.row, accession="MS:1002849")
        response = header_fixture.IproxHeadResponse(row["value"], [("Content-Length", "100")])
        observation = px.iprox_header_observation(row)
        with patch.object(
            px.urllib.request, "build_opener", return_value=Mock(open=Mock(return_value=response))
        ):
            px.head_iprox_object(row, observation)
        self.assertEqual(observation["status"], "head_size_received")
        self.assertEqual(observation["provider_declared_size_bytes"], 100)
        self.assertTrue(observation["prior_display_oversize_hold"])
        self.assertTrue(observation["prior_display_size_conflict"])
        self.assertNotIn("transport_failure", observation)
        self.assertNotIn("failure_type", observation)
        self.assertFalse(observation["raw_bytes_verified"])
        self.assertFalse(observation["original_body_read"])
        self.assertTrue(response.closed)

    @unittest.skipUnless(hasattr(signal, "ITIMER_REAL"), "requires the hosted POSIX timer")
    def test_all_33_failures_keep_accounting_and_restore_the_existing_timer(self):
        value = header_fixture.iprox_fixture()
        metadata = px.canonical(value)
        receipt = {"source_identity": {"contract_sha256": "a" * 64}}
        original_handler = signal.getsignal(signal.SIGALRM)

        def download(source, target, batch, *, observations):
            self.assertEqual(source.url, px.IPROX_API_URL)
            self.assertEqual(batch.limits, px.IPROX_LIMITS)
            target.write_bytes(metadata)
            observations.append({"attempt": 1, "outcome": "synthetic_metadata_received"})

        opener = Mock()
        opener.open.side_effect = px.urllib.error.URLError(
            socket.gaierror(socket.EAI_NONAME, DETAIL)
        )
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.object(px.acquisition, "download", side_effect=download) as metadata_get,
            patch.object(px.urllib.request, "build_opener", return_value=opener),
        ):
            px.receive_iprox_headers(Path(temporary), receipt)
        metadata_get.assert_called_once()
        self.assertEqual(opener.open.call_count, 33)
        self.assertEqual(receipt["metadata_get_requests"], 1)
        self.assertEqual(receipt["head_requests"], 33)
        self.assertEqual(receipt["received_size_count"], 0)
        self.assertEqual(receipt["held_size_count"], 33)
        self.assertEqual(receipt["unattempted_file_count"], 0)
        self.assertEqual(receipt["known_declared_bytes_sum"], 0)
        self.assertIsNone(receipt["exact_declared_original_bytes"])
        self.assertTrue(all(row["failure_type"] == "URLError" for row in receipt["files"]))
        self.assertTrue(
            all(row["transport_failure"]["category"] == "dns" for row in receipt["files"])
        )
        self.assertTrue(all(row["original_body_read"] is False for row in receipt["files"]))
        self.assertTrue(all(row["raw_bytes_verified"] is False for row in receipt["files"]))
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM), original_handler)
        for forbidden in (MARKER, CONTACT, PRIVATE_PATH):
            self.assertNotIn(forbidden, json.dumps(receipt))

    @unittest.skipUnless(hasattr(signal, "ITIMER_REAL"), "requires the hosted POSIX timer")
    def test_single_result_consumer_preserves_the_new_hold_and_one_request(self):
        contract = px.load_iprox_pmc_result_contract(px.ROOT)
        row = contract["spec"]["selected_declaration"]
        observation = px.iprox_header_observation(row)
        observation["prior_display_oversize_hold"] = False
        receipt = {
            "metadata": {
                "status": "metadata_received",
                "project_metadata": {
                    "files": [{"file_id": px.IPROX_PMC_RESULT_FILE_ID, "category": "SEARCH"}]
                },
            },
            "result_head": observation,
        }
        original_handler = signal.getsignal(signal.SIGALRM)
        opener = Mock()
        opener.open.side_effect = px.urllib.error.URLError(ssl.SSLError(1, DETAIL))
        with patch.object(px.urllib.request, "build_opener", return_value=opener):
            px.receive_iprox_pmc_result_head(receipt, contract)
        opener.open.assert_called_once()
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "HEAD")
        self.assertEqual(request.full_url, px.IPROX_PMC_RESULT_URI)
        self.assertEqual(receipt["head_requests"], 1)
        self.assertFalse(receipt["result_head_size_received"])
        self.assertFalse(observation["prior_display_oversize_hold"])
        self.assertFalse(observation["original_body_read"])
        self.assertFalse(observation["raw_bytes_verified"])
        self.assertEqual(observation["transport_failure"]["category"], "tls")
        self.assertNotIn("prior_display_size_conflict", observation)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM), original_handler)
        self.assertTrue(contract["spec"]["raw_original_display_oversize_hold"])
        self.assertEqual(contract["spec"]["raw_original_head_requests"], 0)
        self.assertIsNone(contract["spec"]["ui_xml_original_locator"])
        for forbidden in (MARKER, CONTACT, PRIVATE_PATH, px.IPROX_PMC_RESULT_URI):
            self.assertNotIn(forbidden, json.dumps(receipt))


if __name__ == "__main__":
    unittest.main()
