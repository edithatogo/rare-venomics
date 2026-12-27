"""Receive the shared graph core through the public catalogue/workflow adapter."""

from __future__ import annotations

import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rare_disease_batch as batch
import rare_disease_graph as graph
from test_study_evidence_graph import edge, fixture, node

CATALOGUE = (
    graph.ROOT
    / "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-metabolights-raw.json"
)


def public_inventory():
    return json.loads(CATALOGUE.read_bytes())


def build(source=None):
    source = public_inventory() if source is None else source
    return graph.build_graph(source, inventory_sha256=graph.ep.digest(graph.ep.canonical(source)))


def entry(source, accession="GSE97362"):
    return next(row for row in source["accessions"] if row["accession"] == accession)


def rehash(value):
    value["graph_revision"] = graph.ep.digest(
        graph.ep.canonical({key: item for key, item in value.items() if key != "graph_revision"})
    )


def synthetic_cohorts():
    document, spec = fixture()
    cohort = node(document, "cohort.synthetic")
    cohort["id"] = "cohort.GSE97362"
    cohort["attrs"]["accession"] = "GSE97362"
    for link in document["links"]:
        if link["relation"] == "in_cohort":
            link["target"] = cohort["id"]
    template = copy.deepcopy(document)
    for accession, suffix in (("GSE116300", ".primary"), ("GSE218186", ".optional")):
        identities = {
            item["id"]: item["id"] + suffix
            for item in template["nodes"]
            if item["kind"] not in {"cohort", "file"}
        }
        identities["cohort.GSE97362"] = "cohort." + accession
        identities["file.synthetic"] = "file.synthetic"
        for item in template["nodes"]:
            if item["kind"] == "file":
                continue
            item = copy.deepcopy(item)
            item["id"] = identities[item["id"]]
            if item["kind"] == "cohort":
                item["attrs"]["accession"] = accession
            elif item["kind"] == "assay":
                item["attrs"]["assay_accession"] += suffix
            document["nodes"].append(item)
        for link in template["links"]:
            link = copy.deepcopy(link)
            link["source"], link["target"] = identities[link["source"]], identities[link["target"]]
            document["links"].append(link)
    spec["cohort_ids"] = ["cohort.GSE97362"]
    return document, spec


class EvidenceGraphAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public = build()
        cls.definitions = graph.study_definitions()
        cls.stages = {item["id"]: item for item in cls.definitions["stages"]}

    def test_public_envelope_uses_one_shared_graph_and_retains_all_twenty_objects(self):
        value = self.public
        checked = graph.validate_graph(value)
        self.assertEqual(value["schema_version"], 2)
        self.assertEqual(value["core_implementation"], "study_evidence_graph/v1")
        self.assertEqual(value["samples"], [])
        self.assertFalse(value["scientific_admission"])
        self.assertEqual(sum(node["kind"] == "assay" for node in checked.nodes.values()), 588)
        self.assertEqual(sum(node["kind"] == "file" for node in checked.nodes.values()), 16)
        self.assertFalse(
            any(
                node["kind"] in {"participant", "specimen", "family"}
                for node in checked.nodes.values()
            )
        )
        bindings = value["catalogue_bindings"]
        self.assertEqual(len(bindings["objects"]), 20)
        self.assertEqual(len(bindings["links"]), 13)
        self.assertEqual(len(bindings["catalogue_only"]), 7)
        self.assertTrue(all(row["status"] == "same_immutable_content" for row in bindings["links"]))
        self.assertEqual(
            {row["accession"] for row in bindings["catalogue_only"]},
            {"GSE199836", "GSE289158", "GSE289159"},
        )
        self.assertEqual(build(), value)

    def test_storage_only_successor_preserves_the_observed_public_inventory(self):
        current = public_inventory()
        previous = json.loads(CATALOGUE.with_name("reconciliation-inventory.json").read_bytes())
        rebound = {"source_revision", "source_bindings", "receiving_context"}
        self.assertEqual(
            {key: value for key, value in current.items() if key not in rebound},
            {key: value for key, value in previous.items() if key not in rebound},
        )
        current_pins = {row["path"]: row["sha256"] for row in current["source_bindings"]}
        previous_pins = {row["path"]: row["sha256"] for row in previous["source_bindings"]}
        self.assertEqual(set(current_pins), set(previous_pins))
        self.assertEqual(
            {path for path in current_pins if current_pins[path] != previous_pins[path]},
            {"research/experiments/pipeline.json"},
        )
        self.assertEqual(
            current_pins["research/experiments/pipeline.json"],
            graph.ep.digest((graph.ROOT / "research/experiments/pipeline.json").read_bytes()),
        )
        self.assertFalse(current["publication_performed"])
        self.assertFalse(current["scientific_admission"])

    def test_different_immutable_revisions_do_not_change_content_identity(self):
        source = public_inventory()
        source["hub"]["revision"] = "a" * 40
        for cohort in source["accessions"]:
            for file in cohort["files"]:
                file["hub_revision"] = "a" * 40
        value = build(source)
        for binding in value["catalogue_bindings"]["links"]:
            self.assertEqual(binding["status"], "same_immutable_content")
            self.assertNotEqual(binding["graph_hub_revision"], binding["catalogue_hub_revision"])
        self.assertNotEqual(value["graph_revision"], self.public["graph_revision"])

    def test_source_paths_verify_the_plan_and_all_eighteen_pins(self):
        paths = graph.provenance_paths()
        self.assertEqual(len(paths), 19)
        self.assertIn(graph.sources.PLAN, paths)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name in paths:
                destination = root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(graph.ROOT / name, destination)
            self.assertEqual(graph.provenance_paths(root), paths)
            changed = root / "research/experiments/source-dispositions.json"
            changed.write_bytes(changed.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "pinned evidence changed"):
                graph.provenance_paths(root)
            source = public_inventory()
            with self.assertRaisesRegex(ValueError, "pinned evidence changed"):
                graph.build_graph(
                    source,
                    inventory_sha256=graph.ep.digest(graph.ep.canonical(source)),
                    root=root,
                )
            with self.assertRaisesRegex(ValueError, "pinned evidence changed"):
                graph.validate_graph(self.public, root=root)

    def test_mutable_wrong_duplicate_and_invalid_catalogue_objects_reject(self):
        changes = (
            lambda source: source.update(schema_version=True),
            lambda source: source.update(record_type="unreviewed"),
            lambda source: source["hub"].update(revision="main"),
            lambda source: source["hub"].update(repo_id="unapproved/destination"),
            lambda source: source["accessions"].append(source["accessions"][0]),
            lambda source: entry(source)["files"].append(entry(source)["files"][0]),
            lambda source: entry(source)["files"][0].update(hub_revision="main"),
            lambda source: entry(source)["files"][0].update(size_bytes=True),
            lambda source: entry(source)["files"][0].update(path_in_repo="../outside"),
            lambda source: entry(source)["files"][0].update(accession="GSE000000"),
            lambda source: entry(source)["files"][0].update(repo_id="unapproved/example"),
        )
        for change in changes:
            with self.subTest(change=change):
                source = public_inventory()
                change(source)
                with self.assertRaises(ValueError):
                    build(source)

    def test_file_evidence_conflicts_are_local_holds_without_new_admission(self):
        mutations = (
            ("catalogue_object_bytes_differ", lambda f: f.update(sha256="f" * 64)),
            ("catalogue_object_bytes_differ", lambda f: f.update(size_bytes=f["size_bytes"] + 1)),
            ("catalogue_object_class_differs", lambda f: f.update(artifact_class="reference")),
            ("catalogue_object_rights_differ", lambda f: f.update(redistribution_basis="unknown")),
            ("catalogue_object_not_verified", lambda f: f.update(presence="missing")),
            (
                "catalogue_object_not_verified",
                lambda f: f["verification"].update(tier="not_verified", intake_action="hold"),
            ),
        )
        for reason, mutation in mutations:
            with self.subTest(reason=reason):
                source = public_inventory()
                mutation(entry(source)["files"][0])
                value = build(source)
                cohorts = value["catalogue_bindings"]["cohorts"]
                self.assertIn(reason, cohorts["GSE97362"]["reasons"])
                self.assertEqual(cohorts["GSE116300"]["status"], "verified_source_binding")
                result = graph.prepare_study(value, self.stages["E2"])
                self.assertTrue(all(reason in row["reasons"] for row in result["exclusions"]))
                self.assertEqual(result["eligible_samples"], [])

    def test_missing_optional_catalogue_files_do_not_hold_other_cohort_bindings(self):
        source = public_inventory()
        entry(source, "GSE218186")["files"] = []
        value = build(source)
        cohorts = value["catalogue_bindings"]["cohorts"]
        self.assertEqual(cohorts["GSE218186"]["reasons"], ["catalogue_object_missing"])
        self.assertEqual(cohorts["GSE97362"]["status"], "verified_source_binding")
        self.assertEqual(cohorts["GSE116300"]["status"], "verified_source_binding")

    def test_modality_platform_and_rights_conflicts_are_explicit(self):
        mutations = (
            (
                "catalogue_source_measurement_differs",
                lambda c: c["assay"].update(modality="expression"),
            ),
            (
                "catalogue_source_platform_differs",
                lambda c: c["assay"].update(platform_accessions=["GPL21145"]),
            ),
            (
                "catalogue_rights_or_access_held",
                lambda c: c["rights"].update(research_use_status="held"),
            ),
            (
                "catalogue_rights_or_access_held",
                lambda c: c["rights"].update(access_status="unknown"),
            ),
        )
        for reason, mutation in mutations:
            with self.subTest(reason=reason):
                source = public_inventory()
                mutation(entry(source))
                value = build(source)
                self.assertIn(reason, value["catalogue_bindings"]["cohorts"]["GSE97362"]["reasons"])

    def test_legacy_declarations_and_formats_do_not_gain_typed_graph_authority(self):
        retired_recruitment = {
            "samples": [
                {
                    "source_recruitment_unit_id": "invented-unit",
                    "source_recruitment_evidence_sha256": "3" * 64,
                    "source_assay_binding_status": "verified",
                    "source_assay_binding_sha256": "4" * 64,
                }
            ]
        }
        for manifest, digest in (
            ({}, None),
            (None, "a" * 64),
            ({"samples": []}, "a" * 64),
            (retired_recruitment, "a" * 64),
        ):
            with self.assertRaisesRegex(ValueError, "legacy flat sample declarations"):
                graph.build_graph(
                    public_inventory(),
                    manifest,
                    inventory_sha256="a" * 64,
                    sample_manifest_sha256=digest,
                )
        with self.assertRaisesRegex(ValueError, "recorded verifier version"):
            graph.validate_graph({"schema_version": 1})

    def test_changed_envelope_or_rehashed_typed_graph_rejects(self):
        value = copy.deepcopy(self.public)
        value["typed_graph"]["nodes"][0]["attrs"]["platform"] = "invented"
        with self.assertRaisesRegex(ValueError, "graph revision differs"):
            graph.validate_graph(value)
        rehash(value)
        with self.assertRaisesRegex(ValueError, "typed graph source projection differs"):
            graph.validate_graph(value)
        for mutation in (
            lambda v: v.update(core_implementation="another_engine"),
            lambda v: v.update(scientific_admission=True),
            lambda v: v.update(samples=[{"assay_accession": "invented-private-row"}]),
            lambda v: v["typed_graph"].update(scope="approved_private"),
        ):
            value = copy.deepcopy(self.public)
            mutation(value)
            rehash(value)
            with self.assertRaises(ValueError):
                graph.validate_graph(value)

    def test_canonical_stage_sequence_groups_all_twelve_upstream_projections(self):
        definitions = self.definitions
        self.assertEqual(
            [item["id"] for item in definitions["stages"]], list(graph.CANONICAL_STAGES)
        )
        self.assertEqual(
            {stage: len(value["projections"]) for stage, value in self.stages.items()},
            {"E0": 0, "E2": 3, "E3": 4, "E4": 2, "E5": 1, "E6": 2},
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
        self.assertFalse(definitions["sequence_provenance"]["numbered_aliases_created"])

    def test_rehashed_catalogue_join_and_retained_inventory_drift_rejects(self):
        value = copy.deepcopy(self.public)
        value["catalogue_bindings"]["objects"][0]["sha256"] = "f" * 64
        rehash(value)
        with self.assertRaisesRegex(ValueError, "catalogue bindings differ"):
            graph.validate_graph(value)
        value = copy.deepcopy(self.public)
        value["catalogue_inventory"]["accessions"][0]["files"][0]["sha256"] = "f" * 64
        rehash(value)
        with self.assertRaisesRegex(ValueError, "catalogue inventory content"):
            graph.validate_graph(value)
        value = copy.deepcopy(self.public)
        value["source_revision"] = "f" * 40
        rehash(value)
        with self.assertRaisesRegex(ValueError, "source revision differs"):
            graph.validate_graph(value)

    def test_rehashed_invented_or_revised_projection_is_not_a_canonical_definition(self):
        for mutate in (
            lambda spec: spec.update(id="E2.invented"),
            lambda spec: spec["factors"].update(sex=["f", "m"]),
        ):
            definition = copy.deepcopy(self.stages["E2"])
            mutate(definition["projections"][0])
            definition["definition_sha256"] = graph.ep.digest(
                graph.ep.canonical(
                    {k: v for k, v in definition.items() if k != "definition_sha256"}
                )
            )
            with self.assertRaisesRegex(ValueError, "differs from canonical"):
                graph.prepare_study(self.public, definition)

    def test_all_public_stages_export_empty_designs_and_complete_exclusions(self):
        expected = {"E0": 0, "E2": 235, "E3": 106, "E4": 129, "E5": 470, "E6": 125}
        for stage_id, definition in self.stages.items():
            with self.subTest(stage_id=stage_id):
                result = graph.prepare_study(self.public, definition)
                self.assertEqual(result["status"], "held")
                self.assertEqual(result["eligible_samples"], [])
                self.assertEqual(len(result["exclusions"]), expected[stage_id])
                self.assertTrue(all(row["reasons"] for row in result["exclusions"]))
                self.assertFalse(result["scientific_admission"])
                self.assertEqual(result["requires_milestones"], definition["requires_milestones"])
                for design in result["designs"]:
                    self.assertEqual(design["matrix"], [])
                    self.assertEqual(design["row_ids"], [])
                    self.assertEqual(design["eligible_sample_count"], 0)
                    projection = design["projection_id"]
                    retained = [
                        {
                            "assay_id": row["assay_id"],
                            "reasons": row["projection_reasons"][projection],
                        }
                        for row in result["exclusions"]
                        if projection in row["projection_reasons"]
                    ]
                    self.assertEqual(design["excluded_or_held_count"], len(retained))
                    spec = next(
                        spec for spec in definition["projections"] if spec["id"] == projection
                    )
                    checked = graph.validate_graph(self.public)
                    expected_projection = graph.build_design(
                        graph.project_rows(checked, spec, stage_id), spec
                    )
                    self.assertEqual(retained, expected_projection["exclusions"])
                    self.assertNotIn("eligible_rows", design)
                    self.assertNotIn("exclusions", design)
                    self.assertFalse(design["ready"])
                    self.assertEqual(design["scope"], "metadata_design_only")
                    self.assertTrue(
                        all(not contrast["estimable"] for contrast in design["contrasts"])
                    )

    def test_missing_private_levels_and_comparisons_remain_declared_unknowns(self):
        primary = self.stages["E2"]["projections"][0]
        self.assertEqual(primary["factors"]["sex"], [])
        self.assertEqual(primary["factors"]["batch"], [])
        epic = self.stages["E3"]["projections"][-1]
        self.assertNotIn("sex", epic["factors"])
        self.assertNotIn("sex", epic["required_factors"])
        for stage_id, count in (("E5", 4), ("E6", 6)):
            result = graph.prepare_study(self.public, self.stages[stage_id])
            self.assertEqual(result["requested_contrasts"], [])
            self.assertEqual(len(result["requested_comparisons"]), count)
            self.assertTrue(result["non_estimable_combinations"])

    def test_definition_and_projection_plan_tampering_rejects(self):
        definition = copy.deepcopy(self.stages["E2"])
        definition["parameters"]["cohort"] = "changed"
        with self.assertRaisesRegex(ValueError, "study definition differs"):
            graph.prepare_study(self.public, definition)
        definition = copy.deepcopy(self.stages["E2"])
        definition["source"]["projection_plan_sha256"] = "f" * 64
        definition["definition_sha256"] = graph.ep.digest(
            graph.ep.canonical({k: v for k, v in definition.items() if k != "definition_sha256"})
        )
        with self.assertRaisesRegex(ValueError, "projection plan binding differs"):
            graph.prepare_study(self.public, definition)

    def test_replication_uses_shared_repeat_detector_against_discovery(self):
        for relation, source_kind, target_kind in (
            ("measured_from", "assay", "specimen"),
            ("from_participant", "specimen", "participant"),
            ("in_family", "participant", "family"),
            ("independent_unit", "assay", "biological_unit"),
        ):
            with self.subTest(relation=relation):
                document, spec = synthetic_cohorts()
                for index in range(16):
                    edge(document, f"{source_kind}.synthetic-{index}.primary", relation)[
                        "target"
                    ] = f"{target_kind}.synthetic-{index}"
                checked = graph.core.validate_graph(document)
                target = {**spec, "cohort_ids": ["cohort.GSE116300"]}
                isolated = graph.build_design(graph.core.project_study(checked, target), target)
                self.assertTrue(isolated["ready"])
                self.assertEqual(isolated["independent_unit_count"], 16)
                rows = graph.project_rows(checked, target, "E3")
                result = graph.build_design(rows, target)
                self.assertEqual(result["eligible_rows"], [])
                self.assertTrue(
                    all(
                        any(reason.startswith("repeated_") for reason in row["reasons"])
                        for row in rows
                    )
                )

    def test_optional_overlap_never_invalidates_discovery_or_primary_replication(self):
        document, spec = synthetic_cohorts()
        for index in range(16):
            edge(document, f"specimen.synthetic-{index}.optional", "from_participant")["target"] = (
                f"participant.synthetic-{index}"
            )
        checked = graph.core.validate_graph(document)
        for stage_id, accession, expected in (
            ("E2", "GSE97362", 16),
            ("E3", "GSE116300", 16),
            ("E3", "GSE218186", 0),
        ):
            target = {**spec, "cohort_ids": ["cohort." + accession]}
            result = graph.build_design(graph.project_rows(checked, target, stage_id), target)
            self.assertEqual(result["independent_unit_count"], expected)

    def test_uncertain_link_is_not_promoted_by_the_comparison_bridge(self):
        document, spec = synthetic_cohorts()
        edge(document, "specimen.synthetic-0.primary", "from_participant")["status"] = "uncertain"
        checked = graph.core.validate_graph(document)
        target = {**spec, "cohort_ids": ["cohort.GSE116300"]}
        rows = graph.project_rows(checked, target, "E3")
        row = next(row for row in rows if row["assay_id"] == "assay.synthetic-0.primary")
        self.assertIsNone(row["participant_id"])
        self.assertIsNone(row["family_id"])
        self.assertIn("uncertain_link:from_participant", row["reasons"])
        result = graph.build_design(rows, target)
        self.assertEqual(result["independent_unit_count"], 15)

    def test_declared_recruitment_uses_shared_typed_units_without_invented_people(self):
        document, spec = synthetic_cohorts()
        document["nodes"] = [
            item
            for item in document["nodes"]
            if item["kind"] not in {"participant", "specimen", "family"}
        ]
        ids = {item["id"] for item in document["nodes"]}
        document["links"] = [
            link for link in document["links"] if link["source"] in ids and link["target"] in ids
        ]
        for item in document["nodes"]:
            if item["kind"] == "biological_unit":
                item["attrs"]["basis"] = "source_reported_distinct_recruitment"
        spec["allowed_unit_bases"] = ["source_reported_distinct_recruitment"]
        checked = graph.core.validate_graph(document)
        rows = graph.project_rows(checked, spec, "E2")
        result = graph.build_design(rows, spec)
        self.assertEqual(result["independent_unit_count"], 16)
        self.assertFalse(result["scientific_admission"])
        self.assertTrue(
            all(
                row[field] is None
                for row in rows
                for field in ("participant_id", "specimen_id", "family_id")
            )
        )
        for index in range(16):
            edge(document, f"assay.synthetic-{index}.primary", "independent_unit")["target"] = (
                f"biological_unit.synthetic-{index}"
            )
        target = {**spec, "cohort_ids": ["cohort.GSE116300"]}
        checked = graph.core.validate_graph(document)
        result = graph.build_design(graph.project_rows(checked, target, "E3"), target)
        self.assertEqual(result["independent_unit_count"], 0)

    def test_uncertain_assay_file_link_holds_despite_complete_identity(self):
        document, spec = synthetic_cohorts()
        edge(document, "assay.synthetic-0", "data_file")["status"] = "uncertain"
        checked = graph.core.validate_graph(document)
        rows = graph.project_rows(checked, spec, "E2")
        row = next(row for row in rows if row["assay_id"] == "assay.synthetic-0")
        self.assertIsNotNone(row["participant_id"])
        self.assertIn("assay_file_link_uncertain", row["reasons"])
        self.assertEqual(graph.build_design(rows, spec)["independent_unit_count"], 15)

    def test_uncertain_cohort_keeps_null_accession_and_complete_exclusion_exports(self):
        document, _ = synthetic_cohorts()
        assay = "assay.synthetic-0"
        edge(document, assay, "in_cohort")["status"] = "uncertain"
        checked = graph.core.validate_graph(document)
        with patch.object(graph, "validate_graph", return_value=checked):
            result = graph.prepare_study(self.public, self.stages["E2"])
        row = next(row for row in result["exclusions"] if row["assay_id"] == assay)
        self.assertIsNone(row["dataset_accession"])
        self.assertIn("cohort_membership_unresolved", row["reasons"])
        self.assertIn("catalogue_cohort_binding_unresolved", row["reasons"])
        self.assertEqual(len(row["projection_reasons"]), 3)
        self.assertEqual(len(result["exclusions"]), 16)
        self.assertEqual(result["eligible_samples"], [])
        self.assertFalse(result["scientific_admission"])
        self.assertTrue(all(item["independent_unit_count"] == 0 for item in result["designs"]))
        self.assertTrue(all(item["excluded_or_held_count"] == 16 for item in result["designs"]))
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            batch.retain_design(output, result)
            folder = output / "studies/E2"
            self.assertEqual(json.loads((folder / "design-report.json").read_bytes()), result)
            exclusions = (folder / "exclusions.tsv").read_text().splitlines()
            self.assertEqual(len(exclusions), 17)
            retained = next(
                line for line in exclusions if line.startswith(row["assay_accession"] + "\t")
            )
            self.assertIn("cohort_membership_unresolved", retained)
            self.assertIn("catalogue_cohort_binding_unresolved", retained)
            self.assertEqual(len((folder / "eligible-samples.tsv").read_text().splitlines()), 1)

    def test_multiple_uncertain_cohorts_never_select_an_accession_or_lose_the_assay(self):
        document, _ = synthetic_cohorts()
        assay = "assay.synthetic-0"
        membership = edge(document, assay, "in_cohort")
        membership["status"] = "uncertain"
        document["links"].append({**membership, "target": "cohort.GSE116300"})
        results = []
        for reverse in (False, True):
            candidate = copy.deepcopy(document)
            if reverse:
                candidate["links"].reverse()
            checked = graph.core.validate_graph(candidate)
            with patch.object(graph, "validate_graph", return_value=checked):
                results.append(graph.prepare_study(self.public, self.stages["E2"]))
        self.assertEqual(results[0], results[1])
        rows = [row for row in results[0]["exclusions"] if row["assay_id"] == assay]
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["dataset_accession"])
        self.assertIn("cohort_membership_unresolved", rows[0]["reasons"])
        self.assertIn("catalogue_cohort_binding_unresolved", rows[0]["reasons"])
        self.assertEqual(len(results[0]["exclusions"]), 16)
        self.assertEqual(results[0]["eligible_samples"], [])
        self.assertFalse(results[0]["scientific_admission"])
        self.assertTrue(all(item["independent_unit_count"] == 0 for item in results[0]["designs"]))

    def test_confirmed_cohort_with_uncertain_alternative_retains_only_confirmed_accession(self):
        document, _ = synthetic_cohorts()
        assay = "assay.synthetic-0"
        membership = edge(document, assay, "in_cohort")
        document["links"].append(
            {**membership, "target": "cohort.GSE116300", "status": "uncertain"}
        )
        checked = graph.core.validate_graph(document)
        with patch.object(graph, "validate_graph", return_value=checked):
            result = graph.prepare_study(self.public, self.stages["E2"])
        row = next(row for row in result["exclusions"] if row["assay_id"] == assay)
        self.assertEqual(row["dataset_accession"], "GSE97362")
        self.assertIn("cohort_membership_unresolved", row["reasons"])
        self.assertNotIn("catalogue_cohort_binding_unresolved", row["reasons"])
        self.assertEqual(len(result["exclusions"]), 16)
        self.assertEqual(result["eligible_samples"], [])
        self.assertFalse(result["scientific_admission"])

    def test_shared_design_core_rejects_disease_platform_confounding(self):
        document, spec = synthetic_cohorts()
        for item in document["nodes"]:
            if item["kind"] == "assay":
                item["attrs"]["platform"] = "P1" if item["attrs"]["disease"] == "Kabuki" else "P0"
        checked = graph.core.validate_graph(document)
        result = graph.build_design(graph.project_rows(checked, spec, "E2"), spec)
        self.assertIn("rank_deficient", result["reasons"])
        self.assertFalse(result["contrasts"][0]["estimable"])
        self.assertTrue(result["missing_combinations"])

    def test_public_adapter_rejects_an_upstream_attempt_to_admit_rows(self):
        fake = {"eligible_rows": [{"assay_id": "invented-upstream-admission"}]}
        with patch.object(graph, "build_design", return_value=fake):
            with self.assertRaisesRegex(ValueError, "public catalogue cannot admit"):
                graph.prepare_study(self.public, self.stages["E2"])

    def test_public_cli_readback_is_exclusive_and_private_legacy_route_is_guarded(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory).resolve()
            output = folder / "graph.json"
            arguments = ["graph", "--inventory", str(CATALOGUE), "--output", str(output)]
            with patch.object(sys, "argv", arguments):
                graph.main()
            graph.validate_graph(json.loads(output.read_bytes()))
            with patch.object(sys, "argv", arguments), self.assertRaises(FileExistsError):
                graph.main()
            arguments += ["--samples", str(folder / "never-read-private.json")]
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
            arguments[arguments.index("--output") + 1] = str(
                graph.ROOT / "data/silver/never-created-legacy-graph.json"
            )
            with (
                patch.object(sys, "argv", arguments),
                patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
                self.assertRaisesRegex(ValueError, "reviewed typed graph route"),
            ):
                graph.main()


if __name__ == "__main__":
    unittest.main()
