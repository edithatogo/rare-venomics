"""Unit tests for scripts/t01_multidisease_intake.py."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import t01_multidisease_intake as mod  # noqa: E402


class TestValidationFailClosed(unittest.TestCase):
    """Verify strict fail-closed validation on cohorts, assays, and crosswalks."""

    def test_cohort_validation_rejects_malformed_inputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one record"):
            mod.validate_cohort_records([])

        cohorts, _, _ = mod._build_clean_fixture()
        dup = [deepcopy(cohorts[0]), deepcopy(cohorts[0])]
        with self.assertRaisesRegex(ValueError, "duplicate cohort_id"):
            mod.validate_cohort_records(dup)

        bad_cases: list[tuple[str, object, str]] = [
            ("cohort_id", "   ", "non-empty string"),
            ("rights_clearance_ref", 123, "must be a string"),
            ("study_accession", "BAD123", "invalid study_accession"),
            ("disease_ontology_id", "DOID:1234", "invalid disease_ontology_id"),
            ("platform", "HM27", "unsupported platform"),
            ("tissue_compartment", "liver", "unsupported tissue_compartment"),
            ("genome_build", "hg18", "unsupported genome_build"),
            ("case_count", True, "integer >= 1"),
            ("case_count", 0, "integer >= 1"),
            ("control_count", -3, "integer >= 1"),
            ("data_rights_status", "unknown", "unsupported data_rights_status"),
            ("redistribution_status", "open", "unsupported redistribution_status"),
        ]
        for field, value, pattern in bad_cases:
            broken = deepcopy(cohorts[:1])
            broken[0][field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaisesRegex(ValueError, pattern):
                    mod.validate_cohort_records(broken)

        # Confirm ORPHA: and CUI: prefixes are accepted in cohort ontology IDs.
        valid_alt = deepcopy(cohorts[:2])
        valid_alt[0]["disease_ontology_id"] = "ORPHA:821"
        valid_alt[1]["disease_ontology_id"] = "CUI:C0796004"
        parsed = mod.validate_cohort_records(valid_alt)
        self.assertEqual(parsed[0].disease_ontology_id, "ORPHA:821")
        self.assertEqual(parsed[1].disease_ontology_id, "CUI:C0796004")

    def test_assay_validation_rejects_malformed_inputs(self) -> None:
        cohorts, assays, _ = mod._build_clean_fixture()
        valid_cids = frozenset(str(c["cohort_id"]) for c in cohorts)

        with self.assertRaisesRegex(ValueError, "at least one record"):
            mod.validate_assay_records([], valid_cids)

        dup_assay = [deepcopy(assays[0]), deepcopy(assays[0])]
        with self.assertRaisesRegex(ValueError, "duplicate assay_id"):
            mod.validate_assay_records(dup_assay, valid_cids)

        bad_geo = deepcopy(assays[:1])
        bad_geo[0]["geo_accession"] = "BAD_GSM"
        with self.assertRaisesRegex(ValueError, "invalid geo_accession"):
            mod.validate_assay_records(bad_geo, valid_cids)

        dup_geo = deepcopy(assays[:2])
        dup_geo[1]["geo_accession"] = dup_geo[0]["geo_accession"]
        with self.assertRaisesRegex(ValueError, "duplicate geo_accession"):
            mod.validate_assay_records(dup_geo, valid_cids)

        bad_cid = deepcopy(assays[:1])
        bad_cid[0]["cohort_id"] = "UNKNOWN_COHORT"
        with self.assertRaisesRegex(ValueError, "unknown cohort_id"):
            mod.validate_assay_records(bad_cid, valid_cids)

        bad_pool = deepcopy(assays[:1])
        bad_pool[0]["shared_control_pool_id"] = "   "
        with self.assertRaisesRegex(ValueError, "None or a non-empty string"):
            mod.validate_assay_records(bad_pool, valid_cids)

        bad_pool_type = deepcopy(assays[:1])
        bad_pool_type[0]["shared_control_pool_id"] = 42
        with self.assertRaisesRegex(ValueError, "None or a non-empty string"):
            mod.validate_assay_records(bad_pool_type, valid_cids)

        ok_pool = deepcopy(assays[:1])
        ok_pool[0]["shared_control_pool_id"] = "POOL_SINGLE"
        parsed = mod.validate_assay_records(ok_pool, valid_cids)
        self.assertEqual(parsed[0].shared_control_pool_id, "POOL_SINGLE")

    def test_crosswalk_validation_rejects_malformed_inputs(self) -> None:
        _, _, crosswalk = mod._build_clean_fixture()

        with self.assertRaisesRegex(ValueError, "at least one record"):
            mod.validate_crosswalk_records([])

        dup_row = [deepcopy(crosswalk[0]), deepcopy(crosswalk[0])]
        with self.assertRaisesRegex(ValueError, "duplicate row_id"):
            mod.validate_crosswalk_records(dup_row)

        bad_src = deepcopy(crosswalk[:1])
        bad_src[0]["source_id"] = "MONDO:0007843"
        with self.assertRaisesRegex(ValueError, "does not match product"):
            mod.validate_crosswalk_records(bad_src)

        bad_tgt = deepcopy(crosswalk[:1])
        bad_tgt[0]["target_id"] = "ORPHA:2322"
        with self.assertRaisesRegex(ValueError, "does not match product"):
            mod.validate_crosswalk_records(bad_tgt)

        bad_unmapped = deepcopy(crosswalk[:1])
        bad_unmapped[0]["mapping_predicate"] = "unmapped"
        with self.assertRaisesRegex(ValueError, "empty target_id"):
            mod.validate_crosswalk_records(bad_unmapped)

        bad_bool = deepcopy(crosswalk[:1])
        bad_bool[0]["disambiguation_required"] = "yes"
        with self.assertRaisesRegex(ValueError, "must be a boolean"):
            mod.validate_crosswalk_records(bad_bool)

        ok_unmapped = deepcopy(crosswalk[:1])
        ok_unmapped[0]["mapping_predicate"] = "unmapped"
        ok_unmapped[0]["target_id"] = ""
        parsed = mod.validate_crosswalk_records(ok_unmapped)
        self.assertEqual(parsed[0].target_id, "")


class TestOntologyCrosswalkQualification(unittest.TestCase):
    """Verify T01.08b versioned crosswalk qualification rules."""

    def test_crosswalk_defect_rules_and_unmapped_handling(self) -> None:
        _, _, raw_cw = mod._build_clean_fixture()
        orpha_sha = str(raw_cw[0]["release_sha256"])
        medgen_sha = str(raw_cw[4]["release_sha256"])

        # 1. Clean unmapped row (explicitly preserved, not added to qualified IDs).
        extra_rows: list[dict[str, object]] = [
            {
                "row_id": "CW_UNMAPPED_CLEAN",
                "source_product": "Orphadata",
                "source_id": "ORPHA:999999",
                "target_product": "MONDO",
                "target_id": "",
                "mapping_predicate": "unmapped",
                "cardinality": "1:1",
                "disambiguation_required": False,
                "disambiguation_rule": "",
                "release_version": "2026-07-01",
                "release_sha256": orpha_sha,
                "source_license": "CC-BY-4.0",
                "primary_assertion_source": "Orphadata_en_product1_XML",
                "is_obsolete": False,
                "replaced_by_id": "",
            },
            # 2. Defective unmapped row (empty target_id + missing provenance + unversioned).
            {
                "row_id": "CW_UNMAPPED_BAD",
                "source_product": "MedGen",
                "source_id": "CUI:C9999999",
                "target_product": "MONDO",
                "target_id": "",
                "mapping_predicate": "unmapped",
                "cardinality": "1:1",
                "disambiguation_required": True,
                "disambiguation_rule": "",
                "release_version": "latest",
                "release_sha256": "bad",
                "source_license": "",
                "primary_assertion_source": "",
                "is_obsolete": True,
                "replaced_by_id": "",
            },
            # 3. Ambiguous 1:N claiming exactMatch without rule.
            {
                "row_id": "CW_AMBIGUOUS_1N",
                "source_product": "Orphadata",
                "source_id": "ORPHA:555",
                "target_product": "MONDO",
                "target_id": "MONDO:0000555",
                "mapping_predicate": "exactMatch",
                "cardinality": "1:N",
                "disambiguation_required": False,
                "disambiguation_rule": "",
                "release_version": "2026-07-01",
                "release_sha256": orpha_sha,
                "source_license": "CC-BY-4.0",
                "primary_assertion_source": "Orphadata_en_product1_XML",
                "is_obsolete": False,
                "replaced_by_id": "",
            },
            # 4 & 5. Undeclared 1:N fanout under 1:1 cardinality.
            {
                "row_id": "CW_FANOUT_A",
                "source_product": "MedGen",
                "source_id": "CUI:C1111111",
                "target_product": "MONDO",
                "target_id": "MONDO:0000111",
                "mapping_predicate": "exactMatch",
                "cardinality": "1:1",
                "disambiguation_required": False,
                "disambiguation_rule": "",
                "release_version": "2026-08-01",
                "release_sha256": medgen_sha,
                "source_license": "NCBI_Public_Domain",
                "primary_assertion_source": "NCBI_MedGen_MGCONSO",
                "is_obsolete": False,
                "replaced_by_id": "",
            },
            {
                "row_id": "CW_FANOUT_B",
                "source_product": "MedGen",
                "source_id": "CUI:C1111111",
                "target_product": "MONDO",
                "target_id": "MONDO:0000222",
                "mapping_predicate": "exactMatch",
                "cardinality": "1:1",
                "disambiguation_required": False,
                "disambiguation_rule": "",
                "release_version": "2026-08-01",
                "release_sha256": medgen_sha,
                "source_license": "NCBI_Public_Domain",
                "primary_assertion_source": "NCBI_MedGen_MGCONSO",
                "is_obsolete": False,
                "replaced_by_id": "",
            },
        ]

        records = mod.validate_crosswalk_records(raw_cw + extra_rows)
        result = mod.qualify_ontology_crosswalk(records)
        self.assertFalse(result["crosswalk_qualified"])
        self.assertEqual(result["unmapped_row_count"], 2)
        self.assertEqual(result["unversioned_mapping_count"], 1)
        self.assertEqual(result["obsolete_row_count"], 2)
        self.assertEqual(result["disambiguated_1_to_n_count"], 2)
        self.assertNotIn("ORPHA:999999", result["qualified_ontology_ids"])
        self.assertIn("CUI:C9999999", result["unqualified_ontology_ids"])
        expected_codes = {
            "ambiguous_1_to_n_mapping",
            "inconsistent_1_to_1_disambiguation",
            "invalid_release_sha256",
            "missing_ontology_provenance",
            "undeclared_1_to_n_fanout",
            "unreplaced_obsolete_term",
            "unversioned_ontology_mapping",
        }
        self.assertTrue(expected_codes.issubset(set(result["defect_codes"])))

    def test_conflicting_ontology_release_sha256_fails_closed(self) -> None:
        raw_cohorts, raw_assays, raw_cw = mod._build_clean_fixture()
        for row in raw_cw:
            if row["row_id"] == "CW_ORPHA_SOTOS":
                row["release_sha256"] = "0" * 64

        res = mod.qualify_multidisease_intake(raw_cohorts, raw_assays, raw_cw)
        self.assertEqual(res["disposition"], "held_defects_detected")
        self.assertEqual(res["eligible_cohort_count"], 0)
        self.assertEqual(res["held_cohort_count"], 3)
        self.assertIn("conflicting_release_sha256", res["all_defect_codes"])

        cw_res = res["ontology_crosswalk_qualification"]
        self.assertFalse(cw_res["crosswalk_qualified"])
        self.assertEqual(cw_res["defect_codes"], ["conflicting_release_sha256"])
        flagged_rows = {
            item["row_id"]
            for item in cw_res["defects"]
            if item["code"] == "conflicting_release_sha256"
        }
        self.assertEqual(
            flagged_rows,
            {"CW_ORPHA_KABUKI_1", "CW_ORPHA_KABUKI_2", "CW_ORPHA_SOTOS", "CW_ORPHA_TBRS"},
        )
        self.assertEqual(cw_res["qualified_rows"], 2)

        # Distinct assertion sources for the same release version may carry distinct hashes.
        raw_cohorts_ok, raw_assays_ok, raw_cw_ok = mod._build_clean_fixture()
        for row in raw_cw_ok:
            if row["row_id"] == "CW_ORPHA_SOTOS":
                row["primary_assertion_source"] = "Orphadata_en_product4_XML"
                row["release_sha256"] = "0" * 64
        ok_res = mod.qualify_multidisease_intake(raw_cohorts_ok, raw_assays_ok, raw_cw_ok)
        self.assertEqual(ok_res["disposition"], "admission_eligible_synthetic")
        self.assertNotIn("conflicting_release_sha256", ok_res["all_defect_codes"])


class TestParticipantAssayAndIntakeQualification(unittest.TestCase):
    """Verify T01.01b and T01.02b deduplication, overlap, stratum, and intake gates."""

    def test_case_control_conflict_and_case_only_cross_study_overlap(self) -> None:
        raw_cohorts, raw_assays, _ = mod._build_clean_fixture()
        # Same participant assigned case and control inside SYN_KABUKI_HM450.
        raw_assays.append(
            {
                "assay_id": "SYN_KABUKI_HM450_ROLE_CONFLICT",
                "participant_id": "SYN_KABUKI_HM450_P_CASE_01",
                "geo_accession": "GSM9998001",
                "cohort_id": "SYN_KABUKI_HM450",
                "role": "control",
                "platform": "HM450",
                "tissue_compartment": "whole_blood",
                "genome_build": "GRCh38",
                "source_diagnosis": "Kabuki syndrome 1",
                "causal_mechanism": "KMT2D_LOF",
                "shared_control_pool_id": "SINGLE_COHORT_POOL",
            }
        )
        # Case participant shared across two cohorts (not a control -> no shared control pool).
        for row in raw_assays:
            if row["assay_id"] == "SYN_SOTOS_EPIC_CASE_A01":
                row["participant_id"] = "SYN_KABUKI_HM450_P_CASE_03"

        cohorts = mod.validate_cohort_records(raw_cohorts)
        assays = mod.validate_assay_records(raw_assays, frozenset(c.cohort_id for c in cohorts))
        mapping = mod.qualify_participant_assay_mapping(cohorts, assays)
        self.assertFalse(mapping["mapping_qualified"])
        self.assertIn("case_control_role_conflict", mapping["defect_codes"])
        self.assertIn("within_cohort_participant_duplication", mapping["defect_codes"])
        self.assertIn("cross_study_participant_overlap", mapping["defect_codes"])
        self.assertNotIn("shared_control_pool_overlap", mapping["defect_codes"])
        self.assertEqual(mapping["shared_control_pools"], [])
        self.assertTrue(mapping["disease_hpo_separated"])

    def test_homogeneous_strata_enforcement(self) -> None:
        raw_cohorts, raw_assays, _ = mod._build_clean_fixture()
        # Clean fixture has HM450, EPIC, EPICv2 across cohorts, all whole_blood.
        cohorts = mod.validate_cohort_records(raw_cohorts)
        assays = mod.validate_assay_records(raw_assays, frozenset(c.cohort_id for c in cohorts))
        mixed_plat = mod.qualify_participant_assay_mapping(
            cohorts, assays, require_homogeneous_strata=True
        )
        self.assertIn("cross_cohort_platform_mixing", mixed_plat["defect_codes"])
        self.assertNotIn("cross_cohort_tissue_mixing", mixed_plat["defect_codes"])

        # Change second cohort and its assays to saliva, unify platform to HM450.
        raw_cohorts_t, raw_assays_t, _ = mod._build_clean_fixture()
        for c in raw_cohorts_t:
            c["platform"] = "HM450"
            if c["cohort_id"] == "SYN_SOTOS_EPIC":
                c["tissue_compartment"] = "saliva"
        for a in raw_assays_t:
            a["platform"] = "HM450"
            if a["cohort_id"] == "SYN_SOTOS_EPIC":
                a["tissue_compartment"] = "saliva"
        cohorts_t = mod.validate_cohort_records(raw_cohorts_t)
        assays_t = mod.validate_assay_records(
            raw_assays_t, frozenset(c.cohort_id for c in cohorts_t)
        )
        mixed_tissue = mod.qualify_participant_assay_mapping(
            cohorts_t, assays_t, require_homogeneous_strata=True
        )
        self.assertNotIn("cross_cohort_platform_mixing", mixed_tissue["defect_codes"])
        self.assertIn("cross_cohort_tissue_mixing", mixed_tissue["defect_codes"])

        # Fully homogeneous cohorts pass require_homogeneous_strata=True.
        for c in raw_cohorts_t:
            c["tissue_compartment"] = "whole_blood"
        for a in raw_assays_t:
            a["tissue_compartment"] = "whole_blood"
        cohorts_ok = mod.validate_cohort_records(raw_cohorts_t)
        assays_ok = mod.validate_assay_records(
            raw_assays_t, frozenset(c.cohort_id for c in cohorts_ok)
        )
        homo_ok = mod.qualify_participant_assay_mapping(
            cohorts_ok, assays_ok, require_homogeneous_strata=True
        )
        self.assertTrue(homo_ok["mapping_qualified"])

    def test_arm_size_mismatch_and_unresolved_crosswalk(self) -> None:
        raw_cohorts, raw_assays, raw_cw = mod._build_clean_fixture()
        raw_cohorts[0]["case_count"] = 3  # < MIN_ARM_SIZE and != 6 observed cases
        raw_cohorts[2]["disease_ontology_id"] = "MONDO:0099999"  # absent from crosswalk

        res = mod.qualify_multidisease_intake(raw_cohorts, raw_assays, raw_cw)
        self.assertEqual(res["disposition"], "held_defects_detected")
        self.assertFalse(res["admits_real_cohorts"])
        self.assertFalse(res["promotes_t01"])
        self.assertIn("insufficient_arm_size", res["all_defect_codes"])
        self.assertIn("arm_count_mismatch", res["all_defect_codes"])
        self.assertIn("unresolved_disease_crosswalk", res["all_defect_codes"])
        self.assertEqual(res["eligible_cohort_count"], 1)
        self.assertEqual(res["held_cohort_count"], 2)

    def test_cross_cohort_overlap_propagates_to_implicated_cohorts_only(self) -> None:
        # 1. Shared control participant across Kabuki and Sotos holds only those two cohorts.
        raw_cohorts, raw_assays, raw_cw = mod._build_clean_fixture()
        for row in raw_assays:
            if row["assay_id"] == "SYN_SOTOS_EPIC_CTRL_A01":
                row["participant_id"] = "SYN_KABUKI_HM450_P_CTRL_01"

        res = mod.qualify_multidisease_intake(raw_cohorts, raw_assays, raw_cw)
        self.assertEqual(res["disposition"], "held_defects_detected")
        self.assertEqual(res["eligible_cohort_count"], 1)
        self.assertEqual(res["held_cohort_count"], 2)
        by_id = {item["cohort_id"]: item for item in res["cohort_decisions"]}
        self.assertEqual(by_id["SYN_KABUKI_HM450"]["disposition"], "held_defects_detected")
        self.assertEqual(
            by_id["SYN_KABUKI_HM450"]["defect_codes"],
            ["cross_study_participant_overlap", "shared_control_pool_overlap"],
        )
        self.assertEqual(by_id["SYN_SOTOS_EPIC"]["disposition"], "held_defects_detected")
        self.assertEqual(
            by_id["SYN_SOTOS_EPIC"]["defect_codes"],
            ["cross_study_participant_overlap", "shared_control_pool_overlap"],
        )
        self.assertEqual(by_id["SYN_TBRS_EPICV2"]["disposition"], "admission_eligible_synthetic")
        self.assertEqual(by_id["SYN_TBRS_EPICV2"]["defect_codes"], [])

        # 2. Shared control pool ID across Kabuki and TBRS holds only those two cohorts.
        raw_cohorts_p, raw_assays_p, raw_cw_p = mod._build_clean_fixture()
        for row in raw_assays_p:
            if row["assay_id"] in {"SYN_KABUKI_HM450_CTRL_A01", "SYN_TBRS_EPICV2_CTRL_A01"}:
                row["shared_control_pool_id"] = "POOL_CROSS_COHORT"

        res_p = mod.qualify_multidisease_intake(raw_cohorts_p, raw_assays_p, raw_cw_p)
        self.assertEqual(res_p["disposition"], "held_defects_detected")
        self.assertEqual(res_p["eligible_cohort_count"], 1)
        self.assertEqual(res_p["held_cohort_count"], 2)
        by_id_p = {item["cohort_id"]: item for item in res_p["cohort_decisions"]}
        self.assertEqual(by_id_p["SYN_KABUKI_HM450"]["disposition"], "held_defects_detected")
        self.assertEqual(
            by_id_p["SYN_KABUKI_HM450"]["defect_codes"], ["shared_control_pool_overlap"]
        )
        self.assertEqual(by_id_p["SYN_TBRS_EPICV2"]["disposition"], "held_defects_detected")
        self.assertEqual(
            by_id_p["SYN_TBRS_EPICV2"]["defect_codes"], ["shared_control_pool_overlap"]
        )
        self.assertEqual(by_id_p["SYN_SOTOS_EPIC"]["disposition"], "admission_eligible_synthetic")
        self.assertEqual(by_id_p["SYN_SOTOS_EPIC"]["defect_codes"], [])

        # 3. Case-only participant overlap propagates cross_study_participant_overlap only.
        raw_cohorts_c, raw_assays_c, raw_cw_c = mod._build_clean_fixture()
        for row in raw_assays_c:
            if row["assay_id"] == "SYN_SOTOS_EPIC_CASE_A01":
                row["participant_id"] = "SYN_KABUKI_HM450_P_CASE_03"

        res_c = mod.qualify_multidisease_intake(raw_cohorts_c, raw_assays_c, raw_cw_c)
        self.assertEqual(res_c["disposition"], "held_defects_detected")
        self.assertEqual(res_c["eligible_cohort_count"], 1)
        self.assertEqual(res_c["held_cohort_count"], 2)
        by_id_c = {item["cohort_id"]: item for item in res_c["cohort_decisions"]}
        self.assertEqual(
            by_id_c["SYN_KABUKI_HM450"]["defect_codes"], ["cross_study_participant_overlap"]
        )
        self.assertEqual(
            by_id_c["SYN_SOTOS_EPIC"]["defect_codes"], ["cross_study_participant_overlap"]
        )
        self.assertEqual(by_id_c["SYN_TBRS_EPICV2"]["disposition"], "admission_eligible_synthetic")
        self.assertEqual(by_id_c["SYN_TBRS_EPICV2"]["defect_codes"], [])


class TestQualificationSuiteAndCLI(unittest.TestCase):
    """Verify deterministic suite, review record, README formatting, and CLI --output."""

    def test_suite_determinism_and_base_revision_validation(self) -> None:
        with self.assertRaisesRegex(ValueError, "40-char lowercase git SHA"):
            mod.run_qualification_suite(base_revision="not-a-sha")

        first = mod.run_qualification_suite()
        second = mod.run_qualification_suite()
        self.assertEqual(first, second)
        self.assertTrue(first["all_checks_passed"])
        self.assertEqual(first["scenario_count"], 5)
        self.assertEqual(first["passed_scenario_count"], 5)
        self.assertFalse(first["admits_real_cohorts"])
        self.assertFalse(first["promotes_t01"])

        # Confirm review record reflects blocking status if all_checks_passed is False.
        failed_receipt = deepcopy(first)
        failed_receipt["all_checks_passed"] = False
        review_bad = mod.build_review_record(failed_receipt, "0" * 64)
        self.assertEqual(review_bad["review_status"], "blocking_findings")

    def test_cli_output_overwrite_and_symlink_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "qual-out"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = mod.main(["--output", str(out_dir)])
            self.assertEqual(rc, 0)
            summary = json.loads(buf.getvalue())
            self.assertTrue(summary["all_checks_passed"])
            self.assertFalse(summary["admits_real_cohorts"])
            self.assertFalse(summary["promotes_t01"])

            for name in ("receipt.json", "review.json", "README.md"):
                path = out_dir / name
                self.assertTrue(path.is_file())
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(summary["artifact_sha256"][name], digest)

            review = json.loads((out_dir / "review.json").read_text(encoding="utf-8"))
            self.assertEqual(review["review_status"], "no_blocking_findings")
            self.assertEqual(review["receipt_sha256"], summary["artifact_sha256"]["receipt.json"])

            readme_text = (out_dir / "README.md").read_text(encoding="utf-8")
            self.assertTrue(readme_text.endswith("\n"))
            lines = readme_text.splitlines()
            for idx, line in enumerate(lines, 1):
                self.assertLessEqual(len(line), 80, f"README line {idx} exceeds 80 chars: {line!r}")
                if line.startswith("#"):
                    if idx > 1:
                        self.assertEqual(lines[idx - 2], "", f"MD022 blank before line {idx}")
                    self.assertEqual(lines[idx], "", f"MD022 blank after line {idx}")

            # Refuses to overwrite without --force.
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(out_dir)

            # Succeeds with --force.
            forced = mod.write_qualification_artifacts(out_dir, force=True)
            self.assertEqual(forced["artifact_sha256"], summary["artifact_sha256"])

            # Rejects symlink output directory.
            sym_dir = root / "sym-out"
            sym_dir.symlink_to(out_dir)
            with self.assertRaisesRegex(ValueError, "must not be a symlink"):
                mod.write_qualification_artifacts(sym_dir, force=True)

            # Rejects symlink file inside existing output directory when --force is set.
            real_target = root / "external.txt"
            real_target.write_text("dummy", encoding="utf-8")
            (out_dir / "README.md").unlink()
            (out_dir / "README.md").symlink_to(real_target)
            with self.assertRaisesRegex(ValueError, "Output file must not be a symlink"):
                mod.write_qualification_artifacts(out_dir, force=True)


if __name__ == "__main__":
    unittest.main()
