"""Offline boundary fixtures for biomedical graph export; no model quality is inferred."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graphrag_snapshot as snapshot

REVISION = "a" * 40
HUB_REVISION = "b" * 40
VECTOR = [1.0] + [0.0] * 383


def sealed(record):
    record["receipt_sha256"] = snapshot.dense.content_digest(record, "receipt_sha256")
    return record


def small_graph():
    layers = {}
    for index, name in enumerate(snapshot.LAYERS):
        layers[name] = {
            "nodes": [
                {
                    "id": f"node-{index}",
                    "kind": "fixture",
                    "label": f"Public metadata {index}",
                    "summary": "Synthetic source evidence only",
                }
            ],
            "edges": [
                {
                    "source": f"node-{index}",
                    "relation": "links",
                    "target": f"node-{(index + 1) % 3}",
                }
            ],
        }
    bm25, vectors = snapshot.graph._build_indices(
        {name: layer["nodes"] for name, layer in layers.items()}
    )
    layers[snapshot.LAYERS[2]].update(bm25_index=bm25, dense_vectors=vectors)
    layers["layer_3_gold_results"] = {"schema_version": 1, "edges": [], "receipts": []}
    result = {
        "schema_version": 1,
        "hub_repository": "invented/public-fixture",
        "layers": layers,
        "graph_complete": True,
        "scientific_admission": False,
        "zero_local_retention": True,
        "embedding_backend": "deterministic_hash_projection_v1",
    }
    result["snapshot_id"] = snapshot.graph._canonical_sha256(
        {key: result[key] for key in ("schema_version", "hub_repository", "layers")}
    )
    return result


class Schema:
    def __init__(self, fields):
        self.fields = fields

    def __eq__(self, other):
        return isinstance(other, Schema) and json.dumps(self.fields) == json.dumps(other.fields)


class Table:
    def __init__(self, rows, schema):
        self.rows = rows
        self.schema = schema

    def to_pylist(self):
        return self.rows


class ParquetFixture:
    """JSON-backed table double; actual Parquet qualification is a separate hosted gate."""

    expansion = 1024
    altered = False

    @staticmethod
    def write_table(table, stream, compression):
        if compression != "zstd":
            raise AssertionError("Unexpected serializer")
        stream.write(snapshot.canonical({"rows": table.rows, "schema": table.schema.fields}))

    def read_table(self, path):
        value = json.loads(path.read_bytes())
        rows = value["rows"]
        if self.altered:
            rows = rows[:-1]
        return Table(rows, Schema(value["schema"]))

    def ParquetFile(self, path):
        table = self.read_table(path)
        return SimpleNamespace(
            metadata=SimpleNamespace(
                num_rows=len(table.rows),
                num_row_groups=1,
                row_group=lambda _index: SimpleNamespace(total_byte_size=self.expansion),
            ),
            read=lambda: table,
        )


class Database:
    def __init__(self):
        self.joined = []
        self.commands = []
        self.views = {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def execute(self, sql):
        self.commands.append(sql)
        return self

    def fetchall(self):
        return self.joined

    def read_parquet(self, url):
        return SimpleNamespace(create_view=lambda name: self.views.update({name: url}))


class GraphSnapshotTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.root = snapshot.ROOT
        self.base = small_graph()
        self.sources = [{"path": "LICENSE", "size_bytes": 1, "sha256": "f" * 64}]
        build = mock.patch.object(snapshot.graph, "build_layered_graphrag", return_value=self.base)
        inventory = mock.patch.object(snapshot, "source_inventory", return_value=self.sources)
        self.real_inventory = snapshot.source_inventory
        build.start()
        inventory.start()
        self.addCleanup(build.stop)
        self.addCleanup(inventory.stop)
        self.prepared = snapshot.prepare_inputs(self.root, REVISION)
        self.cold = self.receipt(False)
        self.warm = self.receipt(True)
        self.parquet = ParquetFixture()
        self.database = Database()
        self.arrow = SimpleNamespace(
            __version__=snapshot.PYARROW_VERSION,
            string=lambda: "string",
            int32=lambda: "int32",
            float32=lambda: "float32",
            list_=lambda field, size: ("list", field, size),
            field=lambda name, kind, nullable: (name, kind, nullable),
            schema=Schema,
            Table=SimpleNamespace(from_pylist=lambda records, schema: Table(records, schema)),
        )
        self.duckdb = SimpleNamespace(
            __version__=snapshot.DUCKDB_VERSION, connect=lambda: self.database
        )
        libraries = mock.patch.object(
            snapshot, "projection_libraries", return_value=(self.arrow, self.parquet, self.duckdb)
        )
        self.real_libraries = snapshot.projection_libraries
        libraries.start()
        self.addCleanup(libraries.stop)

    def receipt(self, offline):
        spec = snapshot._expected_spec()
        documents = self.prepared["corpus"]["documents"]
        queries = self.prepared["queries"]["items"]
        return sealed(
            {
                "schema_version": 1,
                "corpus_sha256": self.prepared["corpus"]["corpus_sha256"],
                "queries_sha256": self.prepared["queries"]["queries_sha256"],
                "embedding_spec": spec,
                "documents": [{"id": row["id"], "vector": VECTOR.copy()} for row in documents],
                "queries": [{"id": row["id"], "vector": VECTOR.copy()} for row in queries],
                "quality_qualified": False,
                "quality_holds": [
                    "held_out_real_cases_not_qualified",
                    "onnx_reference_numerics_not_qualified",
                ],
                "diagnostics": {
                    "truncated_chunks": 0,
                    "maximum_original_chunk_tokens": 20,
                    "tokens_before_truncation": 100,
                    "tokens_after_truncation": 100,
                    "document_chunks": len(documents),
                    "query_chunks": len(queries),
                    "elapsed_seconds": 2.0,
                    "inference_seconds": 1.0,
                    "peak_rss_bytes": 1024,
                    "peak_rss_scope": "process_high_water_mark",
                    "runtime_versions": snapshot._runtime_versions(self.root),
                    "runtime_identity": {
                        "python": snapshot.ENCODER_PYTHON,
                        "platform": "linux",
                        "architecture": "x86_64",
                    },
                    "cache": {
                        "offline": offline,
                        "assets": [
                            {"name": name, **pin, "hit": offline}
                            for name, pin in spec["assets"].items()
                        ],
                    },
                },
            }
        )

    def generated(self, name="release"):
        return snapshot.generate(self.root, self.work / name, REVISION, self.cold, self.warm)

    def test_source_inventory_and_public_text_inputs_are_exact_and_bounded(self):
        actual = self.real_inventory(self.root)
        paths = [row["path"] for row in actual]
        self.assertEqual(paths, sorted(set(paths)))
        self.assertTrue(set(snapshot.CODE).issubset(paths))
        self.assertIn("research/registries/dataset-rights.json", paths)
        self.assertIn(
            snapshot.graph.sfl.received_public_aggregate(self.root)["receipt_path"], paths
        )
        self.assertIn(snapshot.graph.sfl.METHYLATION_RECEIPT, paths)
        self.assertIn(snapshot.graph.sfl.MULTIMODAL_RECEIPT, paths)
        self.assertIn(snapshot.graph.sfl.PROTEOMICS_RECEIPT, paths)
        for name in ("received_expression", "received_pgx_reference", "received_proteomics"):
            ref = snapshot.graph.sfl.received_publications(self.root)[name]
            assert ref is not None
            self.assertIn(ref["normalization_path"], paths)
            for release in ref["source_manifests"]:
                self.assertIn(f"research/releases/{release}/manifest.json", paths)
        self.assertIn(snapshot.graph.dbi.archive.CATALOGUE_PATH, paths)
        self.assertTrue(any(path.startswith("conductor/work-packages/") for path in paths))
        for row in actual:
            raw = (self.root / row["path"]).read_bytes()
            self.assertEqual(
                (len(raw), hashlib.sha256(raw).hexdigest()), (row["size_bytes"], row["sha256"])
            )
        corpus = self.prepared["corpus"]
        self.assertEqual(corpus["sources_sha256"], snapshot.digest(self.sources))
        self.assertEqual(corpus["source_graph_sha256"], self.base["snapshot_id"])
        self.assertEqual(corpus["scope"], "public_graph_metadata_only")
        self.assertEqual(len(corpus["documents"]), 3)
        self.assertEqual(
            corpus["corpus_sha256"], snapshot.dense.content_digest(corpus, "corpus_sha256")
        )
        with mock.patch.object(snapshot, "MAX_SOURCE_FILES", 1), self.assertRaises(ValueError):
            self.real_inventory(self.root)
        with mock.patch.object(snapshot, "MAX_ENCODER_RECEIPT_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "source metadata"):
                self.real_inventory(self.root)
        with mock.patch.object(snapshot, "MAX_NODES", 2), self.assertRaises(ValueError):
            snapshot.prepare_inputs(self.root, REVISION)
        with self.assertRaisesRegex(ValueError, "exact source"):
            snapshot.prepare_inputs(self.root, "main")
        self.base["scientific_admission"] = True
        with self.assertRaisesRegex(ValueError, "source graph"):
            snapshot.prepare_inputs(self.root, REVISION)

    def test_model_notices_match_all_pinned_bytes(self):
        spec = snapshot.dense.load_model_lock(snapshot.graph.DENSE_MODEL)
        for path, asset in (
            (snapshot.DIRECTORY + "/model-NOTICE.txt", "NOTICE.md"),
            (snapshot.DIRECTORY + "/model-BGE-LICENSE.txt", "LICENSE-BGE-MIT.txt"),
            ("LICENSE", "LICENSE"),
        ):
            raw = (self.root / path).read_bytes()
            self.assertEqual(len(raw), spec["assets"][asset]["size_bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), spec["assets"][asset]["sha256"])
        source = snapshot.read_record(self.root / snapshot.DIRECTORY / "model-source.json")
        self.assertEqual(source["model"], spec)
        self.assertFalse(source["metadata_observation"]["weights_downloaded_during_source_review"])
        self.assertTrue(all(value is False for value in source["acceptance"].values()))

    def test_complete_receipt_pair_checks_vectors_assets_runtime_and_query_parity(self):
        result = snapshot.validate_encoder_pair(self.prepared, self.cold, self.warm, self.root)
        self.assertEqual(result["maximum_absolute_replay_difference"], 0.0)
        self.assertEqual(len(result["vectors"]), 3)
        self.assertEqual(len(result["query_index_parity"]), 3)
        self.assertTrue(all(row["results"] for row in result["query_index_parity"]))
        self.assertFalse(result["quality_qualified"])
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(result["cold_receipt_sha256"], self.cold["receipt_sha256"])

    def test_resealed_receipts_cannot_change_identity_scope_assets_or_denominators(self):
        mutations = (
            lambda r: r.update(schema_version=True),
            lambda r: r.update(extra=True),
            lambda r: r.update(quality_qualified=True),
            lambda r: r.update(quality_holds=[]),
            lambda r: r.update(corpus_sha256="c" * 64),
            lambda r: r.update(queries_sha256="d" * 64),
            lambda r: r["embedding_spec"].update(model_key="another"),
            lambda r: r.update(diagnostics=None),
            lambda r: r["diagnostics"].update(cache=None),
            lambda r: r["diagnostics"].update(extra=1),
            lambda r: r["diagnostics"].update(peak_rss_scope="unknown"),
            lambda r: r["diagnostics"]["runtime_identity"].update(architecture="arm64"),
            lambda r: r["diagnostics"]["runtime_versions"].update(onnxruntime="unlocked"),
            lambda r: r["diagnostics"]["cache"].update(offline=False),
            lambda r: r["diagnostics"]["cache"]["assets"].pop(),
            lambda r: r["diagnostics"]["cache"]["assets"][0].update(hit=False),
            lambda r: r["diagnostics"].update(document_chunks=0),
            lambda r: r["diagnostics"].update(query_chunks=-1),
            lambda r: r["diagnostics"].update(elapsed_seconds=-1),
            lambda r: r["diagnostics"].update(inference_seconds=3),
            lambda r: r["diagnostics"].update(peak_rss_bytes=0),
            lambda r: r["diagnostics"].update(tokens_after_truncation=101),
            lambda r: r["documents"].pop(),
            lambda r: r["queries"].append(r["queries"][0].copy()),
            lambda r: r["queries"][0].update(id="unknown"),
            lambda r: r["queries"][0].update(extra=True),
            lambda r: r["documents"][0].update(vector=[0.0] * 384),
            lambda r: r["documents"][0].update(vector=[0.0, 1.0] + [0.0] * 382),
        )
        for mutation in mutations:
            value = copy.deepcopy(self.warm)
            mutation(value)
            sealed(value)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                snapshot.validate_encoder_pair(self.prepared, self.cold, value, self.root)
        value = copy.deepcopy(self.warm)
        value["receipt_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            snapshot.validate_encoder_pair(self.prepared, self.cold, value, self.root)
        for records in (None, [None], [{"id": "a", "vector": VECTOR}]):
            with self.assertRaises(ValueError):
                snapshot._vectors(records, ["b"])
        for value in (float("nan"), float("inf"), True):
            invalid = copy.deepcopy(self.warm)
            invalid["diagnostics"]["elapsed_seconds"] = value
            with self.assertRaises(ValueError):
                snapshot.validate_encoder_pair(self.prepared, self.cold, invalid, self.root)

    def test_truncation_hold_is_explicit_and_query_rank_or_score_drift_fails(self):
        for receipt in (self.cold, self.warm):
            receipt["diagnostics"]["truncated_chunks"] = 1
            receipt["quality_holds"].append("token_truncation_observed")
            sealed(receipt)
        result = snapshot.validate_encoder_pair(self.prepared, self.cold, self.warm, self.root)
        self.assertFalse(result["quality_qualified"])
        for second, reason in (
            ([{"node_id": "different", "score": 1.0}], "ranks"),
            ([{"node_id": "same", "score": 2.0}], "scores"),
        ):
            with (
                self.subTest(reason=reason),
                mock.patch.object(
                    snapshot.graph,
                    "hybrid_query",
                    side_effect=[[{"node_id": "same", "score": 1.0}], second],
                ),
                self.assertRaisesRegex(ValueError, reason),
            ):
                snapshot.validate_encoder_pair(self.prepared, self.cold, self.warm, self.root)

    def test_serialized_family_binds_source_runtime_method_and_preserves_holds(self):
        candidate = self.generated()
        graph, payloads = snapshot.validate_candidate(candidate, self.root)
        self.assertEqual(
            {path.name for path in (self.work / "release").iterdir()},
            {*snapshot.GENERATED_FILES, "manifest.json"},
        )
        self.assertEqual(len(payloads), 9)
        self.assertEqual(candidate["source_paths"], ["LICENSE"])
        self.assertEqual(
            candidate["publication_payload_sha256"],
            snapshot.digest(candidate["publication_objects"]),
        )
        self.assertFalse(candidate["publication_verified"])
        self.assertFalse(candidate["scientific_admission"])
        self.assertEqual(graph["embedding_backend"], snapshot.graph.DENSE_BACKEND)
        rows = snapshot._table_rows(graph)
        self.assertEqual(len(rows["nodes.parquet"]), candidate["node_vector_rows"])
        self.assertEqual(len(rows["dense-index.parquet"]), candidate["node_vector_rows"])
        self.assertEqual(len(rows["edges.parquet"]), 3)
        self.assertTrue(rows["lexical-index.parquet"])
        self.assertEqual(
            snapshot._schemas(self.arrow)["dense-index.parquet"].fields[1],
            ("vector", ("list", "float32", 384), False),
        )
        basis = graph["layers"][snapshot.LAYERS[2]]["snapshot_identity"]
        self.assertEqual(basis["source_revision"], REVISION)
        self.assertEqual(basis["sources"], self.sources)
        self.assertEqual(basis["encoder_runtime"]["python"], snapshot.ENCODER_PYTHON)
        self.assertEqual(basis["serialization"]["compression"], "zstd")
        self.assertFalse(basis["scientific_admission"])
        with self.assertRaises(FileExistsError):
            self.generated()
        with mock.patch.object(snapshot, "MAX_RELEASE_BYTES", 1), self.assertRaises(ValueError):
            self.generated("too-large")
        with mock.patch.object(snapshot, "MAX_NODES", 2), self.assertRaises(ValueError):
            snapshot._table_rows(graph)

    def test_timing_observations_do_not_change_payload_identity(self):
        first = self.generated("first")
        for receipt in (self.cold, self.warm):
            receipt["diagnostics"]["elapsed_seconds"] = 3.0
            sealed(receipt)
        second = self.generated("second")
        self.assertEqual(first["snapshot_id"], second["snapshot_id"])
        self.assertEqual(first["publication_objects"], second["publication_objects"])
        self.assertNotEqual(
            first["qualification"]["cold_receipt_sha256"],
            second["qualification"]["cold_receipt_sha256"],
        )
        changed = copy.deepcopy(self.prepared)
        changed["corpus"]["source_revision"] = "c" * 40
        one = snapshot._snapshot(
            self.prepared, {"node-0": VECTOR, "node-1": VECTOR, "node-2": VECTOR}, self.root
        )
        two = snapshot._snapshot(
            changed, {"node-0": VECTOR, "node-1": VECTOR, "node-2": VECTOR}, self.root
        )
        self.assertNotEqual(one["snapshot_id"], two["snapshot_id"])

    def test_missing_extra_changed_linked_and_resealed_objects_are_not_received(self):
        candidate = self.generated()
        output = self.work / "release"
        for field, value in (
            ("snapshot_id", "0" * 64),
            ("publication_objects", []),
            ("publication_payload_sha256", "0" * 64),
            ("node_vector_rows", True),
            ("row_limit", 1),
            ("source_paths", []),
            ("manifest", {}),
        ):
            altered = {**candidate, field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                snapshot.validate_candidate(altered, self.root)
        extra = output / "extra"
        extra.write_text("unselected")
        with self.assertRaisesRegex(ValueError, "family"):
            snapshot.validate_candidate(candidate, self.root)
        extra.unlink()
        path = output / "graph.json"
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with self.assertRaises(snapshot.pub.ReleaseError):
            snapshot.validate_candidate(candidate, self.root)
        path.write_bytes(original)
        path.unlink()
        path.symlink_to(output / "embedding.json")
        with self.assertRaises(ValueError):
            snapshot.validate_candidate(candidate, self.root)
        path.unlink()
        path.write_bytes(original)
        self.parquet.expansion = snapshot.MAX_ENCODER_RECEIPT_BYTES + 1
        with self.assertRaisesRegex(ValueError, "expansion"):
            snapshot.validate_candidate(candidate, self.root)
        self.parquet.expansion = 1
        self.parquet.altered = True
        with self.assertRaises(ValueError):
            snapshot.validate_candidate(candidate, self.root)

    def test_candidate_semantic_tables_not_only_hashes_are_checked(self):
        candidate = self.generated()
        output = self.work / "release"
        graph = snapshot.read_record(output / "graph.json")
        changed = snapshot.read_record(output / "nodes.parquet")
        changed["rows"][0]["summary"] = "Unreviewed alteration"
        (output / "nodes.parquet").write_bytes(snapshot.canonical(changed))
        manifest = candidate["manifest"]
        for item in manifest["objects"]:
            if item["source_path"] == "nodes.parquet":
                raw = (output / "nodes.parquet").read_bytes()
                item.update(size_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        raw = snapshot.canonical(manifest) + b"\n"
        (output / "manifest.json").write_bytes(raw)
        payloads = snapshot.pub.prepare(
            snapshot.pub.read_manifest(raw), raw, output, output, False, REVISION
        )
        candidate["publication_objects"] = snapshot._payload_identity(payloads)
        candidate["publication_payload_sha256"] = snapshot.digest(candidate["publication_objects"])
        with self.assertRaisesRegex(ValueError, "typed table"):
            snapshot.validate_candidate(candidate, self.root)
        self.assertTrue(snapshot.graph.verify_graph_gate(graph)[0])

    def remote_objects(self, candidate):
        graph, payloads = snapshot.validate_candidate(candidate, self.root)
        self.database.joined = [
            (identity, vector)
            for identity, vector in sorted(
                graph["layers"][snapshot.LAYERS[2]]["dense_vectors"].items()
            )
        ]
        files = {}
        remote = self.work / "remote"
        remote.mkdir(exist_ok=True)
        for index, payload in enumerate(payloads):
            path = remote / str(index)
            raw = (
                payload.content.read_bytes()
                if isinstance(payload.content, Path)
                else payload.content
            )
            path.write_bytes(raw)
            files[payload.path_in_repo] = path
        return files

    def qualify(self, candidate, files):
        def download(repository, path, revision):
            self.assertEqual(repository, snapshot.pub.HUB_REPOSITORY)
            self.assertEqual(revision, HUB_REVISION)
            return files[path]

        with (
            mock.patch.object(snapshot.pub, "public_download", side_effect=download) as reads,
            mock.patch.object(snapshot.pub, "verify_remote", return_value=[{"status": "verified"}]),
            mock.patch.object(
                snapshot.importlib, "import_module", return_value=SimpleNamespace(HfApi=mock.Mock())
            ),
        ):
            result = snapshot.qualify_remote(candidate, HUB_REVISION, self.root)
        return result, reads

    def test_remote_receiving_checks_all_nine_actual_objects_and_full_bounded_join(self):
        candidate = self.generated()
        files = self.remote_objects(candidate)
        result, reads = self.qualify(candidate, files)
        self.assertEqual(reads.call_count, 9)
        self.assertEqual(result["actual_object_bytes_verified"], 9)
        self.assertEqual(result["joined_rows"], 3)
        self.assertEqual(result["row_limit"], 2049)
        self.assertEqual(result["snapshot_id"], candidate["snapshot_id"])
        self.assertTrue(result["publication_verified"])
        self.assertTrue(result["remote_read_verified"])
        self.assertFalse(result["numerical_reference_qualified"])
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(self.database.commands[-1], snapshot.JOIN_SQL)
        self.assertTrue(
            all(f"/resolve/{HUB_REVISION}/" in url for url in self.database.views.values())
        )
        provenance = next(path for name, path in files.items() if name.endswith("/provenance.json"))
        provenance.write_bytes(b"changed provenance")
        with self.assertRaisesRegex(ValueError, "remote graph bytes"):
            self.qualify(candidate, files)
        files = self.remote_objects(candidate)
        self.database.joined = self.database.joined[:-1]
        with self.assertRaisesRegex(ValueError, "remote graph join"):
            self.qualify(candidate, files)
        with self.assertRaisesRegex(ValueError, "immutable"):
            snapshot.qualify_remote(candidate, "main", self.root)

    def test_learned_query_encodes_with_same_model_and_rejects_a_forged_spec(self):
        candidate = self.generated()
        indexed = snapshot.read_record(self.work / "release/graph.json")

        def encode(corpus, queries, cache, model, offline):
            self.assertEqual(corpus["documents"], [])
            self.assertEqual(queries["items"][0]["current_text"], "public metadata")
            self.assertEqual(model, snapshot.graph.DENSE_MODEL)
            self.assertTrue(offline)
            return {
                "embedding_spec": snapshot._expected_spec(),
                "queries": [{"id": "query", "vector": VECTOR.copy()}],
            }

        with mock.patch.object(snapshot.dense, "encode", side_effect=encode):
            result = snapshot.query(indexed, "public metadata", self.work / "cache")
            dense = snapshot.query(indexed, "public metadata", self.work / "cache", mode="dense")
            with self.assertRaisesRegex(ValueError, "study evidence"):
                snapshot.query(
                    indexed, "public metadata", self.work / "cache", evidence_root=self.root
                )
        self.assertEqual(result["mode"], "hybrid")
        self.assertEqual(dense["mode"], "dense")
        self.assertEqual(dense["query_sha256"], result["query_sha256"])
        self.assertTrue(dense["results"])
        self.assertTrue(all("citations" not in hit for hit in dense["results"]))
        with self.assertRaisesRegex(ValueError, "vector ranking"):
            snapshot.query(indexed, "public metadata", self.work / "cache", mode="identifier")
        self.assertEqual(result["snapshot_id"], candidate["snapshot_id"])
        self.assertTrue(result["results"])
        self.assertFalse(result["scientific_admission"])
        with mock.patch.object(snapshot.dense, "encode", return_value={"embedding_spec": {}}):
            with self.assertRaisesRegex(ValueError, "query model"):
                snapshot.query(indexed, "public metadata", self.work / "cache")
        with self.assertRaisesRegex(ValueError, "learned-query"):
            snapshot.query(self.base, "public metadata", self.work / "cache")
        with self.assertRaisesRegex(ValueError, "bound"):
            snapshot.query(indexed, "", self.work / "cache")
        indexed["scientific_admission"] = True
        with self.assertRaisesRegex(ValueError, "graph gate"):
            snapshot.query(indexed, "public metadata", self.work / "cache")

    def test_runtime_and_path_boundaries_fail_before_optional_execution(self):
        modules = {"pyarrow": self.arrow, "pyarrow.parquet": self.parquet, "duckdb": self.duckdb}
        with mock.patch.object(snapshot.importlib, "import_module", side_effect=modules.get):
            self.assertEqual(self.real_libraries(), (self.arrow, self.parquet, self.duckdb))
            self.arrow.__version__ = "wrong"
            with self.assertRaisesRegex(ValueError, "serializer runtime"):
                self.real_libraries()
        with mock.patch.object(snapshot, "_file", return_value=b"unlocked"):
            with self.assertRaisesRegex(ValueError, "reviewed encoder runtime"):
                snapshot._runtime_versions(self.root)
        for name in ("../LICENSE", "/LICENSE", "a//b", "a/./b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                snapshot._file(self.root, name)
        path = self.work / "record.json"
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b"[]"):
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                snapshot.read_record(path)
        path.write_text("{}")
        with self.assertRaisesRegex(ValueError, "limit"):
            snapshot.read_record(path, 1)
        link = self.work / "link"
        link.symlink_to(path)
        with self.assertRaisesRegex(ValueError, "symlink"):
            snapshot.read_record(link)
        with self.assertRaisesRegex(ValueError, "bound"):
            snapshot.write_object(self.work / "empty", b"")
        with self.assertRaisesRegex(ValueError, "external"):
            snapshot.generate(
                self.root, self.root / "untracked-graph-output", REVISION, self.cold, self.warm
            )
        self.assertFalse((self.root / "untracked-graph-output").exists())

    def test_cli_prepares_generates_queries_and_preserves_existing_paths(self):
        inputs = self.work / "inputs"
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(
                snapshot.main(
                    ["prepare-inputs", "--source-revision", REVISION, "--output-dir", str(inputs)]
                ),
                0,
            )
        self.assertEqual(
            {p.name for p in inputs.iterdir()}, {"graph-input.json", "corpus.json", "queries.json"}
        )
        cold, warm = self.work / "cold.json", self.work / "warm.json"
        cold.write_text(json.dumps(self.cold))
        warm.write_text(json.dumps(self.warm))
        release = self.work / "cli-release"
        args = [
            "generate",
            "--source-revision",
            REVISION,
            "--output-dir",
            str(release),
            "--cold-receipt",
            str(cold),
            "--warm-receipt",
            str(warm),
        ]
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(snapshot.main(args), 0)
        graph_path = release / "graph.json"
        original = graph_path.read_bytes()
        with (
            mock.patch.object(snapshot, "query", return_value={"results": []}),
            mock.patch("sys.stdout", new_callable=io.StringIO),
        ):
            self.assertEqual(
                snapshot.main(
                    [
                        "query",
                        "--snapshot",
                        str(graph_path),
                        "--cache-dir",
                        str(self.work / "cache"),
                        "--offline",
                        "--query",
                        "metadata",
                    ]
                ),
                0,
            )
        for invalid in (
            args,
            ["prepare-inputs"],
            ["query"],
            ["generate", "--source-revision", REVISION, "--output-dir", str(self.work / "missing")],
            [
                "generate",
                "--source-revision",
                REVISION,
                "--output-dir",
                str(self.work / "same"),
                "--cold-receipt",
                str(cold),
                "--warm-receipt",
                str(cold),
            ],
        ):
            with self.subTest(args=invalid), mock.patch("sys.stderr", new_callable=io.StringIO):
                self.assertEqual(snapshot.main(invalid), 1)
        self.assertEqual(graph_path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
