"""The public metadata receiver fails closed and preserves source observations."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import searchright_catalogue_receive as receiver

PRODUCER = "a" * 40
RECEIVER = "b" * 40


def inputs():
    policy = {
        "live_enabled": False,
        "max_records": 10,
        "max_pages": 2,
        "timeout_seconds": 10,
        "total_timeout_seconds": 30,
        "max_retries": 0,
        "min_interval_ms": 0,
        "retry_base_delay_ms": None,
        "retry_max_delay_ms": None,
        "max_response_bytes": 1048576,
        "replay_enabled": False,
        "cache_write_enabled": False,
    }
    collection = {
        "schema_version": "org.searchright.dataset-collection-manifest.v1",
        "collection_id": "bounded-methylation-discovery",
        "profile_id": "biomedical-datasets-v1",
        "requests": [],
        "policy": policy,
    }
    export = {
        "schema_version": receiver.SCHEMA,
        "collection_id": collection["collection_id"],
        "profile_id": collection["profile_id"],
        "producer_revision": PRODUCER,
        "generated_at": "2026-12-18T00:00:00Z",
        "scientific_admission": False,
        "sources": [],
        "records": [],
    }
    for index, provider in enumerate(("geo", "omicsdi", "datacite")):
        request_id = f"{provider}-methylation"
        declaration = {
            "request_id": request_id,
            "provider_id": provider,
            "source_label": provider,
            "native_query": "methylation",
            "page_size": 2,
        }
        collection["requests"].append(declaration)
        strategy = {
            "schema_version": "org.searchright.compiled-strategy.v1",
            "strategy_id": request_id,
            "dialect": {"custom": f"{provider}.native"},
            "query": declaration["native_query"],
            "warnings": [
                {
                    "code": "native_query_passthrough",
                    "message": "Unchanged native query; no cross-source equivalence.",
                    "review_required": False,
                }
            ],
            "fidelity": "exact",
            "review_required": False,
            "loss_codes": [],
            "compilation_hash": "c" * 64,
            "compiler_version": "dataset-native-v1",
        }
        request = {
            "review_id": collection["profile_id"],
            "run_id": collection["collection_id"],
            "strategy": strategy,
            "cursor": None,
            "page_size": declaration["page_size"],
            "policy": copy.deepcopy(policy),
        }
        receipt = {
            "schema_version": "org.searchright.source-receipt.v1",
            "receipt_id": f"receipt-{index}",
            "review_id": collection["profile_id"],
            "run_id": collection["collection_id"],
            "provider_id": provider,
            "source_label": provider,
            "strategy_id": request_id,
            "query_hash": "d" * 64,
            "executed_at": export["generated_at"],
            "records_retrieved": 1,
            "pages_retrieved": 1,
            "execution_mode": "fixture",
            "endpoint": None,
            "policy": copy.deepcopy(policy),
            "provider_version": "dataset-v1",
            "compiler_version": "dataset-native-v1",
            "result_digest": "e" * 64,
            "cache_hits": 0,
            "cache_writes": 0,
            "warnings": [],
        }
        export["sources"].append(
            {
                **{key: value for key, value in declaration.items() if key != "page_size"},
                "request": request,
                "status": "complete",
                "receipt": receipt,
                "error_code": None,
            }
        )
        accession = ("GSE12345", "PXD012345", "10.1234/methylation")[index]
        namespace = ("geo", "pride", "datacite")[index]
        record = {
            "schema_version": "org.searchright.bibliographic-record.v1",
            "record_id": f"record-{index}",
            "source_receipt_id": receipt["receipt_id"],
            "native_id": accession,
            "kind": "dataset",
            "identifiers": {
                "doi": accession if index == 2 else None,
                "pmid": None,
                "pmcid": None,
                "trial_registration": None,
                "openalex": None,
                "isbn": None,
                "other": {f"{provider}:{namespace}": accession},
            },
            "title": "Methylation study metadata",
            "abstract_text": None,
            "authors": [],
            "container_title": None,
            "publication_year": None,
            "publication_date": None,
            "languages": [],
            "subjects": [],
            "urls": [],
            "provider_metadata": {
                "source": namespace,
                "accession": accession,
                "taxonomy_ids": ["9606"] if index == 1 else [],
                "rights_status": "unverified",
                "file_availability": "unverified",
                "related_identifiers": [
                    {"relation_type": "References", "identifier_type": "PMID", "identifier": "123"}
                ],
            },
        }
        if index == 0:
            record["provider_metadata"].update(
                organism_label="Homo sapiens",
                entry_type="GSE",
                assay_type="Methylation profiling by array",
                reported_platform_ids="GPL13534",
                reported_sample_count=20,
                sample_count_unit="source_samples",
                source_query_translation="methylation[All Fields]",
            )
        if index == 2:
            record["provider_metadata"]["version"] = "2"
        export["records"].append(record)
    profile = {
        "schema_version": 1,
        "profile_id": "human-methylation-candidates",
        "collection_profile_id": collection["profile_id"],
        "collection_manifest": receiver.COLLECTION_PATH,
        "producer_revision": PRODUCER,
        "taxonomy_ids": ["9606"],
        "organism_labels": ["Homo sapiens"],
        "terms_any": ["methylation", "EPIC"],
        "exclude_terms": [],
        "exclude_accessions": [],
    }
    return collection, export, profile


class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.collection, self.export, self.profile = inputs()
        self.export_path = self.root / "export.json"
        self.profile_path = self.root / "profile.json"
        self.collection_path = self.root / receiver.COLLECTION_PATH
        self.collection_path.parent.mkdir(parents=True)
        self.output = self.root / "snapshot"

    def write_inputs(self):
        for path, data in (
            (self.export_path, self.export),
            (self.profile_path, self.profile),
            (self.collection_path, self.collection),
        ):
            path.write_bytes(receiver.canonical(data) + b"\n")
        return receiver.digest(self.export_path.read_bytes())

    def receive(self, **overrides):
        arguments = {
            "export_path": self.export_path,
            "export_sha256": self.write_inputs(),
            "producer_revision": PRODUCER,
            "profile_path": self.profile_path,
            "source_revision": RECEIVER,
            "output_dir": self.output,
            "repository_root": self.root,
        }
        arguments.update(overrides)
        return receiver.receive(**arguments)

    def rows(self):
        return [
            json.loads(line) for line in (self.output / "catalogue.jsonl").read_text().splitlines()
        ]

    def test_receives_complete_sources_and_archives_exact_replay_inputs(self):
        receipt = self.receive()
        self.assertEqual(receipt["status"], "received")
        self.assertEqual(receipt["selection_counts"], {"candidate": 2, "held": 1, "excluded": 0})
        self.assertIsNone(receipt["independent_participant_count"])
        for field in ("scientific_admission", "payload_acquisition", "publication"):
            self.assertIs(receipt[field], False)
        geo = self.rows()[0]
        self.assertEqual(geo["taxonomy_ids"], [])
        self.assertEqual(geo["source_metadata"]["organism_label"], "Homo sapiens")
        self.assertEqual(geo["source_metadata"]["reported_sample_count"], 20)
        self.assertEqual(geo["source_metadata"]["sample_count_unit"], "source_samples")
        accessions = json.loads((self.output / "accessions.json").read_text())
        self.assertEqual(accessions["geo"], ["GSE12345"])
        self.assertEqual(accessions["pride"], ["PXD012345"])
        for source, target in (
            (self.export_path, "source-export.json"),
            (self.profile_path, "filter-profile.json"),
            (self.collection_path, "collection-profile.json"),
        ):
            self.assertEqual(source.read_bytes(), (self.output / target).read_bytes())
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(
            [row["source_path"] for row in manifest["objects"]], list(receiver.OUTPUTS)
        )
        self.assertEqual(manifest["repo_id"], "edithatogo/rare-omics-atlas")
        self.assertLessEqual(len(manifest["release_id"]), 64)
        for row in manifest["objects"]:
            raw = (self.output / row["source_path"]).read_bytes()
            self.assertEqual(row["sha256"], receiver.digest(raw))
            self.assertEqual(row["size_bytes"], len(raw))
            self.assertIn(receipt["snapshot_id"], row["path_in_repo"])
        self.assertEqual(self.receive(), receipt)

    def test_legacy_relationship_projection_retains_exact_catalogue_bytes(self):
        self.receive()
        expected = {
            "record_id": "record-2",
            "source_receipt_id": "receipt-2",
            "request_id": "datacite-methylation",
            "provider_id": "datacite",
            "native_id": "10.1234/methylation",
            "kind": "dataset",
            "source": "datacite",
            "accession": "10.1234/methylation",
            "title": "Methylation study metadata",
            "subjects": [],
            "assay_labels": [],
            "taxonomy_ids": [],
            "urls": [],
            "related_identifiers": [
                {"relation_type": "References", "identifier_type": "PMID", "identifier": "123"}
            ],
            "source_metadata": {},
            "version": "2",
            "relationship_status": "source_reported_unverified",
            "rights_status": "unverified",
            "file_availability": "unverified",
            "selection": "held",
            "reasons": ["taxonomy_unreported"],
            "matched_terms": ["methylation"],
            "scientific_admission": False,
        }
        raw = (self.output / "catalogue.jsonl").read_bytes().splitlines(keepends=True)[2]
        self.assertEqual(raw, receiver.canonical(expected) + b"\n")

    def test_bounded_relationship_projection_preserves_markers_order_and_discovery(self):
        for total in (0, 1, 128, 129):
            with self.subTest(total=total):
                self.collection, self.export, self.profile = inputs()
                self.profile.update(taxonomy_ids=[], organism_labels=[])
                retained = min(total, 128)
                relations = [
                    {
                        "relation_type": "IsSupplementTo",
                        "identifier_type": "URL",
                        "identifier": f"https://example.org/GSE{index + 1}",
                    }
                    for index in range(retained)
                ]
                self.export["records"][2]["provider_metadata"].update(
                    related_identifiers=relations,
                    related_identifiers_total=total,
                    related_identifiers_truncated=total > retained,
                )
                self.output = self.root / f"relationships-{total}"
                receipt = self.receive()
                row = self.rows()[2]
                self.assertEqual(row["related_identifiers"], relations)
                self.assertEqual(
                    row["source_metadata"],
                    {
                        "related_identifiers_total": total,
                        "related_identifiers_truncated": total > retained,
                    },
                )
                self.assertEqual(
                    row["relationship_status"],
                    "source_reported_incomplete_unverified"
                    if total > retained
                    else "source_reported_unverified",
                )
                self.assertEqual(row["selection"], "candidate")
                self.assertEqual(row["reasons"], [])
                self.assertIs(row["scientific_admission"], False)
                self.assertEqual(
                    receipt["source_counts"], {"complete": 3, "partial": 0, "failed": 0}
                )
                self.assertIs(receipt["payload_acquisition"], False)
                accessions = json.loads((self.output / "accessions.json").read_bytes())
                self.assertEqual(accessions["geo"], ["GSE12345"])
                self.assertEqual(accessions["pride"], ["PXD012345"])
                self.assertEqual(
                    (self.output / "source-export.json").read_bytes(),
                    self.export_path.read_bytes(),
                )
                self.assertEqual(self.receive(), receipt)

    def test_rejects_invalid_relationship_projection_markers(self):
        cases = [
            {"related_identifiers_total": 1},
            {"related_identifiers_truncated": False},
            {"related_identifiers_total": -1, "related_identifiers_truncated": False},
            {"related_identifiers_total": True, "related_identifiers_truncated": False},
            {"related_identifiers_total": False, "related_identifiers_truncated": False},
            {"related_identifiers_total": "1", "related_identifiers_truncated": False},
            {"related_identifiers_total": 1.0, "related_identifiers_truncated": False},
            {"related_identifiers_total": None, "related_identifiers_truncated": False},
            {"related_identifiers_total": 2**64, "related_identifiers_truncated": True},
            {"related_identifiers_total": 1, "related_identifiers_truncated": "false"},
            {"related_identifiers_total": 1, "related_identifiers_truncated": 0},
            {"related_identifiers_total": 1, "related_identifiers_truncated": None},
            {"related_identifiers_total": 0, "related_identifiers_truncated": False},
            {"related_identifiers_total": 2, "related_identifiers_truncated": False},
            {"related_identifiers_total": 129, "related_identifiers_truncated": True},
            {"related_identifiers_total": 1, "related_identifiers_truncated": True},
        ]
        for index, markers in enumerate(cases):
            with self.subTest(case=index):
                self.collection, self.export, self.profile = inputs()
                self.export["records"][2]["provider_metadata"].update(markers)
                with self.assertRaises(ValueError):
                    self.receive()
                self.assertFalse(self.output.exists())

        for retained, total, truncated in (
            (128, 129, False),
            (128, 128, True),
            (129, 129, False),
        ):
            with self.subTest(retained=retained, total=total, truncated=truncated):
                self.collection, self.export, self.profile = inputs()
                metadata = self.export["records"][2]["provider_metadata"]
                metadata.update(
                    related_identifiers=metadata["related_identifiers"] * retained,
                    related_identifiers_total=total,
                    related_identifiers_truncated=truncated,
                )
                with self.assertRaises(ValueError):
                    self.receive()
                self.assertFalse(self.output.exists())

        self.collection, self.export, self.profile = inputs()
        metadata = self.export["records"][2]["provider_metadata"]
        metadata.pop("related_identifiers")
        metadata.update(related_identifiers_total=0, related_identifiers_truncated=False)
        with self.assertRaises(ValueError):
            self.receive()
        self.assertFalse(self.output.exists())

    def test_relationship_projection_markers_reject_other_providers(self):
        for index in (0, 1):
            with self.subTest(provider=index):
                self.collection, self.export, self.profile = inputs()
                self.export["records"][index]["provider_metadata"].update(
                    related_identifiers_total=1,
                    related_identifiers_truncated=False,
                )
                with self.assertRaisesRegex(ValueError, "require DataCite"):
                    self.receive()
                self.assertFalse(self.output.exists())

    def test_same_dataset_observations_survive_without_claiming_independence(self):
        repeated = copy.deepcopy(self.export["records"][0])
        repeated["source_receipt_id"] = "receipt-1"
        self.export["records"][1] = repeated
        receipt = self.receive()
        self.assertEqual(receipt["observation_count"], 3)
        self.assertEqual(receipt["distinct_source_accessions"], 2)
        self.assertEqual(len(self.rows()), 3)

    def test_partial_and_failed_sources_do_not_erase_unrelated_success(self):
        self.export["sources"][1]["status"] = "partial"
        self.export["sources"][1]["receipt"]["warnings"] = ["record_budget_reached"]
        self.export["sources"][2].update(status="failed", receipt=None, error_code="timeout")
        self.export["records"].pop()
        receipt = self.receive()
        self.assertEqual(receipt["status"], "received_with_source_holds")
        self.assertEqual(receipt["source_counts"], {"complete": 1, "partial": 1, "failed": 1})
        self.assertEqual(receipt["selection_counts"], {"candidate": 1, "held": 1, "excluded": 0})
        self.assertIn("source_incomplete", self.rows()[1]["reasons"])

    def test_all_failed_exports_preserve_failure_metadata_and_empty_catalogue(self):
        for source in self.export["sources"]:
            source.update(status="failed", receipt=None, error_code="invalid_response")
        self.export["records"] = []
        receipt = self.receive()
        self.assertEqual(receipt["status"], "received_with_source_holds")
        self.assertEqual(receipt["observation_count"], 0)
        self.assertEqual((self.output / "catalogue.jsonl").read_bytes(), b"")

    def test_explicit_exclusions_and_unknown_taxonomy_remain_separate(self):
        self.profile["exclude_accessions"] = ["GSE12345"]
        self.profile["exclude_terms"] = ["mouse"]
        self.export["records"][0]["kind"] = {"other": "geo_non_series"}
        self.export["records"][1]["title"] = "Mouse transcriptome"
        self.export["records"][1]["provider_metadata"]["taxonomy_ids"] = ["10090"]
        self.receive()
        first, second, third = self.rows()
        self.assertEqual(first["reasons"], ["not_a_dataset_record", "excluded_accession"])
        self.assertEqual(
            second["reasons"],
            [
                "required_text_not_found",
                "excluded_text_found",
                "taxonomy_outside_profile",
            ],
        )
        self.assertEqual(third["reasons"], ["taxonomy_unreported"])

    def test_unrestricted_profile_and_native_namespace_boundaries(self):
        self.profile.update(taxonomy_ids=[], organism_labels=[], terms_any=[])
        self.export["records"][2]["provider_metadata"]["related_identifiers"] = [
            {"relation_type": "IsSupplementTo", "identifier_type": "URL", "identifier": "GSE99999"}
        ]
        self.export["records"][1]["provider_metadata"]["accession"] = "bad-accession"
        self.export["records"][1]["native_id"] = "bad-accession"
        receipt = self.receive()
        self.assertEqual(receipt["selection_counts"]["candidate"], 3)
        accessions = json.loads((self.output / "accessions.json").read_text())
        self.assertEqual(accessions["geo"], ["GSE12345"])
        self.assertEqual(accessions["pride"], [])
        self.assertEqual(self.rows()[2]["related_identifiers"][0]["identifier"], "GSE99999")

    def test_conflicting_taxonomy_assertions_hold_candidate(self):
        self.export["records"][0]["provider_metadata"]["taxonomy_ids"] = ["10090"]
        self.receive()
        self.assertEqual(self.rows()[0]["selection"], "held")
        self.assertEqual(self.rows()[0]["reasons"], ["taxonomy_assertions_disagree"])

    def test_literal_source_assay_labels_can_supply_filter_text(self):
        self.export["records"][0]["title"] = "An uninformative study title"
        declared = ["Methylation profiling by array", "Methylation profiling by array"]
        self.export["records"][0]["provider_metadata"]["assay_labels"] = declared
        self.receive()
        row = self.rows()[0]
        self.assertEqual(row["selection"], "candidate")
        self.assertEqual(row["assay_labels"], declared)
        self.assertIs(row["scientific_admission"], False)
        self.assertEqual(row["file_availability"], "unverified")

    def test_declared_geo_assay_type_is_searchable_without_label_array(self):
        self.export["records"][0]["title"] = "An uninformative study title"
        self.receive()
        row = self.rows()[0]
        self.assertEqual(row["selection"], "candidate")
        self.assertEqual(row["assay_labels"], [])
        self.assertEqual(row["source_metadata"]["assay_type"], "Methylation profiling by array")

    def test_changed_filter_source_or_export_changes_snapshot_identity(self):
        original = self.receive()
        self.profile["exclude_accessions"] = ["GSE12345"]
        filtered = self.receive(output_dir=self.root / "changed-filter")
        self.assertNotEqual(original["snapshot_id"], filtered["snapshot_id"])
        revised = self.receive(source_revision="f" * 40, output_dir=self.root / "changed-source")
        self.assertNotEqual(revised["snapshot_id"], filtered["snapshot_id"])

    def test_rejects_altered_or_extended_existing_snapshot(self):
        self.receive()
        target = self.output / "receipt.json"
        raw = target.read_bytes()
        target.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "existing snapshot differs"):
            self.receive()
        target.write_bytes(raw)
        (self.output / "extra").touch()
        with self.assertRaisesRegex(ValueError, "output inventory differs"):
            self.receive()

    def test_rejects_linked_inputs_and_outputs(self):
        self.write_inputs()
        linked = self.root / "linked.json"
        linked.symlink_to(self.export_path)
        with self.assertRaisesRegex(ValueError, "invalid JSON file"):
            self.receive(export_path=linked)
        linked_dir = self.root / "linked-dir"
        linked_dir.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "linked or aliased output directory"):
            self.receive(output_dir=linked_dir / "snapshot")
        self.receive()
        archived = self.output / "source-export.json"
        archived.unlink()
        archived.symlink_to(self.export_path)
        with self.assertRaisesRegex(ValueError, "existing snapshot differs"):
            self.receive()

    def test_cli_success_and_rejection_report_actual_outcomes(self):
        checksum = self.write_inputs()
        args = [
            "--export",
            str(self.export_path),
            "--export-sha256",
            checksum,
            "--producer-revision",
            PRODUCER,
            "--profile",
            str(self.profile_path),
            "--source-revision",
            RECEIVER,
            "--output-dir",
            str(self.output),
        ]
        with (
            mock.patch.object(receiver, "ROOT", self.root),
            contextlib.redirect_stdout(io.StringIO()) as log,
        ):
            self.assertEqual(receiver.main(args), 0)
            self.assertEqual(json.loads(log.getvalue())["status"], "received")
        args[3] = "f" * 64
        with contextlib.redirect_stdout(io.StringIO()) as log:
            self.assertEqual(receiver.main(args), 2)
            self.assertEqual(json.loads(log.getvalue())["status"], "rejected")

    def test_rejects_changed_integrity_pins(self):
        for override in (
            {"export_sha256": "f" * 64},
            {"producer_revision": "f" * 40},
            {"source_revision": "main"},
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.receive(**override)

    def test_export_budget_increases_without_loosening_shared_default(self):
        self.write_inputs()
        raw = self.export_path.read_bytes() + b" " * (4 * 1024 * 1024)
        self.export_path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "JSON exceeds size limit"):
            receiver.load(self.export_path)
        for invalid in (0, -1, True, receiver.MAX_EXPORT + 1):
            with (
                self.subTest(budget=invalid),
                self.assertRaisesRegex(ValueError, "invalid JSON budget"),
            ):
                receiver.load(self.export_path, max_bytes=invalid)
        received = receiver.receive(
            self.export_path,
            receiver.digest(raw),
            PRODUCER,
            self.profile_path,
            RECEIVER,
            self.output,
            repository_root=self.root,
        )
        self.assertEqual(received["observation_count"], 3)
        self.assertEqual((self.output / "source-export.json").read_bytes(), raw)

    def test_rejects_malformed_or_unreviewed_export(self):
        mutations = [
            lambda e, p, c: e.update(scientific_admission=True),
            lambda e, p, c: e.update(profile_id="other"),
            lambda e, p, c: e.update(collection_id="other"),
            lambda e, p, c: e.update(raw_response={"unexpected": "not public"}),
            lambda e, p, c: e.update(generated_at="2026-12-18T00:00:00"),
            lambda e, p, c: e["sources"].pop(),
            lambda e, p, c: e["sources"].append(copy.deepcopy(e["sources"][0])),
            lambda e, p, c: e["sources"][1].update(request_id=e["sources"][0]["request_id"]),
            lambda e, p, c: e["sources"][0].update(native_query="unreviewed query"),
            lambda e, p, c: e["sources"][0]["request"]["policy"].update(max_pages=999),
            lambda e, p, c: e["sources"][0]["request"].update(cursor="unexpected"),
            lambda e, p, c: e["sources"][0]["request"]["strategy"].update(review_required=True),
            lambda e, p, c: e["sources"][0]["request"]["strategy"]["warnings"][0].update(
                review_required=True
            ),
            lambda e, p, c: e["sources"][0].update(status="unknown"),
            lambda e, p, c: e["sources"][0].update(error_code="not a stable code"),
            lambda e, p, c: e["sources"][0].update(status="failed", receipt=None),
            lambda e, p, c: e["sources"][0].update(status="partial", error_code="invalid"),
            lambda e, p, c: e["sources"][0]["receipt"].update(provider_id="other"),
            lambda e, p, c: e["sources"][0]["receipt"].update(endpoint={"unexpected": "value"}),
            lambda e, p, c: e["sources"][0]["receipt"].update(
                provider_version={"unexpected": "value"}
            ),
            lambda e, p, c: e["sources"][1]["receipt"].update(receipt_id="receipt-0"),
            lambda e, p, c: e["sources"][0]["receipt"].update(records_retrieved=True),
            lambda e, p, c: e["sources"][0]["receipt"].update(records_retrieved=2),
            lambda e, p, c: e["records"].append(copy.deepcopy(e["records"][0])),
            lambda e, p, c: e["records"][0].update(source_receipt_id="missing"),
            lambda e, p, c: e["records"][0].update(schema_version="future"),
            lambda e, p, c: e["records"][0].update(abstract_text="not exported"),
            lambda e, p, c: e["records"][0]["identifiers"].update(pmid="123"),
            lambda e, p, c: e["records"][0].update(kind="article"),
            lambda e, p, c: e["records"][0].update(native_id="different"),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(source="datacite"),
            lambda e, p, c: e["records"][2]["identifiers"].update(doi="different"),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(contact="not public"),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(assay_labels="methylation"),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(
                taxonomy_ids=["9606", "9606"]
            ),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(
                taxonomy_ids=["Homo sapiens"]
            ),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(rights_status="cleared"),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(reported_sample_count=-1),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(
                sample_count_unit="participants"
            ),
            lambda e, p, c: e["records"][0]["provider_metadata"].pop("reported_sample_count"),
            lambda e, p, c: e["records"][0]["provider_metadata"].update(
                organism_label="bad\x00text"
            ),
            lambda e, p, c: e["records"][0].update(title=""),
            lambda e, p, c: p.update(schema_version=True),
            lambda e, p, c: p.update(collection_manifest="other.json"),
            lambda e, p, c: p.update(producer_revision="f" * 40),
            lambda e, p, c: p.update(taxonomy_ids=["human"]),
            lambda e, p, c: c["requests"].append(copy.deepcopy(c["requests"][0])),
        ]
        for index, mutate in enumerate(mutations):
            self.collection, self.export, self.profile = inputs()
            mutate(self.export, self.profile, self.collection)
            with self.subTest(case=index), self.assertRaises((ValueError, KeyError, TypeError)):
                self.receive()
            self.assertFalse(self.output.exists(), "invalid input must not create an archive")


class ReviewedRegistrationReferenceTests(unittest.TestCase):
    """RV-A1: invented identity-only fixtures; no acquisition or publication."""

    def setUp(self):
        self.url = "https://example.invalid/datasets/rare-disease-reference"
        self.reviewed = {
            "provider_id": "geo",
            "accession": "GSE12345",
            "version": "reviewed-edition-1",
            "source_url": self.url,
            "aliases": ["reviewed-alias"],
        }
        self.disposition = {
            "accession": "GSE12345",
            "source_url": self.url,
            "rights_registry_pointer": "/datasets/0",
            "originals": {
                "selection": "registered_publish",
                "release_id": "invented-reference",
                "reason": "Invented reviewed selection",
            },
        }
        self.registration = {
            "id": "invented-reference",
            "manifest": "research/releases/invented-reference/manifest.json",
            "manifest_sha256": "c" * 64,
            "mode": "publish",
            "consumer_stages": [],
        }
        self.observation = {
            "source": "geo",
            "accession": "GSE12345",
            "version": "reviewed-edition-1",
            "source_receipt_id": "invented-receipt",
            "record_id": "invented-observation",
            "selection": "candidate",
            "rights_status": "unverified",
            "file_availability": "unverified",
            "scientific_admission": False,
        }

    def resolve(self, reference):
        return receiver.resolve_registration_reference(
            reference, self.reviewed, self.disposition, self.registration
        )

    def test_three_reference_origins_resolve_same_existing_registration(self):
        references = [
            {"kind": "accession", "value": "GSE12345"},
            {"kind": "provider_url", "value": self.url},
            {"kind": "searchright", "observation": self.observation},
        ]
        results = [self.resolve(reference) for reference in references]
        for result in results:
            self.assertEqual(result["decision"], "existing_registration")
            self.assertEqual(result["registration"], self.registration)
            self.assertEqual(result["provider_revision"], "reviewed-edition-1")
            self.assertEqual(result["aliases"], ["reviewed-alias"])
            self.assertEqual(result["rights_registry_pointer"], "/datasets/0")
            self.assertFalse(result["acquisition_authorised"])
            self.assertFalse(result["scientific_admission"])
        self.assertEqual(
            results[2]["observation_identity"],
            ["invented-receipt", "invented-observation"],
        )

    def test_unreviewed_url_is_held_not_used_as_a_source(self):
        result = self.resolve({"kind": "provider_url", "value": "https://example.invalid/other"})
        self.assertEqual(result["decision"], "held")
        self.assertIsNone(result["registration"])
        self.assertFalse(result["acquisition_authorised"])

    def test_incomplete_or_different_revision_observation_stays_held(self):
        for change in (
            {"selection": "held"},
            {"selection": "excluded"},
            {"version": None},
            {"version": "different-edition"},
        ):
            with self.subTest(change=change):
                observation = {**self.observation, **change}
                result = self.resolve({"kind": "searchright", "observation": observation})
                self.assertEqual(result["decision"], "held")
                self.assertIsNone(result["registration"])
                self.assertFalse(result["acquisition_authorised"])
                self.assertFalse(result["scientific_admission"])

    def test_held_source_disposition_cannot_supply_manifest_registration(self):
        self.disposition["originals"] = {
            "selection": "rights_hold",
            "reason": "Invented unresolved redistribution",
        }
        result = self.resolve({"kind": "accession", "value": "GSE12345"})
        self.assertEqual(result["decision"], "held")
        self.assertIsNone(result["registration"])
        self.assertEqual(result["rights_registry_pointer"], "/datasets/0")
        self.assertFalse(result["acquisition_authorised"])

    def test_reviewed_alias_resolves_without_second_registration(self):
        result = self.resolve({"kind": "accession", "value": "reviewed-alias"})
        self.assertEqual(result["decision"], "existing_registration")
        self.assertEqual(result["registration"], self.registration)

    def test_mismatched_source_or_review_identity_stays_held(self):
        for change in (
            {"source": "other"},
            {"accession": "GSE54321"},
            {"rights_status": "cleared"},
            {"file_availability": "verified"},
            {"scientific_admission": True},
            {"source_receipt_id": ""},
            {"record_id": None},
        ):
            with self.subTest(change=change):
                result = self.resolve(
                    {"kind": "searchright", "observation": {**self.observation, **change}}
                )
                self.assertEqual(result["decision"], "held")
                self.assertIsNone(result["registration"])
        for reference in (
            {"kind": "unknown", "value": "GSE12345"},
            {"kind": "accession", "value": "GSE54321"},
        ):
            with self.subTest(reference=reference):
                self.assertEqual(self.resolve(reference)["decision"], "held")

    def test_mismatched_disposition_or_registration_stays_held(self):
        for row, change in (
            (self.disposition, {"accession": "GSE54321"}),
            (self.disposition, {"source_url": "https://example.invalid/other"}),
            (self.disposition, {"rights_registry_pointer": None}),
            (self.disposition, {"rights_registry_pointer": "invalid"}),
            (self.registration, {"id": "other"}),
            (self.registration, {"mode": "reuse"}),
            (self.registration, {"manifest_sha256": "not a digest"}),
            (self.reviewed, {"version": None}),
            (self.reviewed, {"revision_kind": "unknown"}),
        ):
            with self.subTest(change=change):
                saved = dict(row)
                try:
                    row.update(change)
                    result = self.resolve({"kind": "accession", "value": "GSE12345"})
                    self.assertEqual(result["decision"], "held")
                    self.assertIsNone(result["registration"])
                finally:
                    row.clear()
                    row.update(saved)


class ExistingRareDiseaseRegistrationCanaryTests(unittest.TestCase):
    """Use only previously reviewed public metadata and exact registered manifest pins."""

    ACCESSION = "GSE191274"
    URL = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE191274"
    EVIDENCE_SHA256 = "e73c8276d51dd65ad5cc31dd1e8665b230a4768d53c6edcdec053a604f534060"

    def resolve(self, reference, evidence_sha256=EVIDENCE_SHA256):
        return receiver.resolve_registered_rare_disease_reference(
            reference,
            self.ACCESSION,
            evidence_sha256,
            repository_root=receiver.ROOT,
        )

    def test_real_reviewed_accession_and_url_reuse_existing_manifest(self):
        by_accession = self.resolve({"kind": "accession", "value": self.ACCESSION})
        by_url = self.resolve({"kind": "provider_url", "value": self.URL})
        for result in (by_accession, by_url):
            self.assertEqual(result["decision"], "existing_registration")
            self.assertEqual(result["provider_revision"], "Jun 28 2022")
            self.assertEqual(result["provider_revision_kind"], "source_last_update_date")
            self.assertEqual(result["rights_registry_pointer"], "/datasets/5")
            self.assertEqual(
                result["registration"]["id"], "2026-12-10-rare-disease-processed-originals"
            )
            self.assertEqual(
                result["registration"]["manifest_sha256"],
                "e73e7f922cdaad478531cbc2f75a6910ea2aa5e83302d45f0a31110b17d72540",
            )
            self.assertEqual(result["file_selection"][0]["size_bytes"], 4175499)
            self.assertEqual(
                result["file_selection"][0]["sha256"],
                "932a632462eb9eb1b68c3e072f3f51165a760396f7c03996751e0cae1c042caf",
            )
            self.assertEqual(len(result["file_selection"]), 1)
            self.assertFalse(result["acquisition_authorised"])
            self.assertFalse(result["scientific_admission"])
        self.assertEqual(by_accession["registration"], by_url["registration"])
        self.assertEqual(by_accession["file_selection"], by_url["file_selection"])

    def test_unmatched_reference_has_no_manifest_or_file_selection(self):
        result = self.resolve({"kind": "provider_url", "value": "https://example.invalid"})
        self.assertEqual(result["decision"], "held")
        self.assertIsNone(result["registration"])
        self.assertEqual(result["file_selection"], [])

    def test_changed_review_evidence_does_not_resolve(self):
        with self.assertRaises(ValueError):
            self.resolve({"kind": "accession", "value": self.ACCESSION}, "f" * 64)

    def test_invented_searchright_observation_matches_only_reviewed_source_edition(self):
        observation = {
            "source": "geo",
            "accession": self.ACCESSION,
            "version": None,
            "source_metadata": {"metadata_updated_at": "Jun 28 2022"},
            "source_receipt_id": "invented-source-receipt",
            "record_id": "invented-observation",
            "selection": "candidate",
            "rights_status": "unverified",
            "file_availability": "unverified",
            "scientific_admission": False,
        }
        result = self.resolve({"kind": "searchright", "observation": observation})
        manual = self.resolve({"kind": "accession", "value": self.ACCESSION})
        self.assertEqual(result["canonical_identity"], manual["canonical_identity"])
        self.assertEqual(result["registration"], manual["registration"])
        self.assertEqual(result["file_selection"], manual["file_selection"])
        observation["source_metadata"] = {"metadata_updated_at": "different edition"}
        held = self.resolve({"kind": "searchright", "observation": observation})
        self.assertEqual(held["decision"], "held")
        self.assertIsNone(held["registration"])
        self.assertEqual(held["file_selection"], [])

    def test_run_rv_a1_canary_returns_and_writes_deterministic_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "nested" / "rv-a1-canary-receipt.json"
            direct = receiver.run_rv_a1_canary(RECEIVER)
            written = receiver.run_rv_a1_canary(RECEIVER, output_path=output)
            self.assertEqual(direct, written)
            self.assertEqual(output.read_bytes(), receiver.canonical(written) + b"\n")
            self.assertEqual(written["schema_version"], 1)
            self.assertEqual(written["record_type"], "rv_a1_canary_receipt")
            self.assertEqual(written["status"], "rv_a1_canary_verified")
            self.assertEqual(written["source_revision"], RECEIVER)
            self.assertEqual(written["accession"], self.ACCESSION)
            self.assertEqual(written["provider_url"], self.URL)
            self.assertEqual(written["evidence_sha256"], self.EVIDENCE_SHA256)
            self.assertEqual(written["rights_registry_pointer"], "/datasets/5")
            self.assertEqual(
                written["registration_id"], "2026-12-10-rare-disease-processed-originals"
            )
            self.assertEqual(
                written["manifest_sha256"],
                "e73e7f922cdaad478531cbc2f75a6910ea2aa5e83302d45f0a31110b17d72540",
            )
            self.assertEqual(written["selected_file_bytes"], 4175499)
            self.assertEqual(
                written["selected_file_sha256"],
                "932a632462eb9eb1b68c3e072f3f51165a760396f7c03996751e0cae1c042caf",
            )
            self.assertIn("synthetic", written["synthetic_fixture_note"].casefold())
            self.assertIn(
                "not newly received producer observation",
                written["synthetic_fixture_note"].casefold(),
            )
            self.assertIs(written["acquisition_authorised"], False)
            self.assertIs(written["publication"], False)
            self.assertIs(written["scientific_admission"], False)
            checks = written["checks"]
            self.assertEqual(
                set(checks),
                {
                    "manual_accession",
                    "provider_url",
                    "searchright_matching",
                    "searchright_mismatched",
                    "unknown_url",
                    "tampered_evidence_sha256",
                },
            )
            for key in ("manual_accession", "provider_url", "searchright_matching"):
                self.assertEqual(checks[key]["decision"], "existing_registration")
                self.assertEqual(
                    checks[key]["canonical_identity"],
                    checks["manual_accession"]["canonical_identity"],
                )
                self.assertEqual(
                    checks[key]["registration_id"], "2026-12-10-rare-disease-processed-originals"
                )
                self.assertEqual(checks[key]["selected_file_count"], 1)
                self.assertIs(checks[key]["acquisition_authorised"], False)
                self.assertIs(checks[key]["scientific_admission"], False)
            self.assertIs(checks["searchright_matching"]["synthetic_fixture"], True)
            self.assertIs(checks["searchright_mismatched"]["synthetic_fixture"], True)
            for key in ("searchright_mismatched", "unknown_url"):
                self.assertEqual(checks[key]["decision"], "held")
                self.assertIsNone(checks[key]["registration"])
                self.assertEqual(checks[key]["selected_file_count"], 0)
                self.assertIs(checks[key]["acquisition_authorised"], False)
                self.assertIs(checks[key]["scientific_admission"], False)
            self.assertIs(checks["tampered_evidence_sha256"]["rejected"], True)
            self.assertEqual(checks["tampered_evidence_sha256"]["error_type"], "ValueError")

    def test_run_rv_a1_canary_rejects_invalid_revision_and_unsafe_outputs(self):
        for bad in ("main", "A" * 40, "0" * 40, "a" * 39):
            with self.subTest(source_revision=bad), self.assertRaises(ValueError):
                receiver.run_rv_a1_canary(bad)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "real.json"
            target.write_bytes(b"real")
            linked = root / "linked.json"
            linked.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symlink"):
                receiver.run_rv_a1_canary(RECEIVER, output_path=linked)
            directory = root / "dir"
            directory.mkdir()
            with self.assertRaisesRegex(ValueError, "regular file"):
                receiver.run_rv_a1_canary(RECEIVER, output_path=directory)

    def test_rv_a1_canary_cli_success_and_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "rv-a1-canary-receipt.json"
            with contextlib.redirect_stdout(io.StringIO()) as log:
                code = receiver.main(
                    [
                        "--rv-a1-canary",
                        "--source-revision",
                        RECEIVER,
                        "--output",
                        str(output),
                    ]
                )
            self.assertEqual(code, 0)
            stdout_receipt = json.loads(log.getvalue())
            file_receipt = json.loads(output.read_bytes())
            self.assertEqual(stdout_receipt, file_receipt)
            self.assertEqual(file_receipt["status"], "rv_a1_canary_verified")
            self.assertEqual(file_receipt["source_revision"], RECEIVER)

            rejected_cases = (
                ["--rv-a1-canary", "--source-revision", "main", "--output", str(root / "bad.json")],
                ["--rv-a1-canary", "--source-revision", RECEIVER],
                ["--rv-a1-canary", "--output", str(root / "missing-rev.json")],
                [
                    "--rv-a1-canary",
                    "--source-revision",
                    RECEIVER,
                    "--output",
                    str(root / "mixed.json"),
                    "--export",
                    str(root / "export.json"),
                ],
            )
            for argv in rejected_cases:
                with self.subTest(argv=argv), contextlib.redirect_stdout(io.StringIO()) as log:
                    self.assertEqual(receiver.main(argv), 2)
                    self.assertEqual(json.loads(log.getvalue())["status"], "rejected")
            for name in ("bad.json", "missing-rev.json", "mixed.json"):
                self.assertFalse((root / name).exists())

            tampered_output = root / "tampered.json"
            with (
                mock.patch.object(receiver, "ROOT", root),
                contextlib.redirect_stdout(io.StringIO()) as log,
            ):
                code = receiver.main(
                    [
                        "--rv-a1-canary",
                        "--source-revision",
                        RECEIVER,
                        "--output",
                        str(tampered_output),
                    ]
                )
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(log.getvalue())["status"], "rejected")
            self.assertFalse(tampered_output.exists())

            with (
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as exited,
            ):
                receiver.main(["--source-revision", RECEIVER])
            self.assertEqual(exited.exception.code, 2)

    def test_catalogue_workflow_wires_read_only_rv_a1_canary_job(self):
        workflow_path = receiver.ROOT / ".github/workflows/catalogue-source-refresh.yml"
        workflow = workflow_path.read_text(encoding="utf-8")
        for existing in ("  catalogue-metadata:\n", "  discovery:\n", "  fixture-handoff:\n"):
            self.assertIn(existing, workflow)
        self.assertIn("\n  rv-a1-canary:\n", workflow)
        after_header = workflow.split("\n  rv-a1-canary:\n", 1)[1]
        # Collect lines until the next job header at two-space indentation.
        job_lines = []
        for line in after_header.splitlines():
            if line.startswith("  ") and not line.startswith("    "):
                break
            job_lines.append(line)
        job = "\n".join(job_lines)
        self.assertIn("\npermissions:\n  contents: read\n", workflow)
        self.assertIn("github.repository == 'edithatogo/rare-venomics'", job)
        self.assertIn("github.event.pull_request.head.repo.id == 1467227964", job)
        self.assertIn("github.base_ref == 'main'", job)
        self.assertIn("github.ref == 'refs/heads/main'", job)
        self.assertIn("    runs-on: ubuntu-24.04", job)
        self.assertIn("    timeout-minutes: 10", job)
        self.assertIn("    permissions:\n      contents: read", job)
        self.assertNotIn("write", job.split("    steps:\n", 1)[0])
        uses_lines = [line.strip() for line in job_lines if "uses:" in line]
        self.assertEqual(
            uses_lines,
            [
                "- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1",
                "uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9  # v7.0.2",
            ],
        )
        self.assertIn("          persist-credentials: false", job)
        self.assertIn("          submodules: false", job)
        self.assertIn(
            "name: rv-a1-canary-receipt-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}",
            job,
        )
        self.assertIn("path: ${{ runner.temp }}/rv-a1-canary-receipt.json", job)
        self.assertIn("if-no-files-found: error", job)
        self.assertIn("retention-days: 14", job)
        in_run = False
        run_lines = []
        for line in job_lines:
            if line.startswith("        run: |"):
                in_run = True
                continue
            if in_run:
                if line.startswith("          ") or line == "":
                    run_lines.append(line)
                else:
                    in_run = False
        run_block = "\n".join(run_lines)
        self.assertTrue(run_block)
        self.assertNotIn("${{", run_block)
        self.assertIn("scripts/tests/test_searchright_catalogue_receive.py", run_block)
        self.assertIn("scripts/searchright_catalogue_receive.py --rv-a1-canary", run_block)
        self.assertIn('--source-revision "$GITHUB_SHA"', run_block)
        self.assertIn('--output "$RUNNER_TEMP/rv-a1-canary-receipt.json"', run_block)


if __name__ == "__main__":
    unittest.main()
