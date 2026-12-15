#!/usr/bin/env python3
"""Unit tests for offline OpenSSF CII readiness auditor and Renovate Issue #18 triage."""

from __future__ import annotations

import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cii_renovate_readiness as cii  # noqa: E402

SAMPLE_SHA = "a" * 40


class TestRealRepositoryAudit(unittest.TestCase):
    """Verify read-only inspection against the live rare-venomics repository."""

    def test_real_repo_cii_audit_has_zero_fabricated_passes(self) -> None:
        report = cii.audit_cii_readiness(REPO_ROOT)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["repository"], "edithatogo/rare-venomics")
        self.assertRegex(report["source_revision"], r"^[0-9a-f]{40}$")
        self.assertEqual(
            report["guarantees"],
            {
                "cii_badge_claimed": False,
                "external_controls_verified": False,
                "fabricated_passes": 0,
                "offline_audit_only": True,
            },
        )

        by_id = {item["criterion_id"]: item for item in report["criteria"]}
        for local_id in (
            "license_osi",
            "security_policy",
            "contributing_guide",
            "automated_test_suite",
            "static_analysis_sast",
            "dependency_pinning",
            "public_version_control",
        ):
            self.assertEqual(by_id[local_id]["status"], "evidenced_locally", msg=local_id)

        for manual_id in (
            "external_cii_badge_registration",
            "maintainer_mfa_verification",
        ):
            self.assertEqual(
                by_id[manual_id]["status"],
                "manual_owner_action_required",
                msg=manual_id,
            )
            self.assertFalse(by_id[manual_id]["details"]["automated_verification_possible"])

        self.assertEqual(report["summary"]["evidenced_locally"], 7)
        self.assertEqual(report["summary"]["gap_detected"], 0)
        self.assertEqual(report["summary"]["manual_owner_action_required"], 2)
        self.assertEqual(report["summary"]["total_criteria"], 9)

        audited_paths = {entry["path"]: entry for entry in report["audited_files"]}
        for required_path in cii.FIXED_AUDIT_PATHS:
            self.assertIn(required_path, audited_paths)
            self.assertTrue(audited_paths[required_path]["exists"])
            self.assertRegex(audited_paths[required_path]["sha256"], r"^[0-9a-f]{64}$")

    def test_real_repo_renovate_issue18_triage_dispositions(self) -> None:
        triage = cii.evaluate_renovate_triage(REPO_ROOT, source_revision=SAMPLE_SHA)
        self.assertEqual(triage["dashboard"]["source_mode"], "bundled_issue18_snapshot")
        self.assertEqual(triage["dashboard"]["issue_number"], 18)
        self.assertEqual(triage["summary"]["total_updates"], 16)
        self.assertEqual(triage["summary"]["by_section"]["pending_approval"], 7)
        self.assertEqual(triage["summary"]["by_section"]["awaiting_schedule"], 9)

        policy = triage["repository_policy"]
        self.assertEqual(policy["hf_requires_python"], ">=3.11")
        self.assertEqual(policy["ruff_target_version"], "py311")
        self.assertEqual(policy["pyright_python_version"], "3.11")
        self.assertEqual(policy["verifier_uv_version"], "0.13.15")
        self.assertTrue(policy["codeql_bundle_pinned"])

        by_branch = {item["branch"]: item for item in triage["updates"]}
        expected = {
            "renovate/reviewed-molecular-source-workflow": (
                "pinned_ci_action",
                "held_pinned_contract",
            ),
            "renovate/backoff-2.x": ("major_python_dep", "held_pinned_contract"),
            "renovate/click-8.x": ("major_python_dep", "held_pinned_contract"),
            "renovate/diff-cover-12.x": ("major_python_dep", "staged_major_test_required"),
            "renovate/major-github-actions": ("major_os_runner", "staged_major_test_required"),
            "renovate/major-reviewed-molecular-source-workflow": (
                "major_os_runner",
                "held_pinned_contract",
            ),
            "renovate/major-reviewed-v01-publication-workflow": (
                "major_os_runner",
                "held_pinned_contract",
            ),
            "renovate/urllib3-2.x": ("minor_patch_tool", "safe_minor_candidate"),
            "renovate/github-actions": ("pinned_ci_action", "held_pinned_contract"),
            "renovate/ruff-0.x": ("minor_patch_tool", "safe_minor_candidate"),
            "renovate/rust-1.x": ("minor_patch_tool", "held_pinned_contract"),
            "renovate/huggingface-hub-2.x": ("minor_patch_tool", "safe_minor_candidate"),
        }
        for branch, (exp_cat, exp_disp) in expected.items():
            self.assertIn(branch, by_branch)
            self.assertEqual(by_branch[branch]["category"], exp_cat, msg=branch)
            self.assertEqual(by_branch[branch]["disposition"], exp_disp, msg=branch)

        self.assertEqual(
            by_branch["renovate/diff-cover-12.x"]["python_floor_status"],
            "verify_py311_vs_py313_floor_required",
        )


class TestSyntheticAuditAndEdgeCases(unittest.TestCase):
    """Exercise gap detection, parser fallbacks, and error handling on isolated trees."""

    def test_empty_repo_reports_seven_gaps_and_two_manual_actions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = cii.audit_cii_readiness(root)
            self.assertEqual(report["source_revision"], "untracked-local-tree")
            self.assertEqual(report["summary"]["evidenced_locally"], 0)
            self.assertEqual(report["summary"]["gap_detected"], 7)
            self.assertEqual(report["summary"]["manual_owner_action_required"], 2)

    def test_license_and_helper_edge_cases(self) -> None:
        self.assertIsNone(cii._detect_osi_license(None))
        self.assertEqual(
            cii._detect_osi_license(
                "MIT License\nPermission is hereby granted, free of charge, to any person"
            ),
            "MIT",
        )
        self.assertEqual(
            cii._detect_osi_license("GNU GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007"),
            "GPL-3.0",
        )
        self.assertIsNone(cii._detect_osi_license("Proprietary All Rights Reserved"))

        self.assertIsNone(cii._parse_version_tuple(None))
        self.assertIsNone(cii._parse_version_tuple("latest"))
        self.assertEqual(cii._parse_version_tuple("v26"), (26, 0, 0))
        self.assertEqual(cii._parse_version_tuple("24.04"), (24, 4, 0))
        self.assertEqual(cii._parse_version_tuple("==2.8.1@deadbeef"), (2, 8, 1))

        self.assertEqual(cii._extract_fair_hash_pins("urllib3==2.8.0\n"), ({}, 0))
        self.assertEqual(cii._filter_entries_for_branch("renovate/any", []), [])

    def test_malformed_configs_symlinks_and_unpinned_workflows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("not = [valid toml", encoding="utf-8")
            (root / "codemeta.json").write_text("{bad json", encoding="utf-8")
            (root / "renovate.json").write_text("[]", encoding="utf-8")
            (root / "tools" / "hf-release").mkdir(parents=True)
            (root / "tools" / "hf-release" / "pyproject.toml").write_text(
                '[project]\ndependencies = ["httpx>=1.0"]\n',
                encoding="utf-8",
            )
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "ci.yml").write_text(
                "jobs:\n"
                "  test:\n"
                "    runs-on: ubuntu-24.04\n"
                "    steps:\n"
                "      - uses: ./local-action\n"
                "      - uses: actions/checkout@v4\n",
                encoding="utf-8",
            )
            symlink_wf = wf_dir / "link.yml"
            symlink_wf.symlink_to(wf_dir / "ci.yml")

            self.assertIsNone(cii._parse_toml(root, "pyproject.toml"))
            self.assertIsNone(cii._parse_json_object(root, "codemeta.json"))
            self.assertIsNone(cii._parse_json_object(root, "renovate.json"))

            workflows = cii._inspect_workflows(root)
            self.assertEqual(workflows["workflow_count"], 1)
            self.assertEqual(workflows["local_uses"], 1)
            self.assertEqual(len(workflows["external_uses_unpinned"]), 1)

            report = cii.audit_cii_readiness(root)
            by_id = {c["criterion_id"]: c for c in report["criteria"]}
            self.assertEqual(by_id["dependency_pinning"]["status"], "gap_detected")

    def test_resolve_source_revision_handles_non_sha_git_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch("subprocess.check_output", return_value="not-a-sha\n"):
                self.assertEqual(cii._resolve_source_revision(root, None), "untracked-local-tree")
            with self.assertRaises(ValueError):
                cii._resolve_source_revision(root, "bad-sha")
            with self.assertRaises(ValueError):
                cii._validate_observed_date("2026/12/15")

    def test_renovate_parser_and_evaluator_all_branches(self) -> None:
        custom_dashboard = """## Ignored Section

 - [ ] <!-- approve-branch=renovate/ignored -->chore(deps): update dependency foo to v2

## Pending Approval

 - [ ] <!-- approve-branch=renovate/non-matching -->chore: malformed title without version
 - [ ] <!-- approve-all-pending-prs -->Create all pending PRs
 - [ ] <!-- approve-branch=renovate/reviewed-molecular-source-workflow -->chore(deps): update dependency ubuntu to v26
 - [ ] <!-- approve-branch=renovate/reviewed-v01-publication-workflow -->chore(deps): update dependency ubuntu to v26
 - [ ] <!-- approve-branch=renovate/checkout-major -->chore(deps): update actions/checkout action to v5
 - [ ] <!-- approve-branch=renovate/checkout-minor -->chore(deps): update actions/checkout action to v4.2.0
 - [ ] <!-- approve-branch=renovate/httpx2-major -->chore(deps): update dependency httpx2 to v3.0.0
 - [ ] <!-- approve-branch=renovate/unmapped-major -->chore(deps): update dependency requests-extra to v2.0.0
 - [ ] <!-- approve-branch=renovate/unmapped-minor -->chore(deps): update dependency requests-extra to v1.2.1
 - [ ] <!-- approve-branch=renovate/rust-aligned -->chore(deps): update rust to v1.95.0
 - [ ] <!-- approve-branch=renovate/fair-fallback -->chore(deps): update dependency urllib3 to v2.8.1

## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/hf-fallback -->chore(deps): update dependency ruff to v0.17.7

## Detected Dependencies

<details><summary>github-actions (1)</summary>

<details><summary>.github/workflows/ci.yml (2)</summary>

 - `actions/checkout v4.1.0@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` → [Updates: `v5.0.0`]
 - `ubuntu 24.04`

</details>

<details><summary>external/requirements.txt (1)</summary>

 - `requests-extra ==1.2.0` → [Updates: `==2.0.0`]

</details>

</details>
"""
        triage = cii.evaluate_renovate_triage(
            REPO_ROOT,
            dashboard_markdown=custom_dashboard,
            source_revision=SAMPLE_SHA,
        )
        self.assertEqual(triage["dashboard"]["source_mode"], "external_markdown_file")
        self.assertIsNone(triage["dashboard"]["observed_at_utc"])
        by_branch = {u["branch"]: u for u in triage["updates"]}

        self.assertEqual(
            by_branch["renovate/reviewed-molecular-source-workflow"]["disposition"],
            "held_pinned_contract",
        )
        self.assertEqual(
            by_branch["renovate/reviewed-v01-publication-workflow"]["disposition"],
            "held_pinned_contract",
        )
        self.assertEqual(
            by_branch["renovate/checkout-major"]["disposition"],
            "staged_major_test_required",
        )
        self.assertEqual(
            by_branch["renovate/checkout-minor"]["disposition"],
            "safe_minor_candidate",
        )
        self.assertEqual(
            by_branch["renovate/httpx2-major"]["python_floor_status"],
            "verify_py311_floor_compatibility",
        )
        self.assertEqual(
            by_branch["renovate/httpx2-major"]["disposition"],
            "staged_major_test_required",
        )
        self.assertEqual(
            by_branch["renovate/unmapped-major"]["disposition"],
            "staged_major_test_required",
        )
        self.assertEqual(
            by_branch["renovate/unmapped-minor"]["disposition"],
            "safe_minor_candidate",
        )
        self.assertEqual(
            by_branch["renovate/rust-aligned"]["disposition"],
            "safe_minor_candidate",
        )
        self.assertEqual(
            by_branch["renovate/fair-fallback"]["source_files"],
            ["tools/assurance-fair/requirements.txt"],
        )
        self.assertEqual(
            by_branch["renovate/hf-fallback"]["source_files"],
            ["tools/hf-release/pyproject.toml"],
        )


class TestCliDeterminismAndOverwriteRefusal(unittest.TestCase):
    """Verify CLI determinism, overwrite refusal, symlink refusal, and MD013 compliance."""

    def test_cli_determinism_overwrite_refusal_and_md013(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            out_a = base / "run_a"
            out_b = base / "run_b"

            stdout_a = io.StringIO()
            with redirect_stdout(stdout_a):
                rc_a = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(out_a),
                        "--source-revision",
                        SAMPLE_SHA,
                        "--observed-date",
                        "2026-12-15",
                    ]
                )
            self.assertEqual(rc_a, 0)
            payload_a = json.loads(stdout_a.getvalue())

            stdout_b = io.StringIO()
            with redirect_stdout(stdout_b):
                rc_b = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(out_b),
                        "--source-revision",
                        SAMPLE_SHA,
                        "--observed-date",
                        "2026-12-15",
                    ]
                )
            self.assertEqual(rc_b, 0)
            payload_b = json.loads(stdout_b.getvalue())
            self.assertEqual(payload_a["digests"], payload_b["digests"])

            for name in (
                cii.CII_ARTIFACT_NAME,
                cii.TRIAGE_ARTIFACT_NAME,
                cii.README_ARTIFACT_NAME,
            ):
                self.assertEqual((out_a / name).read_bytes(), (out_b / name).read_bytes())

            # MD013 <= 80 chars on all non-table prose lines
            readme_lines = (
                (out_a / cii.README_ARTIFACT_NAME).read_text(encoding="utf-8").splitlines()
            )
            for lineno, line in enumerate(readme_lines, 1):
                if line.lstrip().startswith("|"):
                    continue
                if len(line) > 80 and re.search(r"\s\S", line[80:]) is not None:
                    self.fail(f"MD013 violation at line {lineno}: {line!r}")

            # Overwrite refusal leaves existing files untouched
            original_bytes = (out_a / cii.CII_ARTIFACT_NAME).read_bytes()
            stderr_dup = io.StringIO()
            with redirect_stderr(stderr_dup):
                rc_dup = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(out_a),
                        "--source-revision",
                        SAMPLE_SHA,
                    ]
                )
            self.assertEqual(rc_dup, 1)
            self.assertIn("Refusing to overwrite", stderr_dup.getvalue())
            self.assertEqual((out_a / cii.CII_ARTIFACT_NAME).read_bytes(), original_bytes)

            # Partial existing file refuses all writes
            partial_dir = base / "partial"
            partial_dir.mkdir()
            (partial_dir / cii.README_ARTIFACT_NAME).write_text("keep\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                rc_partial = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(partial_dir),
                        "--source-revision",
                        SAMPLE_SHA,
                    ]
                )
            self.assertEqual(rc_partial, 1)
            self.assertFalse((partial_dir / cii.CII_ARTIFACT_NAME).exists())
            self.assertEqual((partial_dir / cii.README_ARTIFACT_NAME).read_text(), "keep\n")

            # Symlink out-dir refused
            symlink_out = base / "out_link"
            symlink_out.symlink_to(base / "run_b")
            with redirect_stderr(io.StringIO()):
                rc_sym = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(symlink_out),
                        "--source-revision",
                        SAMPLE_SHA,
                    ]
                )
            self.assertEqual(rc_sym, 1)

    def test_cli_external_dashboard_and_missing_dashboard_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            missing = base / "missing.md"
            stderr_missing = io.StringIO()
            with redirect_stderr(stderr_missing):
                rc_missing = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(base / "out1"),
                        "--renovate-dashboard",
                        str(missing),
                    ]
                )
            self.assertEqual(rc_missing, 2)
            self.assertIn("not found", stderr_missing.getvalue())

            dash_file = base / "issue18.md"
            dash_file.write_text(
                "## Pending Approval\n"
                " - [ ] <!-- approve-branch=renovate/urllib3-2.x -->"
                "chore(deps): update dependency urllib3 to v2.8.1\n",
                encoding="utf-8",
            )
            out_dir = base / "out2"
            with redirect_stdout(io.StringIO()):
                rc_ok = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(out_dir),
                        "--renovate-dashboard",
                        str(dash_file),
                        "--source-revision",
                        SAMPLE_SHA,
                    ]
                )
            self.assertEqual(rc_ok, 0)
            triage_data = json.loads(
                (out_dir / cii.TRIAGE_ARTIFACT_NAME).read_text(encoding="utf-8")
            )
            self.assertEqual(triage_data["dashboard"]["source_mode"], "external_markdown_file")
            self.assertEqual(triage_data["summary"]["total_updates"], 1)


if __name__ == "__main__":
    unittest.main()
