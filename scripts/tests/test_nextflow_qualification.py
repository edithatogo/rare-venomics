"""Exercise the Nextflow receiver without installing it or reading any dataset."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nextflow_qualification as nf

SHA = "a" * 40
FRESH = "COMPLETED\t0"
HIT = "CACHED\t0"
# Simulated observations are independent of the receiver's expected matrix.
TRIALS = {
    "cold": (FRESH, FRESH, FRESH),
    "warm": (HIT, HIT, FRESH),
    "held": (HIT, "FAILED\t42", None),
    "stale": (HIT, "FAILED\t43", None),
    "mismatch": (HIT, FRESH, "FAILED\t44"),
    "restart": (HIT, HIT, FRESH),
}


def sample(name):
    return {
        "scope": f"synthetic_{name}_only",
        "source_revision": SHA,
        "tables": {
            name: {"sha256": "1" * 64, "rows": rows}
            for name, rows in zip(
                ("features", "sample_metadata", "feature_entity_map"),
                (2, 2, 3) if name == "methylation" else (4, 2, 4),
                strict=True,
            )
        },
        "joined_rows": 2 if name == "methylation" else 4,
        "scientific_admission": False,
        "remote_read_verified": False,
        "publication" if name == "methylation" else "publication_verified": False,
        "pyarrow": "26.0.1",
        "duckdb": "2.0.1",
    }


def trace(trial):
    lines = ["process\ttag\tstatus\texit\thash\tduration\trealtime\tpeak_rss"]
    for idx, ((task, tag), state) in enumerate(
        zip(
            [
                ("QUALIFY_TABLES", "methylation"),
                ("QUALIFY_TABLES", "glycomics"),
                ("RECONCILE", "-"),
            ],
            TRIALS[trial],
            strict=True,
        )
    ):
        if state:
            suffix = "00"
            if tag == "glycomics":
                suffix = {"held": "01", "stale": "02", "mismatch": "03", "restart": "03"}.get(
                    trial, "00"
                )
            lines.append(f"{task}\t{tag}\t{state}\t0{idx}/face{suffix}\t110\t100\t1024")
    return "\n".join(lines) + "\n"


class Qualification(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.out = self.work / "evidence"
        self.out.mkdir()
        self.reference = {"a.json": b"one\n", "checks.sha256": b"test\n"}
        self.calls = []

    def test_workflow_pin_and_runtime_update_review(self):
        workflow = nf.ROOT / ".github/workflows/nextflow-qualification.yml"
        steps = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)["jobs"]["nextflow"]["steps"]
        [installer] = [s for s in steps if s.get("uses", "").startswith("astral-sh/setup-uv@")]
        self.assertEqual(installer["with"]["version"], "0.13.15")
        rules = json.loads((nf.ROOT / "renovate.json").read_bytes())["packageRules"]
        runtime, *later = rules
        self.assertIs(runtime.pop("dependencyDashboardApproval"), True)
        self.assertIs(runtime.pop("automerge"), False)
        self.assertEqual(
            {key: value for key, value in runtime.items() if key != "description"},
            {
                "matchManagers": ["github-actions"],
                "matchDepTypes": ["uses-with"],
                "matchPackageNames": ["astral-sh/uv"],
                "groupName": "pinned workflow uv runtime",
            },
        )
        self.assert_review_retained(later, runtime)

    def assert_review_retained(self, later, selectors):
        # Renovate merges matching rules in order. Only disjoint literal
        # selectors prove that a later exception cannot override a review.
        protected = {k: v for k, v in selectors.items() if k.startswith("match")}
        if "matchFileNames" not in protected and protected.get("matchManagers") == [
            "github-actions"
        ]:
            protected["matchFileNames"] = {
                p.relative_to(nf.ROOT).as_posix()
                for folder in ("workflows", "actions")
                for p in (nf.ROOT / ".github" / folder).rglob("*.y*ml")
            }

        def disjoint(names, expected):
            # Renovate globs ignore case and collapse repeated path separators.
            return (
                bool(names)
                and all(
                    re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*", n, re.ASCII) for n in (*names, *expected)
                )
                and {e.casefold() for e in expected}.isdisjoint(n.casefold() for n in names)
            )

        self.assertFalse(disjoint(["ASTRAL-SH/UV"], {"astral-sh/uv"}))
        self.assertFalse(disjoint(["astral-sh//uv"], {"astral-sh/uv"}))
        self.assertTrue(disjoint(["astral-sh/setup-uv"], {"astral-sh/uv"}))
        self.assertFalse(
            disjoint(["tools/triage-routing/sub/requirements.txt"], {"tools/triage-routing/**"})
        )
        for rule in later:
            for field, expected in protected.items():
                names = rule.get(field, [])
                if disjoint(names, expected):
                    break
            else:
                for update in ("major", "minor", "patch", "pin", "digest", "pinDigest"):
                    effective = {**rule, **rule.get(update, {})}
                    self.assertIs(effective.get("dependencyDashboardApproval", True), True, rule)
                    self.assertIs(effective.get("automerge", False), False, rule)

    def test_review_retention_rejects_overrides_of_project_and_directory_rules(self):
        for scope, path in (
            ({"matchDepTypes": ["requires-python"]}, "tools/document-intake/pyproject.toml"),
            (
                {"matchFileNames": ["tools/triage-routing/**"]},
                "tools/triage-routing/sub/requirements.txt",
            ),
        ):
            with self.subTest(path=path), self.assertRaises(AssertionError):
                self.assert_review_retained(
                    [{"matchFileNames": [path], "dependencyDashboardApproval": False}], scope
                )

    def test_review_the_interpreter_and_locked_inputs_before_updates(self):
        rules = json.loads((nf.ROOT / "renovate.json").read_bytes())["packageRules"]
        # A workspace member can update the shared Cargo.lock. Cover both
        # lockfile matches and dashboard entries that only name a manifest.
        cargo = "tools/sesame-rs"
        workspace = tomllib.loads((nf.ROOT / cargo / "Cargo.toml").read_text())["workspace"]
        expected = {
            "pinned workflow python versions": {
                "matchManagers": ["github-actions"],
                "matchFileNames": [
                    ".github/workflows/a05-fuzz-and-mutation.yml",
                    ".github/workflows/a07-gliner-shadow.yml",
                    ".github/workflows/a07-operational-telemetry.yml",
                    ".github/workflows/advisory-triage.yml",
                    ".github/workflows/colab-qualification-preflight.yml",
                    ".github/workflows/dense-retrieval.yml",
                    ".github/workflows/document-intake-qualification.yml",
                ],
            },
            "pinned requires-python constraints": {"matchDepTypes": ["requires-python"]},
            "python 3.12-bound tool dependencies": {
                "matchFileNames": [
                    "tools/document-intake/**",
                    "tools/triage-routing/**",
                    "tools/assurance-fair/howfairis-compat/**",
                ],
            },
            "pinned workflow Python runtime": {
                "matchManagers": ["github-actions"],
                "matchDepTypes": ["uses-with"],
                "matchPackageNames": ["actions/python-versions"],
            },
            "recorded storage environment": {
                "matchFileNames": [
                    "research/qualification/storage-evolution-2026-12-18/requirements-observed.txt",
                ],
            },
            "FAIR derivative runtime": {
                "matchFileNames": [
                    "tools/assurance-fair/howfairis-compat/source-overlay/setup.py",
                    "tools/assurance-fair/requirements.txt",
                ],
            },
            "locked CPU projects": {
                "matchFileNames": [
                    "tools/document-intake/pyproject.toml",
                    "tools/document-intake/uv.lock",
                    "tools/triage-routing/pyproject.toml",
                    "tools/triage-routing/uv.lock",
                ],
            },
            "GLiNER CPU runtime": {
                "matchFileNames": ["tools/triage-gliner/requirements.txt"],
            },
            "reviewed publisher environment": {
                "matchFileNames": ["tools/hf-release/pyproject.toml", "tools/hf-release/uv.lock"],
            },
            "reviewed detection runtime": {
                "matchFileNames": [
                    f"{cargo}/Cargo.toml",
                    f"{cargo}/Cargo.lock",
                    *(f"{cargo}/{m}/Cargo.toml" for m in sorted(workspace["members"])),
                ],
            },
        }
        for group, selectors in expected.items():
            with self.subTest(group=group):
                [rule] = [r for r in rules if r.get("groupName") == group]
                self.assert_review_retained(rules[rules.index(rule) + 1 :], selectors)
                self.assertIs(rule["dependencyDashboardApproval"], True)
                self.assertIs(rule["automerge"], False)
                self.assertEqual(
                    {k: v for k, v in rule.items() if k not in {"groupName", "description"}},
                    {**selectors, "dependencyDashboardApproval": True, "automerge": False},
                )
        groups = [rule.get("groupName") for rule in rules]
        # A frozen workflow keeps its existing review group when both rules match.
        self.assertLess(
            groups.index("pinned workflow Python runtime"),
            groups.index("frozen work-package bound workflows"),
        )

    def test_setup_checks_uv_before_creating_the_runtime_or_downloading(self):
        setup = nf.PROJECT / "setup.sh"
        # Stop at the first fetch on valid input. No actual installer or network.
        stub = """
            uname() { printf 'Linux x86_64\\n'; }
            uv() {
                [[ "$*" == --version ]] || return 85
                printf '%s\\n' "$REPORTED"
                return "$UV_STATUS"
            }
            curl() { return 73; }
            source "$0"
        """
        for index, (reported, status, accepted) in enumerate(
            [
                ("uv 0.13.15", 0, True),
                ("uv 0.13.15 (fixture)", 0, True),
                ("uv 0.13.15", 1, False),
                ("uv 0.14.0", 0, False),
                ("uv 0.13.150", 0, False),
                ("", 0, False),
            ]
        ):
            with self.subTest(reported=reported, status=status):
                prefix = self.work / str(index)
                result = subprocess.run(
                    ["bash", "-c", stub, setup, prefix],
                    env={
                        "PATH": os.environ["PATH"],
                        "REPORTED": reported,
                        "UV_STATUS": str(status),
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=10,
                )
                self.assertEqual(result.returncode, 73 if accepted else 1)
                self.assertEqual(prefix.exists(), accepted)
                if not accepted:
                    self.assertIn("Nextflow setup requires uv 0.13.15", result.stderr)
                    self.assertIn("nextflow-qualification.yml", result.stderr)

    def test_trace_requires_every_task_and_exact_failure(self):
        for name, state in TRIALS.items():
            with self.subTest(name=name):
                raw = trace(name)
                path = self.work / "trace.tsv"
                path.write_text(raw)
                code = int("FAILED" in raw)
                nf.check_trace(path, name, code)
                for bad, rc in (
                    (raw, 1 - code),
                    (raw.replace("hash", "status"), code),
                    (raw.replace("00/face00", ""), code),
                    (raw.replace("\t100\t", "\tNaN\t"), code),
                    (raw.replace("peak_rss", ""), code),
                    (raw.replace("1024", "1024\twrong"), code),
                    (raw.replace("methylation", "unknown"), code),
                    (raw.replace("glycomics", "methylation"), code),
                    ("\n".join(raw.splitlines()[:-1]), code),
                    (raw + raw.splitlines()[1] + "\n", code),
                    (raw.replace(state[1], "FAILED\t9"), code),
                ):
                    path.write_text(bad)
                    with self.assertRaises(ValueError):
                        nf.check_trace(path, name, rc)

    def test_output_set_and_content_are_exact_even_on_resume(self):
        directory = self.work / "result"
        nf.check_outputs(directory, None)
        verified = directory / "verified"
        verified.mkdir(parents=True)
        for name, data in self.reference.items():
            (verified / name).write_bytes(data)
        nf.check_outputs(directory, self.reference)
        with self.assertRaises(ValueError):
            nf.check_outputs(directory, None)
        for change in ("missing", "extra", "wrong", "symlink"):
            with self.subTest(change=change):
                p = verified / "a.json"
                p.unlink()
                if change == "extra":
                    p.write_bytes(b"one\n")
                    (verified / "extra").touch()
                if change == "wrong":
                    p.write_bytes(b"two\n")
                if change == "symlink":
                    (self.work / "linked").write_bytes(b"one\n")
                    p.symlink_to(self.work / "linked")
                with self.assertRaises(ValueError):
                    nf.check_outputs(directory, self.reference)
                p.unlink(missing_ok=True)
                (verified / "extra").unlink(missing_ok=True)
                p.write_bytes(b"one\n")

    def test_only_the_two_frozen_synthetic_contracts(self):
        for name in ("methylation", "glycomics"):
            row = sample(name)
            nf.check_native(name, row, SHA)
            for key in row:
                if key == "source_revision" and name == "methylation":
                    continue
                with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                    nf.check_native(name, {**row, key: None}, SHA)

    def test_incomplete_or_malformed_table_receipt(self):
        for key, value in [("rows", 1), ("rows", 2.0), ("sha256", "missing")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                row = sample("methylation")
                row["tables"]["sample_metadata"][key] = value
                nf.check_native("methylation", row, SHA)

    def test_isolated_runtime(self):
        good = ("version 26.10.9 build 15737", "Temurin-21.0.13.1+2", "3.15.2", "true")
        for name in ("nextflow", "jre.tar.gz"):
            (self.work / name).write_bytes(b"sample")
        for idx in range(5):
            args = list(good)
            if idx < 4:
                args[idx] = "wrong"
            with (
                patch.dict(
                    os.environ, {"JAVA_HOME": str(self.work / "jre"), "NXF_OFFLINE": args[3]}
                ),
                patch.object(subprocess, "check_output", side_effect=args[:2]),
                patch.object(nf.platform, "python_version", return_value=args[2]),
            ):
                if idx < 4:
                    with self.assertRaises(ValueError):
                        nf.runtime()
                else:
                    result = nf.runtime()
                    self.assertEqual(result["sha256"]["nextflow"], nf.digest(b"sample"))
                    self.assertEqual(result["java"], good[1])

    def test_waited_child_counter_units(self):
        start = SimpleNamespace(
            ru_utime=4.25, ru_stime=1.0, ru_inblock=12, ru_oublock=15, ru_maxrss=17000
        )
        end = SimpleNamespace(
            ru_utime=4.625, ru_stime=1.125, ru_inblock=19, ru_oublock=44, ru_maxrss=31000
        )
        with (
            patch.object(nf.resource, "getrusage", side_effect=[start, end]),
            patch.object(nf.time, "monotonic_ns", side_effect=[1_000_000_000, 1_851_234_567]),
        ):
            row = nf.measure([sys.executable, "-c", "pass"], self.work)
        self.assertEqual(row["exit"], 0)
        self.assertEqual(row["wall_ms"], 851)
        self.assertEqual(row["child_cpu_ms"], 500)
        self.assertEqual(row["child_high_water_kib_to_date"], 31000)
        counts = row["process"]["waited"]
        self.assertEqual(counts["user_cpu_seconds"], 0.375)
        self.assertEqual(counts["system_cpu_seconds"], 0.125)
        self.assertEqual(counts["filesystem_input_operations"], 7)
        self.assertEqual(counts["filesystem_output_operations"], 29)
        self.assertEqual(counts["children_lifetime_max_rss_kib_linux"], 31000)

    def test_child_resource_scope_and_units(self):
        report = nf.measure([sys.executable, "-c", "raise SystemExit(3)"], self.work)
        row = report["process"]
        self.assertEqual(row["driver_pid"], os.getpid())
        self.assertGreater(row["child_pid"], 0)
        self.assertNotEqual(row["driver_pid"], row["child_pid"])
        self.assertEqual(report["exit"], 3)
        self.assertEqual(report["wall_ms"], round(row["elapsed_ns"] / 1_000_000))
        self.assertIs(row["waited"]["instrumented"], False)
        self.assertIs(row["waited"]["performance_acceptance"], False)
        self.assertEqual(
            row["waited"]["scope"],
            "Serial waited-child counters. RSS is a lifetime high-water mark in KiB.",
        )
        for k in (
            "user_cpu_seconds",
            "system_cpu_seconds",
            "filesystem_input_operations",
            "filesystem_output_operations",
        ):
            self.assertEqual(row["after"][k] - row["before"][k], row["waited"][k])
        total = row["waited"]["user_cpu_seconds"] + row["waited"]["system_cpu_seconds"]
        self.assertEqual(report["child_cpu_ms"], round(1000 * total))
        self.assertEqual(
            row["after"]["lifetime_max_rss_kib_linux"], report["child_high_water_kib_to_date"]
        )

    def test_child_peak_is_cumulative_with_zero_increments(self):
        usage = nf.resource.getrusage(nf.resource.RUSAGE_CHILDREN)
        with patch.object(nf.resource, "getrusage", return_value=usage):
            row = nf.measure([sys.executable, "-c", "pass"], self.work)
        self.assertEqual(row["child_cpu_ms"], 0)
        self.assertEqual(row["child_high_water_kib_to_date"], usage.ru_maxrss)
        self.assertEqual(
            row["process"]["waited"]["children_lifetime_max_rss_kib_linux"], usage.ru_maxrss
        )

    def test_invalid_resource_window_prevents_success_and_output(self):
        sample = dict(ru_utime=0.125, ru_stime=1.25, ru_inblock=1, ru_oublock=2, ru_maxrss=300)
        for key, value in (
            ("ru_stime", float("nan")),
            ("ru_utime", float("inf")),
            ("ru_utime", 0.0625),
            ("ru_inblock", True),
            ("ru_oublock", -1),
            ("ru_maxrss", 299),
        ):
            pair = [SimpleNamespace(**sample), SimpleNamespace(**{**sample, key: value})]
            with (
                self.subTest(field=key, value=value),
                patch.object(nf.resource, "getrusage", side_effect=pair),
            ):
                target = self.work / "output"
                result = nf.measure([sys.executable, "-c", "print(23)"], self.work, target)
                self.assertEqual(result["exit"], 0)
                self.assertEqual(result["measurement_error"], "invalid_process_window")
                self.assertNotIn("process", result)
                self.assertNotIn("child_cpu_ms", result)
                self.assertFalse(target.exists())

    def test_missing_counters_do_not_become_a_zero_measurement(self):
        target = self.work / "incomplete"
        with patch.object(nf.resource, "getrusage", return_value=None):
            result = nf.measure([sys.executable, "-c", "print(23)"], self.work, target)
        self.assertEqual(result["exit"], 0)
        self.assertEqual(result["measurement_error"], "missing_child_counters")
        self.assertNotIn("child_cpu_ms", result)
        self.assertNotIn("process", result)
        self.assertFalse(target.exists())

    def test_unavailable_counters_preserve_the_failed_child_exit(self):
        for timing in ("before", "after"):
            usage = nf.resource.getrusage(nf.resource.RUSAGE_CHILDREN)
            error = OSError("private detail")
            pair = [usage, error] if timing == "after" else [error, usage]
            with (
                self.subTest(timing=timing),
                patch.object(nf.resource, "getrusage", side_effect=pair),
            ):
                result = nf.measure([sys.executable, "-c", "raise SystemExit(17)"], self.work)
                self.assertEqual(result["exit"], 17)
                self.assertEqual(result["measurement_error"], "missing_child_counters")
                self.assertNotIn("private detail", json.dumps(result))
                self.assertNotIn("child_cpu_ms", result)

    def test_interruption_reaps_the_direct_child_and_propagates(self):
        with (
            patch.object(subprocess.Popen, "communicate", side_effect=KeyboardInterrupt),
            patch.object(os, "killpg", wraps=os.killpg) as kill,
            self.assertRaises(KeyboardInterrupt),
        ):
            nf.measure([sys.executable, "-c", "import time; time.sleep(2)"], self.work)
        kill.assert_called_once()
        pid, _ = kill.call_args.args
        self.assertNotEqual(pid, os.getpgrp())
        with self.assertRaises(ChildProcessError):
            os.waitpid(pid, os.WNOHANG)

    def test_driver_and_clock_cannot_change(self):
        for source, pair in [
            ("getpid", [81, 82]),
            ("getpid", [0, 0]),
            ("monotonic_ns", [300, 299]),
            ("monotonic_ns", [0, 0]),
        ]:
            with (
                self.subTest(source=source, pair=pair),
                patch.object(nf.os if source == "getpid" else nf.time, source, side_effect=pair),
            ):
                result = nf.measure([sys.executable, "-c", "pass"], self.work)
                self.assertEqual(result["exit"], 0)
                self.assertEqual(result["measurement_error"], "invalid_process_window")
                self.assertNotIn("process", result)

    def test_invalid_measurements_stay_visible_on_both_paths(self):
        for role in ("native", "trials"):

            def reject(command, work, output=None, role=role):
                if role == "trials" and output:
                    return self.simulated(command, work, output)
                return {"exit": 0, "measurement_error": "invalid_process_window"}

            with self.subTest(scope=role), tempfile.TemporaryDirectory() as location:
                work = Path(location)
                out = work / "evidence"
                out.mkdir()
                with patch.object(nf, "measure", side_effect=reject), self.assertRaises(ValueError):
                    nf.qualify(work, out, {"source_revision": SHA})
                result = json.loads((out / "report.json").read_text())
                self.assertEqual(result["status"], "failed")
                [attempt] = result[role].values()
                self.assertEqual(attempt["measurement_error"], "invalid_process_window")
                self.assertEqual(attempt["exit"], 0)
                self.assertFalse((out / "verified").exists())

    def test_measured_timeout_reaps_the_child_without_retaining_its_output(self):
        target = self.work / "partial"
        cmd = [sys.executable, "-c", "import signal; print('private detail'); signal.pause()"]
        with patch.object(nf, "TIMEOUT_SECONDS", 0.05):
            attempt = nf.measure(cmd, self.work, target)
        self.assertEqual(attempt["error_type"], "TimeoutExpired")
        self.assertIsNone(attempt["exit"])
        self.assertFalse(target.exists())
        self.assertNotIn("private detail", json.dumps(attempt))
        with self.assertRaises(ChildProcessError):
            os.waitpid(attempt["process"]["child_pid"], os.WNOHANG)

    def test_shared_measurement_code_triggers_both_events(self):
        workflow = nf.ROOT / ".github/workflows/nextflow-qualification.yml"
        events = yaml.load(workflow.read_text(), Loader=yaml.BaseLoader)["on"]
        for name in ("push", "pull_request"):
            self.assertIn("scripts/performance_profile.py", events[name]["paths"])

    def test_measure_captures_only_successful_output(self):
        target = self.work / "out"
        nf.measure([sys.executable, "-c", "print(23)"], self.work, target)
        self.assertEqual(target.read_text(), "23\n")

    def test_measure_records_nonzero_attempt(self):
        m = nf.measure([sys.executable, "-c", "raise SystemExit(23)"], self.work)
        self.assertEqual(m["exit"], 23)
        self.assertGreater(m["wall_ms"], 0)

    def simulated(self, cmd, work, output=None):
        self.calls.append(cmd)
        if output is not None:
            key = "glycomics" if "glycomics" in cmd[-1] else "methylation"
            output.write_text(json.dumps(sample(key)))
            return {"exit": 0, "wall_ms": 1}
        path = Path(cmd[cmd.index("-with-trace") + 1])
        name = path.stem
        self.assertEqual("-resume" in cmd, name != "cold")
        self.assertIn("-offline", cmd)
        path.write_text(trace(name))
        gate = (work / "glycomics.sha256").read_text()
        baseline = (work / "reference.sha256").read_bytes()
        if name == "cold":
            self.gate, self.baseline = gate, baseline
        self.assertEqual("HELD" in gate, name == "held")
        self.assertEqual("0" * 64 in gate, name == "stale")
        self.assertEqual(baseline != self.baseline, name == "mismatch")
        if name in ("mismatch", "restart"):
            self.assertNotEqual(gate, self.gate)
            self.assertEqual(len(gate), len(self.gate))
        if "FAILED" in trace(name):
            return {"exit": 1, "wall_ms": 5}
        destination = Path(cmd[cmd.index("-output-dir") + 1]) / "verified"
        destination.mkdir(parents=True)
        for line in baseline.decode().splitlines():
            _, filename = line.split("  ")
            (destination / filename).write_bytes((self.out / "native" / filename).read_bytes())
        (destination / "checks.sha256").write_bytes(baseline)
        return {"exit": 0, "wall_ms": 5}

    def measured_trials(self, fault=None):
        # Keep the invented outputs and traces, but exercise real serial waits.
        real = nf.measure
        pids = []

        def run(cmd, work, output=None):
            status = self.simulated(cmd, work, output)["exit"]
            result = real([sys.executable, "-c", f"raise SystemExit({status})"], work)
            self.assertEqual(status, result["exit"])
            process = result["process"]
            pids.append(process["child_pid"])
            if len(pids) == 8:
                if fault == "missing":
                    result.pop("process")
                elif fault == "driver":
                    process["driver_pid"] += 1
                elif fault == "child":
                    process["child_pid"] = pids[0]
                elif fault == "gap":
                    process["before"]["filesystem_output_operations"] += 1
            return result

        return run

    def test_discontinuous_attempts_never_verify(self):
        for fault in ("missing", "driver", "child", "gap"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as temp:
                work = Path(temp)
                self.out = work / "evidence"
                self.out.mkdir()
                with (
                    patch.object(nf, "measure", side_effect=self.measured_trials(fault)),
                    self.assertRaisesRegex(ValueError, "serial process"),
                ):
                    nf.qualify(work, self.out, {"source_revision": SHA})
                report = json.loads((self.out / "report.json").read_text())
                self.assertEqual(report["status"], "failed")
                self.assertEqual(len(report["native"]), 2)
                self.assertEqual(len(report["trials"]), 6)
                self.assertEqual(
                    report["trials"]["restart"]["measurement_error"],
                    "inconsistent_process_sequence",
                )
                self.assertFalse((self.out / "verified").exists())

    def test_whole_experiment(self):
        with patch.object(nf, "measure", side_effect=self.measured_trials()):
            nf.qualify(self.work, self.out, {"source_revision": SHA})
        self.assertEqual(len(self.calls), 8)
        outcome = json.loads((self.out / "report.json").read_text())
        self.assertEqual(outcome["status"], "verified")
        self.assertFalse(outcome["scientific_admission"])
        self.assertEqual(set(outcome["trials"]), set(TRIALS))
        self.assertEqual(outcome["trials"]["stale"]["exit"], 1)
        self.assertEqual((self.out / "verified" / "checks.sha256").read_bytes(), self.baseline)

    def test_bad_native_exit_is_retained_before_attempting_nextflow(self):
        with patch.object(nf, "measure", return_value={"exit": 1}) as run:
            with self.assertRaises(ValueError):
                nf.qualify(self.work, self.out, {"source_revision": SHA})
        run.assert_called_once()
        self.assertEqual(json.loads((self.out / "report.json").read_text())["status"], "failed")
        self.assertFalse((self.out / "verified").exists())

    def test_broken_cache_lineage_rejects_the_run(self):
        for name, old, new in [
            ("warm", "00/face00", "00/123456"),
            ("mismatch", "01/face03", "01/face00"),
            ("restart", "01/face03", "01/face02"),
        ]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                work = Path(temp)
                out = work / "evidence"
                out.mkdir()
                self.out = out

                def tamper(trial, original=trace, name=name, old=old, new=new):
                    text = original(trial)
                    return text.replace(old, new) if name == trial else text

                with (
                    patch.object(nf, "measure", side_effect=self.simulated),
                    patch(__name__ + ".trace", side_effect=tamper),
                    self.assertRaisesRegex(ValueError, "cache"),
                ):
                    nf.qualify(work, out, {"source_revision": SHA})
                self.assertEqual(json.loads((out / "report.json").read_text())["status"], "failed")

    def test_launch_errors_keep_bounded_evidence(self):
        for exc in [OSError("private detail"), FileNotFoundError("private detail")]:
            with self.subTest(error=type(exc).__name__), tempfile.TemporaryDirectory() as temp:
                work = Path(temp)
                out = work / "evidence"
                out.mkdir()
                with (
                    patch.object(subprocess, "Popen", side_effect=exc),
                    self.assertRaises(ValueError),
                ):
                    nf.qualify(work, out, {"source_revision": SHA})
                text = (out / "report.json").read_text()
                self.assertNotIn("private detail", text)
                row = json.loads(text)["native"]["methylation"]
                self.assertIsNone(row["exit"])
                self.assertIn("wall_ms", row)
                self.assertEqual(row["error_type"], type(exc).__name__)

    def test_nextflow_timeout_keeps_its_controls(self):
        real = nf.measure

        def interrupt(cmd, work, output=None):
            if output is not None:
                return self.simulated(cmd, work, output)
            with patch.object(nf, "TIMEOUT_SECONDS", 0.05):
                return real([sys.executable, "-c", "import signal; signal.pause()"], work)

        with patch.object(nf, "measure", side_effect=interrupt), self.assertRaises(ValueError):
            nf.qualify(self.work, self.out, {"source_revision": SHA})
        record = json.loads((self.out / "report.json").read_text())
        self.assertEqual(record["trials"]["cold"]["error_type"], "TimeoutExpired")
        self.assertIn("control_sha256", record["trials"]["cold"])
        self.assertEqual(record["status"], "failed")

    def test_hosted_identity(self):
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=nf.ROOT, text=True).strip()
        event = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_SHA": sha,
            "GITHUB_RUN_ID": "31",
            "GITHUB_RUN_ATTEMPT": "2",
        }
        with patch.dict(os.environ, event):
            with patch.object(nf, "runtime", return_value={"nextflow": "test"}):
                identity = nf.identity()
            self.assertEqual(identity["source_revision"], sha)
            self.assertIn("scripts/performance_profile.py", identity["inputs"])
            self.assertEqual(identity["run_id"], 31)
            self.assertEqual(identity["run_attempt"], 2)
            for key, value in {
                "GITHUB_ACTIONS": "false",
                "GITHUB_SHA": "0" * 40,
                "GITHUB_RUN_ID": "0",
                "GITHUB_RUN_ATTEMPT": "-1",
            }.items():
                with patch.dict(os.environ, {key: value}), self.assertRaises(ValueError):
                    nf.identity()

    def test_workflow_separates_qualification_from_publication(self):
        text = (nf.ROOT / ".github/workflows/nextflow-qualification.yml").read_text()
        for term in [
            "contents: read",
            "persist-credentials: false",
            "-offline",
            "NXF_OFFLINE",
            "timeout-minutes:",
            "github.event.pull_request.head.repo.id",
            "github.sha",
            "github.run_attempt",
            "if-no-files-found: error",
        ]:
            self.assertIn(term, text)
        for term in [
            "id-token",
            "secrets.",
            "HF_TOKEN",
            "schedule:",
            "pull_request_target",
            "actions/cache",
            "continue-on-error",
            "--upload",
            "--fetch-sources",
        ]:
            self.assertNotIn(term, text)
        for line in text.splitlines():
            if "uses:" in line:
                self.assertRegex(line, r"@[a-f0-9]{40}\b")
