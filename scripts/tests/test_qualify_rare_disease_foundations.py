"""Transport counterexamples; the hosted driver separately executes both real binaries."""

import copy
import csv
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qualify_rare_disease_foundations as boundary


def write_csv(path, header, values):
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(values)


def parser_fixture(root):
    """Invented parser output, expressly not an eBayes oracle or execution receipt."""
    source, output = root / "input", root / "received"
    source.mkdir(exist_ok=True)
    output.mkdir(exist_ok=True)
    (source / "input_contract.json").write_text(json.dumps(boundary.DECLARATION))
    write_csv(
        source / "input_log2.csv",
        ["row", *boundary.SAMPLES],
        [
            [name, *["NA" if index >= 6 or n is None else n for n in row]]
            for index, (name, row) in enumerate(
                zip(boundary.FEATURES, boundary.VALUES, strict=True)
            )
        ],
    )
    write_csv(
        source / "design.csv",
        ["row", *boundary.DESIGN],
        [[sample, 1, int(n >= 4)] for n, sample in enumerate(boundary.SAMPLES)],
    )
    write_csv(
        source / "contrasts.csv", ["row", *boundary.CONTRASTS], [["intercept", 0], ["case", 1]]
    )
    statuses = []
    for col, sample in enumerate(boundary.SAMPLES):
        for row, feature in enumerate(boundary.FEATURES):
            value = boundary.VALUES[row][col]
            flag = 3 if row == 6 else 8 if row == 7 else 4 if value is None else 1
            statuses.append(
                [
                    feature,
                    sample,
                    "NA" if value is None else value,
                    flag,
                    "NA" if row >= 6 or value is None else value,
                    boundary.SCALE,
                    "observed_corrected",
                ]
            )
    write_csv(source / "cell_status.csv", boundary.STATUS_COLUMNS, statuses)
    metadata = {
        "schema_version": 1,
        "contract_id": boundary.CONTRACT,
        "crate_version": "0.1.0",
        "purpose": "synthetic_qualification",
        "input_scale": boundary.SCALE,
        "feature_ids": boundary.FEATURES[:6],
        "sample_ids": boundary.SAMPLES,
        "design_ids": boundary.DESIGN,
        "contrast_ids": boundary.CONTRASTS,
        "layout": "contrast_major_then_feature",
        "columns": boundary.COLUMNS,
        "method": boundary.METHOD,
        "warnings": [],
    }
    (output / "metadata.json").write_text(json.dumps(metadata))
    values = []
    for n, feature in enumerate(boundary.FEATURES):
        if n >= 6:
            continue
        estimate = boundary.ESTIMATES[n]
        unscaled = math.sqrt(7 / 12 if n == 5 else 1 / 2)
        moderated = unscaled * 2
        values.append(
            [
                feature,
                "case_minus_control",
                estimate,
                unscaled,
                4,
                math.sqrt(boundary.SE_SQUARED[n]),
                moderated,
                5 if n == 5 else 6,
                10,
                estimate / moderated,
                0.5,
                0.5,
                estimate - 2 * moderated,
                estimate + 2 * moderated,
                "false",
                boundary.SCALE,
            ]
        )
    write_csv(output / "estimates.csv", boundary.COLUMNS, values)
    return source, output


class FoundationExchangeTests(unittest.TestCase):
    def test_producer_bh_cannot_be_relabelled_as_full_family_bh(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = parser_fixture(Path(directory))
            result = boundary.validate_output(source, output)
            self.assertEqual(result["producer_adjusted_p_values"], [0.5] * 6)
            full_bh = result["full_family_bh"]["results"]
            self.assertAlmostEqual(full_bh[0]["q_bh"], 2 / 3)
            self.assertEqual([row["q_bh"] for row in full_bh[6:]], [None, None])
            self.assertTrue(all(row["estimate"] is None for row in result["held"]))
            path = output / "estimates.csv"
            records = boundary.rows(path, boundary.COLUMNS)
            for row in records:
                row["adj_p_value"] = str(2 / 3)
            write_csv(
                path, boundary.COLUMNS, [[row[key] for key in boundary.COLUMNS] for row in records]
            )
            with self.assertRaisesRegex(ValueError, "producer BH"):
                boundary.validate_output(source, output)

    def test_negative_execution_must_match_the_expected_consumer_rejection(self):
        for code, message in [(0, ""), (1, "compiler unavailable")]:
            with self.subTest(code=code), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)

                def run(command, output=output, message=message, code=code, **kwargs):
                    if kwargs["check"]:
                        parser_fixture(output)
                    else:
                        kwargs["stdout"].write(message)
                    return subprocess.CompletedProcess(command, code)

                with (
                    patch.object(boundary, "prepare_source"),
                    patch.object(boundary.subprocess, "run", side_effect=run),
                    self.assertRaisesRegex(ValueError, "expected pinned-consumer rejection"),
                ):
                    boundary.execute(output / "checkout", "a" * 40, output)

    def test_complete_universe_and_closed_form_fixture_answers(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = parser_fixture(Path(directory))
            result = boundary.validate_output(source, output)
            self.assertEqual(result["estimable_features"], 6)
            self.assertEqual(result["held_features"], 2)
            self.assertEqual(result["closed_form_comparisons"], 24)
            self.assertEqual(
                result["cells"],
                {"cells": 64, "analysed_cells": 47, "held_measured_cells": 8, "missing_cells": 9},
            )
        # Analytic independent answers: pooled group residual sums are
        # 0.20, 0.10, 0.40, 0.625, 0.25 and 0.28; df 6,6,6,6,6,5.
        residual_sums = [0.20, 0.10, 0.40, 0.625, 0.25, 0.28]
        for n, residual in enumerate(residual_sums):
            variance = residual / (5 if n == 5 else 6) * (7 / 12 if n == 5 else 1 / 2)
            self.assertAlmostEqual(variance, boundary.SE_SQUARED[n], places=15)

    def test_input_drift_and_provenance_counterexamples(self):
        cases = [
            ("input_contract.json", lambda s: s.replace('"none"', '"present"')),
            ("input_log2.csv", lambda s: s.replace("complete_zero", "different", 1)),
            ("input_log2.csv", lambda s: s.replace("-1.3", "-1.31", 1)),
            ("design.csv", lambda s: s.replace("control_1", "different", 1)),
            ("design.csv", lambda s: s.replace("control_1,1,0", "control_1,1,1", 1)),
            ("contrasts.csv", lambda s: s.replace("case,1", "case,-1", 1)),
            ("cell_status.csv", lambda s: s.replace("complete_zero", "wrong", 1)),
            ("cell_status.csv", lambda s: s.replace("log2_methylation_odds", "beta", 1)),
            ("cell_status.csv", lambda s: s.replace("observed_corrected", "imputed", 1)),
            ("cell_status.csv", lambda s: s.replace("-1.3,1,-1.3", "-1.31,1,-1.3", 1)),
            ("cell_status.csv", lambda s: s.replace("-1.3,1,-1.3", "-1.3,1,-1.31", 1)),
            ("cell_status.csv", lambda s: s.replace("-2.0,3,NA", "-2.0,1,NA", 1)),
            ("cell_status.csv", lambda s: "\n".join(s.splitlines()[:-1]) + "\n"),
            ("cell_status.csv", lambda s: s.replace("source_value", "source", 1)),
            (
                "cell_status.csv",
                lambda s: s.replace("observed_corrected", "observed_corrected,extra", 1),
            ),
        ]
        for filename, mutation in cases:
            with self.subTest(filename=filename, mutation=mutation):
                with tempfile.TemporaryDirectory() as directory:
                    source, output = parser_fixture(Path(directory))
                    path = source / filename
                    before = path.read_text()
                    after = mutation(before)
                    self.assertNotEqual(before, after)
                    path.write_text(after)
                    with self.assertRaises(ValueError):
                        boundary.validate_output(source, output)

    def test_rejects_incomplete_or_corrupt_received_numeric_contract(self):
        corruptions = [
            (0, "feature_id", "wrong"),
            (0, "contrast_id", "wrong"),
            (0, "input_scale", "beta"),
            (0, "non_estimable", "true"),
            (0, "ordinary_se", "1.4142135623730951"),
            (1, "estimate", "0.6"),
            (1, "df_residual", "7"),
            (1, "s2_post", "NaN"),
            (1, "p_value", "-0.1"),
            (1, "t", "0.6"),
        ]
        for index, field, value in corruptions:
            with self.subTest(field=field, index=index):
                with tempfile.TemporaryDirectory() as directory:
                    source, output = parser_fixture(Path(directory))
                    path = output / "estimates.csv"
                    records = boundary.rows(path, boundary.COLUMNS)
                    records[index][field] = value
                    write_csv(
                        path,
                        boundary.COLUMNS,
                        [[row[key] for key in boundary.COLUMNS] for row in records],
                    )
                    with self.assertRaises(ValueError):
                        boundary.validate_output(source, output)
        with tempfile.TemporaryDirectory() as directory:
            source, output = parser_fixture(Path(directory))
            path = output / "estimates.csv"
            path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")
            with self.assertRaisesRegex(ValueError, "incomplete"):
                boundary.validate_output(source, output)

    def test_metadata_type_warnings_and_duplicate_keys_fail_closed(self):
        for key, value in (
            ("schema_version", True),
            ("warnings", [1]),
            ("warnings", "warning"),
            ("input_scale", "beta"),
        ):
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as directory:
                source, output = parser_fixture(Path(directory))
                path = output / "metadata.json"
                metadata = json.loads(path.read_text())
                metadata[key] = value
                path.write_text(json.dumps(metadata))
                with self.assertRaises(ValueError):
                    boundary.validate_output(source, output)
        with tempfile.TemporaryDirectory() as directory:
            source, output = parser_fixture(Path(directory))
            (output / "metadata.json").write_text('{"schema_version":1,"schema_version":1}')
            with self.assertRaisesRegex(ValueError, "duplicate JSON"):
                boundary.validate_output(source, output)

    def test_execution_records_both_processes_and_removes_override_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            seen = []

            def run(command, **kwargs):
                seen.append(command)
                self.assertNotIn("LIMMA_FRESH_REFERENCE_DIR", kwargs["env"])
                self.assertNotIn("MD_GOLDEN_CORPUS_DIR", kwargs["env"])
                if len(seen) == 1:
                    parser_fixture(output)
                if not kwargs["check"]:
                    kwargs["stdout"].write(
                        "named v1 requires positive residual degrees of freedom for every feature"
                    )
                    return subprocess.CompletedProcess(command, 1)
                return subprocess.CompletedProcess(command, 0)

            with (
                patch.object(boundary, "prepare_source") as prepare,
                patch.object(boundary, "check_source") as check,
                patch.object(boundary.subprocess, "run", side_effect=run),
                patch.dict(
                    boundary.os.environ,
                    {"LIMMA_FRESH_REFERENCE_DIR": "bad", "MD_GOLDEN_CORPUS_DIR": "bad"},
                ),
            ):
                result = boundary.execute(output / "checkout", "a" * 40, output)
            prepare.assert_called_once()
            check.assert_called_once()
            self.assertEqual(len(seen), 3)
            self.assertIn("export_named_input", seen[0])
            self.assertIn("export_named", seen[1])
            self.assertEqual(len(result["artifacts"]), 14)

    def test_main_success_failure_and_nonoverwriting_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in boundary.SOURCE_PATHS:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("synthetic parser test source")
            for n, error in enumerate(
                (
                    None,
                    ValueError("rejected"),
                    OSError("missing"),
                    subprocess.CalledProcessError(1, ["cargo"]),
                    subprocess.TimeoutExpired(["cargo"], 1200),
                )
            ):
                output = root / "artifacts/verification" / str(n)
                with (
                    patch.object(boundary, "ROOT", root),
                    patch.object(boundary, "git", return_value="b" * 40),
                    patch.object(boundary, "read_manifest", return_value="a" * 40),
                    patch.object(boundary, "execute", return_value={}, side_effect=error),
                    redirect_stdout(io.StringIO()),
                ):
                    code = boundary.main(
                        ["--output", str(output), "--checkout", str(root / "checkout")]
                    )
                    self.assertEqual(code, int(error is not None))
                    receipt = json.loads((output / "receipt.json").read_text())
                    self.assertIn(
                        "tools/sesame-rs/crates/meth-preprocess/src/lib.rs",
                        receipt["source_sha256"],
                    )
                    self.assertFalse(receipt["scientific_admitted"])
                    self.assertFalse(receipt["production_ingestion_qualified"])
                    before = copy.deepcopy(receipt)
                    with self.assertRaises(FileExistsError):
                        boundary.main(["--output", str(output)])
                    self.assertEqual(json.loads((output / "receipt.json").read_text()), before)
            with patch.object(boundary, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "inside"):
                    boundary.main(["--output", str(root / "outside")])
                (root / "artifacts/verification/link").symlink_to(root / "artifacts/verification/0")
                with self.assertRaisesRegex(ValueError, "symlinks"):
                    boundary.main(["--output", str(root / "artifacts/verification/link/new")])


if __name__ == "__main__":
    unittest.main()
