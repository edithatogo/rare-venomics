"""Invented wire-family counterexamples; not an array or numerical-method oracle."""

import contextlib
import gzip
import hashlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qualify_technical_arrays as q


def pin(path, relative):
    return {
        "path": relative,
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


class TechnicalReceivingTests(unittest.TestCase):
    def test_both_triggers_cover_the_shared_reference_and_separate_inputs(self):
        workflow = ".github/workflows/rare-disease-foundations.yml"
        spec = yaml.load((q.ROOT / workflow).read_text(), Loader=yaml.BaseLoader)
        shared = "research/qualification/t07-reference-2026-11-23/"
        required = {
            workflow,
            "scripts/tests/replay_technical_array_repair.py",
            "scripts/tests/test_replay_technical_array_repair.py",
            "tools/sesame-rs/**",
            "scripts/tests/test_qualify_technical_arrays.py",
            "research/contracts/sesame-hm450-raw-q-v1.json",
            "research/contracts/sesame-hm450-stages-v1.json",
            shared + "reference-sources.json",
            shared + "reference-evidence.json",
        }
        for event in ("pull_request", "push"):
            with self.subTest(event=event):
                self.assertEqual(required.difference(spec["on"][event]["paths"]), set())
        self.assertEqual(spec["on"]["push"]["branches"], ["main"])
        steps = spec["jobs"]["sesame-repair-parity"]["steps"]
        original, additional = [
            item["run"]
            for item in steps
            if "python scripts/tests/replay_technical_array_repair.py" in item.get("run", "")
        ]
        self.assertIn("sesame-repair/technical-arrays --profiles", original)
        self.assertNotIn("--hm450", original)
        self.assertIn("sesame-repair/hm450 --hm450", additional)
        self.assertNotIn("--profiles", additional)
        (intake,) = [x for x in steps if x.get("id") == "receive_sources"]
        self.assertIn("receive_r_sources(root,", intake["run"])
        self.assertIn("uv run --no-project --python 3.15.2", intake["run"])
        (check,) = [x for x in steps if x.get("name") == "Confirm source identity after execution"]
        self.assertEqual(
            check["if"], "(success() || failure()) && steps.receive_sources.outcome == 'success'"
        )
        self.assertIn("check_r_sources(root,", check["run"])
        self.assertIn("source-hashes.json", check["run"])
        self.assertLess(steps.index(intake), steps.index(check))

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.ids = ["cg11111111_TC21", "cg11111111_TC22", "ctl_101_NEGATIVE"]
        self.stages = ["raw", "Q", "QC", "QCD", "QCDP", "QCDPB"]
        self.ordering = self.inputs / "ordering.tsv.gz"
        with gzip.open(self.ordering, "wt") as output:
            output.write("Probe_ID\tM\tU\tcol\n")
            for i, name in enumerate(self.ids):
                output.write(f"{name}\tNA\t{100 + i}\t2\n")
        (self.inputs / "raw.input").write_bytes(b"invented transport fixture")
        self.contract = {
            "stages": self.stages,
            "platforms": {
                "EPIC": {
                    "rows": 3,
                    "assets": {"ordering": pin(self.ordering, "ordering.tsv.gz")},
                    "raw_objects": {"wire": pin(self.inputs / "raw.input", "raw.input")},
                }
            },
            "limits": {
                "max_stage_bytes": 10000,
                "max_stage_line_bytes": 4096,
                "max_stage_rows": 3,
                "max_stage_output_total_bytes": 1000000,
            },
            "comparison": {
                "exact_stages": ["raw", "Q", "QC"],
                "absolute_tolerance": 1e-12,
                "relative_tolerance": 1e-12,
            },
        }
        self.roots = {engine: self.root / engine for engine in q.ENGINES}
        for engine, root in self.roots.items():
            (root / "EPIC").mkdir(parents=True)
            for stage in self.stages:
                p = ["0.03125", "0.5", "1"] if stage in ("QCDP", "QCDPB") else ["NA"] * 3
                rows = [
                    [self.ids[0], "G", "1", "3", "0.25", "0.25", p[0], "0"],
                    [self.ids[1], "R", "3", "1", "NA", "0.75", p[1], "1"],
                    [self.ids[2], "2", "NA", "NA", "NA", "NA", p[2], "1"],
                ]
                if engine == "Rust":
                    rows = [row + [flag] for row, flag in zip(rows, ["1", "3", "5"], strict=True)]
                self.write(engine, stage, rows)

    def path(self, engine, stage):
        return self.roots[engine] / "EPIC" / (stage + ".tsv")

    def write(self, engine, stage, rows):
        header = q.HEADER + (["flags"] if engine == "Rust" else [])
        self.path(engine, stage).write_text(
            "\n".join("\t".join(row) for row in [header, *rows]) + "\n"
        )

    def change(self, engine, stage, row, field, new):
        path = self.path(engine, stage)
        rows = [line.split("\t") for line in path.read_text().splitlines()]
        rows[row + 1][q.HEADER.index(field) if field != "flags" else 8] = new
        path.write_text("\n".join("\t".join(x) for x in rows) + "\n")

    def receive(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return q.receive(self.inputs, self.roots, self.contract)

    def test_exact_finite_matches_preserve_all_previous_errors(self):
        # Distinct missing sides, sign changes at zero and a subtraction
        # overflow must survive a later run of exact matches.
        for exact in (True, False):
            metric = q.NumericComparison()
            samples = [
                (None, 1.0),
                (-1.0, None),
                (None, None),
                (3.0, 4.0),
                (sys.float_info.max, -sys.float_info.max),
                (0.0, -0.0),
                (sys.float_info.max, sys.float_info.max),
                (5e-324, 5e-324),
            ]
            for left, right in samples:
                metric.add(left, right, exact, 1e-12, 1e-12)
            self.assertEqual(
                metric.record(),
                {
                    "denominator": 8,
                    "paired_finite": 5,
                    "both_na": 1,
                    "left_na": 2,
                    "right_na": 2,
                    "na_mismatches": 2,
                    "over_tolerance": 2,
                    "maximum_absolute_error": None,
                    "maximum_relative_error": 2.0,
                    "absolute_error_overflows": 1,
                    "parity_passed": False,
                },
            )
            self.assertEqual(metric.maximum_absolute_error, 1.0)

    def test_equal_values_keep_the_original_per_field_rule(self):
        for exact, absolute, relative, accepted in [
            (True, -1, -1, True),
            (False, -1, -1, False),
            (False, -1, 0, True),
            (False, 0, -1, True),
            (False, 0, 0, True),
        ]:
            metric = q.NumericComparison()
            for a, b in [(1.0, 1.0), (-0.0, 0.0), (-0.5, -0.5)]:
                metric.add(a, b, exact, absolute, relative)
            record = metric.record()
            self.assertEqual(record["denominator"], 3)
            self.assertEqual(record["paired_finite"], 3)
            self.assertEqual(record["over_tolerance"], 0 if accepted else 3)
            self.assertEqual(record["maximum_absolute_error"], 0.0)
            self.assertEqual(record["maximum_relative_error"], 0.0)
            self.assertEqual(record["parity_passed"], accepted)

    def test_complete_family_denominators_and_no_probe_rows_in_aggregate(self):
        result = self.receive()
        self.assertEqual(result["status"], "diagnostic_complete")
        self.assertTrue(result["all_parity_passed"])
        self.assertTrue(result["supplementary_all_parity_passed"])
        self.assertFalse(result["supplementary_overrides_primary"])
        for stage in self.stages:
            item = result["platforms"]["EPIC"][stage]
            self.assertEqual(item["rust_flag_counts"], {"1": 1, "3": 1, "5": 1})
            self.assertEqual(set(item["pairs"]), {"C_vs_R", "C_vs_Rust"})
            self.assertEqual(set(item["supplementary_pairs"]), {"R_vs_Rust"})
            for pair in [*item["pairs"].values(), *item["supplementary_pairs"].values()]:
                self.assertEqual(pair["rows"], 3)
                self.assertEqual(pair["numeric_fields"]["methylated"]["paired_finite"], 2)
                self.assertEqual(pair["numeric_fields"]["methylated"]["both_na"], 1)
                self.assertEqual(pair["numeric_fields"]["beta"]["both_na"], 2)
                self.assertTrue(all(x["denominator"] == 3 for x in pair["numeric_fields"].values()))
            for engine in q.ENGINES:
                self.assertEqual(
                    item["stage_files"][engine]["sha256"], q.digest(self.path(engine, stage))
                )
        encoded = json.dumps(result)
        self.assertFalse(any(identity in encoded for identity in self.ids))

    def test_distinct_pair_oracles_and_supplement_cannot_rescue_primary(self):
        # C says 1; both independently labelled alternatives say 2. The two
        # primary pairs fail while the separately frozen R/Rust pair agrees.
        self.change("R", "raw", 0, "methylated", "2")
        self.change("Rust", "raw", 0, "methylated", "2")
        result = self.receive()
        self.assertEqual(result["status"], "diagnostic_complete")
        self.assertEqual(result["parity_qualification"], "held")
        self.assertFalse(result["all_parity_passed"])
        self.assertTrue(result["supplementary_all_parity_passed"])
        pair = result["platforms"]["EPIC"]["raw"]["pairs"]["C_vs_R"]
        self.assertEqual(pair["numeric_fields"]["methylated"]["over_tolerance"], 1)
        self.assertEqual(pair["numeric_fields"]["methylated"]["maximum_absolute_error"], 1)

    def test_exact_stages_do_not_borrow_later_tolerance(self):
        for stage in ("raw", "Q", "QC"):
            self.change("R", stage, 0, "methylated", repr(math.nextafter(1.0, math.inf)))
        result = self.receive()
        for stage in ("raw", "Q", "QC"):
            self.assertFalse(result["platforms"]["EPIC"][stage]["pairs"]["C_vs_R"]["parity_passed"])
        self.assertTrue(result["platforms"]["EPIC"]["QCD"]["pairs"]["C_vs_R"]["parity_passed"])

    def test_absolute_or_relative_boundary_and_zero_formula(self):
        for left, right, exact, expected in (
            (0.0, 1e-12, False, True),
            (0.0, math.nextafter(1e-12, math.inf), False, False),
            (1e6, 1e6 + 5e-7, False, True),
            (1e6, 1e6 + 2e-6, False, False),
            (0.0, -0.0, True, True),
            (1.0, math.nextafter(1.0, math.inf), True, False),
            (None, None, False, True),
            (None, 0.0, False, False),
            (0.0, None, False, False),
        ):
            with self.subTest(left=left, right=right, exact=exact):
                metric = q.NumericComparison()
                metric.add(left, right, exact, 1e-12, 1e-12)
                self.assertEqual(metric.record()["parity_passed"], expected)
        # Extreme finite wire values must not silently produce JSON infinity.
        metric = q.NumericComparison()
        metric.add(1e308, -1e308, False, 1e-12, 1e-12)
        self.assertFalse(metric.record()["parity_passed"])
        self.assertEqual(metric.maximum_relative_error, 2.0)
        self.assertIsNone(metric.record()["maximum_absolute_error"])
        json.dumps(metric.record(), allow_nan=False)

    def test_post_d_relative_pass_and_later_independent_failure(self):
        for engine in q.ENGINES:
            self.change(engine, "QCD", 0, "methylated", "1000000")
        self.change("R", "QCD", 0, "methylated", repr(1e6 + 5e-7))
        self.change("Rust", "QCD", 0, "methylated", "1000001")
        result = self.receive()["platforms"]["EPIC"]["QCD"]
        self.assertTrue(result["pairs"]["C_vs_R"]["parity_passed"])
        self.assertFalse(result["pairs"]["C_vs_Rust"]["parity_passed"])
        self.assertFalse(result["supplementary_pairs"]["R_vs_Rust"]["parity_passed"])

    def test_missingness_and_discrete_mismatches_are_complete_held_diagnostics(self):
        self.change("R", "QCDPB", 2, "methylated", "0")
        self.change("R", "QCDPB", 0, "channel", "R")
        self.change("R", "QCDPB", 0, "mask", "1")
        result = self.receive()["platforms"]["EPIC"]["QCDPB"]["pairs"]["C_vs_R"]
        self.assertFalse(result["parity_passed"])
        self.assertEqual(result["rows"], 3)
        self.assertEqual(result["channel_mismatches"], 1)
        self.assertEqual(result["mask_mismatches"], 1)
        numeric = result["numeric_fields"]["methylated"]
        self.assertEqual(
            (numeric["denominator"], numeric["paired_finite"], numeric["na_mismatches"]), (3, 2, 1)
        )

    def test_missing_surplus_reordered_or_duplicate_rows_are_hard_errors(self):
        for engine in q.ENGINES:
            path = self.path(engine, "raw")
            original = path.read_text()
            lines = original.splitlines()
            changes = [
                lines[:-1],
                lines + [lines[-1]],
                [lines[0], lines[2], lines[1], lines[3]],
                [lines[0], lines[1], lines[1], lines[3]],
            ]
            for changed in changes:
                path.write_text("\n".join(changed) + "\n")
                with self.subTest(engine=engine, changed=changed), self.assertRaises(ValueError):
                    self.receive()
            path.write_text(original)

    def test_invalid_schemas_numeric_encodings_masks_channels_and_flags(self):
        for engine, field, values in (
            ("C", "channel", ["x", "NA", ""]),
            ("R", "mask", ["2", "0.0", "NA"]),
            ("R", "methylated", ["NaN", "nan", "Inf", "1e999", "", " 1", "1_000", "０"]),
            ("Rust", "flags", ["-1", "4294967296", "01", "0.5", "NA"]),
        ):
            path = self.path(engine, "raw")
            original = path.read_text()
            for invalid in values:
                self.change(engine, "raw", 0, field, invalid)
                with (
                    self.subTest(engine=engine, field=field, invalid=invalid),
                    self.assertRaises(ValueError),
                ):
                    self.receive()
                path.write_text(original)
        path = self.path("C", "raw")
        original = path.read_bytes()
        for content in (
            b"bad\n",
            original.replace(b"\n", b"\textra\n", 1),
            original.replace(b"\t1\t", b"\t\xff\t", 1),
            original + b"x" * 4097,
        ):
            path.write_bytes(content)
            with self.assertRaises(ValueError):
                self.receive()
        path.write_bytes(original)
        rows = [line.split("\t") for line in path.read_text().splitlines()]
        rows[1].pop()
        path.write_text("\n".join("\t".join(row) for row in rows) + "\n")
        with self.assertRaisesRegex(ValueError, "column count"):
            self.receive()

    def test_source_hash_size_count_and_bound_tampering(self):
        path = self.inputs / "raw.input"
        original = path.read_bytes()
        for changed in (b"x" * len(original), original + b"x"):
            path.write_bytes(changed)
            with self.assertRaises(ValueError):
                self.receive()
        path.write_bytes(original)
        for key, value in (
            ("max_stage_bytes", 10),
            ("max_stage_rows", 2),
            ("max_stage_output_total_bytes", 10),
            ("max_stage_line_bytes", 3),
        ):
            saved = self.contract["limits"][key]
            self.contract["limits"][key] = value
            with self.assertRaises(ValueError):
                self.receive()
            self.contract["limits"][key] = saved
        self.contract["platforms"]["EPIC"]["raw_objects"]["wire"]["path"] = "../outside"
        with self.assertRaisesRegex(ValueError, "unsafe input"):
            self.receive()

    def test_ordering_duplicate_missing_surplus_and_header(self):
        for content in (
            "bad\n",
            "Probe_ID\tM\tU\tcol\na\tNA\t1\t2\n",
            "Probe_ID\tM\tU\tcol\na\tNA\t1\t2\na\tNA\t1\t2\na\tNA\t1\t2\n",
        ):
            with gzip.open(self.ordering, "wt") as output:
                output.write(content)
            with self.assertRaises(ValueError):
                q.ordered_ids(self.ordering, 3, 4096)
        with gzip.open(self.ordering, "wt") as output:
            output.write(
                "Probe_ID\tM\tU\tcol\na\tNA\t1\t2\nb\tNA\t1\t2\nc\tNA\t1\t2\nd\tNA\t1\t2\n"
            )
        with self.assertRaisesRegex(ValueError, "surplus"):
            q.ordered_ids(self.ordering, 3, 4096)

    def test_producer_alias_and_file_change_cannot_fake_parity(self):
        path = self.path("R", "raw")
        original = path.read_bytes()
        path.unlink()
        os.link(self.path("C", "raw"), path)
        with self.assertRaisesRegex(ValueError, "alias"):
            self.receive()
        path.unlink()
        path.write_bytes(original)
        real_state = q.state
        calls = 0

        def changed(selected):
            nonlocal calls
            calls += 1
            value = real_state(selected)
            return (*value[:3], value[3] + 1, value[4]) if calls > 3 else value

        with (
            patch.object(q, "state", side_effect=changed),
            self.assertRaisesRegex(ValueError, "changed"),
        ):
            self.receive()
        with self.assertRaisesRegex(ValueError, "complete producer"):
            q.receive(self.inputs, {"C": self.roots["C"]}, self.contract)

    def test_frozen_primary_and_supplement_and_source_manifests(self):
        q.load_contract()
        wrong = self.root / "wrong.json"
        wrong.write_text("{}")
        for name in ("CONTRACT", "SUPPLEMENT"):
            with patch.object(q, name, wrong), self.assertRaisesRegex(ValueError, "contract drift"):
                q.load_contract()
        with patch.object(q, "EVIDENCE", self.root):
            (self.root / "platform-fixture-source-audit.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "audit drift"):
                q.load_contract()

    def test_cli_completion_is_separate_from_parity_and_refuses_overwrite(self):
        self.change("R", "raw", 0, "methylated", "2")
        output = self.root / "artifacts/verification/result.json"
        args = [
            "--input-root",
            str(self.inputs),
            "--c-root",
            str(self.roots["C"]),
            "--r-root",
            str(self.roots["R"]),
            "--rust-root",
            str(self.roots["Rust"]),
            "--output",
            str(output),
        ]
        with (
            patch.object(q, "ROOT", self.root),
            patch.object(q, "load_contract", return_value=self.contract),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(q.main(args), 0)
            result = json.loads(output.read_text())
            self.assertEqual(result["status"], "diagnostic_complete")
            self.assertFalse(result["all_parity_passed"])
            self.assertFalse(result["scientific_admission"])
            with self.assertRaisesRegex(ValueError, "already exists"):
                q.main(args)
            self.path("C", "raw").write_text("bad\n")
            args[-1] = str(output.with_name("invalid.json"))
            self.assertEqual(q.main(args), 1)
            self.assertEqual(json.loads(Path(args[-1]).read_text())["status"], "invalid")
            args[-1] = str(self.root / "outside.json")
            with self.assertRaisesRegex(ValueError, "unsafe output"):
                q.main(args)
            link = output.parent / "link"
            link.symlink_to(self.root)
            args[-1] = str(link / "result.json")
            with self.assertRaisesRegex(ValueError, "unsafe output"):
                q.main(args)


if __name__ == "__main__":
    unittest.main()
