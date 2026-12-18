"""Synthetic graph/design fixtures; no participant data or scientific effects."""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rare_disease_graph as graph


def inventory(accessions=("GSE97362",)):
    return {
        "schema_version": 1,
        "source_revision": "a" * 40,
        "hub": {"repo_id": graph.ep.HUB_REPOSITORY, "revision": "b" * 40},
        "accessions": [
            {
                "accession": accession,
                "conditions": ["Kabuki"],
                "assay": {"modality": "DNA_methylation", "platform_accessions": ["GPL13534"]},
                "source_catalogue": {"path": "synthetic/catalogue.json", "sha256": "c" * 64},
                "rights": {"research_use_status": "approved_synthetic_fixture"},
                "missing_or_held": [],
                "files": [
                    {
                        "path_in_repo": f"bronze/synthetic/{accession}/arrays.tar",
                        "sha256": "d" * 64,
                        "size_bytes": 42,
                        "hub_revision": "b" * 40,
                        "release_id": "synthetic",
                        "release_manifest_path": "manifests/synthetic.json",
                        "source_url": "https://example.org/synthetic",
                        "artifact_class": "raw",
                        "presence": "present",
                        "verification": {
                            "tier": "immutable_LFS_metadata_hash_and_size",
                            "intake_action": "skip_exact",
                            "fresh_binary_readback": False,
                        },
                    }
                ],
            }
            for accession in accessions
        ],
    }


def declarations(source):
    public = graph.build_graph(source, inventory_sha256="e" * 64)
    links = {
        edge["source"].split(":")[1]: edge["target"]
        for edge in public["edges"]
        if edge["relation"] == "references_file"
    }
    rows = []
    for accession in links:
        for index in range(12):
            key = f"synthetic-{accession}-{index}"
            case = index % 2 == 1
            rows.append(
                {
                    "dataset_accession": accession,
                    "assay_accession": key,
                    "participant_id": f"person-{key}",
                    "specimen_id": f"specimen-{key}",
                    "family_id": None,
                    "link_status": "verified",
                    "link_evidence_sha256": "f" * 64,
                    "identity_use_permitted": True,
                    "independence": "source_reported",
                    "molecular_eligibility": "eligible" if case else "not_applicable",
                    "role": "case" if case else "control",
                    "disease": "Kabuki" if case else "control",
                    "tissue": "whole_blood",
                    "platform": "GPL13534",
                    "batch": "batch-1",
                    "sex": "f" if index // 2 % 2 else "m",
                    "chip": "chip-1",
                    "array_position": "R01C01",
                    "partition": "discovery" if accession == "GSE97362" else "replication",
                    "file_ids": [links[accession]],
                    "qc_status": "passed",
                    "qc_receipt_sha256": "1" * 64,
                    "research_use_status": "approved",
                    "admission_receipt_sha256": "2" * 64,
                    "analysis_admitted": True,
                }
            )
    return {"schema_version": 1, "identity_namespace": "synthetic-only", "samples": rows}


def build(source=None, manifest=None):
    source = inventory() if source is None else source
    return graph.build_graph(
        source,
        manifest,
        inventory_sha256="e" * 64,
        sample_manifest_sha256=None
        if manifest is None
        else graph.ep.digest(graph.ep.canonical(manifest)),
    )


def source_reported_declarations(source):
    manifest = declarations(source)
    for row in manifest["samples"]:
        row.update(
            participant_id=None,
            specimen_id=None,
            family_id=None,
            link_status="unknown",
            link_evidence_sha256=None,
            identity_use_permitted=False,
            source_recruitment_unit_id="unit-" + row["assay_accession"],
            source_recruitment_evidence_sha256="3" * 64,
            source_assay_binding_status="verified",
            source_assay_binding_sha256="4" * 64,
        )
    return manifest


def spec(covariates=("platform",)):
    return {
        "group_factor": "role",
        "group_levels": ["control", "case"],
        "covariates": list(covariates),
        "min_residual_df": 5,
        "contrasts": [{"id": "case_minus_control", "weights": {"control": -1, "case": 1}}],
    }


class EvidenceGraphTests(unittest.TestCase):
    def test_public_graph_contains_file_evidence_without_invented_people(self):
        value = build()
        graph.validate_graph(value)
        self.assertEqual(value["samples"], [])
        self.assertEqual({node["kind"] for node in value["nodes"]}, {"cohort", "rights", "file"})
        self.assertFalse(value["scientific_admission"])
        self.assertEqual(build(), value)
        self.assertNotIn("matrix", json.dumps(value))

    def test_permitted_links_have_named_provenance_and_all_entities(self):
        source = inventory()
        samples = declarations(source)
        samples["samples"][0]["family_id"] = "synthetic-family"
        value = build(source, samples)
        allowed, held = graph.eligible_samples(value)
        self.assertEqual((len(allowed), len(held)), (12, 0))
        kinds = {node["kind"] for node in value["nodes"]}
        self.assertTrue(
            {"participant", "specimen", "family", "assay", "batch", "tissue", "platform", "qc"}
            <= kinds
        )
        for edge in value["edges"]:
            if edge["relation"] in {"has_participant", "has_specimen", "has_family"}:
                self.assertEqual(edge["evidence_sha256"], "f" * 64)

    def test_uncertain_links_never_become_matches(self):
        source = inventory()
        samples = declarations(source)
        for row in samples["samples"][:2]:
            row.update(participant_id="same-literal-label", link_status="uncertain")
        value = build(source, samples)
        allowed, held = graph.eligible_samples(value)
        self.assertEqual(len(allowed), 10)
        self.assertEqual(len(held), 2)
        self.assertTrue(all("uncertain_or_unknown_identity_link" in row["reasons"] for row in held))
        self.assertFalse(any(node["id"].endswith(":same-literal-label") for node in value["nodes"]))

    def test_source_recruitment_supports_design_review_without_private_identities(self):
        source = inventory(("GSE97362", "GSE116300"))
        value = build(source, source_reported_declarations(source))
        allowed, held = graph.eligible_samples(value)
        self.assertEqual((len(allowed), len(held)), (24, 0))
        self.assertTrue(all(row["link_status"] == "unknown" for row in allowed))
        self.assertTrue(all(row["verified_identity_link"] is False for row in allowed))
        self.assertTrue(
            all(row[key] is None for row in allowed for key in ("participant_id", "specimen_id"))
        )
        self.assertFalse(
            {"participant", "specimen", "family"} & {node["kind"] for node in value["nodes"]}
        )
        self.assertFalse(
            any(
                edge["relation"] in {"has_participant", "has_specimen", "has_family"}
                for edge in value["edges"]
            )
        )
        definitions = {item["id"]: item for item in graph.study_definitions()["stages"]}
        for stage_id, accession in (("E2", "GSE97362"), ("E3", "GSE116300")):
            result = graph.prepare_study(value, definitions[stage_id])
            self.assertEqual(len(result["eligible_samples"]), 12)
            design = next(row for row in result["designs"] if row["cohort_id"] == accession)
            self.assertEqual(design["status"], "ready_for_design_review")
            self.assertEqual(result["status"], "held")
            self.assertFalse(result["scientific_admission"])

    def test_explicit_source_assay_uncertainty_holds_complete_identity_links(self):
        source = inventory()
        samples = declarations(source)
        row = samples["samples"][0]
        row.update(source_assay_binding_status="uncertain", source_assay_binding_sha256="4" * 64)
        value = build(source, samples)
        self.assertTrue(all(item["verified_identity_link"] for item in value["samples"]))
        allowed, held = graph.eligible_samples(value)
        self.assertEqual((len(allowed), len(held)), (11, 1))
        self.assertEqual(held[0]["reasons"], ["source_assay_binding_uncertain"])
        row.pop("source_assay_binding_status")
        row.pop("source_assay_binding_sha256")
        allowed, held = graph.eligible_samples(build(source, samples))
        self.assertEqual((len(allowed), len(held)), (12, 0))

    def test_source_reported_label_and_incomplete_bindings_remain_held(self):
        source = inventory()
        complete = source_reported_declarations(source)
        changes = (
            {"source_recruitment_unit_id": None},
            {"source_recruitment_evidence_sha256": None},
            {"source_assay_binding_status": "unknown"},
            {"source_assay_binding_status": "uncertain"},
            {"source_assay_binding_sha256": None},
            {"link_status": "uncertain"},
            {"independence": "unknown"},
            {"independence": "overlap"},
            {"qc_receipt_sha256": None},
            {"qc_status": "held"},
            {"analysis_admitted": False},
            {"admission_receipt_sha256": None},
            {"research_use_status": "held"},
            {"file_ids": []},
        )
        for change in changes:
            samples = copy.deepcopy(complete)
            samples["samples"][0].update(change)
            with self.subTest(change=change):
                allowed, held = graph.eligible_samples(build(source, samples))
                self.assertEqual((len(allowed), len(held)), (11, 1))
        samples = copy.deepcopy(complete)
        for row in samples["samples"]:
            for field in tuple(row):
                if field.startswith("source_"):
                    row.pop(field)
        allowed, held = graph.eligible_samples(build(source, samples))
        self.assertEqual((len(allowed), len(held)), (0, 12))
        self.assertTrue(
            all("source_reported_recruitment_not_bound" in row["reasons"] for row in held)
        )
        self.assertTrue(all("source_assay_binding_not_verified" in row["reasons"] for row in held))

    def test_declared_recruitment_units_cannot_be_repeated_or_couple_unused_cohorts(self):
        source = inventory(("GSE97362", "GSE116300", "GSE218186"))
        samples = source_reported_declarations(source)
        discovery = [row for row in samples["samples"] if row["dataset_accession"] == "GSE97362"]
        optional = [row for row in samples["samples"] if row["dataset_accession"] == "GSE218186"]
        discovery[0]["source_recruitment_unit_id"] = "declared-shared-unit"
        optional[0]["source_recruitment_unit_id"] = "declared-shared-unit"
        value = build(source, samples)
        allowed, held = graph.eligible_samples(value, cohort_scope={"GSE97362", "GSE116300"})
        self.assertEqual((len(allowed), len(held)), (24, 0))
        allowed, held = graph.eligible_samples(value, cohort_scope={"GSE97362", "GSE218186"})
        self.assertEqual((len(allowed), len(held)), (22, 2))
        self.assertTrue(
            all(
                "repeated_source_recruitment_unit_requires_selection_or_model" in row["reasons"]
                for row in held
            )
        )
        discovery[1]["source_recruitment_unit_id"] = "declared-shared-unit"
        value = build(source, samples)
        allowed, held = graph.eligible_samples(value, cohort_scope={"GSE97362"})
        self.assertEqual((len(allowed), len(held)), (10, 2))
        with self.assertRaisesRegex(ValueError, "repeated_source_recruitment_unit"):
            graph.audit_design(discovery, spec())

    def test_source_recruitment_evidence_does_not_clear_verified_identity_repeats(self):
        source = inventory()
        for kind in ("participant", "specimen", "family"):
            samples = source_reported_declarations(source)
            for row in samples["samples"][:2]:
                row.update(
                    identity_use_permitted=True,
                    link_status="verified",
                    link_evidence_sha256="f" * 64,
                )
                row[f"{kind}_id"] = "known-shared-identity"
            with self.subTest(kind=kind):
                allowed, held = graph.eligible_samples(build(source, samples))
                self.assertEqual((len(allowed), len(held)), (10, 2))
                self.assertTrue(
                    all(
                        f"repeated_{kind}_requires_selection_or_model" in row["reasons"]
                        for row in held
                    )
                )

    def test_optional_recruitment_and_source_binding_fields_are_validated(self):
        source = inventory()
        for change in (
            {"source_recruitment_unit_id": "unknown"},
            {"source_recruitment_evidence_sha256": "0" * 64},
            {"source_assay_binding_status": "assumed"},
            {"source_assay_binding_sha256": "missing"},
            {"unexpected_field": True},
        ):
            samples = source_reported_declarations(source)
            samples["samples"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                build(source, samples)

    def test_prohibited_identifiers_are_not_retained_and_unknown_is_not_an_identity(self):
        source = inventory()
        samples = declarations(source)
        samples["samples"][0].update(
            identity_use_permitted=False, participant_id="not-permitted-to-retain"
        )
        value = build(source, samples)
        self.assertNotIn("not-permitted-to-retain", json.dumps(value))
        samples["samples"][1]["participant_id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "must be null"):
            build(source, samples)

    def test_repeated_person_specimen_family_and_cross_cohort_overlap_are_held(self):
        source = inventory(("GSE97362", "GSE116300"))
        for kind in ("participant", "specimen", "family"):
            with self.subTest(kind=kind):
                samples = declarations(source)
                samples["samples"][0][f"{kind}_id"] = "shared"
                samples["samples"][12][f"{kind}_id"] = "shared"
                allowed, held = graph.eligible_samples(build(source, samples))
                self.assertEqual((len(allowed), len(held)), (22, 2))
                self.assertTrue(
                    all(
                        f"repeated_{kind}_requires_selection_or_model" in row["reasons"]
                        for row in held
                    )
                )

    def test_missing_receipts_rights_identity_and_measured_files_hold(self):
        source = inventory()
        samples = declarations(source)
        row = samples["samples"][0]
        row.update(
            identity_use_permitted=False,
            participant_id=None,
            specimen_id=None,
            independence="unknown",
            role="unknown",
            molecular_eligibility="unknown",
            qc_status="held",
            qc_receipt_sha256=None,
            research_use_status="held",
            analysis_admitted=False,
            admission_receipt_sha256=None,
            file_ids=[],
        )
        _, held = graph.eligible_samples(build(source, samples))
        self.assertEqual(len(held), 1)
        self.assertEqual(len(held[0]["reasons"]), 11)

    def test_graph_or_definition_tampering_rejects(self):
        value = build()
        value["nodes"][0]["accession"] = "changed"
        with self.assertRaisesRegex(ValueError, "graph revision differs"):
            graph.eligible_samples(value)
        definition = graph.study_definitions()["stages"][1]
        definition["parameters"]["cohort"] = "changed"
        with self.assertRaisesRegex(ValueError, "definition differs"):
            graph.prepare_study(build(), definition)

    def test_input_identity_validation_rejects_mutable_and_duplicate_objects(self):
        for change in (
            lambda source: source["hub"].update(revision="main"),
            lambda source: source["hub"].update(repo_id="unapproved/destination"),
            lambda source: source["accessions"].append(source["accessions"][0]),
        ):
            source = inventory()
            change(source)
            with self.assertRaises(ValueError):
                build(source)
        source = inventory(("GSE97362", "GSE116300"))
        samples = declarations(source)
        samples["samples"][12]["assay_accession"] = samples["samples"][0]["assay_accession"]
        with self.assertRaisesRegex(ValueError, "duplicate assay"):
            build(source, samples)

    def test_all_canonical_stages_and_owner_confirmed_sequence_are_preserved(self):
        definitions = graph.study_definitions()
        self.assertEqual(
            [item["id"] for item in definitions["stages"]], list(graph.CANONICAL_STAGES)
        )
        self.assertEqual(
            definitions["requested_sequence"],
            [
                {"track_id": "T02", "stage_ids": ["E2", "E3"]},
                {"track_id": "T03", "stage_ids": ["E4"]},
                {"track_id": "T04", "stage_ids": ["E5"]},
            ],
        )
        self.assertEqual(definitions["prerequisite_stage_ids"], ["E0"])
        self.assertEqual(definitions["optional_stage_ids"], ["E6"])
        self.assertEqual(
            definitions["sequence_provenance"]["status"], "owner_confirmed_canonical_sequence"
        )
        self.assertFalse(definitions["sequence_provenance"]["numbered_aliases_created"])
        self.assertNotIn("requested_numbered_aliases", definitions)
        for definition in definitions["stages"]:
            result = graph.prepare_study(build(), definition)
            self.assertEqual(result["study_id"], definition["id"])
            self.assertEqual(result["status"], "held")
            self.assertIn("no_eligible_sample_inventory", result["reasons"])
            self.assertEqual(result["requires_milestones"], definition["requires_milestones"])

    def test_canonical_kabuki_review_design_and_optional_cohort_are_separate(self):
        source = inventory(("GSE97362", "GSE116300"))
        value = build(source, declarations(source))
        definitions = {item["id"]: item for item in graph.study_definitions()["stages"]}
        discovery = graph.prepare_study(value, definitions["E2"])
        replication = graph.prepare_study(value, definitions["E3"])
        self.assertEqual(len(discovery["eligible_samples"]), 12)
        self.assertEqual(discovery["designs"][0]["rank"], 3)
        self.assertEqual(discovery["designs"][0]["residual_df"], 9)
        self.assertEqual(discovery["status"], "held")
        self.assertEqual(replication["designs"][0]["status"], "ready_for_design_review")
        self.assertEqual(replication["designs"][1]["cohort_id"], "GSE218186")
        self.assertEqual(replication["designs"][1]["reasons"], ["no_eligible_samples"])

    def test_disease_confounded_with_platform_rejects_and_reports_missing_cells(self):
        rows = declarations(inventory())["samples"]
        for row in rows:
            row["platform"] = "EPIC" if row["role"] == "case" else "450K"
        result = graph.audit_design(rows, spec())
        self.assertIn("rank_deficient_design", result["reasons"])
        self.assertIn("requested_contrast_not_estimable", result["reasons"])
        self.assertEqual(len(result["missing_combinations"]), 2)
        self.assertFalse(result["contrasts"][0]["estimable"])

    def test_canonical_design_holds_mixed_or_unqualified_source_context(self):
        definition = {item["id"]: item for item in graph.study_definitions()["stages"]}["E2"]
        for change in (
            lambda source, rows: [
                row.update(platform="GPL21145") for row in rows if row["role"] == "case"
            ],
            lambda source, rows: rows[0].update(tissue="fibroblast"),
            lambda source, rows: source["accessions"][0]["assay"].update(
                platform_accessions=["GPL13534", "GPL21145"]
            ),
            lambda source, rows: rows[0].update(partition="replication"),
        ):
            source = inventory()
            samples = declarations(source)
            change(source, samples["samples"])
            result = graph.prepare_study(build(source, samples), definition)
            self.assertEqual(result["eligible_samples"], [])
            self.assertEqual(len(result["exclusions"]), 12)
            self.assertEqual(result["designs"][0]["status"], "held")
            self.assertEqual(result["designs"][0]["matrix"], [])
            self.assertEqual(result["designs"][0]["row_ids"], [])
            self.assertEqual(len(result["requested_contrasts"]), 1)

    def test_canonical_missing_covariate_does_not_export_unmatched_matrix_rows(self):
        source = inventory()
        samples = declarations(source)
        samples["samples"][0]["sex"] = None
        definition = {item["id"]: item for item in graph.study_definitions()["stages"]}["E2"]
        result = graph.prepare_study(build(source, samples), definition)
        self.assertEqual(result["designs"][0]["reasons"], ["source_sex_covariate_unresolved"])
        self.assertEqual(result["designs"][0]["row_ids"], [])

    def test_canonical_non_kabuki_unknown_covariates_and_non_methylation_are_held(self):
        definition = {item["id"]: item for item in graph.study_definitions()["stages"]}["E2"]
        for change in (
            lambda source, rows: [
                row.update(disease="CHARGE") for row in rows if row["role"] == "case"
            ],
            lambda source, rows: [
                row.update(disease="CHARGE") for row in rows if row["role"] == "control"
            ],
            lambda source, rows: [row.update(sex="unknown") for row in rows],
            lambda source, rows: [row.update(chip="unknown") for row in rows],
            lambda source, rows: source["accessions"][0]["assay"].update(modality="expression"),
            lambda source, rows: source["accessions"][0]["files"][0].update(
                verification={"tier": "not_verified", "intake_action": "hold"}
            ),
        ):
            source = inventory()
            samples = declarations(source)
            change(source, samples["samples"])
            result = graph.prepare_study(build(source, samples), definition)
            self.assertEqual(result["designs"][0]["status"], "held")
            self.assertEqual(result["designs"][0]["matrix"], [])

    def test_optional_cohort_overlap_cannot_block_discovery_or_other_replication(self):
        source = inventory(("GSE97362", "GSE116300", "GSE218186"))
        samples = declarations(source)
        source["accessions"][2]["assay"]["platform_accessions"] = ["GPL21145"]
        discovery_rows = [
            row for row in samples["samples"] if row["dataset_accession"] == "GSE97362"
        ]
        optional_rows = [
            row for row in samples["samples"] if row["dataset_accession"] == "GSE218186"
        ]
        for discovery, optional in zip(discovery_rows, optional_rows, strict=True):
            optional.update(
                participant_id=discovery["participant_id"],
                qc_status="held",
                platform="GPL21145",
            )
        value = build(source, samples)
        definitions = {item["id"]: item for item in graph.study_definitions()["stages"]}
        discovery = graph.prepare_study(value, definitions["E2"])
        replication = graph.prepare_study(value, definitions["E3"])
        self.assertEqual(len(discovery["eligible_samples"]), 12)
        self.assertEqual(discovery["designs"][0]["status"], "ready_for_design_review")
        self.assertEqual(replication["designs"][0]["status"], "ready_for_design_review")
        self.assertEqual(replication["designs"][1]["status"], "held")
        self.assertTrue(
            all(
                "repeated_participant_requires_selection_or_model" in row["reasons"]
                for row in replication["exclusions"]
            )
        )

    def test_epic_no_sex_design_does_not_acquire_an_unplanned_sex_gate(self):
        source = inventory(("GSE218186",))
        source["accessions"][0]["assay"]["platform_accessions"] = ["GPL21145"]
        samples = declarations(source)
        for row in samples["samples"]:
            row.update(platform="GPL21145", sex=None)
        definition = {item["id"]: item for item in graph.study_definitions()["stages"]}["E3"]
        result = graph.prepare_study(build(source, samples), definition)
        self.assertEqual(result["designs"][0]["status"], "held")
        self.assertEqual(result["designs"][1]["status"], "ready_for_design_review")
        self.assertEqual(result["designs"][1]["rank"], 2)
        self.assertFalse(result["scientific_admission"])

    def test_direct_design_rejects_repeats_and_missing_covariates(self):
        rows = declarations(inventory())["samples"]
        rows[1]["participant_id"] = rows[0]["participant_id"]
        with self.assertRaisesRegex(ValueError, "repeated_participant"):
            graph.audit_design(rows, spec())
        rows[1]["participant_id"] = "unique"
        rows[1]["platform"] = None
        with self.assertRaisesRegex(ValueError, "missing design covariate"):
            graph.audit_design(rows, spec())
        result = graph.audit_design(rows[:1], spec(()))
        self.assertIn("insufficient_residual_degrees_of_freedom", result["reasons"])

    def test_design_validation_and_bound(self):
        rows = declarations(inventory())["samples"]
        for change in (
            lambda value: value.update(group_levels=["case"]),
            lambda value: value.update(covariates=["role"]),
            lambda value: value.update(min_residual_df=0),
            lambda value: value.update(contrasts=[]),
            lambda value: value["contrasts"][0]["weights"].update(case=2),
        ):
            value = spec()
            change(value)
            with self.assertRaises(ValueError):
                graph.audit_design(rows, value)
        for index, row in enumerate(rows):
            row.update(platform=str(index), batch=str(index), sex=str(index))
        with self.assertRaisesRegex(ValueError, "exceeds bound"):
            graph.audit_design(rows, spec(("platform", "batch", "sex")))

    def test_public_cli_readback_and_private_route_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve()
            source_path, out = folder / "inventory.json", folder / "graph.json"
            source_path.write_text(json.dumps(inventory()))
            arguments = ["graph", "--inventory", str(source_path), "--output", str(out)]
            with patch.object(sys, "argv", arguments):
                graph.main()
            graph.validate_graph(json.loads(out.read_text()))
            with patch.object(sys, "argv", arguments), self.assertRaises(FileExistsError):
                graph.main()
            sample_path = folder / "samples.json"
            sample_path.write_text(json.dumps(declarations(inventory())))
            arguments += ["--samples", str(sample_path)]
            with (
                patch.object(sys, "argv", arguments),
                patch.object(graph.ep, "load", wraps=graph.ep.load) as read_input,
                patch.dict(
                    os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
                ),
                self.assertRaisesRegex(ValueError, "public hosted"),
            ):
                graph.main()
            read_input.assert_not_called()
            with (
                patch.object(sys, "argv", arguments),
                patch.object(graph.ep, "load", wraps=graph.ep.load) as read_input,
                patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
                self.assertRaisesRegex(ValueError, "ignored data/silver"),
            ):
                graph.main()
            read_input.assert_not_called()


if __name__ == "__main__":
    unittest.main()
