"""Exercise the public manifest boundary across all four qualification runners."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import qualification_manifest as common
import t01_t07_qualification_runner as intake
import t03_t04_qualification_runner as cross
import t05_v01_v02_qualification_runner as multimodal
import t06_pgx_qualification_runner as pgx

SENTINEL = "synthetic_private_marker_7821"
CHECKS = {
    "intake": intake.run_check_intake_manifest,
    "cross": cross.run_admitted_bundle_check,
    "sources": multimodal.run_check_manifest,
    "aggregate": pgx.run_admitted_aggregate_check,
}


PROFILES = {
    "intake": (intake, "T01-T07", "check-intake-manifest"),
    "cross": (cross, "T03-T04", "admitted-bundle-check"),
    "sources": (multimodal, "T05-V01-V02", "check-manifest"),
    "aggregate": (pgx, "T06-PGX", "admitted-aggregate-check"),
}


def fixture(profile):
    common_fields = {"schema_version": 1, "manifest_id": "fixture"}
    if profile == "aggregate":
        return dict(common_fields, record_level="aggregate", access_class="public")
    if profile == "sources":
        return dict(
            common_fields,
            tracks=["t05", "v01"],
            access_tier="public",
            public_only=True,
            contains_patient_level_records=False,
            contains_restricted_human_data=False,
            contains_private_clinical_narratives=False,
            license="CC0-1.0",
            provenance={"provider": "public test registry"},
            sources=[
                {
                    "source_id": key,
                    "license": "CC-BY-4.0",
                    "provenance": "public record",
                    "track": track,
                }
                for key, track in (("first", "t05"), ("second", "v01"))
            ],
        )
    doc = dict(
        common_fields,
        data_rights="public",
        cohorts=[
            dict(
                cohort_id=f"source_{n}",
                disease=f"disease_{n}",
                platform="test",
                tissue="test",
                control_sample_ids=[f"control_{n}"],
            )
            for n in range(2)
        ],
    )
    if profile == "intake":
        doc.update(protocol_sha256="b" * 64, license="CC0-1.0")
        for cohort in doc["cohorts"]:
            cohort["license"] = "CC0-1.0"
    else:
        doc["protocol_hash"] = "b" * 64
    return doc


class ManifestTests(unittest.TestCase):
    def check(self, profile, payload, valid=False, *, digest=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / (SENTINEL + ".json")
            raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            file.write_bytes(raw)
            expected = hashlib.sha256(raw).hexdigest()
            result = CHECKS[profile](file, expected if digest is None else digest, root / "report")
            if isinstance(result, tuple):
                code, report = result
                self.assertEqual(code, 0 if valid else 1)
            else:
                report = result
            (stored,) = (root / "report").glob("*.json")
            self.assertEqual(report, json.loads(stored.read_bytes()))
            self.assertNotIn(SENTINEL, stored.read_text())
            self.assertNotIn(directory, stored.read_text())
            self.assertNotIn("manifest_path", report)
            self.assertEqual(report["schema_version"], 2)
            _, package, mode = PROFILES[profile]
            self.assertEqual(report["work_package_id"], f"WP-{package}-HOSTED-QUAL-01")
            self.assertEqual(report["mode"], mode)
            self.assertIs(report["scientific_admission"], False)
            self.assertIs(report["promotes_scientific_milestone"], False)
            self.assertEqual(report["actual_sha256"], expected)
            flag = (
                "admitted_for_execution" if profile == "cross" else "admitted_for_hosted_execution"
            )
            self.assertIs(report[flag], valid, report["violations"])
            self.assertEqual(bool(report["violations"]), not valid)
            return report

    def test_decoder_limit_and_existing_output_have_bounded_diagnostics(self):
        with (
            patch.object(common.json, "loads", side_effect=RecursionError(SENTINEL)),
            self.assertRaisesRegex(ValueError, "nesting limit"),
        ):
            common.loads_strict_json("[]")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / SENTINEL
            path.write_text("occupied")
            with contextlib.redirect_stderr(io.StringIO()) as output:
                code = multimodal.main(
                    [
                        "check-manifest",
                        "--manifest",
                        str(path),
                        "--expected-sha256",
                        "f" * 64,
                        "--output-dir",
                        str(path),
                    ]
                )
            self.assertEqual(code, 1)
            self.assertNotIn(SENTINEL, output.getvalue())

    def test_diagnostics_and_read_failures_do_not_emit_inputs(self):
        for name, (module, _, mode) in PROFILES.items():
            for broken in (
                b'{"' + SENTINEL.encode() + b'":NaN}',
                b"\xff",
                b'{"' + SENTINEL.encode() + b'":0x1}',
                None,
            ):
                with (
                    self.subTest(profile=name, invalid=broken),
                    tempfile.TemporaryDirectory() as directory,
                ):
                    root = Path(directory)
                    file = root / SENTINEL
                    file.write_bytes(broken or b"{}")
                    stdout, stderr = io.StringIO(), io.StringIO()
                    ctx = (
                        patch.object(Path, "read_bytes", side_effect=PermissionError(SENTINEL))
                        if broken is None
                        else contextlib.nullcontext()
                    )
                    with (
                        ctx,
                        contextlib.redirect_stdout(stdout),
                        contextlib.redirect_stderr(stderr),
                    ):
                        code = module.main(
                            [
                                mode,
                                "--manifest",
                                str(file),
                                "--expected-sha256",
                                "b" * 64,
                                "--output-dir",
                                str(root / "output"),
                            ]
                        )
                    self.assertEqual(code, 1)
                    (stored,) = (root / "output").glob("*.json")
                    text = stdout.getvalue() + stderr.getvalue() + stored.read_text()
                    self.assertNotIn(SENTINEL, text)
                    self.assertNotIn(directory, text)
                    self.assertTrue(json.loads(stored.read_bytes())["violations"])

    def test_disease_identity_prefers_ids_and_normalizes_labels(self):
        for name in ("intake", "cross"):
            doc = fixture(name)
            a, b = doc["cohorts"]
            a.update(control_sample_ids=["c"], disease=" Test  case ")
            b.update(control_sample_ids=["c"], disease="test CASE")

            def same(profile=name, subject=doc):
                return self.check(profile, subject)["shared_control_pairs"][0]["same_disease"]

            self.assertIs(same(), True)
            a["disease_ontology_id"] = "TEST:1"
            b["disease_ontology_id"] = "TEST:2"
            self.assertIs(same(), False)
            b.update(disease_ontology_id="TEST:1", disease="another name")
            self.assertIs(same(), True)

    def test_malformed_reviews_cannot_override_any_license(self):
        decision = dict(
            status="admitted_public", redistributable=True, review_ref="fixture-approval"
        )
        for name, units in (("intake", "cohorts"), ("sources", "sources")):
            for nested in (False, True):
                for field, value in (
                    ("reviewer", {"contains_phi": True}),
                    ("reviewed_at", 5),
                    ("reviewer", " "),
                ):
                    doc = fixture(name)
                    obj = doc[units][0] if nested else doc
                    obj["source_rights_decision"] = None
                    self.check(name, doc)
                    obj.update(
                        license="Reviewed", source_rights_decision=dict(decision, **{field: value})
                    )
                    self.check(name, doc)
                    obj["source_rights_decision"] = decision
                    self.check(name, doc, True)

    def test_provenance_and_scoped_sources_cannot_contradict_manifest(self):
        for value in (True, None, 1, "true", 0):
            self.check("sources", dict(fixture("sources"), promotes_v02_results=value))
        self.check("sources", dict(fixture("sources"), promotes_t05_results=False), True)
        doc = fixture("sources")
        doc["sources"][1]["track"] = "t05"
        self.check("sources", doc)
        del doc["sources"][1]["track"]
        self.check("sources", doc)
        del doc["sources"][0]["track"]
        self.check("sources", doc, True)
        for nested in (True, False):
            doc = fixture("sources")
            obj = doc["sources"][0] if nested else doc
            obj["provenance"] = {"source": "registry", "access_tier": "restricted"}
            self.check("sources", doc)
            obj["provenance"] = {
                "source": "registry",
                "curated_by": "test",
                "record_class": "reviewed",
            }
            self.check("sources", doc, True)

    def test_each_profile_rejects_duplicate_keys_overflow_and_unbound_inputs(self):
        for name in CHECKS:
            with self.subTest(name=name):
                payload = fixture(name)
                self.check(name, payload, True)
                self.check(name, dict(payload, schema_version=True))
                self.check(name, payload, digest=SENTINEL)
                self.check(name, dict(payload, **{SENTINEL: True}))
                encoded = json.dumps(payload).encode()
                self.check(name, b'{"schema_version": 999,' + encoded[1:])
                self.check(name, b'{"metadata":{"flag":true,"flag":false},' + encoded[1:])
                self.check(name, b'{"invalid":1e400,' + encoded[1:])
        self.assertEqual(common.loads_strict_json('{"rate":0.25}'), {"rate": 0.25})
        for depth in (132, 4000):
            with self.assertRaisesRegex(ValueError, "nesting"):
                common.loads_strict_json("[" * depth + "]" * depth)

    def test_both_cohort_receivers_preserve_counts_and_do_not_echo_inputs(self):
        for name in ("intake", "cross"):
            with self.subTest(name=name):
                doc = fixture(name)
                doc["cohorts"][0].update(
                    cohort_id=SENTINEL, disease=SENTINEL, control_sample_ids=[SENTINEL]
                )
                doc["cohorts"][1]["control_sample_ids"] = [SENTINEL]
                report = self.check(name, doc)
                self.assertEqual(
                    report["shared_control_pairs"],
                    [
                        dict(
                            cohort_a=0,
                            cohort_b=1,
                            same_disease=False,
                            overlap_count=1,
                            guarded=False,
                        )
                    ],
                )
                doc.update(shared_control_guard=True, shared_control_guard_method=SENTINEL)
                self.assertIn("invalid_shared_control_guard", self.check(name, doc)["violations"])
                doc["shared_control_guard_method"] = "t03_shared_control_contrasts"
                self.check(name, doc, True)
                doc["cohorts"][0]["control_sample_ids"].append(" " + SENTINEL)
                denied = self.check(name, doc)
                self.assertIn("duplicate_control_sample_id:cohorts[0][1]", denied["violations"])
                self.assertEqual(denied["shared_control_pairs"][0]["overlap_count"], 1)
                del doc["cohorts"][0]["disease"]
                self.assertIsNone(self.check(name, doc)["shared_control_pairs"][0]["same_disease"])
                for changes in (
                    {"contains_phi": 0},
                    {"public_only": None},
                    {"shared_control_guard": 1},
                    {"data_rights": SENTINEL},
                    {"manifest_id": []},
                    {"promotes_scientific_milestone": SENTINEL},
                ):
                    self.check(name, dict(fixture(name), **changes))
                for changes in (
                    {"control_sample_ids": []},
                    {"disease": None},
                    {"contains_pii": 1},
                    {"study_accession": None},
                    {SENTINEL: "unknown"},
                ):
                    changed = fixture(name)
                    changed["cohorts"][0].update(changes)
                    self.check(name, changed)
                absent = fixture(name)
                del absent["cohorts"][0]["control_sample_ids"]
                self.check(name, absent)
        self.check("intake", dict(fixture("intake"), license=SENTINEL))

    def test_bad_source_and_track_bindings(self):
        decision = {"status": "admitted_public", "redistributable": False, "review_ref": SENTINEL}
        for fields in (
            {"track": "t05"},
            {"tracks": [SENTINEL]},
            {"manifest_id": ""},
            {"notes": {}},
            {"license": SENTINEL},
            {"provenance": {"note": "irrelevant"}},
            {"source_rights_decision": decision},
            {"access_tier": SENTINEL},
        ):
            with self.subTest(fields=fields):
                self.check("sources", dict(fixture("sources"), **fields))
        for fields in (
            {"source_id": " first "},
            {"access_tier": None},
            {"track": "v02"},
            {"track": None},
            {"provenance": {"portal": "test", "flag": False}},
            {"contains_phi": "false"},
            {"notes": []},
            {"source_rights_decision": decision},
            {SENTINEL: True},
        ):
            with self.subTest(fields=fields):
                doc = fixture("sources")
                doc["sources"][1].update(fields)
                self.check("sources", doc)

    def test_aggregate_types_and_incomplete_prohibitions(self):
        doc = fixture("aggregate")
        self.check(
            "aggregate",
            dict(
                doc,
                source_sha256="1" * 64,
                cohort_count=1,
                safety_prohibitions=pgx.ISSUE_117_SAFETY_PROHIBITIONS,
            ),
            True,
        )
        for fields in (
            {"safety_prohibitions": {}},
            {"scope": {}},
            {"source_sha256": SENTINEL},
            {"cohort_count": True},
            {"cohort_count": -1},
            {"manifest_id": ""},
        ):
            with self.subTest(fields=fields):
                self.check("aggregate", dict(doc, **fields))
