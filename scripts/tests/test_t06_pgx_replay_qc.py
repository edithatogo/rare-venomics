"""Offline unit tests for T06 PGx aggregate replay and early-VIT QC qualification."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t06_pgx_replay_qc as t06


def _pgx_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "source_id": "cpic_v1",
        "source_version": "2026-12-13",
        "gene_symbol": "CYP2C19",
        "drug_name": "clopidogrel",
        "evidence_level": "A",
        "row_kind": "simple_reference",
        "contains_personal_genotype": False,
        "contains_clinical_advice": False,
        "contains_toxin_activity_prediction": False,
    }
    base.update(overrides)
    return base


def _vit_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "assay_id": "A1",
        "subject_id": "P1",
        "timepoint": "day0",
        "batch_id": "B1",
        "library_size": 500_000,
        "missing_fraction": 0.02,
    }
    base.update(overrides)
    return base


class T06PgxReplayQcTests(unittest.TestCase):
    def test_validate_pgx_rows_enforces_schema_and_safety(self) -> None:
        with self.assertRaises(ValueError):
            t06.validate_pgx_rows([])
        bad_cases = [
            _pgx_row(source_id=""),
            _pgx_row(row_kind="unknown"),
            _pgx_row(contains_personal_genotype="no"),
            _pgx_row(contains_personal_genotype=True),
            _pgx_row(contains_clinical_advice=True),
            _pgx_row(contains_toxin_activity_prediction=True),
        ]
        for row in bad_cases:
            with self.assertRaises(ValueError):
                t06.validate_pgx_rows([row])

    def test_pgx_aggregate_replay_segregates_literal_and_is_deterministic(self) -> None:
        rows = [
            _pgx_row(gene_symbol="CYP2C19", drug_name="clopidogrel"),
            _pgx_row(gene_symbol="CYP2C19", drug_name="voriconazole", evidence_level="B"),
            _pgx_row(gene_symbol="CYP2D6", drug_name="codeine", row_kind="literal_only_guidance"),
        ]
        r1 = t06.replay_pgx_aggregate(rows)
        r2 = t06.replay_pgx_aggregate(list(reversed(rows)))
        self.assertEqual(r1["canonical_digest_sha256"], r2["canonical_digest_sha256"])
        # Changing drug_name with identical aggregate counts must change the digest.
        alt_simple = [dict(r) for r in rows]
        alt_simple[0]["drug_name"] = "omeprazole"
        r_alt_simple = t06.replay_pgx_aggregate(alt_simple)
        self.assertNotEqual(r1["canonical_digest_sha256"], r_alt_simple["canonical_digest_sha256"])
        # Altering a held literal-only row must also change the digest.
        alt_lit = [dict(r) for r in rows]
        alt_lit[-1]["drug_name"] = "tramadol"
        r_alt_lit = t06.replay_pgx_aggregate(alt_lit)
        self.assertNotEqual(r1["canonical_digest_sha256"], r_alt_lit["canonical_digest_sha256"])
        self.assertEqual(r1["replayable_simple_rows"], 2)
        self.assertEqual(r1["literal_only_held_rows"], 1)
        self.assertEqual(len(r1["genes"]), 1)
        self.assertEqual(r1["genes"][0]["unique_drug_count"], 2)

    def test_validate_vit_assays_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            t06.validate_vit_assays([])
        with self.assertRaises(ValueError):
            t06.validate_vit_assays([_vit_row(assay_id="A1"), _vit_row(assay_id="A1")])
        for bad in (
            _vit_row(library_size=-1),
            _vit_row(library_size=True),
            _vit_row(missing_fraction=True),
            _vit_row(missing_fraction=float("nan")),
            _vit_row(missing_fraction=1.2),
        ):
            with self.assertRaises(ValueError):
                t06.validate_vit_assays([bad])

    def test_evaluate_vit_qc_thresholds_and_single_batch(self) -> None:
        single_batch = [
            _vit_row(assay_id="A1", subject_id="P1", timepoint="day0", batch_id="B1"),
            _vit_row(assay_id="A2", subject_id="P1", timepoint="day7", batch_id="B1"),
        ]
        res = t06.evaluate_vit_qc(single_batch)
        self.assertEqual(res["cramers_v_batch_timepoint"], 0.0)
        self.assertFalse(res["complete_batch_separation"])
        self.assertEqual(res["disposition"], "admitted_qc_clean")

        with self.assertRaises(ValueError):
            t06.evaluate_vit_qc(single_batch, min_library_size=-1)
        with self.assertRaises(ValueError):
            t06.evaluate_vit_qc(single_batch, max_missing_fraction=1.5)
        with self.assertRaises(ValueError):
            t06.evaluate_vit_qc(single_batch, max_cramers_v=-0.1)

    def test_qualification_suite_and_cli_determinism(self) -> None:
        report = t06.run_qualification_suite()
        self.assertFalse(report["promotes_t06_milestones"])
        self.assertTrue(report["safety_boundaries_preserved"])
        by_name = {s["scenario"]: s["qc_result"] for s in report["vit_qc_scenarios"]}
        self.assertEqual(by_name["balanced_longitudinal_clean"]["disposition"], "admitted_qc_clean")
        self.assertEqual(
            by_name["batch_timepoint_confounded"]["disposition"], "held_batch_confounded"
        )
        self.assertTrue(by_name["batch_timepoint_confounded"]["complete_batch_separation"])
        self.assertEqual(
            by_name["missingness_and_depth_breach"]["disposition"],
            "held_missingness_or_depth_exceeded",
        )
        self.assertEqual(
            by_name["duplicate_subject_timepoint"]["disposition"],
            "held_duplicate_subject_timepoint",
        )

        with tempfile.TemporaryDirectory() as tmp:
            out_a = Path(tmp) / "run_a"
            out_b = Path(tmp) / "run_b"
            self.assertEqual(t06.main(["--out-dir", str(out_a)]), 0)
            self.assertEqual(t06.main(["--out-dir", str(out_b)]), 0)
            for fname in ("pgx-vit-qualification.json", "method-spec.json", "README.md"):
                self.assertEqual(
                    (out_a / fname).read_text(encoding="utf-8"),
                    (out_b / fname).read_text(encoding="utf-8"),
                )
            with self.assertRaises(FileExistsError):
                t06.main(["--out-dir", str(out_a)])

    def test_subject_adjusted_batch_confounding_detected_when_marginal_v_low(self) -> None:
        shifted_rows: list[dict[str, object]] = []
        for idx in range(20):
            shifted_rows.append(
                {
                    "assay_id": f"A_s{idx:02d}_d0",
                    "subject_id": f"P{idx:02d}",
                    "timepoint": "day0",
                    "batch_id": f"B{idx:02d}",
                    "library_size": 500_000,
                    "missing_fraction": 0.02,
                }
            )
            shifted_rows.append(
                {
                    "assay_id": f"A_s{idx:02d}_d7",
                    "subject_id": f"P{idx:02d}",
                    "timepoint": "day7",
                    "batch_id": f"B{idx + 1:02d}",
                    "library_size": 500_000,
                    "missing_fraction": 0.02,
                }
            )
        qc = t06.evaluate_vit_qc(shifted_rows)
        self.assertLess(qc["cramers_v_batch_timepoint"], 0.35)
        self.assertFalse(qc["complete_batch_separation"])
        self.assertTrue(qc["subject_adjusted_batch_confounded"])
        self.assertEqual(qc["disposition"], "held_batch_confounded")

    def test_joint_three_timepoint_confounding_detected_when_marginals_estimable(self) -> None:
        three_tp_rows: list[dict[str, object]] = []
        for idx in range(20):
            three_tp_rows.append(
                {
                    "assay_id": f"T3_s{idx:02d}_d0",
                    "subject_id": f"P{idx:02d}",
                    "timepoint": "day0",
                    "batch_id": f"B{idx:02d}",
                    "library_size": 500_000,
                    "missing_fraction": 0.02,
                }
            )
            for tp in ("day7", "day14"):
                three_tp_rows.append(
                    {
                        "assay_id": f"T3_s{idx:02d}_{tp}",
                        "subject_id": f"P{idx:02d}",
                        "timepoint": tp,
                        "batch_id": f"B{idx + 1:02d}",
                        "library_size": 500_000,
                        "missing_fraction": 0.02,
                    }
                )
        qc = t06.evaluate_vit_qc(three_tp_rows)
        self.assertLess(qc["cramers_v_batch_timepoint"], 0.35)
        self.assertFalse(qc["complete_batch_separation"])
        self.assertTrue(qc["subject_adjusted_batch_confounded"])
        self.assertEqual(qc["disposition"], "held_batch_confounded")


if __name__ == "__main__":
    unittest.main()
