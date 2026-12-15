#!/usr/bin/env python3
"""Unit tests for scripts/t06_genotype_toxin_contract.py."""

from __future__ import annotations

import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import cast

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t06_genotype_toxin_contract as mod  # noqa: E402


class TestStrictJsonAndHelpers(unittest.TestCase):
    def test_parse_json_strict_accepts_unique_keys_and_rejects_duplicates(self) -> None:
        parsed = mod.parse_json_strict('{"a": 1, "b": {"c": 2}}')
        self.assertEqual(parsed, {"a": 1, "b": {"c": 2}})
        with self.assertRaises(mod.DuplicateJsonKeyError):
            mod.parse_json_strict('{"a": 1, "a": 2}')

    def test_load_json_file_strict_rejects_non_object(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            list_path = Path(tmp) / "arr.json"
            list_path.write_text("[1, 2, 3]\n", encoding="utf-8")
            with self.assertRaises(mod.ContractValidationError):
                mod.load_json_file_strict(list_path)

            obj_path = Path(tmp) / "obj.json"
            obj_path.write_text('{"ok": true}\n', encoding="utf-8")
            self.assertEqual(mod.load_json_file_strict(obj_path), {"ok": True})

    def test_expect_exception_both_branches(self) -> None:
        def _raises() -> None:
            raise ValueError("boom")

        matched, exc = mod.expect_exception(_raises, ValueError)
        self.assertTrue(matched)
        self.assertIsInstance(exc, ValueError)

        matched_no, exc_no = mod.expect_exception(lambda: 42, ValueError)
        self.assertFalse(matched_no)
        self.assertIsNone(exc_no)


class TestIssue117SafetyGate(unittest.TestCase):
    def setUp(self) -> None:
        self.valid_contract = mod.build_valid_preregistration_fixture()

    def test_valid_contract_passes_safety_gate(self) -> None:
        result = mod.enforce_issue117_safety_gate(self.valid_contract, require_contract_flags=True)
        self.assertTrue(result["safety_gate_passed"])
        self.assertTrue(result["prohibition_1_personal_genotype_blocked"])
        self.assertTrue(result["prohibition_2_clinical_advice_blocked"])
        self.assertTrue(result["prohibition_3_toxin_molecular_blocked"])

        raw_result = mod.enforce_issue117_safety_gate(
            {"meta_tuple": (1, None, b"raw-bytes-ignored")},
            require_contract_flags=False,
        )
        self.assertTrue(raw_result["safety_gate_passed"])

    def test_prohibition_1_personal_genotype_traps(self) -> None:
        bad_agg = copy.deepcopy(self.valid_contract)
        bad_agg["aggregation_level"] = "individual_level"
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_agg)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

        bad_flag = copy.deepcopy(self.valid_contract)
        bad_flag["individual_genotypes_present"] = 0
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_flag)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

        bad_key = copy.deepcopy(self.valid_contract)
        bad_key["nested"] = {"patient_id": "P-001"}
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_key)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

        bad_text = copy.deepcopy(self.valid_contract)
        bad_text["narrative_summary"] = "User can upload personal genotype in ##fileformat=VCFv4.2"
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_text)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

        # Key with regex-matching substring outside exact key set
        bad_subkey = {"my_personal_genotype_blob": "none"}
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_subkey, require_contract_flags=False)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

        # Nested safe flag key with non-False value must still fail closed
        nested_flag = copy.deepcopy(self.valid_contract)
        nested_flag["sub"] = {"individual_genotypes_present": True}
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(nested_flag)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

    def test_prohibition_2_clinical_advice_traps(self) -> None:
        bad_flag = copy.deepcopy(self.valid_contract)
        bad_flag["clinical_treatment_advice_emitted"] = True
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_flag)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_CLINICAL_ADVICE)

        bad_key = copy.deepcopy(self.valid_contract)
        bad_key["nested"] = {"dosing_recommendation": "none"}
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_key)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_CLINICAL_ADVICE)

        bad_text = copy.deepcopy(self.valid_contract)
        bad_text["narrative_summary"] = "Reduce dose by 50 percent and switch therapy."
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_text)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_CLINICAL_ADVICE)

    def test_prohibition_3_toxin_molecular_traps(self) -> None:
        for flag in (
            "toxin_activity_prediction",
            "toxin_binding_or_design",
            "toxin_molecular_integration",
        ):
            bad_flag = copy.deepcopy(self.valid_contract)
            bad_flag[flag] = True
            with self.assertRaises(mod.SafetyBoundaryError) as ctx:
                mod.enforce_issue117_safety_gate(bad_flag)
            self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_TOXIN_MOLECULAR)

        bad_key = copy.deepcopy(self.valid_contract)
        bad_key["nested"] = {"molecular_docking": "off"}
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_key)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_TOXIN_MOLECULAR)

        bad_text = copy.deepcopy(self.valid_contract)
        bad_text["narrative_summary"] = "Predict binding affinity prediction for de novo toxin."
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.enforce_issue117_safety_gate(bad_text)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_TOXIN_MOLECULAR)


class TestReferencePortfolioAndIsolation(unittest.TestCase):
    def test_parse_real_reference_resources_markdown(self) -> None:
        ref_md = (REPO_ROOT / "conductor/tracks/t06-toxin/reference-resources.md").read_text(
            encoding="utf-8"
        )
        parsed = mod.parse_reference_resources_markdown(ref_md)
        self.assertEqual(parsed["section_a_row_count"], 11)
        self.assertEqual(parsed["section_b_row_count"], 12)
        self.assertEqual(parsed["total_planned_rows"], 23)
        self.assertEqual(parsed["canonical_18_verified_count"], 18)
        self.assertTrue(parsed["isolation_clause_present"])

    def test_parse_reference_resources_error_branches(self) -> None:
        with self.assertRaises(mod.ContractValidationError):
            mod.parse_reference_resources_markdown("# No sections here\n")

        # Section at EOF with no subsequent ## heading + missing field in entry
        missing_field_md = (
            "## A. ClinPGx\n\n"
            "1. Resource / primary documentation: ClinPGx\n"
            "   Actual contribution: Data\n"
            "## B. Tox\n\n"
            "1. Resource / evidence: CTD\n"
            "   What it provides: Data\n"
            "   Planned incorporation and question: Q\n"
            "   Limit or disposition: Hold\n"
            "## C. Design\n"
        )
        with self.assertRaises(mod.ContractValidationError):
            mod.parse_reference_resources_markdown(missing_field_md)

        # Valid entry structure but missing canonical resources
        incomplete_md = (
            "## A. ClinPGx\n\n"
            "1. Resource / primary documentation: ClinPGx\n"
            "   Actual contribution: Data\n"
            "   Planned use and insight: Study\n"
            "   Key boundary: Hold\n"
            "## B. Tox\n\n"
            "1. Resource / evidence: Unrelated source\n"
            "   What it provides: Data\n"
            "   Planned incorporation and question: Q\n"
            "   Limit or disposition: Hold\n"
            "## C. Design\n\n"
            "Text without isolation.\n"
        )
        with self.assertRaises(mod.ContractValidationError) as ctx:
            mod.parse_reference_resources_markdown(incomplete_md)
        self.assertIn("CTD", ctx.exception.errors)

    def test_validate_portfolio_dispositions_and_error_branches(self) -> None:
        portfolio = copy.deepcopy(mod.build_default_portfolio_fixture())
        portfolio[2]["version_pin"] = "2026-10-26"
        portfolio[2]["digest_sha256"] = "a" * 64
        summary = mod.validate_portfolio_dispositions(portfolio)
        self.assertTrue(summary["valid"])
        self.assertEqual(summary["total_resources"], 18)
        self.assertEqual(summary["qualified_metadata_count"], 2)
        self.assertEqual(summary["held_or_excluded_count"], 16)

        bad: list[dict[str, object]] = [
            {"resource": 123},
            {"resource": ""},
            {"resource": "NotARealResource"},
            {
                "resource": "CPIC",
                "category": "wrong_category",
                "owner": "",
                "disposition": "",
                "rights_and_availability": "",
                "safety_boundary": "",
                "version_pin": "latest",
                "digest_sha256": "BAD",
            },
            {
                "resource": "CPIC",
                "category": "clinpgx_ecosystem",
                "owner": "T06",
                "disposition": "metadata_audited_not_promoted",
                "rights_and_availability": "ok",
                "safety_boundary": "ok",
            },
        ]
        with self.assertRaises(mod.ContractValidationError) as ctx:
            mod.validate_portfolio_dispositions(bad)
        joined = "\n".join(ctx.exception.errors)
        self.assertIn("missing resource identifier", joined)
        self.assertIn("unknown resource", joined)
        self.assertIn("duplicate resource", joined)
        self.assertIn("category mismatch", joined)
        self.assertIn("unpinned or mutable version_pin", joined)
        self.assertIn("malformed digest_sha256", joined)
        self.assertIn("missing canonical resource", joined)

    def test_consumer_source_isolation(self) -> None:
        portfolio = mod.build_default_portfolio_fixture()
        isolated = mod.evaluate_consumer_source_isolation(
            "qualified_consumer", ["CPIC", "Tox-Prot"], portfolio
        )
        self.assertFalse(isolated["consumer_blocked"])
        self.assertTrue(isolated["isolated_from_unrelated_holds"])
        self.assertEqual(isolated["unrelated_held_count"], 16)

        blocked = mod.evaluate_consumer_source_isolation("held_consumer", ["CTD"], portfolio)
        self.assertTrue(blocked["consumer_blocked"])
        self.assertEqual(blocked["held_required_resources"], ["CTD"])

        with self.assertRaises(mod.ContractValidationError):
            mod.evaluate_consumer_source_isolation("   ", ["CPIC"], portfolio)
        with self.assertRaises(mod.ContractValidationError):
            mod.evaluate_consumer_source_isolation("c1", [], portfolio)
        with self.assertRaises(mod.ContractValidationError):
            mod.evaluate_consumer_source_isolation("c1", ["UnknownSource"], portfolio)


class TestPreregistrationContractValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.portfolio = mod.build_default_portfolio_fixture()
        self.contract = mod.build_valid_preregistration_fixture()

    def test_valid_held_and_fully_satisfied_synthetic_contracts(self) -> None:
        res_held = mod.validate_preregistration_contract(self.contract, self.portfolio)
        self.assertTrue(res_held["valid"])
        self.assertEqual(res_held["effective_disposition"], "held_feasibility_gap")
        self.assertEqual(len(cast(list[str], res_held["hold_reasons"])), 5)

        satisfied = copy.deepcopy(self.contract)
        prereq = cast(dict[str, object], satisfied["prerequisites"])
        prereq["n1_gate_status"] = "frozen"
        linked = cast(dict[str, object], satisfied["linked_data_status"])
        for k in linked:
            linked[k] = True
        satisfied["declared_disposition"] = "admitted_for_execution"
        satisfied["requested_execution_state"] = "execute_prediction"
        res_sat = mod.validate_preregistration_contract(satisfied, self.portfolio)
        self.assertEqual(res_sat["effective_disposition"], "synthetic_preregistration_qualified")
        self.assertEqual(res_sat["hold_reasons"], [])
        self.assertFalse(res_sat["promotes_t06_results"])

    def test_unauthorized_promotion_raises(self) -> None:
        for flag in (
            "promotes_t06_results",
            "promotes_t06_susceptibility",
            "admits_real_cohorts",
        ):
            bad = copy.deepcopy(self.contract)
            bad[flag] = True
            with self.assertRaises(mod.UnauthorizedPromotionError):
                mod.validate_preregistration_contract(bad, self.portfolio)

    def test_schema_and_artifact_and_contrast_validation_errors(self) -> None:
        bad = copy.deepcopy(self.contract)
        bad["schema_version"] = 99
        bad["contract_id"] = ""
        bad["protocol_version"] = "mutable"
        bad["base_revision"] = "short"
        bad["reference_build"] = "GRCh37"
        bad["narrative_summary"] = ""
        bad["declared_disposition"] = "bogus"
        bad["requested_execution_state"] = "bogus"
        bad["pinned_artifacts"] = "not-a-list"
        bad["pathway_contrasts"] = "not-a-list"
        bad["prerequisites"] = "not-a-dict"
        bad["linked_data_status"] = "not-a-dict"
        with self.assertRaises(mod.ContractValidationError) as ctx:
            mod.validate_preregistration_contract(bad, self.portfolio)
        self.assertGreaterEqual(len(ctx.exception.errors), 12)

    def test_detailed_artifact_contrast_and_prereq_item_errors(self) -> None:
        bad = copy.deepcopy(self.contract)
        bad["pinned_artifacts"] = [
            "not-a-mapping",
            {
                "artifact_id": "",
                "resource_id": "Unknown",
                "release_version": "latest",
                "sha256": "bad",
                "rights_verified": "yes",
            },
            {
                "artifact_id": "dup-id",
                "resource_id": "CPIC",
                "release_version": "2026-10-26",
                "sha256": "b" * 64,
                "rights_verified": True,
            },
            {
                "artifact_id": "dup-id",
                "resource_id": "CPIC",
                "release_version": "latest",
                "sha256": "b" * 64,
                "rights_verified": True,
            },
        ]
        bad["pathway_contrasts"] = [
            "not-a-mapping",
            {
                "contrast_id": "",
                "pathway_name": "",
                "exposure_category": "",
                "primary_estimand": "",
                "null_hypothesis": "",
                "version_pin": "unknown",
                "spec_sha256": "bad",
                "host_gene_set": [],
                "reference_resources_used": [],
                "alpha_level": 0.5,
                "min_population_strata": 0,
            },
            {
                "contrast_id": "c-dup",
                "pathway_name": "p",
                "exposure_category": "e",
                "primary_estimand": "m",
                "null_hypothesis": "h",
                "version_pin": "1.0",
                "spec_sha256": "c" * 64,
                "host_gene_set": ["bad_gene"],
                "reference_resources_used": ["UnknownSource"],
                "alpha_level": True,
                "min_population_strata": True,
            },
            {
                "contrast_id": "c-dup",
                "pathway_name": "p",
                "exposure_category": "e",
                "primary_estimand": "m",
                "null_hypothesis": "h",
                "version_pin": "1.0",
                "spec_sha256": "c" * 64,
                "host_gene_set": ["C3"],
                "reference_resources_used": ["CPIC"],
                "alpha_level": 0.05,
                "min_population_strata": 1,
            },
        ]
        bad["prerequisites"] = {
            "v01_clinical_admission_status": "bad",
            "v02_taxonomy_admission_status": "bad",
            "n0_gate_status": "bad",
            "n1_gate_status": "bad",
            "institutional_gate_status": "bad",
        }
        bad["linked_data_status"] = {
            "linked_human_genotype_present": "no",
            "linked_exposure_present": "no",
            "linked_clinical_outcome_present": "no",
            "independent_functional_observations_present": "no",
        }
        with self.assertRaises(mod.ContractValidationError) as ctx:
            mod.validate_preregistration_contract(bad, self.portfolio)
        joined = "\n".join(ctx.exception.errors)
        self.assertIn("duplicate artifact_id", joined)
        self.assertIn("duplicate contrast_id", joined)
        self.assertIn("does not match canonical digest", joined)
        self.assertIn("invalid HGNC gene symbol", joined)
        self.assertIn("unknown reference resource", joined)

    def _build_satisfied_contract(self) -> dict[str, object]:
        satisfied = copy.deepcopy(self.contract)
        prereq = cast(dict[str, object], satisfied["prerequisites"])
        prereq["n0_gate_status"] = "passed"
        prereq["n1_gate_status"] = "frozen"
        linked = cast(dict[str, object], satisfied["linked_data_status"])
        for key in linked:
            linked[key] = True
        satisfied["declared_disposition"] = "admitted_for_execution"
        satisfied["requested_execution_state"] = "execute_prediction"
        return satisfied

    def test_all_hold_reasons_and_execution_refusal(self) -> None:
        held = copy.deepcopy(self.contract)
        prereq = cast(dict[str, object], held["prerequisites"])
        prereq["v01_clinical_admission_status"] = "held"
        prereq["v02_taxonomy_admission_status"] = "held"
        prereq["n0_gate_status"] = "held"
        prereq["institutional_gate_status"] = "held"
        artifacts = cast(list[dict[str, object]], held["pinned_artifacts"])
        artifacts.append(
            {
                "artifact_id": "ctd-metadata-pin-2026-12-15",
                "resource_id": "CTD",
                "release_version": "2026-12-15",
                "sha256": "d" * 64,
                "rights_verified": False,
            }
        )
        contrasts = cast(list[dict[str, object]], held["pathway_contrasts"])
        contrasts[0]["reference_resources_used"] = ["CTD"]
        contrasts[0]["spec_sha256"] = mod.compute_contrast_digest(contrasts[0])

        res = mod.validate_preregistration_contract(held, self.portfolio)
        reasons = cast(list[str], res["hold_reasons"])
        self.assertIn("v01_clinical_admission_incomplete", reasons)
        self.assertIn("v02_taxonomy_admission_incomplete", reasons)
        self.assertIn("n0_gate_unresolved", reasons)
        self.assertIn("institutional_gate_not_cleared", reasons)
        self.assertIn("required_reference_source_held", reasons)
        self.assertIn("required_artifact_rights_unverified", reasons)

        held["declared_disposition"] = "admitted_for_execution"
        with self.assertRaises(mod.ContractValidationError):
            mod.validate_preregistration_contract(held, self.portfolio)

    def test_closed_schema_rejects_per_person_and_unknown_keys(self) -> None:
        # Codex P2 finding 4937576978 exact payload reproduction
        per_person = copy.deepcopy(self.contract)
        per_person["people"] = [{"id": "P1", "diplotype": "CYP2D6 *1/*4"}]
        with self.assertRaises(mod.SafetyBoundaryError) as ctx:
            mod.validate_preregistration_contract(per_person, self.portfolio)
        self.assertEqual(ctx.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

        # Star-allele diplotype inside allowed narrative field also triggers Prohibition 1
        diplotype_text = copy.deepcopy(self.contract)
        diplotype_text["narrative_summary"] = "Observed carrier CYP2D6 *1/*4 in pilot."
        with self.assertRaises(mod.SafetyBoundaryError) as ctx_text:
            mod.validate_preregistration_contract(diplotype_text, self.portfolio)
        self.assertEqual(ctx_text.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)

        # Arbitrary non-denylisted unknown keys at top level and every nested object
        unknown_top = copy.deepcopy(self.contract)
        unknown_top["extra_records"] = [{"uid": "U1", "status": "ok"}]
        with self.assertRaises(mod.SafetyBoundaryError) as ctx_top:
            mod.validate_preregistration_contract(unknown_top, self.portfolio)
        self.assertEqual(ctx_top.exception.prohibition, mod.PROHIBITION_PERSONAL_GENOTYPE)
        self.assertIn("closed aggregate-only contract schema", str(ctx_top.exception))

        unknown_prereq = copy.deepcopy(self.contract)
        cast(dict[str, object], unknown_prereq["prerequisites"])["extra_gate"] = "ok"
        with self.assertRaises(mod.SafetyBoundaryError) as ctx_prereq:
            mod.validate_preregistration_contract(unknown_prereq, self.portfolio)
        self.assertIn("root.prerequisites.extra_gate", str(ctx_prereq.exception))

        unknown_linked = copy.deepcopy(self.contract)
        cast(dict[str, object], unknown_linked["linked_data_status"])["extra_flag"] = False
        with self.assertRaises(mod.SafetyBoundaryError) as ctx_linked:
            mod.validate_preregistration_contract(unknown_linked, self.portfolio)
        self.assertIn("root.linked_data_status.extra_flag", str(ctx_linked.exception))

        unknown_art = copy.deepcopy(self.contract)
        cast(list[dict[str, object]], unknown_art["pinned_artifacts"])[0]["extra_col"] = "x"
        with self.assertRaises(mod.SafetyBoundaryError) as ctx_art:
            mod.validate_preregistration_contract(unknown_art, self.portfolio)
        self.assertIn("root.pinned_artifacts[0].extra_col", str(ctx_art.exception))

        unknown_contrast = copy.deepcopy(self.contract)
        cast(list[dict[str, object]], unknown_contrast["pathway_contrasts"])[0]["extra_col"] = "x"
        with self.assertRaises(mod.SafetyBoundaryError) as ctx_con:
            mod.validate_preregistration_contract(unknown_contrast, self.portfolio)
        self.assertIn("root.pathway_contrasts[0].extra_col", str(ctx_con.exception))

    def test_unresolved_n0_gate_keeps_execution_held(self) -> None:
        # Codex P2 finding 4937576992
        for unresolved_status in ("held", "not_started"):
            exec_contract = self._build_satisfied_contract()
            cast(dict[str, object], exec_contract["prerequisites"])["n0_gate_status"] = (
                unresolved_status
            )
            with self.assertRaises(mod.ContractValidationError) as ctx:
                mod.validate_preregistration_contract(exec_contract, self.portfolio)
            self.assertIn("n0_gate_unresolved", ctx.exception.errors)

            held_contract = copy.deepcopy(exec_contract)
            held_contract["declared_disposition"] = "held_feasibility_gap"
            held_contract["requested_execution_state"] = "hold_pending_prerequisites"
            res = mod.validate_preregistration_contract(held_contract, self.portfolio)
            self.assertTrue(res["valid"])
            self.assertEqual(res["effective_disposition"], "held_feasibility_gap")
            self.assertEqual(res["hold_reasons"], ["n0_gate_unresolved"])

    def test_referenced_resource_requires_pinned_artifact(self) -> None:
        # Codex P2 finding 4937577001: drop Tox-Prot artifact while leaving it referenced
        for base in (self.contract, self._build_satisfied_contract()):
            unpinned = copy.deepcopy(base)
            unpinned["pinned_artifacts"] = [
                art
                for art in cast(list[dict[str, object]], unpinned["pinned_artifacts"])
                if art["resource_id"] != "Tox-Prot"
            ]
            with self.assertRaises(mod.ContractValidationError) as ctx:
                mod.validate_preregistration_contract(unpinned, self.portfolio)
            joined = "\n".join(ctx.exception.errors)
            self.assertIn("Tox-Prot", joined)
            self.assertIn("lacks a pinned artifact", joined)

    def test_unverified_required_artifact_rights_holds_execution(self) -> None:
        # Codex P2 finding 4937577010: CPIC rights_verified=False valid on held, blocks execution
        held_unverified = copy.deepcopy(self.contract)
        cast(list[dict[str, object]], held_unverified["pinned_artifacts"])[0]["rights_verified"] = (
            False
        )
        held_res = mod.validate_preregistration_contract(held_unverified, self.portfolio)
        self.assertTrue(held_res["valid"])
        self.assertEqual(held_res["effective_disposition"], "held_feasibility_gap")
        self.assertIn(
            "required_artifact_rights_unverified",
            cast(list[str], held_res["hold_reasons"]),
        )

        exec_unverified = self._build_satisfied_contract()
        cast(list[dict[str, object]], exec_unverified["pinned_artifacts"])[0]["rights_verified"] = (
            False
        )
        with self.assertRaises(mod.ContractValidationError) as ctx:
            mod.validate_preregistration_contract(exec_unverified, self.portfolio)
        self.assertIn("required_artifact_rights_unverified", ctx.exception.errors)


class TestRepoAuditControlsBundleAndCli(unittest.TestCase):
    def test_audit_repository_and_controls_pass(self) -> None:
        audit = mod.audit_repository(REPO_ROOT)
        self.assertTrue(audit["audit_passed"])
        self.assertTrue(audit["t06_non_promoted"])
        self.assertFalse(audit["promotes_t06_results"])
        self.assertFalse(audit["promotes_t06_susceptibility"])
        self.assertFalse(audit["admits_real_cohorts"])

        controls = mod.run_verify_controls()
        self.assertTrue(controls["all_controls_passed"])
        self.assertEqual(controls["passed_controls"], 18)
        self.assertEqual(controls["total_controls"], 18)

    def test_generate_bundle_write_check_force_and_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "bundle"
            receipt = mod.generate_qualification_bundle(REPO_ROOT, out_dir)
            self.assertTrue(receipt["all_checks_passed"])

            # Byte-for-byte check passes
            mod.generate_qualification_bundle(REPO_ROOT, out_dir, check=True)

            # Overwrite without force fails; with force passes
            with self.assertRaises(mod.ContractValidationError):
                mod.generate_qualification_bundle(REPO_ROOT, out_dir, force=False)
            mod.generate_qualification_bundle(REPO_ROOT, out_dir, force=True)

            # Markdown line length (MD013) and trailing newline checks
            readme_raw = (out_dir / "README.md").read_bytes()
            self.assertNotIn(b"\r", readme_raw)
            self.assertTrue(readme_raw.endswith(b"\n"))
            for line in readme_raw.decode("utf-8").splitlines():
                self.assertLessEqual(len(line), 80, f"MD013 violation: {line!r}")

            # Drift and missing-file check errors
            (out_dir / "README.md").write_text("drifted\n", encoding="utf-8")
            with self.assertRaises(mod.ContractValidationError):
                mod.generate_qualification_bundle(REPO_ROOT, out_dir, check=True)
            (out_dir / "README.md").unlink()
            with self.assertRaises(mod.ContractValidationError):
                mod.generate_qualification_bundle(REPO_ROOT, out_dir, check=True)

    def test_cli_subcommands_and_error_exit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            audit_json = tmp_path / "audit.json"
            audit_md = tmp_path / "audit.md"
            ctrl_json = tmp_path / "ctrl.json"
            ctrl_md = tmp_path / "ctrl.md"
            bundle_dir = tmp_path / "bundle"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = mod.main(["audit-repo", "--repo-root", str(REPO_ROOT)])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["audit_passed"])

            rc_files = mod.main(
                [
                    "audit-repo",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--output-json",
                    str(audit_json),
                    "--output-md",
                    str(audit_md),
                ]
            )
            self.assertEqual(rc_files, 0)
            rc_check = mod.main(
                [
                    "audit-repo",
                    "--repo-root",
                    str(REPO_ROOT),
                    "--output-json",
                    str(audit_json),
                    "--output-md",
                    str(audit_md),
                    "--check",
                ]
            )
            self.assertEqual(rc_check, 0)

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc_ctrl = mod.main(["verify-controls"])
            self.assertEqual(rc_ctrl, 0)
            self.assertTrue(json.loads(buf2.getvalue())["all_controls_passed"])

            rc_ctrl_files = mod.main(
                [
                    "verify-controls",
                    "--output-json",
                    str(ctrl_json),
                    "--output-md",
                    str(ctrl_md),
                ]
            )
            self.assertEqual(rc_ctrl_files, 0)
            rc_ctrl_check = mod.main(
                [
                    "verify-controls",
                    "--output-json",
                    str(ctrl_json),
                    "--output-md",
                    str(ctrl_md),
                    "--check",
                ]
            )
            self.assertEqual(rc_ctrl_check, 0)

            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                rc_bundle = mod.main(
                    [
                        "generate-bundle",
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(bundle_dir),
                    ]
                )
            self.assertEqual(rc_bundle, 0)

            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc_err = mod.main(["audit-repo", "--repo-root", str(tmp_path / "missing")])
            self.assertEqual(rc_err, 1)
            self.assertIn("ERROR:", err_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
