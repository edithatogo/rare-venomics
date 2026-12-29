"""Only invented probe IDs and pinned metadata. No downloads."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import silver_probe_identifiers as probes  # noqa: E402


class ProbeCoverageTests(unittest.TestCase):
    def setUp(self):
        self.keys = ["cg00000002", "cg00000001"]
        self.order = [[key, "NA", "1", "2"] for key in reversed(self.keys)] + [
            ["other", "NA", "2", "2"]
        ]
        self.coords = [["chr1", "8", "+", "60"], ["chr1", "9", "-", "5"], ["chr1", "8", "-", "44"]]
        self.ref = probes.silver.received_methylation(ROOT)
        self.index = probes.reviewed_index(ROOT)
        self.publication = {
            "received_silver": self.ref,
            "public_probe_coverage": probes.silver.probe_coverage(ROOT, self.ref),
        }
        self.graph = {
            "layers": {"layer_0_provenance": {"nodes": [self.publication]}},
            "hub_repository": probes.graph.HUB_REPOSITORY,
            "snapshot_id": "a" * 64,
        }

    def test_probe_coverage_pins_and_provenance_source_identity(self):
        import factorial_pipeline as fp
        import gold_result_index as gold
        import graphrag_snapshot as snapshots

        silver = probes.silver
        ref = self.ref
        coverage = silver.probe_coverage(ROOT, ref)
        self.assertEqual(
            coverage,
            self.index
            | {
                "index_sha256": probes.INDEX_SHA256,
                "source_release_id": ref["source_release_id"],
                "gene_assignment": False,
            },
        )
        additions = {probes.INDEX, probes.REFERENCE}
        for sources in (
            gold.source_paths(),
            fp.SOURCE_PATHS,
            [s["path"] for s in snapshots.source_inventory(ROOT)],
        ):
            self.assertTrue(additions.issubset(sources))
        workflow = ROOT / ".github/workflows"
        stage = (workflow / "reusable-graphrag-build.yml").read_text().split("id: source\n", 1)[1]
        for k in additions | {"scripts/silver_feature_lake.py"}:
            self.assertIn(k, stage.split("source-files.sha256", 1)[0])
        self.assertIn(
            probes.REFERENCE, (workflow / "medallion-graphrag-orchestrator.yml").read_text()
        )
        for wrong in (
            {"participant_measurements": 0},
            {"publication_verified": 1},
            {"scientific_admission": 0},
            {"remote_read_verified": False},
            {"modality": "expression"},
            {"dataset_id": "other"},
            {"normalization_id": "0" * 64},
            {"source_release_id": "other"},
            {"objects": ref["objects"] + [self.index["object"]]},
        ):
            with self.subTest(field=list(wrong)), self.assertRaises(ValueError):
                silver.probe_coverage(ROOT, ref | wrong)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = root / silver.METHYLATION_RECEIPT
            receipt.parent.mkdir(parents=True, exist_ok=True)
            receipt.write_bytes((ROOT / silver.METHYLATION_RECEIPT).read_bytes())
            for k in (probes.INDEX, probes.REFERENCE):
                path = root / k
                with self.assertRaises(ValueError):
                    silver.probe_coverage(root, ref)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / k).read_bytes())
            self.assertEqual(silver.probe_coverage(root, ref), coverage)
            for key in (probes.REFERENCE, probes.INDEX):
                p = root / key
                p.write_bytes(b" " * 16385)
                with self.assertRaisesRegex(ValueError, "Oversized"):
                    silver.probe_coverage(root, ref)
                p.write_bytes((ROOT / key).read_bytes())

    def test_reference_only_partners_and_source_order_survive(self):
        other = "multiple_identifiers_at_coordinate"
        unique = "single_identifier_at_coordinate"
        lines = [
            [self.keys[0], 2, ["chr1", 9, "-", 5], unique],
            [self.keys[1], 1, ["chr1", 8, "+", 60], other],
        ]
        data = "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in lines).encode()
        result = probes.compare(self.keys, self.order, self.coords, 3)
        self.assertEqual(
            result,
            {
                "probes": 2,
                "reference_only": 1,
                unique: 1,
                other: 1,
                "distinct_coordinates": 2,
                "shared_coordinates": 1,
                "reference_ids_at_shared_coordinates": 2,
                "axis_sha256": hashlib.sha256(b"cg00000002\ncg00000001\n").hexdigest(),
                "relation_sha256": hashlib.sha256(data).hexdigest(),
            },
        )
        self.assertNotIn(self.keys[0], json.dumps(result))
        self.assertNotIn("chr1", json.dumps(result))
        # An unrelated reference entry can be unmapped. It cannot supply a match.
        self.coords[-1] = ["NA"] * 4
        clean = probes.compare(self.keys, self.order, self.coords, 3)
        self.assertEqual((clean[unique], clean[other], clean["shared_coordinates"]), (2, 0, 0))
        self.assertNotEqual(clean["relation_sha256"], result["relation_sha256"])

    def test_shared_coordinate_does_not_merge_identifiers_or_require_equal_strands(self):
        self.coords[1][1] = "8"
        result = probes.compare(self.keys, self.order, self.coords, 3)
        self.assertEqual(result["probes"], 2)
        self.assertEqual(result["distinct_coordinates"], 1)
        self.assertEqual(result["shared_coordinates"], 1)
        self.assertEqual(result["multiple_identifiers_at_coordinate"], 2)
        self.assertEqual(result["reference_ids_at_shared_coordinates"], 3)

    def test_incomplete_references_and_inexact_keys_fail(self):
        cases = [
            ([], self.order, self.coords, 3),
            (self.keys * 2, self.order, self.coords, 3),
            (["CG00000001"], self.order, self.coords, 3),
            (["cg00000001_TC11"], self.order, self.coords, 3),
            (["cg00000003"], self.order, self.coords, 3),
            (self.keys, self.order[:2], self.coords, 3),
            (self.keys, self.order, self.coords[:2], 3),
            (self.keys, self.order[:2], self.coords[:2], 3),
            (self.keys, self.order[:2] + self.order[:1], self.coords, 3),
            (self.keys, self.order, [["NA"] * 4] + self.coords[1:], 3),
            (self.keys, self.order, [["chr1", "7", "+", "256"]] + self.coords[1:], 3),
        ]
        for i, args in enumerate(cases):
            with self.subTest(i=i), self.assertRaises(ValueError):
                probes.compare(*args)

    def test_digests_cover_position_strand_quality_and_order(self):
        original = probes.compare(self.keys, self.order, self.coords, 3)
        for keys, order, coords in [
            (self.keys[::-1], self.order, self.coords),
            (self.keys, self.order[::-1], self.coords[::-1]),
            (self.keys, self.order, [["chr1", "8", "-", "60"]] + self.coords[1:]),
            (self.keys, self.order, [["chr1", "8", "+", "59"]] + self.coords[1:]),
            (self.keys, self.order, [["chr1", "7", "+", "60"]] + self.coords[1:]),
        ]:
            row = probes.compare(keys, order, coords, 3)
            self.assertNotEqual(row["relation_sha256"], original["relation_sha256"])

    def test_pins_stop_changed_receipts_or_references_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for k in (probes.INDEX, probes.REFERENCE):
                path = root / k
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / k).read_bytes())
            self.assertEqual(probes.reviewed_index(root), self.index)
            for k in (probes.INDEX, probes.REFERENCE):
                path = root / k
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    probes.reviewed_index(root)
                path.write_bytes(original)
        with (
            patch.object(probes, "read_axis") as fetch,
            patch.object(probes.graph, "verify_graph_gate", return_value=(True, [])),
        ):
            for changed in [
                None,
                self.ref | {"participant_measurements": 0},
                self.ref | {"objects": []},
                self.ref | {"hub_revision": "a" * 40},
                self.ref | {"scientific_admission": True},
            ]:
                with (
                    patch.object(probes.silver, "received_methylation", return_value=changed),
                    self.assertRaises(ValueError),
                ):
                    probes.verify(self.graph)
            for nodes in (
                [],
                [self.publication] * 2,
                [{"received_silver": self.ref}],
                [self.publication | {"public_probe_coverage": {"participant_measurements": 0}}],
                [{"received_silver": self.ref | {"remote_read_verified": False}}],
            ):
                self.graph["layers"]["layer_0_provenance"]["nodes"] = nodes
                with self.assertRaises(ValueError):
                    probes.verify(self.graph)
            fetch.assert_not_called()

    def test_gate_and_complete_comparison_are_both_required(self):
        with (
            patch.object(probes.graph, "verify_graph_gate", return_value=(False, ["held"])),
            self.assertRaises(ValueError),
        ):
            probes.verify(self.graph)
        with (
            patch.object(probes.graph, "verify_graph_gate", return_value=(True, [])),
            patch.object(probes.graph, "input_graph_rev", return_value="b" * 64),
            patch.object(probes, "read_axis", return_value=self.keys),
            patch.object(probes, "check_reference") as join,
        ):
            good = self.index["comparison"]
            join.return_value = good
            result = probes.verify(self.graph)
            self.assertEqual(result["comparison"], good)
            self.assertFalse(result["scientific_admission"])
            self.assertFalse(result["participant_measurements"])
            self.assertNotIn(self.keys[0], json.dumps(result))
            for key in good:
                join.return_value = good | {key: None}
                with self.assertRaises(ValueError):
                    probes.verify(self.graph)
            with self.assertRaises(ValueError):
                probes.verify(self.graph | {"hub_repository": "other"})

    def test_cli_only_prints_verified_receipt(self):
        with (
            patch.object(probes, "read_record", return_value=self.graph),
            patch.object(probes, "verify", return_value={"verified": True}),
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(probes.main(["--snapshot", "sample.json"]), 0)
            self.assertEqual(json.loads(output.getvalue()), {"verified": True})
        with (
            patch.object(probes, "read_record", side_effect=ValueError("untrusted response")),
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertNotEqual(probes.main(["--snapshot", "sample.json"]), 0)
            self.assertEqual(output.getvalue(), "")

    def test_only_the_typed_map_is_fetched_and_checked_before_parsing(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock

        data = b"synthetic placeholder"
        item = self.index["object"]
        item.update(size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        self.index["comparison"]["probes"] = 2
        names = [
            "dataset_id",
            "source_sha256",
            "probe_id",
            "genome_build",
            "mapping_status",
            "entity_id",
            "gene_symbol",
        ]
        schema = [(k, "string") for k in names]
        cols = {k: Mock(null_count=2) for k in names}
        for k, value in {
            "probe_id": self.keys,
            "mapping_status": ["unmapped"],
            "dataset_id": ["GSE299394"],
            "source_sha256": [self.index["source_sha256"]],
        }.items():
            cols[k].null_count = 0
            cols[k].to_pylist.return_value = value
        table = MagicMock(schema=schema, num_rows=2)
        table.__getitem__.side_effect = cols.__getitem__
        pa = SimpleNamespace(
            __version__="26.0.1",
            string=lambda: "string",
            schema=lambda s: s,
            BufferReader=io.BytesIO,
        )
        parquet = MagicMock()
        parquet.return_value.__enter__.return_value.read.return_value = table
        libs = {
            "pyarrow": pa,
            "pyarrow.parquet": SimpleNamespace(ParquetFile=parquet),
            "pyarrow.compute": SimpleNamespace(unique=lambda c: c),
        }

        def response(body):
            stream = io.BytesIO(body)
            stream.status = 200
            stream.headers = {}
            stream.geturl = lambda: "https://example.invalid/example"
            return stream

        with (
            patch.object(probes.genes.urllib.request, "urlopen") as fetch,
            patch.object(probes.importlib, "import_module", side_effect=libs.__getitem__),
        ):
            wrong = response(b"X" * len(data))
            fetch.return_value = wrong
            with self.assertRaisesRegex(ValueError, "input differs"):
                probes.read_axis(self.index)
            self.assertTrue(wrong.closed)
            fetch.assert_called_once()
            parquet.assert_not_called()
            fetch.side_effect = lambda *args, **kwargs: response(data)
            self.assertEqual(probes.read_axis(self.index), self.keys)
            url = probes.genes.expression.hub_resolve_url(
                self.index["hub_revision"], item["path_in_repo"]
            )
            self.assertEqual(fetch.call_args.args[0].full_url, url)
            self.assertEqual(parquet.call_args.args[0].getvalue(), data)
            for k in ["genome_build", "entity_id", "gene_symbol", "probe_id"]:
                prior = cols[k].null_count
                cols[k].null_count = 1
                with self.subTest(k=k), self.assertRaises(ValueError):
                    probes.read_axis(self.index)
                cols[k].null_count = prior
            cols["mapping_status"].to_pylist.return_value = ["mapped"]
            with self.assertRaises(ValueError):
                probes.read_axis(self.index)
            pa.__version__ = "0"
            with self.assertRaises(ValueError):
                probes.read_axis(self.index)

    def test_closes_all_error_bodies_before_retry_or_failure(self):
        from unittest.mock import call
        from urllib.error import HTTPError

        data = b"synthetic probe map"
        self.index["object"].update(size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        url = "https://example.invalid/"
        for failures in [2, 3]:
            bodies = [io.BytesIO(b"ignored") for _ in range(failures)]
            errors = [HTTPError(url, 503, "unavailable", {}, stream) for stream in bodies]
            good = io.BytesIO(data)
            good.status = 200
            good.headers = {}
            good.geturl = lambda: url

            def backoff(n, bodies=bodies):
                self.assertTrue(bodies[n - 1].closed)

            with (
                self.subTest(failures=failures),
                good,
                patch.object(probes.time, "sleep", side_effect=backoff) as wait,
                patch.object(
                    probes.genes.urllib.request, "urlopen", side_effect=[*errors, good]
                ) as open_url,
            ):
                if failures == 2:
                    self.assertEqual(probes.read_map(self.index), data)
                    self.assertTrue(good.closed)
                else:
                    with self.assertRaisesRegex(
                        probes.genes.PublicReadError, "^public identifier read failed$"
                    ):
                        probes.read_map(self.index)
                    self.assertFalse(good.closed)
                self.assertEqual(open_url.call_count, 3)
                self.assertEqual(wait.call_args_list, [call(1), call(2)])
                self.assertTrue(all(stream.closed for stream in bodies))

    def test_only_pinned_companions_in_matching_order_are_read(self):
        import gzip

        contract = probes.epic.load_contract(ROOT / probes.REFERENCE)
        use = contract["platforms"]["EPIC"]
        use["rows"] = 3

        def fake(pin, output):
            if pin == use["ordering"]:
                values = [probes.epic.ORDER_HEADER, *self.order]
            else:
                self.assertEqual(pin, use["coordinates"])
                values = [probes.epic.COORD_HEADER, *self.coords]
            with gzip.open(output, "wt", encoding="ascii", newline="") as stream:
                stream.writelines("\t".join(row) + "\n" for row in values)

        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(probes.epic, "load_contract", return_value=contract),
            patch.object(probes.epic, "fetch_asset", side_effect=fake) as fetch,
        ):
            self.assertEqual(
                probes.check_reference(Path(td), self.keys),
                probes.compare(self.keys, self.order, self.coords, 3),
            )
            self.assertEqual(fetch.call_count, 2)
            self.coords.pop()
            with self.assertRaises(ValueError):
                probes.check_reference(Path(td), self.keys)

    def test_cleanup_on_incomplete_receiving(self):
        seen = []

        def fail(folder, keys):
            seen.append(folder)
            (folder / "temporary").write_bytes(b"fixture")
            raise ValueError("incomplete source")

        with (
            patch.object(probes.graph, "verify_graph_gate", return_value=(True, [])),
            patch.object(probes, "read_axis", return_value=self.keys),
            patch.object(probes, "check_reference", side_effect=fail) as join,
            self.assertRaises(ValueError),
        ):
            probes.verify(self.graph)
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].exists())
        join.assert_called_once()

    def test_missing_graph_fails_as_a_command_without_disclosing_the_path(self):
        import runpy
        from contextlib import redirect_stderr

        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(
                sys,
                "argv",
                ["silver_probe_identifiers", "--snapshot", str(Path(td) / "absent.json")],
            ),
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit) as failure,
        ):
            runpy.run_path(probes.__file__, run_name="__main__")
        self.assertEqual(failure.exception.code, 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("Probe verification failed", err.getvalue())
        self.assertNotIn(td, err.getvalue())

    def test_dispatch_is_read_only_and_retains_only_the_aggregate(self):

        def read(name):
            return yaml.safe_load((ROOT / ".github/workflows" / name).read_bytes())

        caller = read("medallion-graphrag-orchestrator.yml")
        build = read("reusable-graphrag-build.yml")
        key = "qualify_probe_identifiers"
        for config in [caller[True]["workflow_dispatch"], build[True]["workflow_call"]]:
            flag = config["inputs"][key]
            self.assertEqual(flag["type"], "boolean")
            self.assertIs(flag["default"], False)
            self.assertIs(flag["required"], False)
        route = caller["jobs"]["graphrag"]
        self.assertEqual(
            route["with"][key],
            "${{ github.event_name == 'workflow_dispatch' && inputs.qualify_probe_identifiers == true }}",
        )
        job = build["jobs"]["graphrag-build"]
        for entry in [route, job]:
            self.assertEqual(entry["permissions"], {"contents": "read"})
        steps = job["steps"]
        (verify,) = [
            step for step in steps if "scripts/silver_probe_identifiers.py" in step.get("run", "")
        ]
        self.assertEqual(
            verify["if"].split(" && "),
            [
                "inputs.qualify_probe_identifiers == true",
                "github.event_name == 'workflow_dispatch'",
                "github.repository == 'edithatogo/rare-venomics'",
                "github.repository_id == '1467227964'",
                "github.ref == 'refs/heads/main'",
            ],
        )
        self.assertEqual(verify["timeout-minutes"], 4)
        for text in [
            "--snapshot",
            "graphrag-snapshot.json",
            "pyarrow==26.0.1",
            "set -euo pipefail",
            "GITHUB_SHA",
            "GITHUB_RUN_ATTEMPT",
            "GITHUB_RUN_ID",
            "graph_sha256",
            "sha256sum",
            "participant_measurements == false",
            "reference_redistribution == false",
            "scientific_admission == false",
            "TMPDIR",
            "trap ",
        ]:
            self.assertIn(text, verify["run"])
        upload = steps[steps.index(verify) + 1]
        self.assertEqual(upload["if"], "steps.probes.outcome == 'success'")
        self.assertEqual(upload["uses"], next(s["uses"] for s in steps if s.get("id") == "upload"))
        args = upload["with"]
        self.assertEqual(args["retention-days"], 14)
        self.assertEqual(args["if-no-files-found"], "error")
        self.assertEqual(args["path"], "${{ runner.temp }}/public-probe-coverage.json")
        self.assertEqual(
            args["name"],
            "public-probe-coverage-${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}",
        )
