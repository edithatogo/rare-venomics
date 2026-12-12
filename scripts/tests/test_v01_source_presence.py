"""Invented CSVs qualify literal-presence reporting without clinical records."""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import v01_source_presence
from model_eval import verify_artifact
from v01_source_presence import compare_presence

ORIGINAL = "original_2017_csv"
EXPANDED = "expanded_2018_csv"
PRIVATE_KEY = "invented-private-key-A"
PRIVATE_TEXT = "invented private text, café\nnever publish this field"
STATES = ("absent_column", "present_blank", "present_literal")


class SourcePresenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.paths = {name: self.root / f"{name}.csv" for name in (ORIGINAL, EXPANDED)}
        self.protocol_path = self.root / "protocol.json"
        self.rows = {
            ORIGINAL: [
                [f" {PRIVATE_KEY}\t", "sting", PRIVATE_TEXT, " \t", "unknown"],
                ["invented-private-key-B", "specimen", "", "0", " no "],
            ],
            EXPANDED: [
                [PRIVATE_KEY, "sting", PRIVATE_TEXT, "no", ""],
                ["invented-private-key-B", "specimen", "unknown", "", "0"],
                ["invented-private-key-C", "salp", " ", "N/A", "no"],
            ],
        }
        self.protocol = {
            "schema": "v01-eatlas-field-presence-protocol-v1",
            "source_key": {
                "field": "CSIRO_ID",
                "normalization": "strip_exterior_whitespace",
            },
            "presence_rule": "strip_exterior_whitespace_nonempty",
            "field_mapping": "exact_header_union_no_aliases",
            "scientific_admission": False,
            "clinical_effects_fitted": False,
            "public_row_redistribution": False,
            "snapshots": {
                ORIGINAL: {
                    "kind": "original_published_csv",
                    "encoding": "cp1252",
                    "ordered_headers": [
                        "CSIRO_ID",
                        "EVENT_TYPE",
                        "REFERENCE",
                        "COMMON",
                        "ORIGINAL_ONLY",
                    ],
                    "row_count": 2,
                    "source_event_type_counts": {"sting": 1, "specimen": 1, "salp": 0},
                },
                EXPANDED: {
                    "kind": "expanded_original_csv",
                    "encoding": "cp1252",
                    "ordered_headers": [
                        "CSIRO_ID",
                        "EVENT_TYPE",
                        "PUBLIC_REFERENCE",
                        "COMMON",
                        "EXPANDED_ONLY",
                    ],
                    "row_count": 3,
                    "source_event_type_counts": {"sting": 1, "specimen": 1, "salp": 1},
                },
            },
            "source_version_comparison": {
                "shared_record_identifiers": 2,
                "original_only_record_identifiers": 0,
                "expanded_only_record_identifiers": 1,
            },
        }
        for name in self.paths:
            self.write_csv(name)
        self.freeze()

    def write_raw(self, name: str, raw: bytes) -> None:
        self.paths[name].write_bytes(raw)
        spec = self.protocol["snapshots"][name]
        spec["bytes"] = len(raw)
        spec["sha256"] = hashlib.sha256(raw).hexdigest()

    def write_csv(self, name: str, headers: list[str] | None = None) -> None:
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(headers or self.protocol["snapshots"][name]["ordered_headers"])
        writer.writerows(self.rows[name])
        self.write_raw(name, stream.getvalue().encode("cp1252"))

    def freeze(self) -> None:
        raw = (json.dumps(self.protocol, indent=2) + "\n").encode("utf-8")
        self.protocol_path.write_bytes(raw)
        self.expected_digest = hashlib.sha256(raw).hexdigest()

    def receive(self) -> dict[str, object]:
        return compare_presence(
            self.protocol_path,
            self.paths[ORIGINAL],
            self.paths[EXPANDED],
            expected_protocol_sha256=self.expected_digest,
        )

    def assert_safe_failure(self, pattern: str) -> None:
        with self.assertRaisesRegex(ValueError, pattern) as raised:
            self.receive()
        for private in (PRIVATE_KEY, PRIVATE_TEXT, str(self.root)):
            self.assertNotIn(private, str(raised.exception))

    def test_exact_aggregate_counts_and_all_nine_transitions(self) -> None:
        result = self.receive()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["protocol_sha256"], self.expected_digest)
        self.assertEqual(
            result["source_version_comparison"],
            self.protocol["source_version_comparison"],
        )
        segments = result["segments"]
        self.assertEqual(
            {k: v["source_records"] for k, v in segments.items()},
            {
                "original": 2,
                "expanded_total": 3,
                "expanded_shared": 2,
                "expanded_additional": 1,
            },
        )
        for name in ("original", "expanded_shared"):
            self.assertEqual(
                segments[name]["fields"]["COMMON"],
                {
                    "absent_column": 0,
                    "present_blank": 1,
                    "present_literal": 1,
                    "literal_fraction_of_source_records": 0.5,
                },
            )
        self.assertEqual(segments["expanded_total"]["fields"]["COMMON"]["present_literal"], 2)
        self.assertEqual(segments["expanded_additional"]["fields"]["COMMON"]["present_literal"], 1)
        for field in segments["original"]["fields"]:
            for segment in segments.values():
                self.assertEqual(
                    sum(segment["fields"][field][state] for state in STATES),
                    segment["source_records"],
                )
            for state in STATES:
                self.assertEqual(
                    segments["expanded_total"]["fields"][field][state],
                    segments["expanded_shared"]["fields"][field][state]
                    + segments["expanded_additional"]["fields"][field][state],
                )
        transitions = result["shared_record_presence_transitions"]
        self.assertEqual(transitions["source_records"], 2)
        for matrix in transitions["fields"].values():
            self.assertEqual(set(matrix), set(STATES))
            self.assertTrue(all(set(row) == set(STATES) for row in matrix.values()))
            self.assertEqual(sum(sum(row.values()) for row in matrix.values()), 2)
        for field, matrix in transitions["fields"].items():
            for state in STATES:
                self.assertEqual(
                    sum(matrix[state].values()),
                    segments["original"]["fields"][field][state],
                )
                self.assertEqual(
                    sum(matrix[before][state] for before in STATES),
                    segments["expanded_shared"]["fields"][field][state],
                )
        common = transitions["fields"]["COMMON"]
        self.assertEqual(common["present_blank"]["present_literal"], 1)
        self.assertEqual(common["present_literal"]["present_blank"], 1)
        self.assertEqual(common["present_literal"]["present_literal"], 0)

    def test_header_names_remain_distinct_and_tokens_are_not_interpreted(self) -> None:
        result = self.receive()
        fields = result["segments"]["original"]["fields"]
        self.assertEqual(fields["REFERENCE"]["present_literal"], 1)
        self.assertEqual(fields["PUBLIC_REFERENCE"]["absent_column"], 2)
        self.assertEqual(fields["ORIGINAL_ONLY"]["present_literal"], 2)
        shared = result["segments"]["expanded_shared"]["fields"]
        self.assertEqual(shared["REFERENCE"]["absent_column"], 2)
        self.assertEqual(shared["PUBLIC_REFERENCE"]["present_literal"], 2)
        self.assertEqual(shared["EXPANDED_ONLY"]["present_literal"], 1)
        self.assertEqual(
            result["shared_record_presence_transitions"]["fields"]["PUBLIC_REFERENCE"][
                "absent_column"
            ]["present_literal"],
            2,
        )

    def test_output_contains_no_record_values_keys_lengths_or_category_cube(
        self,
    ) -> None:
        result = self.receive()
        public = json.dumps(result)
        for private in (
            PRIVATE_KEY,
            PRIVATE_TEXT,
            "invented-private-key-B",
            "invented-private-key-C",
            str(self.root),
        ):
            self.assertNotIn(private, public)
        for flag in (
            "scientific_admission",
            "clinical_effects_fitted",
            "public_row_redistribution",
            "raw_values_exported",
            "clinical_values_interpreted",
        ):
            self.assertIs(result[flag], False)
        for category in ("sting", "specimen", "salp"):
            self.assertNotIn(category, json.dumps(result["segments"]))
            self.assertNotIn(category, json.dumps(result["shared_record_presence_transitions"]))

    def test_no_additional_records_yields_zero_counts_and_null_fraction(self) -> None:
        self.rows[EXPANDED].pop()
        self.protocol["snapshots"][EXPANDED]["row_count"] = 2
        self.protocol["snapshots"][EXPANDED]["source_event_type_counts"]["salp"] = 0
        self.protocol["source_version_comparison"]["expanded_only_record_identifiers"] = 0
        self.write_csv(EXPANDED)
        self.freeze()
        additional = self.receive()["segments"]["expanded_additional"]
        self.assertEqual(additional["source_records"], 0)
        for counts in additional["fields"].values():
            self.assertEqual(sum(counts[state] for state in STATES), 0)
            self.assertIsNone(counts["literal_fraction_of_source_records"])

    def test_row_permutation_changes_identity_but_not_aggregate(self) -> None:
        before = self.receive()
        for name in self.paths:
            self.rows[name].reverse()
            self.write_csv(name)
        self.freeze()
        after = self.receive()
        self.assertNotEqual(before["protocol_sha256"], after["protocol_sha256"])
        self.assertEqual(before["segments"], after["segments"])
        self.assertEqual(
            before["shared_record_presence_transitions"],
            after["shared_record_presence_transitions"],
        )

    def test_export_conservation_guard_rejects_inconsistent_aggregates(self) -> None:
        received = self.receive()
        for failure in (
            "cohort",
            "fields",
            "negative_count",
            "total_count",
            "fraction",
            "row_states",
            "column_states",
            "row_margin",
            "column_margin",
            "negative_transition",
        ):
            with self.subTest(failure=failure):
                segments = copy.deepcopy(received["segments"])
                transitions = copy.deepcopy(
                    received["shared_record_presence_transitions"]["fields"]
                )
                if failure == "cohort":
                    segments["original"]["source_records"] += 1
                elif failure == "fields":
                    del segments["expanded_total"]["fields"]["COMMON"]
                elif failure == "negative_count":
                    segments["original"]["fields"]["COMMON"]["absent_column"] = -1
                elif failure == "total_count":
                    segments["expanded_total"]["fields"]["COMMON"].update(
                        {
                            "present_blank": 2,
                            "present_literal": 1,
                            "literal_fraction_of_source_records": 1 / 3,
                        }
                    )
                elif failure == "fraction":
                    segments["original"]["fields"]["COMMON"][
                        "literal_fraction_of_source_records"
                    ] = 0.9
                elif failure == "row_states":
                    del transitions["COMMON"]["absent_column"]
                elif failure == "column_states":
                    del transitions["COMMON"]["absent_column"]["absent_column"]
                elif failure == "row_margin":
                    transitions["COMMON"]["present_blank"]["present_literal"] = 2
                elif failure == "column_margin":
                    transitions["COMMON"]["present_blank"].update(
                        {"present_blank": 1, "present_literal": 0}
                    )
                else:
                    transitions["COMMON"]["present_blank"].update(
                        {"present_blank": -1, "present_literal": 2}
                    )
                    transitions["COMMON"]["present_literal"].update(
                        {"present_blank": 2, "present_literal": -1}
                    )
                with self.assertRaisesRegex(ValueError, "aggregate"):
                    v01_source_presence._check_conservation(segments, transitions)

    def test_independent_protocol_pin_is_required_and_not_self_replaced(self) -> None:
        with self.assertRaises(TypeError):
            compare_presence(self.protocol_path, self.paths[ORIGINAL], self.paths[EXPANDED])
        self.expected_digest = "invalid"
        self.assert_safe_failure("invalid SHA-256")
        self.freeze()
        self.protocol["scientific_admission"] = True
        self.protocol_path.write_text(json.dumps(self.protocol), encoding="utf-8")
        self.assert_safe_failure("identity check failed")

    def test_missing_nonregular_and_wrong_source_identities_fail(self) -> None:
        self.protocol_path.unlink()
        self.assert_safe_failure("protocol unavailable")
        self.freeze()
        self.paths[ORIGINAL].write_bytes(b"unreviewed private source")
        self.assert_safe_failure("identity check failed")
        self.write_csv(ORIGINAL)
        self.freeze()
        source = self.paths[ORIGINAL]
        saved = source.with_suffix(".saved")
        source.rename(saved)
        source.symlink_to(saved)
        self.assert_safe_failure("identity check failed")

    def test_nonregular_protocol_is_rejected(self) -> None:
        saved = self.protocol_path.with_suffix(".saved")
        self.protocol_path.rename(saved)
        self.protocol_path.symlink_to(saved)
        self.assert_safe_failure("identity check failed")
        self.protocol_path.unlink()
        self.protocol_path.mkdir()
        self.assert_safe_failure("identity check failed")

    def test_source_changed_after_verification_is_not_parsed(self) -> None:
        def replace_after_check(path: Path, size: int, digest: str) -> str:
            result = verify_artifact(path, size, digest)
            if path == self.paths[ORIGINAL]:
                path.write_bytes(path.read_bytes().replace(b"sting", b"STING"))
            return result

        with patch.object(v01_source_presence, "verify_artifact", side_effect=replace_after_check):
            self.assert_safe_failure("changed after verification")

    def test_invalid_protocol_json_shapes_and_duplicate_keys_fail(self) -> None:
        for raw in (b"{", b"\xff", b"[]", b'{"schema":1,"schema":2}'):
            with self.subTest(raw=raw):
                self.protocol_path.write_bytes(raw)
                self.expected_digest = hashlib.sha256(raw).hexdigest()
                self.assert_safe_failure("protocol (JSON|object)")

    def test_protocol_policy_and_scope_cannot_drift(self) -> None:
        baseline = copy.deepcopy(self.protocol)
        for key, value in (
            ("schema", "different"),
            ("extra", "unreviewed"),
            ("source_key", {"field": "CSIRO_ID", "normalization": "casefold"}),
            ("presence_rule", "classify_unknowns"),
            ("field_mapping", "rename_headers"),
            ("scientific_admission", True),
            ("clinical_effects_fitted", True),
            ("public_row_redistribution", True),
            ("snapshots", {}),
        ):
            with self.subTest(key=key):
                self.protocol = copy.deepcopy(baseline)
                self.protocol[key] = value
                self.freeze()
                self.assert_safe_failure("(unexpected|exceeds)")

    def test_protocol_snapshot_fields_headers_counts_and_containment(self) -> None:
        baseline = copy.deepcopy(self.protocol)
        for key, value in (
            ("extra", "unexpected"),
            ("kind", "original_workbook"),
            ("encoding", "latin-1"),
            ("ordered_headers", "CSIRO_ID"),
            ("ordered_headers", []),
            ("ordered_headers", ["CSIRO_ID", " "]),
            ("ordered_headers", ["CSIRO_ID", "EVENT_TYPE", "EVENT_TYPE"]),
            ("ordered_headers", ["CSIRO_ID", "OTHER"]),
            ("bytes", True),
            ("row_count", -1),
            ("sha256", "x"),
            ("source_event_type_counts", {"sting": 1}),
            ("source_event_type_counts", {"sting": 2, "specimen": 1, "salp": 1}),
        ):
            with self.subTest(key=key, value=value):
                self.protocol = copy.deepcopy(baseline)
                self.protocol["snapshots"][EXPANDED][key] = value
                self.freeze()
                self.assert_safe_failure("(unexpected|invalid|duplicate|inconsistent)")
        self.protocol = baseline
        self.protocol["source_version_comparison"]["original_only_record_identifiers"] = 1
        self.freeze()
        self.assert_safe_failure("containment contract")

    def test_source_headers_width_keys_and_containment_are_checked(self) -> None:
        self.write_csv(
            ORIGINAL,
            list(reversed(self.protocol["snapshots"][ORIGINAL]["ordered_headers"])),
        )
        self.freeze()
        self.assert_safe_failure("header mismatch")
        original = copy.deepcopy(self.rows[ORIGINAL])
        cases = [
            (original[0][:-1], "row width mismatch"),
            ([" \t", *original[0][1:]], "blank or duplicate"),
            ([original[1][0], *original[0][1:]], "blank or duplicate"),
            (["invented-unmatched-key", *original[0][1:]], "containment mismatch"),
        ]
        for row, message in cases:
            with self.subTest(message=message):
                self.rows[ORIGINAL] = [row, original[1]]
                self.write_csv(ORIGINAL)
                self.freeze()
                self.assert_safe_failure(message)

    def test_record_totals_and_type_counts_are_enforced(self) -> None:
        original = copy.deepcopy(self.rows[EXPANDED])
        for rows in (
            original[:-1],
            original + [["invented-extra", "sting", "", "", ""]],
            [[PRIVATE_KEY, "specimen", *original[0][2:]], *original[1:]],
        ):
            self.rows[EXPANDED] = rows
            self.write_csv(EXPANDED)
            self.freeze()
            self.assert_safe_failure("(record count|record or type count)")
        self.rows[EXPANDED] = copy.deepcopy(original)
        for literal in (" sting", "Sting", PRIVATE_TEXT):
            self.rows[EXPANDED][0][1] = literal
            self.write_csv(EXPANDED)
            self.freeze()
            self.assert_safe_failure("unexpected source event type")

    def test_shared_type_swap_preserving_whole_source_totals_fails(self) -> None:
        self.rows[EXPANDED][0][1], self.rows[EXPANDED][1][1] = (
            self.rows[EXPANDED][1][1],
            self.rows[EXPANDED][0][1],
        )
        self.write_csv(EXPANDED)
        self.freeze()
        self.assert_safe_failure("shared source record event type mismatch")

    def test_bad_codec_and_csv_fail_without_source_context(self) -> None:
        raw = self.paths[ORIGINAL].read_bytes()
        self.write_raw(ORIGINAL, raw + b"\x81")
        self.freeze()
        self.assert_safe_failure("strict decoding failed")
        self.write_raw(ORIGINAL, raw + b'"' + PRIVATE_KEY.encode("ascii"))
        self.freeze()
        self.assert_safe_failure("CSV syntax")

    def test_cli_requires_pin_and_emits_no_private_context_on_failure(self) -> None:
        command = [
            sys.executable,
            str(Path(v01_source_presence.__file__)),
            "--protocol",
            str(self.protocol_path),
            "--original-csv",
            str(self.paths[ORIGINAL]),
            "--expanded-csv",
            str(self.paths[EXPANDED]),
        ]
        missing = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertIn("--expected-protocol-sha256", missing.stderr)
        command += ["--expected-protocol-sha256", self.expected_digest]
        success = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(success.returncode, 0, success.stderr)
        self.assertEqual(json.loads(success.stdout)["status"], "passed")
        self.assertEqual(success.stderr, "")
        self.paths[ORIGINAL].write_bytes(b"private-invalid-input")
        failure = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(failure.returncode, 1)
        self.assertEqual(failure.stdout, "")
        self.assertIn("identity check failed", failure.stderr)
        self.assertNotIn("private-invalid-input", failure.stderr)
        self.assertNotIn("Traceback", failure.stderr)


if __name__ == "__main__":
    unittest.main()
