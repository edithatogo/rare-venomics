"""Unit tests for scripts/t07_sesame_parity_audit.py (>=98% branch coverage)."""

from __future__ import annotations

import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import qualify_technical_arrays as producer  # noqa: E402
import t07_sesame_parity_audit as audit  # noqa: E402


def _make_passing_field(
    rows: int = 10,
    *,
    is_detection_p: bool = False,
    exact_stage: bool = True,
    max_abs: float = 0.0,
    max_rel: float = 0.0,
    rms_abs: float | None = None,
    rms_rel: float | None = None,
) -> dict[str, Any]:
    if is_detection_p and exact_stage:
        paired = 0
        both_na = rows
    else:
        paired = rows - 1
        both_na = 1
    field: dict[str, Any] = {
        "denominator": rows,
        "paired_finite": paired,
        "both_na": both_na,
        "left_na": both_na,
        "right_na": both_na,
        "na_mismatches": 0,
        "over_tolerance": 0,
        "maximum_absolute_error": max_abs,
        "maximum_relative_error": max_rel,
        "absolute_error_overflows": 0,
        "parity_passed": True,
    }
    if rms_abs is not None:
        field["rms_absolute_error"] = rms_abs
    if rms_rel is not None:
        field["rms_relative_error"] = rms_rel
    return field


def _make_passing_pair(
    rows: int = 10,
    *,
    exact_stage: bool = True,
    max_abs: float = 0.0,
    max_rel: float = 0.0,
    rms_abs: float | None = None,
    rms_rel: float | None = None,
) -> dict[str, Any]:
    return {
        "rows": rows,
        "exact_numeric": exact_stage,
        "channel_denominator": rows,
        "mask_denominator": rows,
        "channel_mismatches": 0,
        "mask_mismatches": 0,
        "numeric_fields": {
            fname: _make_passing_field(
                rows,
                is_detection_p=(fname == "detection_p"),
                exact_stage=exact_stage,
                max_abs=max_abs,
                max_rel=max_rel,
                rms_abs=rms_abs,
                rms_rel=rms_rel,
            )
            for fname in audit.REQUIRED_NUMERIC_FIELDS
        },
        "parity_passed": True,
    }


def _make_synthetic_contract_and_receipt(
    *,
    rows: int = 10,
    include_rms: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    contract: dict[str, Any] = {
        "schema_version": 1,
        "stages": list(audit.REQUIRED_STAGES),
        "platforms": {"EPIC": {"rows": rows}},
        "comparison": {
            "exact_stages": list(audit.EXACT_STAGES),
            "tolerant_stages": list(audit.TOLERANT_STAGES),
            "absolute_tolerance": 1e-12,
            "relative_tolerance": 1e-12,
            "all_row_counts_required": True,
            "post_hoc_tolerance_change_allowed": False,
        },
        "acceptance": {"science": False},
    }
    stages: dict[str, Any] = {}
    for stage in audit.REQUIRED_STAGES:
        exact = stage in audit.EXACT_STAGES
        rms_a = 0.0 if include_rms and exact else (5e-13 if include_rms else None)
        rms_r = 0.0 if include_rms and exact else (5e-13 if include_rms else None)
        stages[stage] = {
            "rows": rows,
            "pairs": {
                "C_vs_R": _make_passing_pair(
                    rows,
                    exact_stage=exact,
                    max_abs=0.0 if exact else 5e-13,
                    max_rel=0.0 if exact else 5e-13,
                    rms_abs=rms_a,
                    rms_rel=rms_r,
                ),
                "C_vs_Rust": _make_passing_pair(
                    rows,
                    exact_stage=exact,
                    max_abs=0.0 if exact else 5e-13,
                    max_rel=0.0 if exact else 5e-13,
                    rms_abs=rms_a,
                    rms_rel=rms_r,
                ),
            },
            "supplementary_pairs": {
                "R_vs_Rust": _make_passing_pair(
                    rows,
                    exact_stage=exact,
                    max_abs=0.0 if exact else 5e-13,
                    max_rel=0.0 if exact else 5e-13,
                    rms_abs=rms_a,
                    rms_rel=rms_r,
                )
            },
        }
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "contract_sha256": "a" * 64,
        "scientific_admission": False,
        "per_probe_values_retained": False,
        "all_parity_passed": True,
        "parity_qualification": "qualified",
        "supplementary_all_parity_passed": True,
        "supplementary_overrides_primary": False,
        "platforms": {"EPIC": stages},
    }
    return contract, receipt


class TestRetainedRepositoryAudit(unittest.TestCase):
    def test_full_repo_audit_passes_with_honest_held_boundary(self) -> None:
        report = audit.run_full_audit(REPO_ROOT)
        self.assertTrue(report["audit_passed"])
        self.assertFalse(report["promotes_t07"])
        self.assertFalse(report["admits_real_cohorts"])
        self.assertFalse(report["rust_replacement_authorized"])
        self.assertEqual(report["work_package_id"], "WP-T07-SESAME-PARITY-AUDIT-01")
        self.assertEqual(report["base_revision"], audit.EXPECTED_BASE_REVISION)

        tech = report["retained_technical_array_audit"]
        self.assertTrue(tech["audit_passed"])
        self.assertEqual(tech["violation_count"], 0)
        self.assertEqual(tech["observed_parity_qualification"], "held")
        self.assertFalse(tech["observed_primary_all_passed"])
        self.assertFalse(tech["observed_rust_all_passed"])
        self.assertFalse(tech["observed_supplementary_all_passed"])

        epicv2 = tech["platforms"]["EPICv2"]["stages"]
        for stage in audit.REQUIRED_STAGES:
            self.assertTrue(epicv2[stage]["pairs"]["C_vs_R"]["observed_parity_passed"])
        for stage in audit.TOLERANT_STAGES:
            self.assertFalse(epicv2[stage]["pairs"]["C_vs_Rust"]["observed_parity_passed"])

        self.assertTrue(report["retained_srs09_audit"]["audit_passed"])
        self.assertEqual(report["retained_srs09_audit"]["tested_count"], 4)
        self.assertEqual(report["retained_srs09_audit"]["held_count"], 3)
        self.assertEqual(report["retained_srs09_audit"]["min_tested_residual_df"], 6.0)
        self.assertTrue(report["retained_srs10_audit"]["audit_passed"])
        self.assertTrue(report["synthetic_stage_comparison"]["audit_passed"])
        self.assertTrue(report["negative_controls"]["all_negative_controls_passed"])
        self.assertEqual(report["negative_controls"]["control_count"], 6)

    def test_missing_repo_input_raises_file_not_found(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                audit.run_full_audit(Path(tmp))

    def test_load_json_object_rejects_non_object(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "array.json"
            bad.write_text("[1, 2, 3]\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                audit._load_json_object(bad)


class TestTechnicalArrayContractAndAntiMasking(unittest.TestCase):
    def test_clean_synthetic_all_passing_receipt_with_rms(self) -> None:
        contract, receipt = _make_synthetic_contract_and_receipt(include_rms=True)
        platform_receipt = {
            "scientific_admitted": False,
            "real_array_parity_accepted": False,
            "platforms": {"EPIC": {"full_probe_rows": 10}},
        }
        result = audit.audit_technical_array_parity(
            contract,
            receipt,
            expected_contract_sha256="a" * 64,
            platform_receipt=platform_receipt,
        )
        self.assertTrue(result["audit_passed"])
        self.assertTrue(result["observed_primary_all_passed"])
        self.assertTrue(result["observed_rust_all_passed"])
        self.assertEqual(result["observed_parity_qualification"], "qualified")
        self.assertEqual(
            result["platforms"]["EPIC"]["stages"]["QCD"]["pairs"]["C_vs_R"][
                "max_rms_absolute_error"
            ],
            5e-13,
        )

    def test_contract_and_top_level_governance_violations(self) -> None:
        contract, receipt = _make_synthetic_contract_and_receipt()
        contract["stages"] = ["raw", "Q"]
        contract["comparison"]["exact_stages"] = ["raw"]
        contract["comparison"]["absolute_tolerance"] = -1.0
        contract["comparison"]["post_hoc_tolerance_change_allowed"] = True
        contract["comparison"]["all_row_counts_required"] = False
        contract["acceptance"]["science"] = True
        contract["platforms"] = {}

        receipt["scientific_admission"] = True
        receipt["per_probe_values_retained"] = True
        receipt["supplementary_overrides_primary"] = True

        platform_receipt = {
            "scientific_admitted": True,
            "real_array_parity_accepted": False,
            "platforms": {},
        }
        result = audit.audit_technical_array_parity(
            contract,
            receipt,
            expected_contract_sha256="b" * 64,
            platform_receipt=platform_receipt,
        )
        codes = {v["code"] for v in result["violations"]}
        self.assertFalse(result["audit_passed"])
        self.assertTrue(
            {
                "invalid_contract_stages",
                "invalid_stage_partition",
                "invalid_frozen_tolerance",
                "post_hoc_tolerance_change_permitted",
                "row_count_requirement_disabled",
                "scientific_admission_violation",
                "contract_sha256_mismatch",
                "per_probe_retention_violation",
                "supplementary_override_violation",
                "missing_contract_platforms",
                "platform_receipt_governance_violation",
            }
            <= codes
        )

    def test_platform_and_stage_structural_violations(self) -> None:
        contract, receipt = _make_synthetic_contract_and_receipt()
        contract["platforms"]["BAD_ROWS"] = {"rows": 0}
        contract["platforms"]["MISSING_PLAT"] = {"rows": 5}
        del receipt["platforms"]["EPIC"]["QCDP"]
        receipt["platforms"]["EPIC"]["EXTRA"] = {}
        receipt["platforms"]["EPIC"]["Q"] = "not-a-dict"
        receipt["platforms"]["EPIC"]["QC"]["rows"] = 999

        platform_receipt = {
            "scientific_admitted": False,
            "real_array_parity_accepted": False,
            "platforms": {"EPIC": {"full_probe_rows": 99}},
        }
        result = audit.audit_technical_array_parity(
            contract,
            receipt,
            platform_receipt=platform_receipt,
        )
        codes = {v["code"] for v in result["violations"]}
        self.assertTrue(
            {
                "invalid_platform_row_count",
                "missing_platform",
                "platform_row_count_mismatch",
                "missing_stage",
                "unexpected_stage",
                "invalid_stage_record",
                "stage_row_count_mismatch",
            }
            <= codes
        )

    def test_pair_and_field_anti_masking_and_rust_replacement_rejections(self) -> None:
        contract, receipt = _make_synthetic_contract_and_receipt(include_rms=True)
        # Missing primary pairs & invalid supplementary pair
        del receipt["platforms"]["EPIC"]["raw"]["pairs"]["C_vs_R"]
        del receipt["platforms"]["EPIC"]["raw"]["pairs"]["C_vs_Rust"]
        receipt["platforms"]["EPIC"]["raw"]["supplementary_pairs"]["R_vs_Rust"] = "bad"
        receipt["platforms"]["EPIC"]["raw"]["status"] = "passed"
        receipt["platforms"]["EPIC"]["raw"]["rust_stage_qualified"] = True

        # Pair structural defects on Q
        q_pair = receipt["platforms"]["EPIC"]["Q"]["pairs"]["C_vs_R"]
        q_pair["rows"] = 0
        q_pair["exact_numeric"] = False
        q_pair["channel_denominator"] = 1
        q_pair["mask_denominator"] = 1
        q_pair["channel_mismatches"] = -1
        q_pair["numeric_fields"] = "not-a-dict"
        q_pair["parity_passed"] = "yes"

        # Field structural & RMS breach defects on QC and QCD
        qc_pair = receipt["platforms"]["EPIC"]["QC"]["pairs"]["C_vs_Rust"]
        del qc_pair["numeric_fields"]["beta"]
        qc_meth = qc_pair["numeric_fields"]["methylated"]
        qc_meth["denominator"] = 9
        qc_meth["paired_finite"] = -1
        qc_meth["maximum_absolute_error"] = float("nan")
        qc_meth["rms_absolute_error"] = -0.5
        qc_meth["rms_relative_error"] = float("inf")
        qc_meth["parity_passed"] = "true"
        qc_pair["replaces_reference"] = True

        qcd_pair = receipt["platforms"]["EPIC"]["QCD"]["pairs"]["C_vs_Rust"]
        qcd_beta = qcd_pair["numeric_fields"]["beta"]
        qcd_beta["paired_finite"] = 0
        qcd_beta["both_na"] = 10
        qcd_beta["left_na"] = 10
        qcd_beta["right_na"] = 10
        qcd_beta["rms_absolute_error"] = 1e-6
        qcd_beta["rms_relative_error"] = None
        qcd_beta["parity_passed"] = True

        # Accounting mismatches on QCDP
        qcdp_pair = receipt["platforms"]["EPIC"]["QCDP"]["pairs"]["C_vs_R"]
        qcdp_u = qcdp_pair["numeric_fields"]["unmethylated"]
        qcdp_u["paired_finite"] = 5
        qcdp_u["both_na"] = 1
        qcdp_u["left_na"] = 1
        qcdp_u["right_na"] = 1
        qcdp_u["na_mismatches"] = 1

        # Exact-stage RMS breach & supplementary failure masked at top level
        qcdpb_supp = receipt["platforms"]["EPIC"]["QCDPB"]["supplementary_pairs"]["R_vs_Rust"]
        qcdpb_supp["numeric_fields"]["beta"]["over_tolerance"] = 2
        qcdpb_supp["numeric_fields"]["beta"]["parity_passed"] = False
        qcdpb_supp["parity_passed"] = False
        receipt["supplementary_all_parity_passed"] = True
        receipt["default_backend"] = "rust"

        result = audit.audit_technical_array_parity(contract, receipt)
        codes = {v["code"] for v in result["violations"]}
        self.assertFalse(result["audit_passed"])
        self.assertTrue(
            {
                "missing_required_pair",
                "invalid_supplementary_pair",
                "masked_stage_failure",
                "unqualified_rust_replacement",
                "pair_row_count_mismatch",
                "stage_exactness_mismatch",
                "pair_denominator_mismatch",
                "invalid_discrete_mismatch_count",
                "missing_numeric_fields",
                "invalid_parity_flag",
                "missing_numeric_field",
                "invalid_field_count",
                "field_denominator_mismatch",
                "invalid_deviation_metric",
                "zero_matched_probes",
                "masked_field_failure",
                "probe_accounting_mismatch",
                "na_accounting_mismatch",
                "masked_supplementary_parity_passed",
                "masked_receipt_all_parity_passed",
                "dishonest_parity_qualification",
            }
            <= codes
        )

    def test_exact_stage_rms_breach_masked_and_tolerant_rel_pass(self) -> None:
        contract, receipt = _make_synthetic_contract_and_receipt(include_rms=True)
        # Tolerant stage with max_abs > 1e-12 but max_rel <= 1e-12 and rms_rel <= 1e-12 passes
        qcd_field = receipt["platforms"]["EPIC"]["QCD"]["pairs"]["C_vs_R"]["numeric_fields"][
            "methylated"
        ]
        qcd_field["maximum_absolute_error"] = 4.5e-12
        qcd_field["maximum_relative_error"] = 3.0e-15
        qcd_field["rms_absolute_error"] = 2.0e-12
        qcd_field["rms_relative_error"] = 1.0e-15

        # Exact stage with non-zero rms_absolute_error must breach
        raw_field = receipt["platforms"]["EPIC"]["raw"]["pairs"]["C_vs_R"]["numeric_fields"][
            "methylated"
        ]
        raw_field["rms_absolute_error"] = 1e-15
        raw_field["parity_passed"] = True

        result = audit.audit_technical_array_parity(contract, receipt)
        codes = {v["code"] for v in result["violations"]}
        self.assertIn("masked_field_failure", codes)
        self.assertTrue(
            result["platforms"]["EPIC"]["stages"]["QCD"]["pairs"]["C_vs_R"]["fields"]["methylated"][
                "observed_parity_passed"
            ]
        )

    def test_tolerant_summary_preserves_per_probe_or_semantics(self) -> None:
        # Two probes from different regimes that each pass per-probe OR semantics:
        # (1e6, 1e6 + 1e-7) passes by relative tolerance (~1e-13 <= 1e-12),
        # (1e-15, 2e-15) passes by absolute tolerance (1e-15 <= 1e-12).
        # Both aggregated max_abs/max_rel and rms_abs/rms_rel exceed 1e-12, yet
        # over_tolerance == 0 and parity_passed == True must be accepted.
        comp = producer.NumericComparison()
        probe_pairs = [(1e6, 1e6 + 1e-7), (1e-15, 2e-15)]
        abs_errs: list[float] = []
        rel_errs: list[float] = []
        for left, right in probe_pairs:
            comp.add(left, right, exact=False, absolute=1e-12, relative=1e-12)
            diff = abs(left - right)
            scale = max(abs(left), abs(right))
            abs_errs.append(diff)
            rel_errs.append(diff / scale)

        record = comp.record()
        self.assertEqual(record["over_tolerance"], 0)
        self.assertTrue(record["parity_passed"])
        self.assertGreater(float(record["maximum_absolute_error"]), 1e-12)
        self.assertGreater(float(record["maximum_relative_error"]), 1e-12)

        rms_abs = math.sqrt(sum(e * e for e in abs_errs) / len(abs_errs))
        rms_rel = math.sqrt(sum(e * e for e in rel_errs) / len(rel_errs))
        self.assertGreater(rms_abs, 1e-12)
        self.assertGreater(rms_rel, 1e-12)
        record["rms_absolute_error"] = rms_abs
        record["rms_relative_error"] = rms_rel

        contract, receipt = _make_synthetic_contract_and_receipt(rows=2, include_rms=True)
        receipt["platforms"]["EPIC"]["QCD"]["pairs"]["C_vs_R"]["numeric_fields"]["methylated"] = (
            record
        )
        result = audit.audit_technical_array_parity(
            contract, receipt, expected_contract_sha256="a" * 64
        )
        self.assertTrue(result["audit_passed"])
        self.assertEqual(result["violation_count"], 0)
        self.assertTrue(result["observed_primary_all_passed"])
        self.assertTrue(
            result["platforms"]["EPIC"]["stages"]["QCD"]["pairs"]["C_vs_R"]["fields"]["methylated"][
                "observed_parity_passed"
            ]
        )

    def test_tolerant_summary_true_breach_and_nonfinite_masked_as_passed_rejected(self) -> None:
        # True per-probe breach (over_tolerance > 0) labeled parity_passed=True fails closed.
        contract, receipt = _make_synthetic_contract_and_receipt(rows=2, include_rms=True)
        qcd_field = receipt["platforms"]["EPIC"]["QCD"]["pairs"]["C_vs_R"]["numeric_fields"][
            "methylated"
        ]
        qcd_field["over_tolerance"] = 1
        qcd_field["maximum_absolute_error"] = 1e-6
        qcd_field["maximum_relative_error"] = 1e-6
        qcd_field["parity_passed"] = True
        res_breach = audit.audit_technical_array_parity(
            contract, receipt, expected_contract_sha256="a" * 64
        )
        codes_breach = {v["code"] for v in res_breach["violations"]}
        self.assertFalse(res_breach["audit_passed"])
        self.assertFalse(res_breach["observed_primary_all_passed"])
        self.assertTrue(
            {
                "masked_field_failure",
                "masked_pair_failure",
                "masked_receipt_all_parity_passed",
                "dishonest_parity_qualification",
            }
            <= codes_breach
        )

        # Non-finite metric or negative count on a tolerant passed field also fails closed.
        contract2, receipt2 = _make_synthetic_contract_and_receipt(rows=2, include_rms=True)
        bad_field = receipt2["platforms"]["EPIC"]["QCDP"]["pairs"]["C_vs_R"]["numeric_fields"][
            "beta"
        ]
        bad_field["maximum_absolute_error"] = float("nan")
        bad_field["parity_passed"] = True
        neg_field = receipt2["platforms"]["EPIC"]["QCDPB"]["pairs"]["C_vs_R"]["numeric_fields"][
            "beta"
        ]
        neg_field["over_tolerance"] = -1
        neg_field["parity_passed"] = True
        res_bad = audit.audit_technical_array_parity(
            contract2, receipt2, expected_contract_sha256="a" * 64
        )
        codes_bad = {v["code"] for v in res_bad["violations"]}
        self.assertFalse(res_bad["audit_passed"])
        self.assertTrue(
            {"invalid_deviation_metric", "invalid_field_count", "masked_field_failure"} <= codes_bad
        )


class TestSyntheticStageFixtureEvaluator(unittest.TestCase):
    def test_all_passing_six_stage_fixture(self) -> None:
        vectors = {
            "raw": ([0.0, 100.0, None], [0.0, 100.0, None]),
            "Q": ([10.0, 20.0], [10.0, 20.0]),
            "QC": ([10.0, 20.0], [10.0, 20.0]),
            "QCD": ([0.0, 1e6, 0.5], [0.0, 1e6 + 5e-7, 0.5 + 1e-13]),
            "QCDP": ([0.01, 0.5], [0.01 + 1e-13, 0.5]),
            "QCDPB": ([0.25, 0.75], [0.25, 0.75 - 1e-13]),
        }
        res = audit.evaluate_synthetic_stage_fixture(
            vectors,
            claimed_stage_status={stage: "passed" for stage in audit.REQUIRED_STAGES},
            claimed_rust_replacement=True,
        )
        self.assertTrue(res["audit_passed"])
        self.assertTrue(res["all_stages_passed"])
        self.assertEqual(res["overall_honest_status"], "passed")
        self.assertFalse(res["rust_replacement_authorized"])

    def test_synthetic_raw_probe_pairs_preserve_per_probe_or_semantics(self) -> None:
        # Both (1e6, 1e6 + 1e-7) and (1e-15, 2e-15) pass per-probe OR semantics even
        # though max/RMS absolute and relative deviations all exceed 1e-12.
        vectors = {
            "raw": ([1.0, 2.0], [1.0, 2.0]),
            "Q": ([1.0, 2.0], [1.0, 2.0]),
            "QC": ([1.0, 2.0], [1.0, 2.0]),
            "QCD": ([1e6, 1e-15], [1e6 + 1e-7, 2e-15]),
            "QCDP": ([1e6, 1e-15], [1e6 + 1e-7, 2e-15]),
            "QCDPB": ([1e6, 1e-15], [1e6 + 1e-7, 2e-15]),
        }
        res_pass = audit.evaluate_synthetic_stage_fixture(
            vectors,
            claimed_stage_status={stage: "passed" for stage in audit.REQUIRED_STAGES},
        )
        self.assertTrue(res_pass["audit_passed"])
        self.assertTrue(res_pass["all_stages_passed"])
        qcd = res_pass["stages"]["QCD"]
        self.assertEqual(qcd["over_tolerance"], 0)
        self.assertEqual(qcd["honest_status"], "passed")
        self.assertGreater(qcd["max_abs_deviation"], 1e-12)
        self.assertGreater(qcd["max_rel_deviation"], 1e-12)
        self.assertGreater(qcd["rms_abs_deviation"], 1e-12)
        self.assertGreater(qcd["rms_rel_deviation"], 1e-12)

        # Adding a probe that violates BOTH tolerances must fail closed if claimed passed.
        vectors_breach = dict(vectors)
        vectors_breach["QCD"] = ([1e6, 1e-15, 1.0], [1e6 + 1e-7, 2e-15, 1.0 + 1e-6])
        res_fail = audit.evaluate_synthetic_stage_fixture(
            vectors_breach,
            claimed_stage_status={"QCD": "passed"},
        )
        self.assertFalse(res_fail["audit_passed"])
        self.assertFalse(res_fail["all_stages_passed"])
        self.assertEqual(res_fail["stages"]["QCD"]["over_tolerance"], 1)
        self.assertEqual(res_fail["stages"]["QCD"]["honest_status"], "held")
        self.assertIn("masked_stage_failure", {v["code"] for v in res_fail["violations"]})

    def test_synthetic_fault_injections(self) -> None:
        vectors = audit.build_synthetic_stage_vectors()
        del vectors["QCDP"]
        vectors["EXTRA"] = ([1.0], [1.0])
        vectors["raw"] = ([1.0, 2.0], [1.0])
        vectors["Q"] = ([1.0, float("nan"), None], [1.0, 1.0, 2.0])
        vectors["QC"] = ([1.0], [1.5])
        res = audit.evaluate_synthetic_stage_fixture(
            vectors,
            abs_tol=0.0,
            rel_tol=-1.0,
            claimed_stage_status={"QCD": "qualified"},
            claimed_rust_replacement=True,
        )
        codes = {v["code"] for v in res["violations"]}
        self.assertFalse(res["audit_passed"])
        self.assertTrue(
            {
                "invalid_frozen_tolerance",
                "missing_stage",
                "unexpected_stage",
                "vector_length_mismatch",
                "nonfinite_value",
                "masked_stage_failure",
                "unqualified_rust_replacement",
            }
            <= codes
        )


class TestSRS09AndSRS10Guards(unittest.TestCase):
    def test_srs09_positive_and_negative_cases(self) -> None:
        empty = audit.audit_srs09_residual_df([])
        self.assertFalse(empty["audit_passed"])
        self.assertEqual(empty["violations"][0]["code"], "empty_model_family")

        good = audit.audit_srs09_residual_df(
            [
                {
                    "model_id": "m1",
                    "status": "tested",
                    "residual_df": 6.0,
                    "moderated_df": 9.5,
                    "n_observations": 10,
                    "design_rank": 4,
                },
                {
                    "model_id": "m2",
                    "status": "passed",
                    "residual_df": 4.0,
                    "n_observations": 8,
                    "design_rank": 4,
                },
                {"model_id": "m3", "status": "held", "residual_df": None},
            ]
        )
        self.assertTrue(good["audit_passed"])
        self.assertEqual(good["min_tested_residual_df"], 4.0)

        bad = audit.audit_srs09_residual_df(
            [
                {"model_id": "bad_status", "status": "unknown"},
                {
                    "model_id": "zero_df",
                    "status": "tested",
                    "residual_df": 0.0,
                    "moderated_df": 0.0,
                    "n_observations": 4,
                    "design_rank": 4,
                },
            ]
        )
        codes = {v["code"] for v in bad["violations"]}
        self.assertFalse(bad["audit_passed"])
        self.assertTrue(
            {
                "invalid_model_status",
                "nonpositive_residual_df",
                "nonpositive_moderated_df",
                "design_rank_df_mismatch",
            }
            <= codes
        )

    def test_extract_srs09_ignores_non_dict_entries(self) -> None:
        extracted = audit.extract_srs09_models_from_statistical_receipt(
            {
                "t03_synthetic_meta": {
                    "results": ["skip-me", {"region": "r1", "source": {"status": "held"}}]
                }
            }
        )
        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0]["status"], "held")

    def test_srs10_invalid_inputs_and_accounting_failures(self) -> None:
        bad = audit.audit_srs10_mapping_dispositions(
            {"extra": -2},
            expected_total=0,
            declared_precedence=["a", "a"],
            target_universe_size=5,
            unmeasured_targets=-1,
            legacy_divergences_declared=0,
            legacy_divergences_observed=1,
        )
        codes = {v["code"] for v in bad["violations"]}
        self.assertFalse(bad["audit_passed"])
        self.assertTrue(
            {
                "invalid_expected_total",
                "invalid_disposition_precedence",
                "undeclared_disposition_key",
                "missing_disposition_key",
                "invalid_disposition_count",
                "target_universe_accounting_mismatch",
                "undeclared_legacy_divergence",
            }
            <= codes
        )


class TestCLI(unittest.TestCase):
    def test_cli_stdout_write_refusal_overwrite_and_failure_exit(self) -> None:
        stdout_buf = io.StringIO()
        with redirect_stdout(stdout_buf):
            code = audit.main(["--repo-root", str(REPO_ROOT)])
        self.assertEqual(code, 0)
        parsed = json.loads(stdout_buf.getvalue())
        self.assertTrue(parsed["audit_passed"])
        self.assertFalse(parsed["promotes_t07"])
        self.assertFalse(parsed["admits_real_cohorts"])

        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "sub" / "receipt.json"
            self.assertEqual(
                audit.main(["--repo-root", str(REPO_ROOT), "--output", str(out_path)]),
                0,
            )
            self.assertTrue(out_path.is_file())

            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                code_refuse = audit.main(["--repo-root", str(REPO_ROOT), "--output", str(out_path)])
            self.assertEqual(code_refuse, 2)
            self.assertIn("Refusing to overwrite", err_buf.getvalue())

            self.assertEqual(
                audit.main(
                    ["--repo-root", str(REPO_ROOT), "--output", str(out_path), "--overwrite"]
                ),
                0,
            )

        with patch.object(audit, "run_full_audit", return_value={"audit_passed": False}):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(audit.main(["--repo-root", str(REPO_ROOT)]), 1)


if __name__ == "__main__":
    unittest.main()
