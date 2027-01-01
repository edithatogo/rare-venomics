"""Invented Linux counters and workflow coverage for T07 diagnostics."""

from __future__ import annotations

import contextlib
import io
import json
import lzma
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import qualification_resources as usage
import yaml

JOBS = {
    "rare-disease-foundations": {
        "platform-references",
        "synthetic-integration",
        "sesame-repair-parity",
    },
    "performance-rust-qualification": {
        "rust-portability",
        "en07-contracts",
        "enrichment-and-profiles",
        "known-truth-batches",
        "known-truth-receiving",
    },
    "native-methylaid-qc": {"native-methylaid-qc"},
}
ROOT = Path(__file__).resolve().parents[2]
ENV = {
    "GITHUB_RUN_ID": "233",
    "GITHUB_RUN_ATTEMPT": "3",
    "GITHUB_JOB": "native-methylaid-qc",
    "GITHUB_SHA": "a" * 40,
    "RUNNER_ENVIRONMENT": "github-hosted",
    "RUNNER_OS": "Linux",
    "UNRELATED": "not for export",
}


class ResourceTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.proc = self.root / "proc"
        self.proc.mkdir()
        self.sys = self.root / "block"
        (self.sys / "vda" / "device").mkdir(parents=True)
        (self.sys / "vdb" / "device").mkdir(parents=True)
        (self.sys / "loop1").mkdir()
        (self.proc / "meminfo").write_text(
            "MemTotal: 800 kB\nMemAvailable: 530 kB\nMemFree: 20 kB\n"
        )
        (self.proc / "stat").write_text("cpu 10 1 3 100 9 4 5 2 7 8\ncpu0 0\n")
        (self.proc / "diskstats").write_text(
            "8 0 vda 9 8 7 6 5 4 3 2 1\n8 1 vda1 9 8 7 6 5 4 3 2 1\n"
            "7 1 loop1 9 8 7 6 5 4 3 2 1\n8 16 vdb 4 3 2 1 8 7 6 5 4\n"
        )
        self.home = self.root / "measure"
        env = patch.dict(os.environ, {**ENV, "RUNNER_TEMP": str(self.root)})
        env.start()
        self.addCleanup(env.stop)

    def snapshot(self):
        return usage.read_host(self.proc, self.sys)

    def test_linux_units_and_counter_scope(self):
        with patch.object(
            usage.os,
            "statvfs",
            return_value=SimpleNamespace(f_frsize=4096, f_blocks=200, f_bfree=70),
        ):
            x = self.snapshot()
        self.assertEqual(x.memory, 270 * 1024)
        self.assertEqual(x.busy, (10, 1, 3, 4, 5))
        self.assertEqual(x.read, (7, 2))
        self.assertEqual(x.written, (3, 6))
        self.assertEqual(x.occupied, 130 * 4096)
        self.assertEqual(x.devices, ("8:0", "8:16"))

    def test_unavailable_or_invalid_counters(self):
        for file, bad in [
            ("stat", "cpu 1 2 3\n"),
            ("stat", "cpu -1 0 0 0 0 0 0\n"),
            ("meminfo", "MemTotal: 10 kB\nMemAvailable: 20 kB\n"),
            ("meminfo", "MemTotal: 10 MB\nMemAvailable: 2 kB\n"),
            ("meminfo", "MemTotal: 64 kB\n"),
            ("diskstats", "7 1 loop1 0 0 0 0 0 0 0\n"),
            ("diskstats", "8 0 vda 1\n"),
            ("diskstats", "8 0 vda 0 0 -1 0 0 0 1\n"),
        ]:
            with self.subTest(file=file, bad=bad):
                path = self.proc / file
                good = path.read_bytes()
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    self.snapshot()
                path.write_bytes(good)

    def test_high_water_and_full_interval(self):
        a = self.snapshot()._replace(at=1_000_000_000, occupied=500, memory=330)
        b = a._replace(at=3_000_000_000, memory=400, occupied=850, read=(8, 2))
        c = b._replace(
            at=4_000_000_000, busy=(19, 1, 3, 4, 5), memory=300, occupied=40, written=(3, 8)
        )
        with patch.object(usage.os, "sysconf", return_value=100):
            data = usage.summarize([a, b, c])
        self.assertEqual(data["memory_used_max_bytes"], 400)
        self.assertEqual(data["occupied_growth_max_bytes"], 350)
        self.assertEqual(data["busy_ticks"], 9)
        self.assertEqual(data["ticks_per_second"], 100)
        self.assertEqual(data["read_bytes"], 512)
        self.assertEqual(data["written_bytes"], 1024)
        self.assertEqual(data["interval_ns"], 3_000_000_000)
        self.assertEqual(data["largest_gap_ns"], 2_000_000_000)
        self.assertEqual(data["samples"], 3)
        self.assertFalse(data["gap_detected"])
        self.assertTrue(usage.summarize([a, b._replace(at=a.at + 10_000_000_000)])["gap_detected"])
        self.assertNotIn("vda", str(data))
        self.assertNotIn("8:0", str(data))

    def test_reject_partial_replaced_or_rewound(self):
        x = self.snapshot()
        for samples in [[], [x], [x, x], [x, x._replace(at=x.at - 1)]]:
            with self.assertRaises(ValueError):
                usage.summarize(samples)
        for field, v in [
            ("devices", ("8:16",)),
            ("busy", (0, 1, 3, 4, 5)),
            ("read", (6, 2)),
            ("written", (3, 5)),
        ]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "counter"):
                usage.summarize(
                    [
                        x,
                        x._replace(at=x.at + 2_000_000_000, **{field: v}),
                        x._replace(at=x.at + 2_000_000_001),
                    ]
                )

    def test_workflow_hooks(self):
        for name, jobs in JOBS.items():
            path = f".github/workflows/{name}.yml"
            data = yaml.load((ROOT / path).read_text(), Loader=yaml.BaseLoader)
            self.assertEqual(set(data["jobs"]), jobs)
            for event in ("pull_request", "push"):
                self.assertTrue(
                    {
                        path,
                        "scripts/qualification_resources.py",
                        "scripts/tests/test_qualification_resources.py",
                    }.issubset(data["on"][event]["paths"])
                )
            for item in jobs:
                with self.subTest(name=name, job=item):
                    job = data["jobs"][item]
                    if item not in {"known-truth-batches", "rust-portability"}:
                        self.assertNotIn("matrix", job.get("strategy", {}))
                    steps = job["steps"]
                    (checkout,) = [
                        i
                        for i, step in enumerate(steps)
                        if step.get("uses", "").startswith("actions/checkout@")
                        and not step.get("with", {}).get("ref")
                    ]
                    begin = steps[checkout + 1]
                    self.assertEqual(begin["id"], "resource_start")
                    self.assertIn("qualification_resources.py sample", begin["run"])
                    self.assertIn("qualification_resources.py ready", begin["run"])
                    self.assertEqual(
                        steps[-1]["if"], "always() && steps.resource_start.outcome == 'success'"
                    )
                    self.assertEqual(
                        steps[-1]["run"],
                        "/usr/bin/python3 -I -B scripts/qualification_resources.py finish",
                    )
                    self.assertEqual(
                        len(
                            [
                                s
                                for s in steps
                                if "scripts/qualification_resources.py" in s.get("run", "")
                            ]
                        ),
                        2,
                    )
                    self.assertTrue(
                        any(
                            "actions/upload-artifact@" in s.get("uses", "")
                            for s in steps[checkout + 2 : -1]
                        )
                    )

    def test_final_sample_and_binding(self):
        folder = self.root / "t07-usage"

        def done(_):
            usage.main("ready")
            (folder / "finish").touch()

        original = usage.read_host
        with (
            patch.object(usage, "read_host", side_effect=lambda: original(self.proc, self.sys)),
            patch.object(usage.time, "sleep", side_effect=done),
            patch.object(usage.time, "monotonic_ns", side_effect=[1, 2_000_000_001, 5_000_000_001]),
        ):
            usage.main("sample")
        row = json.loads((folder / "result").read_text())
        self.assertEqual(row["identity"]["checkout"], ENV["GITHUB_SHA"])
        self.assertEqual(row["counters"]["samples"], 3)
        self.assertFalse(row["performance_qualified"])
        (folder / "finish").unlink()
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            usage.main("finish")
        data = stream.getvalue()
        self.assertTrue(data.startswith(usage.PREFIX))
        self.assertNotIn("not for export", data)
        self.assertNotIn(str(self.root), data)
        self.assertEqual(json.loads(data.removeprefix(usage.PREFIX)), row)
        with self.assertRaises(FileExistsError):
            usage.main("finish")
        with self.assertRaises(FileExistsError):
            usage.main("sample")
        (folder / "finish").unlink()
        binding = usage.identity()
        with self.assertRaisesRegex(ValueError, "expected an observation"):
            usage.checked("[]", binding)
        for key, value in [
            ("scope", "another"),
            ("performance_qualified", 0),
            ("extra", "data"),
            ("end_utc_ns", row["start_utc_ns"]),
            ("start_utc_ns", True),
            ("counters", []),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                usage.checked(json.dumps({**row, key: value}), binding)
        for key, value in [
            ("samples", True),
            ("busy_ticks", -1),
            ("read_bytes", 2**64),
            ("samples", 1),
            ("largest_gap_ns", 0),
            ("device_count", 0),
            ("gap_detected", True),
            ("root_storage_verified", 1),
            ("ticks_per_second", 0),
            ("target_period_s", 8),
            ("notes", "do not print"),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                usage.checked(
                    json.dumps({**row, "counters": {**row["counters"], key: value}}), binding
                )
        (folder / "noise").write_text("x" * 2049)
        with self.assertRaisesRegex(ValueError, "oversized"):
            usage.wait_for(folder / "noise")
        row["identity"]["run"] = "987"
        usage.write(folder / "result", row)
        with self.assertRaisesRegex(ValueError, "receipt identity"):
            usage.main("finish")
        with (
            patch.dict(os.environ, GITHUB_RUN_ATTEMPT="4"),
            self.assertRaisesRegex(ValueError, "sampler identity"),
        ):
            usage.main("ready")
        with self.assertRaisesRegex(ValueError, "wrong operation"):
            usage.main("unknown")

    def test_timeout_and_limit(self):
        with (
            patch.object(usage.time, "sleep"),
            self.assertRaisesRegex(ValueError, "no hosted sampler"),
        ):
            usage.wait_for(self.root / "absent")
        with (
            patch.object(usage.time, "sleep"),
            patch.object(usage, "read_host", return_value=self.snapshot()),
            self.assertRaisesRegex(ValueError, "sample limit"),
        ):
            usage.main("sample")

    def test_bind_each_matrix_member(self):
        path = ROOT / ".github/workflows/performance-rust-qualification.yml"
        jobs = yaml.load(path.read_text(), Loader=yaml.BaseLoader)["jobs"]
        batches = jobs["known-truth-batches"]
        portable = jobs["rust-portability"]
        runners = {"ubuntu-24.04": "X64", "ubuntu-24.04-arm": "ARM64"}
        self.assertEqual(batches["env"]["BATCH_INDEX"], "${{ matrix.batch }}")
        self.assertEqual(portable["runs-on"], "${{ matrix.runner }}")
        self.assertEqual(portable["env"]["QUALIFICATION_RUST"], "${{ matrix.rust }}")
        batch = batches["strategy"]["matrix"]
        platform = portable["strategy"]["matrix"]
        self.assertEqual(batch, {"batch": [str(i) for i in range(8)]})
        self.assertEqual(platform, {"runner": list(runners), "rust": ["1.95.0", "1.100.1"]})
        examples = [("known-truth-batches", {"BATCH_INDEX": i}, i) for i in batch["batch"]] + [
            (
                "rust-portability",
                {"RUNNER_ARCH": runners[os_label], "QUALIFICATION_RUST": version},
                f"{runners[os_label]}-{version}",
            )
            for os_label in platform["runner"]
            for version in platform["rust"]
        ]
        values = []
        for job, fields, expected in examples:
            with (
                self.subTest(job=job, member=expected),
                patch.dict(os.environ, fields, GITHUB_JOB=job),
            ):
                binding = usage.identity()
                self.assertEqual(binding.get("matrix"), expected)
                values.append(binding)
        for i, v in enumerate(values):
            for j, w in enumerate(values):
                if i != j and v["job"] == w["job"]:
                    with (
                        self.subTest(i=i, j=j),
                        self.assertRaisesRegex(ValueError, "receipt identity"),
                    ):
                        usage.checked(json.dumps({"identity": v}), w)

    def test_reject_unbound_matrix_member_and_invocation(self):
        for change in (
            {"GITHUB_JOB": "known-truth-batches", "BATCH_INDEX": "8"},
            {"GITHUB_JOB": "known-truth-batches", "BATCH_INDEX": "01"},
            {"GITHUB_JOB": "rust-portability", "RUNNER_ARCH": "X64", "QUALIFICATION_RUST": "12"},
            {
                "GITHUB_JOB": "rust-portability",
                "RUNNER_ARCH": "ARM",
                "QUALIFICATION_RUST": "1.95.0",
            },
            {
                "GITHUB_JOB": "rust-portability",
                "RUNNER_ARCH": "ARM64",
                "QUALIFICATION_RUST": "1.95.0\n",
            },
            {"GITHUB_RUN_ID": "0"},
            {"GITHUB_RUN_ATTEMPT": "01"},
        ):
            with (
                self.subTest(change=change),
                patch.dict(os.environ, change),
                self.assertRaises(ValueError),
            ):
                usage.identity()

    def test_reject_duplicate_observations_and_wrong_memory_units(self):
        binding = usage.identity()
        a = self.snapshot()._replace(at=1)
        counters = usage.summarize([a, a._replace(at=2)])
        row = dict(
            scope="hosted_vm_after_checkout",
            performance_qualified=False,
            start_utc_ns=1,
            end_utc_ns=3,
            identity=binding,
            counters=counters,
        )
        text = json.dumps(row)
        self.assertEqual(json.loads(usage.checked(text, binding)), row)
        for key in ("scope", "job", "memory_used_max_bytes"):
            label = json.dumps(key) + ":"
            duplicate = text.replace(label, label + "0," + label)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "duplicate"):
                usage.checked(duplicate, binding)
        folder = self.root / "t07-usage"
        folder.mkdir()
        content = json.dumps(binding)
        (folder / "ready").write_text('{"job":"stale",' + content[1:])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            usage.main("ready")
        counters["memory_used_max_bytes"] += 1
        with self.assertRaisesRegex(ValueError, "invalid hosted counters"):
            usage.checked(json.dumps(row), binding)

    def test_hosted_scope_only(self):
        for k, v in (
            ("RUNNER_ENVIRONMENT", "self-hosted"),
            ("RUNNER_OS", "macOS"),
            ("GITHUB_SHA", "deadbeef"),
            ("GITHUB_JOB", "123 invalid"),
            ("GITHUB_RUN_ID", "-2"),
            ("GITHUB_RUN_ATTEMPT", "1.1"),
        ):
            with self.subTest(k=k), patch.dict(os.environ, {k: v}), self.assertRaises(ValueError):
                usage.identity()

    def test_script_requires_the_approved_host(self):
        with (
            patch.object(sys, "argv", ["qualification_resources.py", "sample"]),
            patch.dict(os.environ, RUNNER_ENVIRONMENT="self-hosted"),
            self.assertRaisesRegex(ValueError, "hosted Linux"),
        ):
            runpy.run_path(str(ROOT / "scripts/qualification_resources.py"), run_name="__main__")
        self.assertFalse((self.root / "t07-usage").exists())

    def test_storage_scope_and_migration(self):
        a = self.snapshot()._replace(at=1, shared_storage=True)
        b = a._replace(at=2)
        self.assertTrue(usage.summarize([a, b])["root_storage_verified"])
        self.assertFalse(
            usage.summarize([a, b._replace(shared_storage=False)])["root_storage_verified"]
        )
        with patch.dict(os.environ, RUNNER_TOOL_CACHE=str(self.root)):
            root = SimpleNamespace(st_dev=5)
            with patch.object(Path, "stat", return_value=root):
                self.assertTrue(usage.root_storage())
            with patch.object(Path, "stat", side_effect=[root, SimpleNamespace(st_dev=7)]):
                self.assertFalse(usage.root_storage())
            with patch.object(Path, "stat", side_effect=OSError()):
                self.assertFalse(usage.root_storage())

    def test_reject_resets_hidden_by_increases(self):
        a = self.snapshot()._replace(at=1)
        for key, body in [
            ("stat", "cpu 0 21 3 100 9 4 5 2 7 8\n"),
            ("diskstats", "8 0 vda 9 8 0 6 5 4 3 2 1\n8 16 vdb 4 3 12 1 8 7 6 5 4\n"),
            ("diskstats", "8 16 vdb 4 3 2 1 8 7 18 5 4\n8 0 vda 9 8 7 6 5 4 0 2 1\n"),
        ]:
            p = self.proc / key
            original = p.read_bytes()
            p.write_text(body)
            after = self.snapshot()._replace(at=2)
            p.write_bytes(original)
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, "backwards"):
                usage.summarize([a, after])

    def test_waits_precede_all_but_the_final_read(self):
        first = self.snapshot()._replace(at=1)
        later = first._replace(at=3_000_000_001)
        # The same total and largest gap can hide the wrong wait order.
        with self.assertRaisesRegex(ValueError, "scheduled"):
            usage.summarize([first, first._replace(at=1_000_000_001), later])
        for middle in (2_000_000_001, 2_000_000_002):
            self.assertEqual(
                usage.summarize([first, first._replace(at=middle), later])["samples"], 3
            )

    def test_feasible_interval_boundaries(self):
        second = 1_000_000_000
        for samples, gap, lower, upper in [
            (2, 1, 1, 1),
            (2, 2 * second, 2 * second, 2 * second),
            (3, 2 * second, 2 * second + 1, 4 * second),
            (4, 4 * second, 6 * second + 1, 12 * second),
            (5, 4 * second + 1, 8 * second + 2, 16 * second + 4),
            (1401, 2 * second, 2798 * second + 1, 2800 * second),
        ]:
            for elapsed in (lower - 1, lower, upper, upper + 1):
                with self.subTest(samples=samples, gap=gap, elapsed=elapsed):
                    self.assertEqual(
                        usage.possible_interval(samples, elapsed, gap), lower <= elapsed <= upper
                    )

    def test_reject_short_scheduled_gaps(self):
        self.assertFalse(usage.possible_interval(3, 2, 1))
        self.assertFalse(usage.possible_interval(3, 3_000_000_000, 1_999_999_999))
        self.assertFalse(usage.possible_interval(1402, 2_801_000_000_000, 2_000_000_000))

    def test_reject_impossible_receipts(self):
        binding = usage.identity()
        a = self.snapshot()._replace(at=1)
        b = a._replace(at=1_000_000_001)
        counters = usage.summarize([a, b])
        row = {
            "scope": "hosted_vm_after_checkout",
            "performance_qualified": False,
            "start_utc_ns": 1,
            "end_utc_ns": 1_000_000_002,
            "identity": binding,
        }
        for key, value in [
            ("interval_ns", 180_000_000_000),
            ("samples", 3),
            ("read_bytes", 1),
            ("written_bytes", 513),
        ]:
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "invalid hosted counters"),
            ):
                usage.checked(json.dumps({**row, "counters": {**counters, key: value}}), binding)


class RetentionTests(unittest.TestCase):
    """Check lossless table transfer and fallback on a failed packing step."""

    tables = (
        "artifacts/en07-derived/truth-genes.tsv",
        "artifacts/en07-derived/rust-known-truth-native-request.tsv",
        "artifacts/en07-bounds/comparisons.tsv",
    )

    def setUp(self):
        workflow = ROOT / ".github/workflows/performance-rust-qualification.yml"
        steps = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)["jobs"][
            "known-truth-receiving"
        ]["steps"]
        summary, self.packer, self.upload, observer = steps[-4:]
        self.assertEqual(summary["id"], "receiving-summary")
        self.assertEqual(self.packer["id"], "packed_tables")
        self.assertEqual(observer["name"], "Report hosted workload counters after uploads")
        self.assertEqual(
            self.packer["if"], "success() && steps.receiving-summary.outcome == 'success'"
        )
        self.assertEqual(self.packer["timeout-minutes"], "2")
        self.assertEqual(self.upload["if"], "always()")
        self.assertEqual(self.upload["timeout-minutes"], "3")
        self.assertEqual(self.upload["with"]["retention-days"], "14")
        self.assertEqual(self.upload["with"]["if-no-files-found"], "error")
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.fixture = {}
        for i, name in enumerate(self.tables):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            self.fixture[p] = f"field\tvalue\nrow\t{i}\n".encode() * 128
            p.write_bytes(self.fixture[p])

    def pack(self, deadline):
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-c", self.packer["run"]],
            cwd=self.root,
            capture_output=True,
            timeout=15,
            check=False,
            env={"EN07_RECEIVING_EVAL_DEADLINE": str(deadline), "PATH": os.environ["PATH"]},
        )

    def test_upload_excludes_exactly_one_version_of_each_table(self):
        members = self.upload["with"]["path"].splitlines()
        self.assertIn("$" + "{{ steps.receiving-summary.outputs.bounds_path }}", members)
        self.assertIn("$" + "{{ steps.receiving-summary.outputs.derived_path }}", members)
        exclusions = [
            "$"
            + "{{ steps.packed_tables.outcome == 'success' && '!"
            + name
            + "' || '!"
            + name
            + ".xz' }}"
            for name in self.tables
        ]
        self.assertEqual([s for s in members if "!" in s], exclusions)

    def test_all_tables_round_trip_before_upload(self):
        result = self.pack(9_999_999_999)
        self.assertEqual(result.returncode, 0, result.stderr)
        for p, original in self.fixture.items():
            self.assertEqual(p.read_bytes(), original)
            self.assertEqual(lzma.decompress(p.with_suffix(".tsv.xz").read_bytes()), original)

    def test_short_clock_and_partial_copy_keep_original_evidence(self):
        self.assertNotEqual(self.pack(0).returncode, 0)
        self.assertFalse(list(self.root.rglob("*.xz")))
        occupied = self.root / (self.tables[1] + ".xz")
        occupied.write_bytes(b"prior")
        self.assertNotEqual(self.pack(9_999_999_999).returncode, 0)
        self.assertTrue((self.root / (self.tables[0] + ".xz")).is_file())
        self.assertEqual(occupied.read_bytes(), b"prior")
        for p, original in self.fixture.items():
            self.assertEqual(p.read_bytes(), original)
