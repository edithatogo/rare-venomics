"""One reviewed self-repository call remains compatible with the pinned parser."""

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

    def test_pinned_parser_error_is_reproduced_and_only_then_accepted(self):
        version = subprocess.check_output([str(self.tool), "-version"], text=True)
        self.assertEqual(version.splitlines()[0], "1.7.12")
        for path in CALLER_SPELLINGS:
            with self.subTest(path=path):
                rejected = self.lint(path=path, configured=False)
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn(f'reusable workflow call "{REFERENCE}"', rejected.stdout)
                self.assertIn("[workflow-call]", rejected.stdout)
                accepted = self.lint(path=path)
                self.assertEqual(accepted.returncode, 0, accepted.stdout)

    def test_changed_references_do_not_match_the_compatibility_rule(self):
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

    def test_the_same_message_in_another_workflow_is_not_ignored(self):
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
