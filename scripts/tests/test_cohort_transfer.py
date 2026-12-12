"""Invented transfer arithmetic and receipt gates; process doubles are not R evidence."""

import csv
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_transfer as transfer
import test_cohort_inference as inference_tests


def row(number, effect=1, p=0.01, bh=0.02):
    return {
        "id": f"cg{number:08d}",
        "effect": str(effect),
        "ci_lower": str(effect - 1),
        "ci_upper": str(effect + 1),
        "p": str(p),
        "bh": str(bh),
    }


class TransferArithmetic(unittest.TestCase):
    def test_complete_selected_bh_with_ties_zero_one_and_order(self):
        values = [0.03, 0.001, 0.04, 0.001, 0, 1]
        expected = [0.045, 0.002, 0.048, 0.002, 0, 1]
        for actual, reference in zip(transfer.adjust_bh(values), expected, strict=True):
            self.assertAlmostEqual(actual, reference, places=14)
        self.assertEqual(transfer.adjust_bh([]), [])
        for bad in (-0.1, 1.1, math.nan, math.inf):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                transfer.adjust_bh([bad])

    def test_average_ranks_and_descriptive_correlation_limits(self):
        self.assertEqual(transfer.average_ranks([30, 10, 10, 40]), [3, 1.5, 1.5, 4])
        observed = transfer.correlations([1, 2, 3, 4], [4, 3, 2, 1])
        self.assertAlmostEqual(observed["pearson"], -1)
        self.assertAlmostEqual(observed["spearman"], -1)
        self.assertEqual(transfer.correlations([], [])["pairs"], 0)
        self.assertIn("constant", transfer.correlations([1, 1, 1], [1, 2, 3])["status"])
        for a, b in (([1], []), ([math.nan], [1]), ([math.inf], [1])):
            with self.assertRaises(ValueError):
                transfer.correlations(a, b)
        with self.assertRaises(ValueError):
            transfer.average_ranks([math.inf])

    def test_missing_discordant_zero_and_selected_family_are_distinct(self):
        discovery = [row(i) for i in range(1, 6)] + [row(6, bh=0.4)]
        replication = [row(1, 2), row(2, -2), row(3, 0), row(4, 2, p=0.5)]
        selected = [r["id"] for r in discovery[:5]]
        rows, summary = transfer.transfer_family(discovery, replication, selected)
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(len(r) == 14 for r in rows))
        self.assertEqual(summary["replication_missing"], 1)
        self.assertEqual(summary["same_direction"], 2)
        self.assertEqual(summary["opposite_direction"], 1)
        self.assertEqual(summary["zero_effect_pairs"], 1)
        self.assertEqual(summary["direction_denominator"], 3)
        self.assertAlmostEqual(summary["direction_agreement"], 2 / 3)
        self.assertEqual(rows[-1][5], "not_eligible")
        self.assertEqual(rows[-1][6:], ["NA"] * 8)
        self.assertNotEqual(rows[0][10], rows[0][11])
        self.assertEqual(summary["selected_family_bh_le_0_05"], 3)

    def test_empty_missing_and_wrong_selection(self):
        rows, summary = transfer.transfer_family([row(1, bh=0.5)], [], [])
        self.assertEqual(rows, [])
        self.assertIn("empty_selection", summary["status"])
        _, missing = transfer.transfer_family([row(1)], [], [row(1)["id"]])
        self.assertIsNone(missing["direction_agreement"])
        for discovery, replication, selected in (
            ([row(1)], [], []),
            ([row(1), row(1)], [], [row(1)["id"]]),
            ([row(1)], [row(1), row(1)], [row(1)["id"]]),
        ):
            with self.assertRaises(ValueError):
                transfer.transfer_family(discovery, replication, selected)

    def test_selected_file_schema_and_empty_list(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "selection.tsv"
            path.write_text("probe\tselected\n")
            self.assertEqual(transfer.selected_ids(path), [])
            for content in (
                "cg00000001\tTRUE\ncg00000001\tTRUE\n",
                "cg00000001\tFALSE\n",
                "other\tTRUE\n",
            ):
                path.write_text("probe\tselected\n" + content)
                with self.assertRaises(ValueError):
                    transfer.selected_ids(path)


class TransferBoundary(unittest.TestCase):
    def setUp(self):
        self.fixture = inference_tests.InferenceBoundary(methodName="runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.prepare_outputs()

    def prepare_outputs(self):
        f = self.fixture
        qualification = f.protocol / "invented-transfer-qualification.json"
        qualification.write_text(
            json.dumps(
                {
                    "scope": "invented_receipt_boundary_only_not_R_execution",
                    "downstream_transfer_source_sha256": transfer.qc.digest(
                        Path(transfer.__file__)
                    ),
                }
            )
        )
        f.n1["qualification_path"] = str(qualification)
        f.n1["qualification_sha256"] = transfer.qc.digest(qualification)
        f.rebind()
        self.assertEqual(
            f.run_inference()["status"], "completed_pending_independent_export_receiving"
        )
        self.selection, self.discovery_review = f.receiving()
        f.out = f.out.with_name(f.out.name + "-replication")
        result = f.run_inference(
            role="replication",
            discovery_freeze=self.selection,
            independent_receiving=self.discovery_review,
        )
        self.assertEqual(result["status"], "completed_pending_independent_export_receiving")
        self.replication = f.out / "replication"
        self.replication_review = f.protocol / "invented-replication-review.tsv"
        self.review = {
            "contract_id": transfer.inference.CONTRACT,
            "status": "independent_replication_export_accepted",
            "n1_sha256": transfer.qc.digest(f.n1_path),
            "admission_sha256": transfer.qc.digest(f.admission),
            "replication_receipt_sha256": transfer.qc.digest(self.replication / "receipt.tsv"),
            "selection_sha256": transfer.qc.digest(self.selection),
            "review_path": str(f.evidence),
            "review_sha256": transfer.qc.digest(f.evidence),
        }
        f.write_kv(self.replication_review, self.review)
        self.out = f.root / "data/silver/transfer"

    def run_transfer(self, **kwargs):
        kwargs.setdefault("admission_sha256", transfer.qc.digest(self.fixture.admission))
        kwargs.setdefault("n1_sha256", transfer.qc.digest(self.fixture.n1_path))
        return transfer.run(
            self.fixture.root,
            self.fixture.admission,
            self.selection,
            self.discovery_review,
            self.replication,
            self.replication_review,
            self.out,
            **kwargs,
        )

    def test_expected_governing_hashes_are_required_and_exact(self):
        for key in ("admission_sha256", "n1_sha256"):
            for value in ("", "ABC", "0" * 64):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.run_transfer(**{key: value})
        with self.assertRaises(TypeError):
            transfer.run(
                self.fixture.root,
                self.fixture.admission,
                self.selection,
                self.discovery_review,
                self.replication,
                self.replication_review,
                self.out,
            )
        self.assertFalse(self.out.exists())

    def test_individually_bound_but_different_coordinate_tables_hold_transfer(self):
        f = self.fixture
        entry = next(row for row in f.candidate["studies"] if row["series"] == "GSE116300")
        folder = f.exchange.out / entry["series"]
        features = folder / "features.tsv"
        with features.open() as stream:
            rows = list(csv.reader(stream, delimiter="\t"))
        for column in ("start0", "end0"):
            index = rows[0].index(column)
            rows[1][index] = str(int(rows[1][index]) + 1000)
        f.exchange.write_table(features, rows[0], rows[1:])
        manifest = transfer.inference.read_kv(folder / "manifest.tsv")
        manifest["features.tsv"] = transfer.qc.digest(features)
        f.write_kv(folder / "manifest.tsv", manifest)
        entry["manifest_sha256"] = transfer.qc.digest(folder / "manifest.tsv")
        for name in ("features.tsv", "manifest.tsv"):
            entry["bundle_sha256"][name] = transfer.qc.digest(folder / name)
        native = folder / "native/receipt.tsv"
        receipt = transfer.inference.read_kv(native)
        receipt["manifest_sha256"] = entry["manifest_sha256"]
        f.write_kv(native, receipt)
        entry["output_sha256"]["receipt.tsv"] = transfer.qc.digest(native)
        f.n1["replication_manifest_sha256"] = entry["manifest_sha256"]
        f.out = f.root / "data/silver/changed-coordinate-discovery"
        self.prepare_outputs()
        with self.assertRaisesRegex(ValueError, "cross-study feature identity"):
            self.run_transfer()
        self.assertFalse(self.out.exists())

    def test_actual_python_receiver_with_explicit_invented_process_records(self):
        result = self.run_transfer()
        self.assertEqual(result["status"], "completed_pending_independent_summary_review")
        self.assertFalse(result["new_effect_models_fitted"])
        self.assertEqual(result["families"]["primary"]["same_direction"], 1)
        self.assertEqual(result["families"]["primary"]["replication_eligible"], 1)
        self.assertEqual((self.out / "receipt.local.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(FileExistsError):
            self.run_transfer()

    def test_held_or_mismatched_replication_review_rejects_before_creation(self):
        for field in ("status", "n1_sha256", "admission_sha256", "selection_sha256"):
            with self.subTest(field=field):
                self.fixture.write_kv(self.replication_review, {**self.review, field: "held"})
                with self.assertRaises(ValueError):
                    self.run_transfer()
                self.assertFalse(self.out.exists())

    def test_unqualified_consumer_and_mutated_retained_export_reject(self):
        original = transfer.qc.digest
        with patch.object(transfer.qc, "digest") as digest:
            digest.side_effect = lambda path: (
                "0" * 64 if path == Path(transfer.__file__) else original(path)
            )
            with self.assertRaisesRegex(ValueError, "not frozen"):
                self.run_transfer()
        with (self.replication / "primary.tsv").open("a") as stream:
            stream.write("changed\n")
        with self.assertRaises(ValueError):
            self.run_transfer()
        self.assertFalse(self.out.exists())

    def test_private_output_and_public_route_restrictions(self):
        self.out = self.fixture.root / "public"
        with self.assertRaises(ValueError):
            self.run_transfer()
        self.out = self.fixture.root / "data/silver"
        with self.assertRaises(ValueError):
            self.run_transfer()
        with patch.object(transfer.qc, "execution_route", side_effect=ValueError("public")):
            with self.assertRaises(ValueError):
                self.run_transfer()

    def test_changed_evidence_during_summary_retains_failed_attempt(self):
        original = transfer.transfer_family

        def mutate(*args):
            value = original(*args)
            self.replication_review.write_text("changed after receiving\n")
            return value

        with patch.object(transfer, "transfer_family", side_effect=mutate):
            result = self.run_transfer()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error_type"], "ValueError")
        self.assertTrue((self.out / "receipt.local.json").exists())

    def test_bad_selected_summary_retains_failure(self):
        with patch.object(transfer, "transfer_family", side_effect=ValueError("selection")):
            result = self.run_transfer()
        self.assertEqual(result["status"], "failed")

    def test_cli_exit_status(self):
        arguments = ["cohort_transfer.py"]
        for name in (
            "admission",
            "selection",
            "discovery-review",
            "replication",
            "replication-review",
            "out",
            "admission-sha256",
            "n1-sha256",
        ):
            arguments.extend([f"--{name}", "invented"])
        for status, code in (("completed_pending_independent_summary_review", 0), ("failed", 1)):
            with (
                patch.object(sys, "argv", arguments),
                patch.object(transfer, "run", return_value={"status": status}),
                self.assertRaises(SystemExit) as caught,
            ):
                transfer.main()
            self.assertEqual(caught.exception.code, code)


if __name__ == "__main__":
    unittest.main()
