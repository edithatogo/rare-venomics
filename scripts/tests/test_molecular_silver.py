"""Invented subject, evidence and specimen declarations only."""

import hashlib
import json
import sys
import unittest
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from molecular_silver import Phenotype, Specimen, project_phenopacket

SUBJECT = "synthetic-subject-1"
CREATED = datetime(2026, 12, 7, tzinfo=UTC)
TERMS = {"HP:0001250": "Seizure", "HP:0001263": "Global developmental delay"}
PIN = hashlib.sha256(
    json.dumps(TERMS, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
).hexdigest()
PRESENT = Phenotype(
    "synthetic-observation-1",
    SUBJECT,
    "HP:0001250",
    "present",
    "individual",
    True,
)
ABSENT = Phenotype(
    "synthetic-observation-2",
    SUBJECT,
    "HP:0001263",
    "excluded",
    "individual",
    True,
)
SPECIMEN = Specimen("synthetic-specimen-source-1", "synthetic-specimen-1", SUBJECT, True)


class MolecularSilver(unittest.TestCase):
    def project(self, phenotypes=(PRESENT, ABSENT), specimens=(SPECIMEN,), **overrides):
        context = {
            "subject_id": SUBJECT,
            "created": CREATED,
            "active_hpo_terms": TERMS,
            "terms_sha256": PIN,
            "hpo_release": "synthetic-reference-fixture-v1",
        }
        context.update(overrides)
        return project_phenopacket(phenotypes, specimens, **context)

    def test_explicit_positive_negative_and_biosample(self):
        result = self.project()
        packet = result["phenopacket"]
        self.assertEqual(packet["subject"], {"id": SUBJECT})
        self.assertEqual(
            packet["phenotypicFeatures"],
            [
                {"type": {"id": "HP:0001250", "label": "Seizure"}, "excluded": False},
                {
                    "type": {"id": "HP:0001263", "label": "Global developmental delay"},
                    "excluded": True,
                },
            ],
        )
        expected_biosample = {"id": SPECIMEN.specimen_id, "individualId": SUBJECT}
        self.assertEqual(packet["biosamples"], [expected_biosample])
        self.assertEqual(packet["metaData"]["phenopacketSchemaVersion"], "2.0")
        resource = packet["metaData"]["resources"][0]
        self.assertEqual(resource["version"], "synthetic-reference-fixture-v1")
        self.assertEqual(result["terms_sha256"], PIN)
        self.assertFalse(result["analysis_admitted"])
        self.assertNotIn("diseases", packet)
        self.assertNotIn("interpretations", packet)

    def test_reference_annotation_unknown_and_inexact_not_patient_findings(self):
        for phenotype, reason in (
            (replace(PRESENT, origin="disease_reference"), "not_individual_evidence"),
            (replace(PRESENT, assertion="uncertain"), "assertion_unresolved"),
            (replace(PRESENT, exact_mapping=False), "mapping_unresolved"),
            (replace(PRESENT, hpo_id="HP:9999999"), "mapping_unresolved"),
            (replace(PRESENT, hpo_id=None), "mapping_unresolved"),
            (replace(PRESENT, subject_id=None), "subject_unresolved"),
            (replace(PRESENT, subject_id="synthetic-other"), "subject_unresolved"),
        ):
            with self.subTest(reason=reason):
                result = self.project((phenotype,), ())
                self.assertEqual(result["phenopacket"]["phenotypicFeatures"], [])
                self.assertEqual(result["phenotype_audit"][0]["status"], reason)

    def test_duplicate_evidence_rejected_and_conflicts_held(self):
        with self.assertRaises(ValueError):
            self.project((PRESENT, PRESENT))
        second = replace(PRESENT, source_key=ABSENT.source_key)
        result = self.project((PRESENT, second), ())
        self.assertEqual(len(result["phenopacket"]["phenotypicFeatures"]), 1)
        statuses = [x["status"] for x in result["phenotype_audit"]]
        self.assertEqual(statuses, ["candidate", "candidate"])
        result = self.project((PRESENT, replace(second, assertion="excluded")), ())
        self.assertEqual(result["phenopacket"]["phenotypicFeatures"], [])
        statuses = {x["status"] for x in result["phenotype_audit"]}
        self.assertEqual(statuses, {"conflicting_assertions"})

    def test_specimens_need_link_and_distinct_physical_identity(self):
        for specimen in (
            replace(SPECIMEN, linked=False),
            replace(SPECIMEN, subject_id=None),
            replace(SPECIMEN, subject_id="synthetic-other"),
            replace(SPECIMEN, specimen_id=None),
        ):
            with self.subTest(specimen=specimen):
                result = self.project((), (specimen,))
                self.assertEqual(result["phenopacket"]["biosamples"], [])
                self.assertEqual(result["specimen_audit"][0]["status"], "specimen_link_unresolved")
        with self.assertRaises(ValueError):
            self.project((), (SPECIMEN, SPECIMEN))
        with self.assertRaises(ValueError):
            self.project((), (SPECIMEN, replace(SPECIMEN, source_key="synthetic-source-2")))
        result = self.project((), (SPECIMEN,))
        self.assertEqual(len(result["phenopacket"]["biosamples"]), 1)

    def test_pinned_resource_and_scope(self):
        for overrides in (
            {"terms_sha256": "0" * 64},
            {"hpo_release": ""},
            {"subject_id": "not-synthetic"},
            {"created": CREATED.replace(tzinfo=None)},
            {"active_hpo_terms": {}},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.project(**overrides)
        for terms in ({"bad-id": "bad"}, {"HP:0001250": ""}):
            pin = hashlib.sha256(
                json.dumps(terms, sort_keys=True, separators=(",", ":")).encode("ascii")
            ).hexdigest()
            with self.assertRaises(ValueError):
                self.project(active_hpo_terms=terms, terms_sha256=pin)
        with self.assertRaises(ValueError):
            self.project((replace(PRESENT, source_key="real-id"),))
        with self.assertRaises(ValueError):
            self.project((replace(PRESENT, subject_id="non-synthetic"),))
        with self.assertRaises(ValueError):
            self.project((), (replace(SPECIMEN, specimen_id="GSM1234"),))

    def test_empty_features_are_not_negative_assertions(self):
        packet = self.project((), ())["phenopacket"]
        self.assertEqual(packet["phenotypicFeatures"], [])
        self.assertEqual(packet["biosamples"], [])
