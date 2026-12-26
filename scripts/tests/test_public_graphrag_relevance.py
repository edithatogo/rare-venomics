"""Bounded development controls for the existing GraphRAG retrieval API."""

from __future__ import annotations

import copy
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import layered_hybrid_graphrag as graph  # noqa: E402

EVALUATION = ROOT / "research/qualification/public-graphrag-relevance-2026-12-23/evaluate.py"


class TestCatalogueEvaluation(unittest.TestCase):
    def test_questions_exclude_judgments_and_match_the_frozen_public_subset(self):
        audit = runpy.run_path(str(EVALUATION))
        cases = audit["frozen"]()
        self.assertEqual(len(cases["candidate_ids"]), 23)
        self.assertEqual(len(cases["cases"]), 24)
        self.assertEqual(sum(q["split"] == "holdout" for q in cases["cases"]), 18)
        self.assertEqual(sum(not q["reader_a"] for q in cases["cases"]), 4)
        self.assertTrue(all(q["reader_a"] == q["reader_b"] for q in cases["cases"]))
        corpus, queries = audit["inputs"](cases, "a" * 64)
        self.assertEqual(corpus["documents"], [])
        self.assertEqual(len(queries["items"]), 24)
        for item in queries["items"]:
            self.assertEqual(set(item), {"id", "title", "current_text"})
        snapshot = graph.build_layered_graphrag(ROOT)
        self.assertEqual(len(audit["allowed_links"](snapshot, cases)), 37)
        cases["candidate_ids"].pop()
        with self.assertRaisesRegex(ValueError, "catalogue changed"):
            audit["allowed_links"](snapshot, cases)

    def test_typed_links_and_negative_cases_have_separate_denominators(self):
        audit = runpy.run_path(str(EVALUATION))
        file = "file." + "1" * 24
        cohort_id = "cohort.GSE123456"
        other = "cohort.GSE222222"
        links = {(cohort_id, file): ["proof"]}
        db = MagicMock()
        db.execute.return_value.fetchall.return_value = [(cohort_id,)]
        cases = {"candidate_ids": [cohort_id, other], "cases": []}
        rankings = {}
        with patch.object(
            graph,
            "hybrid_query",
            return_value=[{"node_id": "unlisted"}, {"node_id": other}, {"node_id": cohort_id}],
        ):
            for q, text, expected, split in (
                ("a", cohort_id, [1], "development"),
                ("b", file, [1], "holdout"),
                ("c", other + " " + file, [], "holdout"),
            ):
                cases["cases"].append(
                    {
                        "id": q,
                        "text": text,
                        "reader_a": expected,
                        "reader_b": expected,
                        "split": split,
                    }
                )
                rankings[q] = audit["shortlist"]({}, db, text, [], None, {cohort_id, other}, links)
        summary = audit["score"](cases, rankings, links)["holdout"]
        text = summary["lexical"]
        self.assertEqual(text["recall_at_5"], 1)
        self.assertEqual(text["precision_at_5"], 0.2)
        self.assertEqual(text["mrr_at_5"], 0.5)
        self.assertEqual(text["no_answer_false_positives"], 1)
        self.assertEqual(summary["file_traversal"]["no_answer_false_positives"], 0)
        self.assertEqual(summary["file_traversal"]["cited_relevant_files"], 1)
        self.assertEqual(rankings["b"]["file_traversal"]["ids"], [cohort_id])
        self.assertTrue(all(not method["citations"] for method in rankings["c"].values()))
        for mutation in (
            lambda r: r.pop("c"),
            lambda r: r["a"].pop("hybrid"),
            lambda r: r["b"]["lexical"]["ids"].append(cohort_id),
            lambda r: r["b"]["dense"]["ids"].append("unlisted"),
            lambda r: r["b"]["file_traversal"]["citations"][0].update(target="wrong"),
        ):
            changed = copy.deepcopy(rankings)
            mutation(changed)
            with self.assertRaises(ValueError):
                audit["score"](cases, changed, links)
        cases["cases"][-1]["reader_b"] = [1]
        with self.assertRaisesRegex(ValueError, "unresolved judgment"):
            audit["score"](cases, rankings, links)


def seal(snapshot):
    snapshot["snapshot_id"] = graph._canonical_sha256(
        {key: snapshot[key] for key in ("schema_version", "hub_repository", "layers")}
    )
    return snapshot


def fixture():
    """Invented records only; never an empirical or learned retrieval benchmark."""
    names = (
        "layer_0_provenance",
        "layer_1_biological_anchors",
        "layer_2_study_context",
    )
    groups = dict(
        zip(
            names,
            [
                [
                    {
                        "id": "release:alpha",
                        "label": "admissionledger",
                        "summary": "Published aggregate hospital admissions and suppressed cells",
                    },
                    {
                        "id": "release:beta",
                        "label": "populationledger",
                        "summary": "Area population counts, Census reference year",
                    },
                ],
                [
                    {
                        "id": "anchor:alpha",
                        "label": "Hospital encounter",
                        "summary": "Episodes, not unique people",
                    },
                    {
                        "id": "anchor:beta",
                        "label": "Geography",
                        "summary": "Published statistical area",
                    },
                ],
                [
                    {
                        "id": "study:alpha",
                        "label": "reviewledger",
                        "summary": "Documentation completeness, not clinical incidence",
                    },
                    {
                        "id": "study:beta",
                        "label": "costledger",
                        "summary": "Aggregate hospital costs, not prices",
                    },
                ],
            ],
            strict=True,
        )
    )
    edges = [
        [{"source": "release:alpha", "target": "anchor:alpha", "relation": "describes"}],
        [{"source": "release:beta", "target": "anchor:beta", "relation": "describes"}],
        [
            {
                "source": "study:alpha",
                "target": "release:alpha",
                "relation": "documented_source",
                "status": "confirmed",
                "evidence": ["invented.source"],
            },
            {
                "source": "study:alpha",
                "target": "release:beta",
                "relation": "candidate_denominator",
                "status": "held",
            },
        ],
    ]
    layers = {
        name: {"nodes": groups[name], "edges": layer_edges}
        for name, layer_edges in zip(names, edges, strict=True)
    }
    bm25, vectors = graph._build_indices(groups)
    layers[names[2]].update(
        bm25_index=bm25, dense_vectors=vectors, evidence=[{"id": "invented.source"}]
    )
    layers["layer_3_gold_results"] = {"schema_version": 1, "edges": [], "receipts": []}
    return seal(
        {
            "schema_version": 1,
            "hub_repository": "invented/public-fixture",
            "layers": layers,
            "graph_complete": True,
            "scientific_admission": False,
            "embedding_backend": "deterministic_hash_projection_v1",
        }
    )


class TestPublicGraphRagDevelopment(unittest.TestCase):
    def test_exact_public_metadata_controls_with_and_without_hash_channel(self):
        snapshot = fixture()
        ok, errors = graph.verify_graph_gate(snapshot)
        self.assertTrue(ok, errors)
        for mode in ("lexical", "dense", "hybrid"):
            for query, expected in (
                ("admissionledger", "release:alpha"),
                ("populationledger", "release:beta"),
                ("costledger", "study:beta"),
            ):
                with self.subTest(query=query, mode=mode):
                    hits = graph.hybrid_query(snapshot, query, mode=mode, top_k=5)
                    ids = [row["node_id"] for row in hits]
                    self.assertLessEqual(len(ids), 5)
                    self.assertEqual(len(ids), len(set(ids)))
                    self.assertIn(expected, ids)
                    self.assertEqual(hits, graph.hybrid_query(snapshot, query, mode=mode, top_k=5))

    def test_identifier_and_lexical_modes_do_not_mix_in_vectors(self):
        snapshot = fixture()
        with patch.object(graph, "_cosine", side_effect=AssertionError):
            self.assertEqual(graph.hybrid_query(snapshot, "study", mode="identifier"), [])
            self.assertEqual(graph.hybrid_query(snapshot, "inventedunknown", mode="lexical"), [])
            for mode, query in (("identifier", "study:alpha"), ("lexical", "reviewledger")):
                hits = graph.hybrid_query(snapshot, query, mode=mode)
                self.assertEqual([hit["node_id"] for hit in hits], ["study:alpha"])
        self.assertEqual(graph.hybrid_query(snapshot, "reviewledger", layers=[]), [])
        for options in (
            {"layers": ["layer_1_biological_anchors"] * 2},
            {"layers": ["layer_3_gold_results"]},
            {"mode": "other"},
            {"mode": "lexical", "query_vector": [0.0]},
            {"top_k": True},
        ):
            with self.assertRaises(ValueError):
                graph.hybrid_query(snapshot, "reviewledger", **options)

    def test_empty_query_has_no_evidence(self):
        self.assertEqual(graph.hybrid_query(fixture(), "", top_k=5), [])

    def test_held_and_unsupported_edges_are_absent_in_both_directions(self):
        snapshot = fixture()
        edges = snapshot["layers"]["layer_2_study_context"]["edges"]
        for change in (
            {"status": "held"},
            {"status": "rejected"},
            {"status": "unresolved"},
            {"status": "confirmed", "evidence": ["unregistered"]},
            {"status": "confirmed", "evidence": []},
            {"status": "confirmed"},
        ):
            edges[1] = edges[1] | change
            seal(snapshot)
            hit = graph.hybrid_query(snapshot, "study:alpha", mode="identifier")[0]
            self.assertEqual(hit["neighbors"], ["release:alpha"])
            self.assertNotIn("citations", hit)
            other = graph.hybrid_query(snapshot, "release:beta", mode="identifier")[0]
            self.assertNotIn("study:alpha", other["neighbors"])
        self.assertFalse(snapshot["scientific_admission"])
        with self.assertRaisesRegex(ValueError, "study evidence"):
            graph.hybrid_query(snapshot, "reviewledger", evidence_root=ROOT)

    def test_malformed_evidence_cannot_expose_a_neighbor(self):
        for rows in (
            None,
            {},
            [None],
            [{}],
            [{"id": ""}],
            [{"id": "  "}],
            [{"id": 2}],
            [{"id": "x"}] * 2,
        ):
            snapshot = fixture()
            study = snapshot["layers"]["layer_2_study_context"]
            study["evidence"] = rows
            study["edges"][0]["evidence"] = [""]
            seal(snapshot)
            with self.subTest(evidence=rows):
                self.assertFalse(graph.verify_graph_gate(snapshot)[0])
                with self.assertRaisesRegex(ValueError, "study evidence"):
                    graph.hybrid_query(snapshot, "study:alpha", mode="identifier")

    def test_citations_are_directed_and_require_exact_public_evidence(self):
        snapshot = graph.build_layered_graphrag(ROOT)
        study = snapshot["layers"]["layer_2_study_context"]
        edge = next(e for e in study["edges"] if e["relation"] == "in_cohort")
        evidence = {e["id"]: e for e in study["evidence"]}

        def lookup(node):
            return graph.hybrid_query(snapshot, node, mode="identifier", evidence_root=ROOT)[0]

        hit = lookup(edge["source"])
        self.assertEqual(
            hit["citations"],
            [
                {
                    "source": edge["source"],
                    "relation": edge["relation"],
                    "target": edge["target"],
                    "evidence": [evidence[i] for i in edge["evidence"]],
                }
            ],
        )
        self.assertNotIn(edge["source"], {x["target"] for x in lookup(edge["target"])["citations"]})
        self.assertEqual(hit["score"], 1.0)
        for target, key, changed in (
            (edge, "relation", "altered"),
            (edge, "status", "held"),
            (edge, "evidence", []),
            (study["evidence"][0], "sha256", "a" * 64),
            (study["nodes"][0], "attrs", {}),
            (study, "evidence_count", float(study["evidence_count"])),
        ):
            original = target[key]
            target[key] = changed
            seal(snapshot)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "study evidence"):
                lookup(edge["source"])
            target[key] = original
            seal(snapshot)
