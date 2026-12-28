"""Synthetic public identifier checks. No provider access or measurement values."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import factorial_pipeline as fp  # noqa: E402
import gold_result_index as gold  # noqa: E402
import graphrag_snapshot as snapshot  # noqa: E402
import silver_gene_identifiers as genes  # noqa: E402


def fixture(i, symbol, numeric, alias="", previous=""):
    return {
        "hgnc_id": "HGNC:" + str(i),
        "status": "Approved",
        "symbol": symbol,
        "entrez_id": numeric,
        "alias_symbol": alias,
        "prev_symbol": previous,
    }


def feature(key):
    return {
        "dataset_id": "example",
        "entrez_gene_id": key,
        "feature_class": "entrez_gene",
        "mapping_status": "held_no_pinned_entrez_map",
        "entity_id": None,
        "gene_symbol": None,
    }


def reference(key):
    return {
        "dataset_id": "example",
        "gene_symbol": key,
        "mapping_status": "held_unpinned_hgnc_gene",
        "entity_id": None,
        "source_edition_count": 2,
    }


def summary(column, expected):
    raw = json.dumps(expected, separators=(",", ":")).encode()
    return {
        "column": column,
        "rows": len(expected),
        "counts": dict(Counter(row[-1] for row in expected)),
        "relation_bytes": len(raw),
        "relation_sha256": hashlib.sha256(raw).hexdigest(),
    }


class PublicIdentifiers(unittest.TestCase):
    def setUp(self):
        self.approved = [
            fixture(1, "ONE", "10", "FORMER|TWO", "THREE|OLDER"),
            fixture(2, "TWO", "20"),
            fixture(3, "THREE", "20"),
            fixture(4, "FOUR", "", "FOUR"),
            fixture(5, "OLD", "2"),
        ]
        self.withdrawn = [{"HGNC_ID": "HGNC:8", "WITHDRAWN_SYMBOL": "OLD"}]
        self.source = genes.authority(self.approved, self.withdrawn)
        self.facts = [
            feature("10")
            | {"mapping_status": "mapped_hgnc_pinned", "entity_id": "HGNC:1", "gene_symbol": "ONE"},
            feature("2"),
            feature("20"),
            feature("7"),
            feature("ERCC-00")
            | {"feature_class": "ercc_spike_in", "mapping_status": "ercc_spike_in"},
        ]
        self.reference = [
            reference(k) for k in ("OLD", "THREE", "TWO", "one", "FORMER", "ONE", "FOUR")
        ]
        self.entrez = [
            ("10", "HGNC:1", "exact"),
            ("2", "HGNC:5", "exact"),
            ("20", None, "ambiguous"),
            ("7", None, "unmatched"),
            ("ERCC-00", None, "control"),
        ]
        self.symbols = [
            ("FORMER", None, "unmatched"),
            ("FOUR", "HGNC:4", "exact"),
            ("OLD", None, "withdrawn"),
            ("ONE", "HGNC:1", "exact"),
            ("THREE", None, "ambiguous"),
            ("TWO", None, "ambiguous"),
            ("one", None, "unmatched"),
        ]
        self.spec = {"dataset_id": "example", "projection": summary("entrez_gene_id", self.entrez)}
        self.pgx = {"dataset_id": "example", "projection": summary("gene_symbol", self.symbols)}

    def test_inputs_cannot_drop_change_or_duplicate_authority_records(self):
        item = self.approved[0]
        for row in (
            item,
            item | {"symbol": "OTHER"},
            item | {"hgnc_id": "HGNC:9"},
            item | {"hgnc_id": "HGNC:8", "symbol": "NEW"},
            fixture(0, "ZERO", "700"),
            fixture(9, "", "700"),
            fixture(9, "NEW", "1") | {"status": "Entry Withdrawn"},
        ):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "authority"):
                genes.authority([*self.approved, row], self.withdrawn)
        for withdrawn in (self.withdrawn * 2, [{"HGNC_ID": "8", "WITHDRAWN_SYMBOL": "OLD"}]):
            with self.assertRaisesRegex(ValueError, "retired ID"):
                genes.authority(self.approved, withdrawn)

    def test_complete_keys_keep_controls_ambiguous_entrez_and_conflicting_spellings(self):
        for rows, expected, spec in (
            (self.facts, self.entrez, self.spec),
            (self.reference, self.symbols, self.pgx),
        ):
            result = genes.relation(self.source, reversed(rows), spec)
            self.assertEqual(result, expected)
            projection = spec["projection"]
            self.assertEqual(
                genes.check_relation(result, projection), {code for _, code, _ in expected if code}
            )
            for key, change in (
                ("relation_bytes", 1),
                ("relation_sha256", "a" * 64),
                ("rows", 1),
                ("counts", {}),
            ):
                with self.assertRaisesRegex(ValueError, "projection"):
                    genes.check_relation(result, projection | {key: change})
            # Exchanging two exact assignments can preserve counts and byte length.
            exact = [i for i, item in enumerate(result) if item[-1] == "exact"]
            a, b = exact
            result[a], result[b] = (
                (result[a][0], result[b][1], "exact"),
                (result[b][0], result[a][1], "exact"),
            )
            with self.assertRaisesRegex(ValueError, "projection"):
                genes.check_relation(result, projection)

    def test_bad_source_rows_do_not_become_valid_identifiers(self):
        for rows, spec in ((self.facts, self.spec), (self.reference, self.pgx)):
            for bad in (
                rows,
                [rows[0] | {"dataset_id": "wrong"}],
                [rows[0] | {spec["projection"]["column"]: ""}],
            ):
                with self.assertRaisesRegex(ValueError, "feature key"):
                    genes.relation(self.source, rows + bad, spec)
        for row in (
            self.facts[0] | {"gene_symbol": "OTHER"},
            self.facts[0] | {"entity_id": "HGNC:5"},
            self.facts[-1] | {"gene_symbol": "ONE"},
            feature("4") | {"mapping_status": "mapped"},
            feature("3") | {"entity_id": "HGNC:5"},
            feature("010.0"),
            feature("7") | {"feature_class": "ercc_spike_in"},
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                genes.relation(self.source, [row], self.spec)
        for patch_ in (
            {"entity_id": "HGNC:1"},
            {"source_edition_count": 1},
            {"mapping_status": "guessed"},
        ):
            with self.assertRaisesRegex(ValueError, "reference binding"):
                genes.relation(self.source, [reference("ONE") | patch_], self.pgx)

    def test_queries_are_local_and_both_relations_are_verified_even_for_absent_keys(self):
        def lookup(*args, shared=1):
            links = [
                {
                    "source": "release:example",
                    "identifier_index": spec
                    | {"modality": m, "object": {"size_bytes": 1}, "hub_revision": "a" * 40},
                }
                for m, spec in (("expression", self.spec), ("pgx_reference", self.pgx))
            ]
            ix = {"exact_distinct": 3, "shared_identifiers": shared, "authority_sizes": [1, 1]}
            sources = [{"url": "https://example.invalid", "sha256": "9" * 64}] * 2
            with (
                patch.object(genes, "references", return_value=(ix, {"sources": sources})),
                patch.object(genes, "edges", return_value=links),
                patch.object(genes.silver, "received_publications", return_value={}),
                patch.object(genes, "_download", return_value=b"X") as download,
                patch.object(genes, "authority", return_value=self.source),
                patch.object(
                    genes, "_map_rows", side_effect=[self.facts, self.reference]
                ) as reader,
            ):
                result = genes.verify(*args)
                self.assertEqual(
                    download.call_args_list, [call("https://example.invalid", 1, "9" * 64)] * 2
                )
                self.assertEqual(reader.call_count, 2)
                return result

        self.assertEqual(lookup()["matches"], [])
        self.assertEqual(lookup("HGNC:999")["matches"], [])
        self.assertEqual([r["key"] for r in lookup("HGNC:1")["matches"]], ["10", "ONE"])
        for args, key, code, state in (
            ((None, "20"), "20", None, "ambiguous"),
            ((None, "ERCC-00"), "ERCC-00", None, "control"),
            ((None, "7"), "7", None, "unmatched"),
            ((None, "2"), "2", "HGNC:5", "exact"),
            ((None, None, "THREE"), "THREE", None, "ambiguous"),
            ((None, None, "OLD"), "OLD", None, "withdrawn"),
            ((None, None, "ONE"), "ONE", "HGNC:1", "exact"),
        ):
            (hit,) = lookup(*args)["matches"]
            self.assertEqual((hit["key"], hit["hgnc_id"], hit["status"]), (key, code, state))
        with self.assertRaisesRegex(ValueError, "cardinalities"):
            lookup(shared=0)
        self.reference.pop()
        with self.assertRaisesRegex(ValueError, "projection"):
            lookup("HGNC:5")

    def test_free_text_and_mixed_lookups_do_not_trigger_requests(self):
        with patch.object(genes, "_download") as reader:
            for args in (
                ("HGNC:0",),
                ("HGNC:01",),
                ("one",),
                (None, "10.00"),
                ("HGNC:1", "10"),
                (None, None, " "),
                (None, None, "<subject>"),
            ):
                with self.subTest(args=args), self.assertRaisesRegex(ValueError, "expected one"):
                    genes.verify(*args)
            reader.assert_not_called()

    def test_only_bounded_complete_metadata_reaches_a_reader(self):
        raw = b"i\tj\nX\tY\n"
        self.assertEqual(list(genes._rows(raw)), [{"i": "X", "j": "Y"}])
        expected = (len(raw), hashlib.sha256(raw).hexdigest())
        url = "https://example.invalid/index"

        def request(data, status=200, end=url, **headers):
            stream = io.BytesIO(data)
            stream.status = status
            stream.headers = headers
            stream.geturl = lambda: end
            with patch.object(genes.urllib.request, "urlopen", return_value=stream) as opened:
                result = genes._download(url, *expected)
                self.assertEqual(opened.call_args.args[0].full_url, url)
                self.assertEqual(opened.call_args.kwargs["timeout"], 45)
                return result

        self.assertEqual(request(raw), raw)
        for bad in [raw + b"?", raw[1:], raw.upper()]:
            with self.assertRaisesRegex(ValueError, "differs"):
                request(bad)
        for change in (
            {"Content-Length": "1"},
            {"Content-Encoding": "gzip"},
            {"status": 206},
            {"end": "http://example.invalid"},
        ):
            with self.assertRaisesRegex(ValueError, "response"):
                request(raw, **change)
        with patch.object(genes.urllib.request, "urlopen", side_effect=OSError("transient")):
            with self.assertRaisesRegex(ValueError, "^public identifier read failed$"):
                genes._download(url, *expected)

    def test_http_error_closes_the_unread_body_without_disclosing_it(self):
        url = "https://example.invalid/test"
        for close_error in (None, OSError("transport failed")):
            with self.subTest(close_error=close_error):
                stream = Mock()
                stream.close.side_effect = close_error
                failure = HTTPError(url, 429, "temporary", {}, stream)
                with (
                    patch.object(genes.urllib.request, "urlopen", side_effect=failure),
                    self.assertRaisesRegex(ValueError, "^public identifier read failed$") as caught,
                ):
                    genes._download(url, 1, "a" * 64)
                self.assertTrue(caught.exception.__suppress_context__)
                stream.read.assert_not_called()
                stream.close.assert_called_once_with()

    def test_map_reader_uses_the_immutable_revision_and_full_object(self):
        spec = {
            "hub_revision": "c" * 40,
            "object": {
                "path_in_repo": "silver/fixture/feature_entity_map.parquet",
                "size_bytes": 11,
                "sha256": "a" * 64,
            },
        }
        parquet = Mock()
        parquet.ParquetFile.return_value.read.return_value.to_pylist.return_value = self.facts
        pa = SimpleNamespace(__version__="26.0.1", BufferReader=io.BytesIO)
        with patch.object(genes, "_download", return_value=b"x" * 11) as read:
            with patch.object(genes.importlib, "import_module", side_effect=ImportError):
                with self.assertRaisesRegex(ValueError, "PyArrow"):
                    genes._map_rows(spec)
            with patch.object(
                genes.importlib,
                "import_module",
                side_effect=[SimpleNamespace(__version__="old"), parquet],
            ):
                with self.assertRaisesRegex(ValueError, "reader"):
                    genes._map_rows(spec)
            read.assert_not_called()
            with patch.object(genes.importlib, "import_module", side_effect=[pa, parquet]):
                self.assertEqual(genes._map_rows(spec), self.facts)
            read.assert_called_once_with(
                "https://huggingface.co/datasets/edithatogo/rare-omics-atlas/resolve/"
                + "c" * 40
                + "/silver/fixture/feature_entity_map.parquet",
                11,
                "a" * 64,
            )
            self.assertEqual(parquet.ParquetFile.call_args.args[0].getvalue(), b"x" * 11)

    def test_frozen_registry_and_projection_bound_in_all_readers(self):
        for inputs in (snapshot.CODE, gold.CODE, fp.SOURCE_PATHS):
            self.assertTrue(set(genes.SOURCES).issubset(inputs))
            self.assertEqual(len(set(inputs)), len(inputs))
        index, registry = genes.references(ROOT)
        self.assertEqual(index["authority_registry"], genes.expression.HGNC_REGISTRY)
        self.assertEqual([r["license"] for r in registry["sources"]], ["CC0-1.0"] * 2)
        self.assertTrue(
            all(r["version"] == index["authority_version"] for r in registry["sources"])
        )
        self.assertEqual(sum(item["rows"] for item in index["modalities"].values()), 25148)
        self.assertFalse(
            any(
                index[k]
                for k in ("scientific_admission", "participant_measurements", "subject_linkage")
            )
        )
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for f in (genes.INDEX, genes.expression.HGNC_REGISTRY):
                p = root / f
                p.parent.mkdir(parents=True, exist_ok=True)
                raw = (ROOT / f).read_bytes()
                p.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "evidence"):
                    genes.references(root)
                p.write_bytes(raw)
            self.assertEqual(genes.references(root), (index, registry))

    def test_graph_gate_must_reconstruct_only_actual_public_objects(self):
        plan = genes.silver.received_publications(ROOT)
        edges = genes.edges(ROOT, plan)
        self.assertEqual(len(edges), 2)
        for field in ("received_expression", "received_pgx_reference"):
            for invalid in (None, False, []):
                with self.assertRaisesRegex(ValueError, "Missing reviewed Silver"):
                    genes.edges(ROOT, plan | {field: invalid})
            with self.assertRaisesRegex(ValueError, "Missing reviewed Silver"):
                genes.edges(ROOT, {k: v for k, v in plan.items() if k != field})
        for edge in edges:
            info = edge["identifier_index"]
            ref = plan["received_" + info["modality"]]
            self.assertEqual(edge["source"], "release:" + min(ref["source_manifests"]))
            self.assertEqual(edge["target"], "anchor:gene:ontology_root")
            self.assertEqual(info["hub_revision"], ref["hub_revision"])
            self.assertIn(info["object"], ref["objects"])
            self.assertTrue(info["object"]["path_in_repo"].endswith("/feature_entity_map.parquet"))
            self.assertFalse(info["scientific_admission"])
            for change in (
                {"publication_verified": False},
                {"remote_read_verified": 0},
                {"scientific_admission": 0},
                {"participant_measurements": 1},
                {"modality": "unknown"},
                {"receipt_sha256": "0" * 64},
                {"objects": []},
                {"objects": ref["objects"] * 2},
            ):
                with self.assertRaises(ValueError):
                    genes.edges(ROOT, plan | {"received_" + info["modality"]: ref | change})

    def test_optional_main_check_never_changes_ordinary_dispatch_or_writer(self):
        def read(name):
            return yaml.safe_load((ROOT / ".github/workflows" / name).read_text())

        caller = read("medallion-graphrag-orchestrator.yml")
        workflow = read("reusable-graphrag-build.yml")
        key = "qualify_gene_identifiers"
        for dispatch in (caller[True]["workflow_dispatch"], workflow[True]["workflow_call"]):
            flag = dispatch["inputs"][key]
            self.assertEqual(flag["type"], "boolean")
            self.assertIs(flag["required"], False)
            self.assertIs(flag["default"], False)
        call_job = caller["jobs"]["graphrag"]
        self.assertEqual(
            call_job["with"][key],
            "${{ github.event_name == 'workflow_dispatch' && inputs.qualify_gene_identifiers == true }}",
        )
        job = workflow["jobs"]["graphrag-build"]
        self.assertEqual(call_job["permissions"], {"contents": "read"})
        self.assertEqual(job["permissions"], {"contents": "read"})
        steps = job["steps"]
        (verify,) = [step for step in steps if " verify-genes " in step.get("run", "")]
        self.assertEqual(verify["timeout-minutes"], 4)
        self.assertEqual(
            verify["if"].split(" && "),
            [
                "inputs.qualify_gene_identifiers == true",
                "github.event_name == 'workflow_dispatch'",
                "github.repository == 'edithatogo/rare-venomics'",
                "github.repository_id == '1467227964'",
                "github.ref == 'refs/heads/main'",
            ],
        )
        self.assertIn("pyarrow==26.0.1", verify["run"])
        self.assertIn("graph=artifacts/medallion/graphrag-snapshot.json", verify["run"])
        self.assertIn('--snapshot "$graph"', verify["run"])
        self.assertIn("set -euo pipefail", verify["run"])
        for value in (
            "GITHUB_SHA",
            "GITHUB_RUN_ID",
            "GITHUB_RUN_ATTEMPT",
            "graph_sha256",
            "sha256sum",
            "matches == []",
        ):
            self.assertIn(value, verify["run"])
        save = steps[steps.index(verify) + 1]
        self.assertEqual(save["if"], "steps.identifiers.outcome == 'success'")
        self.assertEqual(save["uses"], next(s["uses"] for s in steps if s.get("id") == "upload"))
        self.assertEqual(save["with"]["if-no-files-found"], "error")
        self.assertEqual(save["with"]["retention-days"], 14)
        self.assertEqual(save["with"]["path"], "${{ runner.temp }}/public-identifiers.json")
        for v in ("github.sha", "github.run_id", "github.run_attempt"):
            self.assertIn(v, save["with"]["name"])
        diagnostics = workflow["jobs"]["biomedical-snapshot"]["steps"]
        stage = next(s for s in diagnostics if s.get("id") == "source")
        for path in genes.SOURCES:
            self.assertIn(path, stage["run"])
        self.assertNotIn("continue-on-error", verify)
        self.assertNotIn("secrets", str(verify))
        self.assertNotIn("--hgnc", verify["run"])
        self.assertNotIn("--out", verify["run"])
