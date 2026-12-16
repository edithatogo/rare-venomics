"""Counterexamples for the receiving adapter; real C/R execution is separate."""

import contextlib
import copy
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qualify_mapping_comparators as q


def table(path, header, rows):
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


class MappingReceivingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.contract, self.fixture = q.load_inputs()
        self.c, self.r, self.rust, self.audit = [
            self.root / name for name in ("c.tsv", "r.tsv", "rust.tsv", "audit.tsv")
        ]
        reference = []
        rust = []
        # Explicit status/count expectations for this fixed teaching fixture.
        indices = ["6", "0,1", "4,5", "", "2,3", "7"]
        counts = {
            "first_finite": [[1, 1], [1, 1], [0, 0], [0, 0], [1, 1], [1, 1]],
            "first_source_row": [[1, 1], [1, 1], [0, 0], [0, 0], [0, 1], [1, 1]],
            "mean_observed": [[1, 1], [2, 2], [0, 0], [0, 0], [1, 1], [1, 1]],
        }
        flags = [[1, 1], [1, 1], [4, 4], [8, 8], [1, 1], [1, 1]]
        for method in q.METHODS:
            for i, target in enumerate(self.fixture["target_ids"]):
                for j, assay in enumerate(self.fixture["assays"]):
                    number = self.fixture["expected_values"][method][i][j]
                    row = [method, target, assay, "NA" if number is None else number]
                    flag = (
                        5
                        if (method, target, assay) == ("first_source_row", "cg00000002", "A")
                        else flags[i][j]
                    )
                    rust.append([*row, flag, counts[method][i][j], indices[i]])
                    if method != "first_finite" and not (
                        method == "mean_observed" and target == "cg00000006"
                    ):
                        reference.append(row)
        table(self.c, q.HEADER, reference)
        table(self.r, q.HEADER, list(reversed(reference)))
        table(self.rust, q.RUST_HEADER, rust)
        table(
            self.audit,
            ["feature_id", "assay_id", "value", "flags"],
            [
                [source, assay, "NA" if value is None else value, 4 if value is None else 1]
                for source, values in zip(
                    self.fixture["source_ids"], self.fixture["source_values"], strict=True
                )
                for assay, value in zip(self.fixture["assays"], values, strict=True)
            ],
        )

    def compare(self):
        return q.compare(self.fixture, self.c, self.r, self.rust, self.audit)

    def test_complete_families_and_explicit_missing_first_divergence(self):
        result = self.compare()
        self.assertEqual(result["source_cells"], 16)
        self.assertEqual(result["rust_result_cells"], 36)
        self.assertEqual(result["reference_result_cells_each"], 22)
        self.assertEqual(result["matched_first_row_cells"], 12)
        self.assertEqual(result["matched_native_mean_cells"], 10)
        self.assertEqual(result["receiving_mean_unmeasured_target_cells"], 2)
        self.assertEqual(
            result["legacy_first_finite_divergences"],
            [{"target_id": "cg00000002", "assay_id": "A", "reference": None, "first_finite": 0.5}],
        )
        self.assertIs(result["scientific_admission"], False)
        # Independently simple exact dyadic answers; no reference function is mocked.
        self.assertEqual((0.25 + 0.75) / 2, 0.5)
        c, _ = q.read_results(self.c)
        self.assertEqual(c[("mean_observed", "cg00000001", "A")], 0.5)
        self.assertIsNone(c[("first_source_row", "cg00000002", "A")])
        self.assertEqual(c[("mean_observed", "cg00000002", "A")], 0.5)

    def test_no_missing_extra_duplicate_or_wrong_value_rows(self):
        for path in (self.c, self.r, self.rust):
            original = path.read_text()
            for changed in (
                "\n".join(original.splitlines()[:-1]) + "\n",
                original + original.splitlines()[1] + "\n",
                original.replace("cg00000004", "unknown", 1),
                original.replace("\t0.25", "\t0.251", 1),
                original.replace("\tNA", "\t0", 1),
            ):
                with self.subTest(path=path, changed=changed[:80]):
                    path.write_text(changed)
                    with self.assertRaises(ValueError):
                        self.compare()
            path.write_text(original)

    def test_flags_count_and_source_lineage_are_not_reference_status_parity(self):
        original = self.rust.read_text()
        for old, new in (
            ("\t0.0\t1\t1\t6", "\t0.0\t4\t1\t6"),
            ("\t0.0\t1\t1\t6", "\t0.0\t1\t2\t6"),
            ("\t0.0\t1\t1\t6", "\t0.0\t1\t1\t7"),
            ("\tNA\t5\t0\t2,3", "\tNA\t4\t0\t2,3"),
        ):
            self.assertIn(old, original)
            self.rust.write_text(original.replace(old, new, 1))
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, "lineage"):
                self.compare()
        self.rust.write_text(original)
        self.fixture["expected_first_finite_divergences"] = []
        with self.assertRaisesRegex(ValueError, "divergence"):
            self.compare()

    def test_identical_full_input_audit_is_mandatory(self):
        original = self.audit.read_text()
        for changed in (
            original.replace("cg00000001_TC21", "cg00000001", 1),
            original.replace("\t0.25\t1", "\t0.75\t1", 1),
            original.replace("\tNA\t4", "\tNA\t8", 1),
            "\n".join(original.splitlines()[:-1]) + "\n",
        ):
            self.audit.write_text(changed)
            with self.assertRaisesRegex(ValueError, "input audit"):
                self.compare()
        self.audit.write_text(original)

    def test_malformed_tables_and_numeric_inputs_rejected(self):
        for value in ("NaN", "inf", "-0.1", "1.1", "true", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                q.value(value)
        self.assertIsNone(q.value("NA"))
        self.assertEqual(q.value("0"), 0)
        self.assertEqual(q.value("1"), 1)
        for content in (
            "bad\n",
            "method\ttarget_id\tassay_id\tvalue\nx\ty\tA\n",
            "method\ttarget_id\tassay_id\tvalue\nx\ty\tA\t.5\textra\n",
            "x" * (64 * 1024),
        ):
            self.c.write_text(content)
            with self.assertRaises(ValueError):
                q.read_results(self.c)
        self.c.unlink()
        with self.assertRaises(ValueError):
            q.read_results(self.c)

    def test_materialized_inputs_retain_source_ids_absent_target_and_na(self):
        q.write_fixture(self.fixture, self.root / "input")
        rows = q.read_table(self.root / "input/values.tsv", ["Probe_ID", "A", "B"])
        self.assertEqual([r["Probe_ID"] for r in rows], self.fixture["source_ids"])
        self.assertEqual(rows[2]["A"], "NA")
        self.assertEqual(rows[3]["A"], "0.5")
        mapping = q.read_table(self.root / "input/mapping.tsv", ["ID_source", "ID_target"])
        self.assertEqual(len(mapping), 9)
        self.assertIn({"ID_source": "NA", "ID_target": "cg00000006"}, mapping)
        self.assertEqual(sum(r["ID_target"] == "cg00000001" for r in mapping), 2)
        with self.assertRaises(FileExistsError):
            q.write_fixture(self.fixture, self.root / "input")

    def test_frozen_contract_and_fixture_identity(self):
        # A mistyped nested rust-toolchain path previously blocked the actual
        # replay before compilation; bind the real workspace pin and sources.
        self.assertEqual(len(q.SOURCE_PATHS), len(set(q.SOURCE_PATHS)))
        self.assertIn("rust-toolchain.toml", q.SOURCE_PATHS)
        for name in q.SOURCE_PATHS:
            self.assertTrue((q.ROOT / name).is_file(), name)
        folder = self.root / "evidence"
        folder.mkdir()
        for name in ("fixture.json", "contract.json"):
            shutil.copyfile(q.EVIDENCE / name, folder / name)
        with patch.object(q, "EVIDENCE", folder):
            q.load_inputs()
            (folder / "fixture.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "fixture drift"):
                q.load_inputs()
            (folder / "contract.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "contract drift"):
                q.load_inputs()

    def test_r_download_checks_bytes_hash_url_status_and_no_redirect_handler(self):
        body = b"unchanged upstream function bytes\n"
        contract = {
            "r_source_revision": "a" * 40,
            "r_files": {
                "sesame.R": {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
            },
        }
        for scenario in ("valid", "size", "hash", "redirect", "status"):
            with self.subTest(scenario=scenario):
                current = copy.deepcopy(contract)
                response = MagicMock()
                response.__enter__.return_value = response
                response.geturl.return_value = (
                    "https://raw.githubusercontent.com/bioc/sesame/" + "a" * 40 + "/R/sesame.R"
                )
                response.getcode.return_value = 200
                response.read.return_value = body
                if scenario == "size":
                    response.read.return_value = body[:-1]
                if scenario == "hash":
                    current["r_files"]["sesame.R"]["sha256"] = "0" * 64
                if scenario == "redirect":
                    response.geturl.return_value = "https://example.invalid/"
                if scenario == "status":
                    response.getcode.return_value = 302
                with patch.object(q.urllib.request, "build_opener") as opener:
                    opener.return_value.open.return_value = response
                    if scenario == "valid":
                        self.assertEqual(
                            q.download_r(current, self.root / scenario),
                            {"sesame.R": hashlib.sha256(body).hexdigest()},
                        )
                    else:
                        with self.assertRaises(ValueError):
                            q.download_r(current, self.root / scenario)
                    self.assertIsInstance(opener.call_args.args[0], q.NoRedirect)

    def test_process_failures_are_not_success_receipts(self):
        q.run([sys.executable, "-c", "print('adapter-output')"], self.root / "success.log")
        self.assertEqual((self.root / "success.log").read_text(), "adapter-output\n")
        with self.assertRaises(subprocess.CalledProcessError):
            q.run([sys.executable, "-c", "raise SystemExit(7)"], self.root / "failed.log")
        for index, error in enumerate(
            (
                None,
                ValueError("comparison failed"),
                OSError("missing"),
                subprocess.TimeoutExpired(["reference"], 300),
            )
        ):
            output = self.root / "artifacts/verification" / str(index)
            with (
                patch.object(q, "ROOT", self.root),
                patch.object(q, "git", return_value="a" * 40),
                patch.object(q, "execute", return_value={}, side_effect=error),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                arguments = [
                    "--native-source",
                    str(self.root),
                    "--rscript",
                    str(self.root / "Rscript"),
                    "--output",
                    str(output),
                ]
                self.assertEqual(q.main(arguments), int(error is not None))
                result = json.loads((output / "receipt.json").read_text())
                self.assertIs(result["scientific_admission"], False)
                self.assertEqual(result["status"] == "failed", error is not None)
                with self.assertRaises(FileExistsError):
                    q.main(arguments)

    def test_sanitizer_compile_route_keeps_the_full_frozen_mapping_comparison(self):
        native = self.root / "native"
        for name in ("src/mapping.o", "YAME/libyame.a", "YAME/htslib/libhts.a"):
            path = native / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"invented object identity")
        for enabled in (False, True):
            output = self.root / ("sanitizers" if enabled else "ordinary")
            output.mkdir()

            def run(command, destination, output=output, **kwargs):
                if command[0] == "cc":
                    Path(command[-1]).write_bytes(b"invented compiled adapter")
                elif command[0].endswith("mapping-reference"):
                    shutil.copyfile(self.c, output / "c.tsv")
                elif command[0].endswith("Rscript"):
                    shutil.copyfile(self.r, output / "r.tsv")
                else:
                    shutil.copyfile(self.rust, output / "rust.tsv")
                    shutil.copyfile(self.audit, output / "rust-input.tsv")

            with (
                patch.dict(os.environ, RARE_C_SANITIZERS="1" if enabled else "0"),
                patch.object(q.platform, "system", return_value="Linux"),
                patch.object(q, "check_source"),
                patch.object(q, "download_r", return_value={}),
                patch.object(q.subprocess, "check_output", return_value="-lz -lm"),
                patch.object(q, "run", side_effect=run),
            ):
                result = q.execute(
                    native, self.root / "Rscript", output, self.contract, self.fixture
                )
            self.assertEqual("-fsanitize=address,undefined" in result["c_compile_command"], enabled)
            self.assertEqual(result["reference_result_cells_each"], 22)
            self.assertFalse(result["scientific_admission"])
        with (
            patch.dict(os.environ, RARE_C_SANITIZERS="1"),
            patch.object(q.platform, "system", return_value="Darwin"),
            self.assertRaisesRegex(ValueError, "requires Linux"),
        ):
            q.execute(native, self.root / "Rscript", self.root, self.contract, self.fixture)

    def test_unsafe_output_never_replaces_existing_evidence(self):
        with patch.object(q, "ROOT", self.root):
            arguments = [
                "--native-source",
                str(self.root),
                "--rscript",
                "Rscript",
                "--output",
                str(self.root / "outside"),
            ]
            with self.assertRaisesRegex(ValueError, "unsafe output"):
                q.main(arguments)
            directory = self.root / "artifacts/verification"
            directory.mkdir(parents=True)
            (directory / "link").symlink_to(self.root)
            arguments[-1] = str(directory / "link/new")
            with self.assertRaisesRegex(ValueError, "unsafe output"):
                q.main(arguments)


if __name__ == "__main__":
    unittest.main()
