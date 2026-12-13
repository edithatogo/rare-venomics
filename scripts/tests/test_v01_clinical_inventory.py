"""Invented cells exercise literal identity, ambiguity and aggregate privacy."""

import copy
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import v01_clinical_inventory as M


def fixture():
    fields = ["PAIN", "BLOOD_PRESSURE", "EVENT_COMMENTS", "PATIENT_COMMENTS"]
    headers = ["CSIRO_ID", "EVENT_TYPE", *fields]
    data = [
        ["invented-one", "sting", "No pain", "150/80", "If pain develops", ""],
        ["invented-two", "sting", "No pain", "not taken", "", "Historical pain; pain"],
        ["invented-specimen", "specimen", "", "", "", ""],
    ]
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows(data)
    raw = stream.getvalue().encode("cp1252")
    spec = {
        "source": {
            "sha256": M.digest(raw),
            "bytes": len(raw),
            "encoding": "cp1252",
            "rows": 3,
            "selection": {"EVENT_TYPE": "sting"},
            "selected_records": 2,
            "excluded_types": {"specimen": 1, "salp": 0},
            "fields": fields,
        },
        "expected_review_units": 5,
        "cell_statuses": [
            "clinical_content",
            "source_context",
            "explicit_unknown",
            "other_content",
            "unresolvable",
        ],
        "domains": ["pain", "blood_pressure"],
        "assertions": [
            "affirmed",
            "negated",
            "uncertain",
            "not_measured",
            "unparsed_value",
            "mixed",
        ],
        "scopes": [
            "cell_statement",
            "group_report",
            "reference_only",
            "general_information",
            "unclear",
        ],
        "subjects": ["unspecified", "explicit_patient", "other_person", "group"],
        "temporalities": [
            "unspecified",
            "acute_event",
            "ongoing",
            "historical",
            "hypothetical",
            "future",
        ],
    }
    return raw, spec


def review_for(packet):
    decisions = []
    for unit in packet["units"]:
        text, field = unit["text"], unit["field"]
        assertion = {
            "No pain": "negated",
            "not taken": "not_measured",
            "150/80": "unparsed_value",
            "If pain develops": "uncertain",
        }.get(text, "affirmed")
        temporal = (
            "historical"
            if text.startswith("Historical")
            else "hypothetical"
            if text.startswith("If")
            else "unspecified"
        )
        decisions.append(
            {
                "unit_id": unit["unit_id"],
                "status": "clinical_content",
                "reason": "Invented manual source decision.",
                "facts": [
                    {
                        "domain": "blood_pressure" if field == "BLOOD_PRESSURE" else "pain",
                        "assertion": assertion,
                        "scope": "cell_statement",
                        "subject": "unspecified",
                        "temporality": temporal,
                        "evidence": text,
                        "start": 0,
                        "end": len(text),
                        "note": "Literal only; no units, patient truth or care sequence inferred.",
                    }
                ],
            }
        )
    return {
        "reference_kind": "agent_reviewed_cell_literals",
        "session_id": "invented-session",
        "packet_sha256": M.digest(M.encode(packet)),
        "decisions": decisions,
    }


class Inventory(unittest.TestCase):
    def test_counts_preserve_shared_literals_and_blank_cells(self):
        raw, spec = fixture()
        packet, occurrences, coverage = M.prepare(raw, spec)
        review = review_for(packet)
        summary = M.summarize(packet, occurrences, review, spec, M.digest(M.encode(occurrences)))
        self.assertEqual((coverage["review_units"], coverage["records_with_comments"]), (5, 2))
        self.assertEqual(coverage["fields"]["PAIN"]["nonblank_cells"], 2)
        self.assertEqual(coverage["fields"]["PAIN"]["distinct_nonblank_literals"], 1)
        self.assertEqual(summary["field_source_cell_status"]["PATIENT_COMMENTS"]["blank"], 1)
        denied = [
            row for row in summary["domain_by_source_field"] if row["assertion"] == "negated"
        ][0]
        self.assertEqual(
            (
                denied["distinct_literal_units"],
                denied["source_cells"],
                denied["source_records_containing_literal"],
            ),
            (1, 2, 2),
        )
        self.assertFalse(summary["occurrence_context_reviewed"])
        self.assertFalse(summary["clinical_prevalence_estimated"])
        public = M.encode(summary).decode()
        for private in ("invented-one", "150/80", "Historical pain; pain"):
            self.assertNotIn(private, public)

    def test_reject_source_mutation_and_bad_inventory(self):
        raw, spec = fixture()
        with self.assertRaisesRegex(ValueError, "source identity"):
            M.prepare(raw + b"\n", spec)
        for field, value in (
            ("rows", 4),
            ("selected_records", 3),
            ("selection", {"EVENT_TYPE": "specimen"}),
            ("fields", ["PAIN", "PAIN"]),
        ):
            altered = copy.deepcopy(spec)
            altered["source"][field] = value
            with self.assertRaises(ValueError):
                M.prepare(raw, altered)
        altered = copy.deepcopy(spec)
        altered["expected_review_units"] = 6
        with self.assertRaisesRegex(ValueError, "review inventory"):
            M.prepare(raw, altered)
        for mutated in (
            raw.replace(b"invented-two", b"invented-one"),
            raw.replace(b"invented-two", b" "),
            raw.replace(b"PAIN,BLOOD_PRESSURE", b"PAIN,PAIN"),
            raw.replace(b"invented-one,sting", b"invented-one,sting,extra"),
            raw.replace(b"Historical pain; pain", b"").replace(
                b"invented-two,sting,No pain,not taken,,", b"invented-two,sting"
            ),
        ):
            altered = copy.deepcopy(spec)
            altered["source"].update(bytes=len(mutated), sha256=M.digest(mutated))
            with self.assertRaises(ValueError):
                M.prepare(mutated, altered)

    def test_reject_incomplete_rebound_or_malformed_decisions(self):
        packet, _, _ = M.prepare(*fixture())
        spec = fixture()[1]
        changes = (
            lambda r: r.update(packet_sha256="0" * 64),
            lambda r: r.update(reference_kind="clinical-gold"),
            lambda r: r.update(session_id=" "),
            lambda r: r.update(decisions={}),
            lambda r: r["decisions"].pop(),
            lambda r: r["decisions"].append(r["decisions"][0]),
            lambda r: r["decisions"][0].update(unit_id="unknown"),
            lambda r: r["decisions"][0].update(extra=True),
            lambda r: r["decisions"][0].update(status="source_context"),
            lambda r: r["decisions"][0].update(reason=""),
        )
        for change in changes:
            review = review_for(packet)
            change(review)
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    M.validate_review(packet, review, spec)

    def test_spans_categories_duplicates_and_uncertainty(self):
        packet, _, _ = M.prepare(*fixture())
        spec = fixture()[1]
        for key, value in (
            ("start", True),
            ("end", 0),
            ("start", -1),
            ("end", 500),
            ("evidence", "invented quote"),
            ("domain", "confirmed_irukandji"),
            ("scope", "verified_patient"),
            ("note", ""),
        ):
            review = review_for(packet)
            review["decisions"][0]["facts"][0][key] = value
            with self.subTest(key=key, value=value):
                with self.assertRaises(ValueError):
                    M.validate_review(packet, review, spec)
        review = review_for(packet)
        review["decisions"][0]["facts"].append(copy.deepcopy(review["decisions"][0]["facts"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate fact"):
            M.validate_review(packet, review, spec)
        review = review_for(packet)
        review["decisions"][0]["facts"][0]["extra"] = True
        with self.assertRaisesRegex(ValueError, "fact schema"):
            M.validate_review(packet, review, spec)
        review = review_for(packet)
        review["decisions"][0].update(
            status="unresolvable", facts=[], reason="Invented unresolved literal."
        )
        self.assertEqual(len(M.validate_review(packet, review, spec)), 5)

    def test_reject_occurrence_leakage_and_double_counting(self):
        packet, occurrences, _ = M.prepare(*fixture())
        spec, review = fixture()[1], review_for(packet)
        changes = (
            lambda o: o.update(packet_sha256="0" * 64),
            lambda o: o.update(occurrence_context_reviewed=True),
            lambda o: o.update(dependence_groups=2),
            lambda o: o["records"].append(o["records"][0]),
            lambda o: o["records"].pop(),
            lambda o: o["records"][0]["units"].pop("PAIN"),
            lambda o: o["records"][0]["units"].update(PAIN="unit-0002"),
            lambda o: o["records"][0]["units"].update(BLOOD_PRESSURE=None),
        )
        for change in changes:
            altered = copy.deepcopy(occurrences)
            change(altered)
            with self.assertRaises(ValueError):
                M.summarize(packet, altered, review, spec, M.digest(M.encode(occurrences)))

    def test_frozen_receiving_uses_original_bytes(self):
        raw, spec = fixture()
        packet, occurrences, _ = M.prepare(raw, spec)
        review = review_for(packet)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contents = {
                "specification": M.encode(spec),
                "packet": M.encode(packet),
                "occurrences": M.encode(occurrences),
                "review": json.dumps(review, separators=(",", ":")).encode(),
            }
            paths = {key: root / (key + ".json") for key in contents}
            for key, value in contents.items():
                paths[key].write_bytes(value)
            freeze = {
                "schema": "v01-clinical-information-audit-freeze-v1",
                "status": "frozen_before_new_annotation",
                "protocol_sha256": M.digest(contents["specification"]),
                "inputs": {
                    key + ".json": M.digest(contents[key]) for key in ("packet", "occurrences")
                },
            }
            frozen = root / "freeze.json"
            frozen.write_bytes(M.encode(freeze))
            args = (
                frozen,
                M.digest(frozen.read_bytes()),
                *paths.values(),
                M.digest(contents["review"]),
            )
            result = M.receive(*args)
            self.assertEqual(
                result["input_bindings"]["review_sha256"], M.digest(contents["review"])
            )
            self.assertNotEqual(
                result["canonical_review_sha256"], result["input_bindings"]["review_sha256"]
            )
            for key, path in paths.items():
                path.write_bytes(contents[key] + b" ")
                with self.assertRaises(ValueError):
                    M.receive(*args)
                path.write_bytes(contents[key])
            freeze["status"] = "draft"
            frozen.write_bytes(M.encode(freeze))
            with self.assertRaisesRegex(ValueError, "unfrozen"):
                M.receive(
                    frozen,
                    M.digest(frozen.read_bytes()),
                    *paths.values(),
                    M.digest(contents["review"]),
                )

    def test_compressed_occurrence_tamper_and_boolean_group_rejected(self):
        packet, occurrences, _ = M.prepare(*fixture())
        spec, review = fixture()[1], review_for(packet)
        frozen_hash = M.digest(M.encode(occurrences))
        altered = copy.deepcopy(occurrences)
        altered["records"][0]["units"]["PAIN"] = None
        with self.assertRaisesRegex(ValueError, "binding"):
            M.summarize(packet, altered, review, spec, frozen_hash)
        altered = copy.deepcopy(occurrences)
        altered["dependence_groups"] = True
        with self.assertRaisesRegex(ValueError, "binding"):
            M.summarize(packet, altered, review, spec, M.digest(M.encode(altered)))

    def test_empty_field_and_reordered_duplicate_fact(self):
        raw, spec = fixture()
        rows = list(csv.reader(io.StringIO(raw.decode())))
        rows[0].append("EMPTY")
        for row in rows[1:]:
            row.append("   ")
        stream = io.StringIO()
        csv.writer(stream).writerows(rows)
        raw = stream.getvalue().encode()
        spec["source"]["fields"].append("EMPTY")
        spec["source"].update(bytes=len(raw), sha256=M.digest(raw))
        packet, occurrences, _ = M.prepare(raw, spec)
        review = review_for(packet)
        result = M.summarize(packet, occurrences, review, spec, M.digest(M.encode(occurrences)))
        self.assertEqual(result["field_unit_status"]["EMPTY"], {})
        self.assertEqual(result["field_source_cell_status"]["EMPTY"], {"blank": 2})
        fact = review["decisions"][0]["facts"][0]
        review["decisions"][0]["facts"].append(dict(reversed(list(fact.items()))))
        with self.assertRaisesRegex(ValueError, "duplicate fact"):
            M.validate_review(packet, review, spec)

    def test_structural_guards_still_apply_with_reviewed_occurrence_hash(self):
        packet, occurrences, _ = M.prepare(*fixture())
        spec, review = fixture()[1], review_for(packet)
        for change in (
            lambda o: o.update(packet_sha256="0" * 64),
            lambda o: o.update(occurrence_context_reviewed=True),
            lambda o: o.update(dependence_groups=2),
            lambda o: o["records"].append(o["records"][0]),
            lambda o: o["records"][0]["units"].pop("PAIN"),
            lambda o: o["records"][0]["units"].update(PAIN="unit-0002"),
            lambda o: o["records"].pop(),
        ):
            altered = copy.deepcopy(occurrences)
            change(altered)
            with self.assertRaises(ValueError):
                M.summarize(packet, altered, review, spec, M.digest(M.encode(altered)))
        for value in (None, "invalid", 42):
            altered = copy.deepcopy(review)
            altered["decisions"][0] = value
            with self.assertRaises(ValueError):
                M.validate_review(packet, altered, spec)
            altered = copy.deepcopy(review)
            altered["decisions"][0]["facts"][0] = value
            with self.assertRaises(ValueError):
                M.validate_review(packet, altered, spec)


if __name__ == "__main__":
    unittest.main()
