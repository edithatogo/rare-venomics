"""Independent byte-level assertions for the invented SRS-01 corpus."""

import gzip
import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

from idat_conformance_cases import cases, write_corpus


class IdatCorpusTests(unittest.TestCase):
    def setUp(self):
        self.by_name = {case.name: case for case in cases()}

    def test_numeric_fixture_and_permuted_directory_decode_to_same_rows(self):
        expected = [(11, 0, 1, 0), (23, 32768, 256, 3), (41, 65535, 65535, 255)]
        for name in ("numeric.idat", "directory_permuted.idat", "numeric.idat.gz"):
            with self.subTest(name=name):
                case = self.by_name[name]
                raw = gzip.decompress(case.payload) if name.endswith(".gz") else case.payload
                magic, version, nfields = struct.unpack_from("<4sqi", raw)
                self.assertEqual((magic, version), (b"IDAT", 3))
                fields = dict(struct.unpack_from("<Hq", raw, 16 + 10 * i) for i in range(nfields))
                n = int.from_bytes(raw[fields[1000] : fields[1000] + 4], "little")
                rows = list(
                    zip(
                        struct.unpack_from(f"<{n}I", raw, fields[102]),
                        struct.unpack_from(f"<{n}H", raw, fields[104]),
                        struct.unpack_from(f"<{n}H", raw, fields[103]),
                        raw[fields[107] : fields[107] + n],
                        strict=True,
                    )
                )
                self.assertEqual(rows, expected)
                self.assertEqual(case.rows, tuple(expected))
                self.assertEqual(case.disposition, "accept_numeric")
        self.assertNotEqual(
            self.by_name["numeric.idat"].payload,
            self.by_name["directory_permuted.idat"].payload,
        )

    def test_metadata_length_boundaries_and_runinfo(self):
        for n in (127, 128, 255, 256):
            with self.subTest(n=n):
                case = self.by_name[f"metadata_{n}.idat"]
                raw = case.payload
                count = struct.unpack_from("<i", raw, 12)[0]
                fields = dict(struct.unpack_from("<Hq", raw, 16 + 10 * i) for i in range(count))
                offset = fields[402]
                prefix = bytes([n]) if n < 128 else bytes([(n % 128) + 128, n // 128])
                self.assertEqual(raw[offset : offset + len(prefix)], prefix)
                self.assertEqual(raw[offset + len(prefix) : offset + len(prefix) + n], b"A" * n)
                self.assertEqual(case.barcode, "A" * n)
                pos = fields[300]
                self.assertEqual(struct.unpack_from("<i", raw, pos)[0], 2)
                pos += 4
                actual = []
                for _ in range(2):
                    values = []
                    for _ in range(5):
                        length = raw[pos]
                        pos += 1
                        values.append(raw[pos : pos + length].decode("ascii"))
                        pos += length
                    actual.append(tuple(values))
                self.assertEqual(tuple(actual), case.run_info)

    def test_malformed_cases_are_not_labeled_as_measurements(self):
        names = {
            "bad_magic.idat",
            "short_header.idat",
            "version2.idat",
            "missing_sd.idat",
            "duplicate_mean.idat",
            "offset_negative.idat",
            "offset_past_eof.idat",
            "offset_into_header.idat",
            "overlap_fields.idat",
            "truncated_beads.idat",
            "zero_count.idat",
            "implausible_count.idat",
            "duplicate_address.idat",
        }
        held = {name for name, case in self.by_name.items() if case.disposition == "reject"}
        self.assertEqual(held, names)
        self.assertTrue(all(self.by_name[name].rows is None for name in held))
        self.assertTrue(all(self.by_name[name].reason for name in held))

    def test_negative_mutations_have_the_intended_wire_defects(self):
        def fields(name):
            raw = self.by_name[name].payload
            n = struct.unpack_from("<i", raw, 12)[0]
            return [struct.unpack_from("<Hq", raw, 16 + 10 * i) for i in range(n)]

        self.assertEqual(self.by_name["bad_magic.idat"].payload[:4], b"FAIL")
        self.assertEqual(len(self.by_name["short_header.idat"].payload), 12)
        self.assertEqual(struct.unpack_from("<q", self.by_name["version2.idat"].payload, 4)[0], 2)
        self.assertNotIn(103, dict(fields("missing_sd.idat")))
        self.assertEqual([code for code, _ in fields("duplicate_mean.idat")].count(104), 2)
        self.assertEqual(dict(fields("offset_negative.idat"))[1000], -1)
        self.assertGreater(
            dict(fields("offset_past_eof.idat"))[1000],
            len(self.by_name["offset_past_eof.idat"].payload),
        )
        self.assertEqual(dict(fields("offset_into_header.idat"))[1000], 4)
        overlapping = dict(fields("overlap_fields.idat"))
        self.assertEqual(overlapping[103], overlapping[104])
        truncated = self.by_name["truncated_beads.idat"].payload
        self.assertEqual(len(truncated) - dict(fields("truncated_beads.idat"))[107], 2)
        for name, n in (("zero_count.idat", 0), ("implausible_count.idat", 2147483647)):
            raw = self.by_name[name].payload
            self.assertEqual(struct.unpack_from("<i", raw, dict(fields(name))[1000])[0], n)
        raw = self.by_name["duplicate_address.idat"].payload
        self.assertEqual(
            struct.unpack_from("<3I", raw, dict(fields("duplicate_address.idat"))[102]),
            (11, 11, 41),
        )

    def test_pair_identity_is_separate_from_single_file_numeric_validity(self):
        green = self.by_name["pair_green.idat"]
        red = self.by_name["pair_red.idat"]
        reordered = self.by_name["pair_red_reordered.idat"]
        wrong = self.by_name["pair_red_wrong.idat"]
        self.assertEqual([r[0] for r in green.rows], [r[0] for r in red.rows])
        self.assertNotEqual([r[1] for r in green.rows], [r[1] for r in red.rows])
        self.assertEqual(sorted(r[0] for r in green.rows), sorted(r[0] for r in reordered.rows))
        self.assertNotEqual([r[0] for r in green.rows], [r[0] for r in reordered.rows])
        self.assertNotEqual(sorted(r[0] for r in green.rows), sorted(r[0] for r in wrong.rows))
        self.assertTrue(
            all(c.disposition == "accept_numeric" for c in (green, red, reordered, wrong))
        )

    def test_corpus_is_deterministic_manifest_bound_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            a = root / "a"
            b = root / "b"
            write_corpus(a)
            write_corpus(b)
            self.assertEqual(
                sorted(p.name for p in a.iterdir()), sorted(p.name for p in b.iterdir())
            )
            self.assertTrue(all(p.read_bytes() == (b / p.name).read_bytes() for p in a.iterdir()))
            manifest = json.loads((a / "manifest.json").read_text())
            self.assertFalse(manifest["scientific_admission"])
            self.assertEqual(len(manifest["cases"]), len(self.by_name))
            self.assertEqual(len({c["name"] for c in manifest["cases"]}), len(self.by_name))
            self.assertEqual(
                [p["expected"] for p in manifest["pairs"]], ["accept", "reject", "reject"]
            )
            for record in manifest["cases"]:
                raw = (a / record["name"]).read_bytes()
                self.assertEqual(record["bytes"], len(raw))
                self.assertEqual(record["sha256"], hashlib.sha256(raw).hexdigest())
            with self.assertRaises(FileExistsError):
                write_corpus(a)


if __name__ == "__main__":
    unittest.main()
