#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the offline REUSE 3.3 and SPDX per-file rights auditor."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import a04_reuse_spdx_audit as audit  # noqa: E402


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class ReuseSpdxAuditTests(unittest.TestCase):
    """Positive, negative, edge-case, and CLI tests for a04_reuse_spdx_audit."""

    def test_actual_repository_audit_and_determinism(self) -> None:
        first = audit.audit_repository(REPO_ROOT)
        second = audit.audit_repository(REPO_ROOT)
        self.assertEqual(audit._dump_strict_json(first), audit._dump_strict_json(second))
        self.assertTrue(first["all_checks_passed"], first["findings"])
        self.assertFalse(first["promotes_a04_a06"])
        self.assertFalse(first["admits_real_cohorts"])
        self.assertEqual(first["counts"]["finding_count"], 0)
        self.assertTrue(first["license_files"]["byte_identical"])
        self.assertEqual(
            first["license_files"]["root_license_sha256"],
            first["license_files"]["licenses_apache_sha256"],
        )
        self.assertEqual(first["reuse_toml"]["version"], 1)
        self.assertGreaterEqual(first["reuse_toml"]["annotation_count"], 5)

        rb = first["rights_boundary_checks"]
        self.assertTrue(rb["hgnc_gene_references"]["passed"])
        self.assertEqual(rb["hgnc_gene_references"]["resolved"], "CC0-1.0")
        self.assertTrue(rb["initial_disease_crosswalk"]["passed"])
        self.assertEqual(rb["initial_disease_crosswalk"]["resolved"], "CC-BY-4.0")
        self.assertTrue(rb["releases_probe"]["not_apache_2_0"])
        self.assertEqual(rb["releases_probe"]["resolved"], "LicenseRef-SourceSpecific")
        self.assertGreater(rb["releases_files_checked"], 0)
        self.assertEqual(rb["releases_apache_conflations"], 0)
        self.assertEqual(rb["releases_uncovered"], 0)
        self.assertTrue(rb["qualification_probe"]["not_apache_2_0"])
        self.assertEqual(rb["qualification_probe"]["resolved"], "LicenseRef-SourceSpecific")

        cov = first["coverage_summary"]
        self.assertGreater(cov["scripts_files_checked"], 0)
        self.assertGreater(cov["workflow_files_checked"], 0)
        self.assertEqual(cov["scripts_uncovered"], 0)
        self.assertEqual(cov["workflow_uncovered"], 0)
        self.assertEqual(cov["scripts_mismatched"], 0)
        self.assertEqual(cov["workflow_mismatched"], 0)
        self.assertEqual(cov["code_coverage_ratio"], 1.0)
        self.assertEqual(cov["scripts_reviewed_method_covered"], 3)
        self.assertEqual(cov["total_code_files_reviewed_method_covered"], 3)
        self.assertEqual(
            cov["total_code_files_apache_covered"] + 3,
            cov["total_code_files_covered"],
        )
        self.assertEqual(cov["total_code_files_covered"], cov["total_code_files_checked"])

    def test_only_named_native_references_have_reviewed_gpl_coverage(self) -> None:
        self.assertEqual(
            audit.REVIEWED_METH_ENRICHMENT_PATHS,
            {
                "scripts/tests/meth_enrichment_reference.R",
                "scripts/tests/meth_enrichment_known_truth.R",
                "scripts/tests/kabuki_enrichment_reference.R",
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            for relative in audit.REVIEWED_METH_ENRICHMENT_PATHS:
                _write(root / relative, "# SPDX-License-Identifier: GPL-2.0-only\n")
            report = audit.audit_repository(root)
            self.assertTrue(report["all_checks_passed"], report["findings"])
            coverage = report["coverage_summary"]
            self.assertEqual(coverage["scripts_reviewed_method_covered"], 3)
            self.assertEqual(coverage["total_code_files_reviewed_method_covered"], 3)
            self.assertEqual(coverage["scripts_apache_covered"], 1)
            self.assertEqual(coverage["workflow_apache_covered"], 1)
            self.assertEqual(coverage["total_code_files_apache_covered"], 2)
            self.assertEqual(coverage["total_code_files_covered"], 5)
            self.assertEqual(coverage["code_coverage_ratio"], 1.0)

    def test_native_references_wrong_or_missing_original_notice_is_rejected(self) -> None:
        for relative in sorted(audit.REVIEWED_METH_ENRICHMENT_PATHS):
            for notice in (
                "",
                "Apache-2.0",
                "GPL-2.0-or-later",
                "GPL-3.0-only",
                "GPL-2.0-only OR MIT",
                "GPL-2.0-only\n# SPDX-License-Identifier: Apache-2.0",
            ):
                with (
                    self.subTest(path=relative, notice=notice),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    root = Path(tmp)
                    audit._make_valid_fixture(root)
                    _write(root / relative, f"# SPDX-License-Identifier: {notice}\n")
                    report = audit.audit_repository(root)
                    self.assertFalse(report["all_checks_passed"])
                    mismatches = [
                        item["path"]
                        for item in report["findings"]
                        if item["code"] == "code_license_mismatch"
                    ]
                    self.assertEqual(mismatches, [relative])
                    self.assertEqual(
                        report["coverage_summary"]["scripts_reviewed_method_covered"], 0
                    )

    def test_companion_or_toml_override_cannot_hide_reference_relicensing(self) -> None:
        for relative in sorted(audit.REVIEWED_METH_ENRICHMENT_PATHS):
            for override in ("companion", "toml"):
                with (
                    self.subTest(path=relative, override=override),
                    tempfile.TemporaryDirectory() as tmp,
                ):
                    root = Path(tmp)
                    audit._make_valid_fixture(root)
                    path = root / relative
                    _write(path, "# SPDX-License-Identifier: GPL-3.0-only\n")
                    if override == "companion":
                        _write(
                            Path(str(path) + ".license"), "SPDX-License-Identifier: GPL-2.0-only\n"
                        )
                    else:
                        reuse = root / "REUSE.toml"
                        _write(
                            reuse,
                            reuse.read_text(encoding="utf-8")
                            + "\n[[annotations]]\n"
                            + f'path = "{relative}"\n'
                            + 'precedence = "toml"\n'
                            + 'SPDX-FileCopyrightText = "Synthetic mutation"\n'
                            + 'SPDX-License-Identifier = "GPL-2.0-only"\n'
                            + 'SPDX-FileComment = "Intentional override failure control."\n',
                        )
                    report = audit.audit_repository(root)
                    self.assertFalse(report["all_checks_passed"])
                    mismatches = [
                        item
                        for item in report["findings"]
                        if item["code"] == "code_license_mismatch"
                    ]
                    self.assertEqual(len(mismatches), 1)
                    self.assertEqual(mismatches[0]["path"], relative)
                    self.assertIn("original notice matches=False", mismatches[0]["detail"])

    def test_gpl_exception_cannot_expand_by_name_directory_or_workflow(self) -> None:
        other_paths = (
            "scripts/meth_enrichment_reference.R",
            "scripts/tests/sub/meth_enrichment_reference.R",
            "scripts/tests/meth_enrichment_reference.R.backup",
            "scripts/tests/meth_enrichment_reference_v2.R",
            ".github/workflows/meth_enrichment_reference.R",
            "scripts/meth_enrichment_known_truth.R",
            "scripts/tests/sub/meth_enrichment_known_truth.R",
            "scripts/tests/meth_enrichment_known_truth.R.backup",
            "scripts/tests/meth_enrichment_known_truth_v2.R",
            ".github/workflows/meth_enrichment_known_truth.R",
            "scripts/kabuki_enrichment_reference.R",
            "scripts/tests/sub/kabuki_enrichment_reference.R",
            "scripts/tests/kabuki_enrichment_reference.R.backup",
            "scripts/tests/kabuki_enrichment_reference_v2.R",
            ".github/workflows/kabuki_enrichment_reference.R",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            for relative in (*audit.REVIEWED_METH_ENRICHMENT_PATHS, *other_paths):
                _write(root / relative, "# SPDX-License-Identifier: GPL-2.0-only\n")
            report = audit.audit_repository(root)
            self.assertFalse(report["all_checks_passed"])
            mismatches = {
                item["path"]
                for item in report["findings"]
                if item["code"] == "code_license_mismatch"
            }
            self.assertEqual(mismatches, set(other_paths))
            self.assertEqual(report["coverage_summary"]["scripts_reviewed_method_covered"], 3)
            self.assertEqual(report["coverage_summary"]["workflow_mismatched"], 3)

    def test_verify_controls_and_cli_subcommands(self) -> None:
        controls = audit.run_verify_controls()
        self.assertTrue(controls["all_controls_passed"], controls["controls"])
        self.assertEqual(controls["control_count"], controls["passed_count"])
        self.assertFalse(controls["promotes_a04_a06"])

        with tempfile.TemporaryDirectory() as tmp:
            out_controls = Path(tmp) / "controls.json"
            self.assertEqual(audit.main(["verify-controls", "--output", str(out_controls)]), 0)
            loaded = json.loads(out_controls.read_text(encoding="utf-8"))
            self.assertTrue(loaded["all_controls_passed"])

            out_repo = Path(tmp) / "repo.json"
            self.assertEqual(
                audit.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(REPO_ROOT),
                        "--output",
                        str(out_repo),
                        "--check",
                    ]
                ),
                0,
            )
            loaded_repo = json.loads(out_repo.read_text(encoding="utf-8"))
            self.assertTrue(loaded_repo["all_checks_passed"])

            # Stdout emission without --output.
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = audit.main(["audit-repo", "--repo-root", str(REPO_ROOT)])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads(buf.getvalue())["all_checks_passed"])

            # Failing --check returns 1; without --check returns 0.
            empty_dir = Path(tmp) / "empty_repo"
            empty_dir.mkdir()
            fail_out = Path(tmp) / "fail.json"
            self.assertEqual(
                audit.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(empty_dir),
                        "--output",
                        str(fail_out),
                        "--check",
                    ]
                ),
                1,
            )
            self.assertEqual(
                audit.main(
                    ["audit-repo", "--repo-root", str(empty_dir), "--output", str(fail_out)]
                ),
                0,
            )

        with mock.patch.object(
            audit,
            "run_verify_controls",
            return_value={"all_controls_passed": False, "controls": []},
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(audit.main(["verify-controls"]), 1)

    def test_helpers_and_glob_compiler(self) -> None:
        self.assertIsNone(audit._as_nonempty_str(123))
        self.assertIsNone(audit._as_nonempty_str("   "))
        self.assertEqual(audit._as_nonempty_str(" ok "), "ok")

        self.assertIsNone(audit._as_nonempty_str_tuple(123))
        self.assertIsNone(audit._as_nonempty_str_tuple([]))
        self.assertIsNone(audit._as_nonempty_str_tuple(["ok", " "]))
        self.assertEqual(audit._as_nonempty_str_tuple("a"), ("a",))
        self.assertEqual(audit._as_nonempty_str_tuple(["a", "b"]), ("a", "b"))

        pat_any_dir = audit._glob_to_regex("**/foo.py")
        self.assertIsNotNone(pat_any_dir.fullmatch("foo.py"))
        self.assertIsNotNone(pat_any_dir.fullmatch("a/b/foo.py"))
        self.assertIsNone(pat_any_dir.fullmatch("bar.py"))

        pat_tree = audit._glob_to_regex("/scripts/**")
        self.assertIsNotNone(pat_tree.fullmatch("scripts/a.py"))
        self.assertIsNotNone(pat_tree.fullmatch("scripts/sub/a.py"))
        self.assertIsNone(pat_tree.fullmatch("scripts_extra/a.py"))

        pat_double_star_mid = audit._glob_to_regex("a**b")
        self.assertIsNotNone(pat_double_star_mid.fullmatch("a/x/y/b"))

        pat_star_q = audit._glob_to_regex("research/*.m?")
        self.assertIsNotNone(pat_star_q.fullmatch("research/doc.md"))
        self.assertIsNone(pat_star_q.fullmatch("research/sub/doc.md"))

    def test_reuse_33_precedence_closest_toml_and_aggregate(self) -> None:
        tag = "SPDX-License-Identifier"

        # 1. `closest` precedence: embedded SPDX notice (MIT) overrides TOML Apache-2.0.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            _write(root / "scripts" / "embedded_mit.py", f"# {tag}: MIT\nprint('hi')\n")
            _write(root / ".github" / "workflows" / "mit.yml", f"# {tag}: MIT\nname: MIT\n")
            report = audit.audit_repository(root)
            self.assertFalse(report["all_checks_passed"])
            mismatch_paths = {
                item["path"]: item["detail"]
                for item in report["findings"]
                if item["code"] == "code_license_mismatch"
            }
            self.assertIn("scripts/embedded_mit.py", mismatch_paths)
            self.assertIn("'MIT'", mismatch_paths["scripts/embedded_mit.py"])
            self.assertIn(".github/workflows/mit.yml", mismatch_paths)
            self.assertIn("'MIT'", mismatch_paths[".github/workflows/mit.yml"])

        # 2. `closest` precedence: companion `<file>.license` overrides both file and TOML.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            _write(root / "scripts" / "companion.py", f"# {tag}: Apache-2.0\n")
            _write(root / "scripts" / "companion.py.license", f"{tag}: MIT\n")
            # Invalid UTF-8 bytes in a script are safely decoded with errors="replace".
            (root / "scripts" / "binary_comment.py").write_bytes(
                b"# \xff\xfe non-utf8 comment\n# " + tag.encode() + b": Apache-2.0\n"
            )
            report = audit.audit_repository(root)
            self.assertFalse(report["all_checks_passed"])
            mismatch_paths = [
                item["path"]
                for item in report["findings"]
                if item["code"] == "code_license_mismatch"
            ]
            self.assertEqual(mismatch_paths, ["scripts/companion.py"])
            # Companion `.license` file itself is not counted as a separate script.
            self.assertEqual(report["coverage_summary"]["scripts_files_checked"], 3)

        # 3. `toml` precedence: REUSE.toml overrides embedded MIT notice.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            reuse_text = (root / "REUSE.toml").read_text(encoding="utf-8")
            _write(
                root / "REUSE.toml",
                reuse_text.replace('precedence = "closest"', 'precedence = "toml"', 1),
            )
            _write(root / "scripts" / "forced_toml.py", f"# {tag}: MIT\n")
            report = audit.audit_repository(root)
            self.assertTrue(report["all_checks_passed"], report["findings"])

        # 4. `aggregate` precedence: combines embedded notice and TOML annotation.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            reuse_text = (root / "REUSE.toml").read_text(encoding="utf-8")
            _write(
                root / "REUSE.toml",
                reuse_text.replace('precedence = "closest"', 'precedence = "aggregate"', 1),
            )
            _write(root / "scripts" / "agg_mit.py", f"// {tag}: MIT\n")
            _write(root / "scripts" / "agg_same.py", f"# {tag}: Apache-2.0\n")
            # Blank identifier line after comment marker is ignored cleanly.
            _write(root / "scripts" / "agg_blank.py", f"# {tag}:    \n")
            report = audit.audit_repository(root)
            self.assertFalse(report["all_checks_passed"])
            mismatches = [
                item for item in report["findings"] if item["code"] == "code_license_mismatch"
            ]
            self.assertEqual(len(mismatches), 1)
            self.assertEqual(mismatches[0]["path"], "scripts/agg_mit.py")
            self.assertIn("Apache-2.0 AND MIT", mismatches[0]["detail"])

        # 5. Direct helper check for nonexistent/symlinked file returns empty tuple.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(audit._extract_spdx_identifiers(root / "missing.py"), ())

    def test_reuse_toml_validation_errors(self) -> None:
        # Invalid TOML syntax.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            _write(root / "REUSE.toml", "version = [\n")
            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("invalid_reuse_toml", codes)

        # Invalid UTF-8 bytes in REUSE.toml.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            (root / "REUSE.toml").write_bytes(bytes([0xFF, 0xFE, 0x00]))
            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("invalid_reuse_toml", codes)

        # Boolean version (True is int subclass in Python; must be rejected) + empty annotations.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            _write(root / "REUSE.toml", "version = true\nannotations = []\n")
            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("invalid_reuse_version", codes)
            self.assertIn("missing_or_empty_annotations", codes)
            self.assertIsNone(report["reuse_toml"]["version"])

        # Malformed annotation entries, missing required fields, bad precedence, missing comment.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            _write(root / "REUSE.toml", 'version = 1\nannotations = ["not-a-table"]\n')
            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("invalid_annotation_entry", codes)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            _write(
                root / "REUSE.toml",
                (
                    "version = 1\n\n"
                    "[[annotations]]\n"
                    'path = ""\n'
                    'precedence = "bogus"\n\n'
                    "[[annotations]]\n"
                    'path = "research/releases/**"\n'
                    'SPDX-FileCopyrightText = ["A", "B"]\n'
                    'SPDX-License-Identifier = "LicenseRef-SourceSpecific"\n'
                    'precedence = "toml"\n'
                ),
            )
            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("missing_or_invalid_path", codes)
            self.assertIn("missing_spdx_license_identifier", codes)
            self.assertIn("missing_spdx_copyright_text", codes)
            self.assertIn("invalid_precedence", codes)
            self.assertIn("missing_external_license_provenance_comment", codes)

    def test_license_file_and_rights_boundary_and_code_coverage_edges(self) -> None:
        # Missing root LICENSE and LICENSES/Apache-2.0.txt.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            (root / "LICENSE").unlink()
            (root / "LICENSES" / "Apache-2.0.txt").unlink()
            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("missing_root_license", codes)
            self.assertIn("missing_licenses_apache_text", codes)
            self.assertFalse(report["license_files"]["byte_identical"])

        # Uncovered releases + qualification + wrong HGNC/crosswalk + non-Apache workflow + skips.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit._make_valid_fixture(root)
            _write(
                root / "REUSE.toml",
                (
                    "version = 1\n\n"
                    "[[annotations]]\n"
                    'path = "scripts/**"\n'
                    'SPDX-FileCopyrightText = "Rare Venomics contributors"\n'
                    'SPDX-License-Identifier = "Apache-2.0"\n\n'
                    "[[annotations]]\n"
                    'path = ".github/workflows/**"\n'
                    'SPDX-FileCopyrightText = "Wrong"\n'
                    'SPDX-License-Identifier = "CC0-1.0"\n'
                    'SPDX-FileComment = "Intentional negative test."\n\n'
                    "[[annotations]]\n"
                    'path = "research/qualification/**"\n'
                    'SPDX-FileCopyrightText = "Wrong"\n'
                    'SPDX-License-Identifier = "Apache-2.0"\n'
                ),
            )
            _write(root / "scripts" / "__pycache__" / "ignored.py", "x = 1\n")
            _write(root / "scripts" / "compiled.pyc", "binary\n")
            (root / "scripts" / "link.py").symlink_to(root / "scripts" / "example.py")

            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("rights_conflation_hgnc", codes)
            self.assertIn("rights_conflation_disease_crosswalk", codes)
            self.assertIn("uncovered_releases_path", codes)
            self.assertIn("rights_conflation_qualification", codes)
            self.assertIn("code_license_mismatch", codes)
            self.assertEqual(report["coverage_summary"]["scripts_files_checked"], 1)
            self.assertEqual(report["coverage_summary"]["workflow_mismatched"], 1)

        # Uncovered qualification probe and missing scripts/workflows directories.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            license_text = "Apache License\nVersion 2.0\n"
            _write(root / "LICENSE", license_text)
            _write(root / "LICENSES" / "Apache-2.0.txt", license_text)
            _write(
                root / "REUSE.toml",
                (
                    "version = 1\n\n"
                    "[[annotations]]\n"
                    f'path = "{audit.HGNC_REL_PATH}"\n'
                    'SPDX-FileCopyrightText = "HGNC"\n'
                    'SPDX-License-Identifier = "CC0-1.0"\n'
                    'SPDX-FileComment = "HGNC."\n\n'
                    "[[annotations]]\n"
                    f'path = "{audit.CROSSWALK_REL_PATH}"\n'
                    'SPDX-FileCopyrightText = "MONDO"\n'
                    'SPDX-License-Identifier = "CC-BY-4.0"\n'
                    'SPDX-FileComment = "MONDO."\n\n'
                    "[[annotations]]\n"
                    'path = "research/releases/**"\n'
                    'SPDX-FileCopyrightText = "Source"\n'
                    'SPDX-License-Identifier = "LicenseRef-SourceSpecific"\n'
                    'SPDX-FileComment = "Releases."\n'
                ),
            )
            report = audit.audit_repository(root)
            codes = {item["code"] for item in report["findings"]}
            self.assertIn("uncovered_qualification_path", codes)
            self.assertEqual(report["coverage_summary"]["total_code_files_checked"], 0)
            self.assertEqual(report["coverage_summary"]["code_coverage_ratio"], 0.0)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
