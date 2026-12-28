"""Independent fixtures for the selected technical QC exchange."""

import copy
import gzip
import hashlib
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import native_qc_receive as receiving
from native_qc_receive import (
    DENOMINATOR_MEMBER,
    EXPORT_MEMBER,
    ORIGINAL_REFERENCE,
    initial_technical_attempt,
    receive_technical_archive,
    reconcile_technical_qc,
)


class DiagnosticSummaryTests(unittest.TestCase):
    def test_complete_invocations_and_failed_first_attempt(self):
        calls = []
        version = ["fixture", "version"]
        with mock.patch.object(receiving.subprocess, "run", side_effect=TimeoutError) as run:
            with self.assertRaises(TimeoutError):
                receiving.run_technical(calls, version, timeout=13)
            run.assert_called_once_with(version, check=True, timeout=13)
        self.assertEqual(calls, [version])
        with self.assertRaises(ValueError):
            receiving.check_technical_sequence(calls)
        with mock.patch.object(receiving.subprocess, "run") as run:
            for n in (2, 1, 1, 1, 1, 1, 2, 2):
                receiving.run_technical(calls, ["fixture", "preprocess"])
                for _ in range(n):
                    receiving.run_technical(calls, ["fixture", "describe-probe"])
            self.assertEqual(run.call_count, 19)
        receiving.check_technical_sequence(calls)
        with self.assertRaises(ValueError):
            receiving.check_technical_sequence(calls[1:] + calls[:1])

    def test_decision_changes_count_features_once_even_if_the_type_changes(self):
        previous = {"resolved", "persistent"}
        current = {"new", "persistent"}
        self.assertEqual(
            receiving.disagreement_changes(previous, current),
            {
                "previous_disagreements_resolved": 1,
                "new_disagreements": 1,
                "persistent_disagreements": 1,
            },
        )
        self.assertEqual(
            receiving.disagreement_changes(previous, set())["previous_disagreements_resolved"], 2
        )
        with self.assertRaises(ValueError):
            receiving.readback_technical(Path("."), {})


class NativeQCReceiving(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.denominator = self.root / "denominator.txt"
        self.export = self.root / "native.tsv.gz"
        self.ids = [f"cg{i:08d}" for i in range(1, 6)]
        self.denominator.write_text("\n".join(self.ids) + "\n", encoding="utf-8")
        self.header = (
            "Probe_ID\tlegacy_p\tcorrected_p\tlegacy_beta\tcorrected_beta\t"
            "legacy_mask\tcorrected_mask"
        )
        self.rows = [
            [self.ids[0], ".05", ".05", ".3", ".4", "FALSE", "FALSE"],
            [self.ids[1], ".06", ".01", "NA", ".2", "TRUE", "FALSE"],
            [self.ids[2], ".01", ".01", ".5", "NA", "FALSE", "TRUE"],
            [self.ids[3], "NA", "NA", ".5", "NA", "FALSE", "TRUE"],
            [self.ids[4], ".01", ".01", "0", "1", "FALSE", "FALSE"],
            ["control", ".01", ".01", ".5", ".5", "FALSE", "FALSE"],
        ]
        self.expected = {
            "manifest_probes": 6,
            "fixed_denominator": 5,
            "legacy_valid": 2,
            "corrected_valid": 2,
            "eligible_gained": 1,
            "eligible_lost": 1,
        }
        self.write_export()

    def write_export(self):
        text = self.header + "\n" + "".join("\t".join(row) + "\n" for row in self.rows)
        self.export.write_bytes(gzip.compress(text.encode(), mtime=0))

    @staticmethod
    def pin(path):
        return {
            "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }

    def receive(self, expected=None, export_pin=None):
        return reconcile_technical_qc(
            self.denominator,
            self.export,
            self.pin(self.denominator),
            self.pin(self.export) if export_pin is None else export_pin,
            self.expected if expected is None else expected,
        )

    def test_matches_independent_counts_and_keeps_threshold_unaccepted(self):
        result = self.receive()
        self.assertEqual(result["counts"], self.expected)
        self.assertEqual(result["corrected_valid_fraction"], 0.4)
        self.assertFalse(result["candidate_95pct_met"])
        self.assertFalse(result["scientific_admitted"])
        self.assertFalse(result["sample_policy_accepted"])
        self.rows.reverse()
        self.write_export()
        self.assertEqual(self.receive()["counts"], self.expected)

    def test_threshold_met_does_not_admit(self):
        for row in self.rows:
            row[1:] = [".05", ".05", ".5", ".5", "FALSE", "FALSE"]
        self.write_export()
        expected = {
            **self.expected,
            "legacy_valid": 5,
            "corrected_valid": 5,
            "eligible_gained": 0,
            "eligible_lost": 0,
        }
        result = self.receive(expected=expected)
        self.assertTrue(result["candidate_95pct_met"])
        self.assertFalse(result["sample_policy_accepted"])

    def test_bad_denominator_rejected_even_with_matching_pins(self):
        for ids in ([], self.ids[::-1], [self.ids[0], self.ids[0]], ["not-a-cpg"]):
            with self.subTest(ids=ids):
                self.denominator.write_text("\n".join(ids) + "\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.receive()

    def test_incomplete_duplicate_and_malformed_rows(self):
        original = [row[:] for row in self.rows]
        for rows in (
            original[1:],
            [*original, original[0]],
            [["", *original[0][1:]], *original[1:]],
            [original[0][:-1], *original[1:]],
        ):
            with self.subTest(rows=len(rows)):
                self.rows = rows
                self.write_export()
                with self.assertRaises(ValueError):
                    self.receive()
        self.rows = original
        self.header = self.header.replace("corrected_p", "incorrect_p")
        self.write_export()
        with self.assertRaises(ValueError):
            self.receive()

    def test_bad_observation_tokens_are_rejected(self):
        original = self.rows[0][:]
        for column, token in (
            (1, "-0.01"),
            (2, "Inf"),
            (3, "1.01"),
            (4, "NaN"),
            (5, "unknown"),
            (6, "TRUE"),
        ):
            with self.subTest(column=column, token=token):
                self.rows[0] = original[:]
                self.rows[0][column] = token
                self.write_export()
                with self.assertRaises(ValueError):
                    self.receive()

    def test_bad_oracle_or_stale_pin_rejected(self):
        for expected in (
            {},
            {**self.expected, "corrected_valid": 3},
            {**self.expected, "eligible_gained": True},
        ):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                self.receive(expected=expected)
        pin = self.pin(self.export)
        self.rows.reverse()
        self.write_export()
        with self.assertRaises(ValueError):
            self.receive(export_pin=pin)


class TechnicalCarrierReceiving(unittest.TestCase):
    setUp = NativeQCReceiving.setUp
    write_export = NativeQCReceiving.write_export
    pin = staticmethod(NativeQCReceiving.pin)

    def prepare_carrier(self, omit=None, duplicate=None, substitute=None):
        self.archive = self.root / "carrier.zip"
        payloads = {
            DENOMINATOR_MEMBER: self.denominator.read_bytes(),
            EXPORT_MEMBER: self.export.read_bytes(),
        }
        self.members = {
            DENOMINATOR_MEMBER: self.pin(self.denominator),
            EXPORT_MEMBER: self.pin(self.export),
        }
        with warnings.catch_warnings(), zipfile.ZipFile(self.archive, "w") as zipped:
            warnings.simplefilter("ignore", UserWarning)
            for name, payload in payloads.items():
                if name != omit:
                    zipped.writestr(
                        name, payload if substitute is None else substitute.get(name, payload)
                    )
                if name == duplicate:
                    zipped.writestr(name, payload)
            zipped.writestr("unselected.txt", "not part of the received technical scope")
        pin = self.pin(self.archive)
        self.transport = {
            "id": 11,
            "name": "native-reference-synthetic",
            "size_in_bytes": pin["bytes"],
            "digest": "sha256:" + pin["sha256"],
            "expired": False,
        }
        self.transport_run = {
            "id": 22,
            "repository_id": 33,
            "head_repository_id": 33,
            "head_sha": "a" * 40,
        }
        self.observed = {
            **self.transport,
            "workflow_run": dict(self.transport_run),
            "expires_at": "2099-01-01T00:00:00Z",
        }

    def receive_archive(self, attempt=None):
        return receive_technical_archive(
            self.archive,
            self.observed,
            self.transport,
            self.transport_run,
            self.members,
            self.expected,
            attempt=attempt,
        )

    def test_receives_only_exact_members_and_clean_readback(self):
        self.prepare_carrier()
        attempt = initial_technical_attempt(
            ORIGINAL_REFERENCE, self.transport, self.transport_run, self.members
        )
        result = self.receive_archive(attempt)
        self.assertEqual(attempt["status"], "passed")
        self.assertEqual(attempt["clean_readback"], self.members)
        self.assertEqual(attempt["requested_reference"]["status"], "requested_unverified")
        self.assertEqual(attempt["requested_transport"]["status"], "requested_unverified")
        completed = copy.deepcopy(attempt)
        with self.assertRaisesRegex(ValueError, "must be fresh"):
            self.receive_archive(attempt)
        self.assertEqual(attempt, completed)
        self.assertEqual(result["counts"], self.expected)
        self.assertEqual(result["clean_readback"], self.members)
        self.assertEqual(result["native_transport_artifact"]["artifact_id"], 11)
        self.assertEqual(result["native_transport_artifact"]["role"], "replacement_carrier_only")
        self.assertTrue(result["reference_members_match_pins"])
        self.assertFalse(result["reference_members_retained"])
        self.assertFalse(result["scientific_admitted"])
        self.assertFalse(result["sample_policy_accepted"])
        self.assertEqual(
            sorted(p.name for p in self.root.iterdir()),
            ["carrier.zip", "denominator.txt", "native.tsv.gz"],
        )

    def test_provider_identity_is_typed_and_exact(self):
        self.prepare_carrier()
        original = copy.deepcopy(self.observed)
        invalid = [
            None,
            {**original, "id": "11"},
            {**original, "expired": True},
            {**original, "workflow_run": None},
            {**original, "workflow_run": {**self.transport_run, "head_sha": "b" * 40}},
            {**original, "workflow_run": {**self.transport_run, "repository_id": "33"}},
        ]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.observed = value
                self.receive_archive()

    def test_carrier_pin_and_selected_member_inventory_reject_drift(self):
        self.prepare_carrier()
        self.archive.write_bytes(self.archive.read_bytes() + b"extra")
        with self.assertRaises(ValueError):
            self.receive_archive()
        self.prepare_carrier()
        self.transport["digest"] = self.observed["digest"] = "sha256:" + "0" * 64
        with self.assertRaises(ValueError):
            self.receive_archive()
        for field, value in (("digest", "not-a-digest"), ("expired", True)):
            self.prepare_carrier()
            self.transport[field] = self.observed[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.receive_archive()
        self.prepare_carrier()
        self.members["unselected.txt"] = {"bytes": 0, "sha256": "0" * 64}
        with self.assertRaises(ValueError):
            self.receive_archive()

    def test_missing_duplicate_size_and_exact_bytes_are_rejected(self):
        for name in (DENOMINATOR_MEMBER, EXPORT_MEMBER):
            for kwargs in (
                {"omit": name},
                {"duplicate": name},
                {"substitute": {name: b"short"}},
            ):
                self.prepare_carrier(**kwargs)
                with self.subTest(name=name, kwargs=kwargs), self.assertRaises(ValueError):
                    self.receive_archive()
        raw = self.denominator.read_bytes()
        self.prepare_carrier(substitute={DENOMINATOR_MEMBER: b"X" + raw[1:]})
        with self.assertRaises(ValueError):
            self.receive_archive()

    def test_clean_readback_is_verified_and_temporary_members_removed(self):
        self.prepare_carrier()

        def corrupt_copy(source, target):
            payload = source.read_bytes()
            target.write_bytes(b"X" + payload[1:])

        with mock.patch("native_qc_receive.shutil.copyfile", side_effect=corrupt_copy):
            with self.assertRaises(ValueError):
                self.receive_archive()
        self.assertFalse(any(p.is_dir() for p in self.root.iterdir()))

        def change_archive(source, target):
            target.write_bytes(source.read_bytes())
            self.archive.write_bytes(self.archive.read_bytes() + b"changed")

        with mock.patch("native_qc_receive.shutil.copyfile", side_effect=change_archive):
            with self.assertRaises(ValueError):
                self.receive_archive()
        self.assertFalse(any(p.is_dir() for p in self.root.iterdir()))

    def test_failure_retains_requested_identities_without_verified_readback(self):
        for failure in (
            "carrier",
            "member",
            "request",
            "reference",
            "member_request",
            "missing_archive",
        ):
            self.prepare_carrier()
            if failure == "member":
                raw = self.denominator.read_bytes()
                self.prepare_carrier(substitute={DENOMINATOR_MEMBER: b"X" + raw[1:]})
            attempt = initial_technical_attempt(
                ORIGINAL_REFERENCE, self.transport, self.transport_run, self.members
            )
            if failure == "missing_archive":
                self.archive.unlink()
            elif failure == "carrier":
                self.observed["id"] = 99
            elif failure == "request":
                attempt["requested_transport"]["artifact"]["id"] = 99
            elif failure == "reference":
                attempt["requested_reference"] = None
            elif failure == "member_request":
                attempt["requested_reference"]["members"] = {}
            requested = copy.deepcopy(attempt)
            with self.subTest(failure=failure), self.assertRaises((ValueError, FileNotFoundError)):
                self.receive_archive(attempt)
            self.assertEqual(attempt["requested_reference"], requested["requested_reference"])
            self.assertEqual(attempt["requested_transport"], requested["requested_transport"])
            self.assertEqual(attempt["status"], "failed")
            self.assertEqual(
                attempt["error_type"],
                "FileNotFoundError" if failure == "missing_archive" else "ValueError",
            )
            self.assertNotIn("native_transport_artifact", attempt)
            self.assertNotIn("clean_readback", attempt)
            self.assertNotIn("reference_members_match_pins", attempt)
            failed = copy.deepcopy(attempt)
            with self.assertRaisesRegex(ValueError, "must be fresh"):
                self.receive_archive(attempt)
            self.assertEqual(attempt, failed)
