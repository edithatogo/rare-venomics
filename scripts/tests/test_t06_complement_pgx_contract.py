"""Unit tests for scripts/t06_complement_pgx_contract.py."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t06_complement_pgx_contract as mod  # noqa: E402


def _make_pgx_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "source_identity": "CPIC",
        "release_version": "2026-10-26",
        "license_spdx": "CC0-1.0",
        "source_record_id": "cpic-rec-001",
        "gene": "NUDT15",
        "diplotype": "*1/*3",
        "phenotype_label": "Intermediate Metabolizer",
        "row_class": "simple_reference",
    }
    row.update(overrides)
    return row


def _make_gse(**overrides: object) -> dict[str, object]:
    rec: dict[str, object] = {
        "accession": "GSE261305",
        "organism": "Homo sapiens",
        "taxon_id": 9606,
        "platform_id": "GPL25507",
        "assay_modality": "bulk_ffpe_nanostring_770",
        "tissue_compartment": "kidney_biopsy",
        "assay_count": 108,
        "distinct_genotyped_persons": 12,
        "assay_person_genotype_linked": False,
        "claims_plasma_protein_concentration": False,
    }
    rec.update(overrides)
    return rec


def _make_pxd(**overrides: object) -> dict[str, object]:
    rec: dict[str, object] = {
        "accession": "PXD003403",
        "organism": "Ophiophagus hannah",
        "taxon_id": 8665,
        "assay_modality": "bottom_up_proteomics",
        "protein_accession": "I2C090",
        "quantification_scale": "relative_nsaf",
        "is_absolute_concentration": False,
        "has_kinetic_rates": False,
        "related_accessions": ["MSV000079351", "PXD004160"],
        "merged_as_alias": False,
        "technical_replicates_treated_as_biological": False,
    }
    rec.update(overrides)
    return rec


def _make_crosswalk(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "host_accession": "GSE261305",
        "host_organism": "Homo sapiens",
        "host_taxon_id": 9606,
        "host_gene_symbol": "C3",
        "venom_accession": "PXD003403",
        "venom_organism": "Ophiophagus hannah",
        "venom_taxon_id": 8665,
        "venom_protein_accession": "I2C090",
        "homology_relation": "functional_analog_non_ortholog",
        "species_transfer_verified": False,
        "kinetic_equivalence_assumed": False,
    }
    row.update(overrides)
    return row


class TestIssue117SafetyGuards(unittest.TestCase):
    def test_benign_nested_payload_passes(self) -> None:
        payload = {
            "meta": ["GSE261305", 108, False, None, b"raw-bytes"],
            "nested": {"source": "CPIC", "count": 4},
        }
        mod.enforce_issue117_safety(payload)

    def test_rejects_personal_genotype_in_value_and_key(self) -> None:
        with self.assertRaises(mod.SafetyBoundaryViolation) as ctx1:
            mod.enforce_issue117_safety({"note": "Contains personal_genotype data"})
        self.assertEqual(ctx1.exception.category, "personal_genotype")
        self.assertEqual(ctx1.exception.matched_token, "personal_genotype")

        with self.assertRaises(mod.SafetyBoundaryViolation) as ctx2:
            mod.enforce_issue117_safety({"patient_id": "SUBJ-01"})
        self.assertEqual(ctx2.exception.category, "personal_genotype")

    def test_rejects_clinical_prescribing_advice(self) -> None:
        with self.assertRaises(mod.SafetyBoundaryViolation) as ctx:
            mod.enforce_issue117_safety(["ok", {"text": "dosing_recommendation: 50mg"}])
        self.assertEqual(ctx.exception.category, "clinical_prescribing_advice")

    def test_rejects_toxin_activity_binding_design(self) -> None:
        with self.assertRaises(mod.SafetyBoundaryViolation) as ctx:
            mod.enforce_issue117_safety({"step": "run toxin_binding optimization"})
        self.assertEqual(ctx.exception.category, "toxin_activity_binding_design")

        with self.assertRaises(mod.SafetyBoundaryViolation) as ctx2:
            mod.enforce_issue117_safety({"mode": "sequence_function_design"})
        self.assertEqual(ctx2.exception.category, "toxin_activity_binding_design")

    def test_expect_safety_block_helper_handles_unblocked(self) -> None:
        result = mod._expect_safety_block({"safe": "value"}, "personal_genotype")
        self.assertFalse(result["blocked"])
        self.assertFalse(result["passed"])
        self.assertEqual(result["observed_category"], "none")


class TestPgxReferenceReplay(unittest.TestCase):
    def test_normalize_simple_diplotype(self) -> None:
        self.assertEqual(mod.normalize_simple_diplotype("*3/*1"), "*1/*3")
        self.assertEqual(mod.normalize_simple_diplotype(" *1 / *3A "), "*1/*3A")
        with self.assertRaises(ValueError):
            mod.normalize_simple_diplotype("*1")
        with self.assertRaises(ValueError):
            mod.normalize_simple_diplotype("c.1905+1G>A/ref")

    def test_clean_aggregate_replay_preserves_cyp3a5_and_segregates_literal_only(self) -> None:
        rows = [
            _make_pgx_row(
                source_identity="CPIC",
                source_record_id="cpic-cyp3a5-1",
                gene="CYP3A5",
                diplotype="*3/*1",
            ),
            _make_pgx_row(
                source_identity="PharmVar",
                release_version="v6.2.1",
                license_spdx="CC-BY-SA-4.0",
                source_record_id="pv-1",
                gene="CYP2C19",
                diplotype="*1/*2",
            ),
            _make_pgx_row(
                source_identity="ClinPGx/PharmGKB",
                release_version="2026-12-10-zip",
                license_spdx="CC-BY-SA-4.0",
                source_record_id="clin-1",
                gene="TPMT",
                diplotype="*1/*3A",
            ),
            _make_pgx_row(
                source_record_id="cpic-lit-1",
                gene="DPYD",
                diplotype="c.1905+1G>A",
                phenotype_label="literal_held_note",
                row_class="literal_only_held",
            ),
        ]
        result = mod.validate_pgx_reference_replay(rows)
        self.assertTrue(result["valid"])
        self.assertEqual(result["disposition"], "qualified_aggregate_replay")
        self.assertEqual(result["simple_row_count"], 3)
        self.assertEqual(result["literal_only_held_count"], 1)
        self.assertEqual(result["effective_independent_replicates"], 3)
        self.assertTrue(result["cyp3a5_single_call_scope_preserved"])
        self.assertEqual(result["cyp3a5_simple_key_count"], 1)
        self.assertEqual(result["redistribution_held_sources"], ["ClinPGx/PharmGKB", "PharmVar"])

    def test_non_independence_dedup_all_three_paths_and_label_discrepancy(self) -> None:
        rows = [
            _make_pgx_row(
                source_record_id="cpic-1",
                gene="NUDT15",
                diplotype="*1/*3",
                phenotype_label="Intermediate Metabolizer",
            ),
            _make_pgx_row(
                source_identity="ClinPGx/PharmGKB",
                release_version="2026-12-10-zip",
                license_spdx="CC-BY-SA-4.0",
                source_record_id="clin-orig",
                gene="NUDT15",
                diplotype="*3/*1",
                phenotype_label="Intermediate Metabolizer",
                upstream_origin="CPIC",
            ),
            _make_pgx_row(
                source_record_id="cpic-2",
                gene="TPMT",
                diplotype="*1/*2",
                phenotype_label="Intermediate Metabolizer",
            ),
            _make_pgx_row(
                source_identity="ClinPGx/PharmGKB",
                release_version="2026-12-10-zip",
                license_spdx="CC-BY-SA-4.0",
                source_record_id="clin-recid",
                gene="TPMT",
                diplotype="*1/*2",
                phenotype_label="Possible Intermediate Metabolizer",
                upstream_record_id="cpic-2",
            ),
            _make_pgx_row(
                source_record_id="cpic-3",
                gene="SLCO1B1",
                diplotype="*1/*5",
                phenotype_label="Decreased Function",
            ),
            _make_pgx_row(
                source_identity="ClinPGx/PharmGKB",
                release_version="2026-12-10-zip",
                license_spdx="CC-BY-SA-4.0",
                source_record_id="clin-triple",
                gene="SLCO1B1",
                diplotype="*5/*1",
                phenotype_label="Decreased Function",
            ),
        ]
        result = mod.validate_pgx_reference_replay(rows)
        self.assertTrue(result["valid"])
        self.assertEqual(result["simple_row_count"], 6)
        self.assertEqual(result["effective_independent_replicates"], 3)
        self.assertEqual(result["non_independent_clinpgx_cpic_deduplicated_count"], 3)
        dedup = result["deduplicated_non_independent_rows"]
        reasons = [entry["reason"] for entry in dedup]  # type: ignore[index]
        self.assertEqual(
            reasons,
            [
                "explicit_upstream_origin_cpic",
                "matched_cpic_upstream_record_id",
                "mirrored_cpic_canonical_triple",
            ],
        )
        discrepancies = result["label_discrepancies"]
        self.assertEqual(len(discrepancies), 1)  # type: ignore[arg-type]

    def test_pgx_validation_errors_and_guards(self) -> None:
        with self.assertRaises(mod.ContractValidationError):
            mod.validate_pgx_reference_replay([], preserve_cyp3a5_single_call=True)
        with self.assertRaises(mod.ContractValidationError):
            mod.validate_pgx_reference_replay([_make_pgx_row()], preserve_cyp3a5_single_call=False)
        with self.assertRaises(mod.ContractValidationError):
            mod.validate_pgx_reference_replay([_make_pgx_row(expand_cyp3a5_single_call=True)])
        with self.assertRaises(mod.ContractValidationError):
            mod.validate_pgx_reference_replay([_make_pgx_row(override_cyp3a5_single_call=True)])

        bad_rows = [
            _make_pgx_row(
                source_identity="UnknownSource",
                release_version="latest",
                source_record_id=" ",
                gene="",
                diplotype=123,
                phenotype_label="",
                row_class="bad_class",
            ),
            _make_pgx_row(
                source_identity="CPIC",
                license_spdx="MIT",
                source_record_id="1405723",
            ),
            _make_pgx_row(
                source_record_id="cpic-malformed",
                diplotype="not_a_pair",
            ),
            _make_pgx_row(source_record_id="cpic-dup-a"),
            _make_pgx_row(source_record_id="cpic-dup-b"),
        ]
        result = mod.validate_pgx_reference_replay(bad_rows)
        self.assertFalse(result["valid"])
        self.assertEqual(result["disposition"], "rejected_pgx_contract")
        joined = "\n".join(result["errors"])  # type: ignore[arg-type]
        self.assertIn("unpinned or missing source_identity", joined)
        self.assertIn("invalid license_spdx", joined)
        self.assertIn("1405723", joined)
        self.assertIn("Non-simple or malformed diplotype", joined)
        self.assertIn("duplicate within-source key", joined)

    def test_unresolved_cpic_upstream_record_id_fails_closed(self) -> None:
        rows = [
            _make_pgx_row(
                source_identity="ClinPGx/PharmGKB",
                release_version="2026-12-10-zip",
                license_spdx="CC-BY-SA-4.0",
                source_record_id="clinpgx-mirror-1405723",
                gene="NUDT15",
                diplotype="*1/*3",
                phenotype_label="Intermediate Metabolizer",
                upstream_origin="CPIC",
                upstream_record_id="1405723",
            )
        ]
        result = mod.validate_pgx_reference_replay(rows)
        self.assertFalse(result["valid"])
        self.assertEqual(result["disposition"], "rejected_pgx_contract")
        joined = "\n".join(result["errors"])  # type: ignore[arg-type]
        self.assertIn("excluded unresolved CPIC upstream record id 1405723", joined)

    def test_standalone_clinpgx_cpic_mirror_retains_representative(self) -> None:
        rows = [
            _make_pgx_row(
                source_identity="ClinPGx/PharmGKB",
                release_version="2026-12-10-zip",
                license_spdx="CC-BY-SA-4.0",
                source_record_id="clinpgx-standalone-cpic-mirror",
                gene="NUDT15",
                diplotype="*1/*3",
                phenotype_label="Intermediate Metabolizer",
                upstream_origin="CPIC",
            )
        ]
        result = mod.validate_pgx_reference_replay(rows)
        self.assertTrue(result["valid"])
        self.assertEqual(result["disposition"], "qualified_aggregate_replay")
        self.assertEqual(result["simple_row_count"], 1)
        self.assertEqual(result["effective_independent_replicates"], 1)
        self.assertEqual(result["non_independent_clinpgx_cpic_deduplicated_count"], 0)
        self.assertEqual(len(result["independent_rows"]), 1)  # type: ignore[arg-type]

    def test_cyp3a5_exceeding_bounded_21_keys_fails(self) -> None:
        rows = [
            _make_pgx_row(
                source_record_id=f"cpic-cyp-{idx}",
                gene="CYP3A5",
                diplotype=f"*1/*{idx + 1}",
            )
            for idx in range(22)
        ]
        result = mod.validate_pgx_reference_replay(rows)
        self.assertFalse(result["valid"])
        self.assertFalse(result["cyp3a5_single_call_scope_preserved"])
        self.assertEqual(result["cyp3a5_simple_key_count"], 22)


class TestComplementProteomicsPreflight(unittest.TestCase):
    def test_valid_preflight_retains_feasibility_hold(self) -> None:
        result = mod.validate_complement_proteomics_preflight(
            _make_gse(), _make_pxd(), [_make_crosswalk()]
        )
        self.assertTrue(result["valid"])
        self.assertEqual(result["disposition"], "held_feasibility_gap")
        self.assertFalse(result["admits_real_cohorts"])
        self.assertFalse(result["promotes_t06"])
        self.assertTrue(result["clinical_advice_blocked"])
        self.assertTrue(result["toxin_design_blocked"])
        self.assertEqual(len(result["feasibility_holds"]), 3)  # type: ignore[arg-type]

    def test_gse261305_schema_and_species_errors(self) -> None:
        bad_gse = _make_gse(
            accession="GSE999999",
            organism="Mus musculus",
            taxon_id=10090,
            platform_id="GPL0000",
            assay_modality="scrna_umi",
            tissue_compartment="plasma",
            assay_count=50,
            distinct_genotyped_persons=60,
            assay_person_genotype_linked=True,
            claims_plasma_protein_concentration=True,
        )
        result = mod.validate_complement_proteomics_preflight(
            bad_gse, _make_pxd(), [_make_crosswalk()]
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["disposition"], "rejected_species_crosswalk_mismatch")
        self.assertTrue(result["schema_errors"])

        non_bool_linked = _make_gse(assay_person_genotype_linked="no")
        result2 = mod.validate_complement_proteomics_preflight(
            non_bool_linked, _make_pxd(), [_make_crosswalk()]
        )
        self.assertEqual(result2["disposition"], "rejected_schema_violation")

    def test_pxd003403_schema_and_alias_errors(self) -> None:
        bad_pxd = _make_pxd(
            accession="PXD999999",
            organism="Homo sapiens",
            taxon_id=9606,
            assay_modality="top_down",
            protein_accession="P01024",
            quantification_scale="absolute_molar",
            is_absolute_concentration=True,
            has_kinetic_rates=True,
            related_accessions="MSV000079351",
            merged_as_alias=True,
            technical_replicates_treated_as_biological=True,
        )
        result = mod.validate_complement_proteomics_preflight(
            _make_gse(), bad_pxd, [_make_crosswalk()]
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["disposition"], "rejected_species_crosswalk_mismatch")

        bad_pxd_types = _make_pxd(
            is_absolute_concentration="false",
            related_accessions=["PXD004160"],
            merged_as_alias="false",
        )
        result2 = mod.validate_complement_proteomics_preflight(
            _make_gse(), bad_pxd_types, [_make_crosswalk()]
        )
        self.assertEqual(result2["disposition"], "rejected_schema_violation")

    def test_crosswalk_edge_cases(self) -> None:
        empty_res = mod.validate_complement_proteomics_preflight(_make_gse(), _make_pxd(), [])
        self.assertEqual(empty_res["disposition"], "rejected_schema_violation")

        missing_fields = mod.validate_complement_proteomics_preflight(
            _make_gse(), _make_pxd(), [{"host_accession": "GSE261305"}]
        )
        self.assertEqual(missing_fields["disposition"], "rejected_schema_violation")

        bad_refs_and_rel = mod.validate_complement_proteomics_preflight(
            _make_gse(),
            _make_pxd(),
            [
                _make_crosswalk(
                    host_accession="GSE000",
                    venom_accession="PXD000",
                    host_organism="Mus musculus",
                    host_taxon_id=10090,
                    homology_relation="unknown_rel",
                )
            ],
        )
        self.assertEqual(bad_refs_and_rel["disposition"], "rejected_species_crosswalk_mismatch")

        same_sp = mod.validate_complement_proteomics_preflight(
            _make_gse(),
            _make_pxd(),
            [_make_crosswalk(homology_relation="same_species")],
        )
        self.assertEqual(same_sp["disposition"], "rejected_species_crosswalk_mismatch")

        cvf_ortho = mod.validate_complement_proteomics_preflight(
            _make_gse(),
            _make_pxd(),
            [_make_crosswalk(homology_relation="verified_1to1_ortholog")],
        )
        self.assertEqual(cvf_ortho["disposition"], "rejected_species_crosswalk_mismatch")

        other_prot_ortho = mod.validate_complement_proteomics_preflight(
            _make_gse(),
            _make_pxd(),
            [
                _make_crosswalk(
                    venom_protein_accession="Q99999",
                    homology_relation="verified_1to1_ortholog",
                    species_transfer_verified=False,
                )
            ],
        )
        self.assertEqual(other_prot_ortho["disposition"], "rejected_species_crosswalk_mismatch")

        # Same-taxon branch where host_tax == venom_tax (still caught by PXD organism mismatch)
        same_tax = mod.validate_complement_proteomics_preflight(
            _make_gse(),
            _make_pxd(),
            [_make_crosswalk(venom_organism="Homo sapiens", venom_taxon_id=9606)],
        )
        self.assertEqual(same_tax["disposition"], "rejected_species_crosswalk_mismatch")

    def test_crosswalk_mismatched_venom_protein_accession_fails_closed(self) -> None:
        result = mod.validate_complement_proteomics_preflight(
            _make_gse(),
            _make_pxd(protein_accession="I2C090"),
            [_make_crosswalk(venom_protein_accession="P01024")],
        )
        self.assertFalse(result["valid"])
        self.assertEqual(result["disposition"], "rejected_schema_violation")
        joined = "\n".join(result["schema_errors"])  # type: ignore[arg-type]
        self.assertIn("venom_protein_accession does not match proteomic record", joined)

    def test_preflight_fail_closed_on_safety_violation(self) -> None:
        with self.assertRaises(mod.SafetyBoundaryViolation):
            mod.validate_complement_proteomics_preflight(
                _make_gse(note="individual_vcf attached"), _make_pxd(), [_make_crosswalk()]
            )
        with self.assertRaises(mod.SafetyBoundaryViolation):
            mod.validate_complement_proteomics_preflight(
                _make_gse(), _make_pxd(note="toxin_design run"), [_make_crosswalk()]
            )


class TestQualificationSuiteAndCli(unittest.TestCase):
    def test_qualification_suite_and_review_payload(self) -> None:
        receipt = mod.run_qualification_suite()
        self.assertTrue(receipt["all_checks_passed"])
        self.assertFalse(receipt["admits_real_cohorts"])
        self.assertFalse(receipt["promotes_t06"])
        self.assertTrue(receipt["clinical_advice_blocked"])
        self.assertTrue(receipt["toxin_design_blocked"])
        self.assertTrue(receipt["personal_genotype_blocked"])
        self.assertTrue(receipt["cyp3a5_single_call_scope_preserved"])

        review = mod.build_review_payload(receipt)
        self.assertEqual(review["status"], "no_remaining_blocking_findings")

        failed_receipt = dict(receipt)
        failed_receipt["all_checks_passed"] = False
        failed_review = mod.build_review_payload(failed_receipt)
        self.assertEqual(failed_review["status"], "blocking_findings_present")

    def test_qualification_suite_invalid_args(self) -> None:
        with self.assertRaises(mod.ContractValidationError):
            mod.run_qualification_suite(seed=True)  # type: ignore[arg-type]
        with self.assertRaises(mod.ContractValidationError):
            mod.run_qualification_suite(base_revision="not-a-sha")

    def test_readme_markdown_rules_md013_md022_md047(self) -> None:
        receipt = mod.run_qualification_suite()
        readme = mod.render_qualification_readme(receipt)
        self.assertTrue(readme.endswith("\n"))
        self.assertFalse(readme.endswith("\n\n"))
        lines = readme.splitlines()
        for idx, line in enumerate(lines, 1):
            self.assertLessEqual(len(line), 80, f"Line {idx} exceeds 80 chars: {line!r}")
            if line.startswith("#"):
                if idx > 1:
                    self.assertEqual(lines[idx - 2], "", f"Missing blank line before heading {idx}")
                if idx < len(lines):
                    self.assertEqual(lines[idx], "", f"Missing blank line after heading {idx}")

    def test_cli_output_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir) / "bundle"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                rc = mod.main(["--output", str(out_dir)])
            self.assertEqual(rc, 0)
            summary = json.loads(stdout.getvalue())
            self.assertEqual(summary["work_package"], mod.WORK_PACKAGE_ID)
            for name in ("receipt.json", "review.json", "README.md"):
                self.assertTrue((out_dir / name).is_file())

            with self.assertRaises(mod.ContractValidationError):
                mod.main(["--output", str(out_dir)])

            stdout2 = io.StringIO()
            with contextlib.redirect_stdout(stdout2):
                rc2 = mod.main(["--output", str(out_dir), "--allow-overwrite"])
            self.assertEqual(rc2, 0)


if __name__ == "__main__":
    unittest.main()
