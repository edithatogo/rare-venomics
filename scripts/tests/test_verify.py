"""Regression checks for failure propagation and invalid execution dependencies."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bootstrap
import check_contracts
import hooks
import verify
from bootstrap import extract_binary, verified
from check_contracts import validate_graph
from verify import run_check


class VerificationContracts(unittest.TestCase):
    def test_history_gate_detects_a_merge_only_secret_after_its_removal(self):
        original_git = verify.git
        original_check = verify.run_check
        tooling = hooks.configured_tooling()
        hooks.validate_tooling(tooling)
        environment = {
            key: value for key, value in os.environ.items() if not key.startswith("GIT_")
        }
        environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()

            def git(*args):
                return subprocess.run(
                    ["git", "-C", str(root), *args],
                    env=environment,
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip()

            git("init", "--initial-branch=main")
            git("config", "user.name", "Merge history fixture")
            git("config", "user.email", "merge-fixture@example.invalid")
            git("config", "commit.gpgsign", "false")
            (root / ".gitignore").write_text("artifacts/\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "Baseline")
            git("switch", "-c", "side")
            (root / "side.txt").write_text("Side branch\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "Side change")
            git("switch", "main")
            (root / "main.txt").write_text("Main branch\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "Main change")
            git("merge", "--no-ff", "--no-commit", "side")
            # Construct a fictional canary; no usable credential is stored in source.
            canary = "ghp_" + hashlib.sha256(b"atlas-merge-only-canary").hexdigest()[:36]
            (root / "merge-only.txt").write_text(canary + "\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-m", "Merge with a synthetic canary")
            git("rm", "merge-only.txt")
            git("commit", "-m", "Remove the synthetic canary")
            artifacts = {
                "python-coverage": ("python-coverage.xml", "<coverage/>"),
                "rust-coverage-xml": ("rust-coverage.xml", "<coverage/>"),
                "rust-coverage": ("rust-lcov.info", "TN:fixture\n"),
                "sesame-rust-coverage": ("sesame-rust-lcov.info", "TN:fixture\n"),
                "sesame-rust-coverage-xml": ("sesame-rust-coverage.xml", "<coverage/>"),
                "python-advisories": ("python-sbom.json", '{"components":[]}'),
                "limma-consumer-contract": ("limma-contract.json", '{"status":"passed"}'),
            }

            def fixture_git(*args, root=root):
                return original_git(*args, root=root)

            def check(name, command, output, environment, *, expected=None):
                if name == "history-secrets":
                    config = output / "history-control.toml"
                    config.write_text("[extend]\nuseDefault = true\n")
                    without_merge_diffs = [
                        str(tooling.gitleaks),
                        "git",
                        ".",
                        "--log-opts=--all --full-history --no-ext-diff --no-textconv",
                        "--config",
                        str(config),
                        "--redact=100",
                        "--no-banner",
                    ]
                    control = original_check(
                        "history-without-merge-diffs",
                        without_merge_diffs,
                        output,
                        environment,
                        root=root,
                    )
                    self.assertEqual(control["exit_code"], 0)
                    self.assertEqual(command, [sys.executable, "scripts/hooks.py", "scan-history"])
                    with (
                        patch.object(hooks, "ROOT", root),
                        patch.object(hooks, "configured_tooling", return_value=tooling),
                        (output / "history-secrets.log").open("w") as log,
                        redirect_stdout(log),
                    ):
                        code = hooks.scan_history()
                    return {
                        "name": name,
                        "command": command,
                        "status": "failed" if code else "passed",
                        "exit_code": code,
                    }
                if name in (
                    "gitleaks-version",
                    "source-secrets",
                    "complete-history",
                ):
                    return original_check(
                        name, command, output, environment, expected=expected, root=root
                    )
                if name in artifacts:
                    filename, contents = artifacts[name]
                    (output / filename).write_text(contents, encoding="utf-8")
                return {"name": name, "command": command, "status": "passed", "exit_code": 0}

            with (
                patch.dict(os.environ, environment, clear=True),
                patch.object(verify, "ROOT", root),
                patch.object(verify, "git", side_effect=fixture_git),
                patch.object(verify, "run_check", side_effect=check),
                patch.object(sys, "argv", ["verify.py", "--deep", "--base", "HEAD"]),
                redirect_stdout(io.StringIO()),
            ):
                code = verify.main()
            output = root / "artifacts/verification/latest"
            receipt = json.loads((output / "receipt.json").read_text(encoding="utf-8"))
            log = (output / "history-secrets.log").read_text(encoding="utf-8")
            self.assertEqual(code, 1, log)
            self.assertEqual(receipt["failed_checks"], ["history-secrets"])
            history = json.loads(log)
            self.assertEqual(history["finding_count"], 1)
            self.assertEqual(
                history["findings"],
                [
                    {
                        "rule_id": "github-pat",
                        "line": 1,
                        "path_sha256": hashlib.sha256(b"merge-only.txt").hexdigest(),
                    }
                ],
            )
            self.assertNotIn(canary, log)
            self.assertNotIn("merge-only.txt", log)

    def test_missing_and_failing_commands_cannot_report_success(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            environment = dict(os.environ)
            missing = run_check("missing", [str(output / "missing-tool")], output, environment)
            failed = run_check(
                "failed", [sys.executable, "-c", "raise SystemExit(7)"], output, environment
            )
            version = run_check(
                "version",
                [sys.executable, "--version"],
                output,
                environment,
                expected="wrong-version",
            )
            self.assertEqual(
                [missing["exit_code"], failed["exit_code"], version["exit_code"]], [127, 7, 1]
            )
            self.assertTrue(all(item["status"] == "failed" for item in [missing, failed, version]))

    def test_pinned_versions_reject_near_matches_and_timeout(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            environment = dict(os.environ)
            for observed in ("18.30.1", "8.30.10", "8.30.1-beta", "8.30.1+local"):
                with (
                    self.subTest(observed=observed),
                    patch.object(verify.subprocess, "run") as execute,
                ):

                    def respond(command, observed=observed, **kwargs):
                        kwargs["stdout"].write(observed + "\n")
                        return subprocess.CompletedProcess(command, 0)

                    execute.side_effect = respond
                    result = run_check(
                        "version", ["gitleaks", "version"], output, environment, expected="8.30.1"
                    )
                    self.assertEqual(result["status"], "failed")
            with patch.object(
                verify.subprocess, "run", side_effect=subprocess.TimeoutExpired(["tool"], 1)
            ):
                result = run_check("timeout", ["tool"], output, environment, timeout=1)
            self.assertEqual(result["exit_code"], 124)

    def test_source_identity_includes_file_changes_and_broken_symlinks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "source.py"
            source.write_text("first\n")
            link = root / "broken-link"
            original_is_symlink = Path.is_symlink
            # Model a tracked broken link without requiring Windows symlink privileges.
            with (
                patch.object(verify, "git", return_value="source.py\0broken-link\0"),
                patch.object(
                    Path, "is_symlink", lambda path: path == link or original_is_symlink(path)
                ),
                patch.object(verify.os, "readlink", return_value="missing-one") as readlink,
            ):
                first = verify.source_hash(root)
                self.assertIn(link, verify.source_files(root))
                source.write_text("second\n")
                self.assertNotEqual(first, verify.source_hash(root))
                second = verify.source_hash(root)
                readlink.return_value = "missing-two"
                self.assertNotEqual(second, verify.source_hash(root))

    def test_initialization_failure_replaces_old_success_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "artifacts/verification/latest"
            output.mkdir(parents=True)
            receipt = output / "receipt.json"
            receipt.write_text(json.dumps({"status": "passed", "source_revision": "old"}))
            with (
                patch.object(verify, "ROOT", root),
                patch.object(verify, "git", return_value="new"),
                patch.object(verify, "source_hash", side_effect=OSError("unreadable source")),
                patch.object(sys, "argv", ["verify.py"]),
            ):
                with self.assertRaises(OSError):
                    verify.main()
            self.assertNotEqual(json.loads(receipt.read_text())["status"], "passed")

    def test_complete_harness_passes_only_with_fresh_successful_outputs(self):
        for scenario in (
            "success",
            "planning_docs",
            "planning_mixed",
            "planning_stacked",
            "planning_push",
            "stale_uv",
            "command_failure",
            "missing_tool",
            "missing_artifact",
            "missing_sesame_coverage",
            "sesame_test_failure",
            "source_changed",
        ):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                source = root / "source.py"
                source.write_text("original\n")
                output = root / "artifacts/verification/latest"
                output.mkdir(parents=True)
                (output / "receipt.json").write_text('{"status":"passed"}')
                (output / "python-coverage.xml").write_text("stale coverage")
                (output / "sesame-rust-coverage.xml").write_text("stale coverage")
                (output / "old.log").write_text("stale log")

                def git_info(*args, **kwargs):
                    if args[0] == "ls-files":
                        return "source.py\0"
                    return "a" * 40 if args == ("rev-parse", "HEAD") else ""

                versions = {
                    "rustc": f"rustc {bootstrap.RUST} (fixture)",
                    sys.executable: "Python 3.15.2",
                    "uv": (
                        "uv 0.13.13 (fixture)" if scenario == "stale_uv" else "uv 0.13.15 (fixture)"
                    ),
                    **{
                        name: f"{name} {version}" for name, version in bootstrap.CARGO_TOOLS.items()
                    },
                    **{name: values[0] for name, values in bootstrap.NATIVE_TOOLS.items()},
                }

                def execute(command, scenario=scenario, versions=versions, source=source, **kwargs):
                    if scenario == "missing_tool" and command[0] == "actionlint":
                        raise FileNotFoundError("missing fixture tool")
                    if "--version" in command or "-version" in command or "version" in command:
                        tool = (
                            "cargo-llvm-cov"
                            if command[0] == "cargo" and "llvm-cov" in command
                            else command[0]
                        )
                        kwargs["stdout"].write(versions[tool] + "\n")
                    if "scripts/check_contracts.py" in command:
                        if scenario == "command_failure":
                            return subprocess.CompletedProcess(command, 7)
                        if scenario == "source_changed":
                            source.write_text("changed during verification\n")
                    if (
                        "coverage" in command
                        and "xml" in command
                        and scenario != "missing_artifact"
                    ):
                        Path(command[command.index("-o") + 1]).write_text("<coverage />")
                    if scenario == "sesame_test_failure" and (
                        "test" in command and verify.SESAME_MANIFEST in command
                    ):
                        return subprocess.CompletedProcess(command, 7)
                    if "--output-path" in command:
                        target = Path(command[command.index("--output-path") + 1])
                        if not (
                            scenario == "missing_sesame_coverage"
                            and target.name == "sesame-rust-coverage.xml"
                        ):
                            target.write_text("TN:fresh\n")
                    if "pip_audit" in command:
                        Path(command[command.index("--output") + 1]).write_text('{"components":[]}')
                    if "scripts/qualify_limma.py" in command:
                        (Path(command[-1]) / "limma-contract.json").write_text(
                            '{"status":"passed"}'
                        )
                    return subprocess.CompletedProcess(command, 0)

                scope_environment = {
                    "VERIFY_PLANNING_PR": "1" if scenario.startswith("planning_") else "0",
                    "GITHUB_EVENT_NAME": "push" if scenario == "planning_push" else "pull_request",
                    "GITHUB_BASE_REF": "parent" if scenario == "planning_stacked" else "main",
                }
                with (
                    patch.dict(os.environ, scope_environment),
                    patch.object(
                        verify, "planning_docs_only", return_value=scenario != "planning_mixed"
                    ),
                    patch.object(verify, "ROOT", root),
                    patch.object(verify, "git", side_effect=git_info),
                    patch.object(
                        verify.platform, "platform", return_value="synthetic-test-platform"
                    ),
                    patch.object(
                        verify.platform, "machine", return_value="synthetic-test-architecture"
                    ),
                    patch.object(verify.subprocess, "run", side_effect=execute),
                    patch.object(sys, "argv", ["verify.py", "--deep"]),
                    redirect_stdout(io.StringIO()),
                ):
                    code = verify.main()
                receipt = json.loads((output / "receipt.json").read_text())
                passed = scenario == "success" or scenario.startswith("planning_")
                self.assertEqual(code, int(not passed))
                self.assertEqual(receipt["status"], "passed" if passed else "failed")
                self.assertEqual(receipt["source_revision"], "a" * 40)
                self.assertFalse(receipt["official_owner_device_accepted"])
                self.assertFalse((output / "old.log").exists())
                names = {item["name"] for item in receipt["checks"]}
                required = {
                    "rust-coverage",
                    "rust-clippy",
                    "rust-advisories",
                    "history-secrets",
                    "patch-coverage",
                    "python-advisories",
                    "limma-consumer-contract",
                    "sesame-rust-format",
                    "sesame-rust-clippy",
                    "sesame-rust-test-debug",
                    "sesame-rust-test-release",
                    "sesame-rust-doctests",
                    "sesame-rust-docs",
                    "sesame-rust-coverage",
                    "sesame-rust-coverage-xml",
                    "sesame-rust-advisories",
                    "sesame-rust-dependency-inventory",
                }
                self.assertTrue(required <= names)
                patch_check = next(
                    item for item in receipt["checks"] if item["name"] == "patch-coverage"
                )
                self.assertIn(str(output / "rust-coverage.xml"), patch_check["command"])
                self.assertIn(str(output / "sesame-rust-coverage.xml"), patch_check["command"])
                extra = {"rust-test-debug", "rust-test-release"}
                if scenario == "planning_docs":
                    self.assertFalse(extra & names)
                    self.assertEqual(set(receipt["not_applicable_checks"]), extra)
                    self.assertEqual(receipt["verification_scope"], "planning-docs-pr")
                else:
                    self.assertTrue(extra <= names)
                    self.assertEqual(receipt["not_applicable_checks"], [])
                    self.assertEqual(receipt["verification_scope"], "full")
                if scenario == "stale_uv":
                    self.assertIn("uv-version", receipt["failed_checks"])
                elif scenario == "missing_artifact":
                    self.assertFalse((output / "python-coverage.xml").exists())
                    self.assertIn("artifact-python-coverage.xml", receipt["failed_checks"])
                elif scenario == "missing_sesame_coverage":
                    self.assertFalse((output / "sesame-rust-coverage.xml").exists())
                    self.assertIn("artifact-sesame-rust-coverage.xml", receipt["failed_checks"])
                elif scenario == "sesame_test_failure":
                    self.assertIn("sesame-rust-test-debug", receipt["failed_checks"])
                elif scenario == "source_changed":
                    self.assertIn("source-unchanged", receipt["failed_checks"])

    def test_output_outside_verification_directory_is_rejected(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(sys, "argv", ["verify.py", "--output", folder]),
            redirect_stdout(io.StringIO()),
            patch("sys.stderr", new=io.StringIO()),
        ):
            with self.assertRaises(SystemExit) as raised:
                verify.main()
            self.assertEqual(raised.exception.code, 2)

    def test_cycles_and_missing_prerequisites_are_rejected(self):
        for graph in [
            [{"id": "A", "requires": ["B"], "status": "pending"}],
            [
                {"id": "A", "requires": ["B"], "status": "pending"},
                {"id": "B", "requires": ["A"], "status": "pending"},
            ],
            [
                {"id": "A", "requires": [], "status": "pending"},
                {"id": "A", "requires": [], "status": "pending"},
            ],
        ]:
            with self.assertRaises(ValueError):
                validate_graph(graph)

    def test_document_checks_reject_invalid_json_and_broken_links(self):
        for scenario in ("valid", "invalid_json", "broken_link"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "conductor").mkdir()
                (root / "conductor/dependencies.json").write_text(
                    json.dumps({"milestones": [{"id": "A", "requires": [], "status": "pending"}]})
                )
                (root / "data.json").write_text("{" if scenario == "invalid_json" else "{}")
                (root / "README.md").write_text(
                    "[data](missing.json)" if scenario == "broken_link" else "[data](data.json)"
                )
                names = "README.md\0data.json\0conductor/dependencies.json\0"
                with (
                    patch.object(check_contracts, "ROOT", root),
                    patch.object(check_contracts, "validate_repository") as packages,
                    patch.object(check_contracts.subprocess, "check_output", return_value=names),
                    redirect_stdout(io.StringIO()),
                ):
                    if scenario == "valid":
                        check_contracts.main()
                        packages.assert_called_once_with(root)
                    else:
                        with self.assertRaises(ValueError):
                            check_contracts.main()

    def test_tool_installation_rejects_wrong_hash_and_link_member(self):
        with self.assertRaises(ValueError):
            verified(b"unexpected", "0" * 64)
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode="w:gz") as archive:
            member = tarfile.TarInfo("gitleaks")
            member.type = tarfile.SYMTYPE
            member.linkname = "outside"
            archive.addfile(member)
        with self.assertRaises(ValueError):
            extract_binary(payload.getvalue(), "gitleaks", False)

    @staticmethod
    def native_fixture(system, machine, suffix):
        resources = {}
        tools = {}
        for name, (version, repository, _) in bootstrap.NATIVE_TOOLS.items():
            architecture = (
                "arm64" if machine == "arm64" else ("x64" if name == "gitleaks" else "amd64")
            )
            filename = f"{name}_{version}_{system}_{architecture}.{suffix}"
            executable = name + (".exe" if suffix == "zip" else "")
            payload = io.BytesIO()
            contents = f"fixture binary: {name}".encode()
            if suffix == "zip":
                with zipfile.ZipFile(payload, "w") as archive:
                    archive.writestr(executable, contents)
            else:
                with tarfile.open(fileobj=payload, mode="w:gz") as archive:
                    member = tarfile.TarInfo(executable)
                    member.size = len(contents)
                    archive.addfile(member, io.BytesIO(contents))
            binary_archive = payload.getvalue()
            manifest = f"{hashlib.sha256(binary_archive).hexdigest()}  {filename}\n".encode()
            base = f"https://github.com/{repository}/releases/download/v{version}"
            resources[f"{base}/{name}_{version}_checksums.txt"] = manifest
            resources[f"{base}/{filename}"] = binary_archive
            tools[name] = (version, repository, hashlib.sha256(manifest).hexdigest())
        return resources, tools

    def test_native_installation_uses_verified_platform_binaries(self):
        for system, machine, suffix in (
            ("linux", "x86_64", "tar.gz"),
            ("darwin", "arm64", "tar.gz"),
            ("windows", "AMD64", "zip"),
        ):
            with self.subTest(system=system), tempfile.TemporaryDirectory() as folder:
                resources, tools = self.native_fixture(system, machine, suffix)
                with (
                    patch.object(bootstrap.platform, "system", return_value=system),
                    patch.object(bootstrap.platform, "machine", return_value=machine),
                    patch.object(bootstrap, "NATIVE_TOOLS", tools),
                    patch.object(
                        bootstrap,
                        "urlopen",
                        side_effect=lambda url, resources=resources, **kwargs: io.BytesIO(
                            resources[url]
                        ),
                    ),
                    redirect_stdout(io.StringIO()),
                ):
                    bootstrap.install_native(Path(folder))
                for name in tools:
                    target = Path(folder) / (name + (".exe" if suffix == "zip" else ""))
                    self.assertEqual(target.read_bytes(), f"fixture binary: {name}".encode())

    def test_native_installation_rejects_tampering_and_unsupported_platforms(self):
        for kind in ("checksums.txt", "tar.gz"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as folder:
                resources, tools = self.native_fixture("linux", "x86_64", "tar.gz")
                altered = next(url for url in resources if url.endswith(kind))
                resources[altered] = b"tampered"
                with (
                    patch.object(bootstrap.platform, "system", return_value="Linux"),
                    patch.object(bootstrap.platform, "machine", return_value="x86_64"),
                    patch.object(bootstrap, "NATIVE_TOOLS", tools),
                    patch.object(
                        bootstrap,
                        "urlopen",
                        side_effect=lambda url, resources=resources, **kwargs: io.BytesIO(
                            resources[url]
                        ),
                    ),
                ):
                    with self.assertRaises(ValueError):
                        bootstrap.install_native(Path(folder))
                self.assertEqual(list(Path(folder).iterdir()), [])
        with (
            patch.object(bootstrap.platform, "system", return_value="unsupported"),
            patch.object(bootstrap, "urlopen") as download,
        ):
            with self.assertRaises(ValueError):
                bootstrap.install_native(Path("unused"))
            download.assert_not_called()

    def test_bootstrap_tool_failure_stops_native_installation(self):
        with (
            patch.object(sys, "argv", ["bootstrap.py"]),
            patch.object(
                bootstrap.subprocess,
                "run",
                side_effect=subprocess.CalledProcessError(1, ["rustup"]),
            ),
            patch.object(bootstrap, "install_native") as native,
        ):
            with self.assertRaises(subprocess.CalledProcessError):
                bootstrap.main()
            native.assert_not_called()

    def test_bootstrap_pins_each_cargo_tool_and_supports_native_only(self):
        for native_only in (False, True):
            with self.subTest(native_only=native_only), tempfile.TemporaryDirectory() as folder:
                arguments = ["bootstrap.py", "--bin-dir", folder]
                if native_only:
                    arguments.append("--native-only")
                with (
                    patch.object(sys, "argv", arguments),
                    patch.object(bootstrap.subprocess, "run") as execute,
                    patch.object(bootstrap, "install_native") as native,
                    patch.object(bootstrap, "install_engine") as context_engine,
                    redirect_stdout(io.StringIO()),
                ):
                    bootstrap.main()
                native.assert_called_once_with(Path(folder))
                context_engine.assert_called_once()
                if native_only:
                    execute.assert_not_called()
                else:
                    calls = [call.args[0] for call in execute.call_args_list]
                    self.assertEqual(
                        calls[0][:4], ["rustup", "toolchain", "install", bootstrap.RUST]
                    )
                    self.assertEqual(len(calls), 1 + len(bootstrap.CARGO_TOOLS))
                    for name, version in bootstrap.CARGO_TOOLS.items():
                        self.assertIn(
                            [
                                "cargo",
                                f"+{bootstrap.RUST}",
                                "install",
                                name,
                                "--locked",
                                "--version",
                                version,
                            ],
                            calls,
                        )


class MarkdownLineLengthTests(unittest.TestCase):
    def test_md013_allows_wrapped_prose_tables_link_defs_and_long_tokens(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "notes.md").write_text(
                "# Title\n\n"
                + "Short wrapped prose line.\n"
                + "https://example.invalid/"
                + ("a" * 80)
                + "\n"
                + "| "
                + ("cell " * 25)
                + "|\n"
                + "[ref]: https://example.invalid/"
                + ("b" * 70)
                + "\n",
                encoding="utf-8",
            )
            check_contracts.check_markdown_line_length(root, ["notes.md", "", "missing.md"])

    def test_md013_rejects_long_prose_and_checks_immutable_sha256(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / ".github").mkdir()
            long_line = ("word " * 20).strip() + "\n"
            immutable = root / "frozen.md"
            immutable.write_text(long_line, encoding="utf-8")
            digest = hashlib.sha256(long_line.encode("utf-8")).hexdigest()
            (root / ".github/health-immutable-markdown.json").write_text(
                json.dumps(
                    {"schema_version": 1, "files": [{"path": "frozen.md", "sha256": digest}]}
                ),
                encoding="utf-8",
            )
            check_contracts.check_markdown_line_length(root, ["frozen.md"])

            immutable.write_text(long_line + "edited\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"(?s)MD013.*frozen\.md:1"):
                check_contracts.check_markdown_line_length(root, ["frozen.md"])

    def test_md013_uses_git_ls_files_when_names_omitted(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "ok.md").write_text("# OK\n", encoding="utf-8")
            with patch.object(check_contracts.subprocess, "check_output", return_value="ok.md\0"):
                check_contracts.check_markdown_line_length(root)


if __name__ == "__main__":
    unittest.main()
