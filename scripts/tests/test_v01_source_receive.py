"""Invented source bytes exercise V01 receiving; no clinical records are used."""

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

import v01_source_receive
from model_eval import verify_artifact
from v01_source_receive import receive_snapshots

CONTRACT = (
    Path(__file__).resolve().parents[2] / "research/contracts/v01-eatlas-source-snapshots-v1.json"
)
EXPANDED = "expanded_2018_csv"
HISTORICAL = "historical_2017_service_csv"
PRIVATE_KEY = "invented-private-key-A"
PRIVATE_TEXT = "invented private narrative with caf\u00e9 and a quoted comma, never output"


class SourceReceivingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        self.contract_path = self.root / "contract.json"
        self.paths = {name: self.root / f"{name}.csv" for name in (EXPANDED, HISTORICAL)}
        self.rows: dict[str, list[list[str]]] = {}
        for name, cases in (
            (
                EXPANDED,
                [(PRIVATE_KEY, "sting"), ("invented-B", "specimen"), ("invented-C", "salp")],
            ),
            (HISTORICAL, [(f"  {PRIVATE_KEY}\t", "sting"), ("invented-B", "specimen")]),
        ):
            spec = self.contract["snapshots"][name]
            headers = spec["ordered_headers"]
            narrative = "EVENT_COMMENTS" if name == EXPANDED else "EVENT_COMM"
            rows = []
            for key, event_type in cases:
                row = [""] * len(headers)
                row[headers.index("CSIRO_ID")] = key
                row[headers.index("EVENT_TYPE")] = event_type
                row[headers.index(narrative)] = PRIVATE_TEXT
                rows.append(row)
            self.rows[name] = rows
            spec["row_count"] = len(cases)
            spec["source_event_type_counts"] = {
                "sting": 1,
                "specimen": 1,
                "salp": 1 if name == EXPANDED else 0,
            }
            self.write_csv(name)
        self.contract["source_version_comparison"] = {
            "shared_record_identifiers": 2,
            "historical_only_record_identifiers": 0,
            "expanded_only_record_identifiers": 1,
        }
        self.freeze_fixture_contract()

    def write_raw(self, name: str, raw: bytes) -> None:
        self.paths[name].write_bytes(raw)
        self.contract["snapshots"][name]["bytes"] = len(raw)
        self.contract["snapshots"][name]["sha256"] = hashlib.sha256(raw).hexdigest()

    def write_csv(self, name: str, headers: list[str] | None = None) -> None:
        spec = self.contract["snapshots"][name]
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(spec["ordered_headers"] if headers is None else headers)
        writer.writerows(self.rows[name])
        self.write_raw(name, stream.getvalue().encode(spec["encoding"]))

    def freeze_fixture_contract(self) -> None:
        # This independently constructed, invented fixture is the expected test identity.
        raw = (json.dumps(self.contract, indent=2) + "\n").encode("utf-8")
        self.contract_path.write_bytes(raw)
        self.expected_digest = hashlib.sha256(raw).hexdigest()

    def receive(self) -> dict[str, object]:
        return receive_snapshots(
            self.contract_path,
            self.paths[EXPANDED],
            self.paths[HISTORICAL],
            expected_contract_sha256=self.expected_digest,
        )

    def assert_safe_failure(self, phrase: str) -> None:
        with self.assertRaisesRegex(ValueError, phrase) as raised:
            self.receive()
        self.assertNotIn(PRIVATE_KEY, str(raised.exception))
        self.assertNotIn(PRIVATE_TEXT, str(raised.exception))

    def test_receives_exact_snapshots_without_exposing_values(self) -> None:
        result = self.receive()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["contract_sha256"], self.expected_digest)
        self.assertEqual(
            result["source_version_comparison"], self.contract["source_version_comparison"]
        )
        public = json.dumps(result)
        self.assertNotIn(PRIVATE_KEY, public)
        self.assertNotIn(PRIVATE_TEXT, public)
        self.assertNotIn(str(self.root), public)
        self.assertIn("not independently established people, events or specimens", public)
        for flag in ("scientific_admission", "clinical_effects_fitted", "n1_frozen"):
            self.assertIs(result[flag], False)
        snapshots = result["snapshots"]
        self.assertEqual(snapshots[EXPANDED]["row_count"], 3)
        self.assertEqual(snapshots[HISTORICAL]["row_count"], 2)
        self.assertIn("STING_SI_1", snapshots[HISTORICAL]["ordered_headers"])
        self.assertNotIn("STING_SITE_BODY", snapshots[HISTORICAL]["ordered_headers"])

    def test_replacement_contract_cannot_supply_its_own_expected_identity(self) -> None:
        self.contract["snapshots"][EXPANDED]["kind"] = "original_workbook"
        self.contract_path.write_text(json.dumps(self.contract), encoding="utf-8")
        self.assert_safe_failure("identity check failed")

    def test_expected_contract_digest_is_required_and_validated(self) -> None:
        with self.assertRaises(TypeError):
            receive_snapshots(self.contract_path, self.paths[EXPANDED], self.paths[HISTORICAL])
        self.expected_digest = "not-a-digest"
        self.assert_safe_failure("invalid SHA-256")

    def test_missing_contract_and_nonregular_sources_fail(self) -> None:
        self.contract_path.unlink()
        self.assert_safe_failure("contract unavailable")
        self.freeze_fixture_contract()
        source = self.paths[EXPANDED]
        saved = source.with_suffix(".saved")
        source.rename(saved)
        source.symlink_to(saved)
        self.assert_safe_failure("identity check failed")
        source.unlink()
        source.mkdir()
        self.assert_safe_failure("identity check failed")

    def test_wrong_source_digest_size_and_swapped_snapshots_fail(self) -> None:
        self.paths[EXPANDED].write_bytes(
            self.paths[EXPANDED].read_bytes().replace(b"sting", b"STING")
        )
        self.assert_safe_failure("identity check failed")
        self.write_csv(EXPANDED)
        self.contract["snapshots"][EXPANDED]["bytes"] += 1
        self.freeze_fixture_contract()
        self.assert_safe_failure("identity check failed")
        self.write_csv(EXPANDED)
        self.freeze_fixture_contract()
        with self.assertRaisesRegex(ValueError, "identity check failed"):
            receive_snapshots(
                self.contract_path,
                self.paths[HISTORICAL],
                self.paths[EXPANDED],
                expected_contract_sha256=self.expected_digest,
            )

    def test_source_replaced_after_first_hash_is_not_parsed(self) -> None:
        def replace_after_check(path: Path, size: int, digest: str) -> str:
            result = verify_artifact(path, size, digest)
            if path == self.paths[EXPANDED]:
                path.write_bytes(path.read_bytes().replace(b"sting", b"STING"))
            return result

        with patch.object(v01_source_receive, "verify_artifact", side_effect=replace_after_check):
            self.assert_safe_failure("changed after verification")

    def test_contract_json_shape_and_duplicate_fields_fail(self) -> None:
        for raw in (b"{", b"\xff", b"[]", b'{"schema":1,"schema":2}'):
            with self.subTest(raw=raw):
                self.contract_path.write_bytes(raw)
                self.expected_digest = hashlib.sha256(raw).hexdigest()
                self.assert_safe_failure("(contract JSON|contract object)")

    def test_wrong_kind_codec_scope_policy_or_inventory_fails(self) -> None:
        baseline = copy.deepcopy(self.contract)
        cases = [
            ("schema", "unreviewed-schema"),
            ("scientific_admission", True),
            ("n1_frozen", True),
            ("public_row_redistribution", True),
            ("source_key", {"field": "CSIRO_ID", "normalization": "casefold"}),
            ("event_type_comparison", "casefold"),
            ("snapshots", {}),
        ]
        for key, value in cases:
            with self.subTest(key=key):
                self.contract = copy.deepcopy(baseline)
                self.contract[key] = value
                self.freeze_fixture_contract()
                self.assert_safe_failure("(unexpected|exceeds)")
        for key, value in (("kind", "original_workbook"), ("encoding", "latin-1")):
            with self.subTest(key=key):
                self.contract = copy.deepcopy(baseline)
                self.contract["snapshots"][HISTORICAL][key] = value
                self.freeze_fixture_contract()
                self.assert_safe_failure("kind or codec")

    def test_contract_rejects_invalid_headers_counts_and_containment(self) -> None:
        baseline = copy.deepcopy(self.contract)
        for key, value in (
            ("ordered_headers", "CSIRO_ID,EVENT_TYPE"),
            ("ordered_headers", []),
            ("ordered_headers", ["CSIRO_ID", ""]),
            ("ordered_headers", ["CSIRO_ID", "EVENT_TYPE", "EVENT_TYPE"]),
            ("ordered_headers", ["CSIRO_ID", "OTHER"]),
            ("bytes", True),
            ("row_count", -1),
            ("source_event_type_counts", {"sting": 3, "specimen": 1, "salp": 1}),
            ("source_event_type_counts", {"sting": 3}),
        ):
            with self.subTest(key=key, value=value):
                self.contract = copy.deepcopy(baseline)
                self.contract["snapshots"][EXPANDED][key] = value
                self.freeze_fixture_contract()
                self.assert_safe_failure("(invalid|duplicate|inconsistent|unexpected)")
        self.contract = baseline
        self.contract["source_version_comparison"]["historical_only_record_identifiers"] = 1
        self.freeze_fixture_contract()
        self.assert_safe_failure("containment contract")

    def test_exact_header_order_duplicates_blanks_and_aliases_fail(self) -> None:
        original = self.contract["snapshots"][HISTORICAL]["ordered_headers"]
        for replacement in (
            list(reversed(original)),
            ["CSIRO_ID"] * len(original),
            [""] + original[1:],
            ["STING_SITE_BODY" if name == "STING_SI_1" else name for name in original],
        ):
            with self.subTest(headers=replacement[:3]):
                self.write_csv(HISTORICAL, replacement)
                self.freeze_fixture_contract()
                self.assert_safe_failure("header mismatch")

    def test_wrong_row_width_fails_without_values(self) -> None:
        original = list(self.rows[EXPANDED][0])
        for row in (original[:-1], original + [PRIVATE_TEXT]):
            self.rows[EXPANDED][0] = row
            self.write_csv(EXPANDED)
            self.freeze_fixture_contract()
            self.assert_safe_failure("row width mismatch")

    def test_blank_or_duplicate_trimmed_source_keys_fail(self) -> None:
        headers = self.contract["snapshots"][EXPANDED]["ordered_headers"]
        for key in (" \t", f" \t{PRIVATE_KEY} "):
            self.rows[EXPANDED][1][headers.index("CSIRO_ID")] = key
            self.write_csv(EXPANDED)
            self.freeze_fixture_contract()
            self.assert_safe_failure("blank or duplicate")

    def test_strict_utf8_and_cp1252_do_not_replace_bad_bytes(self) -> None:
        for name, invalid in ((HISTORICAL, b"\xff"), (EXPANDED, b"\x81")):
            self.write_raw(name, self.paths[name].read_bytes() + invalid)
            self.freeze_fixture_contract()
            self.assert_safe_failure("strict decoding failed")
            self.write_csv(name)

    def test_malformed_csv_is_rejected_without_printing_parser_context(self) -> None:
        raw = self.paths[EXPANDED].read_bytes()
        self.write_raw(EXPANDED, raw + b'"' + PRIVATE_KEY.encode("ascii"))
        self.freeze_fixture_contract()
        self.assert_safe_failure("CSV syntax")

    def test_declared_record_totals_and_exact_type_counts_are_enforced(self) -> None:
        original = copy.deepcopy(self.rows[EXPANDED])
        for rows in (original[:-1], original + [list(original[0])]):
            rows = copy.deepcopy(rows)
            if len(rows) > len(original):
                key_index = self.contract["snapshots"][EXPANDED]["ordered_headers"].index(
                    "CSIRO_ID"
                )
                rows[-1][key_index] = "invented-extra"
            self.rows[EXPANDED] = rows
            self.write_csv(EXPANDED)
            self.freeze_fixture_contract()
            self.assert_safe_failure("(record count|record or type count)")
        type_index = self.contract["snapshots"][EXPANDED]["ordered_headers"].index("EVENT_TYPE")
        for literal in ("Sting", " sting", "specimen", PRIVATE_TEXT):
            self.rows[EXPANDED] = copy.deepcopy(original)
            self.rows[EXPANDED][0][type_index] = literal
            self.write_csv(EXPANDED)
            self.freeze_fixture_contract()
            self.assert_safe_failure("record or type count")

    def test_missing_source_key_containment_does_not_disclose_key(self) -> None:
        key_index = self.contract["snapshots"][HISTORICAL]["ordered_headers"].index("CSIRO_ID")
        self.rows[HISTORICAL][0][key_index] = "invented-unmatched-private-key"
        self.write_csv(HISTORICAL)
        self.freeze_fixture_contract()
        self.assert_safe_failure("identifier containment mismatch")

    def test_cli_requires_expected_pin_and_emits_only_metadata(self) -> None:
        command = [
            sys.executable,
            str(Path(v01_source_receive.__file__)),
            "--contract",
            str(self.contract_path),
            "--expanded-csv",
            str(self.paths[EXPANDED]),
            "--historical-csv",
            str(self.paths[HISTORICAL]),
        ]
        missing = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertIn("--expected-contract-sha256", missing.stderr)
        command += ["--expected-contract-sha256", self.expected_digest]
        success = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(success.returncode, 0, success.stderr)
        self.assertEqual(json.loads(success.stdout)["status"], "passed")
        self.assertEqual(success.stderr, "")
        for literal in (PRIVATE_KEY, PRIVATE_TEXT, str(self.root)):
            self.assertNotIn(literal, success.stdout)
        self.paths[HISTORICAL].write_bytes(b"private-invalid-input")
        failure = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(failure.returncode, 1)
        self.assertEqual(failure.stdout, "")
        self.assertIn("identity check failed", failure.stderr)
        self.assertNotIn("private-invalid-input", failure.stderr)
        self.assertNotIn("Traceback", failure.stderr)


if __name__ == "__main__":
    unittest.main()
