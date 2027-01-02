"""Exercise the complete Gold join with simulated transport and no participant data."""

from __future__ import annotations

import copy
import io
import json
import os
import runpy
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT / "scripts", ROOT / "tools/hf-release"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import medallion_gold as m  # noqa: E402
import publisher  # noqa: E402
from test_gold_result_index import (  # noqa: E402
    Table,
    arrow_boundary_double,
    fixture_receipt,
    fixture_task,
    write_family,
)

REVISION = "a" * 40
HUB_REVISION = "b" * 40
RUN = m.Run(REVISION, 25, 2)
ENV = {
    "GITHUB_RUN_ID": "25",
    "GITHUB_RUN_ATTEMPT": "2",
    "GITHUB_SHA": REVISION,
    "GITHUB_EVENT_NAME": "workflow_dispatch",
}


def libraries():
    """Use the real pinned Arrow writer when installed. Strict's offline lock excludes Arrow."""
    try:
        return m.gold.arrow_libraries()
    except ModuleNotFoundError:
        pa, pq = arrow_boundary_double()

        def read(path):
            rows = json.loads(Path(path).read_bytes()[4:-4])
            name = Path(path).name
            legacy = name == m.INDEX and "tranche_id" not in rows[0]
            return Table(rows, m.gold.arrow_schema(pa) if legacy else m.schema(pa, name))

        pq.read_table = read
        return pa, pq


def observations(base):
    with patch.object(sys, "path", sys.path.copy()):
        check = runpy.run_path(str((ROOT / m.REVIEW).with_name("receive_plan.py")))
    rows = []
    for run, uri, obj in check["selected"](base):
        name = Path(obj["path_in_repo"]).stem
        count, footer = check["TABLES"][run][check["NAMES"].index(name)]
        rows.append(
            {
                "run": run,
                "table": name,
                "uri_sha256": m.ep.digest(uri.encode()),
                "rows": count,
                "duckdb_bytes": 8 + footer,
                "range_status": 206,
                "prefix_bytes": 4,
            }
        )
    return {
        "verified": True,
        "source_revision": REVISION,
        "input_graph_rev": m.graph.input_graph_rev(base),
        "snapshot_id": base["snapshot_id"],
        "selection_sha256": check["ALLOWLIST"],
        "duckdb": "2.0.1",
        "tables": rows,
        "scope": "public_prefix_and_footer_count_only",
        "scientific_admission": False,
    }


def key_observation(check):
    """Independent public totals. Vary retry counts without changing the table identities."""
    publications = []
    for run, size, rows, samples, features, index in (
        (50564610729, 7241, 12, 1, 12, 0),
        (51935104915, 156180115, 13922864, 17, 818992, 50),
        (51975054632, 14266021, 4825344, 192, 25132, 0),
        (51977204997, 944767, 214764, 32, 16, 0),
        (52084566052, 18721, 1302, 14, 93, 0),
    ):
        attempts = {"features": 1, "sample_metadata": 2, "feature_entity_map": 3}
        if index:
            attempts["source_index"] = 1
        publications.append(
            {
                "publication_run_id": run,
                "objects": len(attempts),
                "bytes_verified": size,
                "fetch_attempts": attempts,
                "factual_index_rows": index,
                "joined_rows": rows,
                "sample_metadata_keys": samples,
                "feature_map_keys": features,
                "distinct_observation_keys": rows,
                "grain": "workbook_rows" if run == 51977204997 else "complete_rectangle",
            }
        )
    return {
        "schema_version": 1,
        "source_revision": REVISION,
        "workflow_run_id": RUN.run_id,
        "attempt": RUN.attempt,
        "snapshot_id": check["snapshot_id"],
        "input_graph_rev": check["input_graph_rev"],
        "range_check_sha256": m.gold.digest(check),
        "selection_sha256": check["selection_sha256"],
        "verified": True,
        "publications": publications,
        "pyarrow": "26.0.1",
        "duckdb": "2.0.1",
        "scope": "public_table_integrity_and_key_coverage",
        "participant_measurements": False,
        "cross_publication_linkage": False,
        "scientific_admission": False,
    }


def write_json(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(m.ep.canonical(record))


class Hub:
    def __init__(self):
        self.files = {}
        self.prefix = None
        self.read = []

    def install(self, manifest, directory):
        self.prefix = m.public_prefix(manifest).rstrip("/")
        self.files = {self.prefix + "/" + name: directory / name for name in m.FILES}

    def repo_info(self, repo, repo_type):
        if (repo, repo_type) != (m.ep.HUB_REPOSITORY, "dataset"):
            raise AssertionError
        return SimpleNamespace(private=False, sha=HUB_REVISION)

    def get_paths_info(self, repo, paths, repo_type, revision):
        if revision != HUB_REVISION:
            raise AssertionError
        name = paths[0]
        if name in self.files:
            return [SimpleNamespace(path=name, size=self.files[name].stat().st_size)]
        return [object()] if self.prefix and self.prefix.startswith(name + "/") else []

    def list_repo_tree(self, *args, **kwargs):
        return [SimpleNamespace(path=self.prefix)]

    def download(self, repo, name, revision):
        if (repo, revision) != (m.ep.HUB_REPOSITORY, HUB_REVISION):
            raise AssertionError
        self.read.append(Path(name).name)
        return self.files[name]


class GoldCatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = m.graph.build_layered_graphrag()
        cls.check = observations(cls.base)
        cls.historical = {
            c: m.fp.expected_historical_receipt(c, m.fp.historical_result_contract(c))
            for c in m.gold.CONSUMERS
        }
        cls.graph = m.graph.merge_historical_results(cls.base, list(cls.historical.values()))
        cls.cold = m.fp.plan_factorial_cells(cls.graph, m.fp.load_analysis_tranches())
        cls.libraries = libraries()

    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.g = self.dir / "graph"
        self.meta = self.dir / "reconciliation"
        self.science = self.dir / "science"
        self.out = self.dir / "catalogue"
        self.hub = Hub()
        self.public_hub = m.public_hub
        self.enterContext(patch.dict(os.environ, ENV))
        self.enterContext(patch.object(m.gold, "arrow_libraries", return_value=self.libraries))
        self.enterContext(patch.object(m, "public_hub", return_value=self.hub))
        self.enterContext(patch.object(publisher, "public_download", side_effect=self.hub.download))
        write_json(self.g / "silver-range-check.json", self.check)
        self.keys = self.g / "silver-key-check.json"
        self.key_check = key_observation(self.check)
        write_json(self.keys, self.key_check)
        write_json(self.g / "graphrag-metadata-snapshot.json", self.base)
        write_json(self.g / "graphrag-snapshot.json", self.graph)
        write_json(self.g / "received-first-results.json", self.historical["first-results"])
        write_json(self.g / "received-vit-results.json", self.historical["vit"])

    def stage(self, plan=None, snapshot=None):
        plan = self.cold if plan is None else plan
        snapshot = self.graph if snapshot is None else snapshot
        write_json(self.g / "factorial-plan.json", plan)
        write_json(self.g / "factorial-matrix.json", m.fp.matrix_for_plan(plan))
        reports = []
        for s in plan["shards"]:
            name, shard = s["tranche_id"], s["shard_index"]
            directory = self.meta / "receipts" / f"medallion-tranche-receipt-{name}-{shard}-2"
            report = m.fp.execute_shard(
                snapshot,
                plan,
                tranche_id=name,
                shard_index=shard,
                attempt_id="run-25-attempt-2",
                include_snapshot=False,
            )
            write_json(directory / "tranche-receipt.json", report)
            write_json(
                directory / "tranche-workflow-status.json",
                {
                    **RUN.status(2),
                    "record_type": "factorial_workflow_attempt",
                    "handoff_outcome": "success",
                    "execution_outcome": "success",
                },
            )
            reports.append(report)
        self.reconciled = m.fp.reconcile_shards(snapshot, plan, reports)
        write_json(self.meta / "reconciliation.json", self.reconciled)
        matrix = "success" if reports else "skipped"
        write_json(
            self.meta / "workflow-status.json",
            {
                **RUN.status(2),
                "record_type": "factorial_workflow_reconciliation",
                "status": "metadata_complete",
                "matrix_result": matrix,
                "handoff_outcome": "success",
                "attempts_download_outcome": "success",
                "reconciliation_outcome": "success",
            },
        )
        self.frozen = m.science.build_plan(REVISION, plan)
        m.science.reconcile(self.frozen, [], self.science)

    def build(self, run=RUN):
        return m.build(self.g, self.meta, self.science, self.out, run)

    def table(self, name):
        return self.libraries[1].ParquetFile(self.out / name).read().to_pylist()

    def test_cold_release_and_immutable_cache_reuse_close_every_denominator(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(m.main(["cache", "--graph", str(self.g)]), 0)
        self.stage()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(
                m.main(
                    [
                        "build",
                        "--graph",
                        str(self.g),
                        "--metadata",
                        str(self.meta),
                        "--scientific",
                        str(self.science),
                        "--out",
                        str(self.out),
                    ]
                ),
                0,
            )
        manifest = m.load(self.out, m.MANIFEST)
        self.assertEqual(manifest["silver_check_sha256"], m.gold.digest(self.check))
        self.assertEqual(manifest["silver_key_check_sha256"], m.gold.digest(self.key_check))
        m.verify_public(self.out, manifest)
        self.assertEqual(set(m.FILES), {f.name for f in self.out.iterdir()})
        self.assertEqual(
            manifest["metadata"]["counts"],
            {
                "metadata_completed": 41,
                "skipped_cached": 0,
                "held": 302,
                "not_applicable": 107,
                "failed": 0,
                "not_executed": 0,
            },
        )
        rows = self.table(m.INDEX)
        self.assertEqual(len(rows), 450)
        self.assertEqual(len({r["cell_id"] for r in rows}), 450)
        self.assertEqual(sum(r["source_dataset_id"] != r["target_dataset_id"] for r in rows), 300)
        self.assertTrue(
            all(r["scientific_status"] == "held" and not r["scientific_admission"] for r in rows)
        )
        self.assertEqual(sum(bool(r["evidence_sha256"]) for r in rows), 41)
        self.assertEqual(len(self.table(m.SILVER)), 16)
        self.assertEqual(len(self.table(m.BRONZE)), 7)
        publication_rows = [r for r in self.table(m.SILVER) if r["modality"] == "proteomics"]
        self.assertEqual(len(publication_rows), 3)
        self.assertEqual(
            {row["mapping_hold"] for row in publication_rows}, {"held_no_pinned_uniprot_map"}
        )
        self.assertEqual({row["held_mapping_count"] for row in publication_rows}, {93})
        self.assertEqual(sum(r["duckdb_bytes"] for r in self.table(m.SILVER)), 115_168)
        studies = self.table(m.STUDIES)
        self.assertEqual(len(studies), 15)
        self.assertEqual(len({r["study_scope"] for r in studies}), 15)
        self.assertEqual(
            {r["stream"] for r in studies},
            {
                "rare_disease",
                "clinical_toxinology",
                "comparative_venomics",
                "related_host_response",
            },
        )
        self.assertEqual(
            {r["denominator"] for r in studies if r["stream"] == "rare_disease"}, {12, 6}
        )
        linked = [r for r in studies if r["dependency_group"] == "bothrops_linked_pilot"]
        self.assertEqual(len(linked), 3)
        self.assertTrue(
            all(
                not r["fresh_numerical_execution"] and not r["scientific_admission"]
                for r in studies
            )
        )
        self.assertEqual(len({r["dataset_id"] for r in self.table(m.SILVER)}), 5)
        self.assertEqual({r["historical_outputs"] for r in self.table(m.FAMILIES)}, {5, 3})
        self.assertTrue(
            all(
                r["status"] == "held" and r["complete_outputs"] == 0 for r in self.table(m.FAMILIES)
            )
        )
        self.assertEqual(
            m.load(self.out, "layer-3.json")[m.LAYER],
            self.reconciled["updated_snapshot"]["layers"][m.LAYER],
        )
        self.hub.install(manifest, self.out)
        for p in ("gold-cache.json", "existing-cells.json"):
            (self.g / p).unlink()
        receipt = m.prepare_cache(self.g, RUN)
        self.assertEqual(receipt["content_id"], manifest["content_id"])
        self.assertEqual(receipt["reused_cells"], 41)
        self.assertEqual(self.hub.read, [m.MANIFEST, *m.METADATA, m.FAMILIES, "NOTICE.md"])
        restored = m.load(self.g, "graphrag-snapshot.json")
        ids = json.loads((self.g / "existing-cells.json").read_bytes())
        plan = m.fp.plan_factorial_cells(
            restored, m.fp.load_analysis_tranches(), existing_cell_ids=set(ids)
        )
        self.assertEqual(plan["shards"], [])
        # Simulate cold attempt one, followed by a verified zero-shard retry.
        for folder in sorted((self.meta / "receipts").iterdir()):
            status = m.load(folder, "tranche-workflow-status.json")
            report = m.load(folder, "tranche-receipt.json")
            write_json(folder / "tranche-workflow-status.json", {**status, "run_attempt": "1"})
            write_json(
                folder / "tranche-receipt.json", {**report, "attempt_id": "run-25-attempt-1"}
            )
            folder.rename(folder.with_name(folder.name[:-1] + "1"))
        shutil.rmtree(self.science)
        self.out = self.dir / "warm"
        self.stage(plan, restored)
        warm = self.build()
        self.assertEqual(len(warm["metadata"]["prior_attempts"]), 8)
        self.assertTrue(all("receipt_sha256" in row for row in warm["metadata"]["prior_attempts"]))
        self.assertEqual(warm["metadata"]["counts"]["skipped_cached"], 41)
        self.assertEqual(warm["metadata"]["counts"]["metadata_completed"], 0)
        self.assertEqual(warm["replay_attempts"]["held"], 2)
        self.assertEqual(warm["metadata_key"], manifest["metadata_key"])
        self.assertEqual(
            warm["tables"][m.INDEX]["status_counts"],
            {"metadata_completed": 41, "held": 302, "not_applicable": 107},
        )
        m.verify_public(self.out, warm)
        self.assertNotEqual(warm["content_id"], manifest["content_id"])
        self.assertEqual(self.table(m.INDEX), rows)
        self.assertEqual(self.hub.read, [m.MANIFEST, *m.METADATA, m.FAMILIES, "NOTICE.md"] * 2)

    def test_only_same_attempt_key_coverage_can_authorize_a_cache_lookup_or_build(self):
        self.keys.unlink()
        with patch.object(m, "public_hub") as client:
            for fn in (lambda: m.prepare_cache(self.g, RUN), self.build):
                with self.assertRaises(FileNotFoundError):
                    fn()
            client.assert_not_called()
        self.assertFalse(self.out.exists())
        self.assertFalse((self.g / "gold-cache.json").exists())
        write_json(self.keys, {**self.key_check, "attempt": 1})
        with self.assertRaisesRegex(ValueError, "Silver"):
            m.prepare_cache(self.g, RUN)

    def test_key_coverage_rejects_rebound_denominators_and_extra_fields(self):
        tables, _ = m.silver_lineage(self.base, self.check, REVISION)

        def reject(record):
            write_json(self.keys, record)
            with self.assertRaises(ValueError):
                m.silver_key_digest(self.g, RUN, self.check, tables)

        for key in self.key_check:
            with self.subTest(field=key):
                reject({**self.key_check, key: None})
        reject({**self.key_check, "free_text": "withheld"})
        results = self.key_check["publications"]
        for wrong in (
            results[::-1],
            results[:-1],
            results + results[:1],
            [results[0]] * len(results),
            [None] * len(results),
        ):
            reject({**self.key_check, "publications": wrong})
        for i, row in enumerate(results):
            for key, value in row.items():
                with self.subTest(group=i, field=key):
                    damaged = copy.deepcopy(self.key_check)
                    damaged["publications"][i][key] = True if value == 1 else None
                    reject(damaged)
        attempts = results[0]["fetch_attempts"]
        for wrong in (
            {**attempts, "extra": 1},
            {"features": 2},
            *({**attempts, "features": value} for value in (0, 4, True, 1.0, None, "1")),
        ):
            damaged = copy.deepcopy(self.key_check)
            damaged["publications"][0]["fetch_attempts"] = wrong
            reject(damaged)
        self.assertEqual(self.key_check["range_check_sha256"], m.gold.digest(self.check))
        write_json(self.keys, self.key_check)
        reordered = {**self.check, "tables": self.check["tables"][::-1]}
        with self.assertRaisesRegex(ValueError, "Silver"):
            m.silver_key_digest(self.g, RUN, reordered, tables)

    def test_pr_preview_is_never_public_or_a_cache_source(self):
        for name in (
            "received-first-results.json",
            "received-vit-results.json",
            "graphrag-metadata-snapshot.json",
        ):
            (self.g / name).unlink()
        write_json(self.g / "graphrag-snapshot.json", self.base)
        self.stage(self.cold, self.base)
        preview = m.Run(REVISION, 25, 2, True)
        with self.assertRaisesRegex(ValueError, "Silver"):
            m.catalogue(self.g, preview)
        self.keys.unlink()
        doc = self.build(preview)
        self.assertIsNone(doc["silver_key_check_sha256"])
        self.assertEqual(doc["historical_families"], 0)
        self.assertEqual(
            [row["historical_revision"] for row in self.table(m.FAMILIES)], [None, None]
        )
        self.assertIsNone(doc["cache"])
        with self.assertRaisesRegex(ValueError, "scope"):
            m.public_prefix(doc)
        with self.assertRaisesRegex(ValueError, "requires main"):
            m.prepare_cache(self.g, preview)
        with self.assertRaises(FileNotFoundError):
            m.catalogue(self.g, RUN)

    def test_hosted_graph_and_range_observation_must_match_both_closed_contracts(self):
        for key, value in (
            ("source_revision", "c" * 40),
            ("snapshot_id", "d" * 64),
            ("extra", True),
            ("selection_sha256", "c" * 64),
            ("scope", "public_prefix_and_count_only"),
            ("tables", [{**row, "duckdb_bytes": 4} for row in self.check["tables"]]),
            ("tables", self.check["tables"][:-1]),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.silver_lineage(self.base, {**self.check, key: value}, REVISION)
        for key in ("scientific_admission", "participant_measurements"):
            forged = copy.deepcopy(self.base)
            profile = next(
                n["received_silver"]
                for n in forged["layers"]["layer_0_provenance"]["nodes"]
                if "received_silver" in n
            )
            profile[key] = True
            check = {**self.check, "input_graph_rev": m.graph.input_graph_rev(forged)}
            with self.assertRaisesRegex(ValueError, "unreviewed Silver"):
                m.silver_lineage(forged, check, REVISION)
        vit = copy.deepcopy(self.historical["vit"])
        vit["source"]["revision"] = "9" * 40
        vit["payload_sha256"] = m.gold.digest(
            {k: v for k, v in vit.items() if k != "payload_sha256"}
        )
        write_json(self.g / "received-vit-results.json", vit)
        with self.assertRaisesRegex(ValueError, "historical family"):
            m.catalogue(self.g, RUN)

    def test_review_must_preserve_its_scope_and_all_byte_totals(self):
        review = m.load(ROOT, m.REVIEW)
        for change in (
            {"scientific_admission": True},
            {"schema_version": True},
            {"scope": "other"},
            *(
                {"evidence": {**review["evidence"], key: 0}}
                for key in ("total_object_bytes", "prefix_bytes", "duckdb_bytes")
            ),
        ):
            with (
                self.subTest(change=change),
                patch.object(m, "load", return_value={**review, **change}),
                self.assertRaisesRegex(ValueError, "Silver review"),
            ):
                m.silver_lineage(self.base, self.check, REVISION)

    def test_earlier_status_only_failure_is_retained_and_never_substituted(self):
        self.stage()
        ref = m.catalogue(self.g, RUN)
        first = next((self.meta / "receipts").iterdir())
        prior = first.with_name(first.name[:-1] + "1")
        write_json(
            prior / "tranche-workflow-status.json",
            {
                **RUN.status(1),
                "record_type": "factorial_workflow_attempt",
                "handoff_outcome": "failure",
                "execution_outcome": "skipped",
            },
        )

        def read():
            return m.receive_metadata(self.meta, RUN, self.graph, self.cold, ref)

        self.assertEqual(read()["prior_attempts"][0]["execution"], "skipped")
        old = m.load(prior, "tranche-workflow-status.json")
        for handoff, execution in (
            ("skipped", "skipped"),
            ("cancelled", "skipped"),
            ("success", "cancelled"),
        ):
            write_json(
                prior / "tranche-workflow-status.json",
                {**old, "handoff_outcome": handoff, "execution_outcome": execution},
            )
            self.assertEqual(read()["prior_attempts"][0]["handoff"], handoff)
        write_json(prior / "tranche-workflow-status.json", {**old, "execution_outcome": "success"})
        with self.assertRaisesRegex(ValueError, "invalid metadata attempt"):
            read()
        write_json(prior / "tranche-workflow-status.json", old)
        status = m.load(first, "tranche-workflow-status.json")
        for changes in ({"run_attempt": "1"}, {"run_id": "26"}, {"execution_outcome": "failure"}):
            write_json(first / "tranche-workflow-status.json", {**status, **changes})
            with self.assertRaises(ValueError):
                read()
        write_json(first / "tranche-workflow-status.json", status)
        receipt = first / "tranche-receipt.json"
        raw = m.gold.strict(receipt)
        write_json(receipt, {**raw, "attempt_id": "run-25-attempt-1"})
        with self.assertRaisesRegex(ValueError, "attempt binding"):
            read()
        write_json(receipt, {**raw, "gold_edges": []})
        with self.assertRaisesRegex(ValueError, "shard result"):
            read()
        receipt.unlink()
        with self.assertRaisesRegex(ValueError, "missing metadata"):
            read()
        shutil.rmtree(first)
        with self.assertRaisesRegex(ValueError, "incomplete current"):
            read()
        prior.rename(prior.with_name("unexpected"))
        with self.assertRaisesRegex(ValueError, "unexpected metadata"):
            read()

    def test_resealed_scientific_omissions_and_disabled_free_text_are_rejected(self):
        ref = m.catalogue(self.g, RUN)
        self.stage()
        held = self.frozen["held_factorial_cells"]
        for change in (
            {"held_factorial_cells": held[1:]},
            {"held_factorial_cells": held[::-1]},
            {"orchestration_run_attempt": 1},
            {"metadata_plan_sha256": "9" * 64},
        ):
            altered = {**self.frozen, **change}
            altered["payload_sha256"] = m.gold.digest(
                {k: v for k, v in altered.items() if k != "payload_sha256"}
            )
            shutil.rmtree(self.science)
            m.science.reconcile(altered, [], self.science)
            with self.assertRaisesRegex(ValueError, "scientific"):
                m.receive_science(self.science, RUN, self.cold, ref)
        for key, value in (("reason_codes", ["unrecognised_hold"]), ("extra", "text")):
            task = self.frozen["tasks"][0]
            receipt = m.science.empty_attempt(
                task, REVISION, "missing", "held", ["explicit_frozen_replay_opt_in_required"]
            )
            with self.assertRaisesRegex(ValueError, "disabled replay"):
                m.replay_attempt(task, {**receipt, key: value}, RUN, False)
            with self.assertRaisesRegex(ValueError, "unit"):
                m.gold.validate_receipt(
                    {**receipt, "family": {**receipt["family"], "unit": "samples"}}, task, None
                )

    def test_numerical_family_proofs_never_grant_a_public_numerical_payload(self):
        ref = m.catalogue(self.g, RUN)
        attempts = []
        tasks = {}
        for receiver in sorted(m.gold.CONSUMERS):
            task, payloads = fixture_task(receiver)
            tasks[receiver] = task
            prefix = self.dir / receiver
            write_family(prefix, payloads)
            success = fixture_receipt(task, attempt=f"run-25-attempt-2-{receiver}")
            success.update(
                source_revision=REVISION,
                receiving_mode="new_provider_run",
                execution_receipt_sha256="5" * 64,
                qualification_receipt_sha256="6" * 64,
                strict_receipt_sha256="7" * 64,
            )
            attempts.append({"receipt": success, "family_dir": prefix})
            failure = m.science.empty_attempt(
                task, REVISION, f"run-25-attempt-1-{receiver}", "failed", ["SanitizedFailure"]
            )
            failure.update(workflow_run_id=21, workflow_run_attempt=1)
            attempts.append({"receipt": failure, "family_dir": None})

        def task_for(consumer, root=ROOT):
            return tasks[consumer]

        with (
            patch.object(m.science, "host_context", return_value=True),
            patch.object(m.science, "task_contract", side_effect=task_for),
            patch.object(
                m.gold,
                "expected_outputs",
                side_effect=lambda name, root: tasks[name]["expected_outputs"],
            ),
        ):
            plan = m.science.build_plan(REVISION, self.cold, execute_frozen_replays=True)
            m.gold.write_export(plan, attempts, self.science)
            with self.assertRaisesRegex(ValueError, "different historical"):
                m.receive_science(self.science, RUN, self.cold, ref)
            for receiver, task in tasks.items():
                ref.history[receiver]["output_family_sha256"] = m.gold.digest(
                    task["expected_outputs"]
                )
            _, rows = m.receive_science(self.science, RUN, self.cold, ref)
            m.write_table(self.dir, m.FAMILIES, rows)
            self.assertEqual(len(rows), 4)
            self.assertEqual({r["reason"] for r in rows}, {None, "prior_attempt_failed"})
            self.assertFalse(
                any("SanitizedFailure" in repr(row) or "outputs" in row for row in rows)
            )
            self.assertFalse(any(r["scientific_admission"] for r in rows))
            shutil.rmtree(self.science)
            m.gold.write_export(plan, attempts[1:], self.science)
            with self.assertRaisesRegex(ValueError, "missing current"):
                m.receive_science(self.science, RUN, self.cold, ref)
        task = tasks["first-results"]
        receipt = attempts[0]["receipt"]
        for changes in (
            {"extra": "x"},
            {"attempt_id": "run-25-attempt-3-first-results"},
            {"status": "failed"},
            {"receiving_mode": "existing_provider_run"},
            {"source_revision": "8" * 40},
        ):
            with self.assertRaises(ValueError):
                m.replay_attempt(task, {**receipt, **changes}, RUN, True)
        cached = {
            **receipt,
            "status": "cached",
            "fresh_numerical_execution": False,
            "receiving_mode": "verified_gold_cache",
            "cache_source": {
                "repo_id": m.ep.HUB_REPOSITORY,
                "revision": HUB_REVISION,
                "prefix": m.gold.PREFIX + "8" * 64,
                "content_id": "8" * 64,
                "receipt_sha256": "3" * 64,
            },
        }
        self.assertEqual(m.replay_attempt(task, cached, RUN, True), (True, None))
        cached["cache_source"]["prefix"] = "foreign"
        with self.assertRaisesRegex(ValueError, "locator"):
            m.replay_attempt(task, cached, RUN, True)
        held = {
            **task,
            "status": "held",
            "reason_codes": ["current_execution_qualification_ValueError"],
        }
        empty = m.science.empty_attempt(
            held, REVISION, "run-25-attempt-2-first-results", "held", held["reason_codes"]
        )
        self.assertEqual(m.replay_attempt(held, empty, RUN, True), (True, held["reason_codes"][0]))

    def test_cache_manifest_and_each_typed_object_must_be_proven_before_any_skip(self):
        self.stage()
        m.prepare_cache(self.g, RUN)
        doc = self.build()
        self.hub.install(doc, self.out)
        for path in ("gold-cache.json", "existing-cells.json"):
            (self.g / path).unlink()
        with (
            patch.object(self.hub, "list_repo_tree", return_value=[]),
            self.assertRaisesRegex(ValueError, "prefix"),
        ):
            m.prepare_cache(self.g, RUN)
        for name in (m.MANIFEST, *m.METADATA, m.FAMILIES, "NOTICE.md"):
            file = self.out / name
            raw = file.read_bytes()
            if name == m.MANIFEST:
                write_json(file, {**doc, "unexpected": "field"})
            else:
                file.write_bytes(b"!" + raw[1:])
            with self.subTest(name=name), self.assertRaises(ValueError):
                m.prepare_cache(self.g, RUN)
            self.assertFalse((self.g / "existing-cells.json").exists())
            file.write_bytes(raw)
        # A self-consistent content ID cannot override the reconstructed graph.
        for key in ("input_graph_rev", "snapshot_id"):
            revised = {k: v for k, v in doc.items() if k != "content_id"}
            revised[key] = "f" * 64
            revised["content_id"] = m.gold.digest(revised)
            write_json(self.out / m.MANIFEST, revised)
            self.hub.install(revised, self.out)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "cache identity"):
                m.prepare_cache(self.g, RUN)
            self.assertFalse((self.g / "existing-cells.json").exists())
        write_json(self.out / m.MANIFEST, doc)
        self.hub.install(doc, self.out)
        with self.assertRaisesRegex(ValueError, "unexpected public"):
            (self.out / "family.csv").write_bytes(b"synthetic")
            m.verify_public(self.out, doc)
        (self.out / "family.csv").unlink()
        revised = {**doc, "tables": {**doc["tables"], m.INDEX: {"rows": 449}}}
        write_json(self.out / m.MANIFEST, revised)
        with self.assertRaisesRegex(ValueError, "manifest mismatch"):
            m.verify_public(self.out, doc)
        with self.assertRaisesRegex(ValueError, "public Gold rows"):
            m.verify_public(self.out, revised)

    def test_cache_summaries_must_agree_with_the_rebuilt_tables_before_reuse(self):
        self.stage()
        m.prepare_cache(self.g, RUN)
        original = self.build()
        cold = self.out
        graph_path = self.g / "graphrag-snapshot.json"
        initial = graph_path.read_bytes()
        ref = m.catalogue(self.g, RUN)

        def reset():
            graph_path.write_bytes(initial)
            for name in ("gold-cache.json", "existing-cells.json"):
                (self.g / name).unlink(missing_ok=True)

        def install(doc):
            doc.pop("content_id")
            doc["content_id"] = m.gold.digest(doc)
            write_json(cold / m.MANIFEST, doc)
            self.hub.install(doc, cold)

        # A cache entry under an older key does not authorize any current reuse.
        reset()
        old = {**original, "metadata_key": "f" * 64}
        install(old)
        self.hub.read.clear()
        miss = m.prepare_cache(self.g, RUN)
        self.assertIsNone(miss["content_id"])
        self.assertEqual(miss["reused_cells"], 0)
        self.assertEqual(self.hub.read, [])
        self.assertEqual(graph_path.read_bytes(), initial)

        # Leave all payloads unchanged. Give each stale summary its own valid content ID.
        stale = []
        with patch.object(m, "catalogue", return_value=ref):
            for field, key, value in (
                (m.SILVER, "rows", 13),
                (m.BRONZE, "rows", 6),
                (m.STUDIES, "logical_rows_sha256", "0" * 64),
                (m.INDEX, "status_counts", {"metadata_completed": 450}),
                (None, "held_scientific_cells", 449),
                (None, "historical_families", True),
                (None, "schema_version", True),
                (None, "pyarrow", "0.0.0"),
            ):
                with self.subTest(table=field, field=key):
                    reset()
                    changed = copy.deepcopy(original)
                    target = changed["tables"][field] if field else changed
                    target[key] = value
                    install(changed)
                    scope = "table summaries" if field else "stable counts and format"
                    reason = f"Gold cache {scope} differs"
                    stale.append((key, changed, reason))
                    with self.assertRaisesRegex(ValueError, reason):
                        m.prepare_cache(self.g, RUN)
                    self.assertEqual(graph_path.read_bytes(), initial)
                    self.assertFalse((self.g / "gold-cache.json").exists())
                    self.assertFalse((self.g / "existing-cells.json").exists())

        reset()
        install(copy.deepcopy(original))
        receipt = m.prepare_cache(self.g, RUN)
        self.assertEqual(receipt["reused_cells"], 41)
        # Supply a valid warm plan so that a failure cannot come from stale cold inputs.
        restored = m.load(self.g, graph_path.name)
        ids = json.loads((self.g / "existing-cells.json").read_bytes())
        warm = m.fp.plan_factorial_cells(
            restored, m.fp.load_analysis_tranches(), existing_cell_ids=set(ids)
        )
        self.assertEqual(warm["shards"], [])
        shutil.rmtree(self.meta)
        shutil.rmtree(self.science)
        self.stage(warm, restored)
        # The receiving build must check again, even with a complete local ID list.
        prior = {**receipt, "metadata_key": old["metadata_key"], "content_id": old["content_id"]}
        for case, proof, cells, reason in (
            ("prior key", prior, ids, "Gold cache receipt differs"),
            ("missing cell", receipt, ids[1:], "cache cell list"),
        ):
            with self.subTest(reconstruction=case):
                self.out = self.dir / case
                write_json(self.g / "gold-cache.json", proof)
                write_json(self.g / "existing-cells.json", cells)
                with patch.object(m, "public_hub", return_value=self.hub) as client:
                    with self.assertRaisesRegex(ValueError, reason):
                        self.build()
                    client.assert_not_called()
                self.assertFalse((self.out / m.MANIFEST).exists())
        write_json(self.g / "existing-cells.json", ids)

        with patch.object(m, "catalogue", return_value=ref):
            for i, (key, changed, reason) in enumerate(stale):
                with self.subTest(reconstruction=key, case=i):
                    install(changed)
                    proof = {**receipt, "content_id": changed["content_id"]}
                    write_json(self.g / "gold-cache.json", proof)
                    self.out = self.dir / f"recheck-{i}"
                    with self.assertRaisesRegex(ValueError, reason):
                        self.build()
                    self.assertFalse((self.out / m.MANIFEST).exists())

    def test_public_report_selection_and_original_receipts_are_both_pinned(self):
        with (
            patch.object(m, "REPORTS_SHA256", "8" * 64),
            self.assertRaisesRegex(ValueError, "selection"),
        ):
            m.study_evidence()
        with (
            patch.object(m.gold, "file_record", return_value={"sha256": "c" * 64}),
            self.assertRaisesRegex(ValueError, "review source"),
        ):
            m.study_evidence()

    def test_malformed_context_and_errors_do_not_log_carrier_text(self):
        for args in [("main", 25, 1), (REVISION, 0, 1), (REVISION, 25, False)]:
            with self.assertRaises(ValueError):
                m.Run(*args)
        with patch("huggingface_hub.HfApi") as api:
            self.public_hub()
            api.assert_called_once_with(token=False)
        errors = io.StringIO()
        with (
            redirect_stderr(errors),
            patch.object(m, "prepare_cache", side_effect=RuntimeError("synthetic redirect")),
        ):
            self.assertEqual(m.main(["cache", "--graph", str(self.g)]), 1)
        self.assertNotIn("redirect", errors.getvalue())
        self.assertIn("RuntimeError", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
