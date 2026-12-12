"""Boundary checks for the bounded GenBank identity receiver."""

import unittest

from qualify import genbank_projection

FIXTURE = b"""LOCUS       TEST                    4 bp    DNA     linear   INV 01-JAN-2000
DEFINITION  Morbakka virulenta chromosome 8 mitochondrion, complete sequence.
VERSION     TEST.1
  ORGANISM  Morbakka virulenta
                     /chromosome="8"
                     /specimen_voucher="invented-fixture"
                     /collection_date="01-Jan-2000"
ORIGIN
        1 acgt
//
"""


class SourceIdentityTests(unittest.TestCase):
    def test_exact_version_and_length(self):
        result = genbank_projection(FIXTURE, ["TEST.1"])
        self.assertEqual(result["TEST.1"]["length_bp"], 4)
        self.assertNotIn("sequence", result["TEST.1"])

    def test_wrong_version_rejected(self):
        with self.assertRaisesRegex(ValueError, "accession versions"):
            genbank_projection(FIXTURE, ["TEST.2"])

    def test_truncation_duplicate_and_length_mismatch_rejected(self):
        for bad in [FIXTURE[:-3], FIXTURE + FIXTURE, FIXTURE.replace(b"4 bp", b"5 bp")]:
            with self.subTest(case=bad):
                with self.assertRaises(ValueError):
                    genbank_projection(bad, ["TEST.1"])


if __name__ == "__main__":
    unittest.main()
