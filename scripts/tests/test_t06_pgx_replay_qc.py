"""Offline unit tests for T06 PGx replay harness and GSE240503 early-VIT QC qualification."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import t06_pgx_replay_qc as t06


def _sha256_of_row(row: dict[str, object], sha256_field: str = "sha256") -> str:
    """Compute SHA-256 of row content excluding the sha256 field."""
    content = {k: v for k, v in row.items() if k != sha256_field}
    content_bytes = json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(content_bytes).hexdigest()


def _pgx_simple_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "source_id": "cpic",
        "source_version": "2026-10-26",
        "sha256": "",
        "gene": "CYP2D6",
        "allele": "*1",
        "diplotype": "*1/*1",
        "phenotype": "Normal Metabolizer",
        "function": "normal",
        "activity_score": "1.0",
        "evidence_level": "A",
    }
    base.update(overrides)
    base["sha256"] = _sha256_of_row(base)
    return base


def _pgx_literal_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "source_id": "cpic",
        "source_version": "2026-10-26",
        "sha256": "",
        "gene": "CYP2C19",
        "guidance_text": "Consider alternative therapy for poor metabolizers",
        "clinical_recommendation": "true",
        "disposition": "literal_only_held",
    }
    base.update(overrides)
    base["sha256"] = _sha256_of_row(base)
    return base


def _vit_sample_row(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "sample_id": "S1",
        "person_id": "P1",
        "visit": "baseline",
        "batch": "B1",
        "timepoint_hours": "0",
        "assay_type": "RNA-seq",
    }
    base.update(overrides)
    return base


def _write_csv(path: Path, rows: list[dict[str, object]], fields: tuple[str, ...]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class T06PgxReplayQcTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        import shutil

        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_pgx_simple_rows_load_and_validate(self) -> None:
        rows = [
            _pgx_simple_row(gene="CYP2D6", allele="*1"),
            _pgx_simple_row(gene="CYP2D6", allele="*4", activity_score="0.0"),
        ]
        path = self.tmpdir / "simple.csv"
        _write_csv(path, rows, t06.PGX_SIMPLE_ROW_FIELDS)

        loaded = t06._load_pgx_simple_rows(path)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded[0]["gene"], "CYP2D6")
        self.assertEqual(loaded[1]["allele"], "*4")

    def test_pgx_literal_held_rows_load_and_validate(self) -> None:
        rows = [
            _pgx_literal_row(gene="CYP2C19"),
            _pgx_literal_row(gene="TPMT", guidance_text="Reduce dose"),
        ]
        path = self.tmpdir / "literal.csv"
        _write_csv(path, rows, t06.PGX_LITERAL_HELD_FIELDS)

        loaded = t06._load_pgx_literal_held_rows(path)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded[0]["disposition"], "literal_only_held")

    def test_pgx_safety_violation_personal_genotype(self) -> None:
        rows = [_pgx_simple_row(gene="CYP2D6", allele="personal_genotype_marker")]
        path = self.tmpdir / "bad.csv"
        _write_csv(path, rows, t06.PGX_SIMPLE_ROW_FIELDS)

        with self.assertRaises(t06.SafetyViolation):
            t06._load_pgx_simple_rows(path)

    def test_pgx_safety_violation_clinical_recommendation(self) -> None:
        # For simple_reference rows, clinical_recommendation in values should be rejected
        rows = [_pgx_simple_row(gene="CYP2D6", phenotype="clinical_recommendation")]
        path = self.tmpdir / "bad.csv"
        _write_csv(path, rows, t06.PGX_SIMPLE_ROW_FIELDS)

        with self.assertRaises(t06.SafetyViolation):
            t06._load_pgx_simple_rows(path)

        # For literal_held rows, clinical guidance text is expected and allowed
        rows = [_pgx_literal_row(gene="CYP2C19", guidance_text="Recommend dose adjustment")]
        path = self.tmpdir / "ok.csv"
        _write_csv(path, rows, t06.PGX_LITERAL_HELD_FIELDS)

        loaded = t06._load_pgx_literal_held_rows(path)
        self.assertEqual(len(loaded), 1)

    def test_pgx_sha256_mismatch(self) -> None:
        rows = [_pgx_simple_row(gene="CYP2D6")]
        # Corrupt the SHA-256
        rows[0]["sha256"] = "wrong_hash"
        path = self.tmpdir / "bad.csv"
        _write_csv(path, rows, t06.PGX_SIMPLE_ROW_FIELDS)

        with self.assertRaises(ValueError):
            t06._load_pgx_simple_rows(path)

    def test_run_pgx_replay_aggregates_correctly(self) -> None:
        simple_rows = [
            _pgx_simple_row(gene="CYP2D6", allele="*1", activity_score="1.0", evidence_level="A"),
            _pgx_simple_row(gene="CYP2D6", allele="*4", activity_score="0.0", evidence_level="A"),
            _pgx_simple_row(
                gene="DPYD",
                allele="*2A",
                activity_score="0.5",
                evidence_level="B",
                source_id="clinpgx",
            ),
        ]
        literal_rows = [
            _pgx_literal_row(gene="CYP2C19"),
            _pgx_literal_row(gene="TPMT"),
        ]
        simple_path = self.tmpdir / "simple.csv"
        literal_path = self.tmpdir / "literal.csv"
        out_dir = self.tmpdir / "out"
        _write_csv(simple_path, simple_rows, t06.PGX_SIMPLE_ROW_FIELDS)
        _write_csv(literal_path, literal_rows, t06.PGX_LITERAL_HELD_FIELDS)

        result = t06.run_pgx_replay(simple_path, literal_path, out_dir=out_dir, overwrite=True)

        self.assertEqual(result.total_rows, 5)
        self.assertEqual(result.simple_rows, 3)
        self.assertEqual(result.literal_held_rows, 2)
        self.assertEqual(result.unique_sources, 2)
        self.assertEqual(len(result.sha256_digests), 5)
        self.assertEqual(set(result.genes.keys()), {"CYP2D6", "DPYD", "CYP2C19", "TPMT"})
        self.assertEqual(result.evidence_levels, {"A": 2, "B": 1})
        self.assertEqual(result.activity_scores, {"1.0": 1, "0.0": 1, "0.5": 1})

        out_file = out_dir / "pgx-replay.json"
        self.assertTrue(out_file.exists())
        data = json.loads(out_file.read_text())
        self.assertEqual(data["simple_rows"], 3)
        self.assertEqual(data["literal_held_rows"], 2)

    def test_pgx_replay_overwrite_refusal(self) -> None:
        simple_rows = [_pgx_simple_row()]
        literal_rows = [_pgx_literal_row()]
        simple_path = self.tmpdir / "simple.csv"
        literal_path = self.tmpdir / "literal.csv"
        out_dir = self.tmpdir / "out"
        _write_csv(simple_path, simple_rows, t06.PGX_SIMPLE_ROW_FIELDS)
        _write_csv(literal_path, literal_rows, t06.PGX_LITERAL_HELD_FIELDS)

        t06.run_pgx_replay(simple_path, literal_path, out_dir=out_dir, overwrite=True)
        with self.assertRaises(FileExistsError):
            t06.run_pgx_replay(simple_path, literal_path, out_dir=out_dir, overwrite=False)

    def test_vit_samples_load_and_validate(self) -> None:
        rows = [
            _vit_sample_row(
                sample_id="S1", person_id="P1", visit="baseline", batch="B1", timepoint_hours="0"
            ),
            _vit_sample_row(
                sample_id="S2", person_id="P1", visit="Day7", batch="B1", timepoint_hours="168"
            ),
        ]
        path = self.tmpdir / "samples.csv"
        _write_csv(path, rows, t06.VIT_SAMPLE_FIELDS)

        loaded = t06._load_vit_samples(path)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded[0]["person_id"], "P1")

    def test_vit_safety_violation_toxin_activity(self) -> None:
        rows = [_vit_sample_row(sample_id="S1", person_id="P1", batch="toxin_activity_batch")]
        path = self.tmpdir / "bad.csv"
        _write_csv(path, rows, t06.VIT_SAMPLE_FIELDS)

        with self.assertRaises(t06.SafetyViolation):
            t06._load_vit_samples(path)

    def test_load_vit_expression(self) -> None:
        samples = [
            _vit_sample_row(sample_id="S1", person_id="P1"),
            _vit_sample_row(sample_id="S2", person_id="P1"),
        ]
        sample_path = self.tmpdir / "samples.csv"
        _write_csv(sample_path, samples, t06.VIT_SAMPLE_FIELDS)

        genes = ["GENE1", "GENE2"]
        sample_ids = ["S1", "S2"]
        expr_path = self.tmpdir / "expr.csv"
        with expr_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["gene_symbol", *sample_ids])
            for gene in genes:
                writer.writerow([gene, "10.5", "11.0"])

        expr_rows = t06._load_vit_expression(expr_path, {"S1", "S2"})
        self.assertEqual(expr_rows[0][0], "GENE1")
        self.assertEqual(len(expr_rows), 2)

    def test_run_vit_qc_checks(self) -> None:
        samples = [
            _vit_sample_row(
                sample_id="S1", person_id="P1", visit="baseline", batch="B1", timepoint_hours="0"
            ),
            _vit_sample_row(
                sample_id="S2", person_id="P1", visit="Day7", batch="B1", timepoint_hours="168"
            ),
            _vit_sample_row(
                sample_id="S3", person_id="P2", visit="baseline", batch="B1", timepoint_hours="0"
            ),
            _vit_sample_row(
                sample_id="S4", person_id="P2", visit="Day7", batch="B2", timepoint_hours="168"
            ),
            _vit_sample_row(
                sample_id="S5", person_id="P3", visit="baseline", batch="B2", timepoint_hours="0"
            ),
            _vit_sample_row(
                sample_id="S6", person_id="P3", visit="Day7", batch="B2", timepoint_hours="168"
            ),
        ]
        sample_path = self.tmpdir / "samples.csv"
        _write_csv(sample_path, samples, t06.VIT_SAMPLE_FIELDS)

        genes = ["GENE1", "GENE2", "GENE3"]
        sample_ids = [s["sample_id"] for s in samples]
        expr_path = self.tmpdir / "expr.csv"
        with expr_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["gene_symbol", *sample_ids])
            for gene in genes:
                writer.writerow([gene, *[str(10.5)] * len(sample_ids)])

        out_dir = self.tmpdir / "out"
        result = t06.run_vit_qc(sample_path, expr_path, out_dir=out_dir, overwrite=True)

        self.assertEqual(result.total_samples, 6)
        self.assertEqual(result.unique_persons, 3)
        self.assertEqual(result.unique_batches, 2)
        self.assertEqual(result.visits, {"baseline": 3, "Day7": 3})
        self.assertEqual(result.timepoints, {"0": 3, "168": 3})
        self.assertEqual(len(result.duplicate_subject_timepoint), 0)
        self.assertEqual(len(result.missingness_threshold_breaches), 0)
        self.assertGreaterEqual(result.cramers_v_batch_timepoint, 0.0)
        self.assertEqual(len(result.complete_separation_flags), 0)

        out_file = out_dir / "vit-qc.json"
        self.assertTrue(out_file.exists())
        data = json.loads(out_file.read_text())
        self.assertEqual(data["total_samples"], 6)
        self.assertEqual(data["unique_persons"], 3)

    def test_vit_qc_duplicate_subject_timepoint(self) -> None:
        samples = [
            _vit_sample_row(
                sample_id="S1", person_id="P1", visit="baseline", batch="B1", timepoint_hours="0"
            ),
            _vit_sample_row(
                sample_id="S2", person_id="P1", visit="baseline", batch="B1", timepoint_hours="0"
            ),  # duplicate
            _vit_sample_row(
                sample_id="S3", person_id="P1", visit="Day7", batch="B1", timepoint_hours="168"
            ),
        ]
        sample_path = self.tmpdir / "samples.csv"
        _write_csv(sample_path, samples, t06.VIT_SAMPLE_FIELDS)

        sample_ids = [s["sample_id"] for s in samples]
        expr_path = self.tmpdir / "expr.csv"
        with expr_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["gene_symbol", *sample_ids])
            writer.writerow(["GENE1", "10.0", "10.0", "11.0"])

        out_dir = self.tmpdir / "out"
        result = t06.run_vit_qc(sample_path, expr_path, out_dir=out_dir, overwrite=True)

        self.assertEqual(len(result.duplicate_subject_timepoint), 1)
        self.assertEqual(result.duplicate_subject_timepoint[0], ("P1", "baseline"))

    def test_vit_qc_missingness_breach(self) -> None:
        samples = [
            _vit_sample_row(
                sample_id="S1", person_id="P1", visit="baseline", batch="B1", timepoint_hours="0"
            ),
            _vit_sample_row(
                sample_id="S2", person_id="", visit="Day7", batch="B1", timepoint_hours="168"
            ),  # missing person_id
        ]
        sample_path = self.tmpdir / "samples.csv"
        _write_csv(sample_path, samples, t06.VIT_SAMPLE_FIELDS)

        sample_ids = [s["sample_id"] for s in samples]
        expr_path = self.tmpdir / "expr.csv"
        with expr_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["gene_symbol", *sample_ids])
            writer.writerow(["GENE1", "10.0", "11.0"])

        out_dir = self.tmpdir / "out"
        result = t06.run_vit_qc(
            sample_path, expr_path, out_dir=out_dir, overwrite=True, missingness_threshold=0.0
        )

        self.assertIn("person_id", result.missingness_threshold_breaches)

    def test_cramers_v_computation(self) -> None:
        # Perfect association: each batch only in one timepoint
        contingency = [[5, 0], [0, 5]]
        v = t06._cramers_v(contingency)
        self.assertAlmostEqual(v, 1.0, places=3)

        # No association
        contingency = [[3, 2], [2, 3]]
        v = t06._cramers_v(contingency)
        self.assertLess(v, 0.3)

        # Empty
        v = t06._cramers_v([])
        self.assertEqual(v, 0.0)

        # Single row/col
        v = t06._cramers_v([[5]])
        self.assertEqual(v, 0.0)

    def test_generate_synthetic_pgx_fixtures(self) -> None:
        out_dir = self.tmpdir / "fixtures"
        simple_path, literal_path = t06.generate_synthetic_pgx_fixtures(out_dir)

        self.assertTrue(simple_path.exists())
        self.assertTrue(literal_path.exists())

        simple_rows = t06._load_pgx_simple_rows(simple_path)
        literal_rows = t06._load_pgx_literal_held_rows(literal_path)

        self.assertEqual(len(simple_rows), 3)
        self.assertEqual(len(literal_rows), 2)

    def test_generate_synthetic_vit_fixtures(self) -> None:
        out_dir = self.tmpdir / "fixtures"
        sample_path, expr_path = t06.generate_synthetic_vit_fixtures(out_dir)

        self.assertTrue(sample_path.exists())
        self.assertTrue(expr_path.exists())

        samples = t06._load_vit_samples(sample_path)
        self.assertEqual(len(samples), 6)

        expr_rows = t06._load_vit_expression(expr_path, {s["sample_id"] for s in samples})
        self.assertEqual(len(expr_rows), 3)

    def test_verify_controls_passes(self) -> None:
        work_dir = self.tmpdir / "verify"
        receipt = t06.verify_controls(work_dir)

        self.assertEqual(receipt["schema_version"], 1)
        self.assertTrue(receipt["all_passed"])
        self.assertTrue(all(receipt["pgx_checks"].values()))
        self.assertTrue(all(receipt["vit_checks"].values()))

    def test_cli_pgx_replay(self) -> None:
        simple_rows = [_pgx_simple_row()]
        literal_rows = [_pgx_literal_row()]
        simple_path = self.tmpdir / "simple.csv"
        literal_path = self.tmpdir / "literal.csv"
        out_dir = self.tmpdir / "out"
        _write_csv(simple_path, simple_rows, t06.PGX_SIMPLE_ROW_FIELDS)
        _write_csv(literal_path, literal_rows, t06.PGX_LITERAL_HELD_FIELDS)

        ret = t06.main(
            [
                "pgx-replay",
                "--simple-csv",
                str(simple_path),
                "--literal-csv",
                str(literal_path),
                "--out-dir",
                str(out_dir),
                "--overwrite",
            ]
        )
        self.assertEqual(ret, 0)
        self.assertTrue((out_dir / "pgx-replay.json").exists())

    def test_cli_vit_qc(self) -> None:
        samples = [
            _vit_sample_row(
                sample_id="S1", person_id="P1", visit="baseline", batch="B1", timepoint_hours="0"
            ),
            _vit_sample_row(
                sample_id="S2", person_id="P1", visit="Day7", batch="B1", timepoint_hours="168"
            ),
        ]
        sample_path = self.tmpdir / "samples.csv"
        _write_csv(sample_path, samples, t06.VIT_SAMPLE_FIELDS)

        sample_ids = [s["sample_id"] for s in samples]
        expr_path = self.tmpdir / "expr.csv"
        with expr_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["gene_symbol", *sample_ids])
            writer.writerow(["GENE1", "10.0", "11.0"])

        out_dir = self.tmpdir / "out"
        ret = t06.main(
            [
                "vit-qc",
                "--samples-csv",
                str(sample_path),
                "--expression-csv",
                str(expr_path),
                "--out-dir",
                str(out_dir),
                "--overwrite",
            ]
        )
        self.assertEqual(ret, 0)
        self.assertTrue((out_dir / "vit-qc.json").exists())

    def test_cli_generate_fixtures(self) -> None:
        out_dir = self.tmpdir / "fixtures"
        ret = t06.main(
            [
                "generate-fixtures",
                "--out-dir",
                str(out_dir),
                "--overwrite",
            ]
        )
        self.assertEqual(ret, 0)
        self.assertTrue((out_dir / "pgx" / "pgx-simple-rows.csv").exists())
        self.assertTrue((out_dir / "vit" / "vit-samples.csv").exists())

    def test_cli_verify_controls(self) -> None:
        work_dir = self.tmpdir / "verify"
        ret = t06.main(
            [
                "verify-controls",
                "--work-dir",
                str(work_dir),
            ]
        )
        self.assertEqual(ret, 0)


if __name__ == "__main__":
    unittest.main()
