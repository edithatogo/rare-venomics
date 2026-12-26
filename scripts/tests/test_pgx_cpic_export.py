"""Invented static byte streams only. No database clients or provider requests."""

import gzip
import hashlib
import json
import subprocess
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

    def test_review_classifies_markers_without_copying_values(self):
        review = {}
        data = (
            b"CREATE VIEW sample AS SELECT a <@ b OR b @> a;\n"
            b"-- service@example.invalid\n-- stray @\n"
            b"COPY cpic.flyway_schema_history (id, installed_by) FROM stdin;\n"
            b"1\tpostgres\n2\tlocal-user\n3\t\\N\n4\t\n\\.\n"
            b"COPY cpic.publication (id, authors) FROM stdin;\n"
            b"1\tNo attribution value returned\n2\tdata@example.invalid\n\\.\n"
            b"COPY unused (id, installed_by) FROM stdin;\n"
            b"1\tlocal-user\n\\.\n"
        )
        sections = export.section_profile(data, review=review)
        self.assertEqual(sum(s["at_signs"] for s in sections), 1)
        self.assertEqual(
            review,
            dict(
                operator_pairs_outside_copy=2,
                email_like_lines_outside_copy=1,
                migration_actor_cells=2,
                standard_service_labels=1,
                publication_attribution_cells=2,
            ),
        )
        serialized = json.dumps([review, sections])
        for token in ("local-user", "No attribution", "example.invalid", "postgres"):
            self.assertNotIn(token, serialized)

    def test_review_does_not_guess_an_operator_inside_an_email_or_copy_row(self):
        review = {}
        export.section_profile(
            b"-- contact@example.invalid\nCOPY x (id) FROM stdin;\n<@ test @>\n\\.\n",
            review=review,
        )
        self.assertEqual(review["operator_pairs_outside_copy"], 0)
        self.assertEqual(review["email_like_lines_outside_copy"], 1)
        self.assertEqual(review["migration_actor_cells"], 0)

    def test_legacy_section_counts_unchanged_without_review(self):
        raw = b"COPY demo (owner) FROM stdin;\nactor\n\\N\n\\.\n"
        old = export.section_profile(raw)
        self.assertEqual(old[0]["populated_administrative_cells"], 1)
        self.assertEqual(old, export.section_profile(raw, review={}))

    @unittest.skipUnless(sys.platform == "linux", "The hosted workflow runs on Linux")
    def test_workflow_requires_all_five_bounded_counts_before_upload(self):
        workflow = Path(__file__).resolve().parents[2] / ".github/workflows/t06-cpic-source.yml"
        expression = (
            workflow.read_text()
            .split("""--arg etag "$etag" '""")[1]
            .split("""' "$work/summary.json" """)[0]
        )
        variables = [
            s for k in ("revision", "sha", "pin", "version", "etag") for s in ("--arg", k, k)
        ]
        counts = dict(
            operator_pairs_outside_copy=5,
            email_like_lines_outside_copy=0,
            migration_actor_cells=86,
            standard_service_labels=2,
            publication_attribution_cells=1155,
        )
        base = dict(
            schema_version=2,
            sha256="sha",
            status="observed_pending_review",
            publication=False,
            sql_executed=False,
            scientific_admission=False,
            copy_sections=24,
            sections=[{}] * 24,
            at_signs=5,
            at_signs_outside_copy=5,
        )

        def check(**changes):
            return subprocess.run(
                ["jq", "-e", *variables, expression],
                input=json.dumps({**base, **changes}),
                capture_output=True,
                text=True,
                check=False,
            )

        accepted = check(administrative_indicators=counts)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        self.assertEqual(json.loads(accepted.stdout)["administrative_indicators"], counts)
        self.assertNotEqual(check().returncode, 0)
        for wrong in (
            {},
            {**counts, "extra": "value"},
            {**counts, "standard_service_labels": 87},
            {**counts, "migration_actor_cells": False},
            {**counts, "operator_pairs_outside_copy": 6},
            {**counts, "email_like_lines_outside_copy": -1},
            {**counts, "email_like_lines_outside_copy": 1},
            {**counts, "migration_actor_cells": 3.5},
            {**counts, "publication_attribution_cells": 1156},
        ):
            with self.subTest(wrong=wrong):
                result = check(administrative_indicators=wrong)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout)
        for key in ("publication", "scientific_admission", "sql_executed"):
            self.assertNotEqual(
                check(administrative_indicators=counts, **{key: True}).returncode, 0
            )
