"""Offline Silver key checks. All generated table contents are invented."""

from __future__ import annotations

import hashlib
import io
import json
import os
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import verify_public_keys as keys
import yaml

counts = keys.counts
versions = counts.gs.projection_libraries()
pa, parquet, duckdb = versions
AGGREGATE = 50564610729
EXPRESSION = 51975054632
PROTEOMICS = 52084566052
SHA = "a" * 40


def small_tables(run):
    """Two source rows and three mappings, or one workbook per gene."""
    if run == keys.WORKBOOKS:
        samples = [
            dict(dataset_id="d", edition="v1", gene_symbol=g, source_sha256=g, row_count=i)
            for i, g in enumerate(("a", "b"), 1)
        ]
        mappings = [dict(dataset_id="d", gene_symbol=g) for g in ("a", "b")]
        facts = [{**s, "source_row_index": i + 2} for s in samples for i in range(s["row_count"])]
        for row in facts:
            del row["row_count"]
    elif run == PROTEOMICS:
        # This fixture follows the source contract independently of the reader.
        samples = [dict(dataset_id="d", sample_id=s) for s in ("x", "y")]
        mappings = [
            dict(dataset_id="d", peptide_id=i, toxin_family=f)
            for i, f in (("A", "one"), ("B", "one"), ("C", "two"))
        ]
        facts = [{**s, **m} for s in samples for m in mappings]
    else:
        s, m = keys.AXES[run]

        def axis(columns, size):
            return [
                {
                    k: "fixed" if k in {"dataset_id", "source_sha256"} else str(i)
                    for k in columns.split(", ")
                }
                for i in range(size)
            ]

        samples, mappings = axis(s, 2), axis(m, 3)
        facts = [{**a, **b} for a in samples for b in mappings]
    return {"features": facts, "sample_metadata": samples, "feature_entity_map": mappings}


def sizes(run):
    return (3, 2, 2) if run == keys.WORKBOOKS else (6, 2, 3)


def evaluate(run, tables):
    with duckdb.connect(config={"threads": 1}) as db:
        for name, rows in tables.items():
            db.register(name, pa.Table.from_pylist(rows))
        return keys.check_keys(db, run, sizes(run))


class JoinTests(unittest.TestCase):
    def test_all_five_contracts(self):
        for run in keys.AXES:
            with self.subTest(run=run):
                result = evaluate(run, small_tables(run))
                self.assertEqual(result["joined_rows"], sizes(run)[0])
                self.assertEqual(result["distinct_observation_keys"], sizes(run)[0])
                self.assertEqual(result["sample_metadata_keys"], 2)
                self.assertEqual(result["feature_map_keys"], sizes(run)[2])

    def test_complete_multiword_coverage_survives_row_permutation(self):
        run = keys.METHYLATION
        tables = small_tables(run)
        samples = tables["sample_metadata"]
        base = tables["feature_entity_map"][0]
        mappings = [{**base, "probe_id": str(i)} for i in range(129)]
        facts = [{**s, **m} for m in reversed(mappings) for s in reversed(samples)]
        with duckdb.connect() as db:
            db.register("sample_metadata", pa.Table.from_pylist(samples))
            db.register("feature_entity_map", pa.Table.from_pylist(mappings))
            db.register("features", pa.Table.from_pylist(facts))
            result = keys.check_keys(db, run, (258, 2, 129))
            self.assertEqual(result["distinct_observation_keys"], 258)
            self.assertEqual(db.fetchall(), [])
            # Exchange two sample labels. Both marginal counts still agree.
            facts[0]["sample_id"], facts[-1]["sample_id"] = (
                facts[-1]["sample_id"],
                facts[0]["sample_id"],
            )
            db.register("features", pa.Table.from_pylist(facts))
            with self.assertRaisesRegex(ValueError, "Key coverage"):
                keys.check_keys(db, run, (258, 2, 129))

    def test_proteomics_qualifier_and_identifier_are_separately_required(self):
        for table in ("features", "feature_entity_map"):
            for label in (None, "unmatched"):
                with self.subTest(table=table, label=label):
                    tables = small_tables(PROTEOMICS)
                    tables[table][0]["toxin_family"] = label
                    with self.assertRaisesRegex(ValueError, "Key coverage"):
                        evaluate(PROTEOMICS, tables)
        # Distinct composite keys must not hide two rows for the same ID.
        tables = small_tables(PROTEOMICS)
        for table in ("features", "feature_entity_map"):
            for row in tables[table]:
                if row["peptide_id"] == "C":
                    row["peptide_id"] = "A"
        with self.assertRaisesRegex(ValueError, "Axis count or uniqueness"):
            evaluate(PROTEOMICS, tables)

    def test_same_size_replacement_is_detected_in_all_three_tables(self):
        for run in keys.AXES:
            for name in counts.NAMES[:3]:
                with self.subTest(run=run, table=name):
                    tables = small_tables(run)
                    rows = tables[name]
                    rows[-1] = rows[-2]
                    with self.assertRaises(ValueError):
                        evaluate(run, tables)

    def test_null_or_missing_join_key_and_wrong_cardinalities(self):
        for run, field in (
            (AGGREGATE, "cohort_id"),
            (EXPRESSION, "source_column_label"),
            (keys.METHYLATION, "source_sha256"),
            (keys.WORKBOOKS, "source_sha256"),
        ):
            for value in (None, "unbound"):
                with self.subTest(run=run, field=field, value=value):
                    tables = small_tables(run)
                    tables["features"][0][field] = value
                    with self.assertRaises(ValueError):
                        evaluate(run, tables)
        tables = small_tables(EXPRESSION)
        tables["features"].pop()
        with self.assertRaisesRegex(ValueError, "Features"):
            evaluate(EXPRESSION, tables)
        tables = small_tables(keys.WORKBOOKS)
        tables["features"][0]["source_row_index"] = None
        with self.assertRaises(ValueError):
            evaluate(keys.WORKBOOKS, tables)

    def test_workbook_index_starts_at_two_in_every_edition(self):
        for index in (-1, 0, 1, 3):
            tables = small_tables(keys.WORKBOOKS)
            tables["features"][0]["source_row_index"] = index
            with (
                self.subTest(index=index),
                self.assertRaisesRegex(ValueError, "Workbook distribution"),
            ):
                evaluate(keys.WORKBOOKS, tables)

    def test_two_editions_share_mappings_and_accept_sparse_row_numbers(self):
        tables = small_tables(keys.WORKBOOKS)
        for name in ("features", "sample_metadata"):
            tables[name] += [dict(r, edition="v2") for r in tables[name]]
        tables["features"][-1]["source_row_index"] = 5
        with duckdb.connect() as db:
            for name, rows in tables.items():
                db.register(name, pa.Table.from_pylist(rows))
            stats = keys.check_keys(db, keys.WORKBOOKS, (6, 4, 2))
            self.assertEqual(stats["distinct_observation_keys"], 6)
            self.assertEqual(stats["sample_metadata_keys"], 4)
            self.assertEqual(stats["feature_map_keys"], 2)

    def test_same_global_count_but_wrong_per_workbook_totals(self):
        tables = small_tables(keys.WORKBOOKS)
        tables["sample_metadata"][0]["row_count"] = 2
        tables["sample_metadata"][1]["row_count"] = 1
        with self.assertRaisesRegex(ValueError, "Workbook distribution"):
            evaluate(keys.WORKBOOKS, tables)

    def test_full_join_count_without_unique_pairs_is_insufficient(self):
        tables = small_tables(keys.METHYLATION)
        facts = tables["features"]
        # Every axis member still occurs. Both row and column totals still agree.
        facts[0], facts[4] = facts[1], facts[3]
        with self.assertRaisesRegex(ValueError, "Key coverage"):
            evaluate(keys.METHYLATION, tables)

    def test_incomplete_rectangle_with_every_remaining_pair_distinct(self):
        with duckdb.connect() as db:
            tables = small_tables(EXPRESSION)
            tables["features"].pop()
            for name, rows in tables.items():
                db.register(name, pa.Table.from_pylist(rows))
            with self.assertRaisesRegex(ValueError, "Incomplete rectangle"):
                keys.check_keys(db, EXPRESSION, (5, 2, 3))


def prefix_report(graph):
    records = []
    for run, uri, obj in counts.selected(graph):
        name = Path(obj["path_in_repo"]).stem
        rows, footer = counts.TABLES[run][counts.NAMES.index(name)]
        records.append(
            {
                "run": run,
                "table": name,
                "uri_sha256": hashlib.sha256(uri.encode()).hexdigest(),
                "rows": rows,
                "duckdb_bytes": 8 + footer,
                "range_status": 206,
                "prefix_bytes": 4,
            }
        )
    return {
        "verified": True,
        "source_revision": SHA,
        "input_graph_rev": counts.gs.graph.input_graph_rev(graph),
        "snapshot_id": graph["snapshot_id"],
        "selection_sha256": counts.ALLOWLIST,
        "duckdb": duckdb.__version__,
        "tables": records,
        "scope": "public_prefix_and_footer_count_only",
        "scientific_admission": False,
    }


class PublicReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = counts.gs.graph.build_layered_graphrag(counts.gs.ROOT)
        cls.report = prefix_report(cls.graph)

    def test_tampered_scope_count_or_revision_fails_before_fetch(self):
        selected = keys.receiving_set(self.graph, self.report, SHA)
        self.assertEqual(set(selected), set(keys.AXES))
        self.assertEqual(sum(map(len, selected.values())), 16)
        for field, value in (
            ("selection_sha256", "a" * 64),
            ("source_revision", "b" * 40),
            ("scientific_admission", True),
            ("tables", self.report["tables"][:-1]),
        ):
            forged = dict(self.report, **{field: value})
            with self.subTest(field=field), self.assertRaises(ValueError):
                keys.receiving_set(self.graph, forged, SHA)
        with (
            patch.object(keys, "REVIEWED_BYTES", 1),
            self.assertRaisesRegex(ValueError, "Byte cap"),
        ):
            keys.receiving_set(self.graph, self.report, SHA)

    def test_actual_parquet_bytes_index_and_changed_objects(self):
        index = keys.source_index(keys.ms.plan())
        self.assertEqual(index.num_rows, 50)
        run = keys.METHYLATION
        with tempfile.TemporaryDirectory() as tmp:
            tables = small_tables(run)
            tables["source_index"] = index
            root = Path(tmp)
            group = {}
            paths = {}
            for name, rows in tables.items():
                path = root / f"{name}.parquet"
                table = rows if name == "source_index" else pa.Table.from_pylist(rows)
                parquet.write_table(table, path, compression="zstd")
                paths[name] = path
                group[name] = (SHA, {"sha256": keys.sha(path), "size_bytes": path.stat().st_size})

            def fetch(obj, revision, path):
                self.assertEqual(revision, SHA)
                self.assertEqual(obj, group[path.stem][1])
                path.write_bytes(paths[path.stem].read_bytes())
                return 1

            original = keys.check_keys

            def check_plan(db, *args):
                disabled = db.execute("SELECT current_setting('disabled_optimizers')").fetchone()[0]
                self.assertEqual(set(disabled.split(",")), {"join_order", "build_side_probe_side"})
                return original(db, *args)

            with (
                patch.dict(counts.TABLES, {run: tuple((n, 1) for n in (*sizes(run), 50))}),
                patch.object(keys, "check_keys", check_plan),
                patch.object(keys, "fetch", fetch),
            ):
                with tempfile.TemporaryDirectory() as dst:
                    result = keys.receive_group(Path(dst), run, group, versions)
                    self.assertEqual(result["joined_rows"], 6)
                    self.assertEqual(result["factual_index_rows"], 50)
                    self.assertEqual(result["objects"], 4)
                with (
                    tempfile.TemporaryDirectory() as dst,
                    patch.object(keys, "source_index", return_value=index.slice(1)),
                    self.assertRaisesRegex(ValueError, "Factual source index"),
                ):
                    keys.receive_group(Path(dst), run, group, versions)
                paths["features"].write_bytes(b"0" * group["features"][1]["size_bytes"])
                with (
                    tempfile.TemporaryDirectory() as dst,
                    self.assertRaisesRegex(ValueError, "Object identity"),
                ):
                    keys.receive_group(Path(dst), run, group, versions)
                del group["features"]
                with self.assertRaisesRegex(ValueError, "Unexpected object family"):
                    keys.receive_group(root, run, group, versions)

    def test_checkout_and_attempt_must_be_on_protected_main(self):
        env = dict(
            GITHUB_REPOSITORY="edithatogo/rare-venomics",
            GITHUB_ACTIONS="true",
            GITHUB_REPOSITORY_ID="1467227964",
            RUNNER_ENVIRONMENT="github-hosted",
            GITHUB_REF="refs/heads/main",
            GITHUB_REF_PROTECTED="true",
            GITHUB_SHA=SHA,
            GITHUB_EVENT_NAME="workflow_dispatch",
            GITHUB_RUN_ID="9",
            GITHUB_RUN_ATTEMPT="1",
        )
        with (
            patch.dict(os.environ, env),
            patch.object(keys.subprocess, "check_output", return_value=SHA),
        ):
            self.assertEqual(keys.context(), (SHA, 9, 1))
            for field, value in (
                ("GITHUB_EVENT_NAME", "pull_request"),
                ("GITHUB_REF_PROTECTED", "false"),
                ("GITHUB_SHA", "b" * 40),
                ("GITHUB_RUN_ATTEMPT", "01"),
                ("RUNNER_ENVIRONMENT", "self-hosted"),
                ("GITHUB_RUN_ID", "0"),
            ):
                with patch.dict(os.environ, {field: value}), self.assertRaises(ValueError):
                    keys.context()

    def test_clean_scratch_and_aggregate_only_output(self):
        paths = []

        def fake_receive(path, run, group, libs):
            self.assertTrue(path.is_dir())
            self.assertFalse(any(old.exists() for old in paths))
            paths.append(path)
            (path / "private-scratch").write_text("temporary")
            return {"publication_run_id": run}

        stdout = io.StringIO()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"RUNNER_TEMP": tmp}),
            patch.object(keys, "context", return_value=(SHA, 13, 2)),
            patch.object(keys, "read_record", side_effect=[self.graph, self.report]),
            patch.object(keys, "receive_group", side_effect=fake_receive),
            redirect_stdout(stdout),
        ):
            self.assertEqual(keys.main(), 0)
            self.assertFalse(any(Path(tmp).iterdir()))
        result = json.loads(stdout.getvalue())
        self.assertEqual(
            [row["publication_run_id"] for row in result["publications"]], sorted(keys.AXES)
        )
        self.assertFalse(result["scientific_admission"])
        self.assertFalse(result["participant_measurements"])
        self.assertFalse(result["cross_publication_linkage"])
        self.assertEqual(result["range_check_sha256"], keys.digest(self.report))
        self.assertEqual(result["attempt"], 2)
        self.assertNotIn(tmp, stdout.getvalue())

    def test_same_attempt_gold_receives_serialized_proof_with_simulated_reads(self):
        # The projection and table totals come from the pinned receipt. Replace
        # only the transport/DB step; exercise both JSON boundaries together.
        def observed(_folder, run, group, _versions):
            rows, samples, mappings, *index = (n for n, _ in counts.TABLES[run])
            return {
                "publication_run_id": run,
                "objects": len(group),
                "bytes_verified": sum(obj["size_bytes"] for _, obj in group.values()),
                "fetch_attempts": dict.fromkeys(group, 1),
                "factual_index_rows": sum(index),
                "joined_rows": rows,
                "sample_metadata_keys": samples,
                "feature_map_keys": mappings,
                "distinct_observation_keys": rows,
                "grain": "workbook_rows" if run == keys.WORKBOOKS else "complete_rectangle",
            }

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"RUNNER_TEMP": tmp}),
            patch.object(keys, "context", return_value=(SHA, 13, 2)),
            patch.object(counts, "SNAPSHOT", Path(tmp) / "graphrag-snapshot.json"),
            patch.object(keys, "REPORT", Path(tmp) / "silver-range-check.json"),
            patch.object(keys, "receive_group", side_effect=observed),
        ):
            counts.SNAPSHOT.write_text(json.dumps(self.graph))
            keys.REPORT.write_text(json.dumps(self.report))
            path = Path(tmp) / "silver-key-check.json"
            with path.open("w") as stream, redirect_stdout(stream):
                self.assertEqual(keys.main(), 0)
            tables, _ = keys.gold.silver_lineage(self.graph, self.report, SHA)
            receipt = keys.read_record(path)
            run = keys.gold.Run(SHA, 13, 2)
            self.assertEqual(
                keys.gold.silver_key_digest(Path(tmp), run, self.report, tables),
                keys.digest(receipt),
            )
            with self.assertRaisesRegex(ValueError, "Silver"):
                keys.gold.silver_key_digest(
                    Path(tmp), keys.gold.Run(SHA, 13, 3), self.report, tables
                )

    def test_failure_never_echoes_the_service_or_table_body(self):
        stdout = io.StringIO()
        with (
            patch.object(keys, "check", side_effect=ValueError("private detail")),
            redirect_stdout(stdout),
        ):
            self.assertEqual(keys.main(), 1)
        self.assertEqual(
            json.loads(stdout.getvalue()), {"verified": False, "failure_type": "ValueError"}
        )

    def test_workbook_projection_uses_source_rows_and_does_not_add_an_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = {}
            run = keys.WORKBOOKS
            for name, rows in small_tables(run).items():
                path = root / f"{name}.parquet"
                parquet.write_table(pa.Table.from_pylist(rows), path)
                group[name] = (SHA, {"sha256": keys.sha(path), "size_bytes": path.stat().st_size})

            def copy_workbook(obj, revision, destination):
                self.assertEqual(revision, SHA)
                destination.write_bytes((root / destination.name).read_bytes())
                return 2

            with (
                tempfile.TemporaryDirectory() as dst,
                patch.dict(counts.TABLES, {run: tuple((n, 1) for n in sizes(run))}),
                patch.object(keys, "fetch", side_effect=copy_workbook),
            ):
                result = keys.receive_group(Path(dst), run, group, versions)
            self.assertEqual(result["factual_index_rows"], 0)
            self.assertEqual(result["grain"], "workbook_rows")
            self.assertEqual(result["joined_rows"], 3)
            self.assertEqual(result["fetch_attempts"], dict.fromkeys(group, 2))

    def test_cli_refuses_non_hosted_execution(self):
        stdout = io.StringIO()
        with (
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
            redirect_stdout(stdout),
            self.assertRaises(SystemExit) as status,
        ):
            runpy.run_path(keys.__file__, run_name="__main__")
        self.assertEqual(status.exception.code, 1)
        self.assertEqual(
            json.loads(stdout.getvalue()), {"verified": False, "failure_type": "ValueError"}
        )

    def test_hosted_read_is_between_address_check_and_historical_attachment(self):
        workflow = counts.gs.ROOT / ".github/workflows/reusable-graphrag-build.yml"
        steps = yaml.safe_load(workflow.read_text())["jobs"]["graphrag-build"]["steps"]
        tests, reader, historical = (
            next(i for i, s in enumerate(steps) if text in s.get("run", ""))
            for text in ("test_verify_public_keys.py", "silver-key-check.json", "receive-result")
        )
        self.assertLess(tests, reader)
        self.assertLess(reader, historical)
        self.assertTrue(any("silver-range-check.json" in s.get("run", "") for s in steps[:tests]))
        step = steps[reader]
        for text in (
            "github.repository_id == '1467227964'",
            "github.ref == 'refs/heads/main'",
            "github.event_name == 'workflow_dispatch'",
            "github.event_name == 'schedule'",
        ):
            self.assertIn(text, step["if"])
        self.assertNotIn("pull_request", step["if"])
        self.assertNotIn("secrets.", str(step))
        self.assertEqual(step["env"]["HF_HUB_DISABLE_IMPLICIT_TOKEN"], "1")
        self.assertIn("timeout --signal=TERM --kill-after=10s 360s", step["run"])
        self.assertIn("set -euo pipefail", step["run"])
