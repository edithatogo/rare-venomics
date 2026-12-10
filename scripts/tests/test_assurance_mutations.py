"""The bounded fault-seeding runner must not count unavailable tests as killed faults."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qualify_assurance_mutations as qualification


class MutationAccounting(unittest.TestCase):
    def test_survivors_errors_skips_and_incomplete_runs_are_distinct(self):
        baseline = {"tests_run": 10, "failures": 0, "errors": 0, "skipped": 0}
        self.assertEqual(qualification.classify(baseline), "survived")
        self.assertEqual(qualification.classify({**baseline, "failures": 1}), "killed")
        for changed in (
            {"tests_run": 0},
            {"errors": 1},
            {"skipped": 1},
            {"failures": True},
            {"failures": -1},
        ):
            self.assertEqual(qualification.classify({**baseline, **changed}), "error")
        self.assertEqual(qualification.classify([]), "error")

    def test_unknown_or_drifted_mutation_is_not_executed(self):
        with self.assertRaises(ValueError):
            qualification.run_child("unknown")
        with patch.object(Path, "read_text", return_value=""), self.assertRaises(ValueError):
            qualification.run_child(qualification.MUTATIONS[0][0])

    def test_child_errors_timeouts_and_invalid_output_remain_errors(self):
        for process in (
            subprocess.CompletedProcess([], 1, b"", b"failure"),
            subprocess.CompletedProcess([], 0, b"invalid json", b""),
            subprocess.CompletedProcess([], 0, b"x" * 65537, b""),
        ):
            with patch.object(subprocess, "run", return_value=process):
                self.assertEqual(qualification.execute_child("baseline")["status"], "error")
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired([], 30)):
            self.assertEqual(qualification.execute_child("baseline")["status"], "error")

    def test_actual_child_baseline_and_fault_leave_production_bytes_unchanged(self):
        sources = [qualification.ROOT / path for path in qualification.TARGETS.values()]
        before = [qualification.digest(path) for path in sources]
        self.assertEqual(qualification.execute_child("baseline")["status"], "survived")
        result = qualification.execute_child("recovery-no-overwrite")
        self.assertEqual(result["status"], "killed", json.dumps(result))
        self.assertEqual(result["errors"], 0)
        self.assertEqual([qualification.digest(path) for path in sources], before)


if __name__ == "__main__":
    unittest.main()
