"""Unit tests and negative controls for scripts/a07_ops_telemetry_audit.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import a07_ops_telemetry_audit as audit  # noqa: E402


def _make_run(
    run_id: int,
    *,
    workflow_id: int = 101,
    path: str = ".github/workflows/ci.yml",
    name: str = "Strict CI",
    status: str = "completed",
    conclusion: str | None = "success",
    created_at: str = "2026-12-10T00:00:00Z",
    run_started_at: str | None = "2026-12-10T00:00:10Z",
    updated_at: str | None = "2026-12-10T00:01:10Z",
) -> dict[str, Any]:
    return {
        "id": run_id,
        "workflow_id": workflow_id,
        "path": path,
        "name": name,
        "status": status,
        "conclusion": conclusion,
        "created_at": created_at,
        "run_started_at": run_started_at,
        "updated_at": updated_at,
    }


def _write_workflow(root: Path, filename: str, content: str) -> Path:
    wf_dir = root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    target = wf_dir / filename
    target.write_text(content, encoding="utf-8")
    return target


class TestActualRepositoryAudit(unittest.TestCase):
    """Verify read-only scan of actual repository workflows and operations-input.json."""

    def test_real_workflows_and_operations_input_snapshot(self) -> None:
        snapshot = REPO_ROOT / "research/qualification/assurance-2026-12-11/operations-input.json"
        source_sha = "c7cbd9c0992cb3f4e73679c894ef1c68f37a1af2"
        first = audit.run_audit(REPO_ROOT, snapshot, source_revision=source_sha)
        second = audit.run_audit(REPO_ROOT, snapshot, source_revision=source_sha)
        self.assertEqual(first, second)

        self.assertFalse(first["promotes_a07"])
        self.assertFalse(first["admits_real_cohorts"])
        self.assertTrue(first["timestamp_proxy_is_not_mttr"])
        self.assertTrue(first["timestamp_proxy_is_not_queue_cpu"])
        self.assertEqual(first["source_revision"], source_sha)

        wba = first["workflow_budget_audit"]
        self.assertGreaterEqual(wba["workflow_count"], 36)
        self.assertEqual(wba["timeout_audit"]["unbounded_timeout_jobs"], 0)
        self.assertEqual(wba["timeout_audit"]["excessive_timeout_jobs"], 0)
        self.assertEqual(wba["artifact_retention_audit"]["retention_violations"], 0)
        self.assertEqual(wba["cron_schedule_audit"]["utc_collision_count"], 0)
        self.assertEqual(wba["budget_violation_count"], 0)
        self.assertIn("ubuntu-24.04", wba["runner_inventory"]["label_counts"])
        self.assertIn("self-hosted", wba["runner_inventory"]["label_counts"])
        self.assertIn("ubuntu-latest", wba["runner_inventory"]["label_counts"])
        self.assertGreaterEqual(len(wba["runner_inventory"]["self_hosted_jobs"]), 2)
        self.assertGreaterEqual(len(wba["runner_inventory"]["ubuntu_latest_jobs"]), 1)

        snap = first["snapshot_telemetry"]
        assert snap is not None
        self.assertEqual(snap["snapshot_status"], "analyzed")
        self.assertEqual(snap["run_count"], 302)
        self.assertEqual(snap["workflow_family_count"], 14)
        self.assertTrue(snap["timestamp_proxy_is_not_mttr"])
        self.assertTrue(snap["timestamp_proxy_is_not_queue_cpu"])
        ci_family = next(
            fam for fam in snap["families"] if fam["path"] == ".github/workflows/ci.yml"
        )
        self.assertEqual(ci_family["run_count"], 183)
        self.assertEqual(ci_family["success_count"], 169)
        self.assertEqual(ci_family["failure_count"], 5)
        self.assertIsNotNone(ci_family["elapsed_wall_clock_proxy_seconds"]["p50"])
        self.assertIsNotNone(ci_family["elapsed_wall_clock_proxy_seconds"]["p95"])
        self.assertGreaterEqual(ci_family["recovery_interval_proxy_seconds"]["n"], 1)


class TestYamlAndCronHelpers(unittest.TestCase):
    """Exercise low-level YAML comment, runner extraction, and cron parsing branches."""

    def test_strip_yaml_comment_quotes_and_escapes(self) -> None:
        self.assertEqual(audit._strip_yaml_comment("'a # b' # trailing"), "'a # b'")
        self.assertEqual(audit._strip_yaml_comment('"a \\"# b" # trailing'), '"a \\"# b"')
        self.assertEqual(audit._strip_yaml_comment("# full comment"), "")
        self.assertEqual(audit._unquote_yaml_scalar("'quoted'"), "quoted")
        self.assertEqual(audit._unquote_yaml_scalar('"double"'), "double")
        self.assertEqual(audit._unquote_yaml_scalar("bare # comment"), "bare")

    def test_expand_and_parse_cron_valid_and_invalid(self) -> None:
        parsed = audit.parse_cron_expression("5,10-12/2 0/12 1-3 1,6 7")
        self.assertEqual(parsed["minutes"], [5, 10, 12])
        self.assertEqual(parsed["hours"], [0, 12])
        self.assertEqual(parsed["days_of_week"], [0])
        self.assertEqual(len(parsed["utc_slots"]), 6)

        with self.assertRaises(ValueError):
            audit.expand_cron_field("", 0, 59)
        for bad in ("abc", "*/0", "60", "10-5", "0-70"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit.expand_cron_field(bad, 0, 59)
        with self.assertRaises(ValueError):
            audit.parse_cron_expression("0 1 * *")

    def test_calendar_overlap_cases(self) -> None:
        mon = audit.parse_cron_expression("0 3 * * 1")
        tue = audit.parse_cron_expression("0 3 * * 2")
        jan = audit.parse_cron_expression("0 3 1 1 *")
        feb = audit.parse_cron_expression("0 3 1 2 *")
        both_restricted = audit.parse_cron_expression("0 3 15 * 1")
        self.assertFalse(audit._calendars_can_overlap(mon, tue))
        self.assertFalse(audit._calendars_can_overlap(jan, feb))
        self.assertTrue(audit._calendars_can_overlap(mon, both_restricted))

    def test_runner_extraction_and_classification(self) -> None:
        self.assertEqual(
            audit._extract_runner_labels("", ["self-hosted", "'Linux'"]),
            (["self-hosted", "Linux"], False),
        )
        self.assertEqual(audit._extract_runner_labels("", []), ([], False))
        self.assertEqual(
            audit._extract_runner_labels("[ubuntu-24.04, x64]", []),
            (["ubuntu-24.04", "x64"], False),
        )
        self.assertEqual(audit._extract_runner_labels("[]", []), ([], False))
        dyn_raw = "${{ fromJSON('[bad]' || '[\"self-hosted\",\"Linux\"]') }}"
        self.assertEqual(
            audit._extract_runner_labels(dyn_raw, []),
            (["self-hosted", "Linux"], True),
        )
        num_expr = "${{ fromJSON('[1, ]') }}"
        self.assertEqual(audit._extract_runner_labels(num_expr, []), ([num_expr], True))
        self.assertEqual(
            audit._extract_runner_labels("${{ matrix.os }}", []),
            (["${{ matrix.os }}"], True),
        )
        self.assertEqual(audit._classify_runner_labels([], False), "unspecified")
        self.assertEqual(
            audit._classify_runner_labels([], False, reusable_workflow=True),
            "reusable_workflow_call",
        )
        self.assertEqual(audit._classify_runner_labels(["self-hosted"], False), "self_hosted")
        self.assertEqual(audit._classify_runner_labels(["ubuntu-latest"], False), "ubuntu_latest")
        self.assertEqual(audit._classify_runner_labels(["ubuntu-24.04"], False), "ubuntu_pinned")
        self.assertEqual(
            audit._classify_runner_labels(["${{ matrix.os }}"], True),
            "dynamic_expression",
        )
        self.assertEqual(audit._classify_runner_labels(["macos-14"], False), "other_hosted")


class TestSyntheticWorkflowNegativeControls(unittest.TestCase):
    """Negative controls for timeout, concurrency, retention, cron, and runner auditing."""

    def test_missing_workflows_directory_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                audit.audit_workflows_directory(Path(tmp))

    def test_timeout_retention_concurrency_and_block_scalar_controls(self) -> None:
        wf_bad = """# leading comment
name: Synthetic Negative Controls
on:
  schedule:
    - cron: 'bad cron'
    - cron: '15 2 * * 1'
  workflow_dispatch:

permissions:
  contents: read

jobs:
  unbounded-job:
    runs-on: macos-14
    steps:
      - name: Decoy shell block
        run: |
          timeout-minutes: 5
          retention-days: 14
          cron: '0 0 * * *'
      - uses: actions/upload-artifact@v4
        with:
          name: no-retention
      - name: Excessive retention
        uses: actions/upload-artifact@v4
        with:
          retention-days: 120
        env:
          FOO: bar
      - name: Invalid retention
        uses: actions/upload-artifact
        with:
          retention-days: 0
      - run: |
          echo "inline dash block"
  excessive-timeout-job:
    runs-on:
      - self-hosted
      - Linux
    timeout-minutes: 180
    steps:
      - name: Good upload
        uses: actions/upload-artifact@v4
        with:
          retention-days: 30
  invalid-timeout-job:
    timeout-minutes: 0
    steps:
      - run: echo hi
"""
        wf_collide = """name: Colliding Schedule And Inline Concurrency
on:
  schedule:
    - cron: '15 2 * * *'
    - cron: '30 5 * * 1'
concurrency: inline-group-name
jobs:
  ok-job:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    concurrency:
      group: job-group
    env:
      NOTES: |
        timeout-minutes: 999
    steps:
      - name: Valid step
        run: echo ok
  non-key-line-ignored:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
"""
        wf_job_concurrency = """name: Complete Job Concurrency
on:
  schedule:
    - cron: '30 5 * * 2'
jobs:
  only-job:
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    concurrency: single-job-group
    steps:
      - run: echo ok
"""
        wf_cancel_other = """name: Concurrency Cancel Other
concurrency:
  group: g1
  cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}
  extra: value
jobs:
  called:
    uses: org/repo/.github/workflows/reusable.yml@main
    with:
      flag: true
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_workflow(root, "a_bad.yml", wf_bad)
            _write_workflow(root, "b_collide.yaml", wf_collide)
            _write_workflow(root, "c_job_conc.yml", wf_job_concurrency)
            _write_workflow(root, "d_cancel.yml", wf_cancel_other)
            (root / ".github" / "workflows" / "README.txt").write_text("ignore", encoding="utf-8")

            report = audit.audit_workflows_directory(root)
            codes = [item["code"] for item in report["findings"]]
            self.assertIn("malformed_cron_expression", codes)
            self.assertIn("missing_timeout_minutes", codes)
            self.assertIn("excessive_timeout_minutes", codes)
            self.assertIn("invalid_timeout_minutes", codes)
            self.assertIn("missing_runs_on", codes)
            self.assertIn("missing_retention_days", codes)
            self.assertIn("excessive_retention_days", codes)
            self.assertIn("invalid_retention_days", codes)
            self.assertIn("missing_concurrency_group", codes)
            self.assertIn("cron_utc_collision", codes)

            self.assertEqual(report["timeout_audit"]["unbounded_timeout_jobs"], 1)
            self.assertEqual(report["timeout_audit"]["excessive_timeout_jobs"], 1)
            self.assertEqual(report["timeout_audit"]["invalid_timeout_jobs"], 1)
            self.assertEqual(report["artifact_retention_audit"]["retention_violations"], 3)
            self.assertEqual(report["concurrency_audit"]["workflows_with_concurrency"], 3)
            self.assertEqual(report["concurrency_audit"]["workflows_without_concurrency"], 1)

            self.assertEqual(report["cron_schedule_audit"]["utc_collision_count"], 1)
            self.assertEqual(report["cron_schedule_audit"]["utc_time_coincidence_count"], 2)
            collisions = {c["utc_time"]: c for c in report["cron_schedule_audit"]["utc_collisions"]}
            self.assertTrue(collisions["02:15"]["calendar_overlap"])
            self.assertFalse(collisions["05:30"]["calendar_overlap"])
            self.assertIn("cron_utc_time_coincidence", codes)

    def test_indentationless_steps_sequence_captures_upload_retention_violation(self) -> None:
        wf_indentless = """name: Indentationless YAML Sequences
on:
  schedule:
  - cron: '11 4 * * 1'
concurrency:
  group: indentless
  cancel-in-progress: true
jobs:
  upload-job:
    runs-on:
    - ubuntu-24.04
    steps:
    - uses: actions/upload-artifact@v4
      with:
        name: excessive-direct
        retention-days: 120
    - name: Named excessive upload
      uses: actions/upload-artifact@v4
      with:
        name: excessive-named
        retention-days: 150
    -
      uses: actions/upload-artifact@v4
      with:
        name: bare-dash-ok
        retention-days: 30
    timeout-minutes: 30
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_workflow(root, "indentless.yml", wf_indentless)
            report = audit.audit_workflows_directory(root)

            self.assertEqual(report["job_count"], 1)
            self.assertEqual(report["timeout_audit"]["jobs_with_timeout"], 1)
            self.assertEqual(report["timeout_audit"]["unbounded_timeout_jobs"], 0)
            self.assertEqual(report["cron_schedule_audit"]["cron_expression_count"], 1)
            self.assertEqual(report["artifact_retention_audit"]["upload_step_count"], 3)
            self.assertEqual(report["artifact_retention_audit"]["retention_violations"], 2)
            self.assertEqual(report["budget_violation_count"], 2)

            violation_codes = [
                f["code"] for f in report["findings"] if f["severity"] == "budget_violation"
            ]
            self.assertEqual(
                violation_codes,
                ["excessive_retention_days", "excessive_retention_days"],
            )
            uploads = report["workflows"][0]["jobs"][0]["artifact_uploads"]
            self.assertEqual([u["retention_days"] for u in uploads], [120, 150, 30])
            self.assertEqual(
                [u["retention_status"] for u in uploads],
                ["exceeds_budget", "exceeds_budget", "ok"],
            )

    def test_cron_disjoint_days_excluded_from_collision_budget_violations(self) -> None:
        wf_mon = """name: Monday Schedule
on:
  schedule:
    - cron: '0 3 * * 1'
concurrency:
  group: mon
jobs:
  mon-job:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - run: echo mon
"""
        wf_tue = """name: Tuesday Schedule
on:
  schedule:
    - cron: '0 3 * * 2'
concurrency:
  group: tue
jobs:
  tue-job:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - run: echo tue
"""
        wf_daily = """name: Daily Schedule
on:
  schedule:
    - cron: '0 3 * * *'
concurrency:
  group: daily
jobs:
  daily-job:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - run: echo daily
"""
        with tempfile.TemporaryDirectory() as tmp:
            disjoint_root = Path(tmp) / "disjoint"
            _write_workflow(disjoint_root, "mon.yml", wf_mon)
            _write_workflow(disjoint_root, "tue.yml", wf_tue)
            disjoint = audit.audit_workflows_directory(disjoint_root)

            self.assertEqual(disjoint["cron_schedule_audit"]["utc_collision_count"], 0)
            self.assertEqual(disjoint["cron_schedule_audit"]["utc_time_coincidence_count"], 1)
            self.assertEqual(disjoint["budget_violation_count"], 0)
            self.assertEqual(disjoint["advisory_finding_count"], 1)
            self.assertEqual(len(disjoint["cron_schedule_audit"]["utc_collisions"]), 1)
            self.assertFalse(
                disjoint["cron_schedule_audit"]["utc_collisions"][0]["calendar_overlap"]
            )
            self.assertEqual(disjoint["findings"][0]["severity"], "advisory")
            self.assertEqual(disjoint["findings"][0]["code"], "cron_utc_time_coincidence")

            overlap_root = Path(tmp) / "overlap"
            _write_workflow(overlap_root, "mon.yml", wf_mon)
            _write_workflow(overlap_root, "daily.yml", wf_daily)
            overlap = audit.audit_workflows_directory(overlap_root)

            self.assertEqual(overlap["cron_schedule_audit"]["utc_collision_count"], 1)
            self.assertEqual(overlap["cron_schedule_audit"]["utc_time_coincidence_count"], 1)
            self.assertEqual(overlap["budget_violation_count"], 1)
            self.assertEqual(overlap["advisory_finding_count"], 0)
            self.assertTrue(overlap["cron_schedule_audit"]["utc_collisions"][0]["calendar_overlap"])
            self.assertEqual(overlap["findings"][0]["severity"], "budget_violation")
            self.assertEqual(overlap["findings"][0]["code"], "cron_utc_collision")

    def test_empty_workflows_directory_and_edge_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_workflow(
                root,
                "minimal.yml",
                "- stray-top-list\non:\n  schedule:\n    - not-cron-entry\n"
                "concurrency:\n  not-a-kv-line\n  group: g\n"
                "jobs:\n  # comment\n  not-a-job-key\n  j1:\n"
                "    - stray-job-list\n    runs-on: ubuntu-24.04\n"
                "    steps:\n      - plain-string-step\n      not-a-kv-line\n"
                "    timeout-minutes: not-a-number\n",
            )
            res = audit.audit_workflows_directory(root)
            self.assertEqual(res["job_count"], 1)

            empty_root = Path(tmp) / "empty"
            (empty_root / ".github" / "workflows").mkdir(parents=True)
            empty_res = audit.audit_workflows_directory(empty_root)
            self.assertEqual(empty_res["workflow_count"], 0)
            self.assertIsNone(empty_res["timeout_audit"]["min_timeout_minutes"])


class TestSnapshotTelemetryAnalyzer(unittest.TestCase):
    def test_only_observed_consistent_completions_count_or_close_an_episode(self):
        rows = [
            _make_run(1, conclusion="failure"),
            _make_run(2, status="in_progress"),
            _make_run(3, conclusion=None),
            _make_run(4, updated_at=None),
            _make_run(5, conclusion="cancelled"),
            _make_run(6, status="success", conclusion=None),
            _make_run(7, conclusion="unrecognized"),
            _make_run(8, updated_at="2026-12-10T00:06:00Z"),
            _make_run(9, conclusion="timed_out", updated_at=None),
            _make_run(10, status="queued", conclusion=None),
        ]

        def family():
            report = audit.analyze_run_snapshot(
                {"observed_at": "2026-12-10T00:05:00Z", "runs": rows}
            )
            result = report["families"][0]
            self.assertEqual(result["outcomes"], report["overall_outcomes"])
            self.assertEqual(sum(result["outcomes"].values()), len(rows))
            self.assertLessEqual(
                result["success_count"] + result["failure_count"], result["completed_count"]
            )
            return result

        before = family()
        self.assertEqual(
            before["outcomes"],
            {
                "failure": 1,
                "cancelled": 1,
                "queued": 1,
                "unknown_state": 2,
                "inconsistent_state": 2,
                "unknown_completion_time": 2,
                "unknown_after_observation": 1,
            },
        )
        self.assertEqual(before["completed_count"], 2)
        self.assertEqual(before["elapsed_wall_clock_proxy_seconds"]["n"], 2)
        self.assertEqual(before["success_count"], 0)
        self.assertEqual(before["decisive_success_rate"], 0)
        self.assertFalse(before["recovery_pairs"])
        self.assertEqual(before["unresolved_failure_episode"]["failed_runs_in_episode"], 1)
        rows.append(_make_run(11, updated_at="2026-12-10T00:05:00Z"))
        after = family()
        self.assertEqual(after["success_count"], 1)
        self.assertEqual(after["decisive_success_rate"], 0.5)
        self.assertIsNone(after["unresolved_failure_episode"])
        self.assertEqual(after["recovery_pairs"][0]["recovered_by_run_id"], 11)

    """Test empty, malformed, and realistic synthetic Actions run snapshots."""

    def test_empty_snapshot_returns_advisory_and_honesty_flags(self) -> None:
        res = audit.analyze_run_snapshot(
            {
                "schema_version": 1,
                "repository": "edithatogo/rare-venomics",
                "observed_at": "2026-12-15T00:00:00Z",
                "pagination": {"reported_total": 0},
                "runs": [],
            }
        )
        self.assertEqual(res["snapshot_status"], "empty_snapshot")
        self.assertEqual(res["run_count"], 0)
        self.assertTrue(res["timestamp_proxy_is_not_mttr"])
        self.assertTrue(res["timestamp_proxy_is_not_queue_cpu"])
        self.assertEqual(res["findings"][0]["code"], "empty_run_snapshot")

    def test_recovery_order_cancellation_and_unresolved_episodes(self) -> None:
        runs = [
            _make_run(
                1,
                conclusion="failure",
                created_at="2026-12-10T00:01:00Z",
                run_started_at="2026-12-10T00:01:05Z",
                updated_at="2026-12-10T00:02:00Z",
            ),
            _make_run(
                2,
                conclusion="timed_out",
                created_at="2026-12-10T00:02:00Z",
                run_started_at="2026-12-10T00:02:10Z",
                updated_at="2026-12-10T00:03:00Z",
            ),
            _make_run(
                3,
                conclusion="cancelled",
                created_at="2026-12-10T00:03:00Z",
                run_started_at="2026-12-10T00:03:05Z",
                updated_at="2026-12-10T00:04:00Z",
            ),
            _make_run(
                4,
                conclusion="success",
                created_at="2026-12-10T00:04:00Z",
                run_started_at="2026-12-10T00:04:10Z",
                updated_at="2026-12-10T00:05:00Z",
            ),
            _make_run(
                5,
                conclusion="failure",
                created_at="2026-12-10T00:06:00Z",
                run_started_at=None,
                updated_at="2026-12-10T00:07:00Z",
            ),
            _make_run(
                6,
                workflow_id=202,
                path=".github/workflows/other.yml",
                status="in_progress",
                conclusion=None,
                created_at="2026-12-10T00:08:00Z",
                run_started_at=None,
                updated_at=None,
            ),
        ]
        res = audit.analyze_run_snapshot({"runs": list(reversed(runs))})
        self.assertEqual(res["workflow_family_count"], 2)
        ci = next(f for f in res["families"] if f["workflow_id"] == 101)
        self.assertEqual(ci["recovery_interval_proxy_seconds"]["n"], 1)
        self.assertEqual(ci["recovery_interval_proxy_seconds"]["p50"], 180.0)
        self.assertEqual(ci["recovery_pairs"][0]["failed_runs_in_episode"], 2)
        self.assertFalse(ci["recovery_pairs"][0]["prior_success_observed"])
        self.assertIsNotNone(ci["unresolved_failure_episode"])
        self.assertTrue(ci["unresolved_failure_episode"]["prior_success_observed"])

        other = next(f for f in res["families"] if f["workflow_id"] == 202)
        self.assertIsNone(other["decisive_success_rate"])
        self.assertEqual(other["elapsed_wall_clock_proxy_seconds"]["n"], 0)

    def test_malformed_snapshots_rejected(self) -> None:
        bad_payloads: list[Any] = [
            "not-a-dict",
            {"schema_version": 2, "runs": []},
            {"schema_version": True, "runs": []},
            {"observed_at": "2026-12-10T00:00:00", "runs": []},
            {"observed_at": "not-a-date", "runs": []},
            {"observed_at": 12345, "runs": []},
            {"runs": "not-a-list"},
            {"pagination": "bad", "runs": []},
            {"pagination": {"reported_total": 5}, "runs": []},
            {"runs": ["not-a-dict"]},
            {"runs": [_make_run(0)]},
            {"runs": [_make_run(1), _make_run(1)]},
            {"runs": [_make_run(1, workflow_id=0)]},
            {"runs": [_make_run(1, status="")]},
            {"runs": [_make_run(1, conclusion="")]},
            {
                "runs": [
                    _make_run(
                        1,
                        created_at="2026-12-10T00:05:00Z",
                        run_started_at="2026-12-10T00:04:00Z",
                    )
                ]
            },
            {
                "runs": [
                    _make_run(
                        1,
                        created_at="2026-12-10T00:05:00Z",
                        run_started_at="2026-12-10T00:05:10Z",
                        updated_at="2026-12-10T00:05:05Z",
                    )
                ]
            },
        ]
        for idx, payload in enumerate(bad_payloads):
            with self.subTest(idx=idx), self.assertRaises(ValueError):
                audit.analyze_run_snapshot(payload)


class TestCliAndValidation(unittest.TestCase):
    """Test CLI flags, output writing, overwrite refusal, and subprocess execution."""

    def test_cli_stdout_and_output_file_and_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            _write_workflow(
                root,
                "ci.yml",
                "name: CI\nconcurrency:\n  group: ci\n  cancel-in-progress: true\n"
                "jobs:\n  test:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 15\n"
                "    steps:\n      - run: echo ok\n",
            )
            snap_outside = Path(tmp) / "outside_snapshot.json"
            snap_outside.write_text(json.dumps({"runs": [_make_run(1)]}), encoding="utf-8")

            stdout_buf = io.StringIO()
            with contextlib.redirect_stdout(stdout_buf):
                rc = audit.main(["--repo-root", str(root)])
            self.assertEqual(rc, 0)
            parsed = json.loads(stdout_buf.getvalue())
            self.assertIsNone(parsed["snapshot_telemetry"])
            self.assertFalse(parsed["promotes_a07"])
            self.assertTrue(parsed["timestamp_proxy_is_not_mttr"])

            out_file = Path(tmp) / "nested" / "receipt.json"
            rc2 = audit.main(
                [
                    "--repo-root",
                    str(root),
                    "--snapshot",
                    str(snap_outside),
                    "--output",
                    str(out_file),
                ]
            )
            self.assertEqual(rc2, 0)
            receipt = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(receipt["snapshot_input"]["path"], "outside_snapshot.json")

            with self.assertRaises(FileExistsError):
                audit.main(["--repo-root", str(root), "--output", str(out_file)])

            rc3 = audit.main(["--repo-root", str(root), "--output", str(out_file), "--overwrite"])
            self.assertEqual(rc3, 0)

            with self.assertRaises(ValueError):
                audit.main(
                    [
                        "--repo-root",
                        str(root),
                        "--snapshot",
                        str(snap_outside),
                        "--output",
                        str(snap_outside),
                    ]
                )

            bad_json = Path(tmp) / "corrupt.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(ValueError):
                audit.run_audit(root, bad_json)

            with self.assertRaises(ValueError):
                audit.run_audit(root, max_timeout_minutes=0)
            with self.assertRaises(ValueError):
                audit.run_audit(root, max_retention_days=0)
            with self.assertRaises(ValueError):
                audit.run_audit(root, source_revision="not-a-sha")

    def test_cli_subprocess_under_pythonwarnings_error(self) -> None:
        env = dict(os.environ)
        env["PYTHONWARNINGS"] = "error"
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "a07_ops_telemetry_audit.py"),
                "--repo-root",
                str(REPO_ROOT),
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)
        self.assertFalse(data["promotes_a07"])
        self.assertFalse(data["admits_real_cohorts"])


if __name__ == "__main__":
    unittest.main()
