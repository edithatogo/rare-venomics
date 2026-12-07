"""Invented vocabulary rows only; no Athena data or clinical records."""

import sys
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from omop_vocabulary import Concept, Relationship, resolve_mapping

START = date(2020, 1, 1)
END = date(2099, 12, 31)
RELEASE = date(2026, 12, 7)
SOURCE = Concept(101, "invented-source", "A.1", "Condition", None, START, END, None)
TARGET = Concept(102, "invented-target", "B", "Measurement", "S", START, END, None)
VALUE = Concept(103, "invented-target", "C", "Meas Value", "S", START, END, None)
MAP = Relationship(101, 102, "Maps to", START, END, None)


class OmopVocabulary(unittest.TestCase):
    def resolve(self, concepts=(SOURCE, TARGET, VALUE), links=(MAP,), **kwargs):
        query = {"vocabulary_id": SOURCE.vocabulary_id, "concept_code": SOURCE.concept_code}
        query.update(kwargs)
        return resolve_mapping(concepts, links, release_date=RELEASE, **query)

    def test_exact_mapping_uses_target_domain(self):
        result = self.resolve()
        self.assertEqual(result.status, "candidate")
        self.assertEqual(result.source_id, 101)
        self.assertEqual(result.target_ids, (102,))
        self.assertEqual(result.target_domain, "Measurement")
        self.assertEqual(result.value_ids, ())

    def test_no_implicit_code_cleanup_or_cross_vocabulary_match(self):
        for key, value in (
            ("concept_code", "A1"),
            ("concept_code", "a.1"),
            ("vocabulary_id", "invented-other"),
        ):
            with self.subTest(key=key, value=value):
                self.assertEqual(self.resolve(**{key: value}).status, "source_missing")
        with self.assertRaises(ValueError):
            self.resolve(concept_code="")
        with self.assertRaises(ValueError):
            self.resolve(vocabulary_id="")

    def test_ambiguous_or_inactive_source_is_held(self):
        duplicate_code = replace(SOURCE, concept_id=104)
        self.assertEqual(self.resolve((SOURCE, duplicate_code, TARGET)).status, "source_ambiguous")
        for source in (
            replace(SOURCE, invalid_reason="D"),
            replace(SOURCE, valid_end_date=START),
            replace(SOURCE, valid_start_date=END),
        ):
            with self.subTest(source=source):
                self.assertEqual(self.resolve((source, TARGET)).status, "source_inactive")
        for flag in ("C", "unknown"):
            self.assertEqual(
                self.resolve((replace(SOURCE, standard_concept=flag), TARGET)).status,
                "source_unsupported",
            )

    def test_expired_invalid_reverse_and_unrelated_edges_not_used(self):
        for link in (
            replace(MAP, invalid_reason="U"),
            replace(MAP, valid_end_date=START),
            replace(MAP, valid_start_date=END),
            replace(MAP, relationship_id="Mapped from"),
            replace(MAP, concept_id_1=103),
        ):
            with self.subTest(link=link):
                self.assertEqual(self.resolve(links=(link,)).status, "unmapped")
        self.assertEqual(self.resolve(links=()).status, "unmapped")

    def test_one_to_many_and_value_mappings_remain_explicit(self):
        result = self.resolve(links=(MAP, replace(MAP, concept_id_2=103)))
        self.assertEqual((result.status, result.target_ids), ("multiple_targets", (102, 103)))
        self.assertIsNone(result.target_domain)
        value = replace(MAP, concept_id_2=103, relationship_id="Maps to value")
        result = self.resolve(links=(value, MAP))
        self.assertEqual(
            (result.status, result.target_ids, result.value_ids),
            ("composite_mapping", (102,), (103,)),
        )
        self.assertEqual(self.resolve(links=(MAP, MAP)).status, "duplicate_mapping")

    def test_missing_nonstandard_inactive_and_unidentified_target_held(self):
        self.assertEqual(self.resolve((SOURCE,)).status, "target_unresolved")
        for target in (
            replace(TARGET, standard_concept=None),
            replace(TARGET, invalid_reason="U"),
            replace(TARGET, valid_end_date=START),
            replace(TARGET, domain_id=""),
        ):
            with self.subTest(target=target):
                self.assertEqual(self.resolve((SOURCE, target)).status, "target_unresolved")

    def test_standard_requires_explicit_self_map(self):
        standard = replace(SOURCE, standard_concept="S")
        self.assertEqual(self.resolve((standard, TARGET)).status, "standard_conflict")
        self.assertEqual(self.resolve((standard, TARGET), links=()).status, "unmapped")
        result = self.resolve((standard, TARGET), links=(replace(MAP, concept_id_2=101),))
        self.assertEqual(
            (result.status, result.target_ids, result.target_domain),
            ("candidate", (101,), "Condition"),
        )

    def test_malformed_concept_identity_rejected(self):
        for concepts in (
            (SOURCE, SOURCE, TARGET),
            (replace(SOURCE, concept_id=0), TARGET),
            (replace(SOURCE, concept_id=True), TARGET),
        ):
            with self.assertRaises(ValueError):
                self.resolve(concepts)

    def test_malformed_relationship_identity_rejected(self):
        for link in (
            replace(MAP, concept_id_1=False),
            replace(MAP, concept_id_2=True),
            replace(MAP, concept_id_2=0),
        ):
            with self.subTest(link=link), self.assertRaises(ValueError):
                self.resolve(links=(link,))


if __name__ == "__main__":
    unittest.main()
