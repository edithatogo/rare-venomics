"""Unit tests for offline MLCommons Croissant 1.0 + BioCroissant validator."""

from __future__ import annotations

import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import a08_biocroissant_validator as validator

REPO_ROOT = Path(__file__).resolve().parents[2]


def _codes(report: validator.ValidationReport) -> set[str]:
    return {item.code for item in report.findings}


class HelperUnitTests(unittest.TestCase):
    def test_hashing_and_ref_helpers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.bin"
            sample.write_bytes(b"biocroissant-test-bytes")
            self.assertEqual(
                validator.sha256_file(sample),
                validator.sha256_bytes(b"biocroissant-test-bytes"),
            )
        self.assertEqual(validator._extract_ref_id(" id-1 "), "id-1")
        self.assertEqual(validator._extract_ref_id({"@id": " id-2 "}), "id-2")
        self.assertIsNone(validator._extract_ref_id({"@id": "   "}))
        self.assertIsNone(validator._extract_ref_id(123))

    def test_content_size_and_rights_helpers(self) -> None:
        self.assertEqual(validator._parse_positive_content_size(42), 42)
        self.assertEqual(validator._parse_positive_content_size("1024"), 1024)
        self.assertEqual(validator._parse_positive_content_size("2048 B"), 2048)
        self.assertEqual(validator._parse_positive_content_size("512 bytes"), 512)
        for bad in (0, -5, True, False, 1.5, "0", "-10", "abc", None):
            self.assertIsNone(validator._parse_positive_content_size(bad))

        self.assertTrue(validator._is_code_only_license("Apache-2.0"))
        self.assertFalse(
            validator._is_code_only_license(
                "https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/abc/LICENSES.md"
            )
        )
        self.assertTrue(validator._has_conflated_rights("Apache-2.0"))
        self.assertTrue(validator._has_conflated_rights("Same as code license"))
        self.assertFalse(
            validator._has_conflated_rights(
                "source-specific; Apache-2.0 code license does not grant dataset redistribution"
            )
        )
        self.assertFalse(validator._has_conflated_rights("separate from Apache-2.0 code"))
        self.assertTrue(
            validator._has_conflated_rights(
                "distinct from Apache-2.0; unrestricted redistribution granted"
            )
        )


class CroissantAndBioCroissantValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture: dict[str, Any] = validator.build_synthetic_biocroissant_fixture()

    def test_valid_synthetic_fixture_and_top_level_biocroissant_layout(self) -> None:
        report = validator.validate_croissant_document(self.fixture)
        self.assertTrue(report.valid, report.to_dict())
        self.assertEqual(report.distribution_count, 3)
        self.assertEqual(report.recordset_count, 1)
        self.assertEqual(report.field_count, 2)
        self.assertFalse(report.admits_real_cohorts)
        self.assertFalse(report.promotes_a08)

        # Also validate top-level BioCroissant fields (without nested bioCroissant wrapper)
        top_level = copy.deepcopy(self.fixture)
        bio_fields = top_level.pop("bioCroissant")
        top_level.update(bio_fields)
        top_level["@context"]["dataType"] = "cr:dataType"
        top_level["conformsTo"] = ["http://mlcommons.org/croissant/1.0", "https://example.org/ext"]
        top_level["recordSet"][0]["field"][0]["dataType"] = ["sc:Text"]
        del top_level["recordSet"][0]["field"][0]["source"]["extract"]
        top_report = validator.validate_croissant_document(top_level)
        self.assertTrue(top_report.valid, top_report.to_dict())

    def test_invalid_root_and_header_faults(self) -> None:
        root_report = validator.validate_croissant_document(["not", "an", "object"])
        self.assertFalse(root_report.valid)
        self.assertIn("invalid_root_document", _codes(root_report))

        doc = copy.deepcopy(self.fixture)
        doc["@type"] = "sc:Thing"
        doc["@context"] = "not-a-dict"
        doc["conformsTo"] = 123
        del doc["name"]
        del doc["description"]
        doc["license"] = "https://www.apache.org/licenses/LICENSE-2.0"
        del doc["version"]
        report = validator.validate_croissant_document(doc)
        codes = _codes(report)
        self.assertIn("invalid_dataset_type", codes)
        self.assertIn("missing_required_key", codes)
        self.assertIn("invalid_conforms_to", codes)
        self.assertIn("conflated_redistribution_rights", codes)

        bad_ctx = copy.deepcopy(self.fixture)
        bad_ctx["@context"]["cr"] = "https://wrong.example/"
        bad_ctx["@context"]["dataType"] = {"@id": "wrong"}
        bad_ctx["conformsTo"] = ["https://example.org/other"]
        ctx_report = validator.validate_croissant_document(bad_ctx)
        self.assertIn("invalid_context_term", _codes(ctx_report))
        self.assertIn("invalid_conforms_to", _codes(ctx_report))

    def test_distribution_faults(self) -> None:
        non_list = copy.deepcopy(self.fixture)
        non_list["distribution"] = "bad"
        self.assertIn(
            "invalid_distribution", _codes(validator.validate_croissant_document(non_list))
        )

        mutated = copy.deepcopy(self.fixture)
        mutated["distribution"] = [
            "not-a-dict",
            {"@type": "cr:Unknown", "@id": "u1", "name": "u1"},
            {
                "@type": "cr:FileObject",
                "@id": "",
                "name": "",
                "encodingFormat": "not a mime",
                "sha256": "deadbeef",
                "contentSize": -1,
                "containedIn": 123,
            },
            {
                "@type": "cr:FileObject",
                "@id": "dup-id",
                "name": "file1",
                "encodingFormat": "application/json",
                "sha256": "a" * 64,
                "contentSize": 10,
                "containedIn": {"@id": "dup-id"},
            },
            {
                "@type": "cr:FileObject",
                "@id": "dup-id",
                "name": "file2",
                "encodingFormat": "application/json",
                "sha256": "b" * 64,
                "contentSize": 10,
            },
            {
                "@type": "cr:FileSet",
                "@id": "fs-bad",
                "name": "fs",
                "encodingFormat": "application/json",
                "includes": "",
                "sha256": "bad-sha",
                "contentSize": 0,
            },
            {
                "@type": "cr:FileSet",
                "@id": "fs-missing-ref",
                "name": "fs2",
                "encodingFormat": "application/json",
                "includes": "*.json",
                "containedIn": {"@id": "missing-container"},
                "sha256": "c" * 64,
                "contentSize": 64,
            },
        ]
        codes = _codes(validator.validate_croissant_document(mutated))
        self.assertTrue(
            {
                "invalid_distribution_entry",
                "invalid_distribution_type",
                "missing_required_key",
                "duplicate_distribution_id",
                "invalid_encoding_format",
                "invalid_sha256",
                "invalid_content_size",
                "broken_distribution_ref",
            }
            <= codes
        )

    def test_recordset_field_source_reference_and_inline_data_faults(self) -> None:
        empty_rs = copy.deepcopy(self.fixture)
        empty_rs["recordSet"] = []
        self.assertIn(
            "missing_required_key", _codes(validator.validate_croissant_document(empty_rs))
        )

        bad_rs = copy.deepcopy(self.fixture)
        bad_rs["recordSet"] = [
            "not-a-dict",
            {"@type": "wrong", "@id": "", "name": "", "field": []},
            {
                "@type": "cr:RecordSet",
                "@id": "rs-dup",
                "name": "rs1",
                "field": [
                    "not-a-dict",
                    {
                        "@type": "wrong",
                        "@id": "",
                        "name": "",
                        "dataType": "sc:Unknown",
                        "source": "bad-source",
                        "references": "bad-ref",
                    },
                    {
                        "@type": "cr:Field",
                        "@id": "f-dup",
                        "name": "f1",
                        "dataType": ["sc:Text", ""],
                        "source": [
                            "not-a-dict",
                            {},
                            {
                                "fileObject": {"@id": "synthetic-bundle-archive"},
                                "fileSet": {"@id": "synthetic-spectra-files"},
                            },
                            {"fileObject": {"@id": "synthetic-spectra-files"}},
                            {"fileSet": {"@id": "synthetic-bundle-archive"}},
                            {
                                "fileObject": {"@id": "synthetic-bundle-archive"},
                                "extract": {},
                            },
                        ],
                        "references": {"@id": "f-missing"},
                    },
                    {
                        "@type": "cr:Field",
                        "@id": "f-dup",
                        "name": "f2",
                        "dataType": 123,
                        "references": {"field": {"@id": "f-dup"}},
                    },
                ],
            },
            {
                "@type": "cr:RecordSet",
                "@id": "rs-dup",
                "name": "rs2",
                "field": [
                    {
                        "@type": "cr:Field",
                        "@id": "releases/rights",
                        "name": "rights",
                        "dataType": "sc:Text",
                    },
                    {
                        "@type": "cr:Field",
                        "@id": "releases/scientific_admission",
                        "name": "scientific_admission",
                        "dataType": "sc:Text",
                    },
                ],
                "data": [
                    "bad-row",
                    {"releases/rights": "Apache-2.0"},
                    {
                        "releases/rights": "Apache-2.0",
                        "releases/scientific_admission": "admitted cohort",
                    },
                ],
            },
            {
                "@type": "cr:RecordSet",
                "@id": "rs-empty-data",
                "name": "rs3",
                "field": [
                    {
                        "@type": "cr:Field",
                        "@id": "rs3/col",
                        "name": "col",
                        "dataType": "sc:Text",
                    }
                ],
                "data": [],
            },
        ]
        codes = _codes(validator.validate_croissant_document(bad_rs))
        self.assertTrue(
            {
                "invalid_recordset",
                "invalid_recordset_type",
                "duplicate_recordset_id",
                "invalid_field",
                "invalid_field_type",
                "duplicate_field_id",
                "invalid_field_data_type",
                "broken_recordset_source_ref",
                "invalid_source_extract",
                "broken_field_reference",
                "recordset_missing_data_or_source",
                "invalid_inline_data",
                "inline_row_schema_mismatch",
                "conflated_redistribution_rights",
                "real_cohort_admission_forbidden",
            }
            <= codes
        )

    def test_biocroissant_boundary_faults(self) -> None:
        non_dict_bio = copy.deepcopy(self.fixture)
        non_dict_bio["bioCroissant"] = "invalid"
        self.assertIn(
            "invalid_biocroissant_block",
            _codes(validator.validate_croissant_document(non_dict_bio)),
        )

        broken_bio = copy.deepcopy(self.fixture)
        broken_bio["bioCroissant"] = {
            "organism": {"scientificName": "", "ncbiTaxonId": "NCBITaxon:0"},
            "assayType": {"label": "", "ontologyId": "bad-curie"},
            "protocolReference": "",
            "rightsBoundary": {
                "codeLicense": "",
                "datasetRedistributionRights": "",
                "codeAndDataRightsSeparated": "yes",
            },
            "admits_real_cohorts": "false",
            "promotes_a08": "false",
        }
        codes = _codes(validator.validate_croissant_document(broken_bio))
        self.assertTrue(
            {
                "missing_biocroissant_organism",
                "invalid_ncbi_taxon_id",
                "missing_biocroissant_assay_type",
                "invalid_assay_ontology_id",
                "missing_biocroissant_protocol_reference",
                "missing_rights_boundary",
                "conflated_redistribution_rights",
                "missing_boundary_flag",
            }
            <= codes
        )

        missing_bio = copy.deepcopy(self.fixture)
        missing_bio["bioCroissant"] = {
            "organism": "Homo sapiens",
            "assayType": 42,
            "protocolReference": "ref",
            "rightsBoundary": {
                "codeLicense": "Apache-2.0",
                "datasetRedistributionRights": "Apache-2.0",
                "codeAndDataRightsSeparated": True,
            },
            "admits_real_cohorts": True,
            "promotes_a08": True,
        }
        codes2 = _codes(validator.validate_croissant_document(missing_bio))
        self.assertTrue(
            {
                "missing_biocroissant_organism",
                "missing_biocroissant_assay_type",
                "conflated_redistribution_rights",
                "real_cohort_admission_forbidden",
                "a08_promotion_forbidden",
            }
            <= codes2
        )

    def test_source_and_distribution_context_binding_regressions(self) -> None:
        # Expanded JSON-LD object and full URI bindings are accepted.
        expanded = copy.deepcopy(self.fixture)
        expanded["@context"]["source"] = {"@id": "cr:source"}
        expanded["@context"]["fileObject"] = "http://mlcommons.org/croissant/fileObject"
        expanded["@context"]["fileSet"] = "https://mlcommons.org/croissant/fileSet"
        expanded["@context"]["extract"] = {"@id": "https://mlcommons.org/croissant/extract"}
        expanded_report = validator.validate_croissant_document(expanded)
        self.assertTrue(expanded_report.valid, expanded_report.to_dict())

        # Missing or rebound source/fileObject/fileSet/extract/containedIn/includes fail closed.
        for term in ("source", "fileObject", "fileSet", "extract", "containedIn", "includes"):
            removed = copy.deepcopy(self.fixture)
            del removed["@context"][term]
            rep_removed = validator.validate_croissant_document(removed)
            self.assertFalse(rep_removed.valid, term)
            self.assertIn("invalid_context_term", _codes(rep_removed), term)
            self.assertIn(
                f"@context.{term}",
                {item.path for item in rep_removed.findings},
                term,
            )

            rebound = copy.deepcopy(self.fixture)
            rebound["@context"][term] = f"https://example.org/not-{term}"
            rep_rebound = validator.validate_croissant_document(rebound)
            self.assertFalse(rep_rebound.valid, term)
            self.assertIn("invalid_context_term", _codes(rep_rebound), term)

        # Removing source refuses to certify field sources (triggers missing source too).
        no_source_ctx = copy.deepcopy(self.fixture)
        no_source_ctx["@context"]["source"] = 123
        rep_bad_type = validator.validate_croissant_document(no_source_ctx)
        self.assertFalse(rep_bad_type.valid)
        self.assertTrue(
            {"invalid_context_term", "recordset_missing_data_or_source"} <= _codes(rep_bad_type)
        )

        # Rebinding references fails closed when field references are used.
        ref_doc = copy.deepcopy(self.fixture)
        ref_doc["recordSet"][0]["field"][1]["references"] = {"field": {"@id": "assays/sample_id"}}
        self.assertTrue(validator.validate_croissant_document(ref_doc).valid)
        ref_doc["@context"]["references"] = {"@id": "https://example.org/not-references"}
        rep_ref = validator.validate_croissant_document(ref_doc)
        self.assertFalse(rep_ref.valid)
        self.assertIn("@context.references", {item.path for item in rep_ref.findings})

    def test_non_string_distribution_type_returns_finding_without_type_error(self) -> None:
        for bad_type in ([], {}, None, 42):
            mutated = copy.deepcopy(self.fixture)
            mutated["distribution"][0]["@type"] = bad_type
            report = validator.validate_croissant_document(mutated)
            self.assertFalse(report.valid)
            self.assertIn("invalid_distribution_type", _codes(report))
            self.assertIn("distribution[0].@type", {item.path for item in report.findings})

        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "bad_dist_type.json"
            out_path = Path(tmp) / "bad_dist_receipt.json"
            bad_doc = copy.deepcopy(self.fixture)
            bad_doc["distribution"][0]["@type"] = []
            bad_path.write_text(json.dumps(bad_doc), encoding="utf-8")
            rc = validator.main(
                ["--input", str(bad_path), "--mode", "strict", "--output", str(out_path)]
            )
            self.assertEqual(rc, 1)
            receipt = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertFalse(receipt["overall_passed"])
            self.assertIn(
                "invalid_distribution_type",
                {item["code"] for item in receipt["report"]["findings"]},
            )

    def test_inline_boundary_assertions_reject_empty_and_non_string_values(self) -> None:
        croissant_path = REPO_ROOT / validator.REPO_CROISSANT_REL
        inventory_path = REPO_ROOT / validator.REPO_INVENTORY_REL
        repo_doc = json.loads(croissant_path.read_text(encoding="utf-8"))
        projected = validator.project_repo_croissant_to_biocroissant(
            repo_doc,
            croissant_sha256=validator.sha256_file(croissant_path),
            inventory_sha256=validator.sha256_file(inventory_path),
            croissant_size_bytes=croissant_path.stat().st_size,
            inventory_size_bytes=inventory_path.stat().st_size,
        )
        self.assertTrue(validator.validate_croissant_document(projected).valid)

        for bad_rights in (["Apache-2.0"], None, "", "   ", 123):
            mutated = copy.deepcopy(projected)
            mutated["recordSet"][0]["data"][0]["releases/rights"] = bad_rights
            rep = validator.validate_croissant_document(mutated)
            self.assertFalse(rep.valid, repr(bad_rights))
            self.assertIn("missing_rights_boundary", _codes(rep))
            self.assertIn(
                "recordSet[0].data[0].releases/rights",
                {item.path for item in rep.findings},
            )

        for bad_admission in (True, "", "   ", None, ["not established"]):
            mutated = copy.deepcopy(projected)
            mutated["recordSet"][0]["data"][0]["releases/scientific_admission"] = bad_admission
            rep = validator.validate_croissant_document(mutated)
            self.assertFalse(rep.valid, repr(bad_admission))
            self.assertIn("real_cohort_admission_forbidden", _codes(rep))
            self.assertIn(
                "recordSet[0].data[0].releases/scientific_admission",
                {item.path for item in rep.findings},
            )

        # Generic inline RecordSet without release boundary columns passes cleanly.
        generic_inline = copy.deepcopy(self.fixture)
        generic_inline["recordSet"].append(
            {
                "@type": "cr:RecordSet",
                "@id": "notes",
                "name": "notes",
                "field": [
                    {
                        "@type": "cr:Field",
                        "@id": "notes/label",
                        "name": "label",
                        "dataType": "sc:Text",
                    }
                ],
                "data": [{"notes/label": "synthetic-note"}],
            }
        )
        rep_generic = validator.validate_croissant_document(generic_inline)
        self.assertTrue(rep_generic.valid, rep_generic.to_dict())


class RepoQualificationAndCLITests(unittest.TestCase):
    def test_repo_qualification_passes_and_preserves_boundaries(self) -> None:
        receipt = validator.run_qualification(REPO_ROOT)
        self.assertTrue(receipt["overall_passed"])
        self.assertFalse(receipt["promotes_a08"])
        self.assertFalse(receipt["admits_real_cohorts"])
        self.assertTrue(receipt["offline_only"])
        self.assertFalse(receipt["network_transport_used"])
        self.assertTrue(receipt["repo_croissant_core_audit"]["valid"])
        self.assertEqual(receipt["repo_croissant_core_audit"]["inline_row_count"], 34)
        self.assertTrue(receipt["repo_croissant_strict_gap_audit"]["observed_fail_closed"])
        self.assertTrue(receipt["repo_biocroissant_projection_audit"]["report"]["valid"])
        self.assertTrue(receipt["synthetic_biocroissant_fixture_audit"]["report"]["valid"])
        self.assertEqual(len(receipt["negative_controls"]), 9)
        for item in receipt["negative_controls"]:
            self.assertTrue(item["rejected"], item)
            self.assertTrue(item["expected_code_observed"], item)

    def test_run_qualification_error_guards(self) -> None:
        with self.assertRaises(ValueError):
            validator.run_qualification(REPO_ROOT, source_sha="not-a-sha")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                validator.run_qualification(root)

            for rel in (
                validator.REPO_CROISSANT_REL,
                validator.REPO_INVENTORY_REL,
                validator.ASSURANCE_METADATA_REL,
            ):
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("[]", encoding="utf-8")
            with self.assertRaises(ValueError):
                validator.run_qualification(root)

    def test_cli_qualification_overwrite_and_single_input_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out1 = tmp_dir / "receipt1.json"
            out2 = tmp_dir / "receipt2.json"

            self.assertEqual(
                validator.main(["--repo-root", str(REPO_ROOT), "--output", str(out1)]), 0
            )
            self.assertEqual(
                validator.main(["--repo-root", str(REPO_ROOT), "--output", str(out2)]), 0
            )
            self.assertEqual(out1.read_bytes(), out2.read_bytes())

            # Refuses overwrite without --force
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = validator.main(["--repo-root", str(REPO_ROOT), "--output", str(out1)])
            self.assertEqual(code, 1)
            self.assertIn("Refusing to overwrite", stderr.getvalue())

            # Allows overwrite with --force
            self.assertEqual(
                validator.main(["--repo-root", str(REPO_ROOT), "--output", str(out1), "--force"]),
                0,
            )

            # Stdout mode
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = validator.main(["--repo-root", str(REPO_ROOT)])
            self.assertEqual(code, 0)
            parsed = json.loads(stdout.getvalue())
            self.assertTrue(parsed["overall_passed"])

            # Single-input mode (valid strict, invalid strict, valid croissant-core, bad sha)
            fixture_path = tmp_dir / "fixture.json"
            fixture_path.write_text(
                json.dumps(validator.build_synthetic_biocroissant_fixture()), encoding="utf-8"
            )
            single_out = tmp_dir / "single.json"
            self.assertEqual(
                validator.main(
                    ["--input", str(fixture_path), "--mode", "strict", "--output", str(single_out)]
                ),
                0,
            )
            single_receipt = json.loads(single_out.read_text(encoding="utf-8"))
            self.assertTrue(single_receipt["overall_passed"])
            self.assertFalse(single_receipt["promotes_a08"])
            self.assertFalse(single_receipt["admits_real_cohorts"])

            repo_croissant_path = REPO_ROOT / validator.REPO_CROISSANT_REL
            out_core = tmp_dir / "core.json"
            self.assertEqual(
                validator.main(
                    [
                        "--input",
                        str(repo_croissant_path),
                        "--mode",
                        "croissant-core",
                        "--output",
                        str(out_core),
                    ]
                ),
                0,
            )
            out_strict_fail = tmp_dir / "strict_fail.json"
            self.assertEqual(
                validator.main(
                    [
                        "--input",
                        str(repo_croissant_path),
                        "--mode",
                        "strict",
                        "--output",
                        str(out_strict_fail),
                    ]
                ),
                1,
            )
            stderr2 = io.StringIO()
            with redirect_stderr(stderr2):
                bad_sha_code = validator.main(
                    ["--input", str(fixture_path), "--source-sha", "short"]
                )
            self.assertEqual(bad_sha_code, 1)
            self.assertIn("source_sha", stderr2.getvalue())


if __name__ == "__main__":
    unittest.main()
