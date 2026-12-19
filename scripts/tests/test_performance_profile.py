"""Failure and scope checks for diagnostic-only Python/R profiling."""

from __future__ import annotations

import json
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


if __name__ == "__main__":
    unittest.main()
