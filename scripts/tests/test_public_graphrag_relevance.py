"""Bounded development controls for the existing GraphRAG retrieval API."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import layered_hybrid_graphrag as graph  # noqa: E402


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
