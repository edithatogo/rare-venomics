"""Failure and scope checks for diagnostic-only Python/R profiling."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import tracemalloc
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import performance_profile as profile


class ProfileTests(unittest.TestCase):
    def test_real_work_and_retained_allocation_are_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "profile.json"
            with profile.PythonProfile(output, allocations=True):
                retained = bytearray(2 * 1024 * 1024)
                self.assertEqual(sum(range(10000)), 49995000)
                retained[-1] = 1
            record = json.loads(output.read_text())
            self.assertFalse(record["performance_acceptance"])
            self.assertFalse(record["scientific_admission"])
            self.assertGreaterEqual(record["python_allocations"]["peak_bytes"], len(retained))
            self.assertTrue(record["functions"])
            self.assertEqual(record["schema_version"], 2)
            self.assertEqual(record["process_id"], os.getpid())
            self.assertIn("waited", record["io_scope"])
            self.assertNotIn("storage_read_bytes", record["own_process"])
            self.assertIn("read_bytes", record["storage_io"])
            self.assertGreater(record["elapsed_instrumented_seconds"], 0)
            self.assertFalse(tracemalloc.is_tracing())

    def test_public_profiler_preserves_recursive_and_builtin_call_counts(self):
        def descend(remaining):
            return 0 if remaining == 0 else 1 + descend(remaining - 1)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "recursive.json"
            with profile.PythonProfile(output):
                self.assertEqual(descend(4), 4)
                self.assertEqual(sum(range(10)), 45)
            record = json.loads(output.read_text())
            recursive = [row for row in record["functions"] if row["function"] == "descend"]
            self.assertEqual(len(recursive), 1)
            self.assertEqual(recursive[0]["calls"], 5)
            self.assertEqual(recursive[0]["primitive_calls"], 1)
            self.assertGreaterEqual(
                recursive[0]["cumulative_seconds"], recursive[0]["self_seconds"]
            )
            builtins = [row for row in record["functions"] if row["file"] == "~"]
            self.assertTrue(any("sum" in row["function"] for row in builtins))
            self.assertTrue(all(row["line"] == 0 for row in builtins))
            self.assertTrue(
                all(0 <= row["primitive_calls"] <= row["calls"] for row in record["functions"])
            )

    def test_failure_is_retained_and_propagated(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "profile.json"
            with self.assertRaisesRegex(ValueError, "invented failure"):
                with profile.PythonProfile(output):
                    raise ValueError("invented failure")
            record = json.loads(output.read_text())
            self.assertEqual(record["status"], "failed")
            self.assertEqual(record["exception_type"], "ValueError")
            self.assertIsNone(record["python_allocations"])
            with self.assertRaises(ValueError):
                with profile.PythonProfile(output):
                    pass

    def test_active_allocation_profiler_is_not_overridden(self):
        with tempfile.TemporaryDirectory() as directory:
            tracemalloc.start()
            try:
                with self.assertRaises(ValueError):
                    with profile.PythonProfile(Path(directory) / "new", allocations=True):
                        pass
                self.assertTrue(tracemalloc.is_tracing())
            finally:
                tracemalloc.stop()

    def test_storage_counters_are_not_attributed_to_python_alone(self):
        with patch.object(
            Path,
            "read_text",
            side_effect=[
                "read_bytes: 9\nwrite_bytes: 0\n",
                "read_bytes: 12\nwrite_bytes: 4096\n",
            ],
        ):
            before = profile.process_snapshot()
            after = profile.process_snapshot()
        receipt = profile.process_window(before, after)
        self.assertEqual(receipt["process_id"], os.getpid())
        self.assertNotIn("storage_read_bytes", receipt["own_process"])
        self.assertNotIn("storage_write_bytes", receipt["own_process"])
        if sys.platform == "linux":
            self.assertEqual(receipt["storage_io"]["read_bytes"], 3)
            self.assertEqual(receipt["storage_io"]["write_bytes"], 4096)
        self.assertIn("waited", receipt["io_scope"])
        self.assertIn("lifetime", receipt["rss_scope"])
        self.assertEqual(
            receipt["own_process"]["lifetime_max_rss_kib_linux"],
            after["lifetime_max_rss_kib_linux"],
        )

    def test_invalid_samples_cannot_form_a_resource_window(self):
        before = profile.process_snapshot()
        for changed in (
            {"process_id": os.getpid() + 1},
            {"process_id": True},
            {"user_cpu_seconds": -0.001},
            {"user_cpu_seconds": float("nan")},
            {"major_faults": False},
            {"storage_read_bytes": float("inf")},
            {"unexpected": 11},
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                profile.process_window(before, before | changed)
        with self.assertRaises(ValueError):
            profile.process_window(before | {"major_faults": 3}, before | {"major_faults": 2})
        bad = before.copy()
        bad.pop("process_id")
        with self.assertRaises(ValueError):
            profile.process_window(bad, bad)

    def test_invalid_or_incomplete_windows_are_rejected_even_when_both_sides_match(self):
        original = profile.process_snapshot()
        for pair in (
            original | {"major_faults": 1.25},
            original | {"major_faults": None},
            original | {"system_cpu_seconds": "1.5"},
            original | {"unknown": 4},
            original | {"storage_read_bytes": 1 << 64},
            {k: v for k, v in original.items() if k != "storage_write_bytes"},
        ):
            with self.subTest(keys=sorted(pair)), self.assertRaises(ValueError):
                profile.process_window(pair, pair)

    def test_one_missing_endpoint_keeps_io_unknown_and_preserves_cpu(self):
        before = profile.process_snapshot()
        after = before | {
            "storage_read_bytes": None,
            "storage_write_bytes": None,
            "user_cpu_seconds": 4.5,
        }
        before["user_cpu_seconds"] = 3.5
        before["storage_read_bytes"] = 4096
        receipt = profile.process_window(before, after)
        self.assertEqual(receipt["storage_io"], {"read_bytes": None, "write_bytes": None})
        self.assertEqual(receipt["own_process"]["user_cpu_seconds"], 1.0)
        with self.assertRaisesRegex(ValueError, "changed"):
            profile.counter_delta({"cpu": 1.0}, {"wait": 2.0})

    def test_missing_or_malformed_storage_is_unknown(self):
        for text in (
            "read_bytes: 5\n",
            "read_bytes: -1\nwrite_bytes: 9\n",
            "read_bytes: 1_000\nwrite_bytes: 9\n",
            "read_bytes: 18446744073709551616\nwrite_bytes: 9\n",
            "write_bytes: broken\nread_bytes: 2\n",
            "read_bytes: 4\nwrite_bytes: 5\nread_bytes: 6\n",
        ):
            with self.subTest(text=text), patch.object(Path, "read_text", return_value=text):
                obs = profile.process_snapshot()
                self.assertIsNone(obs["storage_read_bytes"])
                self.assertIsNone(obs["storage_write_bytes"])
        with patch.object(sys, "platform", "darwin"):
            self.assertIsNone(profile.process_snapshot()["lifetime_max_rss_kib_linux"])

    def test_counter_scope_and_missing_io_remain_explicit(self):
        self.assertEqual(
            profile.counter_delta(
                {"lifetime_rss": 3, "cpu": 2, "io": None}, {"lifetime_rss": 5, "cpu": 7, "io": None}
            ),
            {"lifetime_rss": 5, "cpu": 5, "io": None},
        )
        with patch.object(Path, "read_text", side_effect=OSError):
            observed = profile.process_snapshot()
        self.assertIsNone(observed["storage_read_bytes"])
        self.assertGreaterEqual(observed["user_cpu_seconds"], 0)
        self.assertEqual(profile.source_label("/outside/example.py"), "example.py")
        self.assertEqual(
            profile.source_label(str(profile.ROOT / "scripts/test.py")), "scripts/test.py"
        )
        self.assertEqual(profile.source_label("~"), "~")

    def fixture(self, root):
        (root / "profile-metadata.tsv").write_text(
            "metric\tvalue\nsampling_seconds\t1.2\ninterval_seconds\t0.01\n"
            "memory_profiling\t1\ncompleted\t1\n"
        )
        (root / "profile-functions.tsv").write_text(
            "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\nkernel\t1.2\t0.5\t2.0\n"
        )

    def test_r_receiver_accepts_only_complete_bounded_finite_profiles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            result = profile.receive_r_profile(root)
            self.assertFalse(result["performance_acceptance"])
            self.assertEqual(result["functions"][0]["function"], "kernel")
            for replacement in ("completed\t0", "completed\tNaN", "unknown\t1"):
                self.fixture(root)
                path = root / "profile-metadata.tsv"
                path.write_text(path.read_text().replace("completed\t1", replacement))
                with self.assertRaises(ValueError):
                    profile.receive_r_profile(root)
            for replacement in (
                "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\nkernel\tinf\t0\t2\n",
                "wrong\tfields\none\ttwo\n",
                "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\n\t1\t0\t2\n",
                "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\n"
                + "kernel\t1\t0\t2\n" * 129,
            ):
                self.fixture(root)
                (root / "profile-functions.tsv").write_text(replacement)
                with self.assertRaises(ValueError):
                    profile.receive_r_profile(root)

    def test_r_memory_capability_and_invalid_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for value in ("", "NaN", "-1"):
                self.fixture(root)
                path = root / "profile-functions.tsv"
                path.write_text(path.read_text().replace("2.0", value))
                with self.assertRaises(ValueError):
                    profile.receive_r_profile(root)
            self.fixture(root)
            meta = root / "profile-metadata.tsv"
            meta.write_text(meta.read_text().replace("memory_profiling\t1", "memory_profiling\t0"))
            with self.assertRaises(ValueError):
                profile.receive_r_profile(root)
            table = root / "profile-functions.tsv"
            table.write_text(table.read_text().replace("2.0", ""))
            result = profile.receive_r_profile(root)
            self.assertIsNone(result["functions"][0]["positive_memory_delta_mib"])
            meta.write_text("metric\tvalue\ncompleted\t1\n")
            with self.assertRaises(ValueError):
                profile.receive_r_profile(root)

    def test_r_transport_rejects_missing_extra_duplicate_and_unterminated_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases = (
                (
                    "profile-metadata.tsv",
                    "metric\tvalue\tmetric\nsampling_seconds\t1.2\tsampling_seconds\n"
                    "interval_seconds\t0.01\tinterval_seconds\n"
                    "memory_profiling\t1\tmemory_profiling\ncompleted\t1\tcompleted\n",
                ),
                (
                    "profile-metadata.tsv",
                    "metric\tvalue\nsampling_seconds\t1.2\ninterval_seconds\t0.01\n"
                    "memory_profiling\t1\ncompleted\n",
                ),
                (
                    "profile-functions.tsv",
                    "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\n"
                    "kernel\t1.2\t0.5\t2.0\textra\n",
                ),
                (
                    "profile-functions.tsv",
                    "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\n"
                    "kernel\t1.2\n",
                ),
                (
                    "profile-functions.tsv",
                    "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\n"
                    '"kernel\t1.2\t0.5\t2.0\n',
                ),
            )
            for filename, text in cases:
                with self.subTest(filename=filename, text=text):
                    self.fixture(root)
                    (root / filename).write_text(text)
                    with self.assertRaises(ValueError):
                        profile.receive_r_profile(root)

    def test_r_empty_or_internally_contradictory_samples_are_not_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for row in ("", "kernel\t1.2\t1.3\t2.0\n", "kernel\t1.3\t0.5\t2.0\n"):
                with self.subTest(row=row):
                    self.fixture(root)
                    (root / "profile-functions.tsv").write_text(
                        "function\ttotal_seconds\tself_seconds\tpositive_memory_delta_mib\n" + row
                    )
                    with self.assertRaises(ValueError):
                        profile.receive_r_profile(root)
            self.fixture(root)
            meta = root / "profile-metadata.tsv"
            meta.write_text(
                meta.read_text().replace("sampling_seconds\t1.2", "sampling_seconds\t0")
            )
            with self.assertRaises(ValueError):
                profile.receive_r_profile(root)

    def test_missing_linked_and_oversized_r_profiles_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                profile.receive_r_profile(root)
            self.fixture(root)
            path = root / "profile-functions.tsv"
            path.write_text("x" * 65537)
            with self.assertRaises(ValueError):
                profile.receive_r_profile(root)
            path.unlink()
            path.symlink_to(root / "profile-metadata.tsv")
            with self.assertRaises(ValueError):
                profile.receive_r_profile(root)


class DhatTests(unittest.TestCase):
    def fixture(self):
        return {
            "dhatFileVersion": 2,
            "mode": "heap",
            "tu": "instrs",
            "tg": 12,
            "te": 20,
            "pps": [
                {"tb": 100, "tbk": 5, "gb": 30, "gbk": 2, "mb": 90},
                {"tb": 200, "tbk": 8, "gb": 70, "gbk": 3, "mb": 180},
            ],
        }

    def receive(self, data):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "heap.json"
            path.write_text(json.dumps(data))
            return profile.receive_dhat_profile(path)

    def test_common_peak_is_not_sum_of_unrelated_local_peaks(self):
        result = self.receive(self.fixture())
        self.assertEqual(result["allocated_bytes"], 300)
        self.assertEqual(result["allocated_blocks"], 13)
        self.assertEqual(result["global_peak_bytes"], 100)
        self.assertEqual(result["global_peak_blocks"], 5)
        self.assertEqual(result["program_points"], 2)
        self.assertFalse(result["performance_acceptance"])
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(len(result["profile_sha256"]), 64)

    def test_wrong_profile_modes_versions_and_incomplete_events_fail(self):
        cases = [
            [],
            {},
            {**self.fixture(), "mode": "copy"},
            {**self.fixture(), "dhatFileVersion": True},
            {**self.fixture(), "dhatFileVersion": 3},
            {**self.fixture(), "tu": "seconds"},
            {**self.fixture(), "pps": []},
            {**self.fixture(), "pps": {}},
            {**self.fixture(), "pps": [{}] * 65537},
            {**self.fixture(), "tg": -1},
            {**self.fixture(), "tg": True},
            {**self.fixture(), "tg": 21},
            {**self.fixture(), "pps": [[]]},
        ]
        for data in cases:
            with self.subTest(data=str(data)[:200]), self.assertRaises(ValueError):
                self.receive(data)

    def test_noninteger_negative_missing_and_contradictory_counters_fail(self):
        for key in ("tb", "tbk", "gb", "gbk"):
            for value in (None, True, -1, 1.5, "1", 2**64, float("nan")):
                data = self.fixture()
                data["pps"][0][key] = value
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    self.receive(data)
        for replacement in ({"gb": 101}, {"gbk": 6}):
            data = self.fixture()
            data["pps"][0].update(replacement)
            with self.assertRaises(ValueError):
                self.receive(data)
        for key in ("tb", "tbk"):
            data = self.fixture()
            for row in data["pps"]:
                row.update({key: 2**64 - 1})
            with self.assertRaises(ValueError):
                self.receive(data)
        data = self.fixture()
        data["pps"] = [{"tb": 0, "tbk": 0, "gb": 0, "gbk": 0}]
        with self.assertRaises(ValueError):
            self.receive(data)

    def test_duplicate_or_malformed_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "heap.json"
            for raw in ('{"mode":"heap","mode":"copy"}', "{", ""):
                path.write_text(raw)
                with self.assertRaises(ValueError):
                    profile.receive_dhat_profile(path)

    def test_missing_linked_oversized_and_growing_profile_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "heap.json"
            with self.assertRaises(ValueError):
                profile.receive_dhat_profile(path)
            target = root / "target.json"
            target.write_text(json.dumps(self.fixture()))
            path.symlink_to(target)
            with self.assertRaises(ValueError):
                profile.receive_dhat_profile(path)
            path.unlink()
            with path.open("wb") as stream:
                stream.truncate(16 * 1024 * 1024 + 1)
            with self.assertRaises(ValueError):
                profile.receive_dhat_profile(path)
            with patch.object(Path, "stat", return_value=target.stat()):
                with self.assertRaisesRegex(ValueError, "grew"):
                    profile.receive_dhat_profile(path)


class DetectionResourceTests(unittest.TestCase):
    """Invented log lines, real frozen protocol, no timings from a private workload."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.base = Path("/fixture")
        self.work = self.base / "detection-profile"
        wf = profile.ROOT / ".github/workflows/performance-rust-qualification.yml"
        source = wf.read_text().split('cat > "$output/detection-comparison-protocol.json"', 1)[1]
        protocol = source.split("\n", 1)[1].split("\n          JSON", 1)[0]
        self.protocol = self.directory / "detection-comparison-protocol.json"
        self.protocol.write_text(
            "\n".join(line.removeprefix("          ") for line in protocol.splitlines()) + "\n"
        )
        for count, (signals, detection) in profile._DETECTION_ORACLE.items():
            (self.directory / f"detection-{count}-sha256.txt").write_text(
                f"{signals}  {self.work}/signals-{count}.tsv\n"
                f"{profile._NEGATIVES}  {self.work}/negatives.tsv\n"
                f"{detection}  {self.work}/baseline-{count}-0/detection.tsv\n"
                f"{profile._BACKGROUND}  {self.work}/baseline-{count}-0/background.tsv\n"
            )
            for iteration in range(4):
                for arm, executable in (("baseline", "baseline"), ("candidate", "proposed")):
                    t = "0:00.00" if count == 10000 else "0:00.05"
                    name = self.directory / f"detection-{count}-{iteration}-{arm}-resource.txt"
                    args = (
                        f"timeout --signal=TERM --kill-after=10s 60s /fixture/detection-binaries/{executable} detect "
                        f"{self.work}/signals-{count}.tsv {self.work}/negatives.tsv "
                        f"{self.work}/{arm}-{count}-{iteration}"
                    )
                    name.write_text(
                        f'\tCommand being timed: "{args}"\n'
                        "\tUser time (seconds): 0.00\n"
                        "\tSystem time (seconds): 0.00\n"
                        f"\tElapsed (wall clock) time (h:mm:ss or m:ss): {t}\n"
                        "\tMaximum resident set size (kbytes): 12345\n"
                        "\tExit status: 0\n"
                    )
        self.log = self.directory / "detection-100000-1-candidate-resource.txt"

    def receive(self):
        return profile.receive_detection_resources(self.directory, self.base)

    def test_complete_one_job_including_zero_display_and_warmups(self):
        result = self.receive()
        rows = result["records"]
        self.assertEqual(len(rows), 16)
        self.assertEqual(sum(row["warmup"] for row in rows), 4)
        self.assertEqual(sum(row["below_display_resolution"] for row in rows), 8)
        self.assertEqual([r["wall_centiseconds"] for r in rows], [0] * 8 + [5] * 8)
        self.assertEqual(len({r["log_sha256"] for r in rows}), 16)
        self.assertEqual(
            [row["arm"] for row in rows[:4]], ["baseline", "candidate", "candidate", "baseline"]
        )
        self.assertTrue(all(r["peak_rss_kib"] == 12345 for r in rows))
        self.assertNotIn("/fixture", json.dumps(result))
        for key in (
            "speedup_claim",
            "timing_inference",
            "scientific_admission",
            "performance_acceptance",
        ):
            self.assertIs(result[key], False)
        self.log.write_text(self.log.read_text().replace("0:00.05", "0:10.20"))
        self.assertEqual(self.receive()["records"][10]["wall_centiseconds"], 1020)

    def test_wrong_command_exit_quantity_or_unit(self):
        before = self.log.read_text()
        for key, value in (
            ("proposed", "baseline"),
            ("candidate-100000-1", "candidate-100000-2"),
            ("timeout", "valgrind"),
            ("0:00.05", "0:60.01"),
            ("0:00.05", "0:00.5"),
            ("0:00.05", "-0:00.05"),
            ("(kbytes)", "(bytes)"),
            ("12345", "0"),
            ("12345", "1.5"),
            ("12345", "1234567890123"),
            ("Exit status: 0", "Exit status: 124"),
            ("Exit status: 0", "Exit status: 0\n\tExit status: 0"),
            ("Exit status: 0", "unparsed"),
            ("Exit status: 0", ""),
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.log.write_text(before.replace(key, value))
                self.receive()

    def test_complete_and_bounded(self):
        with self.assertRaises(ValueError):
            profile.receive_detection_resources(self.directory, Path("."))
        extra = self.directory / "detection-10000-4-candidate-resource.txt"
        extra.write_bytes(self.log.read_bytes())
        with self.assertRaises(ValueError):
            self.receive()
        extra.unlink()
        self.log.unlink()
        with self.assertRaises(ValueError):
            self.receive()
        self.log.symlink_to(self.protocol)
        with self.assertRaises(ValueError):
            self.receive()
        self.log.unlink()
        for raw in (b"", b"a" * 16385):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                self.log.write_bytes(raw)
                self.receive()

    def test_admitting_a_different_reference_or_protocol_fails(self):
        for path in (
            self.protocol,
            self.directory / "detection-10000-sha256.txt",
            self.directory / "detection-100000-sha256.txt",
        ):
            before = path.read_bytes()
            with self.subTest(path=path), self.assertRaises(ValueError):
                path.write_bytes(before[:-1])
                self.receive()
            path.write_bytes(before)


class DetectionWorkloadTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory())) / "detection-profile"
        self.work.mkdir()
        self.workspace = self.work.parent
        self.lock = self.workspace / "tools/sesame-rs/Cargo.lock"
        self.prior = self.workspace / "performance-baseline-source/tools/sesame-rs/Cargo.lock"
        for path in (self.lock, self.prior):
            path.parent.mkdir(parents=True)
            path.write_bytes(b"frozen")
        self.enterContext(patch.object(profile, "_DETECTION_LOCK", self.digest(b"frozen")))
        self.enterContext(patch.object(profile, "_NEGATIVES", self.digest(b"negatives")))
        self.enterContext(patch.object(profile, "_BACKGROUND", self.digest(b"background")))
        pins = {}
        (self.work / "negatives.tsv").write_bytes(b"negatives")
        for count in (10000, 100000):
            signals = f"signals-{count}".encode()
            detection = f"export-{count}".encode()
            pins[count] = (self.digest(signals), self.digest(detection))
            (self.work / f"signals-{count}.tsv").write_bytes(signals)
            runs = [f"{arm}-{count}-{i}" for arm in ("baseline", "candidate") for i in range(4)]
            runs.append(f"profile-{count}")
            if count == 100000:
                runs.extend(("heap-base", "heap-next"))
            for name in runs:
                dest = self.work / name
                dest.mkdir()
                (dest / "detection.tsv").write_bytes(detection)
                (dest / "background.tsv").write_bytes(b"background")
        self.enterContext(patch.object(profile, "_DETECTION_ORACLE", pins))

    @staticmethod
    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def receive(self):
        return profile.receive_detection_workload(self.work, self.workspace)

    def test_recounts_all_inputs_and_exports_including_reference_warmups(self):
        result = self.receive()
        self.assertEqual(result["exact_output_comparisons"], 36)
        self.assertEqual(result["cargo_lock_sha256"], self.digest(b"frozen"))
        files = result["files"]
        self.assertEqual(len(files), 43)
        self.assertEqual(sum("/" in name for name in files), 40)
        for name, record in files.items():
            data = (self.work / name).read_bytes()
            self.assertEqual(record, {"bytes": len(data), "sha256": self.digest(data)})
        self.assertNotIn(str(self.workspace), json.dumps(result))

    def test_any_changed_file_or_dependency_lock_fails(self):
        paths = [p for p in self.work.rglob("*") if p.is_file()] + [self.lock, self.prior]
        self.assertEqual(len(paths), 45)
        for path in paths:
            with self.subTest(path=path.name):
                data = path.read_bytes()
                path.write_bytes(data + b"x")
                with self.assertRaises(ValueError):
                    self.receive()
                path.write_bytes(data)

    def test_skipped_replaced_or_extra_work_fails(self):
        for source in ("candidate-10000-1", "heap-base/detection.tsv", "negatives.tsv"):
            path = self.work / source
            saved = path.rename(self.workspace / "saved")
            with self.assertRaises(ValueError):
                self.receive()
            path.symlink_to(saved)
            with self.assertRaises(ValueError):
                self.receive()
            path.unlink()
            saved.rename(path)
        for name in ("candidate-10000-4", "profile-100000/extra.tsv"):
            path = self.work / name
            path.touch()
            with self.assertRaises(ValueError):
                self.receive()
            path.unlink()

    def test_aliased_output_and_oversized_payload_fail(self):
        out = self.work / "candidate-10000-3/detection.tsv"
        out.unlink()
        out.hardlink_to(self.work / "baseline-10000-0/detection.tsv")
        with self.assertRaises(ValueError):
            self.receive()
        out.unlink()
        with out.open("wb") as stream:
            stream.truncate(16 * 1024**2 + 1)
        with self.assertRaises(ValueError):
            self.receive()

    def test_matching_digest_cannot_bypass_the_byte_limit(self):
        path = self.work / "signals-10000.tsv"
        limit = 16 * 1024**2
        block = b"t" * limit
        path.write_bytes(block)
        pin = self.digest(block)
        self.assertEqual(profile._detection_member(path, pin), {"bytes": limit, "sha256": pin})
        with path.open("ab") as stream:
            stream.write(b"x")
        with self.assertRaises(ValueError):
            profile._detection_member(path, self.digest(block + b"x"))

    def test_baseline_must_not_reuse_the_candidate_lock_via_a_linked_parent(self):
        directory = self.prior.parent
        directory.rename(self.workspace / "original-locks")
        directory.symlink_to(self.lock.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.receive()

    def test_unexpected_directory_shape_or_linked_root_fails(self):
        root = self.work
        saved = root.rename(self.workspace / "original")
        root.symlink_to(saved, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.receive()
        root.unlink()
        saved.rename(root)
        (root / "heap-base").rename(self.workspace / "outside")
        (root / "heap-base").touch()
        with self.assertRaises(ValueError):
            self.receive()


if __name__ == "__main__":
    unittest.main()
