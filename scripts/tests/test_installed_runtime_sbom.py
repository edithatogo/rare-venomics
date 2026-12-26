"""Hosted-only controls for measured installed runtime inventories and action routing."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
ACTION = ROOT / ".github/actions/publisher-runtime-sbom/action.yml"
PATH = ROOT / ".github/actions/publisher-runtime-sbom/inventory.py"
SPEC = importlib.util.spec_from_file_location("installed_runtime_sbom_controls", PATH)
assert SPEC is not None and SPEC.loader is not None
SBOM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SBOM)
REVISION = "a" * 40


class InstalledRuntimeBoundary(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "source checkout"
        self.root.mkdir()
        self.runner = self.base / "runner temp"
        self.runner.mkdir()
        self.work = self.runner / "graph-publication"
        self.work.mkdir()
        self.publisher = self.root / "tools/hf-release/.venv"
        self.encoder = self.work / "model-runtime"
        self.native_site = self.publisher / "lib/python3.15/site-packages"
        self.encoder_site = self.encoder / "lib/python3.12/site-packages"
        self.cache = self.work / "uv-cache"
        self.overlay_site = self.cache / "archive-v0/observed/lib/python3.15/site-packages"
        self.empty_site = self.cache / "builds-v0/.tmpObserved/lib/python3.15/site-packages"
        for path in (self.native_site, self.encoder_site, self.overlay_site, self.empty_site):
            path.mkdir(parents=True)
        for prefix in (self.publisher, self.encoder):
            (prefix / "bin").mkdir()
            (prefix / "bin/python").symlink_to(sys.executable)
        self.env = {
            "RUNNER_TEMP": str(self.runner),
            "GRAPH_WORK": str(self.work),
            "UV_CACHE_DIR": str(self.cache),
            "SBOM_SOURCE": REVISION,
            "GITHUB_OUTPUT": str(self.base / "github-output"),
        }
        self.helper = self.root / SBOM.HELPER_PATH
        self.helper.parent.mkdir(parents=True)
        self.helper.write_text("fixture inventory source\n")
        self.central_source = self.base / "central-helper.py"
        self.central_source.write_text("fixture reviewed scanner source\n")
        self.output = self.work / "evidence"
        self.calls = []
        self.reports = [
            self.document(
                [
                    {
                        "type": "library",
                        "name": "PyYAML",
                        "version": "6.0.5",
                        "purl": "pkg:pypi/pyyaml@6.0.5",
                    },
                ]
            ),
            self.document(
                [
                    {
                        "type": "library",
                        "name": "numpy",
                        "version": "2.5.5",
                        "purl": "pkg:pypi/numpy@2.5.5",
                    },
                ]
            ),
            self.document([]),
        ]
        self.central = SimpleNamespace(
            prepare_directory=self.prepare_directory,
            download_tool=self.download_tool,
            checked=self.checked,
            scanner_environment=self.scanner_environment,
            inventory_summary=self.inventory_summary,
            sha256=lambda path: hashlib.sha256(path.read_bytes()).hexdigest(),
            TOOLS={"syft": {"version": "1.57.2"}},
        )

    def tearDown(self):
        self.temporary.cleanup()

    @staticmethod
    def document(components):
        return {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "version": 1,
            "components": components,
        }

    @staticmethod
    def prepare_directory(path):
        if path.exists() and any(path.iterdir()):
            raise ValueError("existing owner evidence")
        path.mkdir(parents=True, exist_ok=True)

    def download_tool(self, name, work):
        self.calls.append(("download", name))
        binary = work / "syft"
        binary.write_text("fixture provider boundary")
        return binary, {"version": "1.57.2", "archive_sha256": "b" * 64}

    def checked(self, arguments, output, environment, work):
        self.calls.append(("scanner", arguments, environment))
        self.assertEqual((work / "syft.yaml").read_text(), "check-for-app-update: false\n")
        if arguments[1] == "version":
            output.write_text(json.dumps({"version": "v1.57.2"}))
        else:
            scanned = [call for call in self.calls if call[0] == "scanner" and call[1][1] == "scan"]
            output.write_text(json.dumps(self.reports[len(scanned) - 1]))

    @staticmethod
    def scanner_environment(environment):
        return {
            key: value
            for key, value in environment.items()
            if not key.startswith(("GRYPE_", "SYFT_"))
        }

    @staticmethod
    def inventory_summary(document):
        # The unchanged central policy is independently qualified. This boundary
        # double records its required successful return; reconciliation remains real.
        if not SBOM.pypi_identities(document):
            raise ValueError("no identified packages")
        return {"identified_packages": len(SBOM.pypi_identities(document))}

    def observation(self, profile="projection"):
        prefix = self.encoder if profile == "encoder" else self.publisher
        paths = (
            [self.encoder_site]
            if profile == "encoder"
            else [self.native_site, self.overlay_site, self.empty_site]
        )
        return {
            "python": "3.12.16" if profile == "encoder" else "3.15.2",
            "prefix": str(prefix),
            "executable": str(prefix / "bin/python"),
            "resolved_executable": str(Path(sys.executable).resolve()),
            "paths": [str(path) for path in paths],
            "distribution_paths": [str(paths[0])],
            "packages": [["PyYAML", "6.0.5"], ["numpy", "2.5.5"]],
            "user_site_enabled": False,
            "user_site_on_path": False,
        }

    def test_graph_receipts_reuse_the_validated_paths_and_preserve_the_public_record(self):
        self.output.mkdir()
        env = {**self.env, "SOURCE_REVISION": REVISION}
        model = self.observation("encoder")
        overlay = self.observation()
        response = SimpleNamespace(stdout=SBOM.canonical(model))
        with (
            patch.object(SBOM.subprocess, "run", return_value=response) as probe,
            patch.object(SBOM, "probe_runtime", return_value=overlay),
        ):
            for name, expected in (("encoder", model), ("projection", overlay)):
                paths = SBOM.write_graph_runtime(name, self.root, env)
                self.assertEqual(paths, expected["paths"])
                record = {key: expected[key] for key in ("python", "packages", "paths")}
                record.update(source_revision=REVISION, scientific_admission=False)
                self.assertEqual(
                    (self.output / f"{name}-runtime.json").read_bytes(),
                    (json.dumps(record, sort_keys=True, indent=2) + "\n").encode(),
                )
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(
            probe.call_args.args[0],
            [str(self.encoder / "bin/python"), "-I", str(self.helper), "--probe"],
        )

    def test_graph_record_stops_before_emitting_an_invalid_runtime(self):
        self.output.mkdir()
        env = {**self.env, "SOURCE_REVISION": REVISION}
        for invalid in (
            {"python": "3.15.1"},
            {"paths": [str(self.overlay_site)]},
            {"user_site_on_path": True},
            {"packages": [["Example", "1.0"]] * 257},
        ):
            with (
                self.subTest(field=next(iter(invalid))),
                patch.object(SBOM, "probe_runtime", return_value=self.observation() | invalid),
                self.assertRaises(ValueError),
            ):
                SBOM.write_graph_runtime("projection", self.root, env)
        with self.assertRaises(ValueError):
            SBOM.write_graph_runtime("gold", self.root, env)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_projection_measures_every_active_path_including_empty_overlay(self):
        observed = self.observation()
        self.assertEqual(
            SBOM.runtime_paths(observed, "projection", self.root, self.env),
            [self.native_site, self.overlay_site, self.empty_site],
        )
        self.assertEqual(
            SBOM.runtime_paths(self.observation("encoder"), "encoder", self.root, self.env),
            [self.encoder_site],
        )

    def test_runtime_rejects_identity_ambient_paths_and_incomplete_distribution_locations(self):
        cases = [
            {"python": "3.15.1"},
            {"prefix": str(self.encoder)},
            {"user_site_enabled": True},
            {"user_site_on_path": True},
            {"paths": []},
            {"paths": [str(self.overlay_site)]},
            {"paths": [str(self.native_site)] * 2},
            {"paths": [str(self.native_site), str(self.base / "missing")]},
            {"paths": [str(self.native_site), str(self.encoder_site)]},
            {"paths": [str(self.native_site), str(self.native_site / ".." / "site-packages")]},
            {"distribution_paths": [str(self.base)]},
            {"distribution_paths": []},
            {"resolved_executable": str(self.base / "foreign-python")},
            {"executable": str(self.encoder / "bin/python")},
            {"packages": []},
            {"packages": [["numpy", "2.5.5"], ["NUMPY", "2.5.4"]]},
        ]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                SBOM.runtime_paths(
                    {**self.observation(), **changes}, "projection", self.root, self.env
                )
        for environment in (
            {**self.env, "UV_CACHE_DIR": str(self.base)},
            {**self.env, "GRAPH_WORK": str(self.base)},
            {**self.env, "SILVER_WORK": str(self.work)},
        ):
            with self.subTest(environment=environment), self.assertRaises(ValueError):
                SBOM.runtime_paths(self.observation(), "projection", self.root, environment)
        with self.assertRaises(ValueError):
            SBOM.runtime_paths(self.observation(), "arbitrary", self.root, self.env)

    def test_gold_and_silver_use_their_fixed_workspaces_and_identical_active_overlay_rules(self):
        for profile, key, name in (
            ("projection", "SILVER_WORK", "silver-publication"),
            ("gold", "GOLD_WORK", "gold-publication"),
        ):
            with self.subTest(profile=profile):
                work = self.runner / name
                cache = work / "uv-cache"
                site_path = cache / "archive-v0/observed/lib/python3.15/site-packages"
                site_path.mkdir(parents=True)
                observed = self.observation()
                observed["paths"] = [str(self.native_site), str(site_path)]
                environment = {
                    "RUNNER_TEMP": str(self.runner),
                    key: str(work),
                    "UV_CACHE_DIR": str(cache),
                }
                self.assertEqual(
                    SBOM.runtime_paths(observed, profile, self.root, environment),
                    [self.native_site, site_path],
                )

    def test_encoder_probe_uses_only_the_fixed_isolated_interpreter_and_reviewed_helper(self):
        response = SimpleNamespace(stdout=SBOM.canonical(self.observation("encoder")))
        with patch.object(SBOM.subprocess, "run", return_value=response) as process:
            observed = SBOM.observe("encoder", self.root, self.env)
        self.assertEqual(observed, self.observation("encoder"))
        process.assert_called_once_with(
            [str(self.encoder / "bin/python"), "-I", str(self.helper), "--probe"],
            check=True,
            capture_output=True,
            timeout=30,
        )
        with patch.object(SBOM.subprocess, "run", return_value=SimpleNamespace(stdout=b"[]")):
            with self.assertRaises(ValueError):
                SBOM.observe("encoder", self.root, self.env)

    def test_overlay_observation_never_reexecutes_python_and_retains_missing_stdlib_zip_path(self):
        class Distribution:
            metadata = {"Name": "fixture-package"}
            version = "1.2.3"

            def locate_file(inner, _name):
                return self.native_site

        with (
            patch.object(SBOM.importlib.metadata, "distributions", return_value=[Distribution()]),
            patch.object(
                SBOM.sys, "path", [str(self.native_site), str(self.base / "python315.zip")]
            ),
            patch.object(SBOM.site, "ENABLE_USER_SITE", False),
            patch.object(
                SBOM.site, "getusersitepackages", return_value=str(self.base / "user-site")
            ),
        ):
            observed = SBOM.probe_runtime()
        self.assertEqual(observed["paths"], [str(self.native_site)])
        self.assertEqual(observed["distribution_paths"], [str(self.native_site)])
        self.assertEqual(observed["packages"], [("fixture-package", "1.2.3")])
        with (
            patch.object(SBOM, "probe_runtime", return_value=self.observation()) as current,
            patch.object(SBOM.subprocess, "run") as process,
        ):
            SBOM.observe("projection", self.root, self.env)
        current.assert_called_once_with()
        process.assert_not_called()

    def generate(self, central=None, **environment):
        central = central or self.central
        loader = SimpleNamespace(exec_module=lambda _module: None)
        spec = SimpleNamespace(loader=loader)
        with (
            patch.dict(os.environ, {**self.env, **environment}, clear=True),
            patch.object(SBOM, "__file__", str(self.helper)),
            patch.object(
                SBOM, "CENTRAL_SHA256", hashlib.sha256(self.central_source.read_bytes()).hexdigest()
            ),
            patch.object(SBOM.importlib.util, "spec_from_file_location", return_value=spec),
            patch.object(SBOM.importlib.util, "module_from_spec", return_value=central),
            patch.object(
                SBOM.subprocess, "run", return_value=SimpleNamespace(stdout=REVISION + "\n")
            ),
            patch.object(SBOM, "observe", return_value=self.observation()),
        ):
            return SBOM.generate("projection", self.root, self.central_source, self.output)

    def test_generation_retains_raw_empty_report_and_uses_only_catalogued_identity_union(self):
        receipt = self.generate(SYFT_EXCLUDE="forbidden", GRYPE_IGNORE="forbidden")
        self.assertEqual(receipt["status"], "verified")
        self.assertEqual(receipt["installed_package_count"], 2)
        self.assertEqual(receipt["catalogued_package_count"], 2)
        raw = receipt["raw_inventories"]
        self.assertEqual(len(raw), 3)
        self.assertEqual([item["installation_path"] for item in raw], self.observation()["paths"])
        for item, expected in zip(raw, self.reports, strict=True):
            path = self.output / item["report"]
            self.assertEqual(json.loads(path.read_text()), expected)
            self.assertEqual(item["size_bytes"], path.stat().st_size)
            self.assertEqual(item["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        inventory = self.output / "publisher-runtime.cyclonedx.json"
        self.assertEqual(
            receipt["inventory_sha256"], hashlib.sha256(inventory.read_bytes()).hexdigest()
        )
        self.assertEqual(Path(self.env["GITHUB_OUTPUT"]).read_text(), f"sbom={inventory}\n")
        for call in self.calls:
            if call[0] == "scanner":
                self.assertFalse(any(key.startswith(("SYFT_", "GRYPE_")) for key in call[2]))
        self.assertEqual(json.loads((self.output / "generation.json").read_text()), receipt)

    def test_scan_or_policy_failure_preserves_failed_receipt_without_emitting_success_output(self):
        for kind in ("scan", "policy"):
            with self.subTest(kind=kind):
                self.output = self.work / ("failed-" + kind)
                central = copy.copy(self.central)
                if kind == "scan":

                    def fail_scan(*_args):
                        raise ValueError("provider operational failure")

                    central.checked = fail_scan
                else:

                    def fail_policy(_document):
                        raise ValueError("central policy rejected inventory")

                    central.inventory_summary = fail_policy
                with self.assertRaises(ValueError):
                    self.generate(central)
                receipt = json.loads((self.output / "generation.json").read_text())
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["error_type"], "ValueError")
                self.assertFalse((self.output / "publisher-runtime.cyclonedx.json").exists())
                self.assertFalse(Path(self.env["GITHUB_OUTPUT"]).exists())

    def test_foreign_helper_and_existing_owner_output_fail_before_any_catalogue(self):
        original = self.central_source.read_bytes()
        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(SBOM, "__file__", str(self.helper)),
            patch.object(
                SBOM.subprocess, "run", return_value=SimpleNamespace(stdout=REVISION + "\n")
            ),
        ):
            with self.assertRaises(ValueError):
                SBOM.generate("projection", self.root, self.central_source, self.output)
        self.assertEqual(self.central_source.read_bytes(), original)
        self.assertEqual(self.calls, [])
        self.output.mkdir()
        owner = self.output / "owner.json"
        owner.write_text("preserve owner bytes")
        with self.assertRaises(ValueError):
            self.generate()
        self.assertEqual(owner.read_text(), "preserve owner bytes")
        self.assertEqual(self.calls, [])

    def test_probe_cli_is_exclusive_and_never_starts_cataloguing(self):
        stream = io.StringIO()
        with (
            patch.object(SBOM.sys, "argv", ["inventory.py", "--probe"]),
            patch.object(SBOM, "probe_runtime", return_value={"fixture": "observation"}),
            patch.object(SBOM, "generate") as generate,
            patch.object(SBOM.sys, "stdout", stream),
        ):
            self.assertEqual(SBOM.main(), 0)
        generate.assert_not_called()
        self.assertEqual(json.loads(stream.getvalue()), {"fixture": "observation"})
        for arguments in (
            ["inventory.py"],
            ["inventory.py", "--probe", "--profile", "encoder"],
        ):
            with patch.object(SBOM.sys, "argv", arguments), self.assertRaises(ValueError):
                SBOM.main()
        with (
            patch.object(
                SBOM.sys,
                "argv",
                [
                    "inventory.py",
                    "--profile",
                    "projection",
                    "--central-helper",
                    str(self.central_source),
                ],
            ),
            patch.dict(os.environ, {"SBOM_OUTPUT": str(self.output)}),
            patch.object(SBOM, "generate") as generate,
        ):
            self.assertEqual(SBOM.main(), 0)
        self.assertEqual(generate.call_args.args[0], "projection")
        self.assertEqual(generate.call_args.args[2:], (self.central_source, self.output))

    def test_syft_version_mismatch_stops_before_any_directory_scan(self):
        central = copy.copy(self.central)

        def different_version(_arguments, output, _environment, _work):
            output.write_text('{"version":"v0.0.0"}')

        central.checked = different_version
        with self.assertRaisesRegex(ValueError, "Syft version differs"):
            self.generate(central)
        receipt = json.loads((self.output / "generation.json").read_text())
        self.assertEqual(receipt["status"], "failed")
        self.assertFalse(list(self.output.glob("installed-path-*")))
        self.assertFalse(Path(self.env["GITHUB_OUTPUT"]).exists())

    def test_source_revision_and_colocated_helper_identity_precede_tool_loading(self):
        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(SBOM, "__file__", str(self.helper)),
            patch.object(SBOM.subprocess, "run", return_value=SimpleNamespace(stdout="b" * 40)),
            patch.object(SBOM.importlib.util, "module_from_spec") as load,
        ):
            with self.assertRaisesRegex(ValueError, "source revision differs"):
                SBOM.generate("projection", self.root, self.central_source, self.output)
        load.assert_not_called()
        self.assertFalse(self.output.exists())
        with patch.object(SBOM, "__file__", str(self.central_source)):
            with self.assertRaisesRegex(ValueError, "outside the checked-out source"):
                SBOM.generate("projection", self.root, self.central_source, self.output)

    def test_json_report_bound_and_symlink_checks_precede_parsing(self):
        path = self.base / "report.json"
        path.write_text('{"valid": true}')
        self.assertEqual(SBOM.read_document(path), {"valid": True})
        with self.assertRaises(ValueError):
            SBOM.read_document(path, limit=4)
        link = self.base / "report-link.json"
        link.symlink_to(path)
        with self.assertRaises(ValueError):
            SBOM.read_document(link)
        path.write_text("[]")
        with self.assertRaises(ValueError):
            SBOM.read_document(path)


class InstalledRuntimeAction(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name).resolve()
        self.binary = self.base / "bin"
        self.binary.mkdir()
        self.calls = self.base / "calls.jsonl"
        self.action = ACTION.read_text()
        self.script = textwrap.dedent(self.action.split("      run: |\n", 1)[1])
        stub = (
            "#!" + sys.executable + "\n"
            "import json, os, pathlib, sys\n"
            "name = pathlib.Path(sys.argv[0]).name\n"
            "args = sys.argv[1:]\n"
            "with open(os.environ['CALLS'], 'a') as target:\n"
            "    target.write(json.dumps([name, args]) + '\\n')\n"
            "if name == 'git' and args == ['rev-parse', 'HEAD']:\n"
            "    print(os.environ.get('OBSERVED_SOURCE', os.environ['SBOM_SOURCE']))\n"
            "    raise SystemExit(int(os.environ.get('GIT_SOURCE_EXIT', '0')))\n"
            "if name == 'git' and args[:1] == ['diff']:\n"
            "    raise SystemExit(int(os.environ.get('GIT_DIRTY', '0')))\n"
            "if name == 'curl':\n"
            "    pathlib.Path(args[args.index('--output') + 1])"
            ".write_text('offline scanner fixture')\n"
            "if name == 'sha256sum':\n"
            "    line = sys.stdin.read()\n"
            f"    assert line.startswith({SBOM.CENTRAL_SHA256!r} + '  ')\n"
            "    assert line.rstrip().endswith('/grype_scan.py')\n"
            "    raise SystemExit(int(os.environ.get('CHECKSUM_EXIT', '0')))\n"
            "if name == 'uv':\n"
            "    raise SystemExit(int(os.environ.get('UV_EXIT', '0')))\n"
        )
        for name in ("git", "curl", "sha256sum", "uv"):
            path = self.binary / name
            path.write_text(stub)
            path.chmod(0o700)
        self.env = {
            "PATH": str(self.binary) + os.pathsep + os.defpath,
            "RUNNER_TEMP": str(self.base),
            "SBOM_SOURCE": REVISION,
            "SBOM_OUTPUT": str(self.base / "evidence"),
            "CALLS": str(self.calls),
        }

    def tearDown(self):
        self.temporary.cleanup()

    def run_action(self, profile, **environment):
        return subprocess.run(
            ["/bin/bash", "-c", self.script],
            env={**self.env, "SBOM_PROFILE": profile, **environment},
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def recorded(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def test_closed_profiles_route_exact_frozen_overlays_and_preserve_native_default(self):
        self.assertIn("    default: publisher\n", self.action)
        for profile, overlays in (
            ("publisher", []),
            ("encoder", []),
            ("projection", ["--with", "pyarrow==26.0.1", "--with", "duckdb==2.0.1"]),
            ("gold", ["--with", "pyarrow==26.0.1"]),
        ):
            with self.subTest(profile=profile):
                if self.calls.exists():
                    self.calls.unlink()
                result = self.run_action(profile)
                self.assertEqual(result.returncode, 0, result.stderr)
                calls = self.recorded()
                self.assertEqual(calls[0][0], "git")
                self.assertLess(
                    next(i for i, value in enumerate(calls) if value[0] == "sha256sum"),
                    next(i for i, value in enumerate(calls) if value[0] == "uv"),
                )
                arguments = [value[1] for value in calls if value[0] == "uv"]
                self.assertEqual(len(arguments), 1)
                expected = [
                    "run",
                    "--project",
                    "tools/hf-release",
                    "--frozen",
                    "--python",
                    "3.15.2",
                    *overlays,
                    "python",
                ]
                self.assertEqual(arguments[0][: len(expected)], expected)
                if profile == "publisher":
                    self.assertEqual(arguments[0][len(expected)], "-")
                else:
                    self.assertEqual(arguments[0][len(expected)], SBOM.HELPER_PATH)
                    self.assertEqual(
                        arguments[0][len(expected) + 1 : len(expected) + 3],
                        ["--profile", profile],
                    )
                    self.assertIn(
                        [
                            "git",
                            [
                                "diff",
                                "--quiet",
                                "HEAD",
                                "--",
                                ".github/actions/publisher-runtime-sbom",
                            ],
                        ],
                        calls,
                    )

    def test_source_checksum_and_unknown_profile_failures_cannot_reach_inventory(self):
        for profile, changes in (
            ("projection", {"OBSERVED_SOURCE": "b" * 40}),
            ("projection", {"GIT_SOURCE_EXIT": "19"}),
            ("projection", {"CHECKSUM_EXIT": "1"}),
            ("projection", {"GIT_DIRTY": "1"}),
            ("unsupported; echo unsafe", {}),
        ):
            with self.subTest(profile=profile, changes=changes):
                if self.calls.exists():
                    self.calls.unlink()
                result = self.run_action(profile, **changes)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any(value[0] == "uv" for value in self.recorded()))

    def test_inventory_failure_is_propagated_without_falling_through_to_native_mode(self):
        result = self.run_action("gold", UV_EXIT="37")
        self.assertEqual(result.returncode, 37)
        self.assertEqual(sum(value[0] == "uv" for value in self.recorded()), 1)


class InstalledRuntimeArchive(unittest.TestCase):
    """Exercise the actual archive policy with source files and synthetic exclusions."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        spec = importlib.util.spec_from_file_location(
            "runtime_archive_validator", ROOT / "scripts/software_release.py"
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("the existing source archive validator cannot load")
        self.release = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.release)
        self.manifest, self.manifest_bytes = self.release.load_manifest(
            ROOT / self.release.MANIFEST
        )
        self.expected = {item["path"] for item in self.manifest["files"]}
        self.action_files = {
            ".github/actions/publisher-runtime-sbom/action.yml",
            ".github/actions/publisher-runtime-sbom/inventory.py",
        }
        self.assertEqual(
            {name for name in self.expected if name.startswith(".github/")},
            self.action_files,
        )
        # Copy only the reviewed catalogue/source list into a disposable hosted
        # fixture. No repository dataset, model weight or dependency is copied.
        for item in self.manifest["files"]:
            path = self.root / item["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / item["path"]).read_bytes())
            path.chmod(0o755 if item["mode"] == "100755" else 0o644)
        self.excluded = (
            ".github/actions/publisher-runtime-sbom/unreviewed.json",
            ".github/actions/other/action.yml",
            ".github/workflows/unreviewed.yml",
            "research/unreviewed-payload.tsv",
            "research/releases/unreviewed/source.zip",
            "scripts/unreviewed.py",
            "tools/hf-release/publisher.py",
            "tools/dense-retrieval/unreviewed.onnx",
        )
        for name in self.excluded:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic excluded sentinel\n")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, timeout=30)
        self.attributes = (self.root / ".gitattributes").read_text()

    def archive(self, format_name):
        subprocess.run(["git", "add", "."], cwd=self.root, check=True, timeout=30)
        tree = subprocess.check_output(
            ["git", "write-tree"], cwd=self.root, text=True, timeout=30
        ).strip()
        return subprocess.check_output(
            ["git", "archive", "--format=" + format_name, "--prefix=source/", tree],
            cwd=self.root,
            timeout=30,
        )

    def test_actual_zip_and_tar_export_only_the_two_action_sources_plus_the_existing_preview(self):
        self.assertIn("* export-ignore\n", self.attributes)
        self.release.check_tree(self.root, self.manifest, self.manifest_bytes)
        raw_zip = self.archive("zip")
        archive_path = self.root / "source-preview.zip"
        archive_path.write_bytes(raw_zip)
        receipt = self.release.check_zip(archive_path, self.manifest, self.manifest_bytes)
        self.assertEqual(receipt["file_count"], len(self.expected))
        self.assertFalse(receipt["rights_or_scientific_admission_verified"])
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
            files = {
                item.filename.removeprefix("source/")
                for item in archive.infolist()
                if not item.is_dir()
            }
            self.assertEqual(files, self.expected)
            for name in self.action_files:
                self.assertEqual(archive.read("source/" + name), (ROOT / name).read_bytes())
        archive_path.unlink()
        raw_tar = self.archive("tar")
        with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as archive:
            members = archive.getmembers()
            self.assertTrue(all(item.isfile() or item.isdir() for item in members))
            files = {item.name.removeprefix("source/") for item in members if item.isfile()}
            self.assertEqual(files, self.expected)
            self.assertTrue(self.action_files.isdisjoint(self.excluded))
            self.assertTrue(set(self.excluded).isdisjoint(files))
            for name in self.action_files:
                stream = archive.extractfile("source/" + name)
                self.assertIsNotNone(stream)
                with stream:
                    self.assertEqual(stream.read(), (ROOT / name).read_bytes())

    def test_missing_any_action_parent_or_file_rule_cannot_load_a_complete_action_bundle(self):
        for rule in (
            "/.github -export-ignore\n",
            "/.github/actions -export-ignore\n",
            "/.github/actions/publisher-runtime-sbom -export-ignore\n",
            "/.github/actions/publisher-runtime-sbom/action.yml -export-ignore\n",
            "/.github/actions/publisher-runtime-sbom/inventory.py -export-ignore\n",
        ):
            with self.subTest(rule=rule):
                self.assertEqual(self.attributes.count(rule), 1)
                (self.root / ".gitattributes").write_text(self.attributes.replace(rule, ""))
                with zipfile.ZipFile(io.BytesIO(self.archive("zip"))) as archive:
                    files = {
                        item.filename.removeprefix("source/")
                        for item in archive.infolist()
                        if not item.is_dir()
                    }
                self.assertFalse(self.action_files <= files)
        (self.root / ".gitattributes").write_text(self.attributes)


if __name__ == "__main__":
    unittest.main()
