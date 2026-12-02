"""Invented source records exercise the observed plate-layout contract."""

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import venomseq_design as design


def fixture():
    records = []
    for plate in (1, 2):
        for row in "ABCDEFGH":
            for column in range(1, 13):
                slot = ((column - 1) % 4) * 8 + "ABCDEFGH".index(row)
                treatment = str(slot + 1) if slot < 25 else "Water" if slot < 29 else "Untreated"
                sample = 9000000 + len(records)
                records.append(
                    f"^SAMPLE = GSM{sample}\n"
                    f"!Sample_title = V{plate}{row}{column:02d}\n"
                    "!Sample_organism_ch1 = Homo sapiens\n"
                    f"!Sample_characteristics_ch1 = venom treatment: {treatment}\n"
                    f"!Sample_characteristics_ch1 = time post-treatment: {(6, 24, 36)[(column - 1) // 4]}\n"
                    "!Sample_characteristics_ch1 = cell line: IMR-32\n"
                    "!Sample_contact_email = fixture.contact@example.invalid\n"
                )
    return records


class VenomSeqDesignTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "source.txt"
        self.raw = "\n".join(fixture()).encode()
        self.source.write_bytes(self.raw)

    def test_explicit_layout_and_order_independent_projection(self):
        rows = design.parse_design(self.raw)
        self.assertEqual(len(rows), 192)
        self.assertEqual(
            rows[0], {"assay_id": "V1A1", "plate": "V1", "time_h": 6, "treatment": "1"}
        )
        expected = {
            "V1B4": (6, "Water"),
            "V1E4": (6, "Water"),
            "V1F4": (6, "Untreated"),
            "V1H1": (6, "8"),
            "V1A2": (6, "9"),
            "V2A8": (24, "25"),
            "V2H12": (36, "Untreated"),
        }
        for row in rows:
            if row["assay_id"] in expected:
                self.assertEqual((row["time_h"], row["treatment"]), expected[row["assay_id"]])
        reversed_raw = "\n".join(reversed(fixture())).replace("\n", "\r\n").encode()
        self.assertEqual(design.parse_design(reversed_raw), rows)
        self.assertNotIn("fixture.contact", json.dumps(rows))
        self.assertEqual(design.canonical_assay("V2A01"), "V2A1")
        self.assertEqual(design.canonical_assay("V2A12"), "V2A12")
        for value in ("V3A1", "V1I1", "V1A00", "V1A13", " V1A1", "V1A001", "V1A1 "):
            with self.subTest(value=value), self.assertRaises(ValueError):
                design.canonical_assay(value)

    def test_missing_duplicate_and_conflicting_selected_fields(self):
        cases = (
            self.raw.replace(b"!Sample_title = V1A01\n", b"", 1),
            self.raw.replace(b"!Sample_title = V1A01", b"!Sample_title = V1A02", 1),
            self.raw.replace(b"GSM9000001", b"GSM9000000", 1),
            self.raw.replace(b"Homo sapiens", b"other context", 1),
            self.raw.replace(b"IMR-32", b"other context", 1),
            self.raw.replace(b"venom treatment: 1\n", b"venom treatment: 2\n", 1),
            self.raw.replace(b"time post-treatment: 6\n", b"time post-treatment: 24\n", 1),
            self.raw.replace(
                b"!Sample_title = V1A01\n", b"!Sample_title = V1A01\n!Sample_title = V1A01\n", 1
            ),
            self.raw.replace(
                b"cell line: IMR-32\n",
                b"cell line: IMR-32\n!Sample_characteristics_ch1 = cell line: IMR-32\n",
                1,
            ),
            b"\n".join(part.encode() for part in fixture()[:-1]),
            self.raw + fixture()[0].encode(),
            b"^SAMPLE = invalid\n",
            b"!Sample_title = V1A1\n",
            b"\xff",
        )
        for raw in cases:
            with self.subTest(prefix=raw[:20]), self.assertRaises(ValueError):
                design.parse_design(raw)

    def test_source_pin_output_identity_and_no_overwrite(self):
        output = self.root / "output"
        expected = hashlib.sha256(self.raw).hexdigest()
        with (
            patch.object(design, "SOURCE_BYTES", len(self.raw)),
            patch.object(design, "SOURCE_SHA256", expected),
        ):
            result = design.prepare(self.source, output)
            self.assertFalse(result["analysis_admitted"])
            self.assertFalse(result["n1_frozen"])
            self.assertEqual(result["assays"], 192)
            self.assertEqual(result["paired_comparisons"], 75)
            self.assertEqual(len(result["blocks"]), 6)
            self.assertEqual(
                result["design_sha256"],
                hashlib.sha256((output / "design.csv").read_bytes()).hexdigest(),
            )
            before = (output / "design.csv").read_bytes()
            with self.assertRaises(FileExistsError):
                design.prepare(self.source, output)
            self.assertEqual((output / "design.csv").read_bytes(), before)
            self.source.write_bytes(self.raw.replace(b"Water", b"wrong", 1))
            with self.assertRaises(ValueError):
                design.prepare(self.source, self.root / "wrong")
            self.assertFalse((self.root / "wrong").exists())

    def test_failed_new_output_is_removed_and_cli_status_is_honest(self):
        output = self.root / "output"
        with (
            patch.object(design, "SOURCE_BYTES", len(self.raw)),
            patch.object(design, "SOURCE_SHA256", hashlib.sha256(self.raw).hexdigest()),
            patch.object(
                sys,
                "argv",
                ["venomseq_design.py", "--metadata", str(self.source), "--output-dir", str(output)],
            ),
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(design.main(), 0)
            self.assertEqual(design.main(), 2)
            self.assertTrue((output / "receipt.json").exists())
            broken = self.root / "broken"
            with patch.object(Path, "write_bytes", side_effect=OSError("simulated write failure")):
                with self.assertRaises(OSError):
                    design.prepare(self.source, broken)
            self.assertFalse(broken.exists())
            self.source.unlink()
            self.assertEqual(design.main(), 2)

    def test_interrupted_receipt_write_removes_only_new_output(self):
        for error_type in (OSError, RuntimeError, KeyboardInterrupt, MemoryError):
            output = self.root / error_type.__name__
            failure = error_type("simulated receipt interruption")
            with (
                self.subTest(error_type=error_type.__name__),
                patch.object(design, "SOURCE_BYTES", len(self.raw)),
                patch.object(design, "SOURCE_SHA256", hashlib.sha256(self.raw).hexdigest()),
                patch.object(Path, "write_text", side_effect=failure),
            ):
                with self.assertRaises(error_type) as raised:
                    design.prepare(self.source, output)
                self.assertIs(raised.exception, failure)
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
