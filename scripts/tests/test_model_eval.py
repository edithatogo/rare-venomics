from __future__ import annotations

import hashlib
import math
import tempfile
import unittest
from pathlib import Path

from model_eval import (
    coverage_audit,
    evaluate,
    masked_inputs,
    pinned_gene_coverage,
    pinned_reference_coverage,
    reconstruct_vocabulary,
    verify_artifact,
)


class ModelEvaluationTests(unittest.TestCase):
    def test_vocabulary_reconstruction_checks_exact_source_and_order(self):
        header = b"cpg,chr,pos_hg19,island_relation,enhancer\n"
        rows = b"cg00000001,1,10,Island,True\nch.1,1,11,OpenSea,False\n"
        source = header + rows
        expected = b"cg00000001\nch.1\n"
        pin = hashlib.sha256(source).hexdigest()
        output_pin = hashlib.sha256(expected).hexdigest()
        self.assertEqual(reconstruct_vocabulary(source, pin, output_pin), expected)
        with self.assertRaises(ValueError):
            reconstruct_vocabulary(source, "0" * 64, output_pin)
        with self.assertRaises(ValueError):
            reconstruct_vocabulary(source, pin, "0" * 64)
        for bad in (
            b"incorrect\n" + rows,
            header,
            header + rows + rows,
            header + b"cg1,1\n",
            header + b",1,10,Island,True\n",
            header + b" cg1,1,10,Island,True\n",
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                reconstruct_vocabulary(bad, hashlib.sha256(bad).hexdigest(), output_pin)

    def test_gene_coverage_preserves_exact_pairs_and_gene_denominator(self):
        with tempfile.TemporaryDirectory() as tmp:
            vocab = Path(tmp) / "vocab.txt"
            pairs = Path(tmp) / "pairs.tsv"
            vocab.write_bytes(b"cg1\ncg2\ncg3\ncg4_replicate\nch.1\n")
            header = "cpg\tentrezid\tsymbol\talias\tgroup\n"
            rows = (
                "cg1\t1\tA\tA\tBody\n"
                "cg1\t2\tB\tB\tBody\n"
                "cg2\t1\tA\tA\tTSS1500\n"
                "cg3\t1\tA\tA\tBody\n"
                "cg4\t3\tC\tC\tBody\n"
                "ch.1\t2\tB\tB\tBody\n"
            )
            vp = hashlib.sha256(vocab.read_bytes()).hexdigest()

            def read(table):
                pairs.write_text(table, encoding="utf-8")
                return pinned_gene_coverage(
                    vocab, pairs, vp, hashlib.sha256(pairs.read_bytes()).hexdigest()
                )

            self.assertEqual(
                read(header + rows),
                {
                    "reference_mapped_probes": 5,
                    "vocabulary_mapped_probes": 4,
                    "reference_gene_pairs": 6,
                    "vocabulary_gene_pairs": 5,
                    "reference_genes": 3,
                    "vocabulary_genes": 2,
                    "reference_genes_ge3": 1,
                    "vocabulary_genes_ge3": 1,
                    "genes_with_all_reference_pairs_retained": 2,
                },
            )
            pp = hashlib.sha256(pairs.read_bytes()).hexdigest()
            for v, g in (("0" * 64, pp), (vp, "0" * 64)):
                with self.assertRaises(ValueError):
                    pinned_gene_coverage(vocab, pairs, v, g)
            for bad in (
                "bad\n" + rows,
                header,
                header + rows + rows.splitlines()[0] + "\n",
                header + "cg1\t0\tA\tA\tBody\n",
                header + "cg1\tA\tA\tA\tBody\n",
                header + " cg1\t1\tA\tA\tBody\n",
                header + "\t1\tA\tA\tBody\n",
                header + "cg1\t1\n",
            ):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    read(bad)
            for bad in (b"", b"cg1\ncg1\n", b" cg1\n", b"\n"):
                vocab.write_bytes(bad)
                pairs.write_text(header + rows, encoding="utf-8")
                with self.assertRaises(ValueError):
                    pinned_gene_coverage(
                        vocab,
                        pairs,
                        hashlib.sha256(bad).hexdigest(),
                        hashlib.sha256(pairs.read_bytes()).hexdigest(),
                    )

    def test_coverage_exact_identity_and_region_denominator(self):
        reference = {
            "cg1": "r1",
            "cg2": "r1",
            "cg3": "r1",
            "cg4": "r2",
            "cg5": None,
            "cg6": "r1",
            "cg7": "r2",
            "cg8": "r2",
        }
        result = coverage_audit(
            ["cg1", "cg2", "cg3", "cg4_a", "cg5", "cg6", "ch.1"],
            reference,
            {"cg1", "cg2", "cg3", "cg5", "cg7", "cg8"},
        )
        self.assertEqual(result["exact_matches"], 5)
        self.assertEqual(result["vocabulary_unmatched"], 2)
        self.assertEqual(result["coordinate_eligible_matches"], 4)
        self.assertEqual(result["reference_regions_ge3"], 2)
        self.assertEqual(result["vocabulary_regions_ge3"], 1)
        self.assertEqual(result["qc_pass_matches"], 4)
        self.assertEqual(result["qc_pass_regions_ge3"], 1)
        self.assertIsNone(coverage_audit(["cg1"], reference)["qc_pass_matches"])
        for bad in ([], ["cg1", "cg1"], [""], [" cg1"]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                coverage_audit(bad, reference)
        with self.assertRaises(ValueError):
            coverage_audit(["cg1"], reference, {"missing"})
        with self.assertRaises(ValueError):
            coverage_audit(["cg1"], {})
        with self.assertRaises(ValueError):
            coverage_audit(["cg1"], {"cg1": ""})

    def test_reference_reader_checks_pins_and_rejects_malformed_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            vocab = Path(tmp) / "vocab.txt"
            coords = Path(tmp) / "coordinates.tsv"
            vocab.write_bytes(b"cg1\ncg2\nch.1\n")
            header = (
                "probe\tbuild\tchr\tnative_start1\tnative_end1\tstrand\tstart0\tend0\t"
                "region\tduplicate_anchor\thistorical_comparison\n"
            )
            row = "cg1\thg38\tchr1\t1\t2\t+\t0\t2\tr1\tFALSE\tsame_anchor\n"
            dup = row.replace("cg1", "cg2").replace("FALSE", "TRUE")
            vp = hashlib.sha256(vocab.read_bytes()).hexdigest()

            def read(table):
                coords.write_bytes(table.encode())
                cp = hashlib.sha256(coords.read_bytes()).hexdigest()
                return pinned_reference_coverage(vocab, coords, vp, cp)

            result = read(header + row + dup)
            self.assertEqual(result["exact_matches"], 2)
            self.assertEqual(result["coordinate_eligible_matches"], 1)
            cp = hashlib.sha256(coords.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                pinned_reference_coverage(vocab, coords, "0" * 64, cp)
            with self.assertRaises(ValueError):
                pinned_reference_coverage(vocab, coords, vp, "0" * 64)
            for table in (
                "wrong\n" + row,
                header + row + row,
                header + row.replace("FALSE", "unknown"),
                header + "cg1\n",
            ):
                with self.subTest(table=table), self.assertRaises(ValueError):
                    read(table)

    def setUp(self):
        self.train = {"synthetic-a": {"p": 0.0, "q": 0.2}, "synthetic-b": {"p": 0.5}}
        self.test = {"synthetic-c": {"p": 0.75, "q": 0.4}, "synthetic-d": {"q": 0.6}}
        self.identities = {
            "synthetic-a": ("a", "fa", "study1"),
            "synthetic-b": ("b", "fb", "study1"),
            "synthetic-c": ("c", "fc", "study2"),
            "synthetic-d": ("d", "fd", "study2"),
        }
        self.mask = {("synthetic-c", "p"), ("synthetic-d", "q")}

    def test_training_only_mean_and_paired_metrics(self):
        visible = masked_inputs(self.test, self.mask)
        self.assertEqual(visible, {"synthetic-c": {"q": 0.4}, "synthetic-d": {}})
        self.assertEqual(self.test["synthetic-c"]["p"], 0.75)
        result = evaluate(self.train, self.test, self.identities, self.mask)
        self.assertEqual(result["eligible_targets"], 2)
        mean = result["training_probe_mean"]
        self.assertEqual(mean["scored"], 2)
        self.assertAlmostEqual(mean["mae"], 0.45)
        self.assertAlmostEqual(mean["rmse"], math.sqrt(0.205))
        self.assertAlmostEqual(mean["bias"], -0.45)
        self.assertEqual(result["observed_only"]["scored"], 0)
        self.assertIsNone(result["observed_only"]["rmse"])
        self.assertIsNone(result["candidate"])
        pred = {"synthetic-c": {"p": 0.7, "q": 0.4}, "synthetic-d": {"q": 0.55}}
        result = evaluate(self.train, self.test, self.identities, self.mask, pred)
        self.assertEqual(result["candidate"]["scored"], 2)
        self.assertAlmostEqual(result["candidate"]["mae"], 0.05)
        self.assertEqual(result["paired"]["scored"], 2)
        self.assertAlmostEqual(result["paired"]["mean_mae_delta"], -0.4)
        self.assertEqual(result["paired"]["declared_participants"], 2)

    def test_abstention_and_unseen_training_probe(self):
        self.test["synthetic-d"]["r"] = 0.9
        self.mask.add(("synthetic-d", "r"))
        result = evaluate(self.train, self.test, self.identities, self.mask, {})
        self.assertEqual(result["training_probe_mean"]["scored"], 2)
        self.assertEqual(result["eligible_targets"], 3)
        self.assertIsNone(result["paired"]["mean_mae_delta"])
        self.assertEqual(result["candidate"]["scored"], 0)
        pred = {"synthetic-d": {"r": 0.8, "q": 0.6}}
        result = evaluate(self.train, self.test, self.identities, self.mask, pred)
        self.assertEqual(result["candidate"]["scored"], 2)
        self.assertEqual(result["paired"]["scored"], 1)
        self.assertAlmostEqual(result["paired"]["mean_mae_delta"], -0.4)

    def test_leakage_and_invalid_inputs(self):
        for value in (
            ("a", "fc", "study2"),
            ("c", "fa", "study2"),
            ("c", "fc", "study1"),
            ("", "fc", "study2"),
            ("unknown", "fc", "study2"),
            ("c", "fc"),
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                evaluate(self.train, self.test, self.identities | {"synthetic-c": value}, self.mask)
        for bad in [-0.1, 1.1, math.nan, math.inf, True]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate(
                    self.train | {"synthetic-a": {"p": bad}}, self.test, self.identities, self.mask
                )
        with self.assertRaises(ValueError):
            evaluate(self.train | {"synthetic-a": {"": 0.1}}, self.test, self.identities, self.mask)
        for bad_mask in [set(), {("synthetic-c", "absent")}, {("synthetic-a", "p")}]:
            with self.subTest(mask=bad_mask), self.assertRaises(ValueError):
                evaluate(self.train, self.test, self.identities, bad_mask)
        for pred in [
            {"synthetic-x": {"p": 0.1}},
            {"synthetic-c": {"q": 0.1}},
            {"synthetic-c": {"p": math.inf}},
            {"synthetic-c": {"r": 0.1}},
        ]:
            with self.subTest(pred=pred), self.assertRaises(ValueError):
                evaluate(self.train, self.test, self.identities, self.mask, pred)
        for bad_train, bad_test, ids in [
            ({}, self.test, self.identities),
            (self.train, {}, self.identities),
            (self.train, self.train, self.identities),
            (self.train, self.test, {}),
            (
                {"real": {"p": 0.1}},
                self.test,
                self.identities | {"real": ("e", "fe", "study1")},
            ),
            (self.train | {"synthetic-a": {}}, self.test, self.identities),
        ]:
            with self.subTest(train=bad_train, test=bad_test), self.assertRaises(ValueError):
                evaluate(bad_train, bad_test, ids, self.mask)

    def test_file_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "core.npz"
            payload = b"synthetic fixture"
            path.write_bytes(payload)
            pin = hashlib.sha256(payload).hexdigest()
            self.assertEqual(verify_artifact(path, len(payload), pin), pin)
            for size, digest in ((len(payload), "0" * 64), (len(payload), "not-a-hash"), (0, pin)):
                with self.subTest(size=size, digest=digest), self.assertRaises(ValueError):
                    verify_artifact(path, size, digest)
            path.write_bytes(payload[:-1])
            with self.assertRaises(ValueError):
                verify_artifact(path, len(payload), pin)
            alias = Path(tmp) / "alias.npz"
            alias.symlink_to(path)
            with self.assertRaises(ValueError):
                verify_artifact(alias, len(payload) - 1, pin)
            with self.assertRaises(ValueError):
                verify_artifact(Path(tmp), 1, pin)
