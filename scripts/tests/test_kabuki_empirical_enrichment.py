"""Invented exchanges qualify receiving, never an empirical scientific result."""

import contextlib
import copy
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
import kabuki_empirical_enrichment as empirical


class EmpiricalReceiving(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.private = self.root / "data/silver/inputs"
        self.private.mkdir(parents=True)
        self.output = self.root / "data/silver/enrichment"
        self.reference = self.root / "reactome.tsv"
        self.reference.write_bytes(b"invented public reference\n")
        self.identity = {
            "source_revision": "a" * 40, "source_tree": "b" * 40,
            "run_id": "123", "run_attempt": "1", "contract_sha256": "c" * 64,
        }
        self.enterContext(patch.dict(os.environ, {
            "KABUKI_EMPIRICAL_ENRICHMENT_ENABLED": "true",
        }))

    def complete_receipt(self):
        receipt = empirical.failure_receipt("guard", self.identity)
        receipt.update(status="completed", failure_stage=None)
        receipt["families"] = {
            family: {
                "status": "completed", "failure_stage": None,
                "native_receiver_match": True, "diagnostic_tail_parity": False,
                "tested_sets": 11, "empty_sets_retained": 2, "numeric_comparisons": 100,
                "diagnostic_errors": 1, "native_tail_mismatches": 2,
                "precise_tail_mismatches": 1, "diagnostic_bh_mismatches": 2,
                "diagnostic_decision_changes": 0,
            }
            for family in empirical.inputs.FAMILIES
        }
        return receipt

    def test_public_receipt_never_promotes_or_discloses_rows(self):
        receipt = self.complete_receipt()
        empirical.validate_public_receipt(receipt)
        for key in ("scientific_admission", "replacement", "production_adoption", "publication"):
            changed = copy.deepcopy(receipt)
            changed[key] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)
        for key, value in (("private_path", "restricted"), ("genes", ["invented"]),
                           ("stdout", "restricted")):
            changed = copy.deepcopy(receipt)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)
        for value in (True, -1, 1.5, "3"):
            changed = copy.deepcopy(receipt)
            changed["families"]["primary"]["tested_sets"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)

    def test_complete_families_and_explicit_failure_required(self):
        receipt = self.complete_receipt()
        for change in (
            lambda x: x["families"].pop("sensitivity"),
            lambda x: x.update(source_revision=None),
            lambda x: x.update(failure_stage="reference"),
            lambda x: x["families"]["primary"].update(native_receiver_match=False),
            lambda x: x["families"]["primary"].update(diagnostic_tail_parity="false"),
        ):
            changed = copy.deepcopy(receipt)
            change(changed)
            with self.assertRaises(ValueError):
                empirical.validate_public_receipt(changed)
        failed = empirical.failure_receipt("inputs", self.identity)
        empirical.validate_public_receipt(failed)
        failed["failure_stage"] = "private exception text"
        with self.assertRaises(ValueError):
            empirical.validate_public_receipt(failed)

    def test_guard_precedes_private_reads_and_child_processes(self):
        with patch.object(empirical.inputs, "execution_guard", side_effect=ValueError), \
             patch.object(empirical, "load_contract") as read, \
             patch.object(empirical, "run_private") as child:
            result = empirical.run(self.root, self.private, self.reference, self.output)
        self.assertEqual(result["failure_stage"], "guard")
        read.assert_not_called()
        child.assert_not_called()
        with patch.dict(os.environ, {"KABUKI_EMPIRICAL_ENRICHMENT_ENABLED": "false"}), \
             patch.object(empirical.inputs, "execution_guard", return_value={}), \
             patch.object(empirical, "load_contract") as read:
            result = empirical.run(self.root, self.private, self.reference, self.output)
        self.assertEqual(result["failure_stage"], "guard")
        read.assert_not_called()

    def test_cli_failure_does_not_echo_private_arguments(self):
        with contextlib.redirect_stdout(io.StringIO()) as output, \
             contextlib.redirect_stderr(io.StringIO()) as error:
            status = empirical.main(["--unknown", "invented-private-location"])
        self.assertEqual(status, 1)
        self.assertNotIn("invented-private", output.getvalue() + error.getvalue())
        empirical.validate_public_receipt(json.loads(output.getvalue()))


if __name__ == "__main__":
    unittest.main()
