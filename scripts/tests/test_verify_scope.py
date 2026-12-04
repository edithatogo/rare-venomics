from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from verify_scope import planning_docs_only


class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.environment = {
            key: value for key, value in os.environ.items() if not key.startswith("GIT_")
        }
        self.environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic test")
        self.git("config", "user.email", "test@example.invalid")
        self.write("conductor/plan.md", "original")
        self.write("research/notes.md", "original")
        self.write("research/releases/note.md", "original")
        self.write("tools/catalogue/src/lib.rs", "original")
        self.git("add", ".")
        self.git("commit", "-qm", "initial")
        self.base = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *args: str) -> bytes:
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.environment)

    def write(self, name: str, content: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def test_only_regular_planning_documents_are_eligible(self):
        self.assertFalse(planning_docs_only(self.root, self.base))
        self.write("conductor/plan.md", "revised")
        self.write("research/new.md", "new")
        self.assertFalse(planning_docs_only(self.root, self.base))
        self.git("add", ".")
        self.assertTrue(planning_docs_only(self.root, self.base))
        self.git("commit", "-qm", "docs")
        self.assertTrue(planning_docs_only(self.root, self.base))
        self.write("tools/catalogue/src/lib.rs", "changed")
        self.assertFalse(planning_docs_only(self.root, self.base))

    def test_release_deletion_mode_and_unknown_paths_require_full(self):
        for path in ("research/releases/note.md", "conductor/dependencies.json", "unknown.md"):
            with self.subTest(path=path):
                self.git("reset", "--hard", self.base)
                self.write(path, "changed")
                self.git("add", ".")
                self.assertFalse(planning_docs_only(self.root, self.base))
        self.git("reset", "--hard", self.base)
        (self.root / "conductor/plan.md").unlink()
        self.assertFalse(planning_docs_only(self.root, self.base))
        self.git("reset", "--hard", self.base)
        self.git("update-index", "--chmod=+x", "conductor/plan.md")
        if os.name != "nt":
            (self.root / "conductor/plan.md").chmod(0o755)
        self.assertFalse(planning_docs_only(self.root, self.base))

    def test_submodule_changes_cannot_be_hidden_by_git_configuration(self):
        self.write("conductor/plan.md", "changed")
        self.git("add", ".")
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.base},vendor")
        self.git("config", "diff.ignoreSubmodules", "all")
        self.assertFalse(planning_docs_only(self.root, self.base))

    def test_missing_base_is_not_success(self):
        with self.assertRaises(subprocess.CalledProcessError):
            planning_docs_only(self.root, "0" * 40)
