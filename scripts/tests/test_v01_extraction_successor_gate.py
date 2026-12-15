"""Offline unit tests for V01 paired extraction and successor promotion-gate harness."""

from __future__ import annotations

import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import cast
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v01_extraction_successor_gate as gate


def _digest(label: str) -> str:
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def _make_meta(
    model_id: str,
    prompt_label: str,
    benchmark_label: str = "bench-v1",
) -> gate.ExtractorMetadata:
    return {
        "model_id": model_id,
        "prompt_sha256": _digest(prompt_label),
        "benchmark_sha256": _digest(benchmark_label),
    }


def _make_row(
    document_id: str,
    field_name: str,
    *,
    severity_tier: gate.SeverityTier = "standard_clinical",
    gold_label: gate.GoldLabel = "present",
    ref_pred: gate.PredictionLabel = "present",
    succ_pred: gate.PredictionLabel = "present",
) -> gate.PairedExtractionRow:
    return {
        "document_id": document_id,
        "field_name": field_name,
        "severity_tier": severity_tier,
        "gold_label": gold_label,
        "ref_pred": ref_pred,
        "succ_pred": succ_pred,
    }


class V01ValidationTests(unittest.TestCase):
    def test_valid_dataset_normalizes_order_and_hashes_deterministically(self) -> None:
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")
        rows = [
            _make_row("DOC-2", "sweating", severity_tier="standard_clinical"),
            _make_row("DOC-1", "envenomation", severity_tier="critical_clinical"),
            _make_row("DOC-2", "envenomation", severity_tier="critical_clinical"),
            _make_row(
                "DOC-1",
                "sweating",
                severity_tier="standard_clinical",
                gold_label="unannotated",
                ref_pred="abstained",
                succ_pred="error",
            ),
            _make_row(
                "DOC-1",
                "source_type",
                severity_tier="administrative",
                gold_label="absent",
                ref_pred="absent",
                succ_pred="absent",
            ),
            _make_row(
                "DOC-2",
                "source_type",
                severity_tier="administrative",
                gold_label="absent",
                ref_pred="present",
                succ_pred="absent",
            ),
        ]
        res_a = gate.validate_paired_extractions(rows, ref_meta, succ_meta)
        res_b = gate.validate_paired_extractions(list(reversed(rows)), ref_meta, succ_meta)
        self.assertEqual(res_a["dataset_sha256"], res_b["dataset_sha256"])
        self.assertEqual(res_a["document_ids"], ["DOC-1", "DOC-2"])
        self.assertEqual(res_a["field_names"], ["envenomation", "source_type", "sweating"])

    def test_rejects_bad_metadata_and_mismatched_benchmark(self) -> None:
        rows = [_make_row("DOC-1", "sweating")]
        good_ref = _make_meta("ref-v1", "ref-prompt", "bench-a")
        diff_succ = _make_meta("succ-v2", "succ-prompt", "bench-b")
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(rows, good_ref, diff_succ)

        bad_model = dict(good_ref)
        bad_model["model_id"] = "   "
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(rows, bad_model, good_ref)

        bad_hash_type: dict[str, object] = dict(good_ref)
        bad_hash_type["prompt_sha256"] = 12345
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(rows, bad_hash_type, good_ref)

        bad_hash_short = dict(good_ref)
        bad_hash_short["prompt_sha256"] = ""
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(rows, bad_hash_short, good_ref)

        bad_hash_chars = dict(good_ref)
        bad_hash_chars["benchmark_sha256"] = "z" * 64
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(rows, bad_hash_chars, good_ref)

    def test_rejects_empty_rows_duplicates_invalid_enums_and_mismatches(self) -> None:
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")

        with self.assertRaises(ValueError):
            gate.validate_paired_extractions([], ref_meta, succ_meta)

        dup_rows = [_make_row("DOC-1", "sweating"), _make_row("DOC-1", "sweating")]
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(dup_rows, ref_meta, succ_meta)

        conflict_tier = [
            _make_row("DOC-1", "sweating", severity_tier="standard_clinical"),
            _make_row("DOC-2", "sweating", severity_tier="critical_clinical"),
        ]
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(conflict_tier, ref_meta, succ_meta)

        mismatched_docs = [
            _make_row("DOC-1", "sweating"),
            _make_row("DOC-2", "sweating"),
            _make_row("DOC-1", "pain"),
        ]
        with self.assertRaises(ValueError):
            gate.validate_paired_extractions(mismatched_docs, ref_meta, succ_meta)

        for field_key, bad_val in (
            ("severity_tier", "unknown_tier"),
            ("gold_label", "maybe"),
            ("ref_pred", "unknown_pred"),
            ("succ_pred", "bad_pred"),
            ("document_id", ""),
            ("field_name", None),
        ):
            bad_row: dict[str, object] = dict(_make_row("DOC-1", "sweating"))
            bad_row[field_key] = bad_val
            with self.assertRaises(ValueError):
                gate.validate_paired_extractions([bad_row], ref_meta, succ_meta)


class V01McNemarAndBHTests(unittest.TestCase):
    def test_exact_mcnemar_zero_small_and_large_counts(self) -> None:
        self.assertEqual(gate.exact_mcnemar_two_sided_p(0, 0), 1.0)
        self.assertEqual(gate.exact_mcnemar_two_sided_p(5, 5), 1.0)
        self.assertAlmostEqual(gate.exact_mcnemar_two_sided_p(0, 10), 2.0 / 1024.0, places=12)
        self.assertAlmostEqual(
            gate.exact_mcnemar_two_sided_p(2, 12),
            gate.exact_mcnemar_two_sided_p(12, 2),
            places=12,
        )
        # Exact sum for n=14, k=2: 2 * (1 + 14 + 91) / 2^14 = 212 / 16384
        self.assertAlmostEqual(gate.exact_mcnemar_two_sided_p(2, 12), 212.0 / 16384.0, places=12)

        # Large counts exceeding EXACT_COMB_LIMIT (500): log-space paths without overflow.
        self.assertEqual(gate.exact_mcnemar_two_sided_p(300, 300), 1.0)
        p_extreme_tail = gate.exact_mcnemar_two_sided_p(0, 600)
        self.assertGreaterEqual(p_extreme_tail, 0.0)
        self.assertLess(p_extreme_tail, 1e-100)

        p_large_asym = gate.exact_mcnemar_two_sided_p(2000, 2300)
        self.assertGreater(p_large_asym, 0.0)
        self.assertLess(p_large_asym, 1e-5)

        p_large_bal = gate.exact_mcnemar_two_sided_p(5000, 5000)
        self.assertEqual(p_large_bal, 1.0)

    def test_exact_mcnemar_rejects_invalid_inputs(self) -> None:
        for bad_pair in ((-1, 2), (2, -1), (True, 1), (1, False), (1.5, 2)):
            with self.assertRaises(ValueError):
                gate.exact_mcnemar_two_sided_p(
                    cast(int, bad_pair[0]),
                    cast(int, bad_pair[1]),
                )

    def test_benjamini_hochberg_step_up_and_validation(self) -> None:
        q_vals = gate.benjamini_hochberg_adjust({"f1": 0.001, "f2": 0.04, "f3": 0.03, "f4": 0.90})
        # Sorted: f1 (0.001), f3 (0.03), f2 (0.04), f4 (0.90)
        # Raw: f1=0.004, f3=0.06, f2=0.053333..., f4=0.90
        # Monotone step-up pulls f3 down to 0.053333...
        self.assertAlmostEqual(q_vals["f1"], 0.004, places=12)
        self.assertAlmostEqual(q_vals["f3"], 0.04 * 4.0 / 3.0, places=12)
        self.assertAlmostEqual(q_vals["f2"], 0.04 * 4.0 / 3.0, places=12)
        self.assertAlmostEqual(q_vals["f4"], 0.90, places=12)

        with self.assertRaises(ValueError):
            gate.benjamini_hochberg_adjust({})
        with self.assertRaises(ValueError):
            gate.benjamini_hochberg_adjust({"f1": -0.01})
        with self.assertRaises(ValueError):
            gate.benjamini_hochberg_adjust({"f1": 1.2})
        with self.assertRaises(ValueError):
            gate.benjamini_hochberg_adjust({"f1": math.nan})
        with self.assertRaises(ValueError):
            gate.benjamini_hochberg_adjust({"f1": cast(float, True)})


class V01GateEvaluationTests(unittest.TestCase):
    def test_threshold_validation(self) -> None:
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")
        rows = [_make_row("DOC-1", "sweating")]
        with self.assertRaises(ValueError):
            gate.evaluate_successor_gate(rows, ref_meta, succ_meta, bh_alpha=0.0)
        with self.assertRaises(ValueError):
            gate.evaluate_successor_gate(rows, ref_meta, succ_meta, max_critical_recall_drop=-0.1)
        with self.assertRaises(ValueError):
            gate.evaluate_successor_gate(rows, ref_meta, succ_meta, max_error_increase=1.5)

    def test_all_unannotated_and_undefined_f1_blocks_as_inconclusive(self) -> None:
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")
        rows = [
            _make_row(
                f"DOC-{idx}",
                "sweating",
                gold_label="unannotated",
                ref_pred="abstained",
                succ_pred="abstained",
            )
            for idx in range(5)
        ]
        result = gate.evaluate_successor_gate(rows, ref_meta, succ_meta)
        self.assertEqual(result["disposition"], "held_unimproved_or_inconclusive")
        self.assertIsNone(result["reference_macro_f1"])
        self.assertIsNone(result["successor_macro_f1"])
        self.assertIsNone(result["macro_f1_delta"])
        self.assertFalse(result["promotes_v01_milestones"])
        self.assertFalse(result["admits_clinical_deployment"])

    def test_paired_outcomes_and_degraded_significant_field_blocked(self) -> None:
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")
        rows: list[gate.PairedExtractionRow] = []
        # 20 present docs where reference is correct on 18 and successor misses 14 of them.
        for idx in range(20):
            if idx < 4:
                ref_p: gate.PredictionLabel = "present"
                succ_p: gate.PredictionLabel = "present"
            elif idx < 18:
                ref_p = "present"
                succ_p = "absent"
            else:
                ref_p = "absent"
                succ_p = "absent"
            rows.append(
                _make_row(
                    f"DOC-{idx}",
                    "sweating",
                    severity_tier="standard_clinical",
                    gold_label="present",
                    ref_pred=ref_p,
                    succ_pred=succ_p,
                )
            )
        # Add absent rows covering abstained on absent gold.
        rows.append(
            _make_row(
                "DOC-20",
                "sweating",
                severity_tier="standard_clinical",
                gold_label="absent",
                ref_pred="abstained",
                succ_pred="absent",
            )
        )
        result = gate.evaluate_successor_gate(rows, ref_meta, succ_meta)
        field_res = result["fields"]["sweating"]
        self.assertEqual(field_res["both_correct"], 4)
        self.assertEqual(field_res["ref_only_correct"], 14)
        self.assertEqual(field_res["succ_only_correct"], 1)
        self.assertEqual(field_res["neither_correct"], 2)
        self.assertTrue(field_res["bh_significant"])
        self.assertFalse(field_res["successor_improved_significant"])
        self.assertEqual(result["bh_summary"]["significant_fields"], ["sweating"])
        self.assertEqual(result["bh_summary"]["improved_significant_fields"], [])
        self.assertEqual(result["disposition"], "held_unimproved_or_inconclusive")

    def test_critical_recall_regression_takes_precedence_over_error_increase(self) -> None:
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")
        rows: list[gate.PairedExtractionRow] = []
        for idx in range(20):
            rows.append(
                _make_row(
                    f"DOC-{idx}",
                    "critical_shock",
                    severity_tier="critical_clinical",
                    gold_label="present",
                    ref_pred="present",
                    succ_pred="error" if idx < 4 else "present",
                )
            )
        result = gate.evaluate_successor_gate(rows, ref_meta, succ_meta)
        self.assertEqual(result["disposition"], "held_critical_recall_regression")
        self.assertEqual(result["critical_recall_regressions"], ["critical_shock"])
        self.assertGreaterEqual(len(result["blocking_reasons"]), 2)

    def test_paired_macro_f1_blocks_all_negative_denominator_distortion(self) -> None:
        """Reproduce two-field counterexample: A drops 0.5->6/13 while all-neg B goes 0->None."""
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")
        rows: list[gate.PairedExtractionRow] = []

        # 68 paired documents:
        # Field A (standard_clinical): 18 present + 50 absent.
        #   Reference: TP=18, FN=0, FP=36, TN=14 -> F1 = 36 / 72 = 0.500000
        #   Successor: TP=6, FN=12, FP=2, TN=48  -> F1 = 12 / 26 = 0.461538...
        #   Paired correctness on A: ref_only=12, succ_only=34 (p_mcnemar ~ 0.0016, q_bh < 0.05)
        # Field B (administrative): 68 absent (all-negative, zero positive gold support).
        #   Reference: FP=3, TN=65 -> F1 = 0.0
        #   Successor: FP=0, TN=68 -> F1 = None
        for idx in range(68):
            doc_id = f"DOC-{idx + 1:03d}"
            if idx < 18:
                a_gold: gate.GoldLabel = "present"
                a_ref: gate.PredictionLabel = "present"
                a_succ: gate.PredictionLabel = "present" if idx < 6 else "absent"
            else:
                abs_idx = idx - 18
                a_gold = "absent"
                a_ref = "present" if abs_idx < 36 else "absent"
                a_succ = "present" if abs_idx < 2 else "absent"

            rows.append(
                _make_row(
                    doc_id,
                    "field_a",
                    severity_tier="standard_clinical",
                    gold_label=a_gold,
                    ref_pred=a_ref,
                    succ_pred=a_succ,
                )
            )
            rows.append(
                _make_row(
                    doc_id,
                    "field_b",
                    severity_tier="administrative",
                    gold_label="absent",
                    ref_pred="present" if idx < 3 else "absent",
                    succ_pred="absent",
                )
            )

        result = gate.evaluate_successor_gate(rows, ref_meta, succ_meta)
        field_a = result["fields"]["field_a"]
        field_b = result["fields"]["field_b"]

        self.assertAlmostEqual(cast(float, field_a["reference"]["f1"]), 0.5, places=6)
        self.assertAlmostEqual(cast(float, field_a["successor"]["f1"]), 6.0 / 13.0, places=6)
        self.assertTrue(field_a["successor_improved_significant"])
        self.assertEqual(field_b["reference"]["f1"], 0.0)
        self.assertIsNone(field_b["successor"]["f1"])

        self.assertEqual(result["macro_f1_shared_support_fields"], ["field_a"])
        self.assertEqual(result["excluded_all_negative_fields"], ["field_b"])
        self.assertEqual(
            result["all_negative_fp_summary"]["field_b"],
            {
                "annotated_negative_count": 68,
                "ref_fp": 3,
                "succ_fp": 0,
                "fp_delta": -3,
                "ref_had_fp": True,
                "succ_had_fp": False,
            },
        )
        self.assertAlmostEqual(cast(float, result["reference_macro_f1"]), 0.5, places=6)
        self.assertAlmostEqual(cast(float, result["successor_macro_f1"]), 6.0 / 13.0, places=6)
        self.assertIsNotNone(result["macro_f1_delta"])
        self.assertLess(cast(float, result["macro_f1_delta"]), 0.0)
        self.assertEqual(result["disposition"], "held_unimproved_or_inconclusive")
        self.assertNotEqual(result["disposition"], "admitted_successor_qualified")

    def test_zero_shared_positive_support_holds_even_with_all_negative_fp_fix(self) -> None:
        ref_meta = _make_meta("ref-v1", "ref-prompt")
        succ_meta = _make_meta("succ-v2", "succ-prompt")
        rows = [
            _make_row(
                f"DOC-{idx + 1:02d}",
                "all_neg_only",
                severity_tier="administrative",
                gold_label="absent",
                ref_pred="present" if idx < 15 else "absent",
                succ_pred="absent",
            )
            for idx in range(25)
        ]
        result = gate.evaluate_successor_gate(rows, ref_meta, succ_meta)
        self.assertEqual(result["macro_f1_shared_support_fields"], [])
        self.assertEqual(result["excluded_all_negative_fields"], ["all_neg_only"])
        self.assertEqual(result["all_negative_fp_summary"]["all_neg_only"]["ref_fp"], 15)
        self.assertEqual(result["all_negative_fp_summary"]["all_neg_only"]["succ_fp"], 0)
        self.assertTrue(result["fields"]["all_neg_only"]["successor_improved_significant"])
        self.assertIsNone(result["reference_macro_f1"])
        self.assertIsNone(result["successor_macro_f1"])
        self.assertIsNone(result["macro_f1_delta"])
        self.assertEqual(result["disposition"], "held_unimproved_or_inconclusive")

    def test_qualification_suite_covers_all_four_dispositions_and_bh_export(self) -> None:
        suite_a = gate.run_qualification_suite(seed=20261215)
        suite_b = gate.run_qualification_suite(seed=20261215)
        self.assertEqual(suite_a, suite_b)
        self.assertTrue(suite_a["all_checks_passed"])
        self.assertFalse(suite_a["promotes_v01_milestones"])
        self.assertFalse(suite_a["admits_clinical_deployment"])

        expected_map = {
            "qualified_successor_improvement": "admitted_successor_qualified",
            "critical_recall_regression_blocked": "held_critical_recall_regression",
            "error_rate_increase_blocked": "held_error_rate_increase",
            "unimproved_or_inconclusive_blocked": "held_unimproved_or_inconclusive",
        }
        self.assertEqual(set(suite_a["scenarios"].keys()), set(expected_map.keys()))

        for name, expected_disp in expected_map.items():
            item = suite_a["scenarios"][name]
            self.assertTrue(item["check_passed"])
            self.assertEqual(item["observed_disposition"], expected_disp)
            ev = item["evaluation"]
            self.assertFalse(ev["promotes_v01_milestones"])
            self.assertFalse(ev["admits_clinical_deployment"])
            bh = ev["bh_summary"]
            self.assertEqual(bh["family_size"], len(ev["fields"]))
            self.assertEqual(set(bh["p_values_by_field"].keys()), set(ev["fields"].keys()))
            self.assertEqual(set(bh["q_values_by_field"].keys()), set(ev["fields"].keys()))
            for fname, fres in ev["fields"].items():
                self.assertEqual(fres["p_mcnemar"], bh["p_values_by_field"][fname])
                self.assertEqual(fres["q_bh"], bh["q_values_by_field"][fname])


class V01ArtifactAndCLITests(unittest.TestCase):
    def test_cli_determinism_md013_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_a = root / "run-a"
            out_b = root / "run-b"

            buf_a = io.StringIO()
            with redirect_stdout(buf_a):
                code_a = gate.main(["--out-dir", str(out_a), "--seed", "20261215"])
            self.assertEqual(code_a, 0)
            receipt_a = json.loads(buf_a.getvalue())

            buf_b = io.StringIO()
            with redirect_stdout(buf_b):
                code_b = gate.main(["--out-dir", str(out_b), "--seed", "20261215"])
            self.assertEqual(code_b, 0)
            receipt_b = json.loads(buf_b.getvalue())

            self.assertEqual(receipt_a["artifact_sha256"], receipt_b["artifact_sha256"])
            self.assertFalse(receipt_a["promotes_v01_milestones"])
            self.assertFalse(receipt_a["admits_clinical_deployment"])
            expected_files = {
                "v01-extraction-successor-qualification.json",
                "method-spec.json",
                "README.md",
            }
            self.assertEqual(set(receipt_a["artifact_sha256"].keys()), expected_files)

            # Check MD013 prose line length <= 80 on generated README.md.
            readme_text = (out_a / "README.md").read_text(encoding="utf-8")
            for line in readme_text.splitlines():
                if not line.lstrip().startswith("|"):
                    self.assertLessEqual(len(line), 80, f"MD013 violation: {line!r}")

            # Overwrite refusal on existing directory.
            with self.assertRaises(FileExistsError):
                gate.write_qualification_artifacts(out_a)

            # Overwrite refusal on symlink path.
            symlink_path = root / "link-out"
            symlink_path.symlink_to(out_a)
            with self.assertRaises(FileExistsError):
                gate.write_qualification_artifacts(symlink_path)

    def test_write_artifacts_raises_if_suite_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "failed-run"
            fake_suite = gate.run_qualification_suite(seed=20261215)
            fake_suite["all_checks_passed"] = False
            with patch.object(gate, "run_qualification_suite", return_value=fake_suite):
                with self.assertRaises(RuntimeError):
                    gate.write_qualification_artifacts(out_dir)
            self.assertFalse(out_dir.exists())

    def test_fmt_optional_handles_none_and_float(self) -> None:
        self.assertEqual(gate._fmt_optional(None), "null")
        self.assertEqual(gate._fmt_optional(0.12345), "0.1235")


if __name__ == "__main__":
    unittest.main()
