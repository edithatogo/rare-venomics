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
from email.message import Message
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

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
                response.url = (
                    "https://raw.githubusercontent.com/bioc/sesame/" + "a" * 40 + "/R/sesame.R"
                )
                response.status = 200
                response.read.return_value = body
                if scenario == "size":
                    response.read.return_value = body[:-1]
                if scenario == "hash":
                    current["r_files"]["sesame.R"]["sha256"] = "0" * 64
                if scenario == "redirect":
                    response.url = "https://example.invalid/"
                if scenario == "status":
                    response.status = 302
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

    def test_r_download_retries_open_only_and_keeps_one_family_deadline(self):
        def unavailable():
            headers = Message()
            headers["Retry-After"] = "4"
            error = HTTPError("https://example.invalid", 503, "busy", headers, io.BytesIO())
            self.addCleanup(error.close)
            return error

        body = b"fixed"
        pin = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        contract = {"r_source_revision": "a" * 40, "r_files": {"a.R": pin, "b.R": pin}}
        url = "https://raw.githubusercontent.com/bioc/sesame/" + "a" * 40 + "/R/"

        def ok(name):
            response = MagicMock()
            response.__enter__.return_value = response
            response.url = url + name
            response.status = 200
            response.read.return_value = body
            return response

        with (
            patch.object(q.urllib.request, "build_opener") as build,
            patch("time.sleep") as sleep,
            patch("time.monotonic", side_effect=[0, 0, 0, 4, 5, 6, 6, 6, 36, 36, 41]),
        ):
            # Both files share 60 seconds. The last open has only 24 seconds left.
            busy = unavailable()
            second = unavailable()
            second.headers.replace_header("Retry-After", "30")
            a = ok("a.R")
            b = ok("b.R")
            build.return_value.open.side_effect = [busy, a, second, b]
            dest = self.root / "retry"
            self.assertEqual(
                q.download_r(contract, dest), {"a.R": pin["sha256"], "b.R": pin["sha256"]}
            )
            self.assertTrue(busy.fp.closed and second.fp.closed)
            self.assertEqual([c.args[0] for c in sleep.call_args_list], [4, 30])
            self.assertEqual(
                [c.args[0] for c in build.return_value.open.call_args_list],
                [url + n for n in ("a.R", "a.R", "b.R", "b.R")],
            )
            self.assertEqual(build.return_value.open.call_args.kwargs["timeout"], 24)
            for response in (a, b):
                response.read.assert_called_once_with(len(body) + 1)

        for cause in (
            "read_error",
            "incomplete",
            "wrong_bytes",
            "short_read",
            "overrun",
            "late_open",
            "late_read",
        ):
            with (
                self.subTest(cause=cause),
                patch.object(q.urllib.request, "build_opener") as build,
                patch("time.sleep") as sleep,
                patch(
                    "time.monotonic",
                    side_effect=[
                        0,
                        0,
                        0,
                        4,
                        60 if cause == "late_open" else 5,
                        60 if cause == "late_read" else 6,
                    ],
                ),
            ):
                response = ok("a.R")
                if cause == "read_error":
                    response.read.side_effect = unavailable()
                elif cause == "incomplete":
                    response.read.side_effect = IncompleteRead(body[:-1], 1)
                elif cause == "wrong_bytes":
                    response.read.return_value = b"other"
                elif cause == "short_read":
                    response.read.return_value = body[:-1]
                elif cause == "overrun":
                    response.read.return_value = body + b"!"
                build.return_value.open.side_effect = [unavailable(), response]
                dest = self.root / cause
                exception = {"read_error": HTTPError, "incomplete": IncompleteRead}
                with self.assertRaises(exception.get(cause, ValueError)):
                    q.download_r(contract, dest)
                self.assertEqual(build.return_value.open.call_count, 2)
                sleep.assert_called_once_with(4)
                self.assertEqual(list(dest.iterdir()), [])
                if cause == "late_open":
                    response.read.assert_not_called()
                response.__exit__.assert_called_once()

    def test_view_stages_preserve_boundaries_and_reject_incomplete_clocks(self):
        path = self.root / "view-stages.tsv"
        names = [
            "source.axes",
            "source.view",
            "source.audit",
            "mapping.plan",
            "output.header",
            "first_finite.apply",
            "first_finite.view",
            "first_finite.rows",
            "first_source_row.apply",
            "first_source_row.view",
            "first_source_row.rows",
            "mean_observed.apply",
            "mean_observed.view",
            "mean_observed.rows",
            "output.flush",
        ]
        # Equal adjacent clock readings are allowed for this small fixture.
        ticks = [0, 1, 1, *range(3, 15)]
        body = "stage\telapsed_ns\n" + "".join(
            f"{name}\t{tick}\n" for name, tick in zip(names, ticks, strict=True)
        )
        path.write_bytes(body.encode())
        intervals = q.view_intervals(path, 14)
        self.assertEqual(list(intervals), names)
        self.assertEqual(list(intervals.values()), [0, 1, 0, 2] + [1] * 11)
        for bound in (13, -1, True, 14.0, float("inf")):
            with self.subTest(bound=bound), self.assertRaises(ValueError):
                q.view_intervals(path, bound)
        for change in (
            body.replace("elapsed_ns", "elapsed_ms"),
            body.replace("source.axes", "source.audit"),
            body.replace("source.view", "source.axes"),
            body.replace("mapping.plan", "mapping.plan\textra"),
            body.replace("source.audit\t1", "source.audit\t0"),
            body.replace("source.axes\t0", "source.axes\t-1"),
            body.replace("source.axes\t0", "source.axes\t00"),
            body.replace("source.axes\t0", "source.axes\t+0"),
            body.replace("source.axes\t0", "source.axes\t1.0"),
            body.replace("source.axes\t0", "source.axes\t" + str(10**30)),
            body.replace("source.axes\t0", "source.axes"),
            body.replace("source.axes\t0\n", ""),
            body.replace("\n", "\r\n"),
            body.rstrip(),
            body + "\n",
            "x" * 2049,
        ):
            with self.subTest(change=change[:64]), self.assertRaises(ValueError):
                path.write_bytes(change.encode())
                q.view_intervals(path, 14)
        path.unlink()
        with self.assertRaises(ValueError):
            q.view_intervals(path, 14)

    def test_empty_clock_observations_do_not_qualify(self):
        path = self.root / "stalled.tsv"
        path.write_text("stage\telapsed_ns\n" + "".join(f"{s}\t0\n" for s in q.VIEW_STAGES))
        for bound in (0, 1):
            with self.subTest(bound=bound), self.assertRaises(ValueError):
                q.view_intervals(path, bound)
        with (
            patch.object(q.time, "monotonic_ns", side_effect=[1, 1]),
            self.assertRaises(ValueError),
        ):
            q.run([sys.executable, "-c", "pass"], self.root / "stalled.log")

    def test_process_failures_are_not_success_receipts(self):
        elapsed = q.run(
            [sys.executable, "-c", "print('adapter-output')"], self.root / "success.log"
        )
        self.assertGreater(elapsed, 0)
        with (
            patch.object(q.time, "monotonic_ns", side_effect=[2, 1]),
            self.assertRaises(ValueError),
        ):
            q.run([sys.executable, "-c", "pass"], self.root / "backward.log")
        self.assertEqual((self.root / "success.log").read_text(), "adapter-output\n")
        with self.assertRaises(subprocess.CalledProcessError):
            q.run([sys.executable, "-c", "raise SystemExit(7)"], self.root / "failed.log")
        for index, error in enumerate(
            (
                None,
                ValueError("comparison failed"),
                OSError("missing"),
                IncompleteRead(b"interrupted response", 23),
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
                if isinstance(error, IncompleteRead):
                    self.assertEqual(result["error_type"], "IncompleteRead")
                    self.assertNotIn("interrupted response", result["error"])
                    self.assertNotIn("observations", result)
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
                    self.assertEqual(
                        command[-2:], ["--stage-times", str(output / "view-stages.tsv")]
                    )
                    Path(command[-1]).write_bytes(
                        (
                            "stage\telapsed_ns\n"
                            + "".join(f"{label}\t3\n" for label in q.VIEW_STAGES)
                        ).encode()
                    )
                return 7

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
            self.assertEqual(
                result["command_elapsed_ns"], {"c_compile": 7, "c": 7, "r": 7, "cargo_run": 7}
            )
            self.assertEqual(sum(result["rust_intervals_ns"].values()), 3)
            self.assertEqual(
                result["artifacts"]["view-stages.tsv"], q.digest(output / "view-stages.tsv")
            )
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
