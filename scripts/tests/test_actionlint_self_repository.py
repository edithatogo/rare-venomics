"""Verify the shared parser on calls to the reviewed self-repository workflow."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / ".github/actionlint.yaml"
CALLER = ".github/workflows/publish-hf.yml"
CALLER_SPELLINGS = (CALLER, "./" + CALLER)
REFERENCE = "$/.github/workflows/catalogue-source-refresh.yml"


class SelfRepositoryCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        found = shutil.which("actionlint")
        cls.tool = Path(found) if found else ROOT / "artifacts/tools/bin/actionlint"
        if not cls.tool.is_file():
            raise RuntimeError("the required pinned actionlint binary is unavailable")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / ".git").mkdir()
        (self.root / ".github/workflows").mkdir(parents=True)
        shutil.copyfile(CONFIG, self.root / ".github/actionlint.yaml")
        self.empty_config = self.root / "empty.yaml"
        self.empty_config.write_text("{}\n")

    def lint(self, reference=REFERENCE, *, path=CALLER, configured=True, extra=""):
        workflow = (
            "name: Self-repository compatibility fixture\n"
            "on: workflow_dispatch\n"
            "permissions:\n  contents: read\n"
            "jobs:\n  catalogue-discovery:\n"
            f"    uses: {reference}\n{extra}"
        )
        (self.root / path).write_text(workflow)
        arguments = [str(self.tool), "-shellcheck=", "-pyflakes="]
        if not configured:
            arguments += ["-config-file", str(self.empty_config)]
        arguments.append(path)
        return subprocess.run(
            arguments,
            cwd=self.root,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )

    def assert_current_call(self, workflow):
        remaining = workflow.split("\n  catalogue-discovery:\n", 1)[1]
        discovery = re.split(r"\n  [A-Za-z0-9_-]+:\n", remaining, maxsplit=1)[0]
        references = [
            line.removeprefix("    uses: ")
            for line in discovery.splitlines()
            if line.startswith("    uses: ")
        ]
        self.assertEqual(references, [REFERENCE])

    def test_current_workflow_uses_the_one_reviewed_immutable_reference(self):
        self.assert_current_call((ROOT / CALLER).read_text())

    def test_workflow_guard_rejects_altered_or_duplicate_references(self):
        workflow = (ROOT / CALLER).read_text()
        for replacement in (
            "./.github/workflows/catalogue-source-refresh.yml",
            REFERENCE + "@main",
            REFERENCE + "@" + "a" * 40,
            "edithatogo/rare-venomics/.github/workflows/catalogue-source-refresh.yml@main",
            REFERENCE + "\n    uses: ./.github/workflows/unreviewed.yml",
        ):
            with self.subTest(reference=replacement), self.assertRaises(AssertionError):
                self.assert_current_call(workflow.replace(REFERENCE, replacement, 1))

    def test_shared_parser_resolves_immutable_calls_without_exclusions(self):
        version = subprocess.check_output([str(self.tool), "-version"], text=True)
        self.assertEqual(version.splitlines()[0], "actionlint.kjanat.dev 1.17.1")
        target = self.root / ".github/workflows/catalogue-source-refresh.yml"
        target.write_text(
            "on: workflow_call\njobs:\n  check:\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - run: echo fixture\n"
        )
        for path in CALLER_SPELLINGS:
            for configured in (True, False):
                with self.subTest(path=path, configured=configured):
                    result = self.lint(path=path, configured=configured)
                    self.assertEqual(result.returncode, 0, result.stdout)

    def test_low_trust_call_requires_bounded_cache_access(self):
        self.lint()
        path = self.root / CALLER
        workflow = path.read_text().replace("on: workflow_dispatch", "on: issues")
        workflow = workflow.replace(
            REFERENCE, "example/project/.github/workflows/example.yml@" + "a" * 40
        )

        def check(text):
            path.write_text(text)
            return subprocess.run(
                [str(self.tool), "-shellcheck=", CALLER],
                cwd=self.root,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )

        rejected = check(workflow)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn("[cache-call-unrestricted]", rejected.stdout)
        for mode in ("read", "none"):
            result = check(workflow.replace("    uses:", f"    cache-mode: {mode}\n    uses:"))
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_changed_references_must_resolve(self):
        for reference in (
            "$/.github/workflows/unreviewed.yml",
            "$/.github/workflows/catalogue-source-refresh.yaml",
            "$/.github/workflows/../workflows/catalogue-source-refresh.yml",
        ):
            for path in CALLER_SPELLINGS:
                with self.subTest(reference=reference, path=path):
                    result = self.lint(reference, path=path)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertIn("[workflow-call]", result.stdout)

    def test_missing_reusable_workflow_is_rejected_in_another_caller(self):
        for path in (".github/workflows/other.yml", "./.github/workflows/other.yml"):
            with self.subTest(path=path):
                result = self.lint(path=path)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("[workflow-call]", result.stdout)

    def test_other_errors_in_the_approved_workflow_remain_failures(self):
        for path in CALLER_SPELLINGS:
            with self.subTest(path=path):
                result = self.lint(
                    path=path,
                    extra=(
                        "  invalid-context:\n"
                        "    runs-on: ubuntu-latest\n"
                        "    steps:\n"
                        "      - run: echo fixture\n"
                        "        if: ${{ unavailable.authority }}\n"
                    ),
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("[expression]", result.stdout)


if __name__ == "__main__":
    unittest.main()
