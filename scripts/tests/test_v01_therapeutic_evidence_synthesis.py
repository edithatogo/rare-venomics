"""Offline unit tests for V01 therapeutic-evidence calibration and synthesis harness."""

from __future__ import annotations

import io
import json
import math
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v01_therapeutic_evidence_synthesis as v01


def _make_record(
    report_id: str = "RPT-001",
    corpus_id: str = "corpus_a",
    overlap_cluster_id: str = "CLU-001",
    extractor_id: str = "ext_1",
    intervention: str = "supportive_care",
    field_origin: v01.FieldOrigin = "extracted",
    outcome_status: v01.OutcomeStatus = "beneficial",
    predicted_prob: float | None = 0.8,
    observed_outcome: v01.ObservedOutcome = 1,
    contains_patient_identifier: bool = False,
    contains_clinical_dosing_advice: bool = False,
) -> dict[str, object]:
    return {
        "report_id": report_id,
        "corpus_id": corpus_id,
        "overlap_cluster_id": overlap_cluster_id,
        "extractor_id": extractor_id,
        "intervention": intervention,
        "field_origin": field_origin,
        "outcome_status": outcome_status,
        "predicted_prob": predicted_prob,
        "observed_outcome": observed_outcome,
        "contains_patient_identifier": contains_patient_identifier,
        "contains_clinical_dosing_advice": contains_clinical_dosing_advice,
    }


class ValidationGuardTests(unittest.TestCase):
    def test_valid_records_covering_all_origins_and_outcomes(self) -> None:
        records = [
            _make_record(
                report_id="R1",
                overlap_cluster_id="C1",
                field_origin="observed",
                outcome_status="beneficial",
                predicted_prob=0.9,
                observed_outcome=1,
            ),
            _make_record(
                report_id="R2",
                overlap_cluster_id="C2",
                field_origin="extracted",
                outcome_status="neutral",
                predicted_prob=0,
                observed_outcome=0,
            ),
            _make_record(
                report_id="R3",
                overlap_cluster_id="C3",
                field_origin="extracted",
                outcome_status="harmful",
                predicted_prob=1,
                observed_outcome=None,
            ),
            _make_record(
                report_id="R4",
                overlap_cluster_id="C4",
                field_origin="abstained",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=1,
            ),
            _make_record(
                report_id="R5",
                overlap_cluster_id="C5",
                field_origin="missing",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=None,
            ),
        ]
        validated = v01.validate_evidence_records(records)
        self.assertEqual(len(validated), 5)
        self.assertEqual(validated[1]["predicted_prob"], 0.0)
        self.assertEqual(validated[2]["predicted_prob"], 1.0)
        self.assertIsNone(validated[3]["predicted_prob"])
        self.assertIsNone(validated[4]["predicted_prob"])

    def test_rejects_empty_sequence_and_missing_required_fields(self) -> None:
        with self.assertRaises(ValueError):
            v01.validate_evidence_records([])
        for field in v01.REQUIRED_RECORD_KEYS:
            broken = _make_record()
            del broken[field]
            with self.subTest(missing_field=field), self.assertRaises(ValueError):
                v01.validate_evidence_records([broken])

    def test_rejects_patient_identifier_and_dosing_advice_and_non_bool_flags(self) -> None:
        with self.assertRaises(v01.GovernanceViolationError):
            v01.validate_evidence_records([_make_record(contains_patient_identifier=True)])
        with self.assertRaises(v01.GovernanceViolationError):
            v01.validate_evidence_records([_make_record(contains_clinical_dosing_advice=True)])

        for bad_flag in (0, 1, "false", None):
            rec_id = _make_record()
            rec_id["contains_patient_identifier"] = bad_flag
            with self.subTest(flag="patient_id", value=bad_flag), self.assertRaises(ValueError):
                v01.validate_evidence_records([rec_id])

            rec_dose = _make_record()
            rec_dose["contains_clinical_dosing_advice"] = bad_flag
            with self.subTest(flag="dosing", value=bad_flag), self.assertRaises(ValueError):
                v01.validate_evidence_records([rec_dose])

    def test_rejects_bad_strings_enums_probabilities_and_outcomes(self) -> None:
        for field in (
            "report_id",
            "corpus_id",
            "overlap_cluster_id",
            "extractor_id",
            "intervention",
        ):
            for bad_val in ("", "   ", 123, None):
                rec = _make_record()
                rec[field] = bad_val
                with self.subTest(field=field, bad_val=bad_val), self.assertRaises(ValueError):
                    v01.validate_evidence_records([rec])

        for bad_origin in ("inferred", 42, None):
            rec = _make_record()
            rec["field_origin"] = bad_origin
            with self.subTest(bad_origin=bad_origin), self.assertRaises(ValueError):
                v01.validate_evidence_records([rec])

        for bad_status in ("positive", 7, None):
            rec = _make_record()
            rec["outcome_status"] = bad_status
            with self.subTest(bad_status=bad_status), self.assertRaises(ValueError):
                v01.validate_evidence_records([rec])

        for unanswered in ("abstained", "missing"):
            rec_status = _make_record(
                field_origin=unanswered,
                outcome_status="beneficial",
                predicted_prob=None,
            )
            with self.assertRaises(ValueError):
                v01.validate_evidence_records([rec_status])

            rec_prob = _make_record(
                field_origin=unanswered,
                outcome_status="indeterminate",
                predicted_prob=0.5,
            )
            with self.assertRaises(ValueError):
                v01.validate_evidence_records([rec_prob])

        for bad_prob in (None, True, False, "0.5", -0.01, 1.01, math.nan, math.inf, -math.inf):
            rec = _make_record()
            rec["predicted_prob"] = bad_prob
            with self.subTest(bad_prob=bad_prob), self.assertRaises(ValueError):
                v01.validate_evidence_records([rec])

        for bad_outcome in (True, False, 0.0, 1.0, -1, 2, "1"):
            rec = _make_record()
            rec["observed_outcome"] = bad_outcome
            with self.subTest(bad_outcome=bad_outcome), self.assertRaises(ValueError):
                v01.validate_evidence_records([rec])


class OverlapAuditTests(unittest.TestCase):
    def test_distinct_labels_keep_unique_patient_count_unadmitted_by_default(self) -> None:
        records = [
            _make_record(report_id="R1", corpus_id="corpus_b", overlap_cluster_id="C1"),
            _make_record(report_id="R2", corpus_id="corpus_a", overlap_cluster_id="C2"),
        ]
        audit = v01.audit_corpus_overlap_and_denominators(records)
        self.assertFalse(audit["overlap_detected"])
        self.assertFalse(audit["label_collisions_detected"])
        self.assertFalse(audit["qualified_patient_identity_evidence_supplied"])
        self.assertFalse(audit["unique_patient_count_admitted"])
        self.assertEqual(audit["raw_report_count"], 2)
        self.assertEqual(audit["distinct_report_count"], 2)
        self.assertEqual(audit["distinct_cluster_count"], 2)
        self.assertEqual(list(audit["corpus_report_counts"].keys()), ["corpus_a", "corpus_b"])

    def test_qualified_patient_identity_flag_admission_and_validation(self) -> None:
        disjoint = [
            _make_record(report_id="R1", corpus_id="corpus_a", overlap_cluster_id="C1"),
            _make_record(report_id="R2", corpus_id="corpus_b", overlap_cluster_id="C2"),
        ]
        admitted = v01.audit_corpus_overlap_and_denominators(
            disjoint, qualified_patient_identity_evidence=True
        )
        self.assertFalse(admitted["overlap_detected"])
        self.assertTrue(admitted["qualified_patient_identity_evidence_supplied"])
        self.assertTrue(admitted["unique_patient_count_admitted"])

        overlapping = [
            _make_record(report_id="R1", corpus_id="corpus_a", overlap_cluster_id="SHARED"),
            _make_record(report_id="R2", corpus_id="corpus_b", overlap_cluster_id="SHARED"),
        ]
        blocked = v01.audit_corpus_overlap_and_denominators(
            overlapping, qualified_patient_identity_evidence=True
        )
        self.assertTrue(blocked["overlap_detected"])
        self.assertFalse(blocked["unique_patient_count_admitted"])

        for bad_flag in (1, 0, "true", None):
            with self.subTest(bad_flag=bad_flag), self.assertRaises(ValueError):
                v01.audit_corpus_overlap_and_denominators(
                    disjoint,
                    qualified_patient_identity_evidence=bad_flag,  # type: ignore[arg-type]
                )

    def test_cross_corpus_within_corpus_and_duplicate_report_block_unique_patients(self) -> None:
        records = [
            _make_record(report_id="R1", corpus_id="corpus_a", overlap_cluster_id="CLU-CROSS"),
            _make_record(report_id="R2", corpus_id="corpus_b", overlap_cluster_id="CLU-CROSS"),
            _make_record(report_id="R3", corpus_id="corpus_a", overlap_cluster_id="CLU-WITHIN"),
            _make_record(report_id="R4", corpus_id="corpus_a", overlap_cluster_id="CLU-WITHIN"),
            _make_record(report_id="R1", corpus_id="corpus_a", overlap_cluster_id="CLU-DUP"),
        ]
        audit = v01.audit_corpus_overlap_and_denominators(records)
        self.assertTrue(audit["overlap_detected"])
        self.assertFalse(audit["unique_patient_count_admitted"])
        self.assertEqual(audit["raw_report_count"], 5)
        self.assertEqual(audit["distinct_report_count"], 4)
        self.assertEqual(audit["distinct_cluster_count"], 3)
        self.assertEqual(audit["duplicate_report_ids"], ["R1"])
        self.assertEqual(audit["cross_corpus_overlap_clusters"], ["CLU-CROSS"])
        self.assertEqual(audit["within_corpus_overlap_clusters"], ["CLU-WITHIN"])


class CalibrationTests(unittest.TestCase):
    def test_parameter_validation_rejects_bool_and_out_of_range(self) -> None:
        valid = [_make_record()]
        for bad_int in (True, False, 0, -2, 1.5):
            with self.assertRaises(ValueError):
                v01.evaluate_abstention_aware_calibration(
                    valid,
                    n_bins=bad_int,  # type: ignore[arg-type]
                )
            with self.assertRaises(ValueError):
                v01.evaluate_abstention_aware_calibration(
                    valid,
                    min_labeled_records=bad_int,  # type: ignore[arg-type]
                )
        for bad_thresh in (True, False, 0.0, 1.0, -0.5, 1.5, math.nan, "0.5"):
            with self.assertRaises(ValueError):
                v01.evaluate_abstention_aware_calibration(
                    valid,
                    decision_threshold=bad_thresh,  # type: ignore[arg-type]
                )

    def test_exact_calibration_brier_ece_wilson_and_empty_bins(self) -> None:
        records = [
            _make_record(
                report_id="R1",
                overlap_cluster_id="C1",
                field_origin="observed",
                predicted_prob=0.1,
                observed_outcome=0,
            ),
            _make_record(
                report_id="R2",
                overlap_cluster_id="C2",
                field_origin="extracted",
                predicted_prob=0.1,
                observed_outcome=0,
            ),
            _make_record(
                report_id="R3",
                overlap_cluster_id="C3",
                field_origin="observed",
                predicted_prob=0.9,
                observed_outcome=1,
            ),
            _make_record(
                report_id="R4",
                overlap_cluster_id="C4",
                field_origin="extracted",
                predicted_prob=0.9,
                observed_outcome=1,
            ),
            _make_record(
                report_id="R5",
                overlap_cluster_id="C5",
                field_origin="abstained",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=1,
            ),
            _make_record(
                report_id="R6",
                overlap_cluster_id="C6",
                field_origin="missing",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=0,
            ),
        ]
        report = v01.evaluate_abstention_aware_calibration(
            records, n_bins=4, min_labeled_records=4, decision_threshold=0.5
        )
        self.assertEqual(report["disposition"], "admitted_calibration_qualified")
        self.assertFalse(report["promotes_v01_milestones"])
        self.assertFalse(report["admits_clinical_deployment"])
        self.assertAlmostEqual(report["selective_coverage"], 4 / 6)
        self.assertAlmostEqual(report["abstention_rate"], 1 / 6)
        self.assertAlmostEqual(report["missingness_rate"], 1 / 6)
        self.assertEqual(report["labeled_abstained_count"], 1)
        self.assertEqual(report["labeled_missing_count"], 1)
        self.assertAlmostEqual(report["selective_brier_score"] or 0.0, 0.01)
        self.assertAlmostEqual(report["prevalence_baseline_brier"] or 0.0, 0.25)
        self.assertAlmostEqual(report["brier_skill_vs_prevalence_baseline"] or 0.0, 0.96)
        self.assertAlmostEqual(report["expected_calibration_error"] or 0.0, 0.10)
        self.assertAlmostEqual(report["selective_accuracy"] or 0.0, 1.0)
        self.assertGreater(report["accuracy_wilson_ci95_low"] or 0.0, 0.5)
        self.assertLessEqual(report["accuracy_wilson_ci95_high"] or 0.0, 1.0)
        self.assertEqual(report["calibration_bins"][1]["count"], 0)
        self.assertIsNone(report["calibration_bins"][1]["calibration_gap"])

    def test_constant_outcome_yields_null_brier_skill(self) -> None:
        records = [
            _make_record(
                report_id=f"K{idx}",
                overlap_cluster_id=f"CK{idx}",
                predicted_prob=0.8,
                observed_outcome=1,
            )
            for idx in range(4)
        ]
        report = v01.evaluate_abstention_aware_calibration(records, n_bins=2, min_labeled_records=4)
        self.assertEqual(report["disposition"], "admitted_calibration_qualified")
        self.assertEqual(report["prevalence_baseline_brier"], 0.0)
        self.assertIsNone(report["brier_skill_vs_prevalence_baseline"])

    def test_held_dispositions_block_pooled_calibration_metrics(self) -> None:
        insufficient = [
            _make_record(report_id="R1", overlap_cluster_id="C1", observed_outcome=1),
            _make_record(
                report_id="R2",
                overlap_cluster_id="C2",
                field_origin="abstained",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=1,
            ),
        ]
        ins_report = v01.evaluate_abstention_aware_calibration(insufficient, min_labeled_records=3)
        self.assertEqual(ins_report["disposition"], "held_insufficient_labeled_records")
        self.assertIsNone(ins_report["selective_brier_score"])
        self.assertEqual(ins_report["calibration_bins"], [])

        overlapping = [
            _make_record(report_id="R1", corpus_id="a", overlap_cluster_id="SHARED"),
            _make_record(report_id="R2", corpus_id="b", overlap_cluster_id="SHARED"),
        ]
        ovl_report = v01.evaluate_abstention_aware_calibration(overlapping, min_labeled_records=1)
        self.assertEqual(ovl_report["disposition"], "held_corpus_overlap")
        self.assertIsNone(ovl_report["expected_calibration_error"])


class SynthesisTests(unittest.TestCase):
    def test_synthesis_handles_all_unanswered_ties_indeterminate_and_overlap(self) -> None:
        records = [
            _make_record(
                report_id="U1",
                corpus_id="c1",
                overlap_cluster_id="CU1",
                intervention="all_unanswered",
                field_origin="abstained",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=None,
            ),
            _make_record(
                report_id="U2",
                corpus_id="c1",
                overlap_cluster_id="CU2",
                intervention="all_unanswered",
                field_origin="missing",
                outcome_status="indeterminate",
                predicted_prob=None,
                observed_outcome=None,
            ),
            _make_record(
                report_id="T1",
                corpus_id="c1",
                overlap_cluster_id="CT1",
                extractor_id="e1",
                intervention="tied_intervention",
                field_origin="observed",
                outcome_status="beneficial",
                predicted_prob=0.7,
                observed_outcome=1,
            ),
            _make_record(
                report_id="T1",
                corpus_id="c2",
                overlap_cluster_id="CT1",
                extractor_id="e2",
                intervention="tied_intervention",
                field_origin="extracted",
                outcome_status="harmful",
                predicted_prob=0.3,
                observed_outcome=0,
            ),
            _make_record(
                report_id="I1",
                corpus_id="c1",
                overlap_cluster_id="CI1",
                intervention="explicit_indeterminate",
                field_origin="observed",
                outcome_status="indeterminate",
                predicted_prob=0.5,
                observed_outcome=None,
            ),
        ]
        syn = v01.synthesize_therapeutic_evidence(records)
        reversed_syn = v01.synthesize_therapeutic_evidence(list(reversed(records)))
        self.assertEqual(syn["input_sha256"], reversed_syn["input_sha256"])
        self.assertTrue(syn["any_disagreement_flagged"])
        self.assertTrue(syn["any_uncertainty_flagged"])

        unanswered_arm = syn["interventions"]["all_unanswered"]
        self.assertEqual(unanswered_arm["consensus_status"], "indeterminate")
        self.assertIsNone(unanswered_arm["answered_agreement"])
        self.assertIsNone(unanswered_arm["mean_predicted_prob"])
        self.assertIn("no_answered_evidence", unanswered_arm["uncertainty_reasons"])
        self.assertIn("low_selective_coverage", unanswered_arm["uncertainty_reasons"])

        tied = syn["interventions"]["tied_intervention"]
        self.assertEqual(tied["consensus_status"], "indeterminate")
        self.assertEqual(tied["abstention_aware_consensus_support"], 0.0)
        self.assertTrue(tied["cross_extractor_disagreement"])
        self.assertIn("exact_status_tie", tied["uncertainty_reasons"])
        self.assertIn("cross_corpus_overlap_present", tied["uncertainty_reasons"])
        self.assertIn("single_cluster_only", tied["uncertainty_reasons"])

        indeterminate_arm = syn["interventions"]["explicit_indeterminate"]
        self.assertEqual(indeterminate_arm["consensus_status"], "indeterminate")
        self.assertIn("indeterminate_consensus", indeterminate_arm["uncertainty_reasons"])

    def test_within_corpus_duplicate_and_repeated_cluster_flag_synthesis_uncertainty(self) -> None:
        exact_counterexample = [
            _make_record(
                report_id="R1",
                corpus_id="A",
                overlap_cluster_id="K1",
                extractor_id="ext_1",
                intervention="duplicated_concordant_arm",
                field_origin="extracted",
                outcome_status="beneficial",
                predicted_prob=0.8,
                observed_outcome=1,
            ),
            _make_record(
                report_id="R1",
                corpus_id="A",
                overlap_cluster_id="K1",
                extractor_id="ext_1",
                intervention="duplicated_concordant_arm",
                field_origin="extracted",
                outcome_status="beneficial",
                predicted_prob=0.8,
                observed_outcome=1,
            ),
            _make_record(
                report_id="R2",
                corpus_id="A",
                overlap_cluster_id="K2",
                extractor_id="ext_1",
                intervention="duplicated_concordant_arm",
                field_origin="extracted",
                outcome_status="beneficial",
                predicted_prob=0.8,
                observed_outcome=1,
            ),
        ]
        syn_dup = v01.synthesize_therapeutic_evidence(exact_counterexample)
        arm = syn_dup["interventions"]["duplicated_concordant_arm"]
        self.assertTrue(arm["uncertainty_flagged"])
        self.assertTrue(arm["dependence_detected"])
        self.assertFalse(arm["disagreement_flagged"])
        self.assertEqual(arm["total_records"], 3)
        self.assertEqual(arm["extracted"], 3)
        self.assertEqual(arm["distinct_clusters"], ["K1", "K2"])
        self.assertAlmostEqual(arm["abstention_aware_consensus_support"], 1.0)
        self.assertIn("duplicate_report_ids_detected", arm["uncertainty_reasons"])
        self.assertIn("within_corpus_overlap_clusters_detected", arm["uncertainty_reasons"])

        within_cluster_only = [
            _make_record(
                report_id="R1",
                corpus_id="A",
                overlap_cluster_id="K1",
                intervention="shared_cluster_arm",
            ),
            _make_record(
                report_id="R2",
                corpus_id="A",
                overlap_cluster_id="K1",
                intervention="shared_cluster_arm",
            ),
            _make_record(
                report_id="R3",
                corpus_id="A",
                overlap_cluster_id="K2",
                intervention="shared_cluster_arm",
            ),
        ]
        syn_cluster = v01.synthesize_therapeutic_evidence(within_cluster_only)
        cluster_arm = syn_cluster["interventions"]["shared_cluster_arm"]
        self.assertTrue(cluster_arm["uncertainty_flagged"])
        self.assertTrue(cluster_arm["dependence_detected"])
        self.assertNotIn("duplicate_report_ids_detected", cluster_arm["uncertainty_reasons"])
        self.assertIn("within_corpus_overlap_clusters_detected", cluster_arm["uncertainty_reasons"])

        duplicate_report_only = [
            _make_record(
                report_id="R1",
                corpus_id="A",
                overlap_cluster_id="K1",
                intervention="duplicate_report_arm",
            ),
            _make_record(
                report_id="R1",
                corpus_id="A",
                overlap_cluster_id="K2",
                intervention="duplicate_report_arm",
            ),
        ]
        syn_report = v01.synthesize_therapeutic_evidence(duplicate_report_only)
        report_arm = syn_report["interventions"]["duplicate_report_arm"]
        self.assertTrue(report_arm["uncertainty_flagged"])
        self.assertTrue(report_arm["dependence_detected"])
        self.assertIn("duplicate_report_ids_detected", report_arm["uncertainty_reasons"])
        self.assertNotIn(
            "within_corpus_overlap_clusters_detected", report_arm["uncertainty_reasons"]
        )


class QualificationSuiteAndCliTests(unittest.TestCase):
    def test_suite_seed_validation_and_determinism(self) -> None:
        with self.assertRaises(ValueError):
            v01.run_qualification_suite(seed=True)
        suite_a = v01.run_qualification_suite(seed=20261215)
        suite_b = v01.run_qualification_suite(seed=20261215)
        self.assertEqual(suite_a, suite_b)
        self.assertTrue(suite_a["all_checks_passed"])
        self.assertFalse(suite_a["promotes_v01_milestones"])
        self.assertFalse(suite_a["admits_clinical_deployment"])

    def test_cli_artifact_determinism_md013_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "run_a"
            out_b = Path(tmp) / "run_b"

            buf_a = io.StringIO()
            with redirect_stdout(buf_a):
                code_a = v01.main(["--out-dir", str(out_a), "--seed", "20261215"])
            self.assertEqual(code_a, 0)
            receipt_a = json.loads(buf_a.getvalue())

            buf_b = io.StringIO()
            with redirect_stdout(buf_b):
                code_b = v01.main(["--out-dir", str(out_b), "--seed", "20261215"])
            self.assertEqual(code_b, 0)
            receipt_b = json.loads(buf_b.getvalue())

            self.assertEqual(receipt_a["artifact_sha256"], receipt_b["artifact_sha256"])
            self.assertFalse(receipt_a["promotes_v01_milestones"])
            self.assertFalse(receipt_a["admits_clinical_deployment"])

            expected_files = {
                "v01-model-synthesis-qualification.json",
                "method-spec.json",
                "README.md",
            }
            self.assertEqual(set(receipt_a["artifact_sha256"].keys()), expected_files)

            readme_text = (out_a / "README.md").read_text(encoding="utf-8")
            for line in readme_text.splitlines():
                if not line.lstrip().startswith("|"):
                    self.assertFalse(
                        len(line) > 80 and re.search(r"\s\S", line[80:]) is not None,
                        msg=f"MD013 violation in generated README: {line}",
                    )

            with self.assertRaises(FileExistsError):
                v01.write_qualification_artifacts(out_a, seed=20261215)

            symlink_target = Path(tmp) / "link_out"
            symlink_target.symlink_to(out_a)
            with self.assertRaises(FileExistsError):
                v01.write_qualification_artifacts(symlink_target, seed=20261215)

    def test_write_artifacts_raises_if_suite_checks_fail(self) -> None:
        fake_suite = v01.run_qualification_suite()
        fake_suite["all_checks_passed"] = False
        with tempfile.TemporaryDirectory() as tmp:
            out_fail = Path(tmp) / "should_fail"
            with (
                patch.object(v01, "run_qualification_suite", return_value=fake_suite),
                self.assertRaises(RuntimeError),
            ):
                v01.write_qualification_artifacts(out_fail)
            self.assertFalse(out_fail.exists())


if __name__ == "__main__":
    unittest.main()
