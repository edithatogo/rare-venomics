"""Trusted history delegation, safe logs and fail-closed execution contracts."""

import hashlib
import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hooks
import test_hooks as hook_fixtures
import yaml


class HistorySecretsContracts(unittest.TestCase):
    def setUp(self):
        self.fixture = hook_fixtures.NativeHookContracts()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.summary = self.fixture.base / "history-summary.json"
        self.mode = self.fixture.base / "history-mode.txt"
        self.marker = self.fixture.base / "history-command.json"
        source = self.fixture.guard / "scripts/secrets_scan.py"
        source.write_text(
            "import argparse,json,sys\nfrom pathlib import Path\n"
            "p=argparse.ArgumentParser();p.add_argument('--root');p.add_argument('--binary');"
            "p.add_argument('--full-history',action='store_true');a=p.parse_args()\n"
            "assert a.full_history\n"
            f"Path({str(self.marker)!r}).write_text(json.dumps(sys.argv[1:]))\n"
            "print('PRIVATE_SCANNER_STDERR',file=sys.stderr)\n"
            f"sys.stdout.write(Path({str(self.summary)!r}).read_text())\n"
            f"raise SystemExit(int(Path({str(self.mode)!r}).read_text()))\n"
        )
        self.fixture.command("git", "-C", str(self.fixture.guard), "add", ".")
        self.fixture.command(
            "git", "-C", str(self.fixture.guard), "commit", "--quiet", "-m", "History fixture"
        )
        revision = self.fixture.command(
            "git", "-C", str(self.fixture.guard), "rev-parse", "HEAD"
        ).stdout.strip()
        binding = patch.object(hooks, "PRIVACY_REVISION", revision)
        binding.start()
        self.addCleanup(binding.stop)
        hooks.install(self.fixture.tooling)

    def invoke(self, code, summary):
        self.mode.write_text(str(code))
        self.summary.write_text(json.dumps(summary) if not isinstance(summary, str) else summary)
        output = io.StringIO()
        with redirect_stdout(output):
            result = self.fixture.invoke("scan-history")
        return result, output.getvalue()

    @staticmethod
    def summary_for(code):
        return {
            "scanner": "gitleaks",
            "mode": "full_history",
            "status": "clean" if code == 0 else "findings",
            "detected_finding_count": code,
            "finding_count": code,
            "reviewed_nonsecret_count": 0,
            "counts_by_rule": {} if code == 0 else {"fictional-rule": 1},
            "summary_truncated": False,
            "findings": []
            if code == 0
            else [{"rule_id": "fictional-rule", "file": "withheld-path.txt", "line": 7}],
        }

    def test_full_history_delegation_preserves_counts_and_withholds_paths(self):
        for code in (0, 1):
            with self.subTest(code=code):
                summary = self.summary_for(code)
                summary["Secret"] = "PRIVATE_UNEXPECTED_FIELD"
                result, output = self.invoke(code, summary)
                self.assertEqual(result, code)
                receipt = json.loads(output)
                self.assertEqual(receipt["finding_count"], code)
                self.assertNotIn("withheld-path", output)
                self.assertNotIn("PRIVATE_SCANNER", output)
                self.assertNotIn("PRIVATE_UNEXPECTED", output)
                if code:
                    self.assertEqual(
                        receipt["findings"],
                        [
                            {
                                "rule_id": "fictional-rule",
                                "line": 7,
                                "path_sha256": hashlib.sha256(b"withheld-path.txt").hexdigest(),
                            }
                        ],
                    )
                self.assertEqual(
                    json.loads(self.marker.read_text()),
                    [
                        "--root",
                        str(self.fixture.root),
                        "--binary",
                        str(self.fixture.tooling.gitleaks),
                        "--full-history",
                    ],
                )

    def test_reviewed_findings_remain_explicit_and_errors_remain_failures(self):
        reviewed = self.summary_for(0)
        reviewed.update(
            status="reviewed_nonsecret", detected_finding_count=8, reviewed_nonsecret_count=8
        )
        code, output = self.invoke(0, reviewed)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["reviewed_nonsecret_count"], 8)
        code, output = self.invoke(
            2, {"scanner": "gitleaks", "status": "error", "error": "scanner_failed"}
        )
        self.assertEqual(
            (code, json.loads(output)), (2, {"scanner": "gitleaks", "status": "error"})
        )
        missing_findings = self.summary_for(0)
        missing_findings.pop("findings")
        for summary in (
            "not-json",
            [],
            {"scanner": "other"},
            {"scanner": "gitleaks", "mode": "staged"},
            missing_findings,
            self.summary_for(1),
        ):
            with self.subTest(summary=summary):
                code, output = self.invoke(0, summary)
                self.assertEqual((code, output), (2, ""))
        code, output = self.invoke(7, self.summary_for(0))
        self.assertEqual((code, output), (2, ""))
        for invalid_finding in (None, {"rule_id": "fictional-rule", "file": 7, "line": 1}):
            with self.subTest(invalid_finding=invalid_finding):
                summary = self.summary_for(1)
                summary["findings"] = [invalid_finding]
                self.assertEqual(self.invoke(1, summary), (2, ""))

    def test_missing_wrong_or_changed_tooling_stops_before_history_execution(self):
        for mutation in ("missing-config", "wrong-pin", "dirty-source"):
            with self.subTest(mutation=mutation):
                self.marker.unlink(missing_ok=True)
                if mutation == "missing-config":
                    with patch.object(
                        hooks, "configured_tooling", side_effect=hooks.HookError("Missing tools.")
                    ):
                        self.assertEqual(self.invoke(0, self.summary_for(0)), (2, ""))
                elif mutation == "wrong-pin":
                    with patch.object(hooks, "PRIVACY_REVISION", "0" * 40):
                        self.assertEqual(self.invoke(0, self.summary_for(0)), (2, ""))
                else:
                    (self.fixture.guard / "unexpected.py").write_text("changed = True\n")
                    self.assertEqual(self.invoke(0, self.summary_for(0)), (2, ""))
                self.assertFalse(self.marker.exists())

    def test_timeout_or_unavailable_scanner_cannot_pass(self):
        for error in (
            FileNotFoundError("PRIVATE_TOOL_PATH"),
            subprocess.TimeoutExpired(["PRIVATE_COMMAND"], 1),
        ):
            with (
                self.subTest(error=type(error).__name__),
                patch.object(hooks, "validate_tooling"),
                patch.object(hooks.subprocess, "run", side_effect=error),
            ):
                self.assertEqual(self.invoke(0, self.summary_for(0)), (2, ""))


class HistoryWorkflowContract(unittest.TestCase):
    def test_every_strict_route_prepares_the_same_pinned_tooling(self):
        source = Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml"
        workflow = yaml.safe_load(source.read_text())
        steps = workflow["jobs"]["strict-verification"]["steps"]
        setup = next(
            (i, row)
            for i, row in enumerate(steps)
            if row.get("name")
            == "Install pinned external privacy tooling for every strict execution"
        )
        replay = next(
            i
            for i, row in enumerate(steps)
            if row.get("name") == "Replay actual staged native hook on the current PR merge tree"
        )
        standalone = next(
            i for i, row in enumerate(steps) if row.get("name") == "Run strict verification"
        )
        self.assertNotIn("if", setup[1])
        self.assertLess(setup[0], replay)
        self.assertLess(setup[0], standalone)
        self.assertIn("checkout --quiet --detach " + hooks.PRIVACY_REVISION, setup[1]["run"])
        self.assertIn("scripts/hooks.py install", setup[1]["run"])
        self.assertNotIn("git clone", steps[replay]["run"])
        self.assertRegex(hooks.PRIVACY_REVISION, r"^[0-9a-f]{40}$")
        action = "edithatogo/repository-standards/.github/actions/privacy-secrets@"
        privacy_actions = [
            step["uses"]
            for job in workflow["jobs"].values()
            for step in job.get("steps", [])
            if step.get("uses", "").startswith(action)
        ]
        self.assertEqual(privacy_actions, [action + hooks.PRIVACY_REVISION])
        privacy_job_actions = [
            step["uses"]
            for step in workflow["jobs"]["privacy-and-secrets"]["steps"]
            if step.get("uses", "").startswith(action)
        ]
        self.assertEqual(privacy_job_actions, [action + hooks.PRIVACY_REVISION])
