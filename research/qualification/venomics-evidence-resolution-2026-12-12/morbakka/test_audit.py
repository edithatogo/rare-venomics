"""Falsification controls for bounded source identity and annotation checks."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import audit


class AuditControls(unittest.TestCase):
    def test_orientation_is_not_equality_or_plain_reversal(self):
        old = "aacgttga"
        expected = "tcaacgtt"
        self.assertEqual(audit.reverse_complement(old), expected)
        self.assertNotEqual(old, expected)
        self.assertNotEqual(old[::-1], expected)
        # Equal length and one changed base must not count as orientation identity.
        self.assertNotEqual(audit.reverse_complement(old), "acaacgtt")

    def test_ambiguous_empty_and_invalid_sequences_are_rejected(self):
        for value in ["", "acgn", "acgt-", "ACGT"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit.reverse_complement(value)

    def test_fuzzy_coordinate_orientation_is_preserved(self):
        self.assertEqual(audit.reversed_location("complement(95..757)", 2083), "1327..1989")
        self.assertEqual(audit.reversed_location("18..911", 1021), "complement(111..1004)")
        self.assertEqual(audit.reversed_location("complement(<2..1231)", 1568), "338..>1567")
        # The deposited new endpoint is one base beyond an orientation-only map.
        self.assertNotEqual(audit.reversed_location("complement(<2..1231)", 1568), "338..>1568")
        self.assertEqual(audit.reversed_location("1330..1566", 1568), "complement(3..239)")

    def test_unsupported_or_out_of_range_locations_fail_closed(self):
        for value in ["join(1..3,6..9)", "0..3", "2..11", "9..2", "complement(1..9", "1..9)"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit.location_parts(value, 10)

    def test_repeat_and_window_controls(self):
        # The exact four-base terminal inverted repeat is independently visible.
        # Full-CDS windows at starts2,3,4 have1,0,1 AT bases out of6.
        result = audit.terminal_and_window_audit("aagcccgctt", 4, 7, 6, 16.7)
        self.assertEqual(result["maximum_exact_terminal_inverted_repeat_bp"], 4)
        self.assertEqual(result["maximum_exact_terminal_direct_repeat_bp"], 0)
        self.assertEqual(result["windows_containing_complete_annotated_cds"], 3)
        self.assertEqual(result["full_cds_windows_matching_article_at_to_one_decimal"], 2)
        # Direct-repeat control cannot be relabelled as an inverted repeat.
        direct = audit.terminal_and_window_audit("aacgaacg", 3, 6, 4, 50.0)
        self.assertEqual(direct["maximum_exact_terminal_direct_repeat_bp"], 4)
        self.assertEqual(direct["maximum_exact_terminal_inverted_repeat_bp"], 0)
        for start, end, width in [(0, 3, 4), (2, 9, 4), (2, 3, 0), (2, 3, 11), (2, 8, 2)]:
            with self.subTest(bounds=(start, end, width)), self.assertRaises(ValueError):
                audit.terminal_and_window_audit("aacgaacg", start, end, width, 50.0)

    def test_changed_original_cannot_enter_replay(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            original = b"source fixture\n"
            manifest = {
                "sources": [
                    {"name": "source.txt", "bytes": len(original), "sha256": audit.digest(original)}
                ]
            }
            (directory / "sources.json").write_text(json.dumps(manifest))
            (directory / "source.txt").write_bytes(original)
            with patch.object(audit, "HERE", directory):
                self.assertEqual(audit.load_inputs(directory)["source.txt"], original)
                (directory / "source.txt").write_bytes(b"Source fixture\n")
                with self.assertRaisesRegex(ValueError, "source identity differs"):
                    audit.load_inputs(directory)


if __name__ == "__main__":
    unittest.main()
