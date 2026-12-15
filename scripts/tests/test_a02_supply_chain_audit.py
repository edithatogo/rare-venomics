#!/usr/bin/env python3
"""Unit and negative-control tests for scripts/a02_supply_chain_audit.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import a02_supply_chain_audit as audit  # noqa: E402

VALID_SHA = "a" * 40
VALID_SHA_B = "b" * 40
VALID_UV_LOCK = (
    "version = 1\n\n"
    "[[package]]\n"
    'name = "demo-local"\n'
    'version = "0.1.0"\n'
    'source = { virtual = "." }\n\n'
    "[[package]]\n"
    'name = "demo-sdist"\n'
    'version = "1.2.3"\n'
    'source = { registry = "https://pypi.org/simple" }\n'
    'sdist = { hash = "sha256:' + ("1" * 64) + '" }\n\n'
    "[[package]]\n"
    'name = "demo-wheel"\n'
    'version = "2.0.0"\n'
    'source = { registry = "https://pypi.org/simple" }\n'
    'wheels = [{ hash = "sha256:' + ("2" * 64) + '" }]\n'
)
VALID_CARGO_LOCK = (
    "version = 4\n\n"
    "[[package]]\n"
    'name = "local-crate"\n'
    'version = "0.1.0"\n\n'
    "[[package]]\n"
    'name = "ext-crate"\n'
    'version = "1.0.0"\n'
    'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
    'checksum = "' + ("3" * 64) + '"\n'
)


def _write_clean_repo(root: Path) -> None:
    wf_dir = root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "clean.yml").write_text(
        "name: Clean CI\n"
        "on: [push]\n"
        "permissions:\n"
        "  contents: read\n"
        "jobs:\n"
        "  build:\n"
        "    runs-on: ubuntu-24.04\n"
        "    steps:\n"
        "      - name: Harden\n"
        f"        uses: step-security/harden-runner@{VALID_SHA}  # v2.24.0\n"
        "      - uses: actions/checkout@" + VALID_SHA_B + "\n"
        "        with:\n"
        "          persist-credentials: false\n"
        "      - uses: ./.github/actions/local-helper\n",
        encoding="utf-8",
    )
    for rel, content in (
        ("tools/hf-release/uv.lock", VALID_UV_LOCK),
        ("tools/catalogue/Cargo.lock", VALID_CARGO_LOCK),
        ("tools/sesame-rs/Cargo.lock", VALID_CARGO_LOCK),
    ):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


class ActualRepositoryAuditTests(unittest.TestCase):
    """Verify read-only audit behavior against the real repository files."""

    def test_real_repository_scan_reports_exact_digests_and_honest_gaps(self) -> None:
        receipt = audit.audit_repository(REPO_ROOT, source_revision="0" * 40)
        self.assertEqual(receipt["schema_version"], 1)
        self.assertEqual(receipt["work_package_id"], "WP-A02-SUPPLY-CHAIN-AUDIT-01")
        self.assertEqual(receipt["milestone"], "A02.security_supply_chain")
        self.assertIs(receipt["promotes_a02"], False)
        self.assertIs(receipt["admits_real_cohorts"], False)
        self.assertIs(receipt["offline_only"], True)

        summary = receipt["summary"]
        self.assertEqual(summary["workflows_scanned"], 36)
        self.assertEqual(summary["unpinned_external_action_refs"], 0)
        self.assertEqual(summary["lockfiles_checked"], 3)
        self.assertEqual(summary["lockfiles_valid"], 3)
        self.assertEqual(summary["locked_packages_total"], 243)

        finding_triples = {(f["code"], f["path"], f["subject"]) for f in receipt["findings"]}
        self.assertIn(
            (
                "checkout_persist_credentials_not_false",
                ".github/workflows/prune-merged-20261124.yml",
                "job:prune",
            ),
            finding_triples,
        )
        self.assertIn(
            (
                "missing_harden_runner",
                ".github/workflows/t01-cellosaurus-reference.yml",
                "job:reference-regression",
            ),
            finding_triples,
        )
        self.assertIn(
            (
                "missing_harden_runner",
                ".github/workflows/t01-lysosomal-design-reconciliation.yml",
                "job:design-regression",
            ),
            finding_triples,
        )

        for lf in receipt["lockfiles"]:
            actual_sha = hashlib.sha256((REPO_ROOT / lf["path"]).read_bytes()).hexdigest()
            self.assertEqual(lf["sha256"], actual_sha)
            self.assertTrue(lf["valid_lockfile"])


class WorkflowNegativeControlTests(unittest.TestCase):
    """Fault-injection tests for workflow pinning, permissions, and hardening."""

    def test_unpinned_tag_branch_and_reusable_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_clean_repo(root)
            wf = root / ".github" / "workflows" / "bad-pin.yml"
            wf.write_text(
                "name: Bad Pin\n"
                "permissions: {}\n"
                "jobs:\n"
                "  reusable-bad:\n"
                "    uses: org/repo/.github/workflows/reusable.yml@main\n"
                "  reusable-local:\n"
                "    uses: ./.github/workflows/local.yml\n"
                "  steps-bad:\n"
                "    runs-on: ubuntu-24.04\n"
                "    steps:\n"
                f"      - uses: step-security/harden-runner@{VALID_SHA}\n"
                "      - uses: actions/checkout@v4\n"
                "        with:\n"
                "          persist-credentials: false\n"
                "      - uses: owner/action-no-at\n",
                encoding="utf-8",
            )
            summary, findings = audit.audit_workflow_file(root, wf)
            codes = [f.code for f in findings]
            self.assertEqual(codes.count("unpinned_action_ref"), 3)
            self.assertEqual(summary["reusable_job_count"], 2)
            self.assertEqual(summary["local_action_refs"], 1)
            self.assertEqual(summary["external_action_refs"], 4)
            self.assertEqual(summary["pinned_external_action_refs"], 1)

    def test_permissions_write_all_missing_and_empty_mappings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)

            wf_write_all = wf_dir / "write-all.yml"
            wf_write_all.write_text(
                "name: Write All\n"
                "permissions: write-all\n"
                "jobs:\n"
                "  j1:\n"
                "    permissions: write-all\n"
                "    steps:\n"
                f"      - uses: step-security/harden-runner@{VALID_SHA}\n"
                "  j2:\n"
                "    permissions:\n"
                "    steps:\n"
                f"      - uses: step-security/harden-runner@{VALID_SHA}\n",
                encoding="utf-8",
            )
            _, findings_wa = audit.audit_workflow_file(root, wf_write_all)
            codes_wa = [f.code for f in findings_wa]
            self.assertEqual(codes_wa.count("permissions_write_all"), 2)
            self.assertEqual(codes_wa.count("empty_permissions_mapping"), 1)

            wf_missing = wf_dir / "missing-perms.yml"
            wf_missing.write_text(
                "name: Missing Perms\n"
                "jobs:\n"
                "  no-perms:\n"
                "    steps:\n"
                f"      - uses: step-security/harden-runner@{VALID_SHA}\n"
                "  has-perms:\n"
                "    permissions:\n"
                "      contents: read\n"
                "    steps:\n"
                f"      - uses: step-security/harden-runner@{VALID_SHA}\n",
                encoding="utf-8",
            )
            _, findings_mp = audit.audit_workflow_file(root, wf_missing)
            codes_mp = [f.code for f in findings_mp]
            self.assertEqual(codes_mp, ["missing_top_level_permissions", "missing_job_permissions"])

            wf_empty_top = wf_dir / "empty-top.yml"
            wf_empty_top.write_text(
                "name: Empty Top\n"
                "permissions:\n"
                "jobs:\n"
                "  j1:\n"
                "    steps:\n"
                f"      - uses: step-security/harden-runner@{VALID_SHA}\n",
                encoding="utf-8",
            )
            _, findings_et = audit.audit_workflow_file(root, wf_empty_top)
            self.assertEqual([f.code for f in findings_et], ["empty_permissions_mapping"])

    def test_checkout_persist_credentials_and_missing_harden_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            wf = wf_dir / "hardening-gaps.yml"
            wf.write_text(
                "name: Hardening Gaps\n"
                "permissions:\n"
                "  contents: read\n"
                "jobs:\n"
                "  unhardened:\n"
                "    runs-on: ubuntu-24.04\n"
                "    steps:\n"
                f"      - uses: actions/checkout@{VALID_SHA}\n"
                f"      - uses: actions/checkout@{VALID_SHA}\n"
                "        with:\n"
                "          persist-credentials: true\n"
                "      - run: echo ok\n",
                encoding="utf-8",
            )
            _, findings = audit.audit_workflow_file(root, wf)
            codes = [f.code for f in findings]
            self.assertEqual(codes.count("checkout_persist_credentials_not_false"), 2)
            self.assertEqual(codes.count("missing_harden_runner"), 1)
            self.assertIn("omits", findings[0].detail)
            self.assertIn("'persist-credentials: true'", findings[1].detail)

    def test_yaml_parser_comments_quotes_block_scalars_and_edge_shapes(self) -> None:
        # Direct helper checks for quotes, comments, and malformed entries.
        self.assertEqual(
            audit._strip_yaml_comment('val: "a # \\"b\\" c" # tail'),
            'val: "a # \\"b\\" c"',
        )
        self.assertEqual(audit._strip_yaml_comment("val: 'a # b' # tail"), "val: 'a # b'")
        self.assertEqual(audit._strip_yaml_comment("no-comment"), "no-comment")
        self.assertIsNone(audit._split_mapping_entry("no-colon-here"))
        self.assertIsNone(audit._split_mapping_entry("http://example.com"))
        self.assertIsNone(audit._split_mapping_entry(": empty-key"))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            wf = wf_dir / "edge.yml"
            wf.write_text(
                "# Header comment\n"
                "name: Edge Cases\n"
                "description: |\n"
                "  permissions: write-all\n"
                "on:\n"
                "  workflow_dispatch:\n"
                "    note: >\n"
                "      uses: bad/action@v1\n"
                "permissions:\n"
                "  contents: read\n"
                "  ignored-line-no-colon\n"
                "jobs:\n"
                "  - stray-list-before-job\n"
                "  orphan-not-a-map\n"
                "  bare-job:\n"
                "    stray-job-line\n"
                "    note: |\n"
                "      uses: fake/in-job-scalar@v1\n"
                "    env:\n"
                "      SCRIPT: |\n"
                "        uses: fake/in-env-scalar@v1\n"
                "    permissions:\n"
                "      contents: read\n"
                "      ignored-job-perm-line\n"
                "    steps:\n"
                "      stray-before-first-step\n"
                "      - run: |\n"
                "          uses: fake/in-step-run@v1\n"
                "      - with:\n"
                "          ignored-with-entry\n"
                "          script: >\n"
                "            uses: fake/in-with-scalar@v1\n"
                "      -\n"
                f"        uses: step-security/harden-runner@{VALID_SHA}\n"
                "        env:\n"
                "          BODY: |\n"
                "            uses: fake/nested-step-scalar@v1\n"
                "        with:\n"
                "          egress-policy: audit\n"
                "        not-a-mapping\n"
                "      - name: Checkout\n"
                f"        uses: 'actions/checkout@{VALID_SHA}'\n"
                "        with:\n"
                "          persist-credentials: 'false'\n"
                "        if: always()\n"
                "      - not-a-mapping-step\n"
                "    timeout-minutes: 5\n"
                "not-a-top-level-mapping\n",
                encoding="utf-8",
            )
            summary, findings = audit.audit_workflow_file(root, wf)
            self.assertEqual(findings, [])
            self.assertEqual(summary["external_action_refs"], 2)
            self.assertEqual(summary["pinned_external_action_refs"], 2)
            self.assertEqual(summary["harden_runner_jobs"], 1)
            self.assertEqual(summary["checkout_persist_credentials_false"], 1)

    def test_missing_workflows_directory_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = audit.audit_repository(root, lockfiles=())
            self.assertEqual(
                [f["code"] for f in receipt["findings"]], ["workflows_directory_missing"]
            )


class LockfileNegativeControlTests(unittest.TestCase):
    """Fault-injection tests for lockfile presence, parsing, schema, and pinning."""

    def test_missing_symlink_empty_and_corrupt_lockfiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, f_missing = audit.audit_lockfile(root, "tools/hf-release/uv.lock", "python-uv")
            self.assertEqual([f.code for f in f_missing], ["lockfile_missing"])

            # Path traversal outside repo root.
            _, f_escape = audit.audit_lockfile(root, "../outside.lock", "python-uv")
            self.assertEqual([f.code for f in f_escape], ["lockfile_missing"])

            # Symlink rejected.
            real_file = root / "real.lock"
            real_file.write_text(VALID_CARGO_LOCK, encoding="utf-8")
            sym = root / "sym.lock"
            sym.symlink_to(real_file)
            _, f_sym = audit.audit_lockfile(root, "sym.lock", "rust-cargo")
            self.assertEqual([f.code for f in f_sym], ["lockfile_missing"])

            # Empty lockfile.
            empty = root / "empty.lock"
            empty.write_bytes(b"")
            rep_empty, f_empty = audit.audit_lockfile(root, "empty.lock", "python-uv")
            self.assertEqual([f.code for f in f_empty], ["lockfile_empty"])
            self.assertTrue(rep_empty["exists"])
            self.assertFalse(rep_empty["non_empty"])

            # Malformed TOML.
            bad_toml = root / "bad.lock"
            bad_toml.write_text("version = [unclosed\n", encoding="utf-8")
            _, f_parse = audit.audit_lockfile(root, "bad.lock", "rust-cargo")
            self.assertEqual([f.code for f in f_parse], ["lockfile_parse_error"])

            # Invalid UTF-8.
            bad_utf8 = root / "bad_utf8.lock"
            bad_utf8.write_bytes(b"\xff\xfe\xfd")
            _, f_utf8 = audit.audit_lockfile(root, "bad_utf8.lock", "rust-cargo")
            self.assertEqual([f.code for f in f_utf8], ["lockfile_parse_error"])

    def test_invalid_schema_unpinned_packages_and_hash_variants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Boolean version rejected.
            bool_ver = root / "bool_ver.lock"
            bool_ver.write_text(
                'version = true\n[[package]]\nname = "a"\nversion = "1.0"\n',
                encoding="utf-8",
            )
            rep_bv, f_bv = audit.audit_lockfile(root, "bool_ver.lock", "rust-cargo")
            self.assertEqual([f.code for f in f_bv], ["lockfile_invalid_schema"])
            self.assertIsNone(rep_bv["lockfile_format_version"])

            # Valid int version but empty packages rejected.
            no_pkgs = root / "no_pkgs.lock"
            no_pkgs.write_text("version = 4\npackage = []\n", encoding="utf-8")
            rep_np, f_np = audit.audit_lockfile(root, "no_pkgs.lock", "rust-cargo")
            self.assertEqual([f.code for f in f_np], ["lockfile_invalid_schema"])
            self.assertEqual(rep_np["lockfile_format_version"], 4)

            # Non-dict package entry + bad version + missing name.
            unpinned = root / "unpinned.lock"
            unpinned.write_text(
                "version = 1\n"
                'package = ["not-a-table", { name = "badver", version = ">=1.0" }, '
                '{ version = "1.0" }]\n',
                encoding="utf-8",
            )
            rep_up, f_up = audit.audit_lockfile(root, "unpinned.lock", "python-uv")
            self.assertEqual([f.code for f in f_up], ["lockfile_unpinned_package"])
            self.assertEqual(rep_up["invalid_packages"], ["index:0", "badver", "index:2"])

            # External unhashed package variants (python-uv and rust-cargo).
            uv_unhashed = root / "uv_variants.lock"
            uv_unhashed.write_text(
                "version = 1\n\n"
                "[[package]]\n"
                'name = "no-source-local"\n'
                'version = "0.1.0"\n\n'
                "[[package]]\n"
                'name = "unhashed-registry"\n'
                'version = "1.0.0"\n'
                'source = { registry = "https://pypi.org/simple" }\n'
                'sdist = { url = "https://example.invalid/a.tar.gz" }\n'
                'wheels = ["not-a-dict", { url = "https://example.invalid/a.whl" }]\n\n'
                "[[package]]\n"
                'name = "unhashed-no-wheels"\n'
                'version = "1.0.1"\n'
                'source = { registry = "https://pypi.org/simple" }\n',
                encoding="utf-8",
            )
            rep_uv, f_uv = audit.audit_lockfile(root, "uv_variants.lock", "python-uv")
            self.assertEqual(f_uv, [])
            self.assertEqual(rep_uv["local_package_count"], 1)
            self.assertEqual(rep_uv["external_package_count"], 2)
            self.assertEqual(rep_uv["hashed_external_package_count"], 0)

            cargo_unhashed = root / "cargo_unhashed.lock"
            cargo_unhashed.write_text(
                "version = 4\n\n"
                "[[package]]\n"
                'name = "git-crate"\n'
                'version = "0.2.0"\n'
                'source = "git+https://example.invalid/repo"\n',
                encoding="utf-8",
            )
            rep_cg, f_cg = audit.audit_lockfile(root, "cargo_unhashed.lock", "rust-cargo")
            self.assertEqual(f_cg, [])
            self.assertEqual(rep_cg["external_package_count"], 1)
            self.assertEqual(rep_cg["hashed_external_package_count"], 0)


class CliAndArtifactBundleTests(unittest.TestCase):
    """CLI execution, stdout mode, single-file mode, and full qualification bundle."""

    def test_cli_stdout_and_single_json_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_clean_repo(root)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = audit.main(["--repo-root", str(root), "--source-revision", VALID_SHA])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["audit_status"], "clean")
            self.assertEqual(payload["summary"]["total_findings"], 0)

            out_file = root / "out" / "single_receipt.json"
            rc2 = audit.main(
                ["--repo-root", str(root), "--output", str(out_file), "--audit-date", "2026-12-15"]
            )
            self.assertEqual(rc2, 0)
            self.assertTrue(out_file.is_file())
            out_payload = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(out_payload["audit_status"], "clean")

    def test_cli_directory_bundle_inside_and_outside_repo_and_markdown_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as ext_tmp:
            root = Path(tmp)
            _write_clean_repo(root)

            # Inside repo root (clean audit -> zero findings branch in README + review).
            in_bundle = root / "research" / "qualification" / "clean-audit"
            rc = audit.main(
                [
                    "--repo-root",
                    str(root),
                    "--source-revision",
                    VALID_SHA,
                    "--output",
                    str(in_bundle),
                ]
            )
            self.assertEqual(rc, 0)
            review_in = json.loads((in_bundle / "review.json").read_text(encoding="utf-8"))
            self.assertEqual(review_in["disposition"], "clean_offline_audit")
            self.assertEqual(
                review_in["receipt_binding"]["path"],
                "research/qualification/clean-audit/receipt.json",
            )
            readme_clean = (in_bundle / "README.md").read_text(encoding="utf-8")
            self.assertIn("No workflow or lockfile supply-chain findings recorded.", readme_clean)
            self._assert_strict_markdown(readme_clean)

            # Outside repo root with findings (missing lockfile -> sha256=None branch in README).
            (root / "tools/sesame-rs/Cargo.lock").unlink()
            ext_bundle = Path(ext_tmp) / "bundle"
            rc2 = audit.main(
                [
                    "--repo-root",
                    str(root),
                    "--source-revision",
                    "short",
                    "--output",
                    str(ext_bundle),
                ]
            )
            self.assertEqual(rc2, 0)
            review_ext = json.loads((ext_bundle / "review.json").read_text(encoding="utf-8"))
            self.assertEqual(review_ext["disposition"], "real_gaps_recorded_without_relabeling")
            self.assertEqual(review_ext["receipt_binding"]["path"], "receipt.json")
            readme_ext = (ext_bundle / "README.md").read_text(encoding="utf-8")
            self.assertIn("`missing`", readme_ext)
            self._assert_strict_markdown(readme_ext)

    def _assert_strict_markdown(self, content: str) -> None:
        self.assertTrue(content.endswith("\n"))
        self.assertFalse(content.endswith("\n\n"))
        lines = content.splitlines()
        for idx, line in enumerate(lines):
            self.assertLessEqual(len(line), 80, f"MD013 violation on line {idx + 1}: {line}")
            if line.startswith("#"):
                if idx > 0:
                    self.assertEqual(lines[idx - 1], "", f"MD022 before heading line {idx + 1}")
                if idx + 1 < len(lines):
                    self.assertEqual(lines[idx + 1], "", f"MD022 after heading line {idx + 1}")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
