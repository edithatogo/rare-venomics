"""Offline controls for the fixed bibliographic and concept retrieval panel."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import biomed_relevance as bench
import dense_encoder as encoder
import dense_retrieval as retrieval


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = bench.load_study()
        cls.corpus, cls.queries = bench.prepare(cls.study)

    def test_review_union_and_groups(self):
        review = self.study["judgments"]
        records = self.study["sources"]["queries"]
        self.assertEqual(len({(q["stream"], q["group"]) for q in records}), 20)
        known = {row["id"] for row in self.corpus["documents"]}
        self.assertEqual(len(known), 36)
        first, second = review["reviewers"]
        cases = review["judgments"]
        self.assertEqual(len(cases), 30)
        self.assertEqual(sum(len(c["relevant"]) for c in cases), 26)
        self.assertEqual(sum(len(c["foils"]) for c in cases), 31)
        for q, item, a, b in zip(
            records, cases, first["decisions"], second["decisions"], strict=True
        ):
            left, right = a.split(), b.split()
            self.assertEqual(left[:3], right[:3])
            self.assertEqual(left[0], q["id"])
            self.assertEqual(item["id"], q["id"])
            self.assertEqual(left[1], ",".join(item["relevant"]) or "-")
            self.assertEqual(left[2], "-")
            self.assertEqual(item["unjudged"], [])
            self.assertEqual(item["foils"], sorted({left[3], right[3]}))
            self.assertLessEqual(set(item["foils"]), known - set(item["relevant"]))

    def test_frozen_file_tamper_rejected(self):
        paths = {
            "freeze.json",
            *(
                n.replace("review-rules.md", "review-rules.txt")
                for n in self.study["freeze"]["inputs"]
            ),
        }
        for name in paths:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                for src in paths:
                    (folder / src).write_bytes((bench.PANEL / src).read_bytes())
                with (folder / name).open("ab") as stream:
                    stream.write(b" ")
                with (
                    patch.object(bench, "PANEL", folder),
                    self.assertRaisesRegex(ValueError, "changed"),
                ):
                    bench.load_study()

    def test_no_answers_or_source_tokens_in_encoder_inputs(self):
        for card in self.corpus["documents"]:
            self.assertEqual(set(card), {"id", "title", "text"})
        for q, item in zip(self.study["panel"]["queries"], self.queries["items"], strict=True):
            self.assertEqual(item, {"id": q["id"], "title": q["question"], "current_text": ""})
        for obj, seal in ((self.corpus, "corpus_sha256"), (self.queries, "queries_sha256")):
            self.assertEqual(encoder.content_digest(obj, seal), obj[seal])
        with self.assertRaises(ValueError):
            retrieval.validate_queries(self.queries)
        with self.assertRaises(ValueError):
            retrieval.validate_corpus(self.corpus)

    def test_decoy_and_no_match_denominators(self):
        truth = {"relevant": ["right"], "foils": ["bad", "worse"], "unjudged": []}
        one = bench.score(["bad", "worse", "right"], truth)
        self.assertEqual(one["ndcg_at_10"], 0.5)
        self.assertEqual(one["mrr_at_10"], 1 / 3)
        self.assertTrue(one["foil_ahead"])
        none = bench.score(["worse"], {**truth, "relevant": []})
        self.assertNotIn("ndcg_at_10", none)
        rows = [{**one, "delta": 0.25, "stream": "s", "group": "g"}, none]
        result = bench.summarize(rows, self.study["protocol"]["quality"]["bootstrap"])
        self.assertIsNone(result["paired_ndcg_vs_lexical"])
        self.assertEqual(result["means"]["ndcg_at_10"], 0.5)
        self.assertEqual((result["all_foil_at_10"], result["no_match_foil_at_1"]), (2, 1))
        self.assertEqual(result["foil_ahead"], 1)
        self.assertEqual(bench.summarize([none], {})["means"], {})
        self.assertFalse(bench.score([], truth)["candidates"])

    def test_multiple_relevant_and_cutoffs(self):
        truth = {"relevant": ["a", "b"], "unjudged": [], "foils": ["c"]}
        rows = bench.score(["a", "c", "d", "e", "f", "b"], truth)
        self.assertEqual(rows["recall_at_5"], 0.5)
        self.assertEqual(rows["recall_at_10"], 1)
        self.assertFalse(rows["foil_ahead"])
        self.assertAlmostEqual(rows["ndcg_at_10"], (1 + 1 / math.log2(7)) / (1 + 1 / math.log2(3)))
        miss = bench.score(["c", *map(str, range(9)), "a", "b"], truth)
        self.assertEqual(miss["ndcg_at_10"], 0)
        self.assertEqual(miss["mrr_at_10"], 0)
        self.assertTrue(miss["foil_ahead"])
        for ids, change in [
            (["a", "a"], {}),
            (["c"], {"foils": ["a"]}),
            (["a"], {"unjudged": ["z"]}),
        ]:
            with self.assertRaises(ValueError):
                bench.score(ids, {**truth, **change})

    def test_complete_orders_before_fusion(self):
        documents = [
            {"id": i, "title": title, "text": ""}
            for i, title in [("z", "gamma"), ("c", "alpha"), ("b", "alpha"), ("a", "beta")]
        ]
        corpus = retrieval.sealed({"schema_version": 1, "documents": documents}, "corpus_sha256")
        queries = retrieval.sealed(
            {"schema_version": 1, "items": [{"id": "q", "title": "alpha", "current_text": ""}]},
            "queries_sha256",
        )
        receipt = retrieval.sealed(
            {
                "schema_version": 1,
                "corpus_sha256": corpus["corpus_sha256"],
                "queries_sha256": queries["queries_sha256"],
                "embedding_spec": {"dimensions": 2},
                "queries": [{"id": "q", "vector": [1, 0]}],
                "documents": [
                    {"id": key, "vector": vec}
                    for key, vec in [("z", [1, 0]), ("a", [1, 0]), ("b", [-1, 0]), ("c", [0, 1])]
                ],
            },
            "receipt_sha256",
        )
        full, _ = retrieval.rank_candidates(corpus, queries, receipt, top_k=4)
        self.assertEqual(full[0]["lexical"], ["b", "c"])
        self.assertEqual(full[0]["dense"], ["a", "z", "c", "b"])
        self.assertEqual(full[0]["hybrid"], ["b", "c", "a", "z"])
        short, _ = retrieval.rank_candidates(corpus, queries, receipt, top_k=1)
        self.assertEqual(short[0]["hybrid"], ["b"])
        self.assertEqual(retrieval.reciprocal_rank_fusion(["b"], ["a"], top_k=1), ["a"])

    def test_exact_observed_candidate_replay(self):
        path = bench.PANEL / "observed.json"
        report = retrieval.read_json(path)
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            "45665cf6988aa2a0b7a5bfea4cc5cdbfc7a3a41ca311c99dc618524350e247ec",
        )
        self.assertEqual(bench.FREEZE, report["freeze_sha256"])
        self.assertEqual(
            report["ranking_source_sha256"],
            hashlib.sha256(Path(retrieval.__file__).read_bytes()).hexdigest(),
        )
        self.assertEqual(report["report_sha256"], retrieval.content_digest(report, "report_sha256"))
        self.assertEqual(report["queries_sha256"], self.queries["queries_sha256"])
        self.assertEqual(report["corpus_sha256"], self.corpus["corpus_sha256"])
        for name, result in report["resources"].items():
            self.assertEqual(result["spec"], encoder.load_model_lock(name))
            self.assertEqual(result["maximum_absolute_difference"], 0.0)
            self.assertEqual(result["document_index_float32_bytes"], 36 * 384 * 4)
        for k in (
            "numerical_reference_qualified",
            "model_promoted",
            "scientific_admission",
            "writes_enabled",
        ):
            self.assertIs(report[k], False)
        replay = bench.evaluate(self.study, report["candidates"])
        self.assertEqual(len(replay), 7)
        self.assertEqual(replay, report["metrics"])
        self.assertTrue(all(len(by_slice) == 15 for by_slice in replay.values()))
        primary = replay[self.study["protocol"]["methods"]["primary"]]["all"]
        self.assertEqual(primary["no_match_with_candidates"], 4)
        self.assertEqual(primary["answerable_groups"], 16)
        self.assertEqual(primary["paired_ndcg_vs_lexical"]["n_replicates"], 4096)

    def test_candidate_coverage_failures(self):
        original = retrieval.read_json(bench.PANEL / "observed.json")["candidates"]
        key = self.queries["items"][0]["id"]
        for mutate in (
            lambda d: d.pop("minilm"),
            lambda d: d["bge-small"].pop(key),
            lambda d: d["bge-small"][key].pop(),
            lambda d: d["bge-small"][key].append("unknown"),
            lambda d: d["bge-small"][key].__setitem__(0, "unknown"),
            lambda d: d["bge-small"][key].__setitem__(1, d["bge-small"][key][0]),
        ):
            wrong = copy.deepcopy(original)
            mutate(wrong)
            with self.assertRaises(ValueError):
                bench.evaluate(self.study, wrong)

    def test_encoded_cache_controls_and_resealed_mutations(self):
        observations = retrieval.read_json(bench.PANEL / "observed.json")["resources"]["minilm"]
        original = {
            phase: dict(
                schema_version=1,
                embedding_spec={
                    **observations["spec"],
                    "backend": "onnxruntime-cpu",
                    "model_lock_sha256": encoder.MODEL_LOCK_SHA256,
                    "requirements_sha256": encoder.REQUIREMENTS_SHA256,
                    "chunking": {
                        "method": "paragraph_order_whitespace",
                        "max_words": 96,
                        "input": "title_then_current_text",
                        "aggregation": "mean_of_l2_chunk_vectors_then_l2",
                    },
                },
                quality_qualified=False,
                quality_holds=[
                    "held_out_real_cases_not_qualified",
                    "onnx_reference_numerics_not_qualified",
                ],
                corpus_sha256=self.corpus["corpus_sha256"],
                queries_sha256=self.queries["queries_sha256"],
                diagnostics=measurement["diagnostics"],
                documents=[
                    {"id": d["id"], "vector": [1.0] + [0.0] * 383} for d in self.corpus["documents"]
                ],
                queries=[
                    {"id": q["id"], "vector": [1.0] + [0.0] * 383} for q in self.queries["items"]
                ],
            )
            for phase, measurement in observations["runs"].items()
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            retrieval.write_json(
                root / "wall.json", {p: d["wall_seconds"] for p, d in observations["runs"].items()}
            )
            retrieval.write_json(
                root / "cold.json", retrieval.sealed(original["cold"], "receipt_sha256")
            )

            def replay(warm):
                (root / "warm.json").write_text(
                    json.dumps(retrieval.sealed(warm, "receipt_sha256"))
                )
                return bench.replay(self.study, root, "minilm")

            order, info = replay(original["warm"])
            self.assertEqual(info["maximum_absolute_difference"], 0)
            self.assertEqual(order[0]["dense"], sorted(d["id"] for d in self.corpus["documents"]))
            for change in (
                lambda r: r.update(corpus_sha256="changed"),
                lambda r: r.update(quality_qualified=True),
                lambda r: r["diagnostics"]["cache"].update(offline=False),
                lambda r: r["diagnostics"]["cache"]["assets"][0].update(hit=False),
                lambda r: r["diagnostics"].update(truncated_chunks=1),
                lambda r: r["diagnostics"].update(truncated_chunks=False),
                lambda r: r["diagnostics"].update(
                    tokens_before_truncation=-1, tokens_after_truncation=-1
                ),
                lambda r: r["diagnostics"].update(
                    tokens_before_truncation=700, tokens_after_truncation=700
                ),
                lambda r: r["diagnostics"].update(peak_rss_bytes=88.0),
                lambda r: r["diagnostics"].update(peak_rss_scope="different"),
                lambda r: r["diagnostics"].update(extra="private"),
                lambda r: r["diagnostics"].update(vector=[1.0]),
                lambda r: r["diagnostics"].pop("query_chunks"),
                lambda r: r["embedding_spec"].update(unknown=True),
                lambda r: r["documents"][0].update(extra="not part of vector"),
                lambda r: r["diagnostics"].update(inference_seconds=-1),
                lambda r: r["diagnostics"]["runtime_versions"].clear(),
                lambda r: r["embedding_spec"].update(dimensions=256),
                lambda r: r["embedding_spec"].update(query_prefix="changed"),
                lambda r: r["documents"].reverse(),
                lambda r: r["queries"][0].update(vector=[0.0] * 384),
                lambda r: r["queries"][0].update(vector=[-1.0] + [0.0] * 383),
            ):
                altered = copy.deepcopy(original["warm"])
                change(altered)
                with self.assertRaises(ValueError):
                    replay(altered)

    def test_unsupported_choice_never_starts_a_process(self):
        with patch.object(bench.subprocess, "run") as run, tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                bench.measure(Path(d) / "new", "other")
            with self.assertRaises(FileExistsError):
                bench.measure(Path(d), "minilm")
            run.assert_not_called()

    def test_cli_runs_fresh_then_offline_with_only_the_fixed_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            argv = ["program", "measure", "--folder", str(root), "--model", "bge-small"]
            with patch.object(sys, "argv", argv), patch.object(bench.subprocess, "run") as process:
                bench.main()
            self.assertEqual(process.call_count, 2)
            folder = root / "bge-small"
            self.assertEqual(retrieval.read_json(folder / "queries.json"), self.queries)
            self.assertEqual(retrieval.read_json(folder / "corpus.json"), self.corpus)
            self.assertEqual(set(retrieval.read_json(folder / "wall.json")), {"cold", "warm"})
            for call, phase in zip(process.call_args_list, ("cold", "warm"), strict=True):
                cmd = call.args[0]
                self.assertIn(encoder.__file__, cmd)
                self.assertEqual(cmd[cmd.index("--cache-dir") + 1], str(folder / "cache"))
                self.assertEqual(cmd[cmd.index("--model") + 1], "bge-small")
                self.assertEqual(cmd[cmd.index("--output") + 1], str(folder / (phase + ".json")))
                self.assertEqual("--offline" in cmd, phase == "warm")
                self.assertEqual(call.kwargs, {"check": True, "timeout": 600})

    def test_cli_offline_report_has_one_lexical_control(self):
        reference = retrieval.read_json(bench.PANEL / "observed.json")
        ranks = reference["candidates"]

        def one_arm(study, folder, model):
            self.assertEqual(folder.name, model)
            return (
                [
                    {
                        "id": key,
                        "lexical": lex,
                        "dense": ranks[model][key],
                        "hybrid": ranks[model + "+lexical"][key],
                    }
                    for key, lex in ranks["lexical"].items()
                ],
                reference["resources"][model],
            )

        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            argv = ["program", "report", "--folder", directory, "--output", str(target)]
            with (
                patch.object(sys, "argv", argv),
                patch.object(bench, "replay", side_effect=one_arm),
                patch.object(bench.subprocess, "run") as cmd,
            ):
                bench.main()
                cmd.assert_not_called()
            self.assertEqual(retrieval.read_json(target), reference)

            def drift(study, folder, model):
                rows, observations = one_arm(study, folder, model)
                if model == "bge-small":
                    rows[0]["lexical"] = []
                return rows, observations

            with (
                patch.object(bench, "replay", side_effect=drift),
                self.assertRaisesRegex(ValueError, "Lexical"),
            ):
                bench.report(Path(directory))

    def test_inconsistent_source_locators_stop_before_measurement(self):
        real = bench.checked

        def wrong(path, digest):
            raw = real(path, digest)
            if path == bench.PANEL / "sources.json":
                value = json.loads(raw)
                for k in value["documents"]:
                    if k["source"] == source:
                        k[field] = "unrelated"
                return json.dumps(value).encode()
            return raw

        for source, field in [("hpo", "link"), ("study", "doi")]:
            with (
                self.subTest(source=source, field=field),
                patch.object(bench, "checked", side_effect=wrong),
                self.assertRaisesRegex(ValueError, "locator"),
            ):
                bench.load_study()
