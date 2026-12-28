"""Test retrieval mechanics with synthetic vectors, not model-quality claims."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dense_retrieval as dense

Record = dict[str, Any]


def fixture() -> tuple[Record, Record, Record]:
    corpus = dense.sealed(
        {
            "schema_version": 1,
            "documents": [
                {"id": "package:WP-A-01", "kind": "package", "title": "needle", "text": "needle"},
                {"id": "package:WP-B-01", "kind": "package", "title": "meaning", "text": "concept"},
                {"id": "package:WP-C-01", "kind": "package", "title": "third", "text": "other"},
            ],
        },
        "corpus_sha256",
    )
    queries = dense.sealed(
        {
            "schema_version": 1,
            "evaluation_scope": dense.SCOPE,
            "items": [
                {
                    "id": "q1",
                    "title": "needle",
                    "current_text": "",
                    "relevant_ids": ["package:WP-B-01"],
                },
                {"id": "q2", "title": "unjudged", "current_text": "", "relevant_ids": []},
            ],
        },
        "queries_sha256",
    )
    receipt = dense.sealed(
        {
            "schema_version": 1,
            "corpus_sha256": corpus["corpus_sha256"],
            "queries_sha256": queries["queries_sha256"],
            "embedding_spec": {"dimensions": 2},
            "documents": [
                {"id": "package:WP-A-01", "vector": [-1.0, 0.0]},
                {"id": "package:WP-B-01", "vector": [1.0, 0.0]},
                {"id": "package:WP-C-01", "vector": [0.0, 1.0]},
            ],
            "queries": [
                {"id": "q1", "vector": [1.0, 0.0]},
                {"id": "q2", "vector": [0.0, 1.0]},
            ],
        },
        "receipt_sha256",
    )
    return corpus, queries, receipt


def bind_queries(queries: Record, receipt: Record) -> tuple[Record, Record]:
    queries = dense.sealed(queries, "queries_sha256")
    receipt = dense.sealed(
        {**receipt, "queries_sha256": queries["queries_sha256"]}, "receipt_sha256"
    )
    return queries, receipt


def make_repo(root: Path, *, split: bool = True) -> Path:
    package: Record = {
        "id": "WP-A-01",
        "objective": "needle objective",
        "status": "active",
        "acceptance": ["verified outcome"],
    }
    manifest: Record = {"schema_version": 1, "repository": "example/project"}
    if split:
        manifest["packages_dir"] = "conductor/work-packages"
        source = root / "conductor/work-packages/WP-A-01.json"
        dense.write_json(source, package)
    else:
        manifest["packages"] = [package]
        source = root / dense.MANIFEST_PATH
    dense.write_json(root / dense.MANIFEST_PATH, manifest)
    return source


class RetrievalTests(unittest.TestCase):
    def test_dense_only_candidate_enters_full_corpus_hybrid(self) -> None:
        corpus, queries, receipt = fixture()
        report = dense.retrieve(corpus, queries, receipt, top_k=2)
        row = report["items"][0]
        self.assertEqual(row["lexical"], ["package:WP-A-01"])
        self.assertEqual(row["dense"], ["package:WP-B-01", "package:WP-C-01"])
        self.assertIn("package:WP-B-01", row["hybrid"])
        self.assertEqual(len(report["complete_scores"]["q1"]), 3)
        self.assertEqual(report["complete_scores"]["q1"]["package:WP-A-01"], -1.0)
        self.assertFalse(report["writes_performed"])
        self.assertEqual(report["labels_applied"], [])
        self.assertNotIn("current_text", json.dumps(report))

    def test_advisory_development_scope_survives_retrieval_and_evaluation(self) -> None:
        corpus, queries, receipt = fixture()
        queries["evaluation_scope"] = dense.ADVISORY_SCOPE
        queries, receipt = bind_queries(queries, receipt)
        report = dense.retrieve(corpus, queries, receipt)
        self.assertEqual(report["evaluation_scope"], dense.ADVISORY_SCOPE)
        evaluation = dense.evaluate(report, queries)
        self.assertEqual(evaluation["evaluation_scope"], dense.ADVISORY_SCOPE)
        self.assertFalse(evaluation["held_out"])
        self.assertFalse(evaluation["label_writing_qualified"])
        report["evaluation_scope"] = dense.SCOPE
        with self.assertRaisesRegex(ValueError, "Report and queries differ"):
            dense.evaluate(dense.sealed(report, "report_sha256"), queries)

    def test_exact_package_survives_semantic_disagreement(self) -> None:
        corpus, queries, receipt = fixture()
        queries["items"][0]["current_text"] = "Inspect wp-a-01 and WP-UNKNOWN-01"
        queries, receipt = bind_queries(queries, receipt)
        row = dense.retrieve(corpus, queries, receipt, top_k=1)["items"][0]
        for method in ("lexical", "dense", "hybrid"):
            self.assertEqual(row[method], ["package:WP-A-01"])
        self.assertEqual(row["unresolved_package_ids"], ["WP-UNKNOWN-01"])

    def test_track_only_is_not_exact_and_exact_overflow_rejected(self) -> None:
        corpus, queries, receipt = fixture()
        queries["items"][0]["current_text"] = "T00 operations"
        queries, receipt = bind_queries(queries, receipt)
        self.assertEqual(dense.retrieve(corpus, queries, receipt)["items"][0]["exact_ids"], [])
        queries["items"][0]["current_text"] = "WP-A-01 WP-B-01"
        queries, receipt = bind_queries(queries, receipt)
        with self.assertRaisesRegex(ValueError, "budget"):
            dense.retrieve(corpus, queries, receipt, top_k=1)

    def test_fusion_ties_are_stable_and_exact_is_first(self) -> None:
        self.assertEqual(dense.reciprocal_rank_fusion(["a"], ["b"], top_k=2), ["a", "b"])
        self.assertEqual(
            dense.reciprocal_rank_fusion(["a"], ["b"], top_k=2, exact_ids=["c"]), ["c", "a"]
        )
        with self.assertRaises(ValueError):
            dense.reciprocal_rank_fusion(["a", "a"], [])
        for budget in (0, True, dense.MAX_DOCUMENTS + 1):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                dense.reciprocal_rank_fusion(["a"], ["b"], top_k=budget)

    def test_digest_binding_and_duplicate_document_ids(self) -> None:
        for target in (0, 1, 2):
            values = list(fixture())
            values[target]["altered"] = True
            with self.subTest(target=target), self.assertRaises(ValueError):
                dense.retrieve(*values)
        corpus, queries, receipt = fixture()
        receipt["queries_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "match"):
            dense.retrieve(corpus, queries, dense.sealed(receipt, "receipt_sha256"))
        corpus["documents"].append(copy.deepcopy(corpus["documents"][0]))
        with self.assertRaises(ValueError):
            dense.validate_corpus(dense.sealed(corpus, "corpus_sha256"))

    def test_invalid_vectors_and_dimension_are_rejected(self) -> None:
        for vector in ([0.0, 0.0], [2.0, 0.0], [True, 0.0], [1.0], ["one", 0.0]):
            corpus, queries, receipt = fixture()
            receipt["documents"][0]["vector"] = vector
            with self.subTest(vector=vector), self.assertRaises(ValueError):
                dense.retrieve(corpus, queries, dense.sealed(receipt, "receipt_sha256"))
        for dimension in (0, True, 3, dense.MAX_DIMENSIONS + 1):
            corpus, queries, receipt = fixture()
            receipt["embedding_spec"]["dimensions"] = dimension
            with self.subTest(dimension=dimension), self.assertRaises(ValueError):
                dense.retrieve(corpus, queries, dense.sealed(receipt, "receipt_sha256"))
        with self.assertRaises(ValueError):
            dense.sealed({"value": math.nan}, "digest")

    def test_vector_coverage_is_exact(self) -> None:
        for alteration in ("missing", "duplicate", "unknown"):
            corpus, queries, receipt = fixture()
            if alteration == "missing":
                receipt["documents"].pop()
            elif alteration == "duplicate":
                receipt["queries"][1] = receipt["queries"][0]
            else:
                receipt["documents"][0]["id"] = "unknown"
            with self.subTest(alteration=alteration), self.assertRaises(ValueError):
                dense.retrieve(corpus, queries, dense.sealed(receipt, "receipt_sha256"))

    def test_evaluation_uses_only_positive_relevance(self) -> None:
        corpus, queries, receipt = fixture()
        queries["items"][0]["relevant_ids"].append("package:WP-C-01")
        queries, receipt = bind_queries(queries, receipt)
        evaluation = dense.evaluate(dense.retrieve(corpus, queries, receipt, top_k=2), queries)
        self.assertEqual(evaluation["judged_queries"], 1)
        self.assertEqual(evaluation["unjudged_queries"], 1)
        self.assertEqual(evaluation["metrics"]["dense"], {"mean_recall_at_k": 1.0, "mrr": 1.0})
        self.assertEqual(evaluation["metrics"]["hybrid"], {"mean_recall_at_k": 0.5, "mrr": 0.5})
        self.assertFalse(evaluation["label_writing_qualified"])
        self.assertFalse(evaluation["held_out"])
        self.assertNotIn("accuracy", json.dumps(evaluation))
        self.assertEqual(evaluation["items"][1]["judgement"], "unjudged")

    def test_no_judgements_yield_null_metrics(self) -> None:
        corpus, queries, receipt = fixture()
        queries["items"][0]["relevant_ids"] = []
        queries, receipt = bind_queries(queries, receipt)
        result = dense.evaluate(dense.retrieve(corpus, queries, receipt), queries)
        self.assertEqual(result["judged_queries"], 0)
        self.assertEqual(result["metrics"]["dense"], {"mean_recall_at_k": None, "mrr": None})

    def test_bad_report_coverage_and_unknown_relevance(self) -> None:
        corpus, queries, receipt = fixture()
        report = dense.retrieve(corpus, queries, receipt)
        report["items"].pop()
        with self.assertRaises(ValueError):
            dense.evaluate(dense.sealed(report, "report_sha256"), queries)
        queries["items"][0]["relevant_ids"] = ["missing"]
        queries, receipt = bind_queries(queries, receipt)
        with self.assertRaises(ValueError):
            dense.retrieve(corpus, queries, receipt)

    def test_invalid_corpus_and_query_contracts(self) -> None:
        for field, value, message in (
            ("schema_version", 2, "Unsupported schema"),
            ("documents", [], "Invalid documents count"),
            ("documents", ["invalid"], "Invalid documents row"),
        ):
            corpus, _, _ = fixture()
            corpus[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, message):
                dense.validate_corpus(dense.sealed(corpus, "corpus_sha256"))
        corpus, queries, _ = fixture()
        corpus["documents"][0]["kind"] = "unsupported"
        with self.assertRaisesRegex(ValueError, "Invalid document kind"):
            dense.validate_corpus(dense.sealed(corpus, "corpus_sha256"))
        queries["evaluation_scope"] = "unsupported"
        with self.assertRaisesRegex(ValueError, "public development"):
            dense.validate_queries(dense.sealed(queries, "queries_sha256"))
        corpus, queries, receipt = fixture()
        receipt["embedding_spec"] = None
        with self.assertRaisesRegex(ValueError, "Missing embedding specification"):
            dense.retrieve(corpus, queries, dense.sealed(receipt, "receipt_sha256"))

    def test_empty_lexical_tokens_and_invalid_rankings(self) -> None:
        corpus, queries, receipt = fixture()
        queries["items"][0]["title"] = "!"
        queries, receipt = bind_queries(queries, receipt)
        report = dense.retrieve(corpus, queries, receipt, top_k=1)
        self.assertEqual(report["items"][0]["lexical"], [])
        evaluation = dense.evaluate(report, queries)
        self.assertEqual(evaluation["metrics"]["lexical"]["mrr"], 0.0)
        report["items"][0]["lexical"] = ["unknown"]
        with self.assertRaisesRegex(ValueError, "Invalid report ranking"):
            dense.evaluate(dense.sealed(report, "report_sha256"), queries)
        report["queries_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Report and queries differ"):
            dense.evaluate(dense.sealed(report, "report_sha256"), queries)
        report["queries_sha256"] = queries["queries_sha256"]
        report["document_ids"] = ["package:WP-A-01"]
        with self.assertRaisesRegex(ValueError, "Unknown relevance identifier"):
            dense.evaluate(dense.sealed(report, "report_sha256"), queries)


class InputTests(unittest.TestCase):
    def test_canonical_hash_is_order_independent_finite_and_unicode(self) -> None:
        self.assertEqual(
            dense.content_digest({"b": "λ", "a": 1}, "hash"),
            dense.content_digest({"a": 1, "b": "λ", "hash": "ignored"}, "hash"),
        )
        self.assertEqual(
            dense.content_digest({"a": 1}, "hash"), hashlib.sha256(b'{"a":1}').hexdigest()
        )

    def test_json_rejects_duplicate_nonfinite_and_nonobject_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for raw in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1e999}', "[]"):
                path.write_text(raw, encoding="utf-8")
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    dense.read_json(path)
            path.write_bytes(b" " * (dense.MAX_JSON_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "bound"):
                dense.read_json(path)

    def test_io_refuses_overwrite_symlinks_and_fifo(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "file.json"
            dense.write_json(path, {"good": True})
            self.assertEqual(dense.read_json(path), {"good": True})
            with self.assertRaises(ValueError):
                dense.write_json(path, {})
            link = root / "link.json"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                dense.read_json(link)
            with self.assertRaises(ValueError):
                dense.write_json(link, {})
            folder = root / "folder"
            folder.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                dense.write_json(folder / "new.json", {})
            if hasattr(os, "mkfifo"):
                fifo = root / "fifo"
                os.mkfifo(fifo)
                with self.assertRaises(ValueError):
                    dense.read_json(fifo)

    def test_package_byte_budget_preserves_both_views(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = make_repo(root)
            payload = source.read_bytes().ljust(1024 * 1024)
            source.write_bytes(payload)
            for advisory in (False, True):
                corpus = dense.build_corpus(root, advisory=advisory)
                doc = corpus["documents"][0]
                self.assertEqual(doc["source_sha256"], hashlib.sha256(payload).hexdigest())
                self.assertEqual(doc["text"], "needle objective\nverified outcome")
            source.write_bytes(payload + b" ")
            with self.assertRaisesRegex(ValueError, "exceeds byte bound"):
                dense.build_corpus(root)
            source.write_bytes(payload.rstrip()[:-1])
            with self.assertRaises(json.JSONDecodeError):
                dense.build_corpus(root)

    def test_package_total_precedes_parsing_the_excess_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = make_repo(root)
            extra = source.with_name("WP-B-01.json")
            other = source.read_bytes().replace(b"WP-A-01", b"WP-B-01")
            extra.write_bytes(other)
            with patch.object(dense, "MAX_JSON_BYTES", source.stat().st_size + len(other)):
                self.assertEqual(len(dense.build_corpus(root)["documents"]), 2)
                extra.write_bytes(other + b"x")
                with self.assertRaisesRegex(ValueError, "package bytes exceed the total bound"):
                    dense.build_corpus(root)

    def test_split_and_monolithic_corpus_bind_actual_source(self) -> None:
        for split in (True, False):
            with self.subTest(split=split), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = make_repo(root, split=split)
                with patch.object(dense, "load_manifest", wraps=dense.load_manifest) as loader:
                    corpus = dense.build_corpus(root)
                loader.assert_called_once_with(root)
                document = corpus["documents"][0]
                self.assertEqual(document["id"], "package:WP-A-01")
                self.assertIn("verified outcome", document["text"])
                self.assertEqual(
                    document["source_sha256"], hashlib.sha256(source.read_bytes()).hexdigest()
                )
                self.assertIsNone(document["source_url"])

    def test_dirty_sources_cannot_claim_commit_url(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = make_repo(root)
            raw = source.read_bytes()
            with patch.object(dense, "_git", side_effect=[b"a" * 40, raw]):
                url = dense.build_corpus(root)["documents"][0]["source_url"]
                self.assertIn("/" + "a" * 40 + "/", url)
            with patch.object(dense, "_git", side_effect=[b"a" * 40, b"different"]):
                document = dense.build_corpus(root)["documents"][0]
                self.assertIsNone(document["source_url"])
                self.assertEqual(document["source_sha256"], hashlib.sha256(raw).hexdigest())

    def test_catalogue_adds_shared_ids_and_rejects_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repo(root)
            catalogue = root / "catalogue.json"
            candidate = {
                "id": "label:area:t00",
                "kind": "label",
                "title": "assurance",
                "text": "checks",
            }
            dense.write_json(catalogue, {"candidates": [candidate]})
            documents = dense.build_corpus(root, catalogue)["documents"]
            self.assertEqual(documents[-1]["id"], candidate["id"])
            candidate["id"] = "package:WP-A-01"
            catalogue.write_text(json.dumps({"candidates": [candidate]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                dense.build_corpus(root, catalogue)

    def test_manifest_traversal_and_package_mismatch_fail(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = make_repo(root)
            package = dense.read_json(source)
            package["id"] = "WP-DIFFERENT-01"
            source.write_text(json.dumps(package), encoding="utf-8")
            with self.assertRaises(ValueError):
                dense.build_corpus(root)
            manifest = dense.read_json(root / dense.MANIFEST_PATH)
            manifest["packages_dir"] = "../outside"
            (root / dense.MANIFEST_PATH).write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(ValueError):
                dense.build_corpus(root)

    def test_cli_round_trip_and_conflicting_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repo(root)
            cases = root / "cases.json"
            dense.write_json(
                cases,
                {
                    "items": [
                        {
                            "id": "q",
                            "title": "needle",
                            "current_text": "",
                            "relevant_ids": ["package:WP-A-01"],
                        }
                    ]
                },
            )
            corpus_path, queries_path = root / "corpus.json", root / "queries.json"
            self.assertEqual(
                dense.main(
                    [
                        "prepare",
                        "--repo-root",
                        str(root),
                        "--cases",
                        str(cases),
                        "--corpus-output",
                        str(corpus_path),
                        "--queries-output",
                        str(queries_path),
                    ]
                ),
                0,
            )
            corpus, queries = dense.read_json(corpus_path), dense.read_json(queries_path)
            embeddings = root / "vectors.json"
            dense.write_json(
                embeddings,
                dense.sealed(
                    {
                        "schema_version": 1,
                        "corpus_sha256": corpus["corpus_sha256"],
                        "queries_sha256": queries["queries_sha256"],
                        "embedding_spec": {"dimensions": 1},
                        "documents": [{"id": "package:WP-A-01", "vector": [1.0]}],
                        "queries": [{"id": "q", "vector": [1.0]}],
                    },
                    "receipt_sha256",
                ),
            )
            report, evaluation = root / "report.json", root / "evaluation.json"
            self.assertEqual(
                dense.main(
                    [
                        "retrieve",
                        "--corpus",
                        str(corpus_path),
                        "--queries",
                        str(queries_path),
                        "--embeddings",
                        str(embeddings),
                        "--output",
                        str(report),
                    ]
                ),
                0,
            )
            self.assertEqual(
                dense.main(
                    [
                        "evaluate",
                        "--report",
                        str(report),
                        "--queries",
                        str(queries_path),
                        "--output",
                        str(evaluation),
                    ]
                ),
                0,
            )
            self.assertEqual(dense.read_json(evaluation)["metrics"]["dense"]["mrr"], 1.0)
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                dense.main(
                    [
                        "prepare",
                        "--repo-root",
                        str(root),
                        "--cases",
                        str(cases),
                        "--corpus-output",
                        str(root / "same.json"),
                        "--queries-output",
                        str(root / "same.json"),
                    ]
                )
            self.assertEqual(error.exception.code, 2)
            self.assertFalse((root / "same.json").exists())

    def test_preparation_preserves_declared_advisory_development_scope(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repo(root)
            _, queries, _ = fixture()
            queries["evaluation_scope"] = dense.ADVISORY_SCOPE
            for item in queries["items"]:
                item["relevant_ids"] = []
            queries = dense.sealed(queries, "queries_sha256")
            _, prepared = dense.prepare(root, queries)
            self.assertEqual(prepared, queries)

    def test_manifest_and_catalogue_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = make_repo(root)
            manifest_path = root / dense.MANIFEST_PATH
            manifest = dense.read_json(manifest_path)
            manifest_path.write_text(
                json.dumps({**manifest, "repository": "invalid"}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "Invalid repository"):
                dense.build_corpus(root)
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            unexpected = source.parent / "notes.txt"
            unexpected.write_text("extra", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unexpected package directory entry"):
                dense.build_corpus(root)
            unexpected.unlink()
            with patch.object(dense, "load_manifest", return_value={"packages": []}):
                with self.assertRaisesRegex(ValueError, "Manifest changed"):
                    dense.build_corpus(root)
            catalogue = root / "catalogue.json"
            dense.write_json(
                catalogue,
                {"candidates": [{"id": "package:WP-Z-01", "kind": "package"}]},
            )
            with self.assertRaisesRegex(ValueError, "only labels and precedents"):
                dense.build_corpus(root, catalogue)
            source.unlink()
            with self.assertRaisesRegex(ValueError, "Invalid package count"):
                dense.build_corpus(root)

    def test_git_unavailable_and_sealed_case_preparation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repo(root)
            _, queries, _ = fixture()
            queries["items"][0]["relevant_ids"] = ["package:WP-A-01"]
            queries = dense.sealed(queries, "queries_sha256")
            with patch.object(dense.subprocess, "run", side_effect=OSError("unavailable")):
                corpus, prepared = dense.prepare(root, queries)
            self.assertIsNone(corpus["documents"][0]["source_url"])
            self.assertEqual(prepared, queries)
            queries["items"][0]["relevant_ids"] = ["unknown"]
            queries = dense.sealed(queries, "queries_sha256")
            with self.assertRaisesRegex(ValueError, "unknown document"):
                dense.prepare(root, queries)
            with self.assertRaisesRegex(ValueError, "public development"):
                dense.prepare(root, {"evaluation_scope": "unsupported"})


if __name__ == "__main__":
    unittest.main()
