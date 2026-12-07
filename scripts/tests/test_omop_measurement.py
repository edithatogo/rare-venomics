"""Invented measurement records and vocabulary only; no production ETL."""

import sys
import unittest
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_extraction_eval import Evidence
from omop_measurement import Measurement, Visit, project_measurements
from omop_vocabulary import Concept, Relationship

DAY = date(2026, 12, 7)
START = date(2020, 1, 1)
END = date(2099, 12, 31)
KEY = ("synthetic-document", "measurement")
FACT = Evidence(0, 7, "example", "present", "current", "patient")
SOURCE = Concept(
    101,
    "invented-source",
    "mass-concentration",
    "Measurement",
    None,
    START,
    END,
    None,
)
TARGET = Concept(
    102,
    "invented-target",
    "mass-concentration",
    "Measurement",
    "S",
    START,
    END,
    None,
)
MG = Concept(103, "UCUM", "mg/L", "Unit", "S", START, END, None)
G = Concept(104, "UCUM", "g/L", "Unit", "S", START, END, None)
TYPE = Concept(105, "invented-type", "source-type", "Type Concept", "S", START, END, None)
CONCEPTS = (SOURCE, TARGET, MG, G, TYPE)
MAPPING_PAIRS = ((101, 102), (103, 103), (104, 104))
LINKS = tuple(Relationship(a, b, "Maps to", START, END, None) for a, b in MAPPING_PAIRS)
ROW = Measurement(
    KEY,
    1,
    11,
    21,
    DAY,
    105,
    "invented-source",
    "mass-concentration",
    "250",
    "mg/L",
    True,
)
VISIT = Visit(11, DAY, DAY)


class OmopMeasurement(unittest.TestCase):
    def project(self, rows=(ROW,), **overrides):
        context = {
            "facts": {KEY: FACT},
            "person_ids": {11},
            "visits": {21: VISIT},
            "concepts": CONCEPTS,
            "relationships": LINKS,
            "release_date": DAY,
            "canonical_units": {102: "g/L"},
        }
        context.update(overrides)
        return project_measurements(rows, **context)

    def status(self, row=ROW, **overrides):
        return self.project((row,), **overrides)[0]["status"]

    def test_native_measurement_and_separate_normalized_value(self):
        result = self.project()[0]
        self.assertEqual(result["status"], "candidate")
        row = result["measurement"]
        self.assertEqual(row["measurement_id"], 1)
        self.assertEqual(row["person_id"], 11)
        self.assertEqual(row["visit_occurrence_id"], 21)
        self.assertEqual(row["measurement_date"], DAY.isoformat())
        self.assertIsNone(row["measurement_datetime"])
        self.assertEqual(row["measurement_concept_id"], 102)
        self.assertEqual(row["measurement_source_concept_id"], 101)
        self.assertEqual(row["measurement_type_concept_id"], 105)
        self.assertEqual(row["value_as_number"], 250.0)
        self.assertEqual(row["value_source_value"], "250")
        self.assertEqual(row["unit_concept_id"], 103)
        self.assertEqual(row["unit_source_concept_id"], 103)
        self.assertEqual(row["unit_source_value"], "mg/L")
        self.assertEqual(result["analytic_value"], 0.25)
        self.assertEqual(result["analytic_unit"], "g/L")
        self.assertFalse(result["analysis_admitted"])

    def test_unselected_quantity_is_not_converted_and_visit_not_invented(self):
        result = self.project((replace(ROW, visit_id=None),), canonical_units={})[0]
        self.assertEqual(result["status"], "candidate")
        self.assertIsNone(result["measurement"]["visit_occurrence_id"])
        self.assertIsNone(result["analytic_value"])
        self.assertIsNone(result["analytic_unit"])
        result = self.project((replace(ROW, value_literal="0.25", unit_ucum="g/L"),))[0]
        self.assertEqual(result["analytic_value"], 0.25)

    def test_invalid_identity_and_duplicate_source_keys_reject_batch(self):
        for rows in (
            (ROW, ROW),
            (ROW, replace(ROW, measurement_id=2)),
            (ROW, replace(ROW, key=("synthetic-other", "test"))),
            (replace(ROW, measurement_id=True),),
            (replace(ROW, person_id=0),),
            (replace(ROW, visit_id=False),),
            (replace(ROW, type_concept_id=0),),
            (replace(ROW, key=("", "measurement")),),
            (replace(ROW, key=("synthetic-document", "")),),
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.project(rows)

    def test_reference_registry_keys_are_positive_integer_ids(self):
        for overrides in ({"person_ids": {True}}, {"visits": {True: VISIT}}):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.project(**overrides)
        with self.assertRaises(ValueError):
            self.project(person_ids={True}, visits={1: VISIT})

    def test_person_visit_and_date_holds(self):
        for row, overrides, reason in (
            (ROW, {"person_ids": set()}, "subject_unresolved"),
            (ROW, {"visits": {}}, "visit_unresolved"),
            (ROW, {"visits": {21: Visit(12, DAY, DAY)}}, "visit_unresolved"),
            (ROW, {"visits": {21: Visit(11, END, START)}}, "visit_unresolved"),
            (ROW, {"visits": {21: Visit(11, datetime(2026, 12, 7), DAY)}}, "visit_unresolved"),
            (ROW, {"visits": {21: Visit(11, DAY, datetime(2026, 12, 7))}}, "visit_unresolved"),
            (replace(ROW, observed_on=END), {}, "date_outside_visit"),
            (replace(ROW, observed_on=None), {}, "time_unresolved"),
            (replace(ROW, observed_on=datetime(2026, 12, 7)), {}, "time_unresolved"),
        ):
            with self.subTest(reason=reason, row=row):
                result = self.project((row,), **overrides)[0]
                self.assertEqual(result["status"], reason)
                self.assertIsNone(result["measurement"])

    def test_fact_router_holds_missing_abstained_and_nonpositive(self):
        for facts, reason in (
            ({}, "missing"),
            ({KEY: None}, "abstained"),
            ({KEY: replace(FACT, assertion="absent")}, "nonpositive_assertion"),
            ({KEY: replace(FACT, subject="other")}, "subject_unresolved"),
            ({KEY: replace(FACT, time="unknown")}, "time_unresolved"),
        ):
            with self.subTest(reason=reason):
                self.assertEqual(self.status(facts=facts), reason)
        self.assertEqual(self.status(replace(ROW, confirmed=False)), "event_unconfirmed")

    def test_measurement_and_unit_mapping_holds(self):
        self.assertEqual(self.status(relationships=LINKS[1:]), "measurement_unmapped")
        concepts = (SOURCE, replace(TARGET, domain_id="Condition"), MG, G, TYPE)
        self.assertEqual(self.status(concepts=concepts), "measurement_domain")
        self.assertEqual(self.status(replace(ROW, unit_ucum="MG/L")), "unit_source_missing")
        self.assertEqual(self.status(replace(ROW, unit_ucum=None)), "unit_missing")
        concepts = (SOURCE, TARGET, replace(MG, domain_id="Condition"), G, TYPE)
        self.assertEqual(self.status(concepts=concepts), "unit_domain")
        # A nonstandard unit mapped to a different unit literal is not assumed equivalent.
        concepts = (SOURCE, TARGET, replace(MG, standard_concept=None), G, TYPE)
        links = (LINKS[0], replace(LINKS[1], concept_id_2=104), LINKS[2])
        self.assertEqual(self.status(concepts=concepts, relationships=links), "unit_domain")

    def test_type_concept_must_be_valid_standard_type(self):
        for t in (
            None,
            replace(TYPE, domain_id="Condition"),
            replace(TYPE, standard_concept=None),
            replace(TYPE, invalid_reason="D"),
            replace(TYPE, valid_end_date=START),
            replace(TYPE, valid_start_date=END),
        ):
            concepts = CONCEPTS[:-1] + (() if t is None else (t,))
            self.assertEqual(self.status(concepts=concepts), "type_concept_unresolved")

    def test_numeric_value_and_unsupported_unit_conversion_hold(self):
        for literal in (
            None,
            "",
            "<1",
            "NaN",
            "Infinity",
            "1e500",
            "1e-500",
            "1e-999999999999999999999999999999",
            " 1",
            "0" * 51,
        ):
            with self.subTest(literal=literal):
                row = replace(ROW, value_literal=literal)
                self.assertEqual(self.status(row), "numeric_value_unresolved")
        units = {102: "mmol/L"}
        self.assertEqual(self.status(canonical_units=units), "unit_conversion_unsupported")
        row = replace(ROW, value_literal="5e-324")
        self.assertEqual(self.status(row), "unit_conversion_unsupported")
        for literal in ("0", "0e-99999999999999999999999999"):
            result = self.project((replace(ROW, value_literal=literal),))[0]
            self.assertEqual(result["analytic_value"], 0.0)

    def test_invalid_source_code_width_is_not_truncated(self):
        self.assertEqual(self.status(replace(ROW, source_code="a" * 51)), "source_code_unresolved")
        self.assertEqual(self.status(replace(ROW, source_code="")), "source_code_unresolved")

    def test_complete_denominator_retains_held_rows(self):
        key = ("synthetic-second", "measurement")
        other = replace(ROW, key=key, measurement_id=2, confirmed=False)
        result = self.project((ROW, other), facts={KEY: FACT, key: FACT})
        self.assertEqual([r["measurement_id"] for r in result], [1, 2])
        self.assertEqual([r["status"] for r in result], ["candidate", "event_unconfirmed"])
        self.assertIsNone(result[1]["measurement"])
