#!/usr/bin/env python3
"""Unit and negative-control tests for scripts/a03_universal_health_preflight.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import a03_universal_health_preflight as preflight  # noqa: E402


def _make_clean_repo(root: Path) -> None:
    """Create a minimal clean synthetic repository layout."""
    (root / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    (root / "research" / "releases" / "2026-01-01").mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(parents=True, exist_ok=True)

    (root / ".github" / "workflows" / "ci.yml").write_text(
        "name: CI\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-24.04\n",
        encoding="utf-8",
    )
    (root / "docs" / "guide.md").write_text("# Guide\n\nShort text.\n", encoding="utf-8")
    (root / "README.md").write_text(
        "# Project\n\n"
        "See [guide](docs/guide.md), [angle](<docs/guide.md#top>),\n"
        '[title](docs/guide.md "Guide"), [empty](),\n'
        "[ref-guide][Guide  Ref], [guide-collapsed][],\n"
        "[plain][unlinked-ref], [ext](https://example.com/a),\n"
        "and [anchor](#project).\n\n"
        "Inline code `[ignored](missing.md)` and `[x][bad]` are skipped.\n\n"
        "https://example.com/" + ("a" * 80) + "\n\n"
        "[ref-def]: https://example.com/" + ("b" * 80) + "\n"
        "[guide ref]: docs/guide.md\n"
        '[guide-collapsed]: <docs/guide.md#top> "Guide"\n'
        "[anchor-ref]: #project\n\n"
        "| Col1 | Col2 |\n"
        "| --- | --- |\n"
        "| " + ("x" * 90) + " | y |\n\n"
        "```sh\n"
        "# Not a heading inside backtick fence\n"
        "~~~not-a-closer\n" + ("longword " * 15).strip() + "\n"
        "[bad](missing.md)\n"
        "[fenced-ref]: missing.md\n"
        "```\n\n"
        "~~~\n"
        "# Inside tilde fence\n"
        "~~~\n\n"
        "## Tail Heading\n",
        encoding="utf-8",
    )
    (root / "data.json").write_text('{"a": 1, "b": {"c": 2}}\n', encoding="utf-8")
    (root / "script.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "empty.md").write_bytes(b"")
    (root / "empty.txt").write_bytes(b"")
    (root / "notes.log").write_bytes(b"no-eof-non-checked-ext")
    (root / "other.yml").write_text("key: value   \n", encoding="utf-8")
    (root / "research" / "releases" / "2026-01-01" / "frozen.json").write_bytes(
        b'{"dup": 1, "dup": 2}\r\n'
    )
    (root / "docs" / "blob.jpg").write_bytes(b"\xff\xd8\xff\x00binary")
    (root / "docs" / "archive.dat").write_bytes(preflight.GZIP_MAGIC + b"\x08\x00data")


class TestA03UniversalHealthPreflight(unittest.TestCase):
    def test_clean_repo_passes_with_zero_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            receipt = preflight.audit_repository(repo)
            self.assertEqual(receipt["audit_status"], "passed")
            self.assertEqual(receipt["summary"]["finding_count"], 0)
            self.assertEqual(receipt["source_revision"], "untracked-local")
            self.assertEqual(receipt["enumeration_method"], "filesystem_walk")
            self.assertFalse(receipt["promotes_a03"])
            self.assertFalse(receipt["promotes_milestones"])
            self.assertEqual(receipt["summary"]["skipped_immutable_releases"], 1)
            self.assertEqual(receipt["summary"]["skipped_binary_or_gzip"], 2)

    def test_missing_repo_root_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            with self.assertRaises(FileNotFoundError):
                preflight.audit_repository(missing)

    def test_git_repo_enumeration_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "gitrepo"
            repo.mkdir()
            (repo / "README.md").write_text("# Hi\n\nBody.\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
            )
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
            subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)

            receipt = preflight.audit_repository(repo)
            self.assertEqual(receipt["enumeration_method"], "git_ls_files")
            self.assertEqual(len(receipt["source_revision"]), 40)
            self.assertEqual(receipt["summary"]["finding_count"], 0)

            # Broken .git directory triggers graceful fallback to filesystem walk and untracked-local.
            fake_git = Path(tmp) / "fakegit"
            (fake_git / ".git").mkdir(parents=True)
            (fake_git / ".git" / "junk").write_text("x\n", encoding="utf-8")
            (fake_git / "README.md").write_text("# Hi\n\nBody.\n", encoding="utf-8")
            fallback = preflight.audit_repository(fake_git)
            self.assertEqual(fallback["enumeration_method"], "filesystem_walk")
            self.assertEqual(fallback["source_revision"], "untracked-local")
            self.assertEqual(fallback["summary"]["finding_count"], 0)

    def test_symlinks_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            (repo / "link.py").symlink_to(repo / "script.py")
            receipt = preflight.audit_repository(repo)
            self.assertEqual(receipt["summary"]["skipped_symlinks_or_gitlinks"], 1)
            self.assertEqual(receipt["summary"]["finding_count"], 0)

    def test_negative_missing_eof_newline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            (repo / ".github" / "workflows" / "ci.yml").write_bytes(b"name: CI\non: [push]")
            receipt = preflight.audit_repository(repo)
            codes = receipt["summary"]["findings_by_code"]
            self.assertEqual(codes, {"missing_eof_newline": 1})
            self.assertEqual(receipt["findings"][0]["path"], ".github/workflows/ci.yml")
            self.assertEqual(receipt["findings"][0]["line"], 2)

    def test_negative_crlf_nul_and_invalid_utf8(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            (repo / "crlf.py").write_bytes(b"a = 1\r\nb = 2\r\n")
            (repo / "nul.py").write_bytes(b"a = 1\x00\n")
            (repo / "bad.txt").write_bytes(b"bad\xff\xfe\n")
            receipt = preflight.audit_repository(repo)
            self.assertEqual(
                receipt["summary"]["findings_by_code"],
                {"crlf_line_ending": 1, "invalid_utf8": 1, "nul_byte_detected": 1},
            )

    def test_negative_json_duplicate_key_and_syntax_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            (repo / "dup.json").write_text(
                '{"a": 1, "nested": {"k": 1, "k": 2}}\n', encoding="utf-8"
            )
            (repo / "broken.json").write_text('{"a": }\n', encoding="utf-8")
            receipt = preflight.audit_repository(repo)
            self.assertEqual(
                receipt["summary"]["findings_by_code"],
                {"json_duplicate_key": 1, "json_syntax_error": 1},
            )

    def test_negative_json_non_standard_constants(self) -> None:
        for label, payload in (
            ("NaN", '{"metric": NaN}\n'),
            ("Infinity", '{"nested": [Infinity]}\n'),
            ("-Infinity", '{"nested": {"bound": -Infinity}}\n'),
        ):
            with self.subTest(constant=label), tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp) / "repo"
                _make_clean_repo(repo)
                (repo / "const.json").write_text(payload, encoding="utf-8")
                receipt = preflight.audit_repository(repo)
                self.assertEqual(receipt["audit_status"], "findings_recorded")
                self.assertEqual(
                    receipt["summary"]["findings_by_code"],
                    {"json_syntax_error": 1},
                )
                finding = receipt["findings"][0]
                self.assertEqual(finding["path"], "const.json")
                self.assertIsNone(finding["line"])
                self.assertIn(f"Non-standard JSON constant: {label}", finding["detail"])

    def test_negative_markdown_rules_and_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            # Missing EOF newline triggers both missing_eof_newline and md047.
            (repo / "docs" / "no_eof.md").write_bytes(b"# Title")
            # Multiple trailing newlines triggers md047.
            (repo / "docs" / "multi_eof.md").write_text("# Title\n\nBody.\n\n", encoding="utf-8")
            # MD022 missing blank before & after heading.
            (repo / "docs" / "headings.md").write_text(
                "# Title\nText directly after.\n## Sub\nMore text.\n",
                encoding="utf-8",
            )
            # MD013 overflow, broken local link, and path traversal.
            (repo / "docs" / "bad_links.md").write_text(
                "# Bad\n\n"
                + ("alpha " * 16).strip()
                + "\n\n"
                + "[broken](nope.md) and [escape](../../../outside.txt).\n",
                encoding="utf-8",
            )
            receipt = preflight.audit_repository(repo)
            by_code = receipt["summary"]["findings_by_code"]
            self.assertEqual(by_code["missing_eof_newline"], 1)
            self.assertEqual(by_code["md047_single_trailing_newline"], 2)
            self.assertEqual(by_code["md022_heading_blank_lines"], 3)
            self.assertEqual(by_code["md013_line_length"], 1)
            self.assertEqual(by_code["md_broken_local_link"], 1)
            self.assertEqual(by_code["md_link_path_traversal"], 1)

    def test_markdown_reference_links_valid_broken_and_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            # Valid conductor/index.md-style reference links resolve with zero findings.
            (repo / "conductor").mkdir()
            (repo / "conductor" / "index.md").write_text(
                "# Index\n\n"
                "The [Guide][clinical-info] and [guide-self][] are valid.\n\n"
                "[clinical-info]: ../docs/guide.md\n"
                "[guide-self]: ../docs/guide.md#guide\n",
                encoding="utf-8",
            )
            clean_receipt = preflight.audit_repository(repo)
            self.assertEqual(clean_receipt["audit_status"], "passed")
            self.assertEqual(clean_receipt["summary"]["finding_count"], 0)

            # Broken reference definition with usage and unused broken definition.
            (repo / "docs" / "broken_ref.md").write_text(
                "# Broken Ref\n\n"
                "See [guide][ref] and [orphan].\n\n"
                "[ref]: missing.md\n"
                "[unused]: also-missing.md\n",
                encoding="utf-8",
            )
            # Traversal reference definition with collapsed usage and unused traversal def.
            (repo / "docs" / "traversal_ref.md").write_text(
                "# Traversal Ref\n\n"
                "See [escape][].\n\n"
                "[escape]: ../../outside.md\n"
                "[unused-escape]: ../../../etc/hosts\n",
                encoding="utf-8",
            )
            receipt = preflight.audit_repository(repo)
            self.assertEqual(receipt["audit_status"], "findings_recorded")
            self.assertEqual(
                receipt["summary"]["findings_by_code"],
                {"md_broken_local_link": 3, "md_link_path_traversal": 3},
            )
            broken_lines = sorted(
                (f["path"], f["line"])
                for f in receipt["findings"]
                if f["code"] == "md_broken_local_link"
            )
            self.assertEqual(
                broken_lines,
                [
                    ("docs/broken_ref.md", 3),
                    ("docs/broken_ref.md", 5),
                    ("docs/broken_ref.md", 6),
                ],
            )
            traversal_lines = sorted(
                (f["path"], f["line"])
                for f in receipt["findings"]
                if f["code"] == "md_link_path_traversal"
            )
            self.assertEqual(
                traversal_lines,
                [
                    ("docs/traversal_ref.md", 3),
                    ("docs/traversal_ref.md", 5),
                    ("docs/traversal_ref.md", 6),
                ],
            )

    def test_negative_workflow_trailing_whitespace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            (repo / ".github" / "workflows" / "ci.yml").write_text(
                "name: CI \non: [push]\t\n",
                encoding="utf-8",
            )
            receipt = preflight.audit_repository(repo)
            self.assertEqual(
                receipt["summary"]["findings_by_code"],
                {"workflow_trailing_whitespace": 2},
            )

    def test_repo_configs_and_exemptions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            (repo / ".alint.yml").write_text("version: 1\n", encoding="utf-8")
            (repo / ".editorconfig").write_text("root = true\n", encoding="utf-8")
            (repo / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
            (repo / ".gitattributes").write_text(
                "# comment\n\nsingle_token\n* text=auto\n*.bin binary\ndocs/raw.txt -text\n",
                encoding="utf-8",
            )
            (repo / "docs" / "raw.txt").write_bytes(b"raw\r\nno-eof")
            (repo / "docs" / "ignored.md").write_text(
                "# Ignored\n" + ("word " * 25).strip() + "\n",
                encoding="utf-8",
            )
            (repo / ".markdownlintignore").write_text(
                "# skip\n\ndocs/ignored.md\n",
                encoding="utf-8",
            )
            (repo / ".markdownlint.json").write_text(
                json.dumps({"MD013": {"line_length": 100}}) + "\n",
                encoding="utf-8",
            )
            # 90-char prose line passes with MD013=100.
            (repo / "docs" / "wide.md").write_text(
                "# Wide\n\n" + ("word " * 17).strip() + "\n",
                encoding="utf-8",
            )
            frozen_bytes = b"# Frozen\n" + (b"word " * 25) + b"\n"
            (repo / "docs" / "frozen.md").write_bytes(frozen_bytes)
            manifest = {
                "schema_version": 1,
                "files": [
                    {"path": "docs/frozen.md", "sha256": hashlib.sha256(frozen_bytes).hexdigest()},
                    "not-a-dict-ignored",
                    {"path": 123, "sha256": "abc"},
                ],
            }
            (repo / preflight.IMMUTABLE_MARKDOWN_PATH).write_text(
                json.dumps(manifest) + "\n",
                encoding="utf-8",
            )

            receipt = preflight.audit_repository(repo)
            self.assertEqual(receipt["md013_limit"], 100)
            self.assertEqual(receipt["summary"]["finding_count"], 0)
            self.assertEqual(receipt["summary"]["skipped_immutable_markdown"], 2)
            self.assertEqual(receipt["summary"]["skipped_gitattributes_non_text"], 1)
            self.assertIn(".markdownlint.json", receipt["config_sources"])
            self.assertIn(".markdownlintignore", receipt["config_sources"])
            self.assertIn(".alint.yml", receipt["config_sources"])

            # Tampering with immutable Markdown triggers digest mismatch and MD checks.
            (repo / "docs" / "frozen.md").write_text("# Edited\nNo blank.\n", encoding="utf-8")
            tampered = preflight.audit_repository(repo)
            self.assertIn(
                "immutable_markdown_digest_mismatch", tampered["summary"]["findings_by_code"]
            )
            self.assertIn("md022_heading_blank_lines", tampered["summary"]["findings_by_code"])

    def test_malformed_configs_and_markdownlint_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _make_clean_repo(repo)
            # Non-dict .markdownlint.json is ignored gracefully.
            (repo / ".markdownlint.json").write_text("[]\n", encoding="utf-8")
            self.assertEqual(preflight.load_repo_config(repo).md013_limit, 80)
            # Non-dict MD013 entry.
            (repo / ".markdownlint.json").write_text('{"MD013": false}\n', encoding="utf-8")
            self.assertEqual(preflight.load_repo_config(repo).md013_limit, 80)
            # Invalid line_length type (bool).
            (repo / ".markdownlint.json").write_text(
                '{"MD013": {"line_length": true}}\n',
                encoding="utf-8",
            )
            self.assertEqual(preflight.load_repo_config(repo).md013_limit, 80)

            # Malformed immutable markdown manifest raises ValueError.
            (repo / preflight.IMMUTABLE_MARKDOWN_PATH).write_text("[]\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                preflight.audit_repository(repo)

            (repo / preflight.IMMUTABLE_MARKDOWN_PATH).write_text(
                '{"files": "not-a-list"}\n',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                preflight.audit_repository(repo)

    def test_reproduction_uses_original_audit_day_and_fresh_destination(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, first, again = [Path(tmp, name) for name in ("repo", "first", "second")]
            _make_clean_repo(repo)
            receipt = preflight.write_audit_artifacts(repo, first, audit_date="2028-02-29")
            report = (first / "README.md").read_text(encoding="utf-8")
            command = report.split("```sh\n")[1].split("```")[0]
            args = shlex.split(command.replace("\\\n", " "))[2:]
            self.assertNotIn("--overwrite", args)
            self.assertEqual(args[args.index("--audit-date") + 1], receipt["audit_date"])
            args[args.index("--out-dir") + 1] = str(again)
            with contextlib.chdir(repo):
                self.assertEqual(preflight.main(args), 0)
            for name in ("receipt.json", "review.json", "README.md"):
                self.assertEqual((first / name).read_bytes(), (again / name).read_bytes())
            for bad in ("2027-02-29", "20270101", "2027-01-01\n--overwrite"):
                target = Path(tmp, "unused")
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    preflight.write_audit_artifacts(repo, target, audit_date=bad)
                self.assertFalse(target.exists())
                with self.assertRaises(ValueError):
                    preflight.render_readme_markdown({**receipt, "audit_date": bad}, None)

    def test_reproduction_is_portable_and_preserves_exact_paths_in_receipts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            _make_clean_repo(repo)
            name = "f" * 90 + ".txt"
            directory = Path("d" * 78)
            (repo / directory).mkdir()
            (repo / directory / name).write_bytes(b"missing newline")
            # Preserve the short parent for an overlong basename. A blank
            # Markdown destination is local to the document.
            (repo / "docs" / name).write_bytes(b"missing newline")
            (repo / "docs" / "report.md").write_text("[here](  )\n", encoding="utf-8")
            exempt = "e" * 90 + ".txt"
            (repo / exempt).write_bytes(b"literal")
            (repo / ".gitattributes").write_text(f"{exempt} -text\n", encoding="utf-8")
            external = base / ("outside " * 10) / "report"
            receipt = preflight.write_audit_artifacts(repo, external)
            readme = (external / "README.md").read_text(encoding="utf-8")
            self.assertIn((directory / name).as_posix(), [x["path"] for x in receipt["findings"]])
            self.assertIn(exempt, receipt["gitattributes_non_text_exemptions"])
            self.assertIn("  `docs/`", readme.splitlines())
            self.assertEqual(receipt["summary"]["findings_by_code"], {"missing_eof_newline": 2})
            self.assertNotIn(str(base), readme)
            self.assertNotIn("outside ", readme)
            self.assertIn('--out-dir "${AUDIT_OUT:?', readme)
            self.assertTrue(all(len(line) <= 80 for line in readme.splitlines()))
            self.assertEqual(json.loads((external / "receipt.json").read_bytes()), receipt)

            fits = "r" * (80 - len("  --out-dir  \\"))
            choices = [fits, "docs/reports", fits + "a", "audit folder", "-copy", "../tmp"]
            for value in [*choices, "audit$DIR", "/external/path", "output's path"]:
                with self.subTest(value=value):
                    report = preflight.render_readme_markdown(receipt, value)
                    self.assertTrue(all(len(line) <= 80 for line in report.splitlines()))
                    if value in {fits, "docs/reports"}:
                        self.assertIn(f"  --out-dir {value} \\", report)
                        self.assertNotIn("AUDIT_OUT", report)
                    else:
                        self.assertIn("Set `AUDIT_OUT` to an absolute path", report)
                        self.assertNotIn(value, report)
                        self.assertIn('--out-dir "${AUDIT_OUT:?', report)

    def test_write_artifacts_readme_formatting_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            _make_clean_repo(repo)

            # Clean write inside repo_root.
            in_repo_out = repo / "out_clean"
            rec_clean = preflight.write_audit_artifacts(
                repo,
                in_repo_out,
                overwrite=False,
                source_revision="short",
            )
            self.assertEqual(rec_clean["audit_status"], "passed")
            readme_clean = (in_repo_out / "README.md").read_text(encoding="utf-8")
            for line in readme_clean.splitlines():
                self.assertLessEqual(len(line), 80, f"README line >80 chars: {line!r}")

            # Overwrite refusal without --overwrite.
            with self.assertRaises(FileExistsError):
                preflight.write_audit_artifacts(repo, in_repo_out, overwrite=False)

            # Overwrite allowed with --overwrite.
            preflight.write_audit_artifacts(repo, in_repo_out, overwrite=True)

            # Findings with very long nested directories, single & multiple files, root file,
            # and long .gitattributes exemption paths all render <=80 chars/line.
            long_dir = repo / ("a" * 40) / ("b" * 40)
            long_dir.mkdir(parents=True)
            (long_dir / "one.py").write_bytes(b"x = 1")
            (long_dir / "two.py").write_bytes(b"y = 2")
            (long_dir / "solo.txt").write_bytes(b"bad\xff\n")
            (repo / "root_no_eof.py").write_bytes(b"z = 3")
            (repo / ".gitattributes").write_text(
                "docs/short.txt -text\n" + ("a" * 40) + "/" + ("b" * 40) + "/exempt.txt -text\n",
                encoding="utf-8",
            )
            (repo / "docs" / "short.txt").write_bytes(b"skip")
            (long_dir / "exempt.txt").write_bytes(b"skip")

            out_outside = base / "out_findings"
            rec_dirty = preflight.write_audit_artifacts(repo, out_outside, overwrite=False)
            self.assertEqual(rec_dirty["audit_status"], "findings_recorded")
            readme_dirty = (out_outside / "README.md").read_text(encoding="utf-8")
            for line in readme_dirty.splitlines():
                self.assertLessEqual(len(line), 80, f"README line >80 chars: {line!r}")
            review = json.loads((out_outside / "review.json").read_text(encoding="utf-8"))
            self.assertEqual(review["receipt_binding"]["path"], "receipt.json")
            self.assertEqual(
                review["receipt_binding"]["sha256"],
                hashlib.sha256((out_outside / "receipt.json").read_bytes()).hexdigest(),
            )
            self.assertFalse(review["promotes_a03"])
            self.assertFalse(review["promotes_milestones"])

    def test_cli_subcommands_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            _make_clean_repo(repo)
            out_audit = base / "audit_out"
            out_ctrl = base / "ctrl_out"

            # Clean repo -> exit 0.
            self.assertEqual(
                preflight.main(
                    ["audit-repo", "--repo-root", str(repo), "--out-dir", str(out_audit)]
                ),
                0,
            )
            # Refusal without --overwrite -> exit 2.
            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                code = preflight.main(
                    ["audit-repo", "--repo-root", str(repo), "--out-dir", str(out_audit)]
                )
            self.assertEqual(code, 2)
            self.assertIn("Refusing to overwrite", stderr_buf.getvalue())

            # Dirty repo with --overwrite -> exit 1.
            (repo / "script.py").write_bytes(b"VALUE = 1")
            self.assertEqual(
                preflight.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(repo),
                        "--out-dir",
                        str(out_audit),
                        "--overwrite",
                    ]
                ),
                1,
            )

            # verify-controls -> exit 0, then exit 2 without --overwrite, then exit 1 on failed control.
            self.assertEqual(preflight.main(["verify-controls", "--out-dir", str(out_ctrl)]), 0)
            ctrl_data = json.loads((out_ctrl / "controls_receipt.json").read_text(encoding="utf-8"))
            self.assertTrue(ctrl_data["all_controls_passed"])
            self.assertFalse(ctrl_data["promotes_a03"])
            self.assertFalse(ctrl_data["promotes_milestones"])

            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    preflight.main(["verify-controls", "--out-dir", str(out_ctrl)]),
                    2,
                )

            with mock.patch.object(
                preflight,
                "run_control_suite",
                return_value={"all_controls_passed": False, "controls": []},
            ):
                self.assertEqual(
                    preflight.main(["verify-controls", "--out-dir", str(out_ctrl), "--overwrite"]),
                    1,
                )

    def test_qualification_readme_and_artifacts_on_repo(self) -> None:
        qual_dir = (
            REPO_ROOT / "research" / "qualification" / "a03-universal-health-preflight-2026-12-15"
        )
        if not qual_dir.is_dir():
            self.skipTest("Qualification directory not present")
        readme_text = (qual_dir / "README.md").read_text(encoding="utf-8")
        self.assertTrue(readme_text.endswith("\n"))
        self.assertFalse(readme_text.endswith("\n\n"))
        for idx, line in enumerate(readme_text.splitlines(), 1):
            self.assertLessEqual(len(line), 80, f"README.md:{idx} exceeds 80 chars")
        receipt_bytes = (qual_dir / "receipt.json").read_bytes()
        review = json.loads((qual_dir / "review.json").read_text(encoding="utf-8"))
        self.assertEqual(
            review["receipt_binding"]["sha256"],
            hashlib.sha256(receipt_bytes).hexdigest(),
        )
        self.assertFalse(review["promotes_a03"])
        self.assertFalse(review["promotes_milestones"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
