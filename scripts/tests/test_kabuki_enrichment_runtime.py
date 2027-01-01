"""Invented software files qualify the public runtime probe's receiving boundary."""

import contextlib
import copy
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kabuki_hosted_runtime as probe

REPOSITORY = Path(__file__).resolve().parents[2]
IMAGE = (
    "bioconductor/bioconductor_docker@sha256:"
    "67ab741591c5cd068f8993ca5f0371794c300da9cc5e0b3b2c1c90c9058e4c6f"
)
OUTPUT = "artifacts/verification/kabuki-native-runtime"


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")


def table(columns, rows):
    return "\n".join("\t".join(map(str, row)) for row in (columns, *rows)) + "\n"


class HostedNativeRuntime(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.output = self.root / OUTPUT
        self.software = self.root / "invented-software"
        self.software.mkdir()
        self.empirical = probe.empirical
        for name in (
            self.empirical.CONTRACT,
            self.empirical.PROTOCOL,
            self.empirical.inputs.CONTRACT_FILE,
            self.empirical.inputs.PROTOCOL_FILE,
        ):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((REPOSITORY / name).read_bytes())
        self.contract = json.loads((self.root / self.empirical.CONTRACT).read_text())
        self.inventory = []
        self.installed = []
        for package, version in self.contract["packages"].items():
            members = [("description", "DESCRIPTION")]
            if package == "IlluminaHumanMethylation450kanno.ilmn12.hg19":
                members += [
                    ("annotation_data", f"data/{name}")
                    for name in ("datalist", "Rdata.rdb", "Rdata.rds", "Rdata.rdx")
                ]
            if package in {"GO.db", "org.Hs.eg.db"}:
                database = "GO.sqlite" if package == "GO.db" else "org.Hs.eg.sqlite"
                members.append(("annotation_database", f"extdata/{database}"))
            for role, relative in members:
                path = self.software / package / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    f"Package: {package}\nVersion: {version}\nBuilt: invented original build\n"
                    f"Role: {role}/{relative}\n",
                    encoding="utf-8",
                )
                identity = pin(path)
                self.installed.append(path)
                self.inventory.append(
                    {
                        "package": package,
                        "version": version,
                        "role": role,
                        "relative_path": relative,
                        "size_bytes": str(identity["bytes"]),
                        "sha256": identity["sha256"],
                    }
                )
        self.functions = {
            f"native-function-{name}.R": f"invented function {name}\n".encode()
            for name in (
                "getMappedEntrezIDs",
                "getFlatAnnotation",
                "estimatePWF",
                "tricubeMovingAverage",
                "gometh",
                "gsameth",
                "pWNCHypergeo",
                "dWNCHypergeo",
            )
        }
        inventory_text = table(
            self.empirical.INVENTORY_COLUMNS,
            [[row[key] for key in self.empirical.INVENTORY_COLUMNS] for row in self.inventory],
        )
        companion = {
            "later_source_closure": {
                "received_metadata": [
                    {
                        "path": "reference-qualification/meth-enrichment/native-installed-inputs.tsv",
                        "raw_utf8": inventory_text,
                        "size_bytes": len(inventory_text.encode()),
                        "sha256": hashlib.sha256(inventory_text.encode()).hexdigest(),
                    }
                ]
            },
            "original_byte_linkage": {
                "required_original_members": [
                    {
                        "path": f"reference-qualification/meth-enrichment/{name}",
                        "original_size_bytes": len(raw),
                        "original_sha256": hashlib.sha256(raw).hexdigest(),
                        "byte_identical": True,
                    }
                    for name, raw in self.functions.items()
                ]
            },
        }
        write_json(self.root / self.empirical.COMPANION, companion)
        self.contract["reference_companion"]["sha256"] = pin(self.root / self.empirical.COMPANION)[
            "sha256"
        ]
        write_json(self.root / self.empirical.CONTRACT, self.contract)
        self.executables = {name: self.software / "bin" / name for name in ("Rscript", "ldd")}
        self.libraries = [
            {"name": name, "path": str(self.software / "lib" / f"{name}.so")}
            for name in ("BiasedUrn", "limma", "libR", "stats")
        ]
        self.dependencies = [self.software / "lib/libc.so.6", self.software / "lib/ld-linux.so.2"]
        for path in (
            *self.executables.values(),
            *(Path(row["path"]) for row in self.libraries),
            *self.dependencies,
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(f"invented software bytes: {path.name}\n".encode())
        self.reported_paths = [str(path) for path in self.installed]
        self.ldd_text = None
        self.library_ldd_text = None
        self.loader_path = str(self.software / "lib")
        self.require_loader_context = False
        self.process_error = None
        self.native_capacity_failure = False
        self.after_preflight = None
        self.after_ldd = None
        self.commands = []
        self.child_environments = []
        self.parent_environments = []
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "GITHUB_ACTIONS": "true",
                    "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
                    "GITHUB_REPOSITORY_ID": "1467227964",
                    "GITHUB_EVENT_NAME": "pull_request",
                    "GITHUB_SHA": "a" * 40,
                    "GITHUB_RUN_ID": "123",
                    "GITHUB_RUN_ATTEMPT": "1",
                    "RUNNER_ENVIRONMENT": "github-hosted",
                    "RUNNER_OS": "Linux",
                    "RUNNER_ARCH": "X64",
                },
                clear=True,
            )
        )
        self.enterContext(patch.object(probe, "ROOT", self.root))
        self.enterContext(patch.object(probe.shutil, "which", side_effect=self.which))
        self.process = self.enterContext(
            patch.object(self.empirical, "run_private", side_effect=self.software_process)
        )
        self.private_receiver = self.enterContext(
            patch.object(
                self.empirical.inputs, "run", side_effect=AssertionError("private receiver called")
            )
        )
        self.archive = self.enterContext(
            patch.object(
                self.empirical.inputs,
                "archive_url",
                side_effect=AssertionError("archive access called"),
            )
        )
        self.download = self.enterContext(
            patch.object(
                self.empirical.inputs.acquisition,
                "download",
                side_effect=AssertionError("software probe attempted a download"),
            )
        )

    def which(self, name):
        path = self.executables.get(name)
        return str(path) if path else None

    def library_count(self, count):
        for index in range(len(self.libraries), count):
            name = f"invented{index:03d}"
            path = self.software / "lib" / f"{name}.so"
            path.write_bytes(f"invented software bytes: {name}\n".encode())
            self.libraries.append({"name": name, "path": str(path)})

    def directory_at_length(self, length):
        # Keep byte and character counts different even under an ASCII TMPDIR.
        path = self.software / "é"
        path.mkdir(exist_ok=True)
        while len(str(path).encode("utf-8")) < length:
            remaining = length - len(str(path).encode("utf-8"))
            size = min(128, remaining - 1)
            if remaining - size - 1 == 1:
                size -= 1
            self.assertGreater(size, 0)
            path /= "d" * size
            path.mkdir(exist_ok=True)
        self.assertEqual(len(str(path).encode("utf-8")), length)
        return path

    def software_process(self, command, folder, label, seconds, **kwargs):
        self.assertGreater(seconds, 0)
        self.assertLessEqual(seconds, 180)
        self.assertEqual(folder, self.output)
        self.commands.append(command)
        self.child_environments.append(copy.deepcopy(kwargs.get("child_environment")))
        self.parent_environments.append(dict(os.environ))
        stdout = folder / f"{label}.stdout"
        stderr = folder / f"{label}.stderr"
        stdout.write_text("", encoding="utf-8")
        stderr.write_text("invented software diagnostic\n", encoding="utf-8")
        execution = {
            "command": command,
            "status": "succeeded",
            "exit_code": 0,
            "timeout_seconds": seconds,
            "termination_grace_seconds": kwargs.get("termination_grace_seconds", 5),
            "elapsed_seconds": 0.01,
            "resource_observation": None,
            "resource_unavailable_reason": "unavailable",
        }
        execution_path = folder / f"{label}-execution.json"
        write_json(execution_path, execution)
        if self.process_error is not None:
            execution.update(
                status="timed_out"
                if isinstance(self.process_error, subprocess.TimeoutExpired)
                else "failed",
                exit_code=None,
            )
            write_json(execution_path, execution)
            raise self.process_error
        if command[0] == str(self.executables["Rscript"]):
            self.assertEqual(command[1:3], ["--vanilla", "-e"])
            self.assertIn(self.empirical.R_PREFLIGHT, command[3])
            self.assertNotIn("install.packages", command[3])
            self.assertNotIn("BiocManager::install", command[3])
            self.assertEqual(Path(command[-1]), folder)
            with Path(command[-3]).open(encoding="utf-8", newline="") as stream:
                self.assertEqual(list(csv.DictReader(stream, delimiter="\t")), self.inventory)
            Path(command[-2]).write_text("\n".join(self.reported_paths) + "\n", encoding="utf-8")
            for name, raw in self.functions.items():
                (folder / name).write_bytes(raw)
            (folder / "installed-package-versions.tsv").write_text(
                table(
                    ["package", "installed_version"],
                    list(self.contract["packages"].items()),
                ),
                encoding="utf-8",
            )
            (folder / "session-info.txt").write_text("R version 4.5.2; invented session\n")
            (folder / "loader-environment.tsv").write_text(
                table(["key", "value"], [["LD_LIBRARY_PATH", self.loader_path]]),
                encoding="utf-8",
            )
            (folder / "builtin-dlls.tsv").write_text(
                table(["name", "path"], [["base", "base"]]), encoding="utf-8"
            )
            (folder / "dll-counts.tsv").write_text(
                table(
                    ["key", "value"],
                    [
                        ["builtin", 1],
                        ["non_builtin", sum(row["name"] != "libR" for row in self.libraries)],
                        ["non_builtin_limit", 127],
                        ["total_library_limit", 128],
                    ],
                ),
                encoding="utf-8",
            )
            if self.native_capacity_failure:
                stderr.write_text("invented non-builtin DLL capacity overflow\n", encoding="utf-8")
                execution.update(status="failed", exit_code=1)
                write_json(execution_path, execution)
                raise ValueError("invented native DLL capacity overflow")
            (folder / "loaded-libR-maps.txt").write_text(
                f"invented process map {self.software}/lib/libR.so\n", encoding="utf-8"
            )
            (folder / "loaded-dlls.tsv").write_text(
                table(["name", "path"], [[row["name"], row["path"]] for row in self.libraries]),
                encoding="utf-8",
            )
            (folder / "compiler-info.txt").write_text("CC=gcc\nCXX=g++\n")
            (folder / "platform.tsv").write_text(
                table(
                    ["key", "value"],
                    [
                        ["R_version", "4.5.2"],
                        ["R_platform", "x86_64-pc-linux-gnu"],
                        ["R_home", str(self.software)],
                    ],
                )
            )
            if self.after_preflight is not None:
                self.after_preflight(folder)
        else:
            self.assertEqual(command[0], str(self.executables["ldd"]))
            self.assertEqual(len(command), 2)
            self.assertTrue(Path(command[1]).is_file())
            library_target = command[1] != str(self.executables["Rscript"])
            library_output = (
                "\tlinux-vdso.so.1 (0x00007fff00000000)\n"
                f"\tlibc.so.6 => {self.dependencies[0]} (0x00007fff00000001)\n"
                f"\t{self.dependencies[1]} (0x00007fff00000002)\n"
            )
            if self.require_loader_context and library_target:
                if kwargs.get("child_environment") == {"LD_LIBRARY_PATH": self.loader_path}:
                    libr = next(row["path"] for row in self.libraries if row["name"] == "libR")
                    library_output += f"\tlibR.so => {libr} (0x00007fff00000003)\n"
                else:
                    library_output += "\tlibR.so => not found\n"
            if self.library_ldd_text is not None and library_target:
                library_output = self.library_ldd_text
            stdout.write_text(
                self.ldd_text if self.ldd_text is not None else library_output,
                encoding="utf-8",
            )
            if self.after_ldd is not None:
                self.after_ldd(folder, command)

    def attempt(self):
        return probe.run(self.root, self.output, IMAGE)

    def failure(self, value, stage):
        probe.validate_receipt(value)
        self.assertEqual(value["status"], "failed")
        self.assertEqual(value["failure_stage"], stage)
        for name in (
            "image_identity_verified",
            "empirical_inputs_accessed",
            "scientific_admission",
            "replacement",
            "production_adoption",
            "publication",
        ):
            self.assertIs(value[name], False)

    def reset_output(self):
        if self.output.exists():
            shutil.rmtree(self.output)

    def test_full_probe_uses_exact_native_reference_and_only_software_processes(self):
        with (
            patch.object(
                self.empirical, "load_contract", wraps=self.empirical.load_contract
            ) as load,
            patch.object(
                self.empirical, "reference_inventory", wraps=self.empirical.reference_inventory
            ) as inventory,
        ):
            result = self.attempt()
        load.assert_called_once_with(self.root)
        inventory.assert_called_once()
        probe.validate_receipt(result)
        self.assertEqual(result["schema"], "kabuki-native-runtime-probe-v1")
        self.assertEqual(result["status"], "passed")
        self.assertIsNone(result["failure_stage"])
        self.assertEqual(result["declared_image"], IMAGE)
        self.assertIs(result["image_identity_verified"], False)
        self.assertEqual(result["source_revision"], "a" * 40)
        self.assertEqual(result["run_id"], "123")
        self.assertEqual(result["run_attempt"], "1")
        self.assertEqual(
            result["contract_sha256"], pin(self.root / self.empirical.CONTRACT)["sha256"]
        )
        self.assertEqual(len(result["installed_inputs"]), 13)
        self.assertEqual(len(result["native_functions"]), 8)
        for record, path in zip(result["installed_inputs"], self.installed, strict=True):
            self.assertIs(record["matches_reference"], True)
            self.assertEqual(record["path"], str(path))
            self.assertEqual({key: record[key] for key in ("bytes", "sha256")}, pin(path))
        self.assertEqual({row["name"] for row in result["native_functions"]}, set(self.functions))
        self.assertEqual(
            {row["name"] for row in result["loaded_libraries"]},
            {"BiasedUrn", "limma", "libR", "stats"},
        )
        self.assertEqual(
            {row["path"] for row in result["shared_dependencies"]},
            {str(path) for path in self.dependencies},
        )
        self.assertEqual(len(result["shared_dependencies"]), 2)
        for name, path in self.executables.items():
            self.assertEqual(result["executables"][name], {"path": str(path), **pin(path)})
        for name in ("session-info.txt", "compiler-info.txt", "platform.tsv"):
            self.assertEqual(result["evidence"][name], pin(self.output / name))
        observed_targets = [command[1] for command in self.commands if command[0].endswith("/ldd")]
        self.assertCountEqual(
            observed_targets,
            [str(self.executables["Rscript"]), *(row["path"] for row in self.libraries)],
        )
        self.assertEqual(json.loads((self.output / "receipt.json").read_text()), result)
        self.private_receiver.assert_not_called()
        self.archive.assert_not_called()
        self.download.assert_not_called()

    def test_historical_description_bytes_are_not_normalised_or_repaired(self):
        description = self.installed[0]
        description.write_bytes(
            description.read_bytes().replace(b"original build", b"different build")
        )
        altered = description.read_bytes()
        result = self.attempt()
        self.failure(result, "inputs")
        self.assertEqual(description.read_bytes(), altered)
        self.assertTrue(
            any(row["matches_reference"] is False for row in result["installed_inputs"])
        )
        self.assertTrue((self.output / "session-info.txt").exists())
        self.assertFalse(any(command[0].endswith("/ldd") for command in self.commands))

    def test_missing_package_or_nonzero_native_process_keeps_software_diagnostics(self):
        for error in (
            ValueError("missing pinned native package"),
            subprocess.TimeoutExpired("invented Rscript", 180),
        ):
            with self.subTest(error=type(error).__name__):
                self.process_error = error
                result = self.attempt()
                self.failure(result, "preflight")
                logs = list(self.output.glob("*.stderr"))
                self.assertEqual(len(logs), 1)
                self.assertIn("invented software diagnostic", logs[0].read_text())
                self.assertEqual(json.loads((self.output / "receipt.json").read_text()), result)
                self.reset_output()

    def test_missing_native_tools_fail_without_installation_or_private_access(self):
        for absent in ("Rscript", "ldd"):
            with (
                self.subTest(absent=absent),
                patch.object(
                    probe.shutil,
                    "which",
                    side_effect=lambda name, missing=absent: (
                        None if name == missing else self.which(name)
                    ),
                ),
            ):
                self.failure(self.attempt(), "runtime")
                self.reset_output()
        self.process.assert_not_called()
        self.archive.assert_not_called()
        self.download.assert_not_called()

    def test_wrong_image_non_hosted_route_and_invalid_identity_stop_before_r(self):
        self.failure(
            probe.run(self.root, self.output, "bioconductor/bioconductor_docker:latest"), "guard"
        )
        for key, value in (
            ("GITHUB_ACTIONS", "false"),
            ("RUNNER_ENVIRONMENT", "self-hosted"),
            ("RUNNER_OS", "Windows"),
            ("RUNNER_ARCH", "ARM64"),
            ("GITHUB_REPOSITORY", "someone/else"),
            ("GITHUB_SHA", "not-a-commit"),
            ("GITHUB_RUN_ID", "0"),
            ("GITHUB_RUN_ATTEMPT", "1.5"),
        ):
            with self.subTest(key=key), patch.dict(os.environ, {key: value}):
                self.failure(self.attempt(), "guard")
        self.process.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_fresh_public_destination_cannot_replace_or_follow_existing_paths(self):
        self.output.mkdir(parents=True)
        marker = self.output / "prior.txt"
        marker.write_text("preserve earlier evidence")
        self.failure(self.attempt(), "output")
        self.assertEqual(marker.read_text(), "preserve earlier evidence")
        self.assertFalse((self.output / "receipt.json").exists())
        self.reset_output()
        outside = self.root / "data/silver/public-looking"
        self.failure(probe.run(self.root, outside, IMAGE), "output")
        self.assertFalse(outside.exists())
        self.output.symlink_to(self.software, target_is_directory=True)
        self.failure(self.attempt(), "output")
        self.assertFalse((self.software / "receipt.json").exists())
        self.process.assert_not_called()

    def test_contract_or_companion_drift_is_visible_without_native_execution(self):
        path = self.root / self.empirical.COMPANION
        path.write_bytes(path.read_bytes() + b" ")
        self.failure(self.attempt(), "contract")
        self.assertTrue((self.output / "receipt.json").exists())
        self.process.assert_not_called()

    def test_installed_path_inventory_requires_exact_count_and_absolute_paths(self):
        for paths in (
            self.reported_paths[:-1],
            self.reported_paths + [self.reported_paths[0]],
            ["relative"] + self.reported_paths[1:],
        ):
            original = self.reported_paths
            self.reported_paths = paths
            with self.subTest(paths=paths):
                self.failure(self.attempt(), "inputs")
            self.reported_paths = original
            self.reset_output()

    def test_each_deparsed_function_is_bound_to_original_bytes(self):
        for name in self.functions:

            def change(folder, target=name):
                (folder / target).write_bytes(b"changed function body\n")

            self.after_preflight = change
            with self.subTest(function=name):
                self.failure(self.attempt(), "functions")
            self.reset_output()

    def test_loaded_dlls_require_named_native_components_unique_rows_and_bounds(self):
        original = copy.deepcopy(self.libraries)
        variants = [
            [row for row in original if row["name"] != name]
            for name in ("BiasedUrn", "limma", "libR")
        ]
        variants.extend(
            (
                original + [original[0]],
                [{"name": "BiasedUrn", "path": "relative"}, *original[1:]],
                [*original[:3], {"name": "stats", "path": str(self.software)}],
                [*original[:3], {"name": "stats", "path": str(self.software / "absent.so")}],
                [
                    *original,
                    *({"name": f"dll{i}", "path": original[0]["path"]} for i in range(125)),
                ],
            )
        )
        for libraries in variants:
            self.libraries = libraries
            with self.subTest(libraries=libraries):
                self.failure(self.attempt(), "libraries")
            self.reset_output()
        self.libraries = original

    def test_128_libraries_including_libr_retain_the_complete_evidence_inventory(self):
        self.library_count(128)
        result = self.attempt()
        self.assertEqual(result["status"], "passed")
        probe.validate_receipt(result)
        self.assertEqual(len(result["loaded_libraries"]), 128)
        self.assertEqual(sum(row["name"] == "libR" for row in result["loaded_libraries"]), 1)
        fixed = {
            "expected-inputs.tsv",
            "installed-paths.txt",
            *self.functions,
            "r-preflight.stdout",
            "r-preflight.stderr",
            "r-preflight-execution.json",
            "installed-package-versions.tsv",
            "session-info.txt",
            "loader-environment.tsv",
            "builtin-dlls.tsv",
            "dll-counts.tsv",
            "loaded-libR-maps.txt",
            "loaded-dlls.tsv",
            "compiler-info.txt",
            "platform.tsv",
        }
        ldd = {
            f"ldd-{index:03d}{suffix}"
            for index in range(129)
            for suffix in (".stdout", ".stderr", "-execution.json")
        }
        self.assertEqual(len(fixed), 22)
        self.assertEqual(set(result["evidence"]), fixed | ldd)
        self.assertEqual(len(result["evidence"]), 409)
        for name, identity in result["evidence"].items():
            self.assertEqual(identity, pin(self.output / name))
        self.assertEqual(len(self.commands), 130)
        self.private_receiver.assert_not_called()
        self.archive.assert_not_called()
        self.download.assert_not_called()

    def test_129_reported_libraries_are_refused_before_dependency_execution(self):
        self.library_count(129)
        result = self.attempt()
        self.failure(result, "libraries")
        self.assertEqual(result["loaded_libraries"], [])
        self.assertEqual(result["shared_dependencies"], [])
        self.assertEqual(len(self.commands), 1)
        self.assertTrue((self.output / "loaded-dlls.tsv").is_file())

    def test_emitted_r_program_records_counts_before_the_nonbuiltin_capacity_guard(self):
        program = probe.R_PROBE
        count_write = program.index('"dll-counts.tsv"')
        guard = re.search(r"length\(paths\)\s*<=\s*127L", program)
        self.assertIsNotNone(guard)
        if guard is None:
            self.fail("missing finite non-builtin DLL guard")
        self.assertLess(count_write, guard.start())
        before_write = program[:count_write]
        for field, value in (
            ("builtin", r"sum\(builtin\)"),
            ("non_builtin", r"sum\(!builtin\)"),
            ("non_builtin_limit", "127L"),
            ("total_library_limit", "128L"),
        ):
            self.assertRegex(before_write, rf"\b{field}\s*=\s*{value}")

    def test_native_capacity_failure_preserves_counts_and_original_failure(self):
        self.library_count(129)
        self.native_capacity_failure = True
        result = self.attempt()
        self.failure(result, "preflight")
        with (self.output / "dll-counts.tsv").open(encoding="utf-8", newline="") as stream:
            self.assertEqual(
                list(csv.DictReader(stream, delimiter="\t")),
                [
                    {"key": "builtin", "value": "1"},
                    {"key": "non_builtin", "value": "128"},
                    {"key": "non_builtin_limit", "value": "127"},
                    {"key": "total_library_limit", "value": "128"},
                ],
            )
        execution = json.loads((self.output / "r-preflight-execution.json").read_text())
        self.assertEqual(execution["status"], "failed")
        self.assertEqual(execution["exit_code"], 1)
        self.assertEqual(result["installed_inputs"], [])
        self.assertEqual(result["native_functions"], [])
        self.assertEqual(result["loaded_libraries"], [])
        self.assertEqual(result["shared_dependencies"], [])
        self.assertFalse((self.output / "loaded-dlls.tsv").exists())
        self.assertEqual(json.loads((self.output / "receipt.json").read_text()), result)
        self.assertEqual(len(self.commands), 1)
        self.private_receiver.assert_not_called()
        self.archive.assert_not_called()
        self.download.assert_not_called()

    def test_public_evidence_accepts_512_files_and_refuses_513(self):
        result = self.attempt()
        self.assertEqual(result["status"], "passed")
        for index in range(512 - len(result["evidence"])):
            (self.output / f"invented-{index:03d}.txt").write_text("invented evidence\n")
        evidence = probe.collect_evidence(self.output)
        self.assertEqual(len(evidence), 512)
        result["evidence"] = evidence
        probe.validate_receipt(result)
        extra = self.output / "one-too-many.txt"
        extra.write_text("invented excess evidence\n")
        with self.assertRaises(ValueError):
            probe.collect_evidence(self.output)
        result["evidence"][extra.name] = pin(extra)
        with self.assertRaises(ValueError):
            probe.validate_receipt(result)

    def test_each_ldd_child_uses_the_observed_r_loader_context_without_parent_mutation(self):
        extra = self.software / "extra"
        extra.mkdir()
        self.loader_path = f"{extra}:{self.software / 'lib'}:{extra}"
        self.require_loader_context = True
        with patch.dict(os.environ, {"LD_LIBRARY_PATH": "/invented/parent", "UNRELATED": "keep"}):
            parent = dict(os.environ)
            result = self.attempt()
            self.assertTrue(dict(os.environ) == parent, "parent environment changed")
        self.assertEqual(result["status"], "passed")
        probe.validate_receipt(result)
        self.assertIsNone(self.child_environments[0])
        self.assertEqual(
            self.child_environments[1:],
            [{"LD_LIBRARY_PATH": self.loader_path}] * (len(self.libraries) + 1),
        )
        self.assertTrue(all(environment == parent for environment in self.parent_environments))
        libr = next(row for row in result["loaded_libraries"] if row["name"] == "libR")
        dependency = next(
            row for row in result["shared_dependencies"] if row["path"] == libr["path"]
        )
        self.assertEqual(dependency, {key: libr[key] for key in ("path", "bytes", "sha256")})
        context = self.output / "loader-environment.tsv"
        self.assertEqual(
            context.read_text(), table(["key", "value"], [["LD_LIBRARY_PATH", self.loader_path]])
        )
        self.assertEqual(result["evidence"][context.name], pin(context))
        self.private_receiver.assert_not_called()
        self.archive.assert_not_called()
        self.download.assert_not_called()

    def test_emitted_r_program_captures_only_the_named_loader_variable(self):
        program = probe.R_PROBE
        self.assertRegex(program, r'Sys.getenv\(\s*"LD_LIBRARY_PATH"\s*\)')
        self.assertLess(program.index('"loader-environment.tsv"'), program.index("getLoadedDLLs()"))
        self.assertNotRegex(program, r"Sys.getenv\(\s*\)")
        self.assertNotIn("LD_PRELOAD", program)

    def test_invalid_loader_context_is_refused_before_any_ldd_child(self):
        good = self.loader_path
        cases = [
            ("unexpected key", [["PATH", good]]),
            ("additional key", [["LD_LIBRARY_PATH", good], ["LD_PRELOAD", good]]),
            ("duplicate key", [["LD_LIBRARY_PATH", good], ["LD_LIBRARY_PATH", good]]),
            ("empty", [["LD_LIBRARY_PATH", ""]]),
            ("relative", [["LD_LIBRARY_PATH", "relative"]]),
            ("empty first component", [["LD_LIBRARY_PATH", f":{good}"]]),
            ("empty last component", [["LD_LIBRARY_PATH", f"{good}:"]]),
            ("empty middle component", [["LD_LIBRARY_PATH", f"{good}::{good}"]]),
            ("parent traversal", [["LD_LIBRARY_PATH", f"{good}/../lib"]]),
            ("whitespace", [["LD_LIBRARY_PATH", f"{good} "]]),
            ("nul", [["LD_LIBRARY_PATH", f"{good}\x00"]]),
            ("newline", [["LD_LIBRARY_PATH", f"{good}\n{good}"]]),
            ("tab", [["LD_LIBRARY_PATH", f"{good}\t{good}"]]),
            ("missing directory", [["LD_LIBRARY_PATH", str(self.software / "absent")]]),
            ("file", [["LD_LIBRARY_PATH", str(self.executables["Rscript"])]]),
        ]
        parent = dict(os.environ)
        for label, rows in cases:

            def change(folder, values=rows):
                (folder / "loader-environment.tsv").write_text(table(["key", "value"], values))

            self.after_preflight = change
            before = len(self.commands)
            with self.subTest(context=label):
                result = self.attempt()
                self.failure(result, "dependencies")
                self.assertEqual(len(self.commands), before + 1)
                self.assertEqual(result["shared_dependencies"], [])
                self.assertTrue(dict(os.environ) == parent, "parent environment changed")
            self.reset_output()

    def test_missing_or_linked_loader_context_is_refused_before_dependency_execution(self):
        for linked in (False, True):

            def change(folder, use_link=linked):
                context = folder / "loader-environment.tsv"
                context.unlink()
                if use_link:
                    context.symlink_to(folder / "platform.tsv")

            self.after_preflight = change
            before = len(self.commands)
            with self.subTest(linked=linked):
                self.failure(self.attempt(), "dependencies")
                self.assertEqual(len(self.commands), before + 1)
            self.reset_output()

    def test_loader_context_accepts_64_directories_and_refuses_65(self):
        # The dependency process is mocked. Keep this count independent of TMPDIR length.
        directory = self.software.anchor
        for count in (64, 65):
            self.loader_path = ":".join([directory] * count)
            self.assertLessEqual(len(self.loader_path.encode()), 4096)
            before = len(self.commands)
            with self.subTest(count=count):
                result = self.attempt()
                if count == 64:
                    self.assertEqual(result["status"], "passed")
                    self.assertEqual(
                        self.child_environments[-1], {"LD_LIBRARY_PATH": self.loader_path}
                    )
                else:
                    self.failure(result, "dependencies")
                    self.assertEqual(len(self.commands), before + 1)
            self.reset_output()

    def test_loader_context_accepts_4096_bytes_and_refuses_4097(self):
        first = self.directory_at_length(2000)
        for length in (4096, 4097):
            second = self.directory_at_length(length - 2001)
            self.loader_path = f"{first}:{second}"
            self.assertEqual(len(self.loader_path.encode("utf-8")), length)
            self.assertLess(len(self.loader_path), length)
            before = len(self.commands)
            with self.subTest(bytes=length):
                result = self.attempt()
                if length == 4096:
                    self.assertEqual(result["status"], "passed")
                    self.assertEqual(
                        self.child_environments[-1], {"LD_LIBRARY_PATH": self.loader_path}
                    )
                else:
                    self.failure(result, "dependencies")
                    self.assertEqual(len(self.commands), before + 1)
            self.reset_output()

    def test_loader_context_evidence_is_rechecked_after_dependency_inspection(self):
        self.require_loader_context = True

        def change(folder, command):
            if command[1] == str(self.executables["Rscript"]):
                context = folder / "loader-environment.tsv"
                context.write_bytes(context.read_bytes() + b"\n")

        self.after_ldd = change
        parent = dict(os.environ)
        result = self.attempt()
        self.failure(result, "recheck")
        self.assertTrue(dict(os.environ) == parent, "parent environment changed")
        self.assertTrue(all(environment == parent for environment in self.parent_environments))
        self.assertEqual(
            self.child_environments[1:],
            [{"LD_LIBRARY_PATH": self.loader_path}] * (len(self.libraries) + 1),
        )

    def test_ldd_libr_soname_must_resolve_to_the_r_observed_binary(self):
        observed = Path(next(row["path"] for row in self.libraries if row["name"] == "libR"))
        alternate = self.software / "alternate"
        alternate.mkdir()
        parent = dict(os.environ)
        for name in ("libR.so", "different-name.so"):
            wrong = alternate / name
            wrong.write_bytes(observed.read_bytes())
            self.library_ldd_text = f"libR.so => {wrong} (0x123)\n"
            with self.subTest(filename=name):
                result = self.attempt()
                self.failure(result, "dependencies")
                self.assertTrue(dict(os.environ) == parent, "parent environment changed")
                self.assertIn(str(wrong), (self.output / "ldd-001.stdout").read_text())
            self.reset_output()

    def test_ldd_libr_alias_can_resolve_to_the_same_r_observed_binary(self):
        observed = Path(next(row["path"] for row in self.libraries if row["name"] == "libR"))
        alias = self.software / "alias-for-R.so"
        alias.symlink_to(observed)
        self.library_ldd_text = f"libR.so => {alias} (0x123)\n"
        result = self.attempt()
        self.assertEqual(result["status"], "passed")
        dependency = next(
            row for row in result["shared_dependencies"] if row["path"] == str(observed)
        )
        self.assertEqual(dependency, {"path": str(observed), **pin(observed)})
        self.assertNotIn(str(alias), {row["path"] for row in result["shared_dependencies"]})

    def test_ldd_libr_bytes_must_match_the_observed_library_identity(self):
        observed = Path(next(row["path"] for row in self.libraries if row["name"] == "libR"))
        self.library_ldd_text = f"libR.so => {observed} (0x123)\n"

        def change(_folder, command):
            if command[1] == self.libraries[0]["path"]:
                observed.write_bytes(observed.read_bytes() + b"changed after capture\n")

        self.after_ldd = change
        self.failure(self.attempt(), "dependencies")

    def test_ldd_parser_accepts_resolved_library_and_loader_rows(self):
        value = (
            "\tlinux-vdso.so.1 (0x00007fff00000000)\n"
            "\tlibR.so => /opt/R/lib/libR.so (0x00007fff00000001)\n"
            "\t/lib64/ld-linux-x86-64.so.2 (0x00007fff00000002)\n"
        )
        self.assertEqual(
            probe.parse_ldd(value), ["/opt/R/lib/libR.so", "/lib64/ld-linux-x86-64.so.2"]
        )

    def test_ldd_parser_rejects_missing_relative_malformed_or_unbounded_closure(self):
        for text in (
            "",
            "libmissing.so => not found\n",
            "statically linked\n",
            "not a dynamic executable\n",
            "libR.so => relative (0x123)\n",
            "libR.so => /opt/R/../outside.so (0x123)\n",
            "unrecognised provider output\n",
            "libR.so => /opt/R.so\n",
            "libR.so => /opt/R.so (0x123)\nlibR.so => /other/R.so (0x456)\n",
            "x" * 65537,
            "\n".join(f"lib{i}.so => /opt/lib{i}.so (0x123)" for i in range(129)),
        ):
            with self.subTest(text=text[:160]), self.assertRaises(ValueError):
                probe.parse_ldd(text)

    def test_missing_shared_dependency_fails_and_keeps_original_ldd_output(self):
        parent = dict(os.environ)
        for name in ("libnotinstalled.so", "libR.so"):
            self.ldd_text = f"{name} => not found\n"
            with self.subTest(library=name):
                result = self.attempt()
                self.failure(result, "dependencies")
                logs = [path.read_text() for path in self.output.glob("ldd-*.stdout")]
                self.assertTrue(any(f"{name} => not found" in text for text in logs))
                self.assertEqual(json.loads((self.output / "receipt.json").read_text()), result)
                self.assertEqual(self.child_environments[-1], {"LD_LIBRARY_PATH": self.loader_path})
                self.assertTrue(dict(os.environ) == parent, "parent environment changed")
            self.reset_output()

    def test_dependency_links_are_resolved_to_content_and_deduplicated(self):
        target = self.dependencies[0]
        alias = target.parent / "libc-alias.so"
        alias.symlink_to(target.name)
        self.ldd_text = f"libc.so.6 => {alias} (0x123)\n{self.dependencies[1]} (0x456)\n"
        result = self.attempt()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(len(result["shared_dependencies"]), 2)
        actual = next(row for row in result["shared_dependencies"] if row["path"] == str(target))
        self.assertEqual(actual, {"path": str(target), **pin(target)})

    def test_recheck_rejects_dll_and_reference_changes_during_inspection(self):
        for path in (Path(self.libraries[0]["path"]), self.installed[0]):
            original = path.read_bytes()

            def change(_folder, command, target=path, prior=original):
                if command[1] == self.libraries[-1]["path"]:
                    target.write_bytes(prior + b"changed during probe")

            self.after_ldd = change
            with self.subTest(path=path):
                self.failure(self.attempt(), "recheck")
            path.write_bytes(original)
            self.reset_output()

    def test_missing_or_oversized_public_evidence_cannot_complete(self):
        for name in ("session-info.txt", "compiler-info.txt", "platform.tsv"):

            def remove(folder, target=name):
                (folder / target).unlink()

            self.after_preflight = remove
            with self.subTest(missing=name):
                self.failure(self.attempt(), "evidence")
            self.reset_output()
        self.after_preflight = lambda folder: (folder / "session-info.txt").write_bytes(
            b"x" * 65537
        )
        self.failure(self.attempt(), "evidence")

    def test_receipt_schema_has_no_promotion_or_unbounded_software_identity(self):
        complete = self.attempt()
        for mutation in (
            lambda value: value.update(scientific_admission=True),
            lambda value: value.update(empirical_inputs_accessed=True),
            lambda value: value.update(image_identity_verified=True),
            lambda value: value.update(replacement=True),
            lambda value: value.update(production_adoption=True),
            lambda value: value.update(publication=True),
            lambda value: value.update(raw_data="not a software identity"),
            lambda value: value.update(status="approved"),
            lambda value: value.update(run_id="0"),
            lambda value: value.update(contract_sha256="x" * 64),
            lambda value: value["installed_inputs"].pop(),
            lambda value: value["native_functions"].pop(),
            lambda value: value["loaded_libraries"][0].update(bytes=True),
            lambda value: value["loaded_libraries"][0].update(path="relative"),
            lambda value: value["loaded_libraries"][0].update(sha256="0" * 63),
            lambda value: value["shared_dependencies"].append(value["shared_dependencies"][0]),
            lambda value: value["evidence"].update(
                {"../outside": {"bytes": 1, "sha256": "a" * 64}}
            ),
            lambda value: value["evidence"]["session-info.txt"].update(bytes=65537),
        ):
            changed = copy.deepcopy(complete)
            mutation(changed)
            with self.subTest(receipt=changed), self.assertRaises(ValueError):
                probe.validate_receipt(changed)

    def test_cli_prints_same_software_receipt_and_reports_failure_exit(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            status = probe.main(["--out", str(self.output), "--image", IMAGE])
        self.assertEqual(status, 0)
        result = json.loads(output.getvalue())
        probe.validate_receipt(result)
        self.assertEqual(result, json.loads((self.output / "receipt.json").read_text()))
        before = (self.output / "receipt.json").read_bytes()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            status = probe.main(["--out", str(self.output), "--image", IMAGE])
        self.assertEqual(status, 1)
        self.failure(json.loads(output.getvalue()), "output")
        self.assertEqual((self.output / "receipt.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
