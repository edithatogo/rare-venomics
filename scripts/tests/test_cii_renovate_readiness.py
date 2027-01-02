#!/usr/bin/env python3
"""Unit tests for offline OpenSSF CII readiness auditor and Renovate Issue #18 triage."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cii_renovate_readiness as cii  # noqa: E402

NONEXISTENT_SHA = "a" * 40


def _git_head_sha(repo_root: Path) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_root,
        text=True,
        timeout=30,
    ).strip()


def _init_temp_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, timeout=30)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=root, check=True, timeout=30)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"], cwd=root, check=True, timeout=30
    )


def _git_commit_all(root: Path, message: str) -> str:
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, timeout=30)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=root, check=True, timeout=30)
    return _git_head_sha(root)


class TestRealRepositoryAudit(unittest.TestCase):
    """Verify read-only inspection against the live rare-venomics repository."""

    def test_real_repo_cii_audit_has_zero_fabricated_passes(self) -> None:
        head_sha = _git_head_sha(REPO_ROOT)
        report = cii.audit_cii_readiness(REPO_ROOT, source_revision=head_sha)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["repository"], "edithatogo/rare-venomics")
        self.assertEqual(report["source_revision"], head_sha)
        self.assertEqual(report["audit_scope"], "git_commit_tree")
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
        local_ids = (
            "license_osi",
            "security_policy",
            "contributing_guide",
            "automated_test_suite",
            "static_analysis_sast",
            "dependency_pinning",
            "public_version_control",
        )
        for local_id in local_ids:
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

        # Working-tree audit without explicit source_revision reports working_tree_* scope.
        wt_report = cii.audit_cii_readiness(REPO_ROOT)
        self.assertIn(wt_report["audit_scope"], {"working_tree_clean", "working_tree_dirty"})
        self.assertEqual(wt_report["source_revision"], head_sha)
        # During native-hook replay HEAD is the base while candidate files are staged.
        wt_by_id = {item["criterion_id"]: item for item in wt_report["criteria"]}
        for local_id in local_ids:
            self.assertEqual(wt_by_id[local_id]["status"], "evidenced_locally", msg=local_id)

    def test_real_repo_renovate_issue18_triage_dispositions(self) -> None:
        head_sha = _git_head_sha(REPO_ROOT)
        pinned = cii.evaluate_renovate_triage(REPO_ROOT, source_revision=head_sha)
        self.assertEqual(pinned["audit_scope"], "git_commit_tree")
        self.assertEqual(pinned["source_revision"], head_sha)
        # Hooks evaluate the staged policy while HEAD still points to the parent.
        triage = cii.evaluate_renovate_triage(REPO_ROOT)
        self.assertEqual(triage["source_revision"], head_sha)
        self.assertEqual(triage["dashboard"], pinned["dashboard"])
        if triage["audit_scope"] == "working_tree_clean":
            self.assertEqual(triage["updates"], pinned["updates"])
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
            "renovate/diff-cover-12.x": ("major_python_dep", "held_pinned_contract"),
            "renovate/major-github-actions": ("major_os_runner", "held_pinned_contract"),
            "renovate/major-reviewed-molecular-source-workflow": (
                "major_os_runner",
                "held_pinned_contract",
            ),
            "renovate/major-reviewed-v01-publication-workflow": (
                "major_os_runner",
                "held_pinned_contract",
            ),
            "renovate/urllib3-2.x": ("minor_patch_tool", "held_pinned_contract"),
            "renovate/github-actions": ("pinned_ci_action", "held_pinned_contract"),
            "renovate/ruff-0.x": ("minor_patch_tool", "held_pinned_contract"),
            "renovate/rust-1.x": ("minor_patch_tool", "held_pinned_contract"),
            "renovate/huggingface-hub-2.x": ("minor_patch_tool", "held_pinned_contract"),
        }
        for branch, (exp_cat, exp_disp) in expected.items():
            self.assertIn(branch, by_branch)
            self.assertEqual(by_branch[branch]["category"], exp_cat, msg=branch)
            self.assertEqual(by_branch[branch]["disposition"], exp_disp, msg=branch)

        for branch, group in (
            ("urllib3-2.x", "FAIR derivative runtime"),
            ("diff-cover-12.x", "reviewed publisher environment"),
            ("ruff-0.x", "reviewed publisher environment"),
            ("huggingface-hub-2.x", "reviewed publisher environment"),
        ):
            self.assertIn(
                f"renovate_approval_gate:{group}",
                by_branch[f"renovate/{branch}"]["policy_triggers"],
            )
        self.assertIn(
            "renovate_approval_gate:frozen work-package bound workflows",
            by_branch["renovate/major-github-actions"]["policy_triggers"],
        )
        self.assertIn(
            "renovate_approval_gate:pinned rust toolchain",
            by_branch["renovate/rust-1.x"]["policy_triggers"],
        )
        self.assertEqual(
            by_branch["renovate/diff-cover-12.x"]["python_floor_status"],
            "verify_py311_vs_py313_floor_required",
        )


class TestImmutableGitTreeBinding(unittest.TestCase):
    """Verify --source-revision audits the exact immutable Git commit tree."""

    def test_source_revision_audits_older_commit_not_working_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _init_temp_git_repo(root)

            (root / "LICENSE").write_text("Apache License\nVersion 2.0\n", encoding="utf-8")
            (root / "pyproject.toml").write_text(
                "[tool.coverage.run]\nbranch = true\n", encoding="utf-8"
            )
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / ".github" / "workflows" / "ci.yml").write_text(
                "jobs:\n  t:\n    steps:\n      - run: python3 -m unittest\n",
                encoding="utf-8",
            )
            (root / "scripts" / "tests").mkdir(parents=True)
            (root / "scripts" / "tests" / "test_one.py").write_text("pass\n", encoding="utf-8")
            (root / "scripts" / "tests" / "sub").mkdir()
            (root / "scripts" / "tests" / "sub" / "test_nested.py").write_text(
                "pass\n", encoding="utf-8"
            )
            # Symlink inside Git tree must be ignored like on-disk symlinks
            (root / "scripts" / "tests" / "test_link.py").symlink_to("test_one.py")
            rev_one = _git_commit_all(root, "commit one with single direct test")

            # Commit two adds another direct test and changes LICENSE.
            (root / "scripts" / "tests" / "test_two.py").write_text("pass\n", encoding="utf-8")
            (root / "LICENSE").write_text(
                "MIT License\nPermission is hereby granted, free of charge\n",
                encoding="utf-8",
            )
            rev_two = _git_commit_all(root, "commit two with second test and MIT license")

            # Dirty working tree adds a third untracked test.
            (root / "scripts" / "tests" / "test_dirty.py").write_text("pass\n", encoding="utf-8")

            rep_one = cii.audit_cii_readiness(root, source_revision=rev_one)
            self.assertEqual(rep_one["audit_scope"], "git_commit_tree")
            self.assertEqual(rep_one["source_revision"], rev_one)
            by_id_one = {c["criterion_id"]: c for c in rep_one["criteria"]}
            self.assertEqual(
                by_id_one["automated_test_suite"]["details"]["python_test_module_count"], 1
            )
            self.assertEqual(
                by_id_one["license_osi"]["details"]["detected_license_file"], "Apache-2.0"
            )

            rep_two = cii.audit_cii_readiness(root, source_revision=rev_two)
            by_id_two = {c["criterion_id"]: c for c in rep_two["criteria"]}
            self.assertEqual(
                by_id_two["automated_test_suite"]["details"]["python_test_module_count"], 2
            )
            self.assertEqual(by_id_two["license_osi"]["details"]["detected_license_file"], "MIT")

            # Working-tree audit observes dirty file (3 tests) and marks working_tree_dirty.
            rep_dirty = cii.audit_cii_readiness(root)
            self.assertEqual(rep_dirty["audit_scope"], "working_tree_dirty")
            by_id_dirty = {c["criterion_id"]: c for c in rep_dirty["criteria"]}
            self.assertEqual(
                by_id_dirty["automated_test_suite"]["details"]["python_test_module_count"], 3
            )

            # Clean working tree marks working_tree_clean.
            (root / "scripts" / "tests" / "test_dirty.py").unlink()
            rep_clean = cii.audit_cii_readiness(root)
            self.assertEqual(rep_clean["audit_scope"], "working_tree_clean")

            # Nonexistent 40-char SHA is rejected.
            with self.assertRaises(ValueError):
                cii.audit_cii_readiness(root, source_revision=NONEXISTENT_SHA)


class TestSyntheticAuditAndEdgeCases(unittest.TestCase):
    """Exercise gap detection, parser fallbacks, linear scanning, and error handling."""

    def test_empty_repo_reports_seven_gaps_and_two_manual_actions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = cii.audit_cii_readiness(root)
            self.assertEqual(report["source_revision"], "untracked-local-tree")
            self.assertEqual(report["audit_scope"], "untracked_working_tree")
            self.assertEqual(report["summary"]["evidenced_locally"], 0)
            self.assertEqual(report["summary"]["gap_detected"], 7)
            self.assertEqual(report["summary"]["manual_owner_action_required"], 2)

    def test_linear_uv_version_parser_edge_cases_and_no_backtracking(self) -> None:
        sample = """jobs:
  build:
    steps:
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951
      - name: Setup uv with if and cache before version
        uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951
        if: always()
        with:
          enable-cache: false
          version: '0.13.15'
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951
        with:
          enable-cache: false
        env:
          FOO: bar
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951
        # comment inside step
        with:
          version: "0.13.9"  # inline comment
"""
        self.assertEqual(cii._extract_uv_versions(sample), ["0.13.15", "0.13.9"])

        # Stress test against ReDoS input containing many ' \n' repetitions.
        adversarial = "      - uses: astral-sh/setup-uv@deadbeef\n" + (" \n" * 40000)
        start = time.monotonic()
        self.assertEqual(cii._extract_uv_versions(adversarial), [])
        self.assertLess(time.monotonic() - start, 1.0)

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
        self.assertEqual(cii._truncate_cell("short", 10), "short")
        self.assertEqual(cii._truncate_cell("a-very-long-label", 10), "a-very-...")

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

            reader = cii._TreeReader.open(root, None)
            self.assertIsNone(cii._parse_toml(reader, "pyproject.toml"))
            self.assertIsNone(cii._parse_json_object(reader, "codemeta.json"))
            self.assertIsNone(cii._parse_json_object(reader, "renovate.json"))

            workflows = cii._inspect_workflows(reader)
            self.assertEqual(workflows["workflow_count"], 1)
            self.assertEqual(workflows["local_uses"], 1)
            self.assertEqual(len(workflows["external_uses_unpinned"]), 1)

            report = cii.audit_cii_readiness(root)
            by_id = {c["criterion_id"]: c for c in report["criteria"]}
            self.assertEqual(by_id["dependency_pinning"]["status"], "gap_detected")

    def test_self_repository_refs_reuse_full_scalar_pinning_checks(self) -> None:
        reference = "$/.github/workflows/catalogue-source-refresh.yml"
        pinned = "actions/checkout@" + "a" * 40
        cases = (
            (reference, 1, 0, 0),
            ('"' + reference + '" # same commit', 1, 0, 0),
            ("'" + reference + "' # same commit", 1, 0, 0),
            ("./local-action", 1, 0, 0),
            (pinned, 0, 1, 0),
            ('"' + pinned + '" # exact commit', 0, 1, 0),
            ("actions/checkout@main", 0, 0, 1),
            (reference + "@main", 0, 0, 1),
            (reference + "@" + "a" * 40, 0, 0, 1),
            ("$/.github/workflows/../catalogue-source-refresh.yml", 0, 0, 1),
            ("$/.github/workflows/./catalogue-source-refresh.yml", 0, 0, 1),
            ("$//.github/workflows/catalogue-source-refresh.yml", 0, 0, 1),
            ('"' + reference + ' extra"', 0, 0, 1),
            ('"' + reference + ' # literal inside quotes"', 0, 0, 1),
            (reference + " extra", 0, 0, 1),
            (pinned + " extra", 0, 0, 1),
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workflow = root / ".github/workflows/ci.yml"
            workflow.parent.mkdir(parents=True)
            for value, local, external_pinned, unpinned in cases:
                with self.subTest(value=value):
                    workflow.write_text("jobs:\n  candidate:\n    uses: " + value + "\n")
                    result = cii._inspect_workflows(cii._TreeReader.open(root, None))
                    self.assertEqual(result["local_uses"], local)
                    self.assertEqual(result["external_uses_pinned"], external_pinned)
                    self.assertEqual(len(result["external_uses_unpinned"]), unpinned)
                    if " extra" in value:
                        self.assertIn(" extra", result["external_uses_unpinned"][0]["ref"])

    def test_self_repository_workflows_are_commit_bound(self) -> None:
        for reference in (
            "$/.github/workflows/catalogue-source-refresh.yml",
            "'$/.github/workflows/another_job.yaml'",
            '"$/.github/workflows/qualified.v1.yml"',
        ):
            with self.subTest(reference=reference), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                workflow = root / ".github" / "workflows" / "ci.yml"
                workflow.parent.mkdir(parents=True)
                workflow.write_text(
                    f"jobs:\n  call:\n    uses: {reference}\n"
                    "  test:\n    steps:\n      - uses: ./local-action\n"
                    f"      - uses: actions/checkout@{NONEXISTENT_SHA}\n",
                    encoding="utf-8",
                )
                result = cii._inspect_workflows(cii._TreeReader.open(root, None))
                self.assertEqual(result["local_uses"], 2)
                self.assertEqual(result["external_uses_pinned"], 1)
                self.assertEqual(result["external_uses_unpinned"], [])

    def test_malformed_self_repository_uses_remain_unpinned(self) -> None:
        for reference in (
            "$/.github/workflows/../outside.yml",
            "$/.github/workflows/nested/call.yml",
            "$/.github/actions/call.yml",
            "$/.github/workflows/call.yml@main",
            f"$/.github/workflows/call.yml@{NONEXISTENT_SHA}",
            f"$/another-directory/call.yaml@{NONEXISTENT_SHA}",
            "$/.github/workflows/call.yml.bak",
            "$/.github/workflows/${{inputs.workflow}}.yml",
            "${{inputs.workflow}}",
            "${{inputs.workflow}}@" + NONEXISTENT_SHA,
        ):
            with self.subTest(reference=reference), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                workflow = root / ".github" / "workflows" / "ci.yml"
                workflow.parent.mkdir(parents=True)
                workflow.write_text(f"jobs:\n  call:\n    uses: {reference}\n", encoding="utf-8")
                result = cii._inspect_workflows(cii._TreeReader.open(root, None))
                self.assertEqual(result["local_uses"], 0)
                self.assertEqual(result["external_uses_pinned"], 0)
                self.assertEqual(
                    result["external_uses_unpinned"],
                    [{"file": ".github/workflows/ci.yml", "line": 3, "ref": reference}],
                )

    def test_git_helper_error_branches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch("subprocess.check_output", return_value="not-a-sha\n"):
                self.assertEqual(cii._read_head_revision(root), "untracked-local-tree")
            with mock.patch("subprocess.check_output", side_effect=OSError("no git")):
                self.assertTrue(cii._is_working_tree_dirty(root))
            with mock.patch("subprocess.check_output", return_value="b" * 40 + "\n"):
                with self.assertRaises(ValueError):
                    cii._verify_git_commit(root, NONEXISTENT_SHA)
            with mock.patch(
                "subprocess.check_output",
                return_value=b"malformed-entry\x00100644 blob " + (b"c" * 40) + b"\tok.txt\x00",
            ):
                self.assertEqual(
                    cii._load_git_tree_blobs(root, NONEXISTENT_SHA), {"ok.txt": "c" * 40}
                )
            with self.assertRaises(ValueError):
                cii._TreeReader.open(root, "bad-sha")
            with self.assertRaises(ValueError):
                cii._validate_observed_date("2026/12/15")

    def test_working_tree_approval_rules_cover_files_and_named_setup_actions(self) -> None:
        # The hook replays the proposed tree while HEAD still names the parent.
        dashboard = """## Pending Approval

 - [ ] <!-- approve-branch=renovate/uv -->chore(deps): update astral-sh/setup-uv action to v10.5.0
 - [ ] <!-- approve-branch=renovate/python -->chore(deps): update actions/setup-python action to v7
 - [ ] <!-- approve-branch=renovate/minor -->chore(deps): update actions/checkout action to v4.2.0

## Detected Dependencies

<details><summary>.github/workflows/ci.yml (2)</summary>

 - `actions/checkout v4.1.0@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
 - `astral-sh/setup-uv v10.4.2@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`

</details>
"""
        triage = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
        updates = {row["package"]: row for row in triage["updates"]}
        workflow = "renovate_approval_gate:frozen work-package bound workflows"
        setup = "renovate_approval_gate:pinned CI runtime setup actions"
        expected = {
            "actions/checkout": [workflow],
            "actions/setup-python": [setup],
            "astral-sh/setup-uv": [workflow, setup],
        }
        self.assertEqual(updates.keys(), expected.keys())
        for name, triggers in expected.items():
            with self.subTest(package=name):
                self.assertEqual(updates[name]["disposition"], "held_pinned_contract")
                self.assertEqual(updates[name]["policy_triggers"], triggers)

    def test_workflow_python_input_and_publisher_file_gates(self) -> None:
        runtime = "renovate_approval_gate:pinned workflow Python runtime"
        frozen = "renovate_approval_gate:frozen work-package bound workflows"
        tree = "renovate_approval_gate:python 3.12-bound tool dependencies"
        requires = "renovate_approval_gate:pinned requires-python constraints"
        workflow = "renovate_approval_gate:pinned workflow python versions"
        project = "renovate_approval_gate:locked CPU projects"
        for path, gates in (
            (".github/workflows/advisory-triage.yml", [runtime, workflow]),
            (".github/workflows/colab-qualification-preflight.yml", [frozen, runtime]),
            ("tools/triage-routing/pyproject.toml", [project, requires]),
            ("tools/document-intake/uv.lock", [project]),
            ("tools/assurance-fair/howfairis-compat/fixtures/runtime.txt", [tree]),
            ("tools/triage-routing/sub/requirements.txt", [tree]),
            ("tools/triage-routing-extra/requirements.txt", []),
            ("pyproject.toml", [requires]),
            ("other/pyproject.toml", [requires]),
            ("other/not-pyproject.toml", []),
            (".github/workflows/publish-hf.yml", [frozen, runtime]),
            (".github/workflows/ungated-fixture.yml", [runtime]),
            (".github/actions/setup/action.yaml", [runtime]),
            ("external/requirements.txt", []),
        ):
            with self.subTest(path=path):
                dashboard = f"""## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/runtime -->chore(deps): update dependency python to v3.12.17

## Detected Dependencies

<details><summary>{path} (1)</summary>

 - `python 3.12.16`

</details>
"""
                audit = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
                (row,) = audit["updates"]
                self.assertEqual(row["source_files"], [path])
                self.assertEqual(row["current_version"], "3.12.16")
                self.assertEqual(
                    row["disposition"], "held_pinned_contract" if gates else "safe_minor_candidate"
                )
                self.assertEqual(
                    [p for p in row["policy_triggers"] if p.startswith("renovate_approval_gate:")],
                    gates,
                )

    def test_cargo_reports_check_workspace_approvals_without_python_floors(self) -> None:
        for path, pinned in (
            ("tools/sesame-rs/Cargo.toml", True),
            ("tools/sesame-rs/crates/meth-io/Cargo.toml", True),
            ("tools/sesame-rs/Cargo.lock", True),
            ("other/Cargo.toml", False),
        ):
            with self.subTest(path=path):
                dashboard = f"""## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/flate2-2.x -->chore(deps): update dependency flate2 to v2

## Detected Dependencies

<details><summary>{path} (1)</summary>

 - `flate2 1.1.11`

</details>
"""
                audit = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
                (row,) = audit["updates"]
                self.assertEqual(row["source_files"], [path])
                self.assertEqual(row["current_version"], "1.1.11")
                self.assertEqual(row["category"], "cargo_dependency")
                self.assertEqual(row["python_floor_status"], "not_applicable_non_python")
                self.assertEqual(audit["summary"]["by_category"]["cargo_dependency"], 1)
                self.assertEqual(
                    row["disposition"],
                    "held_pinned_contract" if pinned else "held_dashboard_review",
                )
                self.assertFalse(any("python" in s for s in row["policy_triggers"]))
                self.assertEqual(
                    "renovate_approval_gate:reviewed detection runtime" in row["policy_triggers"],
                    pinned,
                )

    def test_rust_crate_title_requires_matching_cargo_evidence(self) -> None:
        title = "Update Rust crate flate2 to v1.2.0"
        path = "tools/sesame-rs/Cargo.toml"
        listing = f"""<details><summary>{path} (1)</summary>

 - `flate2 =1.1.11` → [Updates: `=1.2.0`]

</details>"""
        for case, proposal, evidence in (
            ("pinned", title, listing),
            ("lock", title, listing.replace("Cargo.toml", "Cargo.lock")),
            ("absent", title, ""),
            ("no proposed version", title, listing.replace(" → [Updates: `=1.2.0`]", "")),
            ("wrong target", title, listing.replace("=1.2.0", "=1.3.0")),
            ("second target", title, listing.replace("]", "] [Updates: `=1.3.0`]")),
            ("bad target prefix", title, listing.replace("=1.2.0", "==v1.2.0")),
            ("bad current prefix", title, listing.replace("=1.1.11", "vv1.1.11")),
            ("different package", title, listing.replace("flate2", "bytes")),
            ("other ecosystem", title, listing.replace(path, "other/requirements.txt")),
            ("same name", title, listing + "\n" + listing.replace(path, "other/Cargo.toml")),
            ("group", title + " and another crate", listing),
        ):
            with self.subTest(case=case):
                dashboard = f"""## Pending Approval

 - [ ] <!-- approve-branch=renovate/reviewed-detection-runtime -->{proposal}

## Detected Dependencies

{evidence}
"""
                audit = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
                (row,) = audit["updates"]
                if case in {"pinned", "lock"}:
                    self.assertEqual(row["package"], "flate2")
                    self.assertEqual(row["current_version"], "1.1.11")
                    self.assertEqual(row["target_version"], "1.2.0")
                    source = path if case == "pinned" else path.replace("Cargo.toml", "Cargo.lock")
                    self.assertEqual(row["source_files"], [source])
                    self.assertEqual(row["category"], "cargo_dependency")
                    self.assertEqual(row["disposition"], "held_pinned_contract")
                    self.assertIn("review_cargo_manifest_and_lock", row["policy_triggers"])
                    self.assertIn(
                        "renovate_approval_gate:reviewed detection runtime", row["policy_triggers"]
                    )
                else:
                    self.assertEqual(row["source_files"], [])
                    self.assertEqual(row["disposition"], "held_dashboard_review")
                    self.assertEqual(row["category"], "unresolved_update")
                    self.assertIn("pending_dashboard_approval", row["policy_triggers"])

    def test_cargo_lockfile_target_requires_an_exact_single_cargo_row(self) -> None:
        dashboard = """## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/all-non-major -->Update Rust crate reqwest to v0.13.6

## Detected Dependencies

<details><summary>tools/catalogue/Cargo.toml (1)</summary>

 - `reqwest 0.13.5` → [Updates: `lock file @ 0.13.6`]

</details>
"""
        for case, text in (
            ("lockfile", dashboard),
            ("other source", dashboard.replace("Cargo.toml", "requirements.txt")),
            ("other version", dashboard.replace("@ 0.13.6", "@ 0.13.7")),
            ("bad prefix", dashboard.replace("@ 0.13.6", "@ =0.13.6")),
            ("extra prefix", dashboard.replace("lock file", "=lock file")),
            ("second target", dashboard.replace("6`]", "6`] [Updates: `0.13.7`]")),
            ("partial version", dashboard.replace("0.13.5", "0.13")),
            ("leading zero", dashboard.replace("0.13.6", "0.13.06")),
            ("different crate", dashboard.replace("crate reqwest", "crate serde")),
            ("absolute", dashboard.replace("tools/catalogue", "/tmp")),
            ("noncanonical", dashboard.replace("tools/catalogue", "tools/../other")),
            ("same release", dashboard.replace("0.13.5", "0.13.6")),
            ("older target", dashboard.replace("0.13.5", "0.13.7")),
            ("fixed manifest", dashboard.replace("0.13.5", "=0.13.5")),
            ("compound", dashboard.replace("v0.13.6", "v0.13.6 and update sample to v3")),
            ("plural", dashboard.replace("crate reqwest", "crates and update sample")),
            (
                "new section",
                dashboard.replace(
                    "\n - `reqwest", "\n<details><summary>cargo (1)</summary>\n - `reqwest"
                ),
            ),
            (
                "incomplete summary",
                dashboard.replace(
                    "\n - `reqwest", "\n<details><summary>other</summary>\n - `reqwest"
                ),
            ),
            ("duplicate", dashboard + "\n" + dashboard[dashboard.index("<details>") :]),
            (
                "second path with parentheses",
                dashboard
                + "\n"
                + dashboard[dashboard.index("<details>") :].replace(
                    "catalogue/", "catalogue(old)/"
                ),
            ),
            ("nonrelease", dashboard.replace("0.13.5", "0.13.5-rc.1")),
            ("metadata", dashboard.replace("0.13.5", "0.13.5+local")),
            ("oversized", dashboard.replace("0.13.6", "3" * 129 + ".13.6")),
        ):
            with self.subTest(case=case):
                audit = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=text)
                (row,) = audit["updates"]
                self.assertEqual(row["disposition"], "held_dashboard_review")
                if case == "lockfile":
                    self.assertEqual(row["package"], "reqwest")
                    self.assertEqual(row["source_files"], ["tools/catalogue/Cargo.toml"])
                    self.assertEqual(row["current_version"], "0.13.5")
                    self.assertEqual(row["target_version"], "0.13.6")
                    self.assertEqual(row["category"], "cargo_dependency")
                    self.assertIn("review_cargo_manifest_and_lock", row["policy_triggers"])
                else:
                    self.assertIsNone(row["package"])
                    self.assertIsNone(row["target_version"])
                    self.assertEqual(row["category"], "unresolved_update")
                    self.assertEqual(row["source_files"], [])

    def test_pending_checks_and_edited_branches_remain_held(self) -> None:
        dashboard = """## Pending Status Checks

 - [ ] <!-- unpend-branch=renovate/sample -->Update dependency sample to v1.0.2
 - [x] <!-- unpend-branch=renovate/locked-cpu-projects -->Update locked CPU projects (`a`, `b`)
 - [ ] <!-- unpend-branch=renovate/reviewed-publisher-environment -->Update dependency huggingface-hub to v2.9.0
 - [ ] <!-- approve-all-pending-prs -->Approve all

## PR Edited (Blocked)

 - [ ] <!-- rebase-branch=renovate/all-non-major -->[Update Rust crate reqwest to v0.13.6](../pull/569)
 - [ ] <!-- rebase-branch=renovate/edited -->Update dependency sample to v1.0.3

## Unrelated Section

 - [ ] <!-- rebase-branch=renovate/other -->Unrelated

## Detected Dependencies

<details><summary>other/pyproject.toml (1)</summary>

 - `sample 1.0.1`

</details>
<details><summary>tools/hf-release/pyproject.toml (1)</summary>

 - `huggingface-hub ==2.4.0` → [Updates: `==2.9.0`]

</details>
"""
        audit = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
        self.assertEqual(audit["summary"]["total_updates"], 5)
        self.assertEqual(
            audit["summary"]["by_section"],
            {
                "pending_approval": 0,
                "awaiting_schedule": 0,
                "pending_status_checks": 3,
                "pr_edited_blocked": 2,
            },
        )
        minor, group, pinned, linked, edited = audit["updates"]
        self.assertEqual(pinned["disposition"], "held_pinned_contract")
        self.assertIn(
            "renovate_approval_gate:reviewed publisher environment", pinned["policy_triggers"]
        )
        self.assertEqual(group["category"], "unresolved_update")
        self.assertEqual(linked["branch"], "renovate/all-non-major")
        self.assertIn("../pull/569", linked["title"])
        self.assertIsNone(linked["package"])
        self.assertIsNone(edited["package"])
        self.assertEqual(edited["source_files"], [])
        for row in (minor, group, linked, edited):
            self.assertEqual(row["disposition"], "held_dashboard_review")
        for row in audit["updates"]:
            self.assertIn("dashboard_" + row["section"], row["policy_triggers"])

    def test_dashboard_does_not_treat_a_pending_check_as_scheduled(self) -> None:
        dashboard = """## Awaiting Schedule

 - [ ] <!-- unpend-branch=renovate/minor -->Update dependency sample to v1.0.2
"""
        with self.assertRaisesRegex(ValueError, "awaiting_schedule"):
            cii.parse_renovate_dashboard(dashboard)

    def test_compound_titles_cannot_inherit_a_minor_update(self) -> None:
        dashboard = """## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/group -->{title}

## Detected Dependencies

<details><summary>other/pyproject.toml (2)</summary>
 - `sample 1.0.1`
 - `second 1.0.1`
</details>
"""
        minor = "Update dependency sample to v1.0.2"
        for title in (
            minor + " and Update dependency second to v2",
            minor + " (`sample`, `second`)",
            "Group other updates and " + minor,
        ):
            with self.subTest(title=title):
                report = cii.evaluate_renovate_triage(
                    REPO_ROOT, dashboard_markdown=dashboard.format(title=title)
                )
                (row,) = report["updates"]
                self.assertEqual(row["disposition"], "held_dashboard_review")
                self.assertIsNone(row["package"])
                self.assertEqual(row["source_files"], [])

    def test_dashboard_rejects_repeated_branch_controls(self) -> None:
        scheduled = """## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/minor -->Update dependency sample to v1.0.2
"""
        for section, action in (
            ("Pending Status Checks", "unpend"),
            ("PR Edited (Blocked)", "rebase"),
            ("Awaiting Schedule", "unschedule"),
        ):
            duplicate = scheduled.replace("Awaiting Schedule", section).replace(
                "unschedule-", action + "-"
            )
            with (
                self.subTest(section=section),
                self.assertRaisesRegex(ValueError, "Duplicate branch"),
            ):
                cii.parse_renovate_dashboard(duplicate + scheduled)

    def test_unpinned_minor_update_with_several_sources_requires_review(self) -> None:
        for other, category in (
            ("lib/Cargo.toml", "unresolved_update"),
            ("lib/requirements.txt", "minor_patch_tool"),
        ):
            with self.subTest(other=other):
                dashboard = f"""## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/sample -->Update dependency sample to v1.0.2

## Detected Dependencies

<details><summary>root/requirements.txt (1)</summary>

 - `sample 1.0.1`

</details>
<details><summary>{other} (1)</summary>

 - `sample 1.0.1`

</details>
"""
                report = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
                (row,) = report["updates"]
                self.assertEqual(row["category"], category)
                self.assertEqual(row["disposition"], "held_dashboard_review")
                self.assertIn("ambiguous_dashboard_sources", row["policy_triggers"])
                self.assertEqual(len(row["possible_sources"]), 2)

    def test_non_runtime_dependency_in_a_python_project_does_not_match_requires_python(
        self,
    ) -> None:
        for path, held in (
            ("tools/triage-routing/sub/pyproject.toml", True),
            ("other/pyproject.toml", False),
        ):
            with self.subTest(path=path):
                dashboard = f"""## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/pkg -->chore(deps): update dependency sample to v1.0.2

## Detected Dependencies

<details><summary>{path} (1)</summary>

 - `sample 1.0.1`

</details>
"""
                audit = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
                (row,) = audit["updates"]
                self.assertEqual(row["source_files"], [path])
                self.assertEqual(
                    [p for p in row["policy_triggers"] if p.startswith("renovate_approval_gate:")],
                    ["renovate_approval_gate:python 3.12-bound tool dependencies"] if held else [],
                )
                self.assertEqual(
                    row["disposition"], "held_pinned_contract" if held else "safe_minor_candidate"
                )

    def test_dashboard_keeps_groups_and_pending_entries_without_detected_files(self) -> None:
        dashboard = """## Pending Approval

 - [ ] <!-- approve-branch=renovate/pinned-workflow-python-runtime -->Update dependency python to v3.13
 - [ ] <!-- approve-branch=renovate/major-github-actions -->Update github-actions (major) (`actions/download-artifact`, `ubuntu`)
 - [ ] <!-- approve-branch=renovate/group -->chore(deps): update pinned workflow Python runtime
 - [ ] <!-- approve-all-pending-prs -->Create all pending PRs

## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/group2 -->Update frozen work-package bound workflows
"""
        report = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
        summary = report["summary"]
        self.assertEqual(summary["total_updates"], 4)
        self.assertEqual(summary["by_section"], {"pending_approval": 3, "awaiting_schedule": 1})
        self.assertEqual(summary["by_category"]["unresolved_update"], 3)
        self.assertEqual(summary["by_disposition"]["held_dashboard_review"], 4)
        for key in ("by_category", "by_disposition", "by_section"):
            self.assertEqual(sum(summary[key].values()), 4)
        for row in report["updates"]:
            with self.subTest(branch=row["branch"]):
                self.assertEqual(row["source_files"], [])
                self.assertEqual(row["disposition"], "held_dashboard_review")
                if row["section"] == "pending_approval":
                    self.assertIn("pending_dashboard_approval", row["policy_triggers"])
                if row["category"] == "unresolved_update":
                    self.assertIn("unresolved_update_title", row["policy_triggers"])
                    self.assertIsNone(row["target_version"])
                    self.assertIsNone(row["package"])
                else:
                    self.assertEqual(row["package"], "python")
                    self.assertEqual(row["target_version"], "3.13")

    def test_multiple_python_versions_stay_attributed_to_their_own_sources(self) -> None:
        dashboard = """## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/python -->Update dependency python to v3.15.3

## Detected Dependencies

<details><summary>tools/triage-routing/pyproject.toml (1)</summary>

 - `python &gt;=3.12,&lt;3.13`

</details>

<details><summary>.github/workflows/advisory-triage.yml (1)</summary>

 - `python 3.12.16`

</details>

<details><summary>.github/workflows/ci.yml (1)</summary>

 - `python 3.15.2`

</details>
"""
        report = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=dashboard)
        (row,) = report["updates"]
        self.assertIsNone(row["current_version"])
        self.assertEqual(row["source_files"], [])
        self.assertEqual(
            {p["file"]: p["current"] for p in row["possible_sources"]},
            {
                ".github/workflows/advisory-triage.yml": "3.12.16",
                ".github/workflows/ci.yml": "3.15.2",
                "tools/triage-routing/pyproject.toml": "&gt;=3.12,&lt;3.13",
            },
        )
        self.assertIn("ambiguous_dashboard_sources", row["policy_triggers"])
        self.assertIn("renovate_approval_gate:locked CPU projects", row["policy_triggers"])
        self.assertIn(
            "renovate_approval_gate:pinned workflow Python runtime", row["policy_triggers"]
        )
        self.assertEqual(row["disposition"], "held_pinned_contract")

    def test_missing_scheduled_version_and_external_dashboard_replay(self) -> None:
        dashboard = """## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/pinned-workflow-python-runtime -->Update dependency python to v3.13
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit = cii.audit_cii_readiness(root, observed_date="2027-01-01")
            triage = cii.evaluate_renovate_triage(
                root, dashboard_markdown=dashboard, observed_date="2027-01-01"
            )
            (row,) = triage["updates"]
            self.assertEqual(row["disposition"], "held_dashboard_review")
            self.assertIn("missing_dashboard_evidence", row["policy_triggers"])
            readme = cii.render_readme(audit, triage)
            self.assertNotIn("--source-revision", readme)
            self.assertIn("--renovate-dashboard ./dashboard.md", readme)
            self.assertIn("--observed-date 2027-01-01", readme)
            self.assertIn(triage["dashboard"]["markdown_sha256"], readme)
            self.assertLessEqual(max(map(len, readme.splitlines())), 80)

    def test_aligned_rust_without_an_approval_rule_remains_a_minor_candidate(self) -> None:
        candidate = cii.RenovateCandidate(
            "awaiting_schedule",
            "renovate/rust",
            "update rust",
            "rust",
            "1.95.0",
            "1.94.0",
            ("rust-toolchain.toml",),
        )
        with tempfile.TemporaryDirectory() as tmp:
            reader = cii._TreeReader.open(Path(tmp), None)
            policy = cii._load_repo_dependency_policy(reader)
        policy["verifier_rust_version"] = candidate.target_version
        result = cii._evaluate_candidate(candidate, policy)
        self.assertEqual(result["disposition"], "safe_minor_candidate")
        self.assertEqual(result["policy_triggers"], ["rust_minor_update"])

    def test_renovate_parser_and_evaluator_all_branches(self) -> None:
        head_sha = _git_head_sha(REPO_ROOT)
        custom_dashboard = """## Ignored Section

 - [ ] <!-- approve-branch=renovate/ignored -->chore(deps): update dependency foo to v2

## Pending Approval

 - [ ] <!-- approve-branch=renovate/non-matching -->chore: malformed title without version
 - [ ] <!-- approve-all-pending-prs -->Create all pending PRs
 - [ ] <!-- approve-branch=renovate/reviewed-molecular-source-workflow -->chore(deps): update dependency ubuntu to v26
 - [ ] <!-- approve-branch=renovate/reviewed-v01-publication-workflow -->chore(deps): update dependency ubuntu to v26

## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/runner-major -->chore(deps): update dependency ubuntu to v26
 - [ ] <!-- unschedule-branch=renovate/checkout-major -->chore(deps): update actions/checkout action to v5
 - [ ] <!-- unschedule-branch=renovate/checkout-minor -->chore(deps): update actions/checkout action to v4.2.0
 - [ ] <!-- unschedule-branch=renovate/httpx2-major -->chore(deps): update dependency httpx2 to v3.0.0
 - [ ] <!-- unschedule-branch=renovate/unmapped-major -->chore(deps): update dependency requests-extra to v2.0.0
 - [ ] <!-- unschedule-branch=renovate/unmapped-minor -->chore(deps): update dependency requests-extra to v1.2.1

## Pending Approval

 - [ ] <!-- approve-branch=renovate/rust-aligned -->chore(deps): update rust to v1.95.0
 - [ ] <!-- approve-branch=renovate/fair-fallback -->chore(deps): update dependency urllib3 to v2.8.1

## Awaiting Schedule

 - [ ] <!-- unschedule-branch=renovate/hf-fallback -->chore(deps): update dependency ruff to v0.17.7

## Detected Dependencies

<details><summary>github-actions (1)</summary>

<details><summary>.github/workflows/ungated-fixture.yml (2)</summary>

 - `actions/checkout v4.1.0@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` → [Updates: `v5.0.0`]
 - `ubuntu 24.04`

</details>

<details><summary>external/requirements.txt (1)</summary>

 - `requests-extra ==1.2.0` → [Updates: `==2.0.0`]

</details>

</details>
"""
        pinned = cii.evaluate_renovate_triage(
            REPO_ROOT,
            dashboard_markdown=custom_dashboard,
            source_revision=head_sha,
        )
        triage = cii.evaluate_renovate_triage(REPO_ROOT, dashboard_markdown=custom_dashboard)
        self.assertEqual(triage["dashboard"], pinned["dashboard"])
        if triage["audit_scope"] == "working_tree_clean":
            self.assertEqual(triage["updates"], pinned["updates"])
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
            by_branch["renovate/runner-major"]["disposition"],
            "staged_major_test_required",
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
            "held_pinned_contract",
        )
        for branch, group in (
            ("httpx2-major", "reviewed publisher environment"),
            ("fair-fallback", "FAIR derivative runtime"),
            ("hf-fallback", "reviewed publisher environment"),
        ):
            row = by_branch[f"renovate/{branch}"]
            self.assertEqual(row["disposition"], "held_pinned_contract")
            self.assertIn(f"renovate_approval_gate:{group}", row["policy_triggers"])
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
            "held_pinned_contract",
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
    """Verify CLI determinism, overwrite refusal, symlink refusal, and strict MD013."""

    def test_cli_determinism_overwrite_refusal_and_strict_md013(self) -> None:
        head_sha = _git_head_sha(REPO_ROOT)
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
                        head_sha,
                        "--observed-date",
                        "2026-12-15",
                    ]
                )
            self.assertEqual(rc_a, 0)
            payload_a = json.loads(stdout_a.getvalue())
            self.assertEqual(payload_a["audit_scope"], "git_commit_tree")

            stdout_b = io.StringIO()
            with redirect_stdout(stdout_b):
                rc_b = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(out_b),
                        "--source-revision",
                        head_sha,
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

            # Strict MD047: single trailing newline.
            readme_bytes = (out_a / cii.README_ARTIFACT_NAME).read_bytes()
            self.assertTrue(readme_bytes.endswith(b"\n"))
            self.assertFalse(readme_bytes.endswith(b"\n\n"))

            # Strict MD013 <= 80 chars on EVERY line (including table rows).
            readme_lines = (
                (out_a / cii.README_ARTIFACT_NAME).read_text(encoding="utf-8").splitlines()
            )
            for lineno, line in enumerate(readme_lines, 1):
                if len(line) > 80:
                    self.fail(f"MD013 violation at line {lineno} (len={len(line)}): {line!r}")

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
                        head_sha,
                    ]
                )
            self.assertEqual(rc_dup, 1)
            self.assertIn("Refusing to overwrite", stderr_dup.getvalue())
            self.assertEqual((out_a / cii.CII_ARTIFACT_NAME).read_bytes(), original_bytes)

            # Nonexistent source_revision exits cleanly with rc=1
            stderr_rev = io.StringIO()
            with redirect_stderr(stderr_rev):
                rc_rev = cii.main(
                    [
                        "--repo-root",
                        str(REPO_ROOT),
                        "--out-dir",
                        str(base / "bad_rev"),
                        "--source-revision",
                        NONEXISTENT_SHA,
                    ]
                )
            self.assertEqual(rc_rev, 1)
            self.assertIn("not a reachable Git commit", stderr_rev.getvalue())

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
                        head_sha,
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
                        head_sha,
                    ]
                )
            self.assertEqual(rc_sym, 1)

    def test_cli_external_dashboard_and_missing_dashboard_errors(self) -> None:
        head_sha = _git_head_sha(REPO_ROOT)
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
            dash_file.write_bytes(dash_file.read_bytes().replace(b"\n", b"\r\n"))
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
                        head_sha,
                    ]
                )
            self.assertEqual(rc_ok, 0)
            triage_data = json.loads(
                (out_dir / cii.TRIAGE_ARTIFACT_NAME).read_text(encoding="utf-8")
            )
            self.assertEqual(triage_data["dashboard"]["source_mode"], "external_markdown_file")
            self.assertEqual(triage_data["summary"]["total_updates"], 1)
            readme = (out_dir / cii.README_ARTIFACT_NAME).read_text()
            self.assertIn(f"--source-revision {head_sha}", readme)
            self.assertIn("--renovate-dashboard ./dashboard.md", readme)
            self.assertIn(triage_data["dashboard"]["markdown_sha256"], readme)
            self.assertEqual(
                triage_data["dashboard"]["markdown_sha256"],
                cii._sha256_bytes(dash_file.read_bytes()),
            )
            self.assertLessEqual(max(map(len, readme.splitlines())), 80)


if __name__ == "__main__":
    unittest.main()
