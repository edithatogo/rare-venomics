from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import venomics_v01_results as module


def lab(pid, code, value, hour=1, sample=None, censor="", boundary="", unit=None):
    return {
        "Patient ID": pid,
        "Sample ID": sample or f"invented-{pid}-{code}-{hour}",
        module.CODE: code,
        "Collection Timestamp": str(datetime(2000, 1, 1) + timedelta(hours=hour)),
        "Value": str(value),
        "Unit": unit if unit is not None else {"FIB": "g/L", "INR": "", "DD": "ug/mL"}[code],
        module.CENSOR: censor,
        "Reporting Limit / Threshold": str(boundary),
    }


def patients():
    return [
        {
            "Patient ID": pid,
            "Admission Timestamp": "2000-01-01 00:00:00",
            "Discharge Timestamp": "2000-01-03 00:00:00",
        }
        for pid in ("invented-A", "invented-B", "invented-C", "invented-D")
    ]


def panels():
    output = []
    for pid, values in (
        ("invented-A", (2, 1, 0.5)),
        ("invented-B", (1, 1.3, 2)),
        ("invented-C", (2, 1, None)),
        ("invented-D", (None, 1, 0.5)),
    ):
        for code, value in zip(module.MARKERS, values, strict=True):
            if value is not None:
                output.append(lab(pid, code, value))
    output.extend(
        [
            lab("invented-A", "FIB", 1, hour=25),
            lab("invented-C", "DD", 2, hour=24),
            lab("invented-D", "FIB", 1.5, censor="left", boundary=1.5),
            lab("invented-D", "FIB", 1, hour=48),
            lab("invented-A", "DD", 9, hour=49),
            lab("invented-A", "INR", 9, hour=-1),
        ]
    )
    return output


def aggregate_fixture():
    cells = {}
    for row in (*range(6, 12), *range(14, 19), 20):
        cells[("Table6", f"B{row}")] = f"invented stratum {row}"
        for col in "CDEKLM":
            cells[("Table6", f"{col}{row}")] = "0"
    cells[("Table6", "E20")] = "5"
    cells[("Table6", "M14")] = "n.p. "
    for row in (3, 14, 21, 27, 29, 31, 33, 39, 46, 48, 50, 52):
        for col in "CDEFGH":
            cells[("Table7", f"{col}{row}")] = "0"
    cells[("Table7", "C3")] = "2"
    cells[("Table7", "C27")] = "3"
    cells[("Table7", "H48")] = "n.p. "
    # A child is deliberately present and must not be summed with its parent.
    cells[("Table7", "C4")] = "2"
    for row in range(4, 8):
        cells[("Table9", f"A{row}")] = f"invented injury {row}"
        for col in "BCDFGH":
            cells[("Table9", f"{col}{row}")] = "0"
    del cells[("Table9", "H7")]
    return cells


def csv_cells(cells):
    text = io.StringIO()
    writer = csv.writer(text)
    writer.writerow(["sheet", "cell", "value"])
    writer.writerows((sheet, cell, value) for (sheet, cell), value in cells.items())
    return text.getvalue().encode()


class ThresholdQualification(unittest.TestCase):
    def test_hand_calculated_strict_thresholds(self):
        for code, at, below, above in (
            ("FIB", "1.5", "1.499", "1.501"),
            ("INR", "1.2", "1.199", "1.201"),
            ("DD", "1.0", "0.999", "1.001"),
        ):
            with self.subTest(code=code):
                self.assertEqual(module.measurement_state(lab("fixture", code, at)), "negative")
                expected = ("positive", "negative") if code == "FIB" else ("negative", "positive")
                self.assertEqual(
                    tuple(
                        module.measurement_state(lab("fixture", code, x)) for x in (below, above)
                    ),
                    expected,
                )

    def test_interval_bounds_and_boundary_equality(self):
        for code, value, direction, expected in [
            ("FIB", 0.2, "left", "positive"),
            ("FIB", 1.5, "left", "indeterminate"),
            ("FIB", 1.5, "right", "negative"),
            ("FIB", 1.0, "right", "indeterminate"),
            ("INR", 13.3, "right", "positive"),
            ("INR", 1.2, "right", "indeterminate"),
            ("INR", 1.2, "left", "negative"),
            ("DD", 2, "left", "indeterminate"),
        ]:
            with self.subTest(code=code, value=value, direction=direction):
                self.assertEqual(
                    module.measurement_state(
                        lab("fixture", code, value, censor=direction, boundary=value)
                    ),
                    expected,
                )

    def test_unavailable_and_invalid_measurements(self):
        self.assertEqual(module.measurement_state(lab("fixture", "INR", "-----")), "unmeasured")
        for row in [
            lab("fixture", "INR", "NaN"),
            lab("fixture", "DD", "Infinity"),
            lab("fixture", "FIB", 1, censor="left", boundary=2),
            lab("fixture", "FIB", "-----", censor="left", boundary=1),
            lab("fixture", "INR", 1, censor="unexpected"),
            lab("fixture", "DD", 1, unit="FEU"),
        ]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                module.measurement_state(row)
        self.assertEqual(
            module.measurement_state(lab("fixture", "INR", 1, censor="none")), "negative"
        )

    def test_any_positive_with_unknowns_and_nonpositive_missing(self):
        self.assertEqual(module.window_state(["negative", "unmeasured"]), "indeterminate")
        self.assertEqual(module.window_state(["unmeasured"]), "unmeasured")
        self.assertEqual(module.window_state([]), "unmeasured")
        self.assertEqual(module.window_state(["positive", "indeterminate", "negative"]), "positive")


class FinitePatientQualification(unittest.TestCase):
    def test_hand_calculated_complete_family_and_time_boundaries(self):
        result = module.ascertainment(patients(), panels())
        self.assertEqual(
            result["window_summaries"]["first_24h"]["categories"],
            {"0": 1, "1": 0, "2": 0, "3": 1, "unassessable": 2},
        )
        self.assertEqual(
            result["window_summaries"]["inpatient"]["categories"],
            {"0": 0, "1": 3, "2": 0, "3": 1, "unassessable": 0},
        )
        self.assertEqual(
            result["composite_transition_paired_evaluable"]["counts"],
            [[0, 1, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 1]],
        )
        self.assertEqual(
            result["paired_evaluable_flag_count_change"],
            {"increased": 1, "same": 1, "decreased": 0, "denominator": 2},
        )
        self.assertEqual(
            result["excluded_selected_marker_records"],
            {"after_discharge": 1, "before_admission": 1},
        )
        self.assertEqual(result["availability"]["48_72h"]["still_inpatient_at_window_start"], 4)
        self.assertEqual(result["availability"]["48_72h"]["numeric_measurement_present"]["FIB"], 1)
        self.assertEqual(result["availability"]["first_24h"]["all_three_numeric_present"], 3)
        self.assertEqual(result["window_summaries"]["first_24h"]["evaluable_denominator"], 2)
        self.assertEqual(sum(map(sum, result["composite_transition_all_patients"]["counts"])), 4)

    def test_row_order_and_repeated_samples_cannot_reweight_people(self):
        rows = panels()
        result = module.ascertainment(patients(), rows)
        repeated = copy.deepcopy(rows[0])
        repeated["Sample ID"] = "invented-second-same-time-sample"
        self.assertEqual(
            module.ascertainment(list(reversed(patients())), list(reversed(rows))), result
        )
        self.assertEqual(module.ascertainment(patients(), rows + [repeated]), result)
        discordant = copy.deepcopy(rows[0])
        discordant["Sample ID"] = "invented-disagreeing-sample"
        discordant["Value"] = "0.5"
        changed = module.ascertainment(patients(), rows + [discordant])
        self.assertEqual(changed["window_summaries"]["first_24h"]["categories"]["1"], 1)

    def test_keys_and_nonselected_analyte(self):
        people, rows = patients(), panels()
        for p, r in [
            (people + people[:1], rows),
            (people, rows + rows[:1]),
            (people[1:], rows),
            ([], rows),
        ]:
            with self.subTest(p=p), self.assertRaises(ValueError):
                module.ascertainment(p, r)
        changed = copy.deepcopy(people)
        changed[0]["Discharge Timestamp"] = "1999-12-31 00:00:00"
        with self.assertRaises(ValueError):
            module.ascertainment(changed, rows)
        unselected = copy.deepcopy(rows[0])
        unselected[module.CODE] = "unselected"
        unselected["Value"] = "not numeric"
        self.assertEqual(
            module.ascertainment(people, rows + [unselected]), module.ascertainment(people, rows)
        )

    def test_all_missing_and_positive_nested_invariant(self):
        result = module.ascertainment(patients(), [])
        self.assertEqual(result["window_summaries"]["inpatient"]["categories"]["unassessable"], 4)
        self.assertEqual(result["composite_transition_paired_evaluable"]["denominator"], 0)
        # Deliberate broken classification challenges the runtime nested-window guard.
        with patch.object(
            module, "window_state", side_effect=["positive"] * 12 + ["negative"] * 48
        ):
            with self.assertRaisesRegex(ValueError, "lost positivity"):
                module.ascertainment(patients(), [])


class PublishedTableQualification(unittest.TestCase):
    def test_partition_does_not_double_count_and_preserves_suppression(self):
        result = module.australian_tables(csv_cells(aggregate_fixture()))
        self.assertEqual(result["venomous_administrative_case_total"], 5)
        self.assertEqual(len(result["Table6"]), 12)
        self.assertEqual(len(result["Table7"]), 12)
        self.assertEqual(len(result["Table9"]), 4)
        self.assertEqual(result["Table6"][6]["crude_rates_K_L_M_male_female_persons"]["M"], "n.p. ")
        self.assertEqual(
            result["Table9"][-1]["published_percent_F_G_H_male_female_persons"]["H"], ""
        )
        self.assertEqual(result["selected_table_suppression_cells"], 2)

    def test_wrong_partition_and_duplicate_source_cell_rejected(self):
        fixture = aggregate_fixture()
        fixture[("Table7", "C3")] = "3"
        with self.assertRaisesRegex(ValueError, "partition"):
            module.australian_tables(csv_cells(fixture))
        raw = csv_cells(aggregate_fixture()) + b"Table6,E20,5\r\n"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            module.australian_tables(raw)


class SourceContractQualification(unittest.TestCase):
    def test_existing_reader_identity_and_changed_reader_rejection(self):
        self.assertEqual(
            module.qualifier().MANIFEST_SHA256,
            "0405a864a5fd282011dbbc5d1f9bd3625bb1fcc20cd180d50d06d75405f8b29e",
        )
        with patch.object(module, "QUALIFIER_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "reader changed"):
                module.qualifier()
        with patch.object(module.importlib.util, "spec_from_file_location", return_value=None):
            with self.assertRaisesRegex(ValueError, "cannot be loaded"):
                module.qualifier()

    def test_run_enforces_protocol_then_original_bytes(self):
        with patch.object(module, "PROTOCOL_SHA256", "0" * 64):
            with self.assertRaisesRegex(ValueError, "protocol changed"):
                module.run(Path("unused"))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / module.FOLDER).mkdir(parents=True)
            protocol = b"{}"
            (root / module.FOLDER / "n1.json").write_bytes(protocol)
            manifest = {
                "objects": [
                    {
                        "kind": "external_source",
                        "cache_path": "source.csv",
                        "path_in_repo": "source.csv",
                        "size_bytes": 2,
                        "sha256": module.digest(b"ok"),
                    }
                ]
            }
            raw = json.dumps(manifest).encode()
            (root / "manifest.json").write_bytes(raw)
            (root / "source.csv").write_bytes(b"no")
            source = SimpleNamespace(MANIFEST="manifest.json", MANIFEST_SHA256=module.digest(raw))
            with (
                patch.object(module, "ROOT", root),
                patch.object(module, "qualifier", return_value=source),
                patch.object(module, "PROTOCOL_SHA256", hashlib.sha256(protocol).hexdigest()),
            ):
                with self.assertRaisesRegex(ValueError, "original source identity"):
                    module.run(root, module.PROTOCOL_SHA256)
                source.MANIFEST_SHA256 = "0" * 64
                with self.assertRaisesRegex(ValueError, "manifest changed"):
                    module.run(root, module.PROTOCOL_SHA256)

    def test_invented_whole_consumer_and_cli_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / module.FOLDER).mkdir(parents=True)
            protocol = b"{}"
            (root / module.FOLDER / "n1.json").write_bytes(protocol)
            (root / "aihw.csv").write_bytes(csv_cells(aggregate_fixture()))
            prefix = "invented/"
            (root / prefix).mkdir()
            tables = {
                "combined": patients(),
                "labs": panels(),
                "treatments": [],
                "test_catalog": [],
                "case_authentication_syndrome": [],
            }
            manifest = {"objects": [{"kind": "metadata"}]}
            for name, rows in tables.items():
                text = io.StringIO()
                writer = csv.DictWriter(text, fieldnames=list(rows[0]) if rows else ["invented"])
                writer.writeheader()
                writer.writerows(rows)
                path = prefix + name + ".csv"
                raw = text.getvalue().encode()
                (root / path).write_bytes(raw)
                manifest["objects"].append(
                    {
                        "kind": "external_source",
                        "cache_path": path,
                        "path_in_repo": path,
                        "size_bytes": len(raw),
                        "sha256": module.digest(raw),
                    }
                )
            for path in (
                prefix + "snakebite_dataset_workbook.xlsx",
                "sources/toxinology/avip-2025/PMC12704875.1.xml",
            ):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(b"invented inert source")
                raw = (root / path).read_bytes()
                manifest["objects"].append(
                    {
                        "kind": "external_source",
                        "cache_path": path,
                        "path_in_repo": path,
                        "size_bytes": len(raw),
                        "sha256": module.digest(raw),
                    }
                )
            raw_manifest = json.dumps(manifest).encode()
            (root / "manifest.json").write_bytes(raw_manifest)
            source = SimpleNamespace(
                MANIFEST="manifest.json",
                MANIFEST_SHA256=module.digest(raw_manifest),
                SOURCE=prefix,
                AIHW="aihw.csv",
                AIHW_SHA256=module.digest((root / "aihw.csv").read_bytes()),
                workbook_equivalence=lambda raw, rows: {"invented_reader_fixture": True},
                clinical=lambda rows: ({"invented_qc_fixture": True}, {}),
                aggregate=lambda raw: {"invented_aggregate_fixture": True},
            )
            frozen = module.digest(protocol)
            with (
                patch.object(module, "ROOT", root),
                patch.object(module, "qualifier", return_value=source),
                patch.object(module, "PROTOCOL_SHA256", frozen),
            ):
                result = module.run(root, frozen)
                self.assertEqual(result["clinical"]["patient_denominator"], 4)
                self.assertEqual(result["australia"]["venomous_administrative_case_total"], 5)
                self.assertFalse(result["private_rows_exported"])
                self.assertNotIn("invented-A", json.dumps(result))
                output = root / "result.json"
                args = [
                    "consumer",
                    "--cache",
                    str(root),
                    "--out",
                    str(output),
                    "--frozen-protocol-sha256",
                    frozen,
                ]
                with patch.object(sys, "argv", args):
                    module.main()
                    self.assertEqual(json.loads(output.read_text()), result)
                    with self.assertRaises(FileExistsError):
                        module.main()
                with self.assertRaisesRegex(ValueError, "protocol changed"):
                    module.run(root, "0" * 64)
                (root / "aihw.csv").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "AIHW projection changed"):
                    module.run(root, frozen)


if __name__ == "__main__":
    unittest.main()
