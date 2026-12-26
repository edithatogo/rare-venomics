"""Invented static byte streams only. No database clients or provider requests."""

import gzip
import hashlib
import json
import sys
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pgx_cpic_export as export

HEADER = b"-- PostgreSQL database dump\n"
DATA = b"CREATE TABLE placeholder ();\nCOPY placeholder FROM stdin;\nsynthetic@marker\n\\.\n"
FOOTER = b"-- PostgreSQL database dump complete\n"


def observe(raw: bytes):
    with patch.object(export, "COMPRESSED_BYTES", len(raw)):
        return export.inspect_export(raw)


class ExportMetadataTests(unittest.TestCase):
    def test_bound_exact_bytes_and_aggregate_only(self):
        content = HEADER + DATA + FOOTER
        raw = gzip.compress(content)
        self.assertEqual(
            observe(raw),
            {
                "schema_version": 1,
                "status": "observed_pending_review",
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "expanded_bytes": len(content),
                "expanded_sha256": hashlib.sha256(content).hexdigest(),
                "copy_sections": 1,
                "insert_markers": 0,
                "definition_markers": 1,
                "at_signs": 1,
                "publication": False,
                "scientific_admission": False,
                "sql_executed": False,
            },
        )
        self.assertNotIn("synthetic", json.dumps(observe(raw)))
        self.assertEqual(
            observe(gzip.compress(HEADER + b"INSERT INTO sample\n" + FOOTER))["insert_markers"], 1
        )

    def test_refuse_size_drift_crc_errors_and_concatenation(self):
        raw = gzip.compress(HEADER + DATA + FOOTER)
        with self.assertRaises(ValueError):
            export.inspect_export(raw)
        for bad in (raw[:-1], raw + b" ", raw * 2, raw[:-8] + bytes(8), b"plain text"):
            with self.subTest(size=len(bad)), self.assertRaises((ValueError, zlib.error)):
                observe(bad)
        with patch.object(export, "MAX_EXPANDED", 5), self.assertRaises(ValueError):
            observe(raw)

    def test_reject_missing_markers(self):
        for content in (DATA + FOOTER, HEADER + DATA, HEADER + FOOTER, HEADER + DATA[:-3] + FOOTER):
            with self.subTest(size=len(content)), self.assertRaises(ValueError):
                observe(gzip.compress(content))

    def test_pinned_profile_counts_no_values_and_no_sql(self):
        content = (
            HEADER
            + (
                b"CREATE TABLE example ();\n"
                b"COPY public.audit (author, note, counter) FROM stdin;\n"
                b"PRIVATE_EXAMPLE\tnoreply@example.invalid\t7\n"
                b"\\N\tabsent@example\t8\n\\.\n"
                b"COPY public.empty (id) FROM stdin;\n\\.\n"
                b"-- not in a data section @\n"
            )
            + FOOTER
        )
        archive = gzip.compress(content)
        with patch.object(export, "COMPRESSED_BYTES", len(archive)):
            with self.assertRaises(ValueError):
                export.inspect_export(archive, profile=True)
            with (
                patch.object(export, "COMPRESSED_SHA256", hashlib.sha256(archive).hexdigest()),
                patch.object(export, "EXPANDED_SHA256", hashlib.sha256(content).hexdigest()),
            ):
                report = export.inspect_export(archive, profile=True)
        self.assertEqual(report["at_signs_outside_copy"], 1)
        self.assertEqual(
            report["sections"][0],
            dict(
                table="public.audit",
                columns=3,
                rows=2,
                administrative_columns=1,
                populated_administrative_cells=1,
                at_signs=2,
                email_like_cells=1,
            ),
        )
        self.assertEqual(report["sections"][1]["rows"], 0)
        self.assertNotIn("PRIVATE_EXAMPLE", json.dumps(report))
        self.assertNotIn("noreply", json.dumps(report))
        self.assertNotIn("CREATE TABLE", json.dumps(report))
        self.assertFalse(report["publication"])
        self.assertFalse(report["sql_executed"])

    def test_profile_rejects_malformed_structure(self):
        section = b"COPY public.demo (id) FROM stdin;\n"
        valid = section + b"1\n\\.\n"
        for bad in (
            b"",
            b"\\.",
            section,
            valid * 2,
            section + b"1\t2\n\\.\n",
            section.replace(b"id", b"bad field"),
            section.replace(b"demo", b"bad relation"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                export.section_profile(bad)
