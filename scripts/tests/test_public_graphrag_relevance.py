"""Bounded development controls for the existing GraphRAG retrieval API."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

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
                "status": "verified",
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
    layers[names[2]].update(bm25_index=bm25, dense_vectors=vectors)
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


def lexical_fixture(snapshot):
    """Synthetic zero-vector ablation of the existing ranker, not a new BM25 engine."""
    baseline = copy.deepcopy(snapshot)
    vectors = baseline["layers"]["layer_2_study_context"]["dense_vectors"]
    for key in vectors:
        vectors[key] = [0.0] * graph.EMBED_DIM
    return seal(baseline)


class TestPublicGraphRagDevelopment(unittest.TestCase):
    def test_exact_public_metadata_controls_with_and_without_hash_channel(self):
        snapshot = fixture()
        baseline = lexical_fixture(snapshot)
        for index in (snapshot, baseline):
            ok, errors = graph.verify_graph_gate(index)
            self.assertTrue(ok, errors)
            for query, expected in (
                ("admissionledger", "release:alpha"),
                ("populationledger", "release:beta"),
                ("costledger", "study:beta"),
            ):
                with self.subTest(query=query):
                    hits = graph.hybrid_query(index, query, top_k=5)
                    ids = [row["node_id"] for row in hits]
                    self.assertLessEqual(len(ids), 5)
                    self.assertEqual(len(ids), len(set(ids)))
                    self.assertIn(expected, ids)
                    self.assertEqual(hits, graph.hybrid_query(index, query, top_k=5))

    def test_empty_query_has_no_evidence(self):
        self.assertEqual(graph.hybrid_query(fixture(), "", top_k=5), [])

    def test_neighbor_identity_does_not_establish_verified_relationship(self):
        snapshot = fixture()
        hits = graph.hybrid_query(snapshot, "reviewledger", top_k=6)
        hit = next(row for row in hits if row["node_id"] == "study:alpha")
        self.assertIn("release:alpha", hit["neighbors"])
        self.assertIn("release:beta", hit["neighbors"])
        # The existing API exposes adjacency, including a held edge.
        # A consumer must consult its typed source edge before citing a relationship.
        edges = snapshot["layers"]["layer_2_study_context"]["edges"]
        supported = {
            edge["target"]
            for edge in edges
            if edge["source"] == "study:alpha" and edge["status"] == "verified"
        }
        self.assertEqual(supported, {"release:alpha"})
        self.assertNotIn("release:beta", supported)
        self.assertFalse(snapshot["scientific_admission"])
