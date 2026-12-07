"""Check the bounded source-context projection without inferring physical identity."""

import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from venomics_dwc_context import project_context
from venomics_metadata import MAX_BYTES

ROOT = Path(__file__).resolve().parents[2]
PIN = "6b4b99816322f90523ddcf53356cdeff001b1e76828d02882965e1f5c2db1233"
SOURCE = ROOT / "research/catalogue/v02/2026-11-29/metadata.json"


class DarwinContext(unittest.TestCase):
    def setUp(self):
        self.raw = SOURCE.read_bytes()
        self.source = json.loads(self.raw)

    def reproject(self):
        raw = json.dumps(self.source).encode()
        return project_context(raw, hashlib.sha256(raw).hexdigest())

    def test_receives_existing_public_metadata_without_creating_physical_ids(self):
        result = project_context(self.raw, PIN)
        self.assertEqual(result["source_projection_sha256"], PIN)
        self.assertEqual(len(result["records"]), 8)
        self.assertFalse(result["analysis_admitted"])
        self.assertIsNone(result["independent_animal_count"])
        original = {row["biosample"]: row for row in self.source["biosamples"]}
        for row in result["records"]:
            sample = original[row["biosample"]]
            self.assertEqual(
                row["source_record"],
                "https://www.ncbi.nlm.nih.gov/biosample/" + row["biosample"],
            )
            self.assertEqual(row["taxon_context"]["scientificName"], sample["organism"])
            self.assertEqual(
                row["taxon_context"]["taxonID"],
                "https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id=" + sample["taxid"],
            )
            self.assertEqual(
                row["source_literals"],
                {k: sample[k] for k in ("tissue", "dev_stage", "sex", "specimen_voucher")},
            )
            self.assertNotIn("materialEntityID", row)
            self.assertNotIn("organismID", row)
            self.assertNotIn("occurrenceID", row)
            self.assertNotIn("eventID", row)
            self.assertNotIn("individualCount", row)
        self.assertEqual(
            result["unresolved_identity_fields"],
            ["materialEntityID", "organismID", "occurrenceID", "eventID"],
        )

    def test_source_hash_is_required(self):
        with self.assertRaises(ValueError):
            project_context(self.raw, "0" * 64)

    def test_invalid_size_and_json(self):
        for raw in (b"", b"x" * (MAX_BYTES + 1), b"{}", b'{"scope":1,"scope":2}'):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                project_context(raw, hashlib.sha256(raw).hexdigest())

    def test_scope_and_admission_must_match(self):
        for key, value in (
            ("schema_version", 2),
            ("schema_version", True),
            ("scope", "other"),
            ("analysis_admitted", True),
        ):
            old = self.source[key]
            self.source[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.reproject()
            self.source[key] = old

    def test_missing_extra_and_duplicate_accessions_hold(self):
        rows = self.source["biosamples"]
        for changed in (rows[:-1], rows + [rows[0]], rows[:-1] + [rows[0]]):
            self.source["biosamples"] = changed
            with self.assertRaises(ValueError):
                self.reproject()
        self.source["biosamples"] = rows
        rows[0]["biosample"] = "unselected"
        with self.assertRaises(ValueError):
            self.reproject()

    def test_conflicting_identity_or_status_rejected(self):
        row = self.source["biosamples"][0]
        for key, value in (
            ("taxid", "9606"),
            ("organism", "other"),
            ("bioproject", "PRJNA0"),
            ("record_status", "withdrawn"),
            ("access", "private"),
        ):
            old = row[key]
            row[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.reproject()
            row[key] = old

    def test_source_literal_must_exist_and_remain_text_or_null(self):
        row = self.source["biosamples"][0]
        row["tissue"] = 123
        with self.assertRaises(ValueError):
            self.reproject()
        row.pop("tissue")
        with self.assertRaises(ValueError):
            self.reproject()

    def test_unselected_fields_not_exported_and_order_deterministic(self):
        first = self.reproject()["records"]
        self.source["biosamples"].reverse()
        self.source["biosamples"][0]["unexpected"] = "synthetic-contact-canary"
        self.assertEqual(first, self.reproject()["records"])


if __name__ == "__main__":
    unittest.main()
