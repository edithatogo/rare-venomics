#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic transport tests; no network or native reference execution."""

from __future__ import annotations

import errno
import hashlib
import io
import json
import os
import socket
import sys
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay_technical_array_repair as replay

PAYLOAD = b"abc"
PIN: replay.Record = {"bytes": 3, "sha256": hashlib.sha256(PAYLOAD).hexdigest()}


class RustStageTests(unittest.TestCase):
    names = (
        "read_ordering",
        "parse_manifest",
        "read_quality_mask",
        "read_background",
        "read_channels",
        "decode_channels",
        "parse_idats",
        "validate_pair",
        "extract_signals",
        "prepare_assay",
        "metadata",
        "export_raw",
        "quality_mask",
        "export_Q",
        "infer_channel",
        "export_QC",
        "dye_bias",
        "export_QCD",
        "detection",
        "export_QCDP",
        "background",
        "export_QCDPB",
    )

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name) / "rust.stdout"
        self.header = b"platform\trows\tstage\telapsed_ns\n"
        self.lines = [
            f"EPIC\t866553\t{key}\t{i * 10000}\n".encode() for i, key in enumerate(self.names)
        ]
        self.raw = self.header + b"".join(self.lines)

    def command(self, raw):
        self.path.write_bytes(raw)
        return {
            "role": "Rust repaired full stages",
            "status": "passed",
            "returncode": 0,
            "resource_observation": {"instrumented": True},
            "stdout": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
            "elapsed_seconds": 0.001,
        }

    def receive(self, command, platform="EPIC", rows=866553):
        return replay.receive_rust_profile(self.path, command, platform, rows)

    def test_cumulative_clock_and_resolution(self):
        for platform, count in (("EPIC", 866553), ("EPICv2", 937690)):
            with self.subTest(platform=platform):
                raw = self.raw.replace(b"EPIC\t866553", f"{platform}\t{count}".encode())
                raw = raw.replace(b"parse_idats\t60000", b"parse_idats\t50000")
                result = self.receive(self.command(raw), platform, count)
                spans = result["stages"]
                self.assertEqual([v["stage"] for v in spans], list(self.names))
                self.assertEqual([v["duration_ns"] for v in spans][5:8], [10000, 0, 20000])
                self.assertEqual(spans[0]["duration_ns"], 0)
                self.assertEqual(sum(item["duration_ns"] for item in spans), 210000)
                self.assertEqual(result["elapsed_ns"], 210000)
                self.assertEqual(result["stdout_sha256"], hashlib.sha256(raw).hexdigest())
                self.assertFalse(result["performance_acceptance"])

    def test_refuse_invalid_complete_and_partial_profiles(self):
        first, second, *rest = self.lines
        for raw in (
            b"",
            self.raw[:-1],
            self.raw + b"\n",
            self.raw.replace(b"\n", b"\r\n"),
            self.raw.replace(b"elapsed_ns", b"elapsed_ms"),
            self.raw.replace(b"EPIC", b"EPICv2", 1),
            self.raw.replace(b"866553", b"866552", 1),
            self.raw.replace(first, second),
            self.raw.replace(second, b"10000\n"),
            self.header + second + first + b"".join(rest),
            self.header + b"".join(self.lines[:-1]),
            self.raw + first,
            self.raw.replace(b"export_Q\t", b"export_R\t"),
            self.raw.replace(b"read_background\t30000", b"read_background\t19999"),
            self.raw.replace(b"\t210000\n", b"\t2000000\n"),
            self.raw.replace(b"\t210000\n", b"\t" + b"1" * 400 + b"\n"),
            self.raw + b"1" * 2048,
            self.header + b"".join(line.rsplit(b"\t", 1)[0] + b"\t0\n" for line in self.lines),
            *(
                self.raw.replace(b"\t10000\n", b"\t" + x + b"\n")
                for x in (
                    b"-1",
                    b"NaN",
                    b"\xff",
                    b"+1",
                    b"0e0",
                    b"0001",
                    b" 1",
                    b"10000\t1",
                    b"",
                )
            ),
        ):
            with self.subTest(length=len(raw), digest=hashlib.sha256(raw).hexdigest()):
                with self.assertRaises(ValueError):
                    self.receive(self.command(raw))

    def test_refuse_mismatched_or_failed_command(self):
        expected = self.command(self.raw)
        for edit in (
            {"role": "C paired-address repair full stages"},
            {"status": "failed"},
            {"returncode": 1},
            {"returncode": False},
            {"resource_observation": {"instrumented": False}},
            {"stdout": {**expected["stdout"], "bytes": len(self.raw) + 1}},
            {"stdout": {**expected["stdout"], "sha256": "0" * 64}},
            {"elapsed_seconds": float("nan")},
            {"elapsed_seconds": float("inf")},
            {"elapsed_seconds": -1.0},
            {"elapsed_seconds": True},
        ):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.receive(expected | edit)
        self.path.write_bytes(self.raw.replace(b"\t10000\n", b"\t10001\n"))
        with self.assertRaises(ValueError):
            self.receive(expected)
        self.path.unlink()
        other = self.path.with_suffix(".old")
        other.write_bytes(self.raw)
        self.path.symlink_to(other)
        with self.assertRaises(ValueError):
            self.receive(expected)

    @unittest.skipUnless(sys.platform == "linux", "Linux resource accounting")
    def test_successful_command_binds_the_captured_bytes(self):
        # Exercise the real command runner with an invented diagnostic stream.
        events = []
        replay.run_command(
            [sys.executable, "-I", "-S", "-c", f"import sys;sys.stdout.buffer.write({self.raw!r})"],
            self.path.parent,
            self.path,
            events,
            "Rust repaired full stages",
            time.monotonic() + 15,
            instrumented=True,
        )
        self.assertEqual(len(events), 1)
        self.assertTrue(events[0]["resource_observation"]["instrumented"])
        self.assertEqual(self.receive(events[0])["elapsed_ns"], 210000)

    def test_profile_route_leaves_stage_comparisons_mandatory(self):
        for profiles, platform, count in (
            (True, "EPIC", 866553),
            (False, "EPIC", 866553),
            (False, "HM450", 486427),
            (True, "HM450", 486427),
            (True, "EPICv2", 937690),
        ):
            with self.subTest(profiles=profiles, platform=platform):
                self.check_comparisons(profiles, platform, count)

    def check_comparisons(self, profiles, platform, count):
        root = self.path.parent
        expected = profiles and platform != "HM450"
        args = SimpleNamespace(
            profiles=profiles,
            rscript="R",
            native_source=root,
            r_source=root,
            c_adapter="C",
            rust_adapter="Rust",
        )
        result = {}
        paths = dict.fromkeys(
            ("Grn", "Red", "quality", "mask", "ordering", "all_tracks"), self.path
        )
        self.path.write_bytes(b"fixture")
        stages = []

        def producer(argv, work, stdout, records, role, deadline, *args, **kwargs):
            if argv[0] != "Rust":
                return
            self.assertEqual(len(argv), 9 + int(expected))
            self.assertEqual(argv[-1] == "--stage-times", expected)
            self.assertIs(kwargs["instrumented"], expected)
            if expected:
                data = self.raw.replace(b"EPIC\t866553", f"{platform}\t{count}".encode())
                records.append(self.command(data))
            for engine in replay.receiver.ENGINES:
                directory = root / engine
                directory.mkdir(exist_ok=True)
                for stage in replay.STAGES:
                    (directory / f"{stage}.tsv").write_bytes(b"test")

        def comparison(inputs, *args):
            self.assertEqual(set(inputs), set(replay.receiver.ENGINES))
            stages.append(next(iter(inputs.values())).stem)
            if len(stages) == len(replay.STAGES):
                raise ValueError("injected final-stage failure")
            return {}

        with (
            patch.object(replay, "download_inputs", return_value=(paths, {})),
            patch.object(replay.receiver, "ordered_ids", return_value=[]),
            patch.object(replay, "decode_masks", return_value={}),
            patch.object(replay, "background_input", return_value={}),
            patch.object(replay, "run_command", side_effect=producer),
            patch.object(replay.profiling, "receive_r_profile", return_value={}),
            patch.object(replay.receiver, "compare_stage", side_effect=comparison),
        ):
            spec = {"rows": count, "barcode": "invented"}
            contract = {
                "comparison": {"exact_stages": ["raw"]},
                "limits": {"max_stage_output_total_bytes": 1024},
            }
            with self.assertRaisesRegex(ValueError, "injected final-stage failure"):
                replay.replay_platform(
                    platform, spec, args, contract, {}, {}, root, result, time.monotonic() + 20
                )
            self.assertEqual(stages, list(replay.STAGES))
            self.assertEqual("rust_profile" in result, expected)
            self.assertNotEqual(result["status"], "passed")


class HM450ContractTests(unittest.TestCase):
    def test_separate_family_preserves_both_epic_contracts(self):
        contract = replay.receiver.load_contract()
        original = json.dumps(contract, sort_keys=True)
        specs, annotation, audit = replay.technical_family(contract, hm450=True)
        self.assertEqual(list(specs), ["HM450"])
        self.assertEqual(list(annotation), ["HM450"])
        self.assertEqual(json.dumps(contract, sort_keys=True), original)
        self.assertEqual(list(contract["platforms"]), ["EPIC", "EPICv2"])
        source = replay.read_object(replay.HM450_RAW)
        self.assertEqual(specs["HM450"]["rows"], 486427)
        self.assertEqual(specs["HM450"]["barcode"], "3999492009")
        self.assertEqual(
            set(specs["HM450"]["raw_objects"]), {item["name"] for item in audit["selection"]}
        )
        self.assertEqual({item["channel"] for item in audit["selection"]}, {"Grn", "Red"})
        for item in audit["selection"]:
            pin = source["inputs"]["idats/HM450/" + item["name"]]
            self.assertEqual(item["url"], pin["url"])
            self.assertEqual(item["source_listed_bytes"], pin["bytes"])
            self.assertEqual(specs["HM450"]["raw_objects"][item["name"]], pin)
        self.assertEqual(set(annotation["HM450"]), set(replay.epic.ASSETS))
        for pin in annotation["HM450"].values():
            public = source["inputs"]["assets/" + pin["path"]]
            self.assertEqual(replay.epic.BASE_URL + pin["path"], public["url"])
            self.assertEqual((pin["bytes"], pin["sha256"]), (public["bytes"], public["sha256"]))
            self.assertRegex(pin["git_blob"], "^[a-f0-9]{40}$")
        (mask,) = audit["stage_mask_track_inputs"]
        self.assertEqual(mask["native_Q_union_set_rows"], 29504)
        self.assertEqual(mask["ordered_full_ids_sha256"], source["ordered_probe_ids_sha256"])
        self.assertEqual(len(mask["header"]), 25)
        self.assertEqual(len(set(mask["header"])), 25)
        self.assertEqual(
            mask["decoded_sha256"],
            "b03a73625997b1469075143afa7a3630a4822b4763073db42049a28dabe50b7e",
        )
        self.assertEqual(
            specs["HM450"]["assets"]["quality"]["sha256"],
            "f5da9a3d5bdcffa10f71402664659bec96174c4e04cd9622cc8dc9f89479e02e",
        )
        self.assertIs(audit["raw_rehosting_authorised"], False)
        old, pins, prior = replay.technical_family(contract, hm450=False)
        self.assertEqual(old, contract["platforms"])
        self.assertEqual(pins, replay.epic.load_contract(replay.epic.CONTRACT)["platforms"])
        self.assertEqual(
            prior,
            replay.read_object(replay.receiver.EVIDENCE / "platform-fixture-source-audit.json"),
        )

    def test_source_or_reference_drift_rejected_before_acquisition(self):
        contract = replay.receiver.load_contract()
        for key in ("source_revision", "r_source_revision", "yame_revision"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                replay.technical_family(dict(contract, **{key: "0" * 40}), hm450=True)
        for attr in ("HM450_RAW", "HM450_STAGES", "HM450_REFERENCE"):
            with self.subTest(attr=attr), tempfile.TemporaryDirectory() as directory:
                changed = Path(directory) / "drift.json"
                changed.write_bytes(getattr(replay, attr).read_bytes() + b" ")
                with patch.object(replay, attr, changed), self.assertRaises(ValueError):
                    replay.technical_family(contract, hm450=True)

    def test_supplement_has_its_own_pair_and_acquisition_record(self):
        contract = replay.receiver.load_contract()
        for hm450 in (True, False):
            specs, annotation, audit = replay.technical_family(contract, hm450=hm450)
            name = next(iter(specs))
            rows = []

            def receive(source, target, batch, pin, evidence, deadline, rows=rows):
                rows.append((source.name, batch))
                target.touch()

            def fetch(pin, target):
                target.touch()

            with (
                tempfile.TemporaryDirectory() as directory,
                patch.object(replay, "download_with_receipt", receive),
                patch.object(replay.epic, "fetch_asset", fetch),
                patch.object(replay, "record_downloaded_identity"),
            ):
                paths, pins = replay.download_inputs(
                    name,
                    specs[name],
                    audit,
                    annotation[name],
                    Path(directory),
                    [],
                    time.monotonic() + 10,
                )
            self.assertEqual(set(paths), {"Grn", "Red", *replay.epic.ASSETS})
            self.assertEqual(set(paths), set(pins))
            self.assertEqual(len(rows), 2)
            self.assertEqual({n for n, _ in rows}, set(specs[name]["raw_objects"]))
            for _, batch in rows:
                self.assertEqual(
                    batch.batch_id,
                    "frozen-hm450-technical-replay" if hm450 else "frozen-gm12878-technical-replay",
                )
                self.assertEqual(
                    batch.ledger_sha256,
                    replay.digest(replay.HM450_RAW) if hm450 else contract["source_audit_sha256"],
                )
                self.assertEqual(
                    batch.batch_sha256,
                    replay.digest(replay.HM450_STAGES)
                    if hm450
                    else replay.receiver.CONTRACT_SHA256,
                )

    @unittest.skipUnless(sys.platform == "linux", "Linux technical qualification")
    def test_whole_family_recheck_and_isolated_held_receipt(self):
        for hm450, stage, drift in [
            (False, "passed", False),
            (True, "passed", False),
            (True, "held", False),
            (True, "passed", True),
            (True, "mismatch", False),
            (True, "failed", False),
        ]:
            with (
                self.subTest(hm450=hm450, stage=stage, drift=drift),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = Path(directory).resolve()
                output = root / "artifacts" / "run"
                scratch = root / "temporary"
                scratch.mkdir()
                argv = ["--output", str(output)]
                for key in ("rscript", "r-source", "native-source", "c-adapter", "rust-adapter"):
                    argv.extend(["--" + key, sys.executable])
                if hm450:
                    argv.append("--hm450")
                supplement = root / "supplement.json"
                supplement.write_bytes(replay.HM450_STAGES.read_bytes())
                seen = []

                def produce(
                    name,
                    spec,
                    args,
                    contract,
                    annotation,
                    audit,
                    work,
                    result,
                    deadline,
                    seen=seen,
                    stage=stage,
                    drift=drift,
                    supplement=supplement,
                ):
                    self.assertTrue(work.is_dir())
                    self.assertEqual(len(spec["raw_objects"]), 2)
                    self.assertTrue(all(spec["barcode"] in n for n in spec["raw_objects"]))
                    self.assertEqual(
                        set(annotation),
                        set(replay.epic.ASSETS)
                        | (set() if name == "HM450" else {"rows", "manifest"}),
                    )
                    seen.append(name)
                    (work / "only-in-temporary").touch()
                    if stage == "failed":
                        raise OSError("native reader stopped")
                    if drift:
                        supplement.write_bytes(b"changed")
                    summary = [{"stage": v, "probes": "486427"} for v in replay.STAGES]
                    summary[0].update(methylated_na="2", unmethylated_na="2", beta_na="2")
                    summary[1].update(masked="29504", beta_na="29506")
                    summary[-1].update(beta_na="79946" if stage == "mismatch" else "79947")
                    result.update(
                        status="passed" if stage == "mismatch" else stage,
                        full_families_validated=True,
                        r_stage_summary=summary,
                    )

                with (
                    patch.dict(
                        os.environ,
                        {
                            "GITHUB_ACTIONS": "true",
                            "R_LIBS_USER": "fixture",
                            "RUNNER_TEMP": str(scratch),
                        },
                    ),
                    patch.object(replay, "ROOT", root),
                    patch.object(replay, "HM450_STAGES", supplement),
                    patch.object(replay.signal, "signal"),
                    patch.object(replay.signal, "setitimer"),
                    patch.object(replay.os, "sched_setaffinity"),
                    patch.object(replay.resource, "setrlimit"),
                    patch.object(
                        replay, "source_bindings", return_value={"implementation": "test"}
                    ),
                    patch.object(replay, "replay_platform", produce),
                    patch("sys.stdout", io.StringIO()),
                ):
                    self.assertEqual(replay.main(argv), int(drift or stage != "passed"))
                record = json.loads((output / "receipt.json").read_bytes())
                self.assertEqual(seen, ["HM450"] if hm450 else ["EPIC", "EPICv2"])
                self.assertEqual(list(record["platforms"]), seen)
                self.assertEqual(list(scratch.iterdir()), [])
                self.assertEqual([p.name for p in output.iterdir()], ["receipt.json"])
                expected = "held" if stage == "mismatch" else stage
                self.assertEqual(record["status"], "failed" if drift else expected)
                if drift:
                    self.assertIn("stage contract drift", record["error"])
                else:
                    self.assertIs(record["numerical_comparison_passed"], stage == "passed")
                self.assertEqual("hm450_stage_contract_sha256" in record, hm450)
                if hm450:
                    self.assertEqual(record["hm450_stage_contract_sha256"], replay.HM450_SHA256)
                    self.assertEqual(record["hm450_raw_q_sha256"], replay.digest(replay.HM450_RAW))
                    self.assertNotIn("GM12878", record["scope"])
                    hm = record["platforms"]["HM450"]
                    if stage == "failed":
                        self.assertNotIn("historical_counts_matched", hm)
                        self.assertEqual(hm["error_type"], "OSError")
                    else:
                        self.assertIs(hm["historical_counts_matched"], stage != "mismatch")
                for k in (
                    "scientific_admission",
                    "production_admission",
                    "raw_rehosting",
                    "per_probe_values_retained",
                    "parity_accepted",
                ):
                    self.assertIs(record[k], False)


@unittest.skipUnless(sys.platform == "linux", "Linux resource accounting")
class TechnicalCommandAccountingTests(unittest.TestCase):
    def test_direct_child_and_serial_wait_counters_remain_separate(self):
        rows: list[replay.Record] = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "out"
            replay.run_command(
                [sys.executable, "-I", "-S", "-c", "import os; print(os.getpid())"],
                root,
                output,
                rows,
                "invented",
                time.monotonic() + 30,
            )
            self.assertEqual(rows[0]["child_pid"], int(output.read_text()))
            self.assertEqual(rows[0]["stdout"]["sha256"], replay.digest(output))
            self.assertEqual(rows[0]["stderr"]["sha256"], hashlib.sha256(b"").hexdigest())
            self.assertNotEqual(rows[0]["child_pid"], os.getpid())
            self.assertEqual(rows[0]["parent_pid"], os.getpid())
            self.assertEqual(rows[0]["command_index"], 0)
            self.assertEqual(rows[0]["status"], "passed")
            counters = rows[0]["resource_observation"]
            self.assertIn("waited", counters["scope"])
            self.assertFalse(counters["performance_acceptance"])
            self.assertNotIn(directory, json.dumps(rows))
            with self.assertRaisesRegex(ValueError, "producer failed"):
                replay.run_command(
                    [sys.executable, "-I", "-S", "-c", "raise SystemExit(5)"],
                    root,
                    root / "failure",
                    rows,
                    "invented",
                    time.monotonic() + 30,
                )
            self.assertEqual(rows[1]["command_index"], 1)
            self.assertEqual(rows[1]["returncode"], 5)
            self.assertIsInstance(rows[1]["child_pid"], int)
            self.assertEqual(rows[1]["status"], "failed")
            self.assertFalse(rows[1]["resource_observation"]["performance_acceptance"])

    def test_timeout_records_the_reaped_exit_and_preserves_failure(self):
        rows: list[replay.Record] = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(replay.subprocess.TimeoutExpired):
                replay.run_command(
                    [sys.executable, "-I", "-S", "-c", "import time; time.sleep(30)"],
                    root,
                    root / "timeout",
                    rows,
                    "invented",
                    time.monotonic() + 0.35,
                )
            (row,) = rows
            self.assertEqual(row["status"], "timeout")
            self.assertEqual(row["returncode"], -replay.signal.SIGKILL)
            self.assertIsInstance(row["child_pid"], int)
            self.assertFalse(row["resource_observation"]["performance_acceptance"])
            with self.assertRaises(ChildProcessError):
                os.waitpid(row["child_pid"], os.WNOHANG)

    def test_unconfirmed_wait_cannot_supply_child_counters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows: list[replay.Record] = []
            with (
                patch.object(replay.subprocess, "Popen") as spawn,
                patch.object(replay.os, "killpg") as stop,
                self.assertRaises(TimeoutError),
            ):
                child = spawn.return_value
                child.pid = 1234
                child.returncode = None
                child.wait.side_effect = [TimeoutError(), TimeoutError()]
                replay.run_command(
                    [sys.executable], root, root / "out", rows, "invented", time.monotonic() + 30
                )
            stop.assert_called_once_with(1234, replay.signal.SIGKILL)
            (row,) = rows
            self.assertEqual(row["status"], "timeout")
            self.assertIsNone(row["resource_observation"])
            self.assertIsNone(row["returncode"])

    def test_inconsistent_wait_result_cannot_establish_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows: list[replay.Record] = []
            with (
                patch.object(replay.subprocess, "Popen") as spawn,
                self.assertRaisesRegex(ValueError, "child accounting failed"),
            ):
                child = spawn.return_value
                child.pid = 1234
                child.returncode = None
                child.wait.return_value = 0
                replay.run_command(
                    [sys.executable], root, root / "out", rows, "invented", time.monotonic() + 30
                )
            self.assertEqual(rows[0]["status"], "failed")
            self.assertIsNone(rows[0]["resource_observation"])

    def test_output_hashing_does_not_extend_the_command_timer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows: list[replay.Record] = []
            clock = {"now": 5.0}
            original = hashlib.file_digest

            def read_log(*args):
                clock["now"] = 20.0
                return original(*args)

            def finish(**_kwargs):
                clock["now"] = 9.0
                return 0

            with (
                patch.object(replay.subprocess, "Popen") as spawn,
                patch.object(replay.time, "monotonic", side_effect=lambda: clock["now"]),
                patch.object(replay.hashlib, "file_digest", side_effect=read_log),
            ):
                child = spawn.return_value
                child.pid = 1234
                child.returncode = 0
                child.wait.side_effect = finish
                replay.run_command([sys.executable], root, root / "out", rows, "invented", 50)
            self.assertEqual(rows[0]["elapsed_seconds"], 4.0)

    def test_stale_output_cannot_be_claimed_on_exclusive_open_failure(self):
        for key, name in (("stdout", "out"), ("stderr", "out.stderr")):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                rows: list[replay.Record] = []
                root = Path(directory)
                stale = root / name
                stale.write_bytes(b"previous run")
                with self.assertRaises(FileExistsError):
                    replay.run_command(
                        [sys.executable],
                        root,
                        root / "out",
                        rows,
                        "invented",
                        time.monotonic() + 30,
                    )
                self.assertEqual(stale.read_bytes(), b"previous run")
                self.assertNotIn(key, rows[0])
                self.assertIsNone(rows[0]["child_pid"])
                self.assertIsNone(rows[0]["resource_observation"])

    def test_invalid_child_counters_preserve_exit_and_original_failure(self):
        sample = dict(ru_utime=1.0, ru_stime=0.5, ru_inblock=1, ru_oublock=3, ru_maxrss=2)
        for code, delta in (
            (0, {"ru_stime": 0.0}),
            (0, {"ru_utime": float("nan")}),
            (0, {"ru_oublock": 4.5}),
            (0, {"ru_maxrss": 1}),
            (4, {"ru_inblock": False}),
        ):
            with self.subTest(code=code, delta=delta), tempfile.TemporaryDirectory() as directory:
                rows: list[replay.Record] = []
                root = Path(directory)
                with (
                    patch.object(
                        replay.resource,
                        "getrusage",
                        side_effect=[
                            SimpleNamespace(**sample),
                            SimpleNamespace(**(sample | delta)),
                        ],
                    ),
                    self.assertRaisesRegex(ValueError, "producer failed" if code else "accounting"),
                ):
                    replay.run_command(
                        [sys.executable, "-I", "-S", "-c", f"raise SystemExit({code})"],
                        root,
                        root / "out",
                        rows,
                        "invented",
                        time.monotonic() + 30,
                    )
                (row,) = rows
                self.assertEqual(row["returncode"], code)
                self.assertEqual(row["status"], "failed")
                self.assertIsNone(row["resource_observation"])
                self.assertEqual(row["accounting_error_type"], "ValueError")
                json.dumps(row, allow_nan=False)

    def test_profile_failure_keeps_primary_evidence_for_all_outcomes(self):
        for status in ("failed", "held", "passed"):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                receipt = {"status": status, "platforms": {"case": {"status": status}}}
                exception = OSError if status == "failed" else None
                if exception:
                    receipt["error_type"] = exception.__name__
                with patch.object(replay.profiling, "PythonProfile") as fake:
                    fake.return_value.__exit__.side_effect = ValueError("invalid counter")
                    replay.finish_receipt(
                        root, receipt, time.monotonic(), fake.return_value, exception
                    )
                    fake.return_value.__exit__.assert_called_once_with(exception, None, None)
                recorded = json.loads((root / "receipt.json").read_text())
                self.assertEqual(recorded["platforms"], receipt["platforms"])
                self.assertEqual(recorded["status"], "held" if status == "held" else "failed")
                self.assertEqual(recorded["profile_error_type"], "ValueError")
                self.assertEqual(recorded["replay_status"], status)
                self.assertNotIn("python_profile_sha256", recorded)
                self.assertEqual(recorded.get("error_type"), "OSError" if exception else None)

    def test_main_keeps_failure_receipt_with_and_without_profiling(self):
        for profiles in (False, True):
            with self.subTest(profiles=profiles), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                for filename in (
                    "scripts/performance_profile.py",
                    "scripts/tests/performance_reference_profile.R",
                    "research/contracts/performance-workloads-v1.json",
                ):
                    path = root / filename
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("fixture")
                output = root / "artifacts" / "run"
                argv = ["--output", str(output)]
                for name in ("rscript", "r-source", "native-source", "c-adapter", "rust-adapter"):
                    argv.extend(["--" + name, "missing"])
                if profiles:
                    argv.append("--profiles")
                with (
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "R_LIBS_USER": ""}),
                    patch.object(replay, "ROOT", root),
                    patch.object(replay.signal, "signal"),
                    patch.object(replay.signal, "setitimer"),
                    patch.object(replay, "replay_platform") as run,
                    patch("sys.stdout", io.StringIO()),
                ):
                    self.assertEqual(replay.main(argv), 1)
                    run.assert_not_called()
                doc = json.loads((output / "receipt.json").read_text())
                self.assertEqual(doc["status"], "failed")
                self.assertEqual(doc["error_type"], "ValueError")
                self.assertIn("R_LIBS_USER", doc["error"])
                self.assertEqual(doc["resource_schema_version"], 2)
                self.assertIn("reap the direct child", doc["limits"]["subprocess_cleanup"])
                self.assertFalse(doc["scientific_admission"])
                self.assertFalse(doc["parity_accepted"])
                self.assertEqual("python_profile_sha256" in doc, profiles)
                if profiles:
                    report = json.loads((output / "python-profile.json").read_text())
                    self.assertEqual(report["exception_type"], doc["error_type"])
                    self.assertEqual(report["process_id"], doc["process_id"])

    def test_held_replay_is_not_a_python_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "python-profile.json"
            profile = replay.profiling.PythonProfile(path)
            finish = replay.finish_receipt
            profile.__enter__()
            finish(root, {"status": "held"}, time.monotonic(), profile, None)
            doc = json.loads((root / "receipt.json").read_text())
            self.assertEqual(doc["status"], "held")
            self.assertEqual(doc["python_profile_sha256"], replay.digest(path))
            self.assertIsNone(json.loads(path.read_text())["exception_type"])

    def test_output_read_errors_do_not_mask_the_original_exit(self):
        for code in (0, 7):
            with self.subTest(code=code), tempfile.TemporaryDirectory() as directory:
                rows: list[replay.Record] = []
                root = Path(directory)
                with (
                    patch.object(replay.hashlib, "file_digest", side_effect=[OSError, MemoryError]),
                    self.assertRaisesRegex(
                        ValueError, "producer failed" if code else "output accounting"
                    ),
                ):
                    replay.run_command(
                        [sys.executable, "-I", "-S", "-c", f"raise SystemExit({code})"],
                        root,
                        root / "out",
                        rows,
                        "invented",
                        time.monotonic() + 30,
                    )
                (row,) = rows
                self.assertEqual(row["status"], "failed")
                self.assertEqual(row["returncode"], code)
                self.assertNotIn("stdout", row)
                self.assertNotIn("stderr", row)
                self.assertCountEqual(row["output_accounting_errors"], ("stdout", "stderr"))
                self.assertCountEqual(
                    row["output_accounting_errors"].values(), ("OSError", "MemoryError")
                )

    def test_streamed_logs_match_bytes_and_keep_their_open_file_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            row: replay.Record = {}
            target = root / "out"
            data = b"fixture" * 65536
            with replay.command_log(row, "stdout", target) as stream:
                stream.write(data)
                target.rename(root / "original")
                target.write_bytes(b"replacement")
            self.assertEqual(
                row["stdout"], {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            )

    def test_failed_spawn_cannot_claim_child_counters(self):
        rows: list[replay.Record] = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(replay.subprocess, "Popen", side_effect=OSError),
                self.assertRaises(OSError),
            ):
                replay.run_command(
                    [sys.executable], root, root / "out", rows, "invented", time.monotonic() + 30
                )
            self.assertEqual(rows[0]["status"], "failed")
            self.assertIsNone(rows[0]["child_pid"])
            self.assertIsNone(rows[0]["resource_observation"])


class TechnicalReplayTransportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.target = Path(self.temporary.name) / "invented.idat"
        self.source = replay.acquisition.Source(
            "invented",
            "invented.idat",
            "https://example.invalid/invented.idat",
            PIN["bytes"],
            PIN["sha256"],
        )
        self.batch = replay.acquisition.Batch(
            "invented",
            "test-only",
            "invented-ledger",
            "0" * 64,
            "1" * 64,
            (self.source,),
            {"max_object_bytes": 100, "timeout_seconds": 120, "retries": 0},
        )
        self.evidence: list[replay.Record] = []
        self.clock = 0.0
        timer = patch.object(replay.time, "monotonic", side_effect=lambda: self.clock)
        sleeper = patch.object(replay.time, "sleep", side_effect=self.advance)
        timer.start()
        self.sleep = sleeper.start()
        self.addCleanup(timer.stop)
        self.addCleanup(sleeper.stop)

    def advance(self, seconds: float) -> None:
        self.clock += seconds

    def receive(self, deadline: float = 30.0) -> None:
        replay.download_with_receipt(
            self.source,
            self.target,
            self.batch,
            PIN,
            self.evidence,
            deadline,
        )

    def succeed(self, source, target, batch) -> None:
        self.assertEqual(source, self.source)
        self.assertFalse(target.exists())
        self.assertEqual(batch.sources, (self.source,))
        self.assertEqual(batch.limits["retries"], 0)
        self.assertGreaterEqual(batch.limits["timeout_seconds"], 1)
        self.assertLessEqual(batch.limits["timeout_seconds"], 120)
        target.write_bytes(PAYLOAD)

    def test_reference_retry_keeps_every_failed_attempt_and_original_deadline(self):
        batch = replay.replace(self.batch, adapter="pinned-original-source")
        bodies = [io.BytesIO(b"private server response") for _ in range(2)]
        denied = [urllib.error.HTTPError(self.source.url, 503, "busy", {}, body) for body in bodies]
        good = io.BytesIO(PAYLOAD)
        good.geturl = lambda: self.source.url
        good.getcode = lambda: 200
        with patch.object(replay.acquisition.urllib.request, "build_opener") as opener:
            requests = opener.return_value.open
            requests.side_effect = [*denied, good]
            replay.download_with_receipt(
                self.source,
                self.target,
                batch,
                PIN | {"url": self.source.url},
                self.evidence,
                120.0,
            )
        self.assertEqual(self.target.read_bytes(), PAYLOAD)
        self.assertEqual(
            requests.call_args_list, [call(self.source.url, timeout=n) for n in (120, 119, 117)]
        )
        self.assertEqual(self.sleep.call_args_list, [call(1), call(2)])
        self.assertTrue(good.closed and all(body.closed for body in bodies))
        (row,) = self.evidence
        self.assertEqual(row["kind"], "reference")
        self.assertIs(row["mirror_used"], False)
        self.assertEqual([a["status"] for a in row["attempts"]], ["failed", "failed", "passed"])
        self.assertEqual([a.get("http_status") for a in row["attempts"]], [503, 503, None])
        self.assertNotIn("private server response", json.dumps(row))
        self.assertEqual(row["attempts"][-1]["observed_sha256"], PIN["sha256"])

    def test_pinned_reference_does_not_retry_a_provider_hold_or_identity_change(self):
        batch = replay.replace(self.batch, adapter="pinned-original-source")
        pin = PIN | {"url": "https://example.invalid/original"}
        held = urllib.error.HTTPError(
            self.source.url, 503, "busy", {"Retry-After": "600"}, io.BytesIO(b"held")
        )
        wrong = io.BytesIO(b"bad")
        wrong.geturl = lambda: self.source.url
        wrong.getcode = lambda: 200
        for response, expected in [(held, urllib.error.HTTPError), (wrong, ValueError)]:
            self.evidence.clear()
            with (
                self.subTest(error=expected),
                patch.object(replay.acquisition.urllib.request, "build_opener") as opener,
            ):
                requests = opener.return_value.open
                requests.side_effect = [response]
                with self.assertRaises(expected):
                    replay.download_with_receipt(
                        self.source, self.target, batch, pin, self.evidence, 120.0
                    )
                requests.assert_called_once_with(self.source.url, timeout=120)
                self.assertTrue(response.closed)
                (row,) = self.evidence
                self.assertEqual(row["kind"], "reference")
                self.assertIs(row["mirror_used"], True)
                (attempt,) = row["attempts"]
                self.assertFalse(attempt["retryable"])
                self.assertEqual(attempt["status"], "failed")
                self.assertFalse(self.target.exists())
        self.sleep.assert_not_called()

    def test_unexpected_opener_failure_propagates_without_retry(self):
        with patch.object(replay.acquisition.urllib.request, "build_opener") as create:
            opened = create.return_value.open
            opened.side_effect = RuntimeError("unexpected failure")
            with self.assertRaisesRegex(RuntimeError, "unexpected failure"):
                self.receive()
            opened.assert_called_once()
        self.sleep.assert_not_called()
        (row,) = self.evidence
        (attempt,) = row["attempts"]
        self.assertEqual(attempt["status"], "failed")
        self.assertEqual(attempt["cleanup_status"], "absent")

    def test_reference_cleanup_failure_preserves_the_original_http_status(self):
        class BrokenClose(io.BytesIO):
            def close(self):
                if not self.closed:
                    super().close()
                    raise ConnectionResetError("interrupted close")

        batch = replay.replace(self.batch, adapter="pinned-original-source")
        pin = PIN | {"url": self.source.url}
        for code, headers in ((404, {}), (503, {"Retry-After": "120"}), (503, {})):
            self.evidence.clear()
            body = BrokenClose(b"ignored")
            failure = urllib.error.HTTPError(self.source.url, code, "busy", headers, body)
            with (
                self.subTest(code=code, headers=headers),
                patch.object(replay.acquisition.urllib.request, "build_opener") as create,
            ):
                opened = create.return_value.open
                opened.side_effect = [failure, ValueError("unexpected retry")]
                with self.assertRaises(urllib.error.HTTPError) as error:
                    replay.download_with_receipt(
                        self.source, self.target, batch, pin, self.evidence, 120.0
                    )
                self.assertIs(error.exception, failure)
                self.assertTrue(body.closed)
                body.close()
                opened.assert_called_once()
                (row,) = self.evidence
                (attempt,) = row["attempts"]
                self.assertEqual((row["status"], attempt["status"]), ("failed", "failed"))
                self.assertEqual(attempt["http_status"], code)
                self.assertIs(attempt["retryable"], code == 503 and not headers)
                self.assertEqual(attempt["response_close_error_type"], "ConnectionResetError")
                self.assertEqual(attempt["retry_stopped"], "response_close_failed")
                self.assertFalse(self.target.exists())
        self.sleep.assert_not_called()

    def test_setup_requires_the_pinned_inventory_with_every_entry(self):
        files = replay.pinned_r_sources()
        self.assertEqual((len(files), sum(v["bytes"] for v in files)), (11, 234599))
        self.assertEqual(files[-1]["name"], "preprocessCore_1.72.0.tar.gz")
        with (
            patch.object(replay, "R_INTAKE_SHA256", "0" * 64),
            self.assertRaisesRegex(ValueError, "inventory differs"),
        ):
            replay.pinned_r_sources()
        data = {x["name"]: x["sha256"] for x in files}
        for changed in (
            {},
            dict(list(data.items())[:-1]),
            data | {"extra": "0" * 64},
            data | {files[0]["name"]: "0" * 64},
        ):
            self.target.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "incomplete R source receipt"):
                replay.check_r_sources(self.target.parent, self.target)
        self.target.write_text('{"same":"0","same":"0"}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            replay.check_r_sources(self.target.parent, self.target)

    def test_source_setup_verifies_all_bytes_and_rechecks_after_use(self):
        base = self.target.parent
        root = base / "sources"
        root.mkdir()
        files = [x | PIN for x in replay.pinned_r_sources()]

        def open_source(url, timeout):
            response = io.BytesIO(PAYLOAD)
            response.getcode = lambda: 200
            response.geturl = lambda: url
            return response

        with (
            patch.object(replay.acquisition.urllib.request, "build_opener") as create,
            patch.object(replay, "pinned_r_sources", return_value=files),
            patch.object(replay.signal, "alarm") as alarm,
        ):
            create.return_value.open.side_effect = open_source
            before = replay.signal.getsignal(replay.signal.SIGALRM)
            replay.receive_r_sources(root, base)
            self.assertEqual(alarm.call_args_list, [call(120), call(0)] * 11)
            self.assertEqual(replay.signal.getsignal(replay.signal.SIGALRM), before)
            self.assertEqual(create.return_value.open.call_count, 11)
            entries = json.loads((base / "source-transfers.json").read_bytes())
            self.assertEqual([v["mirror_used"] for v in entries], [False] * 10 + [True])
            self.assertTrue(entries[-1]["source_url"].startswith("https://ftp.gwdg.de/"))
            receipt = base / "source-hashes.json"
            replay.check_r_sources(root, receipt)
            with self.assertRaisesRegex(ValueError, "occupied"):
                replay.receive_r_sources(root, base)
            (root / files[0]["name"]).write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "input hash differs"):
                replay.check_r_sources(root, receipt)

    def test_source_setup_retains_attempt_and_cancels_timer_after_failure(self):
        base = self.target.parent
        root = base / "sources"
        root.mkdir()
        with (
            patch.object(replay.acquisition.urllib.request, "build_opener") as create,
            patch.object(replay.signal, "alarm") as alarm,
        ):
            create.return_value.open.side_effect = ValueError("fixed fault")
            before = replay.signal.getsignal(replay.signal.SIGALRM)
            with self.assertRaisesRegex(ValueError, "fixed fault"):
                replay.receive_r_sources(root, base)
            self.assertEqual(replay.signal.getsignal(replay.signal.SIGALRM), before)
            self.assertEqual(alarm.call_args_list, [call(120), call(0)])
            self.assertFalse((base / "source-hashes.json").exists())
            (row,) = json.loads((base / "source-transfers.json").read_bytes())
            self.assertEqual(row["status"], "failed")
            create.return_value.open.assert_called_once()

    def test_first_attempt_keeps_exact_source_and_identity(self) -> None:
        with patch.object(replay.acquisition, "download", side_effect=self.succeed) as download:
            self.receive()
        self.assertEqual(download.call_count, 1)
        self.sleep.assert_not_called()
        row = self.evidence[0]
        self.assertEqual(row["source_url"], self.source.url)
        self.assertEqual(row["expected_sha256"], PIN["sha256"])
        self.assertFalse(row["mirror_used"])
        self.assertEqual(row["status"], "passed")
        self.assertEqual(len(row["attempts"]), 1)
        self.assertEqual(row["attempts"][0]["observed_bytes"], 3)
        self.assertEqual(row["attempts"][0]["observed_sha256"], PIN["sha256"])

    def test_transient_failure_is_retained_before_success(self) -> None:
        calls = 0

        def transport(source, target, batch) -> None:
            nonlocal calls
            calls += 1
            if calls == 1:
                target.write_bytes(b"a")
                raise urllib.error.URLError(
                    ConnectionRefusedError(errno.ECONNREFUSED, "invented refusal")
                )
            self.succeed(source, target, batch)

        with patch.object(replay.acquisition, "download", side_effect=transport):
            self.receive()
        row = self.evidence[0]
        self.assertEqual(row["status"], "passed")
        self.assertEqual(len(row["attempts"]), 2)
        failed, succeeded = row["attempts"]
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["error_type"], "URLError")
        self.assertEqual(failed["reason_type"], "ConnectionRefusedError")
        self.assertEqual(failed["errno"], errno.ECONNREFUSED)
        self.assertTrue(failed["retryable"])
        self.assertEqual(failed["observed_bytes"], 1)
        self.assertEqual(failed["observed_sha256"], hashlib.sha256(b"a").hexdigest())
        self.assertEqual(failed["retry_delay_seconds"], 1)
        self.assertEqual(succeeded["status"], "passed")
        self.assertEqual(succeeded["observed_sha256"], PIN["sha256"])
        self.sleep.assert_called_once_with(1)

    def test_repeated_refusal_has_three_attempts_and_bounded_delays(self) -> None:
        failure = urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, "refused"))
        with (
            patch.object(replay.acquisition, "download", side_effect=failure) as download,
            self.assertRaises(urllib.error.URLError),
        ):
            self.receive(deadline=10.0)
        self.assertEqual(download.call_count, 3)
        self.assertEqual(self.sleep.call_args_list, [call(1), call(2)])
        attempts = self.evidence[0]["attempts"]
        self.assertEqual([item["number"] for item in attempts], [1, 2, 3])
        self.assertEqual([item["timeout_seconds"] for item in attempts], [10, 9, 7])
        self.assertTrue(all(item["status"] == "failed" for item in attempts))
        self.assertEqual(self.evidence[0]["status"], "failed")
        self.assertFalse(self.target.exists())

    def test_changed_identity_is_permanent_and_partial_file_is_removed(self) -> None:
        for payload in (b"bad", b"ab", b"abcd"):
            with self.subTest(payload=payload):
                self.evidence.clear()

                def changed(_source, target, _batch, payload=payload) -> None:
                    target.write_bytes(payload)

                with (
                    patch.object(replay.acquisition, "download", side_effect=changed) as download,
                    self.assertRaises(ValueError),
                ):
                    self.receive()
                self.assertEqual(download.call_count, 1)
                self.assertFalse(self.target.exists())
                failed = self.evidence[0]["attempts"][0]
                self.assertFalse(failed["retryable"])
                self.assertEqual(failed["error_type"], "ValueError")
                self.assertEqual(failed["observed_bytes"], len(payload))
                if len(payload) > PIN["bytes"]:
                    self.assertEqual(failed["identity_status"], "unavailable")
                    self.assertNotIn("observed_sha256", failed)
                else:
                    self.assertEqual(failed["observed_sha256"], hashlib.sha256(payload).hexdigest())
        self.sleep.assert_not_called()

    def test_redirect_and_permanent_http_errors_are_not_retried(self) -> None:
        for status in (301, 302, 400, 401, 403, 404):
            with self.subTest(status=status):
                self.evidence.clear()
                failure = urllib.error.HTTPError(
                    self.source.url, status, "invented response", None, None
                )
                with (
                    patch.object(replay.acquisition, "download", side_effect=failure) as download,
                    self.assertRaises(urllib.error.HTTPError),
                ):
                    self.receive()
                self.assertEqual(download.call_count, 1)
                failed = self.evidence[0]["attempts"][0]
                self.assertFalse(failed["retryable"])
                self.assertEqual(failed["http_status"], status)
        self.sleep.assert_not_called()

    def test_local_permission_failure_is_not_retried(self) -> None:
        failure = PermissionError(errno.EACCES, "invented local permission failure")
        with (
            patch.object(replay.acquisition, "download", side_effect=failure) as download,
            self.assertRaises(PermissionError),
        ):
            self.receive()
        self.assertEqual(download.call_count, 1)
        self.assertFalse(self.evidence[0]["attempts"][0]["retryable"])
        self.sleep.assert_not_called()

    def test_transient_http_error_remains_visible_after_success(self) -> None:
        failure = urllib.error.HTTPError(
            self.source.url, 503, "invented temporary response", None, None
        )
        calls = 0

        def transport(source, target, batch) -> None:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise failure
            self.succeed(source, target, batch)

        with patch.object(replay.acquisition, "download", side_effect=transport):
            self.receive()
        self.assertEqual(self.evidence[0]["attempts"][0]["http_status"], 503)
        self.assertEqual(self.evidence[0]["attempts"][0]["status"], "failed")
        self.assertEqual(self.evidence[0]["attempts"][1]["status"], "passed")

    def test_outer_deadline_prevents_starting_or_waiting_for_more_attempts(self) -> None:
        with (
            patch.object(replay.acquisition, "download") as download,
            self.assertRaises(TimeoutError),
        ):
            self.receive(deadline=0.5)
        download.assert_not_called()
        self.assertEqual(self.evidence[0]["attempts"], [])
        self.assertEqual(self.evidence[0]["failure_reason"], "download_budget_exhausted")

        self.evidence.clear()
        failure = urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, "refused"))
        with (
            patch.object(replay.acquisition, "download", side_effect=failure) as download,
            self.assertRaises(urllib.error.URLError),
        ):
            self.receive(deadline=1.5)
        self.assertEqual(download.call_count, 1)
        self.assertEqual(self.evidence[0]["attempts"][0]["timeout_seconds"], 1)
        self.assertEqual(self.evidence[0]["failure_reason"], "download_budget_exhausted")
        self.sleep.assert_not_called()

    def test_time_spent_in_transfer_uses_the_same_total_budget(self) -> None:
        def exhausted(_source, _target, _batch) -> None:
            self.clock = 120.0
            raise urllib.error.URLError(TimeoutError("invented transfer timeout"))

        with (
            patch.object(replay.acquisition, "download", side_effect=exhausted) as download,
            self.assertRaises(urllib.error.URLError),
        ):
            self.receive(deadline=1000.0)
        self.assertEqual(download.call_count, 1)
        self.assertEqual(self.evidence[0]["elapsed_seconds"], 120.0)
        self.assertEqual(self.evidence[0]["failure_reason"], "download_budget_exhausted")
        self.sleep.assert_not_called()

    def test_valid_bytes_arriving_after_shared_deadline_are_not_accepted(self) -> None:
        def late(source, target, batch) -> None:
            self.succeed(source, target, batch)
            self.clock = 120.0

        with (
            patch.object(replay.acquisition, "download", side_effect=late) as download,
            self.assertRaises(ValueError),
        ):
            self.receive(deadline=1000.0)
        self.assertEqual(download.call_count, 1)
        self.assertEqual(self.evidence[0]["status"], "failed")
        self.assertEqual(self.evidence[0]["attempts"][0]["observed_sha256"], PIN["sha256"])
        self.assertFalse(self.target.exists())
        self.sleep.assert_not_called()

    def test_evidence_hashing_streams_with_bounded_read_sizes(self) -> None:
        payload = b"x" * (replay.IDENTITY_CHUNK_BYTES + 7)
        self.target.write_bytes(payload)
        observation: replay.Record = {}
        original_read = os.read
        with patch.object(replay.os, "read", wraps=original_read) as read:
            self.assertTrue(
                replay.record_downloaded_identity(self.target, observation, len(payload))
            )
        self.assertGreaterEqual(read.call_count, 2)
        self.assertTrue(
            all(0 < item.args[1] <= replay.IDENTITY_CHUNK_BYTES for item in read.call_args_list)
        )
        self.assertEqual(observation["identity_status"], "available")
        self.assertEqual(observation["observed_bytes"], len(payload))
        self.assertEqual(observation["observed_sha256"], hashlib.sha256(payload).hexdigest())

    def test_failure_identity_rejects_symlink_and_linked_ancestry_without_reads(self) -> None:
        root = Path(self.temporary.name)
        external = root / "external"
        external.write_bytes(PAYLOAD)
        self.target.symlink_to(external)
        leaf: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, leaf, 3))
        read.assert_not_called()
        self.assertEqual(leaf["identity_status"], "unavailable")
        self.assertNotIn("observed_sha256", leaf)
        self.assertTrue(replay.remove_download_partial(self.target, leaf))
        self.assertFalse(self.target.is_symlink())
        self.assertEqual(external.read_bytes(), PAYLOAD)

        outside = root / "outside"
        outside.mkdir()
        (outside / "payload").write_bytes(PAYLOAD)
        linked = root / "linked"
        linked.symlink_to(outside, target_is_directory=True)
        ancestry: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(linked / "payload", ancestry, 3))
        read.assert_not_called()
        self.assertFalse(replay.remove_download_partial(linked / "payload", ancestry))
        self.assertEqual(ancestry["cleanup_status"], "failed")
        self.assertEqual((outside / "payload").read_bytes(), PAYLOAD)

    def test_nonregular_and_hardlinked_targets_are_not_hashed(self) -> None:
        self.target.mkdir()
        directory: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, directory, 3))
        read.assert_not_called()
        self.assertNotIn("observed_sha256", directory)
        self.target.rmdir()

        os.mkfifo(self.target)
        fifo: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, fifo, 3))
        read.assert_not_called()
        self.assertTrue(replay.remove_download_partial(self.target, fifo))

        external = Path(self.temporary.name) / "hardlink-source"
        external.write_bytes(PAYLOAD)
        os.link(external, self.target)
        linked: replay.Record = {}
        with patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read:
            self.assertFalse(replay.record_downloaded_identity(self.target, linked, 3))
        read.assert_not_called()
        self.assertTrue(replay.remove_download_partial(self.target, linked))
        self.assertEqual(external.read_bytes(), PAYLOAD)

    def test_oversize_evidence_is_rejected_before_hash_or_read(self) -> None:
        self.target.write_bytes(b"abcd")
        observation: replay.Record = {}
        with (
            patch.object(replay.os, "read", side_effect=AssertionError("unsafe read")) as read,
            patch.object(replay.hashlib, "sha256") as checksum,
        ):
            self.assertFalse(replay.record_downloaded_identity(self.target, observation, 3))
        read.assert_not_called()
        checksum.assert_not_called()
        self.assertEqual(observation["identity_status"], "unavailable")
        self.assertEqual(observation["observed_bytes"], 4)
        self.assertNotIn("observed_sha256", observation)
        self.assertTrue(replay.remove_download_partial(self.target, observation))

    def test_capture_hash_failure_keeps_original_error_and_removes_every_partial(self) -> None:
        original = urllib.error.URLError(ConnectionRefusedError(errno.ECONNREFUSED, "refused"))

        def partial(_source, target, _batch) -> None:
            self.assertFalse(target.exists())
            target.write_bytes(b"a")
            raise original

        with (
            patch.object(replay.acquisition, "download", side_effect=partial) as download,
            patch.object(
                replay.hashlib,
                "sha256",
                side_effect=RuntimeError("invented hash failure"),
            ),
            self.assertRaises(urllib.error.URLError) as caught,
        ):
            self.receive()
        self.assertIs(caught.exception, original)
        self.assertEqual(download.call_count, 3)
        self.assertFalse(self.target.exists())
        for attempt in self.evidence[0]["attempts"]:
            self.assertEqual(attempt["error_type"], "URLError")
            self.assertEqual(attempt["errno"], errno.ECONNREFUSED)
            self.assertTrue(attempt["retryable"])
            self.assertEqual(attempt["identity_status"], "unavailable")
            self.assertEqual(attempt["identity_error_type"], "RuntimeError")
            self.assertNotIn("observed_sha256", attempt)
            self.assertEqual(attempt["cleanup_status"], "removed")

    def test_capture_read_failure_prevents_acceptance_and_removes_partial(self) -> None:
        with (
            patch.object(replay.acquisition, "download", side_effect=self.succeed) as download,
            patch.object(
                replay.os,
                "read",
                side_effect=OSError(errno.EIO, "invented read failure"),
            ),
            self.assertRaises(ValueError),
        ):
            self.receive()
        self.assertEqual(download.call_count, 1)
        self.assertFalse(self.target.exists())
        attempt = self.evidence[0]["attempts"][0]
        self.assertEqual(attempt["status"], "failed")
        self.assertFalse(attempt["retryable"])
        self.assertEqual(attempt["identity_status"], "unavailable")
        self.assertEqual(attempt["identity_errno"], errno.EIO)
        self.assertEqual(attempt["cleanup_status"], "removed")
        self.sleep.assert_not_called()

    def test_http_response_is_closed_before_retry_and_final_failure(self) -> None:
        for status in (503, 403):
            with self.subTest(status=status):
                self.evidence.clear()
                self.target.unlink(missing_ok=True)
                body = io.BytesIO(b"invented response")
                original = urllib.error.HTTPError(self.source.url, status, "response", None, body)
                calls = 0

                def transport(source, target, batch, original=original, body=body) -> None:
                    nonlocal calls
                    calls += 1
                    if calls == 1:
                        raise original
                    self.assertTrue(body.closed)
                    self.succeed(source, target, batch)

                with patch.object(replay.acquisition, "download", side_effect=transport):
                    if status == 503:
                        self.receive()
                    else:
                        with self.assertRaises(urllib.error.HTTPError) as caught:
                            self.receive()
                        self.assertIs(caught.exception, original)
                self.assertTrue(body.closed)
                attempt = self.evidence[0]["attempts"][0]
                self.assertEqual(attempt["http_status"], status)
                self.assertEqual(attempt["response_close_status"], "closed")
                self.assertEqual(attempt["cleanup_status"], "absent")
                self.assertEqual(calls, 2 if status == 503 else 1)

    def test_response_close_failure_preserves_original_transport_classification(self) -> None:
        class BrokenClose(io.BytesIO):
            def close(self) -> None:
                if not self.closed:
                    super().close()
                    raise OSError(errno.EIO, "invented close failure")

        for status in (403, 503):
            with self.subTest(status=status):
                self.evidence.clear()
                body = BrokenClose(b"invented response")
                original = urllib.error.HTTPError(self.source.url, status, "response", None, body)
                with (
                    patch.object(replay.acquisition, "download", side_effect=original) as download,
                    self.assertRaises(urllib.error.HTTPError) as caught,
                ):
                    self.receive()
                self.assertIs(caught.exception, original)
                self.assertTrue(body.closed)
                self.assertEqual(download.call_count, 1)
                self.assertEqual(self.evidence[0]["status"], "failed")
                attempt = self.evidence[0]["attempts"][0]
                self.assertEqual(attempt["error_type"], "HTTPError")
                self.assertEqual(attempt["http_status"], status)
                self.assertEqual(attempt["retryable"], status == 503)
                self.assertEqual(attempt["response_close_status"], "failed")
                self.assertEqual(attempt["response_close_error_type"], "OSError")
                self.assertEqual(attempt["cleanup_status"], "absent")
                self.assertEqual(attempt["retry_stopped"], "response_close_failed")
                self.sleep.assert_not_called()

    def test_retry_classification_rejects_permanent_dns_and_integrity_errors(self) -> None:
        for error in (
            TimeoutError("timeout"),
            urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN, "temporary")),
            urllib.error.URLError(OSError(errno.ENETUNREACH, "unreachable")),
        ):
            with self.subTest(error=type(error).__name__):
                self.assertTrue(replay.retryable_transport_error(error))
        for error in (
            ValueError("identity mismatch"),
            urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "unknown name")),
            urllib.error.URLError("unclassified reason"),
        ):
            with self.subTest(error=type(error).__name__):
                self.assertFalse(replay.retryable_transport_error(error))


if __name__ == "__main__":
    unittest.main()
