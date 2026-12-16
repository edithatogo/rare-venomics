"""Comprehensive unit tests for scripts/v01_source_metadata_audit.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import v01_source_metadata_audit as audit  # noqa: E402


def _make_sha(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def _base_record(**overrides: Any) -> dict[str, Any]:
    record: dict[str, Any] = {
        "source_id": "V01-REC-001",
        "citation_key": "example2025",
        "title": "Synthetic Australian marine envenoming metadata record",
        "pub_year": 2025,
        "doi": "https://doi.org/10.1016/J.TOXICON.2025.000001",
        "pmid": "12345678",
        "pmcid": "pmc9876543",
        "rights_disposition": "public_metadata_only",
        "public_release_admitted": True,
        "clinical_inference_admitted": False,
        "claims_immutable_bytes": True,
        "byte_digest_sha256": _make_sha("V01-REC-001"),
    }
    record.update(overrides)
    return record


class TestIdentifierNormalizers(unittest.TestCase):
    """Test canonical DOI, PMID, PMCID, SHA-256, and pub_year validators."""

    def test_normalize_doi_valid_variants(self) -> None:
        self.assertEqual(
            audit.normalize_doi("https://doi.org/10.5694/J.1326-5377.1998.TB123443.X"),
            "10.5694/j.1326-5377.1998.tb123443.x",
        )
        self.assertEqual(
            audit.normalize_doi("http://dx.doi.org/10.1093/JAMIA/OCAG136"),
            "10.1093/jamia/ocag136",
        )
        self.assertEqual(
            audit.normalize_doi("  DOI:10.1371/journal.pntd.0013763  "),
            "10.1371/journal.pntd.0013763",
        )
        self.assertEqual(
            audit.normalize_doi("http://doi.org/10.1000/xyz-123"),
            "10.1000/xyz-123",
        )

    def test_normalize_doi_invalid_variants(self) -> None:
        invalid_cases: list[object] = [
            12345,
            "",
            "   ",
            "doi:",
            "https://doi.org/",
            "doi: 10.1000/abc",
            "10.1000/abc def",
            "11.1000/abc",
            "10.123/abc",
            "10.1000/",
            "not-a-doi",
        ]
        for case in invalid_cases:
            with self.assertRaises(ValueError, msg=f"expected failure for {case!r}"):
                audit.normalize_doi(case)

    def test_normalize_pmid(self) -> None:
        self.assertEqual(audit.normalize_pmid(9887916), "9887916")
        self.assertEqual(audit.normalize_pmid(" 12492390 "), "12492390")
        for bad in (True, False, 0, -42, 12.5, "", "0", "012345", "12 34", "PMID:1234"):
            with self.assertRaises(ValueError, msg=f"expected failure for {bad!r}"):
                audit.normalize_pmid(bad)

    def test_normalize_pmcid(self) -> None:
        self.assertEqual(audit.normalize_pmcid("pmc13630295"), "PMC13630295")
        self.assertEqual(audit.normalize_pmcid(" PMC9352007 "), "PMC9352007")
        for bad in (12345, "", "PMC", "PMC0", "PMC0123", "12345", "PMC 12345"):
            with self.assertRaises(ValueError, msg=f"expected failure for {bad!r}"):
                audit.normalize_pmcid(bad)

    def test_normalize_sha256(self) -> None:
        valid = _make_sha("digest-test")
        self.assertEqual(audit.normalize_sha256(f" {valid} "), valid)
        for bad in (123, "", valid.upper(), valid[:-1], "z" * 64):
            with self.assertRaises(ValueError, msg=f"expected failure for {bad!r}"):
                audit.normalize_sha256(bad)

    def test_normalize_pub_year(self) -> None:
        self.assertEqual(audit.normalize_pub_year(1998), 1998)
        self.assertEqual(audit.normalize_pub_year(" 2026 "), 2026)
        for bad in (True, 1799, 2101, "98", "abcd", None):
            with self.assertRaises(ValueError, msg=f"expected failure for {bad!r}"):
                audit.normalize_pub_year(bad)


class TestStrictJsonAndIO(unittest.TestCase):
    """Test strict JSON duplicate-key rejection and file utilities."""

    def test_parse_json_strict_accepts_unique_and_rejects_duplicate_keys(self) -> None:
        parsed = audit.parse_json_strict('{"a": 1, "b": {"c": 2}}')
        self.assertEqual(parsed["b"]["c"], 2)
        with self.assertRaisesRegex(ValueError, "duplicate JSON key: a"):
            audit.parse_json_strict('{"a": 1, "a": 2}')

    def test_load_write_and_sha256_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "sample.json"
            audit.write_json_canonical(target, {"k": "v"})
            raw = target.read_bytes()
            self.assertNotIn(b"\r", raw)
            self.assertTrue(raw.endswith(b"\n"))
            self.assertFalse(raw.endswith(b"\n\n"))
            self.assertEqual(audit.load_json_strict(target), {"k": "v"})
            self.assertEqual(audit.sha256_file(target), hashlib.sha256(raw).hexdigest())

            crlf_path = Path(tmp) / "crlf.txt"
            audit.write_text_utf8_lf(crlf_path, "line1\r\nline2\r\n\r\n")
            self.assertEqual(crlf_path.read_bytes(), b"line1\nline2\n")


class TestMetadataRecordAuditor(unittest.TestCase):
    """Test schema completeness, duplicates, retractions, rights, and non-promotion gates."""

    def test_clean_records_pass_with_invariants(self) -> None:
        res = audit.audit_metadata_records(
            [_base_record()],
            boundary_flags=audit.boundary_invariants(),
        )
        self.assertTrue(res["audit_passed"])
        self.assertEqual(res["disposition"], "qualified_v01_source_metadata")
        self.assertEqual(res["finding_count"], 0)
        self.assertFalse(res["promotes_v01_source_metadata"])
        self.assertFalse(res["promotes_v01_event_source_bytes"])
        self.assertFalse(res["admits_event_rows"])
        self.assertFalse(res["admits_clinical_inference"])
        self.assertEqual(res["normalized_identifier_counts"]["unique_dois"], 1)
        self.assertEqual(res["normalized_identifier_counts"]["unique_pmids"], 1)
        self.assertEqual(res["normalized_identifier_counts"]["unique_pmcids"], 1)
        self.assertEqual(res["normalized_identifier_counts"]["valid_sha256s"], 1)

    def test_missing_provenance_and_invalid_types(self) -> None:
        bad_record: dict[str, Any] = {
            "source_id": "  ",
            "citation_key": "",
            "title": None,
            "pub_year": None,
            "rights_disposition": "unknown_license_class",
            "public_release_admitted": "yes",
            "clinical_inference_admitted": 0,
            "is_retracted": "no",
            "retraction_status": "bogus_state",
            "claims_immutable_bytes": True,
        }
        res = audit.audit_metadata_records([bad_record])
        self.assertFalse(res["audit_passed"])
        self.assertEqual(res["disposition"], "held_invalid_identifier_or_schema")
        codes = {item["code"] for item in res["findings"]}
        self.assertTrue(
            {
                "missing_provenance_field",
                "invalid_rights_disposition",
                "invalid_boolean_flag",
                "invalid_retraction_status",
                "missing_claimed_sha256",
            }
            <= codes
        )

    def test_invalid_pub_year_and_duplicate_source_id(self) -> None:
        rec1 = _base_record(source_id="DUP-ID", pub_year="bad-year", doi="", pmid="", pmcid="")
        rec2 = _base_record(source_id="DUP-ID", doi="", pmid="", pmcid="")
        res = audit.audit_metadata_records([rec1, rec2])
        codes = {item["code"] for item in res["findings"]}
        self.assertIn("invalid_pub_year", codes)
        self.assertIn("duplicate_source_id", codes)
        self.assertEqual(res["disposition"], "held_identifier_conflict")

    def test_exact_duplicate_vs_conflicting_duplicate_ids(self) -> None:
        exact_a = _base_record(source_id="EX-1")
        exact_b = _base_record(source_id="EX-2")
        res_exact = audit.audit_metadata_records([exact_a, exact_b])
        exact_codes = {item["code"] for item in res_exact["findings"]}
        self.assertEqual(
            exact_codes,
            {"duplicate_doi", "duplicate_pmid", "duplicate_pmcid"},
        )
        self.assertEqual(res_exact["disposition"], "held_identifier_conflict")

        conf_a = _base_record(source_id="CF-1", title="Study Alpha", pub_year=2020)
        conf_b = _base_record(source_id="CF-2", title="Study Beta", pub_year=2024)
        res_conf = audit.audit_metadata_records([conf_a, conf_b])
        conf_codes = {item["code"] for item in res_conf["findings"]}
        self.assertEqual(
            conf_codes,
            {
                "conflicting_duplicate_doi",
                "conflicting_duplicate_pmid",
                "conflicting_duplicate_pmcid",
            },
        )
        self.assertEqual(res_conf["disposition"], "held_identifier_conflict")

        # Same title, year, and DOI but conflicting PMIDs must be flagged as conflicting
        xwalk_a = _base_record(source_id="XW-1", doi="10.1000/xwalk", pmid="123", pmcid="")
        xwalk_b = _base_record(source_id="XW-2", doi="10.1000/xwalk", pmid="456", pmcid="")
        res_xwalk = audit.audit_metadata_records([xwalk_a, xwalk_b])
        xwalk_codes = {item["code"] for item in res_xwalk["findings"]}
        self.assertIn("conflicting_duplicate_doi", xwalk_codes)
        self.assertEqual(res_xwalk["disposition"], "held_identifier_conflict")

    def test_retraction_rights_and_non_promotion_boundaries(self) -> None:
        # Retracted + public & clinical admission
        rec_ret = _base_record(
            source_id="RET-1",
            retraction_status="corrected",
            has_correction_hold=True,
            public_release_admitted=True,
            clinical_inference_admitted=True,
        )
        res_ret = audit.audit_metadata_records([rec_ret])
        self.assertEqual(res_ret["disposition"], "held_retraction_boundary_violation")
        ret_codes = {item["code"] for item in res_ret["findings"]}
        self.assertIn("retraction_public_admission_violation", ret_codes)
        self.assertIn("retraction_clinical_admission_violation", ret_codes)

        # Restricted rights + public & clinical admission
        rec_rights = _base_record(
            source_id="RTS-1",
            rights_disposition="private_held",
            private_only=True,
            public_release_admitted=True,
            clinical_inference_admitted=True,
        )
        res_rights = audit.audit_metadata_records([rec_rights])
        self.assertEqual(res_rights["disposition"], "held_rights_boundary_violation")
        rights_codes = {item["code"] for item in res_rights["findings"]}
        self.assertIn("rights_public_admission_violation", rights_codes)
        self.assertIn("rights_clinical_admission_violation", rights_codes)

        # Non-promotion violation at batch & record level
        rec_promo = _base_record(
            source_id="PRM-1",
            clinical_inference_admitted=True,
            promotes_v01_source_metadata=True,
        )
        res_promo = audit.audit_metadata_records(
            [rec_promo],
            boundary_flags={"admits_clinical_inference": True},
        )
        self.assertEqual(res_promo["disposition"], "held_non_promotion_violation")
        promo_codes = {item["code"] for item in res_promo["findings"]}
        self.assertIn("non_promotion_boundary_violation", promo_codes)
        self.assertIn("clinical_inference_boundary_violation", promo_codes)


class TestRepositoryAuditorAndControls(unittest.TestCase):
    """Test repo scanning on synthetic and real fixtures plus verification controls."""

    def test_missing_qualification_directory_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                audit.discover_v01_qualification_json_files(Path(tmp))

    def test_synthetic_repo_audit_detects_all_fault_classes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            qual = root / "research" / "qualification"
            qual.mkdir(parents=True)

            # Ignored prefix and excluded dir
            (qual / "t02-other.json").write_text('{"doi": "bad"}', encoding="utf-8")
            excl = qual / "v01-source-metadata-audit-2026-12-15"
            excl.mkdir()
            (excl / "ignored.json").write_text('{"doi": "bad"}', encoding="utf-8")

            # Non-json file and a directory ending with .json inside v01 subdir
            sub = qual / "v01-sub"
            sub.mkdir()
            (sub / "notes.txt").write_text("plain text", encoding="utf-8")
            (sub / "dir.json").mkdir()
            (sub / "dup-keys.json").write_text('{"a": 1, "a": 2}\n', encoding="utf-8")

            # Clean + faulty JSON in top-level v01 file
            (qual / "v01-faults.json").write_text(
                json.dumps(
                    {
                        "doi_count": 2,
                        "pmid_count": 2,
                        "pmcid_count": 2,
                        "sha256_verified": True,
                        "promotes_v01": True,
                        "pmids": ["12345", "0001"],
                        "records": [
                            "primitive-list-item",
                            {
                                "title": "First Title",
                                "pub_year": 2024,
                                "doi": "10.1000/conflict.1",
                                "pmid": "55555",
                                "pmcid": "PMC55555",
                                "sha256": _make_sha("ok"),
                            },
                            {
                                "title": "Bad Identifiers",
                                "doi": "bad doi",
                                "pmid": "0123",
                                "pmcid": "BADPMC",
                                "sha256": "NOT_A_SHA",
                            },
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            # Second file creating cross-file conflict under venomics-*
            vdir = qual / "venomics-conflict"
            vdir.mkdir()
            (vdir / "other.json").write_text(
                json.dumps(
                    {
                        "title": "Different Conflicting Title",
                        "year": 2025,
                        "doi": "https://doi.org/10.1000/CONFLICT.1",
                        "pmid": 55555,
                        "pmcid": "pmc55555",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            report = audit.audit_repository(root)
            self.assertFalse(report["audit_passed"])
            self.assertEqual(report["scanned_file_count"], 3)
            self.assertEqual(report["json_parse_or_duplicate_key_errors"], 1)
            ids = report["identifier_summary"]
            self.assertEqual(ids["invalid_dois"], 1)
            self.assertEqual(ids["invalid_pmids"], 2)
            self.assertEqual(ids["invalid_pmcids"], 1)
            self.assertEqual(ids["invalid_sha256s"], 1)
            self.assertEqual(ids["cross_file_bibliographic_conflicts"], 3)
            self.assertEqual(report["boundary_flag_summary"]["violations_count"], 1)
            codes = {item["code"] for item in report["findings"]}
            self.assertTrue(
                {
                    "json_parse_or_duplicate_key_error",
                    "repo_boundary_flag_violation",
                    "invalid_doi",
                    "invalid_pmid",
                    "invalid_pmcid",
                    "invalid_sha256",
                    "repo_conflicting_doi",
                    "repo_conflicting_pmid",
                    "repo_conflicting_pmcid",
                }
                <= codes
            )

    def test_repo_audit_flags_invalidly_typed_identifiers_and_boundary_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            qual = root / "research" / "qualification"
            qual.mkdir(parents=True)

            # Exact Codex P2 counterexample payload
            (qual / "v01-codex-typed.json").write_text(
                json.dumps(
                    {
                        "doi": 123,
                        "pmid": True,
                        "sha256": False,
                        "admits_clinical_inference": "true",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            report = audit.audit_repository(root)
            self.assertFalse(report["audit_passed"])
            self.assertEqual(report["finding_count"], 4)
            findings_by_field = {item["field"]: item["code"] for item in report["findings"]}
            self.assertEqual(
                findings_by_field,
                {
                    "doi": "invalid_doi",
                    "pmid": "invalid_pmid",
                    "sha256": "invalid_sha256",
                    "admits_clinical_inference": "invalid_repo_boundary_flag",
                },
            )
            self.assertEqual(report["identifier_summary"]["invalid_dois"], 1)
            self.assertEqual(report["identifier_summary"]["invalid_pmids"], 1)
            self.assertEqual(report["identifier_summary"]["invalid_sha256s"], 1)
            self.assertEqual(report["boundary_flag_summary"]["violations_count"], 1)

            # Additional invalid types: pmcid int, pmids non-list, boundary flags, *_sha256 map bad digest
            (qual / "v01-extra-typed.json").write_text(
                json.dumps(
                    {
                        "pmcid": 999,
                        "pmids": "12345",
                        "admits_event_rows": 1,
                        "public_release_admitted": "true",
                        "artifact_sha256": {
                            "ok.py": _make_sha("ok"),
                            "bad.py": False,
                        },
                        "matches_selected_sha256": True,
                        "download_sha256": 5,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            report2 = audit.audit_repository(root)
            self.assertFalse(report2["audit_passed"])
            extra_fields = {
                item["field"]: item["code"]
                for item in report2["findings"]
                if item["record_id"].endswith("v01-extra-typed.json")
            }
            self.assertEqual(
                extra_fields,
                {
                    "pmcid": "invalid_pmcid",
                    "pmids": "invalid_pmid",
                    "admits_event_rows": "invalid_repo_boundary_flag",
                    "public_release_admitted": "invalid_repo_boundary_flag",
                    "artifact_sha256.bad.py": "invalid_sha256",
                },
            )

        # Intentional None / empty optional identifiers must still pass cleanly
        with tempfile.TemporaryDirectory() as tmp_null:
            root_null = Path(tmp_null)
            qual_null = root_null / "research" / "qualification"
            qual_null.mkdir(parents=True)
            (qual_null / "v01-optional-nulls.json").write_text(
                json.dumps(
                    {
                        "doi": None,
                        "pmid": None,
                        "pmcid": "",
                        "sha256": None,
                        "pmids": None,
                        "source_pmcid": "PMC12345",
                        "admits_clinical_inference": False,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            null_report = audit.audit_repository(root_null)
            self.assertTrue(null_report["audit_passed"])
            self.assertEqual(null_report["finding_count"], 0)

    def test_repo_audit_detects_cross_identifier_bibliographic_conflicts(self) -> None:
        # Exact Codex P2 counterexample: identical title, year, DOI, different PMIDs
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            qual = root / "research" / "qualification"
            qual.mkdir(parents=True)
            (qual / "v01-rec-a.json").write_text(
                json.dumps(
                    {
                        "title": "Example Study",
                        "year": 2025,
                        "doi": "10.1000/example",
                        "pmid": "123",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (qual / "v01-rec-b.json").write_text(
                json.dumps(
                    {
                        "title": "Example Study",
                        "year": 2025,
                        "doi": "10.1000/example",
                        "pmid": "456",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            report = audit.audit_repository(root)
            self.assertFalse(report["audit_passed"])
            self.assertEqual(report["identifier_summary"]["cross_file_bibliographic_conflicts"], 1)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("repo_conflicting_doi", codes)

        # Same PMID linked to two distinct DOIs and PMCIDs, including title-less crosswalks
        with tempfile.TemporaryDirectory() as tmp2:
            root2 = Path(tmp2)
            qual2 = root2 / "research" / "qualification"
            qual2.mkdir(parents=True)
            (qual2 / "v01-pmid-a.json").write_text(
                json.dumps({"pmid": "777", "doi": "10.1000/one", "pmcid": "PMC111"}) + "\n",
                encoding="utf-8",
            )
            (qual2 / "v01-pmid-b.json").write_text(
                json.dumps({"pmid": 777, "doi": "10.1000/two", "pmcid": "PMC222"}) + "\n",
                encoding="utf-8",
            )
            report2 = audit.audit_repository(root2)
            self.assertFalse(report2["audit_passed"])
            codes2 = {item["code"] for item in report2["findings"]}
            self.assertIn("repo_conflicting_pmid", codes2)

        # Consistent repeated citations and optional secondary ID omission must pass
        with tempfile.TemporaryDirectory() as tmp3:
            root3 = Path(tmp3)
            qual3 = root3 / "research" / "qualification"
            qual3.mkdir(parents=True)
            (qual3 / "v01-consistent-a.json").write_text(
                json.dumps(
                    {
                        "title": "Consistent Study",
                        "year": 2024,
                        "doi": "https://doi.org/10.1000/CONSISTENT",
                        "pmid": "999",
                        "pmcid": "PMC999",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (qual3 / "v01-consistent-b.json").write_text(
                json.dumps(
                    {
                        "title": "Consistent Study",
                        "year": "2024",
                        "doi": "10.1000/consistent",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            report3 = audit.audit_repository(root3)
            self.assertTrue(report3["audit_passed"])
            self.assertEqual(report3["identifier_summary"]["cross_file_bibliographic_conflicts"], 0)

    def test_real_repository_audit_passes(self) -> None:
        report = audit.audit_repository(REPO_ROOT)
        self.assertTrue(report["audit_passed"])
        self.assertGreaterEqual(report["scanned_file_count"], 300)
        self.assertEqual(report["json_parse_or_duplicate_key_errors"], 0)
        self.assertEqual(report["finding_count"], 0)
        self.assertFalse(report["promotes_v01_source_metadata"])
        self.assertFalse(report["promotes_v01_event_source_bytes"])
        self.assertFalse(report["admits_event_rows"])
        self.assertFalse(report["admits_clinical_inference"])

    def test_verification_controls_all_pass(self) -> None:
        controls = audit.run_verification_controls()
        self.assertTrue(controls["all_controls_passed"])
        self.assertEqual(controls["control_count"], 8)
        self.assertEqual(controls["controls_passed_count"], 8)
        self.assertFalse(controls["promotes_v01_source_metadata"])
        self.assertFalse(controls["admits_clinical_inference"])


class TestMarkdownReviewAndCLI(unittest.TestCase):
    """Test Markdown rendering, review record generation, and CLI subcommands."""

    def _assert_md_lint_clean(self, markdown_text: str) -> None:
        self.assertNotIn("\r", markdown_text)
        self.assertTrue(markdown_text.endswith("\n"))
        self.assertFalse(markdown_text.endswith("\n\n"))
        lines = markdown_text.splitlines()
        for idx, line in enumerate(lines, 1):
            self.assertLessEqual(
                len(line),
                80,
                msg=f"MD013 line {idx} exceeds 80 chars ({len(line)}): {line!r}",
            )
            if line.startswith("#"):
                if idx > 1:
                    self.assertEqual(lines[idx - 2], "", msg=f"MD022 blank line before line {idx}")
                if idx < len(lines):
                    self.assertEqual(lines[idx], "", msg=f"MD022 blank line after line {idx}")
            if line.startswith("- "):
                if idx > 1 and not lines[idx - 2].startswith("- "):
                    self.assertEqual(lines[idx - 2], "", msg=f"MD032 blank line before line {idx}")
                if idx < len(lines) and not lines[idx].startswith("- "):
                    self.assertEqual(lines[idx], "", msg=f"MD032 blank line after line {idx}")
            if line.startswith("|"):
                if idx > 1 and not lines[idx - 2].startswith("|"):
                    self.assertEqual(lines[idx - 2], "", msg=f"MD058 blank line before line {idx}")
                if idx < len(lines) and not lines[idx].startswith("|"):
                    self.assertEqual(lines[idx], "", msg=f"MD058 blank line after line {idx}")

    def test_markdown_render_all_payload_modes(self) -> None:
        repo_payload = audit.audit_repository(REPO_ROOT)
        ctrl_payload = audit.run_verification_controls()
        qual_payload = audit.build_qualification_receipt(REPO_ROOT)
        for payload in (repo_payload, ctrl_payload, qual_payload):
            md = audit.render_markdown_report(payload)
            self._assert_md_lint_clean(md)

    def test_build_review_record_missing_file_raises(self) -> None:
        receipt = audit.build_qualification_receipt(REPO_ROOT)
        with self.assertRaises(FileNotFoundError):
            audit.build_review_record(
                REPO_ROOT,
                receipt=receipt,
                reviewed_rel_paths=["scripts/does_not_exist.py"],
            )

    def test_cli_subcommands_and_check_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts" / "tests").mkdir(parents=True)
            (root / "scripts" / "v01_source_metadata_audit.py").write_text(
                "# stub\n", encoding="utf-8"
            )
            (root / "scripts" / "tests" / "test_v01_source_metadata_audit.py").write_text(
                "# stub\n", encoding="utf-8"
            )
            qual = root / "research" / "qualification"
            qual.mkdir(parents=True)
            (qual / "v01-clean.json").write_text(
                json.dumps(
                    {
                        "title": "Clean Repo Record",
                        "pub_year": 2025,
                        "doi": "10.1000/clean.1",
                        "pmid": "98765",
                        "pmcid": "PMC98765",
                        "sha256": _make_sha("clean"),
                        "clinical_inference_admitted": False,
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            # audit-repo stdout & file outputs
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = audit.main(["audit-repo", "--repo-root", str(root), "--check"])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["audit_passed"])

            repo_json = root / "out" / "repo.json"
            repo_md = root / "out" / "repo.md"
            self.assertEqual(
                audit.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(root),
                        "--exclude-dir",
                        "custom-skip",
                        "--output-json",
                        str(repo_json),
                        "--output-md",
                        str(repo_md),
                    ]
                ),
                0,
            )
            self.assertTrue(repo_json.is_file())
            self.assertTrue(repo_md.is_file())

            # verify-controls stdout & file outputs & failure check
            buf_ctrl = io.StringIO()
            with contextlib.redirect_stdout(buf_ctrl):
                rc_ctrl = audit.main(["verify-controls", "--check"])
            self.assertEqual(rc_ctrl, 0)
            self.assertTrue(json.loads(buf_ctrl.getvalue())["all_controls_passed"])

            ctrl_json = root / "out" / "ctrl.json"
            ctrl_md = root / "out" / "ctrl.md"
            self.assertEqual(
                audit.main(
                    [
                        "verify-controls",
                        "--output-json",
                        str(ctrl_json),
                        "--output-md",
                        str(ctrl_md),
                    ]
                ),
                0,
            )
            self.assertTrue(ctrl_json.is_file())
            self.assertTrue(ctrl_md.is_file())

            with mock.patch.object(
                audit,
                "run_verification_controls",
                return_value={"all_controls_passed": False, "controls": {}},
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.main(["verify-controls", "--check"]), 1)

            # qualify bundle generation
            bundle_dir = (
                root / "research" / "qualification" / "v01-source-metadata-audit-2026-12-15"
            )
            self.assertEqual(
                audit.main(
                    [
                        "qualify",
                        "--repo-root",
                        str(root),
                        "--output-dir",
                        str(bundle_dir),
                        "--check",
                    ]
                ),
                0,
            )
            self.assertTrue((bundle_dir / "receipt.json").is_file())
            self.assertTrue((bundle_dir / "README.md").is_file())
            review_data = audit.load_json_strict(bundle_dir / "review.json")
            self.assertEqual(review_data["status"], "passed_offline_qualification")

            # qualify stdout mode with --output-review only (no --output-json/--output-md)
            standalone_review = root / "out" / "standalone-review.json"
            buf_qual = io.StringIO()
            with contextlib.redirect_stdout(buf_qual):
                self.assertEqual(
                    audit.main(
                        [
                            "qualify",
                            "--repo-root",
                            str(root),
                            "--output-review",
                            str(standalone_review),
                        ]
                    ),
                    0,
                )
            self.assertTrue(json.loads(buf_qual.getvalue())["all_checks_passed"])
            self.assertTrue(standalone_review.is_file())

            # qualify stdout mode with no --output-dir/--output-review (review_path is None)
            buf_qual_plain = io.StringIO()
            with contextlib.redirect_stdout(buf_qual_plain):
                self.assertEqual(
                    audit.main(["qualify", "--repo-root", str(root), "--check"]),
                    0,
                )
            self.assertTrue(json.loads(buf_qual_plain.getvalue())["all_checks_passed"])

            # Inject a repo error and verify --check returns 1 for audit-repo and qualify
            (qual / "v01-bad.json").write_text('{"doi": "not-valid"}\n', encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    audit.main(["audit-repo", "--repo-root", str(root), "--check"]),
                    1,
                )
            self.assertEqual(
                audit.main(
                    [
                        "qualify",
                        "--repo-root",
                        str(root),
                        "--output-dir",
                        str(bundle_dir),
                        "--check",
                    ]
                ),
                1,
            )
            failed_review = audit.load_json_strict(bundle_dir / "review.json")
            self.assertEqual(failed_review["status"], "failed_offline_qualification")

            # --help exits with 0
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    audit.main(["--help"])
            self.assertEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
