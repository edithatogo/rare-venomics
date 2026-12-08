"""Invented source records; no real cohort or covariate rows are committed."""

import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_source_manifest as cohort


def source(assay, label, key, *, discovery=False, age="8"):
    chip, position = key.split("_")
    result = f"^SAMPLE = {assay}\n!Sample_{'description' if discovery else 'title'} = {label}\n"
    for field, value in (
        ("gender" if discovery else "sex", "female"),
        ("age (years)", age),
        ("slide id", chip),
        ("array position", position),
    ):
        result += f"!Sample_characteristics_ch1 = {field}: {value}\n"
    for channel in ("Red", "Grn"):
        result += f"!Sample_supplementary_file = https://example.invalid/{key}_{channel}.idat.gz\n"
    return result


SOURCES = {
    "GSE97362": (
        source("GSM1", "case", "100_R01C01", discovery=True)
        + source("GSM2", "control", "100_R01C02", discovery=True)
        + "^SAMPLE = GSM9\n"
    ).encode(),
    "GSE116300": (
        source("GSM3", "replication", "200_R01C01") + source("GSM4", "native-control", "200_R01C02")
    ).encode(),
}
DECLARATIONS = [
    {
        "dataset_accession": series,
        "assay_accession": assay,
        "role": role,
        "partition": partition,
        "molecular_eligibility": "eligible" if role == "case" else "not_applicable",
    }
    for series, assay, role, partition in (
        ("GSE97362", "GSM1", "case", "discovery"),
        ("GSE97362", "GSM2", "control", "discovery"),
        ("GSE116300", "GSM3", "case", "replication"),
        ("GSE116300", "GSM4", "control", "replication"),
    )
]


def call(sources=None, declarations=None, diagnoses=None, ages=None):
    return cohort.project(
        sources or SOURCES,
        declarations if declarations is not None else DECLARATIONS,
        diagnoses if diagnoses is not None else {"GSM3": 2.0},
        ages if ages is not None else {"case": 7.0},
    )


def workbook(header="Age at Blood Collection", duplicate=False, invalid=False):
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    rows = f'<row r="4"><c r="C4" t="inlineStr"><is><t>{header}</t></is></c></row>'
    for index in range(5, 16):
        label = "duplicate" if duplicate else f"case{index}"
        age = "NaN" if invalid else str(index)
        rows += f'<row r="{index}"><c r="A{index}" t="inlineStr"><is><t>{label}</t></is></c><c r="C{index}"><v>{age}</v></c></row>'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as book:
        book.writestr(
            "xl/workbook.xml",
            f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="TS4.KMT2Dphenotype" sheetId="1" r:id="r1"/></sheets></workbook>',
        )
        book.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        )
        book.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{ns}"><sheetData>{rows}</sheetData></worksheet>',
        )
    return out.getvalue()


class CohortSources(unittest.TestCase):
    def test_covariates_retain_source_semantics_and_every_disposition(self):
        manifest, receipt = call()
        rows = {row["assay_accession"]: row for row in manifest["samples"]}
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows["GSM9"]["status"], "not_selected_for_this_comparison")
        self.assertEqual(rows["GSM1"]["published_collection_age_years"], 7)
        self.assertEqual(
            rows["GSM1"]["published_collection_age_unit_basis"],
            "years_inferred_from_study_context_not_explicit_workbook_unit",
        )
        self.assertEqual(rows["GSM1"]["source_age_years"], 8)
        self.assertEqual(rows["GSM3"]["diagnosis_age_years"], 2)
        self.assertIsNone(rows["GSM3"]["published_collection_age_years"])
        for key in ("GSM1", "GSM2", "GSM3", "GSM4"):
            self.assertIsNone(rows[key]["participant_id"])
            self.assertIsNone(rows[key]["specimen_id"])
            self.assertIsNone(rows[key]["primary_age_years"])
            self.assertEqual(rows[key]["primary_covariates"], ["sex", "chip"])
            self.assertEqual(rows[key]["status"], "held_candidate")
            self.assertFalse(rows[key]["analysis_admitted"])
        self.assertEqual(receipt["held_candidates"], 4)
        assessment = receipt["source_recruitment_assessment"]
        self.assertEqual(
            assessment["status"], "source_reported_distinct_recruitment_no_known_overlap"
        )
        self.assertEqual(assessment["genetic_relatedness"], "unknown")
        self.assertFalse(assessment["person_level_overlap_directly_verified"])
        self.assertNotIn("biological_identity_review", rows["GSM1"]["holds"])
        self.assertIn("raw_assay_duplicate_review", rows["GSM1"]["holds"])
        self.assertEqual(receipt["published_case_collection_age_disagreements_with_geo"], 1)
        self.assertNotIn("GSM1", json.dumps(receipt))
        self.assertFalse(receipt["outcome_data_used"])

    def test_duplicate_or_incomplete_identity_joins_fail(self):
        for declarations in (
            DECLARATIONS + DECLARATIONS[:1],
            DECLARATIONS + [{**DECLARATIONS[0], "assay_accession": "GSM99"}],
        ):
            with self.subTest(declarations=declarations), self.assertRaises(ValueError):
                call(declarations=declarations)
        changed = copy.deepcopy(DECLARATIONS)
        changed[0]["dataset_accession"] = "GSE116300"
        with self.assertRaisesRegex(ValueError, "series differs"):
            call(declarations=changed)
        for replacement in (
            SOURCES["GSE97362"] + b"^SAMPLE = GSM1\n",
            SOURCES["GSE97362"].replace(b"GSM9", b"BAD"),
        ):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, "assay"):
                call(sources={**SOURCES, "GSE97362": replacement})
        with self.assertRaisesRegex(ValueError, "multiple source"):
            call(sources={**SOURCES, "GSE97362": SOURCES["GSE97362"] + b"^SAMPLE = GSM3\n"})
        with self.assertRaisesRegex(ValueError, "source label"):
            call(
                sources={
                    **SOURCES,
                    "GSE97362": SOURCES["GSE97362"].replace(
                        b"description = control", b"description = case"
                    ),
                }
            )

    def test_age_semantics_and_exact_membership_fail_closed(self):
        for diagnoses, ages in (
            ({}, {"case": 7.0}),
            ({"GSM3": 2, "GSM2": 8}, {"case": 7}),
            ({"GSM3": 2}, {}),
            ({"GSM3": 2}, {"case": 7, "other": 8}),
        ):
            with self.subTest(diagnoses=diagnoses, ages=ages), self.assertRaises(ValueError):
                call(diagnoses=diagnoses, ages=ages)
        for age in ("NaN", "-1", "unknown"):
            with self.subTest(age=age), self.assertRaises(ValueError):
                cohort.number(age)
        for cell in (None, ("text", "8", ((), "A1")), ("boolean", "1", None), ("n", None, None)):
            with self.subTest(cell=cell), self.assertRaises(ValueError):
                cohort.literal(cell)
        raw = workbook()
        with self.assertRaisesRegex(ValueError, "identity"):
            cohort.collection_ages(raw)
        for raw, error in (
            (workbook(), None),
            (workbook("Age at diagnosis"), "semantics"),
            (workbook(duplicate=True), "ambiguous"),
            (workbook(invalid=True), "source age"),
        ):
            with patch.object(cohort, "WORKBOOK_SHA256", hashlib.sha256(raw).hexdigest()):
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        cohort.collection_ages(raw)
                else:
                    self.assertEqual(len(cohort.collection_ages(raw)), 11)

    def test_ambiguous_fields_and_inconsistent_raw_pairs_fail(self):
        original = SOURCES["GSE116300"]
        changes = (
            original.replace(
                b"!Sample_title = replication",
                b"!Sample_title = replication\n!Sample_title = duplicate",
            ),
            original.replace(b"200_R01C01_Red.idat.gz", b"200_R01C02_Red.idat.gz"),
            original.replace(b"200_R01C01_Grn.idat.gz", b"200_R01C01_Red.idat.gz"),
            original.replace(b"200_R01C01_Grn.idat.gz", b"matrix.csv"),
            original.replace(b"slide id: 200", b"slide id: 999"),
            original.replace(b"200_R01C02", b"200_R01C01"),
        )
        for raw in changes:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                call(sources={**SOURCES, "GSE116300": raw})

    def test_cli_outputs_are_private_aggregate_stdout_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts").mkdir()
            for name in (
                "cohort_source_manifest.py",
                "molecular_replay.py",
                "replication_source_replay.py",
                "lysosomal_workbook_design.py",
                "lysosomal_workbook_structure.py",
            ):
                (root / "scripts" / name).write_text("invented test implementation\n")
            paths = {
                "discovery-geo": SOURCES["GSE97362"],
                "replication-geo": SOURCES["GSE116300"],
                "discovery-supplement": b"fixture",
                "discovery-workbook": b"fixture",
                "replication-curated": b"fixture",
            }
            args = []
            for name, value in paths.items():
                path = root / name
                path.write_bytes(value)
                args += ["--" + name, str(path)]
            out = root / "data" / "silver" / "receipt"

            def discovery(arguments):
                path = Path(arguments[-1])
                path.mkdir()
                (path / "declared-samples.json").write_text(
                    json.dumps({"samples": DECLARATIONS[:2]})
                )
                # A source edit after intake cannot change projection or its hash.
                (root / "replication-geo").write_bytes(b"changed after snapshot")

            with patch.object(cohort, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "private output"):
                    cohort.main(args + ["--out", str(root / "unsafe")])
                with (
                    patch.object(cohort.molecular_replay, "main", side_effect=discovery),
                    patch.object(
                        cohort.replication_source_replay,
                        "review",
                        return_value=(
                            {},
                            {"samples": DECLARATIONS[2:]},
                            [{"assay_accession": "GSM3", "curated_diagnosis_age_years": 2.0}],
                        ),
                    ),
                    patch.object(cohort, "collection_ages", return_value={"case": 7.0}),
                    redirect_stdout(io.StringIO()) as stdout,
                ):
                    cohort.main(args + ["--out", str(out)])
                    (root / "replication-geo").write_bytes(SOURCES["GSE116300"])
                    with self.assertRaises(FileExistsError):
                        cohort.main(args + ["--out", str(out)])
                receipt = json.loads(stdout.getvalue())
                self.assertEqual(
                    receipt["source_sha256"]["replication_geo"],
                    hashlib.sha256(SOURCES["GSE116300"]).hexdigest(),
                )
                self.assertNotIn("GSM1", stdout.getvalue())
                for name in ("candidate-cohort.local.json", "selected-declarations.local.json"):
                    self.assertEqual((out / name).stat().st_mode & 0o777, 0o600)
                    self.assertEqual(
                        receipt[name + "_sha256"],
                        hashlib.sha256((out / name).read_bytes()).hexdigest(),
                    )


if __name__ == "__main__":
    unittest.main()
