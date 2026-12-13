"""Invented sources and reviewer declarations only; no clinical qualification."""

from __future__ import annotations

import contextlib
import copy
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_annotation_intake import _mapping, main, prepare_packet, receive_reference
from clinical_extraction_eval import Document, benchmark_digest
from clinical_extraction_run import decode_response


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    return digest(path)


def identity(suffix):
    return {
        "reviewer_id": "PRIVATE-reviewer-" + suffix,
        "person_id": "PRIVATE-person-" + suffix,
        "kind": "human",
        "expertise": "Invented qualified reviewer declaration for software tests only.",
        "completed_at": "2026-01-01T10:00:00+00:00",
    }


class AnnotationIntakeTests(unittest.TestCase):
    review_kind = "human"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.headers = ["CSIRO_ID", "EVENT_TYPE", "SWEATING", "EVENT_COMMENTS", "PATIENT_COMMENTS"]
        self.source_rows = [
            ["PRIVATE-source-A", "sting", " ", "é: No sweating.\r\ncontinued", ""],
            ["PRIVATE-source-B", "sting", "", "Pain only.", " Sweating was reported. "],
            ["PRIVATE-source-C", "sting", "yes", "Sweating.", ""],
            ["PRIVATE-source-D", "specimen", "", "sweating", ""],
            ["PRIVATE-source-E", "salp", "", "", ""],
            ["PRIVATE-source-F", "sting", "", " ", ""],
        ]
        self.original = self.root / "original.csv"
        self.expanded = self.root / "expanded.csv"
        self.protocol = self.root / "protocol.json"
        self.instructions = self.root / "instructions.txt"
        self.instructions.write_text(
            "Annotate one documented sweating fact using exact Unicode spans.\n"
        )
        self.instructions_hash = digest(self.instructions)
        self._sources()
        self.packet_dir = self.root / "packet"
        self.prepare_receipt = self._prepare(self.packet_dir)
        self.paths = {
            "packet": self.packet_dir / "private-index.json",
            "first_pass_a": self.packet_dir / "reviewer-a.json",
            "first_pass_b": self.packet_dir / "reviewer-b.json",
            "mapping": self.packet_dir / "mapping.json",
            "adjudication": self.packet_dir / "adjudication.json",
        }
        self.packet = json.loads(self.paths["packet"].read_text())
        self.docs = {row["document_id"]: row for row in self.packet["documents"]}
        self.a = json.loads(self.paths["first_pass_a"].read_text())
        self.b = json.loads(self.paths["first_pass_b"].read_text())
        self.mapping = json.loads(self.paths["mapping"].read_text())
        self.adjudication = json.loads(self.paths["adjudication"].read_text())
        self.output_number = 0

    def _sources(self):
        snapshots = {}
        for name, path, rows, kind in (
            ("original_2017_csv", self.original, self.source_rows[:2], "original_published_csv"),
            ("expanded_2018_csv", self.expanded, self.source_rows, "expanded_original_csv"),
        ):
            stream = io.StringIO(newline="")
            writer = csv.writer(stream)
            writer.writerow(self.headers)
            writer.writerows(rows)
            path.write_bytes(stream.getvalue().encode("cp1252"))
            counts = Counter(row[1] for row in rows)
            snapshots[name] = {
                "kind": kind,
                "bytes": path.stat().st_size,
                "sha256": digest(path),
                "encoding": "cp1252",
                "ordered_headers": self.headers,
                "row_count": len(rows),
                "source_event_type_counts": {
                    key: counts[key] for key in ("sting", "specimen", "salp")
                },
            }
        self.protocol_hash = write_json(
            self.protocol,
            {
                "schema": "v01-eatlas-field-presence-protocol-v1",
                "source_key": {"field": "CSIRO_ID", "normalization": "strip_exterior_whitespace"},
                "presence_rule": "strip_exterior_whitespace_nonempty",
                "field_mapping": "exact_header_union_no_aliases",
                "snapshots": snapshots,
                "source_version_comparison": {
                    "shared_record_identifiers": 2,
                    "original_only_record_identifiers": 0,
                    "expanded_only_record_identifiers": len(self.source_rows) - 2,
                },
                "scientific_admission": False,
                "clinical_effects_fitted": False,
                "public_row_redistribution": False,
            },
        )

    def _prepare(self, output):
        return prepare_packet(
            self.protocol,
            self.original,
            self.expanded,
            self.instructions,
            output,
            expected_protocol_sha256=self.protocol_hash,
            expected_instructions_sha256=self.instructions_hash,
            review_kind=self.review_kind,
        )

    def _complete(self):
        labels = []
        for name, doc in self.docs.items():
            text = doc["text"]
            literal = (
                "No sweating"
                if "No sweating" in text
                else "Sweating"
                if "Sweating" in text
                else None
            )
            evidence = (
                None
                if literal is None
                else {
                    "start": text.index(literal),
                    "end": text.index(literal) + len(literal),
                    "literal": literal,
                    "assertion": "absent" if literal.startswith("No") else "present",
                    "time": "unknown",
                    "subject": "unknown",
                }
            )
            labels.append(
                {
                    "document_id": name,
                    "status": "evidence" if evidence else "no_nominated_fact",
                    "evidence": evidence,
                    "reason": "Invented reviewed decision.",
                    "seconds": 2.5,
                }
            )
        for value, suffix in ((self.a, "A"), (self.b, "B")):
            value["reviewer"] = identity(suffix)
            value["independent_first_pass"] = True
            value["units"] = copy.deepcopy(labels)
        self.mapping["reviewer"] = identity("A")
        self.mapping["locked"] = True
        for row in self.mapping["units"]:
            doc = self.docs[row["document_id"]]
            source = doc["source_key"]
            row.update(
                status="admitted",
                group_id="PRIVATE-group-" + source,
                group_basis="conservative_possible_overlap",
                partition="development" if source.endswith("A") else "evaluation",
                reason="Qualified reviewer declares these conservative groups defensible.",
                uncertainty="Possible report overlap retained; same-event identity unproven.",
                seconds=3,
            )
        self.adjudication["reviewer"] = identity("A")
        self.adjudication["units"] = copy.deepcopy(labels)

    def test_mapping_v3_is_explicit_and_does_not_change_other_packet_schemas(self):
        output = self.root / "v3-prepared"
        prepare_packet(
            self.protocol,
            self.original,
            self.expanded,
            self.instructions,
            output,
            expected_protocol_sha256=self.protocol_hash,
            expected_instructions_sha256=self.instructions_hash,
            review_kind=self.review_kind,
            mapping_version=3,
        )
        mapping = json.loads((output / "mapping.json").read_text())
        self.assertEqual(mapping["schema"], "v01-source-mapping-v3")
        self.assertEqual(self.mapping["schema"], "v01-source-mapping-v1")
        for unit in mapping["units"]:
            self.assertEqual(unit["report_associations"], [])
            self.assertNotIn("report_id", unit)
        for filename in ("private-index.json", "reviewer-a.json", "adjudication.json"):
            self.assertTrue(json.loads((output / filename).read_text())["schema"].endswith("-v1"))
        with self.assertRaisesRegex(ValueError, "mapping version"):
            prepare_packet(
                self.protocol,
                self.original,
                self.expanded,
                self.instructions,
                self.root / "invalid-version",
                expected_protocol_sha256=self.protocol_hash,
                expected_instructions_sha256=self.instructions_hash,
                mapping_version=2,
            )

    def _pins(self):
        packet_hash = digest(self.paths["packet"])
        for value in (self.a, self.b, self.mapping, self.adjudication):
            value["packet_sha256"] = packet_hash
        pins = {"packet": packet_hash}
        for key, value in (
            ("first_pass_a", self.a),
            ("first_pass_b", self.b),
            ("mapping", self.mapping),
        ):
            pins[key] = write_json(self.paths[key], value)
        self.adjudication["first_pass_sha256"] = [pins["first_pass_a"], pins["first_pass_b"]]
        self.adjudication["mapping_sha256"] = pins["mapping"]
        pins["adjudication"] = write_json(self.paths["adjudication"], self.adjudication)
        return pins

    def _receive(self, *, pins=None, output=None):
        if pins is None:
            pins = self._pins()
        self.output_number += 1
        output = output or self.root / f"received-{self.output_number}"
        receipt = receive_reference(
            self.paths["packet"],
            self.paths["first_pass_a"],
            self.paths["first_pass_b"],
            self.paths["mapping"],
            self.paths["adjudication"],
            output,
            expected_hashes=pins,
            review_kind=self.review_kind,
        )
        return receipt, output

    def test_preparation_is_blank_private_and_source_complete(self):
        self.assertEqual(len(self.docs), 3)
        self.assertEqual(
            self.packet["source_coverage"],
            {
                "source_records": 6,
                "source_sting_records": 4,
                "eligible_sting_records": 3,
                "records_with_comments": 2,
                "records_without_comments": 1,
                "selected_documents": 3,
                "documents_by_source_field": {"EVENT_COMMENTS": 2, "PATIENT_COMMENTS": 1},
            },
        )
        self.assertEqual(
            {doc["source_key"] for doc in self.docs.values()},
            {"PRIVATE-source-A", "PRIVATE-source-B"},
        )
        for value in (self.a, self.b):
            self.assertIsNone(value["independent_first_pass"])
            self.assertIsNone(value["reviewer"]["completed_at"])
            self.assertTrue(
                all(
                    row["status"] == "pending" and row["evidence"] is None for row in value["units"]
                )
            )
            self.assertFalse(any("source_key" in row for row in value["documents"]))
            self.assertFalse(
                any("prediction" in row or "group_id" in row for row in value["documents"])
            )
        self.assertIn("é: No sweating.\r\ncontinued", {row["text"] for row in self.docs.values()})
        self.assertTrue(all(name.startswith("d_") and len(name) == 34 for name in self.docs))
        self.assertFalse(self.prepare_receipt["public_release_approved"])
        self.assertEqual(self.packet_dir.stat().st_mode & 0o777, 0o700)
        self.assertTrue(
            all(path.stat().st_mode & 0o777 == 0o600 for path in self.packet_dir.iterdir())
        )

    def test_private_reference_uses_evaluation_only_and_preserves_originals(self):
        self._complete()
        pins = self._pins()
        originals = {key: path.read_bytes() for key, path in self.paths.items()}
        receipt, output = self._receive(pins=pins)
        private = json.loads((output / "reference.json").read_text())
        self.assertEqual(len(private["reference"]), 2)
        self.assertEqual(len(private["development_labels"]), 1)
        self.assertEqual(private["structured_observations"], [])
        self.assertEqual(private["source_coverage"], self.packet["source_coverage"])
        docs = {name: Document(**value) for name, value in private["documents"].items()}
        facts = {
            (row["document_id"], row["field"]): decode_response(json.dumps(row["evidence"]))
            for row in private["reference"]
        }
        self.assertEqual(benchmark_digest(docs, facts), private["benchmark_sha256"])
        self.assertEqual(sum(fact is None for fact in facts.values()), 1)
        for key, filename in (
            ("packet", "private-index.json"),
            ("first_pass_a", "first-pass-a.json"),
            ("first_pass_b", "first-pass-b.json"),
            ("mapping", "mapping.json"),
            ("adjudication", "adjudication.json"),
        ):
            self.assertEqual((output / filename).read_bytes(), originals[key])
            self.assertEqual(self.paths[key].read_bytes(), originals[key])
        encoded = json.dumps(receipt)
        for sentinel in [
            "PRIVATE-source",
            "PRIVATE-person",
            "PRIVATE-reviewer",
            "PRIVATE-group",
            "No sweating",
            "Pain only",
            str(self.root),
            "Invented reviewed",
            *self.docs,
        ]:
            self.assertNotIn(sentinel, encoded)
        self.assertFalse(receipt["clinical_admission"])
        self.assertFalse(receipt["human_independence_proven"])
        self.assertFalse(receipt["clinical_performance_estimated"])
        self.assertFalse(receipt["public_release_approved"])

    def test_blank_forms_or_missing_independence_cannot_be_received(self):
        with self.assertRaises(ValueError):
            self._receive()
        self._complete()
        for value in (None, False, 1):
            with self.subTest(value=value):
                self.a["independent_first_pass"] = value
                with self.assertRaisesRegex(ValueError, "independent first-pass"):
                    self._receive()

    def test_same_reviewer_or_person_and_nonhuman_declarations_rejected(self):
        self._complete()
        for key in ("reviewer_id", "person_id"):
            old = self.b["reviewer"][key]
            self.b["reviewer"][key] = " " + self.a["reviewer"][key].upper() + " "
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "distinct"):
                self._receive()
            self.b["reviewer"][key] = old
        self.b["reviewer"]["kind"] = "model"
        with self.assertRaisesRegex(ValueError, "human"):
            self._receive()

    def test_review_timestamps_and_elapsed_observations_are_required(self):
        self._complete()
        for invalid in (
            None,
            "",
            "PRIVATE-BAD-TIME",
            "9999-01-01T00:00:00Z",
            "2026-01-01T10:00:00",
        ):
            self.a["reviewer"]["completed_at"] = invalid
            with self.subTest(timestamp=invalid), self.assertRaises(ValueError) as caught:
                self._receive()
            self.assertNotIn("PRIVATE-BAD-TIME", str(caught.exception))
        self.a["reviewer"]["completed_at"] = "2026-01-01T10:00:00Z"
        self.adjudication["reviewer"]["completed_at"] = "2025-12-31T10:00:00Z"
        with self.assertRaisesRegex(ValueError, "predates"):
            self._receive()
        self.adjudication["reviewer"]["completed_at"] = "2026-01-01T10:00:00Z"
        for invalid in (None, True, -1, "3", float("nan"), float("inf"), 10**1000):
            self.a["units"][0]["seconds"] = invalid
            with self.subTest(seconds=type(invalid).__name__), self.assertRaises(ValueError):
                self._receive()
        self.a["units"][0]["seconds"] = 0
        self._receive()

    def test_complete_inventory_required_for_each_return(self):
        self._complete()
        for value in (self.a, self.b, self.mapping, self.adjudication):
            original = copy.deepcopy(value["units"])
            for replacement in (
                original[:-1],
                original + [original[0]],
                original + [{**original[0], "document_id": "PRIVATE-extra-unit"}],
            ):
                value["units"] = replacement
                with self.subTest(inventory=len(replacement)), self.assertRaises(ValueError):
                    self._receive()
            value["units"] = original

    def test_pending_ambiguous_and_excluded_are_never_null_truth(self):
        self._complete()
        initial = copy.deepcopy(self.a["units"][0])
        self.a["units"][0].update(status="pending", evidence=None)
        with self.assertRaisesRegex(ValueError, "unfinished"):
            self._receive()
        self.a["units"][0].update(
            status="ambiguous", evidence=None, reason="Two incompatible mentions."
        )
        self._receive()
        self.a["units"][0] = initial
        self.adjudication["units"][0].update(status="ambiguous", evidence=None)
        with self.assertRaisesRegex(ValueError, "unresolved adjudication"):
            self._receive()
        self.adjudication["units"][0].update(status="excluded", evidence=None)
        with self.assertRaisesRegex(ValueError, "exclusion disagree"):
            self._receive()
        self.mapping["units"][0]["status"] = "excluded"
        receipt, output = self._receive()
        private = json.loads((output / "reference.json").read_text())
        self.assertEqual(len(private["excluded_document_ids"]), 1)
        self.assertEqual(receipt["counts"]["excluded_documents"], 1)
        self.assertEqual(len(private["reference"]), 2)

    def test_exact_unicode_spans_and_status_evidence_are_required(self):
        self._complete()
        fact = self.a["units"][0]["evidence"]
        self.assertEqual(fact["start"], 3)
        original = copy.deepcopy(fact)
        for key, value in (
            ("start", 4),
            ("start", True),
            ("end", 4.5),
            ("literal", "PRIVATE-invented-literal"),
            ("assertion", "invalid"),
            ("time", "future"),
            ("subject", "animal"),
        ):
            self.a["units"][0]["evidence"] = {**original, key: value}
            with self.subTest(key=key, value=value), self.assertRaises(ValueError) as caught:
                self._receive()
            self.assertNotIn("PRIVATE-invented-literal", str(caught.exception))
        self.a["units"][0]["evidence"] = original
        self.a["units"][0]["status"] = "no_nominated_fact"
        with self.assertRaisesRegex(ValueError, "status and evidence"):
            self._receive()

    def test_text_instructions_and_field_inventory_cannot_change(self):
        self._complete()
        old = copy.deepcopy(self.a)
        for field, value in (("text", "PRIVATE-normalized-text"), ("source_field", "SWEATING")):
            self.a["documents"][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "documents changed"):
                self._receive()
            self.a = copy.deepcopy(old)
        self.a["instructions"] = "Altered annotation rule."
        with self.assertRaisesRegex(ValueError, "instructions changed"):
            self._receive()

    def test_unknown_grouping_and_unlocked_partitions_block_reference(self):
        self._complete()
        original = copy.deepcopy(self.mapping)
        for key, value in (
            ("status", "pending"),
            ("status", "uncertain"),
            ("group_id", None),
            ("group_basis", "reviewed_source"),
            ("group_basis", "unknown"),
            ("partition", None),
            ("uncertainty", ""),
            ("reason", ""),
        ):
            self.mapping["units"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self._receive()
            self.mapping = copy.deepcopy(original)
        self.mapping["locked"] = False
        with self.assertRaisesRegex(ValueError, "locked"):
            self._receive()

    def test_known_relations_and_conservative_groups_cannot_cross_partitions(self):
        self._complete()
        original = copy.deepcopy(self.mapping)
        self.mapping["units"][2]["group_id"] = "PRIVATE-wrong-group"
        with self.assertRaisesRegex(ValueError, "related documents"):
            self._receive()
        self.mapping = copy.deepcopy(original)
        self.mapping["units"][2]["partition"] = "development"
        with self.assertRaisesRegex(ValueError, "crosses partitions"):
            self._receive()
        self.mapping = copy.deepcopy(original)
        for identity_key in ("report_id", "event_id", "person_id"):
            self.mapping["units"][0][identity_key] = "PRIVATE-shared-identity"
            self.mapping["units"][1][identity_key] = "PRIVATE-shared-identity"
            with (
                self.subTest(identity_key=identity_key),
                self.assertRaisesRegex(ValueError, "related documents"),
            ):
                self._receive()
            self.mapping = copy.deepcopy(original)

    def test_event_or_report_basis_needs_its_separate_declared_identity(self):
        self._complete()
        for basis, key in (("reviewed_event", "event_id"), ("reviewed_report", "report_id")):
            self.mapping["units"][0]["group_basis"] = basis
            with self.assertRaisesRegex(ValueError, "lacks"):
                self._receive()
            self.mapping["units"][0][key] = "PRIVATE-declared-identity"
            self._receive()
            self.mapping["units"][0][key] = None

    def test_whole_file_pins_and_adjudication_bind_the_original_returns(self):
        self._complete()
        pins = self._pins()
        for key in pins:
            wrong = {**pins, key: "f" * 64}
            with self.subTest(key=key), self.assertRaises(ValueError):
                self._receive(pins=wrong)
        self.adjudication["first_pass_sha256"] = list(
            reversed(self.adjudication["first_pass_sha256"])
        )
        pins["adjudication"] = write_json(self.paths["adjudication"], self.adjudication)
        with self.assertRaisesRegex(ValueError, "adjudication input"):
            self._receive(pins=pins)
        with self.assertRaisesRegex(ValueError, "complete independent"):
            self._receive(pins={})

    def test_duplicate_json_extra_fields_and_malformed_enums_fail_closed(self):
        self._complete()
        original = copy.deepcopy(self.a)
        for status in ([], {}, 1, None):
            self.a["units"][0]["status"] = status
            with self.subTest(status=status), self.assertRaises(ValueError):
                self._receive()
        self.a = original
        self.a["PRIVATE-extra-key"] = "PRIVATE-sensitive-value"
        with self.assertRaises(ValueError) as caught:
            self._receive()
        self.assertNotIn("PRIVATE", str(caught.exception))
        del self.a["PRIVATE-extra-key"]
        pins = self._pins()
        raw = self.paths["first_pass_a"].read_text()
        self.paths["first_pass_a"].write_text('{"schema":"PRIVATE-secret",' + raw[1:])
        pins["first_pass_a"] = digest(self.paths["first_pass_a"])
        with self.assertRaisesRegex(ValueError, "duplicate JSON") as caught:
            self._receive(pins=pins)
        self.assertNotIn("PRIVATE-secret", str(caught.exception))

    def test_mixed_source_versions_and_bad_denominators_are_rejected(self):
        self._complete()
        original = copy.deepcopy(self.packet)
        changes = [
            lambda p: p.update(snapshot="original_2017_csv"),
            lambda p: p.update(source_sha256="bad"),
            lambda p: p["source_coverage"].update(records_without_comments=0),
            lambda p: p["source_coverage"].update(selected_documents=True),
            lambda p: p["documents"].append(copy.deepcopy(p["documents"][0])),
            lambda p: p["documents"][0].update(source_field=[]),
            lambda p: p["documents"][0].update(document_id="PRIVATE-source-identifier"),
        ]
        for change in changes:
            packet = copy.deepcopy(original)
            change(packet)
            write_json(self.paths["packet"], packet)
            with self.subTest(change=changes.index(change)), self.assertRaises(ValueError):
                self._receive()
        write_json(self.paths["packet"], original)

    def test_source_pins_and_exact_literal_eligibility_are_enforced(self):
        self.expanded.write_bytes(self.expanded.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            self._prepare(self.root / "bad-source")
        self.source_rows[0][1] = " sting"
        self._sources()
        with self.assertRaises(ValueError):
            self._prepare(self.root / "bad-event-type")

    def test_no_eligible_documents_preserves_private_denominators_without_forms(self):
        for nonblank_sweating, eligible in ((True, 0), (False, 4)):
            for row in self.source_rows:
                row[2] = "unknown" if nonblank_sweating else ""
                row[3] = " "
                row[4] = ""
            self._sources()
            output = self.root / f"no-eligible-{eligible}"
            receipt = self._prepare(output)
            private = json.loads((output / "private-index.json").read_text())
            self.assertEqual(receipt["status"], "no_eligible_documents")
            self.assertEqual(receipt["counts"], {"documents": 0})
            self.assertFalse(receipt["clinical_admission"])
            self.assertFalse(receipt["public_release_approved"])
            self.assertEqual([path.name for path in output.iterdir()], ["private-index.json"])
            self.assertEqual(private["documents"], [])
            coverage = private["source_coverage"]
            self.assertEqual(coverage["source_records"], 6)
            self.assertEqual(coverage["source_sting_records"], 4)
            self.assertEqual(coverage["eligible_sting_records"], eligible)
            self.assertEqual(coverage["records_with_comments"], 0)
            self.assertEqual(coverage["records_without_comments"], eligible)
            self.assertEqual(
                coverage["documents_by_source_field"], {"EVENT_COMMENTS": 0, "PATIENT_COMMENTS": 0}
            )
            self.assertEqual(private["source_sha256"], digest(self.expanded))
            self.assertEqual(private["source_protocol_sha256"], self.protocol_hash)
            self.assertEqual(private["instructions_sha256"], self.instructions_hash)
            self.assertEqual(
                receipt["whole_file_sha256"]["packet"], digest(output / "private-index.json")
            )
            self._complete()
            self.paths["packet"].write_bytes((output / "private-index.json").read_bytes())
            with self.assertRaisesRegex(ValueError, "nonempty unit inventory"):
                self._receive()

    def test_output_is_new_private_directory_outside_any_git_worktree(self):
        with self.assertRaises(FileExistsError):
            self._prepare(self.packet_dir)
        other = self.root / "other-worktree"
        other.mkdir()
        (other / ".git").write_text("gitdir: invented-other-worktree\n")
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            self._prepare(other / "private-output")
        linked = self.root / "linked"
        linked.symlink_to(self.packet_dir, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "linked parents"):
            self._prepare(linked / "output")
        alias = self.root / "source-link.csv"
        alias.symlink_to(self.expanded)
        self.expanded = alias
        with self.assertRaises(ValueError):
            self._prepare(self.root / "linked-input")

    def test_cli_returns_only_technical_receipt_and_generic_failure(self):
        args = [
            "prepare",
            "--review-kind",
            "human",
            "--protocol",
            str(self.protocol),
            "--protocol-sha256",
            self.protocol_hash,
            "--original-csv",
            str(self.original),
            "--expanded-csv",
            str(self.expanded),
            "--instructions",
            str(self.instructions),
            "--instructions-sha256",
            self.instructions_hash,
            "--output-dir",
            str(self.root / "cli-packet"),
        ]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(main(args), 0)
        self.assertEqual(json.loads(stdout.getvalue())["counts"]["documents"], 3)
        self.assertNotIn("PRIVATE-source", stdout.getvalue() + stderr.getvalue())
        self._complete()
        pins = self._pins()
        receive_args = ["receive", "--review-kind", "human"]
        for key, path in self.paths.items():
            name = key.replace("_", "-")
            receive_args.extend(["--" + name, str(path), "--" + name + "-sha256", pins[key]])
        receive_args.extend(["--output-dir", str(self.root / "cli-reference")])
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(main(receive_args), 0)
        self.assertEqual(
            json.loads(stdout.getvalue())["status"], "private_reference_mechanically_validated"
        )
        self.a["reviewer"]["completed_at"] = "PRIVATE-sensitive-timestamp"
        pins = self._pins()
        for key in self.paths:
            index = receive_args.index("--" + key.replace("_", "-") + "-sha256") + 1
            receive_args[index] = pins[key]
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(main(receive_args), 1)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "failed")
        for private in ("PRIVATE-sensitive-timestamp", "PRIVATE-source", str(self.root)):
            self.assertNotIn(private, stdout.getvalue() + stderr.getvalue())


class MappingV3Tests(unittest.TestCase):
    def setUp(self):
        self.docs = {f"invented-{i}": {"source_key": f"source-{i}"} for i in range(4)}
        self.value = {
            "schema": "v01-source-mapping-v3",
            "packet_sha256": "c" * 64,
            "reviewer": identity("mapping-v3"),
            "locked": True,
            "units": [
                {
                    "document_id": name,
                    "status": "admitted",
                    "report_associations": [],
                    "event_id": None,
                    "person_id": None,
                    "group_id": "group-AB",
                    "group_basis": "conservative_possible_overlap",
                    "partition": "evaluation",
                    "reason": "Invented source review.",
                    "uncertainty": "Event identity unresolved.",
                    "seconds": 1,
                }
                for name in self.docs
            ],
        }
        units = self.value["units"]
        units[0]["report_associations"] = [self.association("A"), self.association("B")]
        units[1]["report_associations"] = [self.association("A")]
        units[2]["report_associations"] = [self.association("B")]
        units[3].update(group_id="group-unlinked", partition="development")

    @staticmethod
    def association(report, relationship="supplied_citation"):
        return {
            "report_id": report,
            "relationship": relationship,
            "basis": "Invented supplied citation or named candidate.",
            "uncertainty": "External full report and event identity unverified.",
        }

    def validate(self):
        return _mapping(self.value, self.docs, "c" * 64, "human")

    def test_multiple_and_possible_associations_remain_explicit(self):
        rows = self.validate()
        self.assertEqual(len(rows["invented-0"]["report_associations"]), 2)
        self.value["units"][0]["report_associations"][1]["relationship"] = "possible_report"
        rows = self.validate()
        self.assertEqual(
            rows["invented-0"]["report_associations"][1]["relationship"], "possible_report"
        )
        self.value["units"][0]["group_basis"] = "reviewed_report"
        with self.assertRaisesRegex(ValueError, "conservative grouping"):
            self.validate()

    def test_overlap_cannot_cross_groups_or_partitions_even_through_excluded_bridge(self):
        original = copy.deepcopy(self.value)
        for excluded in (False, True):
            for relationship in ("supplied_citation", "possible_report"):
                for split in ("different_group", "different_partition"):
                    self.value = copy.deepcopy(original)
                    units = self.value["units"]
                    units[0]["report_associations"][1]["relationship"] = relationship
                    if excluded:
                        units[0].update(
                            status="excluded", group_id=None, group_basis=None, partition=None
                        )
                    if split == "different_group":
                        units[2]["group_id"] = "group-B"
                    else:
                        units[2]["partition"] = "development"
                    with self.subTest(excluded=excluded, relationship=relationship, split=split):
                        with self.assertRaisesRegex(ValueError, "cross"):
                            self.validate()
                    units[2].update(group_id="group-AB", partition="evaluation")
                    self.validate()

    def test_excluded_source_event_and_person_bridges_retain_dependence(self):
        original = copy.deepcopy(self.value)
        for kind in ("source_key", "event_id", "person_id"):
            self.value = copy.deepcopy(original)
            units = self.value["units"]
            units[0].update(status="excluded", group_id=None, group_basis=None, partition=None)
            units[0]["report_associations"] = [self.association("A")]
            units[2]["report_associations"] = []
            units[2]["group_id"] = "group-B"
            if kind == "source_key":
                self.docs["invented-2"][kind] = self.docs["invented-0"][kind]
            else:
                self.docs["invented-2"]["source_key"] = "source-2"
                units[0][kind] = units[2][kind] = "invented-reviewed-identity"
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "related documents"):
                self.validate()

    def test_malformed_missing_and_duplicate_associations_fail_closed(self):
        original = copy.deepcopy(self.value)
        bad = [
            None,
            {},
            [self.association("A"), self.association("A", "possible_report")],
            [{**self.association("A"), "report_id": " "}],
            [{**self.association("A"), "relationship": "confirmed_event"}],
            [{**self.association("A"), "relationship": []}],
            [{**self.association("A"), "basis": ""}],
            [{**self.association("A"), "uncertainty": None}],
            [{**self.association("A", "possible_report"), "uncertainty": ""}],
            [{**self.association("A"), "extra": True}],
        ]
        for associations in bad:
            self.value = copy.deepcopy(original)
            self.value["units"][0]["report_associations"] = associations
            with self.subTest(associations=associations), self.assertRaises(ValueError):
                self.validate()
        self.value = copy.deepcopy(original)
        self.value["units"][3]["uncertainty"] = ""
        with self.assertRaisesRegex(ValueError, "nonblank"):
            self.validate()

    def test_possible_only_membership_cannot_be_reviewed_report_evidence(self):
        row = self.value["units"][0]
        row["report_associations"] = [self.association("A", "possible_report")]
        row["group_basis"] = "reviewed_report"
        with self.assertRaisesRegex(ValueError, "lacks report evidence"):
            self.validate()
        row["report_associations"] = [self.association("A")]
        self.validate()


def agent_identity(suffix):
    return {
        "reviewer_id": "PRIVATE-agent-" + suffix,
        "kind": "agent",
        "provider": "Invented fixture provider",
        "model": "Invented fixture model",
        "model_revision": None,
        "runtime": "Invented fixture runtime",
        "session_id": "PRIVATE-session-" + suffix,
        "run_id": None,
        "prompt_sha256": "a" * 64,
        "execution_record_sha256": "b" * 64,
        "elapsed_seconds": None,
        "completed_at": "2026-01-01T10:00:00Z",
    }


class AgentAnnotationIntakeTests(unittest.TestCase):
    def setUp(self):
        self.f = AnnotationIntakeTests()
        self.f.review_kind = "agent"
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def _complete(self):
        self.f._complete()
        for value, suffix in (
            (self.f.a, "A"),
            (self.f.b, "B"),
            (self.f.mapping, "M"),
            (self.f.adjudication, "C"),
        ):
            value["reviewer"] = agent_identity(suffix)
        for value in (self.f.a, self.f.b):
            del value["independent_first_pass"]
            value["isolated_first_pass"] = True

    def test_packet_and_all_roles_are_explicitly_agent_review(self):
        self.assertEqual(self.f.packet["schema"], "v01-annotation-packet-v2")
        self.assertEqual(self.f.packet["review_kind"], "agent")
        self.assertEqual(self.f.prepare_receipt["review_kind"], "agent")
        for value in (self.f.a, self.f.b, self.f.mapping, self.f.adjudication):
            self.assertTrue(value["schema"].endswith("-v2"))
            self.assertEqual(value["reviewer"]["kind"], "agent")
            self.assertNotIn("person_id", value["reviewer"])
            self.assertNotIn("expertise", value["reviewer"])
            self.assertIsNone(value["reviewer"]["session_id"])
        self.assertIsNone(self.f.a["isolated_first_pass"])
        self.assertIn("person_id", self.f.mapping["units"][0])

    def test_agent_reference_is_distinct_and_preserves_provenance_and_originals(self):
        self._complete()
        pins = self.f._pins()
        originals = {key: path.read_bytes() for key, path in self.f.paths.items()}
        receipt, output = self.f._receive(pins=pins)
        self.assertFalse((output / "reference.json").exists())
        private = json.loads((output / "agent-reference.json").read_text())
        self.assertEqual(private["schema"], "v01-agent-adjudicated-reference-v1")
        self.assertEqual(private["reference_kind"], "agent_adjudicated_source_documentation")
        self.assertEqual(private["comparison_interpretation"], "agreement_with_agent_reference")
        self.assertEqual(private["reviewer_provenance"]["first_pass_a"], self.f.a["reviewer"])
        self.assertEqual(private["input_sha256"], pins)
        self.assertEqual(private["structured_observations"], [])
        self.assertFalse(private["adjudication_session_reused"])
        for key in (
            "clinical_admission",
            "clinical_accuracy_validated",
            "independent_errors_proven",
            "agent_session_isolation_proven",
            "agent_execution_records_verified",
            "human_workload_estimated",
        ):
            self.assertIs(private[key], False)
        for key, name in (
            ("packet", "private-index.json"),
            ("first_pass_a", "first-pass-a.json"),
            ("first_pass_b", "first-pass-b.json"),
            ("mapping", "mapping.json"),
            ("adjudication", "adjudication.json"),
        ):
            self.assertEqual((output / name).read_bytes(), originals[key])
        self.assertEqual(receipt["status"], "private_agent_reference_mechanically_validated")
        self.assertEqual(
            receipt["whole_file_sha256"]["private_reference"],
            digest(output / "agent-reference.json"),
        )
        public = json.dumps(receipt)
        for sentinel in (
            "PRIVATE",
            "Invented fixture",
            "No sweating",
            str(self.f.root),
            *self.f.docs,
        ):
            self.assertNotIn(sentinel, public)

    def test_first_passes_require_distinct_sessions_and_isolation_declarations(self):
        self._complete()
        original = copy.deepcopy(self.f.b)
        for field in ("session_id", "reviewer_id"):
            self.f.b["reviewer"][field] = " " + self.f.a["reviewer"][field].upper() + " "
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "distinct"):
                self.f._receive()
            self.f.b = copy.deepcopy(original)
        for value in (None, False, 1):
            self.f.a["isolated_first_pass"] = value
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, "first-pass declaration"),
            ):
                self.f._receive()

    def test_agent_provenance_requires_actual_identifiers_or_explicit_unavailable_fields(self):
        self._complete()
        original = copy.deepcopy(self.f.a["reviewer"])
        mutations = [
            (key, None) for key in ("provider", "model", "runtime", "session_id", "reviewer_id")
        ]
        mutations += [
            ("model_revision", 1),
            ("run_id", []),
            ("prompt_sha256", "PRIVATE-not-a-hash"),
            ("execution_record_sha256", "F" * 64),
            ("elapsed_seconds", -1),
            ("elapsed_seconds", True),
            ("elapsed_seconds", float("nan")),
            ("completed_at", "2026-01-01T10:00:00"),
        ]
        for field, value in mutations:
            self.f.a["reviewer"] = {**original, field: value}
            with self.subTest(field=field, value=value), self.assertRaises(ValueError) as caught:
                self.f._receive()
            self.assertNotIn("PRIVATE", str(caught.exception))
        self.f.a["reviewer"] = {
            **original,
            "model_revision": "fixture-1",
            "run_id": "PRIVATE-run-A",
            "elapsed_seconds": 8.25,
        }
        self.f._receive()

    def test_all_roles_reject_mixed_modes_and_legacy_requires_explicit_selection(self):
        self._complete()
        for value in (self.f.a, self.f.b, self.f.mapping, self.f.adjudication):
            original = copy.deepcopy(value)
            value["reviewer"] = identity("H")
            with self.subTest(role=value["schema"]), self.assertRaises(ValueError):
                self.f._receive()
            value.clear()
            value.update(original)
            value["schema"] = value["schema"].replace("-v2", "-v1")
            with self.subTest(schema=value["schema"]), self.assertRaises(ValueError):
                self.f._receive()
            value.clear()
            value.update(original)
        self.f.review_kind = "human"
        with self.assertRaises(ValueError):
            self.f._receive()
        self.f.review_kind = "agent"
        self.f.packet["review_kind"] = "human"
        write_json(self.f.paths["packet"], self.f.packet)
        with self.assertRaisesRegex(ValueError, "review kind"):
            self.f._receive()

    def test_unobserved_agent_unit_timing_stays_null_and_reuse_is_disclosed(self):
        self._complete()
        for value in (self.f.a, self.f.b, self.f.mapping, self.f.adjudication):
            for row in value["units"]:
                row["seconds"] = None
        self.f.adjudication["reviewer"] = copy.deepcopy(self.f.a["reviewer"])
        self.f.adjudication["reviewer"]["elapsed_seconds"] = 12.5
        receipt, output = self.f._receive()
        private = json.loads((output / "agent-reference.json").read_text())
        self.assertTrue(private["adjudication_session_reused"])
        self.assertIsNone(private["reviewer_provenance"]["first_pass_a"]["elapsed_seconds"])
        self.assertEqual(private["reviewer_provenance"]["adjudication"]["elapsed_seconds"], 12.5)
        self.assertTrue(
            all(
                row["seconds"] is None
                for row in json.loads((output / "first-pass-a.json").read_text())["units"]
            )
        )
        self.assertFalse(receipt["human_workload_estimated"])
        self.assertEqual(
            receipt["timing_semantics"], "declared_agent_elapsed_seconds_or_unavailable"
        )
        self.f.a["units"][0]["seconds"] = -1
        with self.assertRaises(ValueError):
            self.f._receive()

    def test_agent_mode_retains_linkage_and_ambiguity_holds(self):
        self._complete()
        original = copy.deepcopy(self.f.mapping)
        self.f.mapping["units"][2]["partition"] = "development"
        with self.assertRaisesRegex(ValueError, "crosses partitions"):
            self.f._receive()
        self.f.mapping = original
        self.f.adjudication["units"][0].update(status="ambiguous", evidence=None)
        with self.assertRaisesRegex(ValueError, "unresolved adjudication"):
            self.f._receive()

    def test_fresh_adjudication_session_with_same_reviewer_id_is_not_session_reuse(self):
        self._complete()
        self.f.adjudication["reviewer"]["reviewer_id"] = self.f.a["reviewer"]["reviewer_id"]
        _, output = self.f._receive()
        private = json.loads((output / "agent-reference.json").read_text())
        self.assertFalse(private["adjudication_session_reused"])

    def test_adjudication_reuse_of_mapping_session_is_disclosed(self):
        self._complete()
        self.f.adjudication["reviewer"]["session_id"] = (
            " " + self.f.mapping["reviewer"]["session_id"].upper() + " "
        )
        _, output = self.f._receive()
        private = json.loads((output / "agent-reference.json").read_text())
        self.assertTrue(private["adjudication_session_reused"])

    def test_default_agent_cli_never_reports_human_reference_or_private_failures(self):
        self._complete()
        pins = self.f._pins()
        args = ["receive"]
        for key, path in self.f.paths.items():
            name = key.replace("_", "-")
            args.extend(["--" + name, str(path), "--" + name + "-sha256", pins[key]])
        args.extend(["--output-dir", str(self.f.root / "cli-agent-reference")])
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(main(args), 0)
        receipt = json.loads(stdout.getvalue())
        self.assertEqual(receipt["schema"], "v01-annotation-technical-receipt-v2")
        self.assertEqual(receipt["review_kind"], "agent")
        self.assertNotIn("PRIVATE", stdout.getvalue())
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(main(args), 1)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "failed")
        self.assertNotIn(str(self.f.root), stdout.getvalue())

    def test_empty_agent_selection_is_a_negative_result_without_reference(self):
        for row in self.f.source_rows:
            row[2] = "observed"
        self.f._sources()
        output = self.f.root / "empty-agent-packet"
        receipt = self.f._prepare(output)
        self.assertEqual(receipt["status"], "no_eligible_documents")
        self.assertEqual(receipt["review_kind"], "agent")
        self.assertEqual([path.name for path in output.iterdir()], ["private-index.json"])


if __name__ == "__main__":
    unittest.main()
