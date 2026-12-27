"""Offline unit tests for scripts/work_package_receiving_audit.py."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import work_package_receiving_audit as audit

REPO_ROOT = Path(__file__).resolve().parents[2]
VALID_COMMIT_A = "a" * 40
VALID_COMMIT_B = "b" * 40


def _write_json(path: Path, payload: object) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, indent=2) + "\n").encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _make_clean_repo(tmp_path: Path) -> tuple[Path, str]:
    receipt = tmp_path / "research" / "qualification" / "r1.json"
    receipt_sha = _write_json(receipt, {"ok": True})
    _write_json(
        tmp_path / "conductor" / "dependencies.json",
        {
            "milestones": [
                {"id": "T02.results", "requires": [], "status": "in_progress"},
                {"id": "T03.results", "requires": [], "status": "planned"},
            ]
        },
    )
    _write_json(
        tmp_path / "conductor" / "work-packages" / "WP-TEST-01.json",
        {
            "id": "WP-TEST-01",
            "status": "received",
            "pull_request": 101,
            "writers": [{"owner": "root", "paths": ["scripts/a.py"]}],
            "evidence": [
                {
                    "kind": "acceptance",
                    "path": "research/qualification/r1.json",
                    "sha256": receipt_sha,
                    "source_sha": VALID_COMMIT_A,
                },
                {
                    "kind": "receiving",
                    "path": "research/qualification/r1.json",
                    "sha256": receipt_sha,
                    "source_sha": VALID_COMMIT_B,
                },
            ],
        },
    )
    _write_json(
        tmp_path / "conductor" / "work-packages" / "WP-ACTIVE-01.json",
        {
            "id": "WP-ACTIVE-01",
            "status": "active",
            "pull_request": None,
            "writers": [{"owner": "root", "paths": ["scripts/b.py", "scripts/b2.py"]}],
            "evidence": [],
        },
    )
    return tmp_path, receipt_sha


class WorkPackageReceivingAuditTests(unittest.TestCase):
    def test_paths_overlap_exact_prefix_and_disjoint(self) -> None:
        self.assertTrue(audit.paths_overlap("scripts/a.py", "scripts/a.py"))
        self.assertTrue(audit.paths_overlap("scripts/", "scripts/a.py"))
        self.assertTrue(audit.paths_overlap("scripts/a.py", "scripts/"))
        self.assertTrue(audit.paths_overlap("scripts/", "scripts"))
        self.assertFalse(audit.paths_overlap("scripts", "scripts/a.py"))
        self.assertFalse(audit.paths_overlap("scripts/a.py", "scripts/ab.py"))

    def test_reserved_states_and_intra_package_writer_conflicts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root, _ = _make_clean_repo(Path(temporary))
            path = root / "conductor/work-packages/WP-ACTIVE-01.json"
            package = json.loads(path.read_text())
            package["writers"].append({"owner": "other", "paths": ["scripts/"]})
            for state in ("active", "held", "review", "planned", "in_progress"):
                with self.subTest(status=state):
                    _write_json(path, {**package, "status": state})
                    report = audit.audit_repository(root, guarded_milestones=("T02.results",))
                    codes = [row["code"] for row in report["findings"]]
                    if state == "planned":
                        self.assertTrue(report["audit_passed"])
                    elif state == "in_progress":
                        self.assertEqual(codes, ["invalid_package_status"])
                    else:
                        self.assertEqual(codes, ["active_writer_overlap"] * 2)

    def test_reserved_paths_are_literal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = _make_clean_repo(Path(tmp))
            path = root / "conductor/work-packages/WP-ACTIVE-01.json"
            pkg = json.loads(path.read_bytes())
            pkg["writers"][0]["paths"] = ["scripts/*", "../outside", ".git/objects", "scripts//"]
            _write_json(path, pkg)
            result = audit.audit_repository(root, guarded_milestones=("T02.results",))
            self.assertEqual([x["code"] for x in result["findings"]], ["invalid_reservation"] * 4)

    def test_clean_synthetic_repo_and_cli_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = _make_clean_repo(Path(tmp))
            report = audit.audit_repository(root, guarded_milestones=("T02.results", "T03.results"))
            self.assertTrue(report["audit_passed"])
            self.assertEqual(report["package_count"], 2)
            self.assertEqual(report["received_count"], 1)
            self.assertEqual(report["active_packages"], ["WP-ACTIVE-01"])
            self.assertEqual(report["checked_evidence_entries"], 2)
            self.assertEqual(report["findings"], [])

            md = audit.render_audit_markdown(report)
            self.assertIn("**PASSED**", md)
            self.assertIn("- `WP-ACTIVE-01`", md)

            json_out = root / "out" / "audit.json"
            md_out = root / "out" / "audit.md"
            rc_fail = audit.main(
                [
                    "--root",
                    str(root),
                    "--json-out",
                    str(json_out),
                    "--md-out",
                    str(md_out),
                    "--check",
                ]
            )
            self.assertEqual(rc_fail, 1)
            self.assertTrue(json_out.is_file())
            self.assertTrue(md_out.is_file())
            self.assertIn("**FAILED**", md_out.read_text(encoding="utf-8"))

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_ok = audit.main(["--root", str(root)])
            self.assertEqual(rc_ok, 0)
            captured = json.loads(buf.getvalue())
            self.assertEqual(captured["package_count"], 2)

    def test_missing_dirs_and_non_object_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(FileNotFoundError, "work-packages"):
                audit.audit_repository(root)
            (root / "conductor" / "work-packages").mkdir(parents=True)
            with self.assertRaisesRegex(FileNotFoundError, "dependencies"):
                audit.audit_repository(root)
            (root / "conductor" / "dependencies.json").write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Expected JSON object"):
                audit.audit_repository(root)

    def test_detects_all_receiving_overlap_and_promotion_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root, receipt_sha = _make_clean_repo(Path(tmp))
            _write_json(
                root / "conductor" / "dependencies.json",
                {"milestones": [{"id": "T02.results", "requires": [], "status": "complete"}]},
            )
            _write_json(
                root / "conductor" / "work-packages" / "WP-BAD-PR.json",
                {
                    "id": "WP-BAD-PR",
                    "status": "received",
                    "pull_request": 101,
                    "writers": [],
                    "evidence": "not-a-list",
                },
            )
            _write_json(
                root / "conductor" / "work-packages" / "WP-NO-PR.json",
                {
                    "id": "WP-NO-PR",
                    "status": "received",
                    "pull_request": None,
                    "writers": [],
                    "evidence": [
                        {
                            "kind": "acceptance",
                            "path": "../outside.txt",
                            "sha256": "bad",
                            "source_sha": "short",
                        },
                        {
                            "kind": "acceptance",
                            "path": "research/qualification/missing.json",
                            "sha256": receipt_sha,
                        },
                        {
                            "kind": "execution",
                            "path": "research/qualification/r1.json",
                            "sha256": "0" * 64,
                        },
                    ],
                },
            )
            _write_json(
                root / "conductor" / "work-packages" / "WP-NEG-PR.json",
                {
                    "id": "WP-NEG-PR",
                    "status": "active",
                    "pull_request": -5,
                    "writers": [{"owner": "other", "paths": ["scripts/b.py"]}],
                    "evidence": [],
                },
            )

            report = audit.audit_repository(root, guarded_milestones=("T02.results", "T03.results"))
            self.assertFalse(report["audit_passed"])
            codes = {item["code"] for item in report["findings"]}
            expected_codes = {
                "duplicate_pull_request",
                "invalid_evidence",
                "missing_pull_request",
                "invalid_sha256",
                "invalid_source_sha",
                "unsafe_evidence_path",
                "missing_evidence_file",
                "evidence_sha256_mismatch",
                "missing_receiving_receipts",
                "invalid_pull_request",
                "active_writer_overlap",
                "unexpected_empirical_promotion",
                "missing_guarded_milestone",
            }
            self.assertTrue(expected_codes <= codes)
            md = audit.render_audit_markdown(report)
            self.assertIn("## Findings", md)
            self.assertIn("active_writer_overlap", md)

    def test_render_markdown_when_no_active_packages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = _make_clean_repo(Path(tmp))
            (root / "conductor" / "work-packages" / "WP-ACTIVE-01.json").unlink()
            report = audit.audit_repository(root, guarded_milestones=("T02.results", "T03.results"))
            md = audit.render_audit_markdown(report)
            self.assertIn("- None", md)

    def test_live_repository_audit_passes(self) -> None:
        report = audit.audit_repository(REPO_ROOT)
        self.assertTrue(report["audit_passed"], report["findings"])
        self.assertGreaterEqual(report["package_count"], 50)
        for status in report["guarded_empirical_milestones"].values():
            self.assertNotEqual(status, "complete")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = audit.main(["--root", str(REPO_ROOT), "--check"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
