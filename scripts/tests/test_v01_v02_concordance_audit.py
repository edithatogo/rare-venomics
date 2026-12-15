"""Unit tests for offline V01/V02 cross-source concordance auditor."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import v01_v02_concordance_audit as mod  # noqa: E402


class NormalizationTests(unittest.TestCase):
    """Test key, year, month, and category normalization helpers."""

    def test_normalize_record_key_valid_and_invalid(self) -> None:
        self.assertEqual(mod.normalize_record_key("  CS-001  ", field_name="k"), "CS-001")
        for bad in ("", "   ", 123, None):
            with self.assertRaises(ValueError):
                mod.normalize_record_key(bad, field_name="k")

    def test_normalize_year_valid_and_invalid(self) -> None:
        self.assertEqual(mod.normalize_year(2017), 2017)
        self.assertEqual(mod.normalize_year(" 2018 "), 2018)
        for bad in (True, False, 1799, 2101, "1799", "2101", "17", "abcd", None):
            with self.assertRaises(ValueError):
                mod.normalize_year(bad)

    def test_normalize_month_valid_and_invalid(self) -> None:
        self.assertEqual(mod.normalize_month(1), 1)
        self.assertEqual(mod.normalize_month(12), 12)
        self.assertEqual(mod.normalize_month("01"), 1)
        self.assertEqual(mod.normalize_month("October"), 10)
        self.assertEqual(mod.normalize_month("  nov "), 11)
        for bad in (True, 0, 13, "13", "Smarch", None):
            with self.assertRaises(ValueError):
                mod.normalize_month(bad)

    def test_normalize_category_strict_and_basis_of_record(self) -> None:
        self.assertEqual(mod.normalize_category("Sting"), "sting")
        self.assertEqual(mod.normalize_category("specimen"), "specimen")
        self.assertEqual(mod.normalize_category("salp"), "salp")
        self.assertEqual(
            mod.normalize_category("HumanObservation", allow_basis_of_record=True),
            "sting",
        )
        self.assertEqual(
            mod.normalize_category("MaterialSample", allow_basis_of_record=True),
            "specimen",
        )
        with self.assertRaises(ValueError):
            mod.normalize_category("HumanObservation", allow_basis_of_record=False)
        for bad in (None, 42, "unknown_type"):
            with self.assertRaises(ValueError):
                mod.normalize_category(bad, allow_basis_of_record=True)


class DarwinCoreValidationTests(unittest.TestCase):
    """Test Darwin Core taxonomic completeness and vernacular rejection."""

    def _valid_dwc(self) -> dict[str, object]:
        return {
            "dwc:scientificName": "Carukia barnesi",
            "dwc:taxonRank": "species",
            "dwc:eventDate": "2017-10-19",
            "dwc:countryCode": "AU",
        }

    def test_valid_species_and_subspecies_and_year_month_date(self) -> None:
        res = mod.validate_darwin_core_record(
            self._valid_dwc(),
            expected_year=2017,
            expected_month=10,
        )
        self.assertTrue(res["valid"])
        self.assertEqual(res["reasons"], [])

        sub = self._valid_dwc()
        sub["dwc:scientificName"] = "Chironex fleckeri australis"
        sub["dwc:taxonRank"] = "subspecies"
        sub["dwc:eventDate"] = "2020-02-29"
        res_sub = mod.validate_darwin_core_record(sub, expected_year=2020, expected_month=2)
        self.assertTrue(res_sub["valid"])

        ym_only = self._valid_dwc()
        ym_only["dwc:eventDate"] = "2017-10"
        res_ym = mod.validate_darwin_core_record(ym_only, expected_year=2017, expected_month=10)
        self.assertTrue(res_ym["valid"])

    def test_missing_or_blank_fields_rejected(self) -> None:
        res = mod.validate_darwin_core_record({"dwc:scientificName": "   ", "dwc:taxonRank": 123})
        self.assertFalse(res["valid"])
        self.assertTrue(res["missing_field"])
        self.assertIn("missing_dwc:scientificName", res["reasons"])
        self.assertIn("missing_dwc:taxonRank", res["reasons"])
        self.assertIn("missing_dwc:eventDate", res["reasons"])
        self.assertIn("missing_dwc:countryCode", res["reasons"])

    def test_vernacular_and_open_nomenclature_rejected(self) -> None:
        for bad_name in (
            "Irukandji",
            "Irukandji jellyfish",
            "box jellyfish",
            "sea wasp",
            "Morbakka sp.",
            "Carukia cf. barnesi",
            "lowercase species",
            "Singleword",
        ):
            rec = self._valid_dwc()
            rec["dwc:scientificName"] = bad_name
            res = mod.validate_darwin_core_record(rec)
            self.assertFalse(res["valid"], msg=bad_name)
            self.assertTrue(res["vernacular_only"], msg=bad_name)

    def test_taxon_rank_validation(self) -> None:
        genus_rec = self._valid_dwc()
        genus_rec["dwc:taxonRank"] = "genus"
        res_genus = mod.validate_darwin_core_record(genus_rec)
        self.assertFalse(res_genus["valid"])
        self.assertTrue(res_genus["insufficient_taxon_rank"])
        self.assertIn("non_species_taxon_rank", res_genus["reasons"])

        unknown_rec = self._valid_dwc()
        unknown_rec["dwc:taxonRank"] = "morphotype"
        res_unk = mod.validate_darwin_core_record(unknown_rec)
        self.assertFalse(res_unk["valid"])
        self.assertTrue(res_unk["insufficient_taxon_rank"])
        self.assertIn("invalid_taxon_rank", res_unk["reasons"])

    def test_event_date_validation_and_consistency(self) -> None:
        bad_dates = (
            ("not-a-date", None, None),
            ("1750-05-01", None, None),
            ("2017-13-01", None, None),
            ("2017-02-29", None, None),
            ("2017-04-31", None, None),
            ("2017-10-19", 2018, 10),
            ("2017-10-19", 2017, 11),
        )
        for date_str, exp_y, exp_m in bad_dates:
            rec = self._valid_dwc()
            rec["dwc:eventDate"] = date_str
            res = mod.validate_darwin_core_record(
                rec,
                expected_year=exp_y,
                expected_month=exp_m,
            )
            self.assertFalse(res["valid"], msg=date_str)
            self.assertTrue(res["invalid_event_date"], msg=date_str)

    def test_country_code_validation(self) -> None:
        self.assertEqual(len(mod.ISO_3166_1_ALPHA2_CODES), 249)
        for bad_code in ("au", "AUS", "A1", "AA", "ZZ", "XA", "XZ", "QM", "QZ", "AB", "YY", "OO"):
            rec = self._valid_dwc()
            rec["dwc:countryCode"] = bad_code
            res = mod.validate_darwin_core_record(rec)
            self.assertFalse(res["valid"], msg=bad_code)
            self.assertTrue(res["invalid_country_code"], msg=bad_code)
        for good_code in ("AU", "US", "BR", "QA", "JP"):
            rec = self._valid_dwc()
            rec["dwc:countryCode"] = good_code
            res = mod.validate_darwin_core_record(rec)
            self.assertTrue(res["valid"], msg=good_code)


class GuardrailTests(unittest.TestCase):
    """Test fail-closed PII and toxin-safety guardrails."""

    def test_pii_field_and_value_patterns(self) -> None:
        payload = {
            "rows": (
                {
                    "Patient-Name": "Synthetic Placeholder",
                    "note": "Record has MRN-000123 and 42 Harbor Street, DOB: 1900-01-01",
                    "inline": "patient name: Synthetic Placeholder",
                },
            )
        }
        report = mod.scan_privacy_and_safety(payload)
        self.assertFalse(report["passed"])
        self.assertGreaterEqual(report["pii_violation_count"], 5)
        self.assertEqual(report["safety_violation_count"], 0)
        serialized = json.dumps(report)
        self.assertNotIn("Synthetic Placeholder", serialized)
        self.assertNotIn("MRN-000123", serialized)
        self.assertNotIn("42 Harbor Street", serialized)

    def test_safety_field_and_value_patterns(self) -> None:
        payload = {
            "entries": [
                {
                    "IC50": "10 nM",
                    "summary": (
                        "Claimed venom potency enhancement, receptor binding affinity, "
                        "and de novo toxin design with LD50 comparison."
                    ),
                }
            ]
        }
        report = mod.scan_privacy_and_safety(payload)
        self.assertFalse(report["passed"])
        self.assertEqual(report["pii_violation_count"], 0)
        rules = {item["rule"] for item in report["findings"]}
        self.assertIn("safety_forbidden_field", rules)
        self.assertIn("safety_potency_metric", rules)
        self.assertIn("safety_activity_claim", rules)
        self.assertIn("safety_binding_claim", rules)
        self.assertIn("safety_design_claim", rules)

    def test_combined_pii_and_safety_audit_fails_closed(self) -> None:
        fixtures = mod.build_synthetic_fixtures()
        clean = fixtures["clean_concordant_fixture"]
        pub_rows = [dict(r) for r in clean["pubmed_records"]]
        ea_rows = [dict(r) for r in clean["eatlas_records"]]
        cs_rows = [dict(r) for r in clean["csiro_records"]]
        ea_rows[0]["mrn"] = "MRN-000001"
        pub_rows[0]["ld50"] = "0.1 mg/kg"
        res = mod.audit_concordance(pub_rows, ea_rows, cs_rows)
        self.assertEqual(res["status"], "failed")
        self.assertEqual(res["disposition"], "held_pii_and_safety_violation")
        self.assertFalse(res["concordance_passed"])
        self.assertFalse(res["admits_real_cohorts"])
        self.assertFalse(res["promotes_v01"])
        self.assertFalse(res["promotes_v02"])
        self.assertIsNone(res["join_summary"])
        self.assertIsNone(res["darwin_core_summary"])

    def test_camelcase_and_compact_keys_blocked(self) -> None:
        payload = {
            "patientName": "Synthetic Placeholder",
            "dateOfBirth": "1900-01-01",
            "patientname": "Synthetic Placeholder",
            "dateofbirth": "1900-01-01",
            "patientDOB": "1900-01-01",
            "NHSNumber": "0000000000",
            "bindingAffinity": "10 nM",
            "bindingaffinity": "10 nM",
            "kdNm": "10",
            "basisOfRecord": "HumanObservation",
            "dwc:scientificName": "Carukia barnesi",
        }
        report = mod.scan_privacy_and_safety(payload)
        self.assertFalse(report["passed"])
        pii_paths = {
            item["path"]
            for item in report["findings"]
            if item["category"] == "pii" and item["rule"] == "pii_forbidden_field"
        }
        safety_paths = {
            item["path"]
            for item in report["findings"]
            if item["category"] == "safety" and item["rule"] == "safety_forbidden_field"
        }
        self.assertEqual(
            pii_paths,
            {"patientName", "dateOfBirth", "patientname", "dateofbirth", "patientDOB", "NHSNumber"},
        )
        self.assertEqual(safety_paths, {"bindingAffinity", "bindingaffinity", "kdNm"})

    def test_spaced_binding_comparators_and_safe_non_matches(self) -> None:
        for risky_text in (
            "Measured Kd = 10 nM in assay",
            "Observed Ki < 5 nM for fraction",
            "Reported Kd=10 nM",
            "Observed Ki <= 2 uM",
            "Threshold Kd > 50 nM",
            "Estimated delta G binding value",
        ):
            report = mod.scan_privacy_and_safety({"note": risky_text})
            self.assertFalse(report["passed"], msg=risky_text)
            rules = {item["rule"] for item in report["findings"]}
            self.assertIn("safety_binding_claim", rules, msg=risky_text)

        for benign_text in (
            "Apparent mass kDa = 15 on SDS-PAGE",
            "Count kid = 5 in metadata",
            "Record skid = 12 in log",
            "Carukia barnesi sting record AU",
        ):
            report = mod.scan_privacy_and_safety({"note": benign_text})
            self.assertTrue(report["passed"], msg=benign_text)


class ConcordanceJoinTests(unittest.TestCase):
    """Test 3-way join invariants, schema errors, and disposition precedence."""

    def test_empty_cohort_held(self) -> None:
        res = mod.audit_concordance([], [], [])
        self.assertEqual(res["status"], "failed")
        self.assertEqual(res["disposition"], "held_empty_cohort")
        self.assertFalse(res["concordance_passed"])
        assert res["join_summary"] is not None
        self.assertEqual(res["join_summary"]["total_unique_keys"], 0)
        assert res["darwin_core_summary"] is not None
        self.assertEqual(res["darwin_core_summary"]["completeness_rate"], 0.0)

    def test_csiro_category_fallback_and_missing_dwc_counter(self) -> None:
        pub = [{"record_key": "K1", "pmid": "12345", "category": "sting", "year": 2017, "month": 5}]
        ea = [{"CSIRO_ID": "K1", "EVENT_TYPE": "sting", "YEAR": 2017, "MONTH": "May"}]
        cs = [
            {
                "record_key": "K1",
                "category": "sting",
                "year": 2017,
                "month": 5,
                "dwc:scientificName": "Carukia barnesi",
                "dwc:taxonRank": "species",
                "dwc:eventDate": "2017-06-01",
                "dwc:countryCode": "",
            }
        ]
        res = mod.audit_concordance(pub, ea, cs)
        self.assertEqual(res["disposition"], "held_darwin_core_incomplete")
        assert res["darwin_core_summary"] is not None
        self.assertEqual(res["darwin_core_summary"]["missing_dwc_field_count"], 1)
        self.assertEqual(res["darwin_core_summary"]["invalid_event_date_count"], 1)

    def test_duplicate_and_malformed_ids_raise_value_error(self) -> None:
        pub_ok = [
            {"record_key": "K1", "pmid": "12345", "category": "sting", "year": 2017, "month": 5}
        ]
        ea_ok = [{"CSIRO_ID": "K1", "EVENT_TYPE": "sting", "YEAR": 2017, "MONTH": 5}]
        cs_ok = [
            {
                "record_key": "K1",
                "basisOfRecord": "HumanObservation",
                "year": 2017,
                "month": 5,
                "dwc:scientificName": "Carukia barnesi",
                "dwc:taxonRank": "species",
                "dwc:eventDate": "2017-05-01",
                "dwc:countryCode": "AU",
            }
        ]

        # Malformed PMID
        bad_pmid = [{**pub_ok[0], "pmid": "ABC"}]
        with self.assertRaises(ValueError):
            mod.audit_concordance(bad_pmid, ea_ok, cs_ok)

        # Duplicate PubMed record_key
        dup_pub_key = [pub_ok[0], {**pub_ok[0], "pmid": "67890"}]
        with self.assertRaises(ValueError):
            mod.audit_concordance(dup_pub_key, ea_ok, cs_ok)

        # Duplicate PubMed pmid
        dup_pub_pmid = [pub_ok[0], {**pub_ok[0], "record_key": "K2"}]
        with self.assertRaises(ValueError):
            mod.audit_concordance(dup_pub_pmid, ea_ok, cs_ok)

        # Duplicate eAtlas CSIRO_ID
        with self.assertRaises(ValueError):
            mod.audit_concordance(pub_ok, [ea_ok[0], ea_ok[0]], cs_ok)

        # Duplicate CSIRO record_key
        with self.assertRaises(ValueError):
            mod.audit_concordance(pub_ok, ea_ok, [cs_ok[0], cs_ok[0]])


class QualificationSuiteAndCliTests(unittest.TestCase):
    """Test synthetic qualification suite, README rendering, and CLI --output."""

    def test_qualification_suite_deterministic_and_non_promoting(self) -> None:
        first = mod.run_qualification_suite()
        second = mod.run_qualification_suite()
        self.assertEqual(first, second)
        self.assertTrue(first["all_checks_passed"])
        self.assertEqual(first["scenario_count"], 6)
        self.assertFalse(first["admits_real_cohorts"])
        self.assertFalse(first["promotes_v01"])
        self.assertFalse(first["promotes_v02"])

        clean = first["scenarios"]["clean_concordant_fixture"]["audit"]
        assert clean["join_summary"] is not None
        self.assertEqual(clean["join_summary"]["matched_keys_count"], 12)
        self.assertEqual(clean["join_summary"]["unmatched_keys_count"], 0)
        self.assertEqual(clean["join_summary"]["conflicting_keys_count"], 0)
        self.assertTrue(clean["join_summary"]["zero_discrepancy_invariant_held"])

        disc = first["scenarios"]["adversarial_discrepancy_injection"]["audit"]
        assert disc["join_summary"] is not None
        self.assertEqual(disc["join_summary"]["conflicting_keys_count"], 3)
        self.assertEqual(disc["join_summary"]["category_discrepancy_count"], 1)
        self.assertEqual(disc["join_summary"]["year_discrepancy_count"], 1)
        self.assertEqual(disc["join_summary"]["month_discrepancy_count"], 1)
        self.assertFalse(disc["join_summary"]["zero_discrepancy_invariant_held"])

        miss = first["scenarios"]["adversarial_missing_key_injection"]["audit"]
        assert miss["join_summary"] is not None
        self.assertEqual(miss["join_summary"]["unmatched_keys_count"], 3)
        self.assertEqual(miss["join_summary"]["missing_in_pubmed_count"], 1)
        self.assertEqual(miss["join_summary"]["missing_in_eatlas_count"], 1)
        self.assertEqual(miss["join_summary"]["missing_in_csiro_count"], 1)

        vern = first["scenarios"]["adversarial_vernacular_only_injection"]["audit"]
        assert vern["darwin_core_summary"] is not None
        self.assertEqual(vern["darwin_core_summary"]["vernacular_only_count"], 2)
        self.assertEqual(vern["darwin_core_summary"]["insufficient_taxon_rank_count"], 1)
        self.assertEqual(vern["darwin_core_summary"]["invalid_country_code_count"], 1)

    def test_invalid_base_revision_rejected(self) -> None:
        with self.assertRaises(ValueError):
            mod.run_qualification_suite(base_revision="not-a-sha")

    def test_render_readme_strict_markdown_rules(self) -> None:
        receipt = mod.run_qualification_suite()
        readme = mod.render_readme(receipt)
        self.assertTrue(readme.endswith("\n"))
        self.assertFalse(readme.endswith("\n\n"))
        lines = readme.splitlines()
        for idx, line in enumerate(lines, 1):
            self.assertLessEqual(len(line), 80, msg=f"line {idx} exceeds 80 chars: {line}")
            if line.startswith("#"):
                if idx > 1:
                    self.assertEqual(lines[idx - 2], "", msg=f"missing blank line before {idx}")
                if idx < len(lines):
                    self.assertEqual(lines[idx], "", msg=f"missing blank line after {idx}")

    def test_cli_stdout_and_file_outputs_and_symlink_refusal(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = mod.main([])
        self.assertEqual(code, 0)
        parsed = json.loads(buf.getvalue())
        self.assertTrue(parsed["all_checks_passed"])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_json = root / "nested" / "receipt.json"
            out_md = root / "nested" / "README.md"
            code_files = mod.main(
                ["--output", str(out_json), "--readme-output", str(out_md), "--seed", "20261215"]
            )
            self.assertEqual(code_files, 0)
            self.assertTrue(out_json.is_file())
            self.assertTrue(out_md.is_file())
            loaded = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(loaded["work_package_id"], mod.WORK_PACKAGE_ID)

            link_json = root / "link.json"
            link_json.symlink_to(out_json)
            with self.assertRaises(ValueError):
                mod.write_json_output(link_json, loaded)

            link_md = root / "link.md"
            link_md.symlink_to(out_md)
            with self.assertRaises(ValueError):
                mod.write_text_output(link_md, "hello\n")

    def test_cli_returns_nonzero_when_suite_fails(self) -> None:
        failed_receipt = mod.run_qualification_suite()
        failed_receipt["all_checks_passed"] = False
        with mock.patch.object(mod, "run_qualification_suite", return_value=failed_receipt):
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = mod.main([])
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
