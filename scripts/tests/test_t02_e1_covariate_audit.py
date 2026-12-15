"""Offline unit and branch-coverage tests for T02.06 E1 covariate audit harness."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t02_e1_covariate_audit as mod


def _cells(
    bcell: float = 0.08,
    cd4t: float = 0.18,
    cd8t: float = 0.10,
    gran: float = 0.50,
    mono: float = 0.08,
    nk: float = 0.06,
) -> dict[str, float]:
    return {
        "Bcell": bcell,
        "CD4T": cd4t,
        "CD8T": cd8t,
        "Gran": gran,
        "Mono": mono,
        "NK": nk,
    }


def _pair(
    pair_idx: int,
    *,
    case_status: str = "case",
    chronological_age: float = 8.0,
    hm450_epi: float = 8.2,
    epic_epi: float = 8.25,
    hm450_m: float = 0.5,
    epic_m: float = 0.52,
    hm450_cells: dict[str, float] | None = None,
    epic_cells: dict[str, float] | None = None,
) -> list[dict[str, object]]:
    pair_id = f"PAIR_{pair_idx:02d}"
    base_cells = hm450_cells if hm450_cells is not None else _cells()
    other_cells = epic_cells if epic_cells is not None else dict(base_cells)
    return [
        {
            "sample_id": f"GSM450_{pair_idx:02d}",
            "technical_pair_id": pair_id,
            "platform": "HM450",
            "chronological_age": chronological_age,
            "epigenetic_age": hm450_epi,
            "cell_proportions": base_cells,
            "case_status": case_status,
            "probe_m_effect": hm450_m,
        },
        {
            "sample_id": f"GSMEPIC_{pair_idx:02d}",
            "technical_pair_id": pair_id,
            "platform": "EPIC",
            "chronological_age": chronological_age,
            "epigenetic_age": epic_epi,
            "cell_proportions": other_cells,
            "case_status": case_status,
            "probe_m_effect": epic_m,
        },
    ]


class ValidationGuardTests(unittest.TestCase):
    def test_rejects_non_sequence_and_empty_records(self) -> None:
        for bad_input in ("not-a-list", b"bytes", 42, []):
            with self.assertRaisesRegex(ValueError, "non-empty"):
                mod.validate_paired_records(bad_input)  # type: ignore[arg-type]

    def test_rejects_non_mapping_record(self) -> None:
        with self.assertRaisesRegex(ValueError, "must be a mapping"):
            mod.validate_paired_records(["bad"])  # type: ignore[list-item]

    def test_rejects_missing_required_fields(self) -> None:
        rows = _pair(1)
        del rows[0]["probe_m_effect"]
        with self.assertRaisesRegex(ValueError, "missing required fields"):
            mod.validate_paired_records(rows)

    def test_rejects_invalid_strings_and_enums(self) -> None:
        for field in ("sample_id", "technical_pair_id", "platform", "case_status"):
            for bad in ("", "   ", 123, None):
                rows = _pair(1)
                rows[0][field] = bad
                with self.assertRaisesRegex(ValueError, field):
                    mod.validate_paired_records(rows)

        rows = _pair(1)
        rows[0]["platform"] = "EPICv2"
        with self.assertRaisesRegex(ValueError, "platform must be one of"):
            mod.validate_paired_records(rows)

        rows = _pair(1)
        rows[0]["case_status"] = "ambiguous"
        with self.assertRaisesRegex(ValueError, "case_status must be one of"):
            mod.validate_paired_records(rows)

    def test_rejects_bool_non_finite_and_negative_ages(self) -> None:
        for field in ("chronological_age", "epigenetic_age", "probe_m_effect"):
            for bad in (True, False, float("nan"), float("inf"), float("-inf"), "1.0"):
                rows = _pair(1)
                rows[0][field] = bad
                with self.assertRaisesRegex(ValueError, field):
                    mod.validate_paired_records(rows)

        for age_field in ("chronological_age", "epigenetic_age"):
            rows = _pair(1)
            rows[0][age_field] = -0.01
            with self.assertRaisesRegex(ValueError, f"{age_field} must be >= 0"):
                mod.validate_paired_records(rows)

    def test_rejects_invalid_cell_proportions(self) -> None:
        rows = _pair(1)
        rows[0]["cell_proportions"] = [0.5, 0.5]
        with self.assertRaisesRegex(ValueError, "must be a mapping"):
            mod.validate_paired_records(rows)

        rows = _pair(1)
        rows[0]["cell_proportions"] = {}
        with self.assertRaisesRegex(ValueError, "must be non-empty"):
            mod.validate_paired_records(rows)

        rows = _pair(1)
        rows[0]["cell_proportions"] = {"Bcell": 0.5, " Bcell ": 0.5}
        with self.assertRaisesRegex(ValueError, "duplicate normalized cell type"):
            mod.validate_paired_records(rows)

        for bad_prop in (-0.01, 1.01):
            rows = _pair(1)
            rows[0]["cell_proportions"] = {"A": bad_prop, "B": 1.0 - bad_prop}
            with self.assertRaisesRegex(ValueError, r"outside \[0, 1\]"):
                mod.validate_paired_records(rows)

        for bad_prop in (True, float("nan"), "0.5"):
            rows = _pair(1)
            rows[0]["cell_proportions"] = {"A": bad_prop, "B": 0.5}
            with self.assertRaisesRegex(ValueError, "finite"):
                mod.validate_paired_records(rows)

        for bad_sum_map in ({"A": 0.5, "B": 0.4998}, {"A": 0.5, "B": 0.5002}):
            rows = _pair(1)
            rows[0]["cell_proportions"] = bad_sum_map
            with self.assertRaisesRegex(ValueError, "deviates from 1.0"):
                mod.validate_paired_records(rows)

        # Within tolerance (<= 1e-4) is accepted.
        ok_rows = _pair(1, hm450_cells={"A": 0.5, "B": 0.50005}, epic_cells={"A": 0.5, "B": 0.5})
        self.assertEqual(len(mod.validate_paired_records(ok_rows)), 2)

        # Mismatched cell panel keys across records rejected.
        bad_panel = _pair(1, hm450_cells={"A": 0.5, "B": 0.5}, epic_cells={"A": 0.5, "C": 0.5})
        with self.assertRaisesRegex(ValueError, "differ from expected panel"):
            mod.validate_paired_records(bad_panel)

    def test_rejects_duplicates_unpaired_and_contradictory_pairs(self) -> None:
        # Duplicate (sample_id, platform)
        dup_sample = _pair(1) + _pair(2)
        dup_sample[2]["sample_id"] = dup_sample[0]["sample_id"]
        with self.assertRaisesRegex(ValueError, r"duplicate \(sample_id, platform\)"):
            mod.validate_paired_records(dup_sample)

        # Duplicate platform within same technical_pair_id
        dup_plat = _pair(1)
        dup_plat[1]["platform"] = "HM450"
        with self.assertRaisesRegex(ValueError, "duplicate platform"):
            mod.validate_paired_records(dup_plat)

        # Unpaired replicate
        unpaired = [_pair(1)[0]]
        with self.assertRaisesRegex(ValueError, "unpaired technical replicate"):
            mod.validate_paired_records(unpaired)

        # Contradictory case_status within pair
        bad_status = _pair(1)
        bad_status[1]["case_status"] = "control"
        with self.assertRaisesRegex(ValueError, "contradictory case_status"):
            mod.validate_paired_records(bad_status)

        # Contradictory chronological_age within pair
        bad_age = _pair(1)
        bad_age[1]["chronological_age"] = 9.0
        with self.assertRaisesRegex(ValueError, "contradictory chronological_age"):
            mod.validate_paired_records(bad_age)


class PlatformConcordanceTests(unittest.TestCase):
    def test_rejects_mismatched_or_too_short_series(self) -> None:
        with self.assertRaisesRegex(ValueError, "equal length"):
            mod.compute_platform_concordance([1.0, 2.0], [1.0])
        with self.assertRaisesRegex(ValueError, "at least 2"):
            mod.compute_platform_concordance([1.0], [1.0])

    def test_exact_concordance_values_even_and_odd(self) -> None:
        # Even count (n=4), exact shift +0.5
        xs = [1.0, 2.0, 3.0, 4.0]
        ys = [1.5, 2.5, 3.5, 4.5]
        res = mod.compute_platform_concordance(xs, ys)
        self.assertEqual(res["n_pairs"], 4)
        self.assertAlmostEqual(res["bias"], 0.5, places=12)
        self.assertAlmostEqual(res["mad"], 0.5, places=12)
        self.assertAlmostEqual(res["median_abs_diff"], 0.5, places=12)
        self.assertAlmostEqual(res["sd_diff"], 0.0, places=12)
        self.assertAlmostEqual(res["bland_altman_loa_lower"], 0.5, places=12)
        self.assertAlmostEqual(res["bland_altman_loa_upper"], 0.5, places=12)
        self.assertIsNotNone(res["pearson_r"])
        assert res["pearson_r"] is not None
        self.assertAlmostEqual(res["pearson_r"], 1.0, places=12)
        # pop_var_x = pop_var_y = 1.25, cov = 1.25, mean_diff^2 = 0.25
        expected_ccc = (2.0 * 1.25) / (1.25 + 1.25 + 0.25)
        self.assertAlmostEqual(res["ccc"], expected_ccc, places=12)

        # Odd count (n=3) with varying diffs
        res_odd = mod.compute_platform_concordance([0.0, 1.0, 2.0], [0.1, 1.3, 1.8])
        self.assertAlmostEqual(res_odd["median_abs_diff"], 0.2, places=12)
        self.assertAlmostEqual(res_odd["bias"], (0.1 + 0.3 - 0.2) / 3.0, places=12)

    def test_zero_variance_edge_cases(self) -> None:
        ident = mod.compute_platform_concordance([2.0, 2.0, 2.0], [2.0, 2.0, 2.0])
        self.assertEqual(ident["ccc"], 1.0)
        self.assertIsNone(ident["pearson_r"])

        shifted = mod.compute_platform_concordance([2.0, 2.0, 2.0], [3.0, 3.0, 3.0])
        self.assertEqual(shifted["ccc"], 0.0)
        self.assertIsNone(shifted["pearson_r"])
        self.assertAlmostEqual(shifted["bias"], 1.0, places=12)


class CovariateDiagnosticsAndAuditTests(unittest.TestCase):
    def test_rejects_insufficient_cases_or_controls(self) -> None:
        rows = (
            _pair(1, case_status="case")
            + _pair(2, case_status="control")
            + _pair(3, case_status="control")
        )
        specimens = mod.build_paired_specimens(mod.validate_paired_records(rows))
        with self.assertRaisesRegex(ValueError, "at least 2 case specimens and 2 control"):
            mod.compute_covariate_diagnostics(specimens)

    def test_constant_age_zero_variance_smd_and_rank_deficiency(self) -> None:
        # Constant chronological_age triggers age_fit_ok=False, zero-variance SMD branches,
        # and singular VIF / rank-deficient design.
        rows: list[dict[str, object]] = []
        for idx in range(6):
            is_case = idx < 3
            status = "case" if is_case else "control"
            # Identical cell proportions across cases (A=0.6, B=0.4) vs controls (A=0.3, B=0.7)
            # produces pooled_sd == 0 with non-zero diff (smd=None, imbalanced=True),
            # while constant chronological_age=10.0 produces pooled_sd == 0 with diff == 0 (smd=0.0).
            cells = {"A": 0.6, "B": 0.4} if is_case else {"A": 0.3, "B": 0.7}
            epi = 10.0 + idx * 0.4
            rows.extend(
                _pair(
                    idx + 1,
                    case_status=status,
                    chronological_age=10.0,
                    hm450_epi=epi,
                    epic_epi=epi + 0.02,
                    hm450_m=0.5 + (0.8 if is_case else 0.0) + 0.1 * idx,
                    epic_m=0.5 + (0.8 if is_case else 0.0) + 0.1 * idx + 0.01,
                    hm450_cells=cells,
                    epic_cells=cells,
                )
            )

        report = mod.evaluate_e1_covariate_audit(rows)
        diag = report["covariate_diagnostics"]
        self.assertFalse(diag["design_full_rank"])
        self.assertIsNone(diag["adjusted_case_effect"])
        self.assertIsNone(diag["max_vif_observed"])
        self.assertIsNone(diag["max_abs_smd_observed"])
        self.assertEqual(report["disposition"], "held_collinear_overadjustment")
        self.assertIn(
            "covariate adjustment design matrix is rank-deficient", report["blocking_reasons"]
        )

        by_cov = {entry["covariate"]: entry for entry in diag["covariate_balance"]}
        self.assertEqual(by_cov["chronological_age"]["smd"], 0.0)
        self.assertFalse(by_cov["chronological_age"]["imbalanced"])
        self.assertIsNone(by_cov["A"]["smd"])
        self.assertTrue(by_cov["A"]["imbalanced"])

    def test_exact_noiseless_fit_zero_se_and_zero_unadjusted_effect(self) -> None:
        # 6 specimens with 2 cell types -> 4 predictors + intercept = 5 params (df=1).
        # Target = 2.0 + 0.5 * chron_age + 0.0 * case_status -> exact fit (se=0, unadj=0).
        rows: list[dict[str, object]] = []
        ages = [4.0, 8.0, 12.0, 4.0, 8.0, 12.0]
        epi_offsets = [0.2, -0.3, 0.5, -0.1, 0.4, -0.2]
        cell_a = [0.30, 0.42, 0.35, 0.31, 0.39, 0.44]
        for idx in range(6):
            status = "case" if idx < 3 else "control"
            c_age = ages[idx]
            e_age = c_age + epi_offsets[idx]
            val_m = 2.0 + 0.5 * c_age
            cells = {"A": cell_a[idx], "B": round(1.0 - cell_a[idx], 6)}
            rows.extend(
                _pair(
                    idx + 1,
                    case_status=status,
                    chronological_age=c_age,
                    hm450_epi=e_age,
                    epic_epi=e_age,
                    hm450_m=val_m,
                    epic_m=val_m,
                    hm450_cells=cells,
                    epic_cells=cells,
                )
            )
        report = mod.evaluate_e1_covariate_audit(rows)
        diag = report["covariate_diagnostics"]
        self.assertTrue(diag["design_full_rank"])
        self.assertEqual(diag["residual_df"], 1)
        self.assertIsNone(diag["adjusted_t_stat"])
        self.assertIsNone(diag["adjusted_z_p"])
        self.assertIsNone(diag["effect_attenuation_ratio"])
        self.assertEqual(diag["dropped_reference_cell_type"], "B")
        self.assertIsNotNone(diag["fwl_consistency_abs_diff"])
        assert diag["fwl_consistency_abs_diff"] is not None
        self.assertLess(diag["fwl_consistency_abs_diff"], 1e-10)

    def test_ols_underdetermined_returns_false(self) -> None:
        beta, se, resid, r2, ok = mod._ols_fit([[1.0, 1.0], [0.0, 1.0]], [1.0, 2.0])
        self.assertFalse(ok)
        self.assertEqual(beta, [])
        self.assertEqual(se, [])
        self.assertEqual(resid, [])
        self.assertEqual(r2, 0.0)

    def test_threshold_validation_and_age_discordance_holds(self) -> None:
        suite = mod.run_qualification_suite(seed=mod.QUALIFICATION_SEED)
        self.assertTrue(suite["all_checks_passed"])

        # Re-generate balanced records directly for threshold & age-discordance checks
        rows: list[dict[str, object]] = []
        for idx in range(10):
            status = "case" if idx < 5 else "control"
            c_age = 5.0 + (idx % 5) * 2.0
            e_age = c_age + (0.3 if idx % 2 == 0 else -0.2)
            cell_a = 0.32 + 0.03 * ((idx * 3) % 5)
            cells = {"A": round(cell_a, 6), "B": round(1.0 - cell_a, 6)}
            m_val = 0.2 + (1.0 if status == "case" else 0.0) + 0.05 * c_age
            rows.extend(
                _pair(
                    idx + 1,
                    case_status=status,
                    chronological_age=c_age,
                    hm450_epi=e_age,
                    epic_epi=e_age + 3.0,  # Large epigenetic age bias (> 1.5) & lowers CCC
                    hm450_m=m_val,
                    epic_m=m_val + 0.01,
                    hm450_cells=cells,
                    epic_cells=cells,
                )
            )

        age_disc = mod.evaluate_e1_covariate_audit(rows)
        self.assertEqual(age_disc["disposition"], "held_platform_discordance")
        self.assertTrue(
            any("epigenetic_age ccc=" in reason for reason in age_disc["blocking_reasons"])
        )
        self.assertTrue(
            any("epigenetic_age |bias|=" in reason for reason in age_disc["blocking_reasons"])
        )

        # Invalid thresholds rejected fail-closed
        with self.assertRaisesRegex(ValueError, "min_ccc"):
            mod.evaluate_e1_covariate_audit(rows, min_ccc=0.0)
        with self.assertRaisesRegex(ValueError, "min_ccc"):
            mod.evaluate_e1_covariate_audit(rows, min_ccc=1.2)
        with self.assertRaisesRegex(ValueError, "max_abs_bias"):
            mod.evaluate_e1_covariate_audit(rows, max_abs_bias=0.0)
        with self.assertRaisesRegex(ValueError, "min_age_ccc"):
            mod.evaluate_e1_covariate_audit(rows, min_age_ccc=-0.1)
        with self.assertRaisesRegex(ValueError, "max_age_abs_bias"):
            mod.evaluate_e1_covariate_audit(rows, max_age_abs_bias=-1.0)
        with self.assertRaisesRegex(ValueError, "max_vif"):
            mod.evaluate_e1_covariate_audit(rows, max_vif=0.9)
        with self.assertRaisesRegex(ValueError, "max_abs_smd"):
            mod.evaluate_e1_covariate_audit(rows, max_abs_smd=0.0)


class QualificationSuiteAndCliTests(unittest.TestCase):
    def test_suite_determinism_and_seed_guard(self) -> None:
        first = mod.run_qualification_suite(seed=mod.QUALIFICATION_SEED)
        second = mod.run_qualification_suite(seed=mod.QUALIFICATION_SEED)
        self.assertEqual(first, second)
        self.assertTrue(first["all_checks_passed"])
        self.assertFalse(first["promotes_t02_results"])
        self.assertFalse(first["admits_real_cohorts"])
        self.assertEqual(
            set(first["scenarios"].keys()),
            {
                "balanced_concordant_pass",
                "collinear_cell_age_overadjustment",
                "platform_bias_discordance",
                "platform_noise_low_ccc_discordance",
            },
        )
        with self.assertRaisesRegex(ValueError, "seed must be an integer"):
            mod.run_qualification_suite(seed=True)  # type: ignore[arg-type]

    def test_fmt_opt_and_readme_md013_limit(self) -> None:
        self.assertEqual(mod._fmt_opt(None), "singular")
        self.assertEqual(mod._fmt_opt(1.23456, 3), "1.235")

        suite = mod.run_qualification_suite(seed=mod.QUALIFICATION_SEED)
        readme = mod.render_readme(suite)
        for line_no, line in enumerate(readme.splitlines(), 1):
            self.assertLessEqual(
                len(line),
                80,
                f"README line {line_no} exceeds 80 chars ({len(line)}): {line!r}",
            )

    def test_cli_artifact_write_overwrite_refusal_force_and_symlink_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "qual-out"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = mod.main(["--out-dir", str(out_dir), "--seed", str(mod.QUALIFICATION_SEED)])
            self.assertEqual(rc, 0)
            receipt = json.loads(buf.getvalue())
            self.assertTrue(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_t02_results"])
            self.assertFalse(receipt["admits_real_cohorts"])

            expected_files = (
                "t02-e1-covariate-qualification.json",
                "method-spec.json",
                "README.md",
            )
            for name in expected_files:
                self.assertTrue((out_dir / name).is_file())

            # Strict overwrite refusal without --force
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(out_dir)

            # Overwrite succeeds with --force and yields identical hashes
            buf_force = io.StringIO()
            with redirect_stdout(buf_force):
                rc_force = mod.main(
                    ["--out-dir", str(out_dir), "--seed", str(mod.QUALIFICATION_SEED), "--force"]
                )
            self.assertEqual(rc_force, 0)
            receipt_force = json.loads(buf_force.getvalue())
            self.assertEqual(receipt["artifact_sha256"], receipt_force["artifact_sha256"])

            # Symlink output dir refused even with force=True
            sym_dir = root / "sym-out"
            sym_dir.symlink_to(out_dir)
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(sym_dir, force=True)

            # Symlink artifact file refused even with force=True
            (out_dir / "README.md").unlink()
            decoy = root / "decoy.md"
            decoy.write_text("decoy", encoding="utf-8")
            (out_dir / "README.md").symlink_to(decoy)
            with self.assertRaises(FileExistsError):
                mod.write_qualification_artifacts(out_dir, force=True)

    def test_cli_returns_nonzero_and_preserves_artifacts_on_failed_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "qual-fail"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = mod.main(["--out-dir", str(out_dir), "--seed", "30"])
            self.assertEqual(rc, 1)
            receipt = json.loads(buf.getvalue())
            self.assertFalse(receipt["all_checks_passed"])
            self.assertFalse(receipt["promotes_t02_results"])
            self.assertFalse(receipt["admits_real_cohorts"])
            for name in (
                "t02-e1-covariate-qualification.json",
                "method-spec.json",
                "README.md",
            ):
                artifact = out_dir / name
                self.assertTrue(artifact.is_file())
            qual = json.loads(
                (out_dir / "t02-e1-covariate-qualification.json").read_text(encoding="utf-8")
            )
            self.assertFalse(qual["all_checks_passed"])
            self.assertFalse(
                qual["scenarios"]["platform_noise_low_ccc_discordance"]["check_passed"]
            )


if __name__ == "__main__":
    unittest.main()
