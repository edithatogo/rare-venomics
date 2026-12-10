"""Invented export-receiver invocation gates; arithmetic is a declared test double."""

import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import test_cohort_inference as fixtures


@unittest.skipUnless(
    sys.version_info[:3] == (3, 12, 16)
    and importlib.util.find_spec("numpy")
    and importlib.util.find_spec("scipy"),
    "requires the separate pinned independent review Python/NumPy/SciPy runtime",
)
class ExportInvocation(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.InferenceBoundary(methodName="runTest")
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        path = Path(__file__).resolve().parents[2] / (
            "research/qualification/receivers/kabuki-export-receiver-2026-12-10.py"
        )
        spec = importlib.util.spec_from_file_location("invented_export_receiver", path)
        assert spec is not None and spec.loader is not None
        self.receiver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.receiver)
        qualification = self.f.protocol / "invented-receiver-qualification.json"
        qualification.write_text(
            json.dumps(
                {
                    "scope": "invented_invocation_gate_not_arithmetic_qualification",
                    "independent_export_receiver_sha256": self.receiver.digest(path),
                }
            )
        )
        self.f.n1["qualification_path"] = str(qualification)
        self.f.n1["qualification_sha256"] = self.receiver.digest(qualification)
        self.f.rebind()
        self.assertEqual(
            self.f.run_inference()["status"], "completed_pending_independent_export_receiving"
        )
        self.native = self.f.out / "discovery"
        self.out = self.f.protocol / "independent-gate-test.json"
        self.audit = self.enterContext(
            patch.object(
                self.receiver,
                "audit",
                return_value={
                    "status": "passed",
                    "features": 16,
                    "samples": 12,
                    "families": {},
                    "scope": "invented_arithmetic_double_only",
                },
            )
        )

    def receive(self, **kwargs):
        kwargs.setdefault("admission_sha256", self.receiver.digest(self.f.admission))
        kwargs.setdefault("n1_sha256", self.receiver.digest(self.f.n1_path))
        return self.receiver.receive(self.f.admission, "discovery", self.native, self.out, **kwargs)

    def test_independently_expected_hashes_are_mandatory_and_exact(self):
        with self.assertRaises(TypeError):
            self.receiver.receive(self.f.admission, "discovery", self.native, self.out)
        for key in ("admission_sha256", "n1_sha256"):
            for value in ("", "ABC", "0" * 64):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.receive(**{key: value})
        self.audit.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_changed_valid_governing_records_cannot_replace_expected_hashes(self):
        admission_pin = self.receiver.digest(self.f.admission)
        n1_pin = self.receiver.digest(self.f.n1_path)
        second = self.f.protocol / "second-invented-review.txt"
        second.write_text("Another well-formed invented review.\n")
        self.f.a.update(review_path=str(second), review_sha256=self.receiver.digest(second))
        self.f.rebind()
        with self.assertRaisesRegex(ValueError, "expected"):
            self.receive(admission_sha256=admission_pin)
        self.f.n1["analysis_id"] = "other-valid-invented-analysis"
        self.f.rebind()
        with self.assertRaisesRegex(ValueError, "N1 changed"):
            self.receive(n1_sha256=n1_pin)
        self.audit.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_positive_bound_invocation_and_no_overwrite(self):
        result = self.receive()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(
            result["input_sha256"][str(self.f.admission)], self.receiver.digest(self.f.admission)
        )
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        self.audit.assert_called_once()
        with self.assertRaises(ValueError):
            self.receive()

    def test_changed_input_during_audit_cannot_be_accepted(self):
        def changed(*_):
            self.f.admission.write_bytes(self.f.admission.read_bytes() + b"\n")
            return {}

        self.audit.side_effect = changed
        with self.assertRaisesRegex(ValueError, "changed during execution"):
            self.receive()
        self.assertFalse(self.out.exists())

    def test_cli_requires_both_expected_hashes_before_receiving(self):
        args = [
            "receiver",
            "--admission",
            str(self.f.admission),
            "--role",
            "discovery",
            "--native-output",
            str(self.native),
            "--out",
            str(self.out),
        ]
        with patch.object(sys, "argv", args), self.assertRaises(SystemExit) as caught:
            self.receiver.main()
        self.assertEqual(caught.exception.code, 2)
        self.audit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
