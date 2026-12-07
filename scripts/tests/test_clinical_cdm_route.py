"""Invented facts only; candidate routing is not an OMOP ETL."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_cdm_route import route_fact
from clinical_extraction_eval import Evidence

KEY = ("synthetic-document", "finding")
POSITIVE = Evidence(0, 7, "example", "present", "current", "patient")


class ClinicalCdmRoute(unittest.TestCase):
    def route(self, facts=None, domain="Condition", **overrides):
        context = {"person_linked": True, "event_date_known": True, "event_confirmed": True}
        context.update(overrides)
        return route_fact({KEY: POSITIVE} if facts is None else facts, KEY, domain, **context)

    def test_routes_by_standard_concept_domain(self):
        for domain, table in (
            ("Condition", "condition_occurrence"),
            ("Measurement", "measurement"),
            ("Observation", "observation"),
            ("Drug", "drug_exposure"),
            ("Procedure", "procedure_occurrence"),
            ("Device", "device_exposure"),
        ):
            with self.subTest(domain=domain):
                self.assertEqual(self.route(domain=domain), ("candidate", table))

    def test_missing_and_abstention_differ(self):
        self.assertEqual(self.route({}), ("missing", None))
        self.assertEqual(self.route({KEY: None}), ("abstained", None))

    def test_assertion_subject_and_temporality(self):
        for assertion, time, subject, expected in (
            ("absent", "current", "patient", "nonpositive_assertion"),
            ("uncertain", "current", "patient", "nonpositive_assertion"),
            ("present", "current", "other", "subject_unresolved"),
            ("present", "current", "unknown", "subject_unresolved"),
            ("present", "unknown", "patient", "time_unresolved"),
            ("present", "historical", "patient", "candidate"),
        ):
            with self.subTest(assertion=assertion, time=time, subject=subject):
                evidence = Evidence(0, 7, "example", assertion, time, subject)
                self.assertEqual(self.route({KEY: evidence})[0], expected)

    def test_unresolved_person_date_or_event_holds(self):
        for key, expected in (
            ("person_linked", "subject_unresolved"),
            ("event_date_known", "time_unresolved"),
            ("event_confirmed", "event_unconfirmed"),
        ):
            with self.subTest(key=key):
                self.assertEqual(self.route(**{key: False}), (expected, None))

    def test_unmapped_or_outside_scope_is_not_observation(self):
        for domain in (None, "", "Visit", "Specimen", "unknown"):
            with self.subTest(domain=domain):
                self.assertEqual(self.route(domain=domain), ("domain_unresolved", None))


if __name__ == "__main__":
    unittest.main()
