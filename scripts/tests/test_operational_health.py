"""Invented run histories test measurement and censoring, not service reliability."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import operational_health as health


def run(number, outcome, minute, workflow=1):
    return {
        "id": number,
        "workflow_id": workflow,
        "event": "push",
        "head_branch": "main",
        "html_url": f"https://github.com/{health.REPOSITORY}/actions/runs/{number}",
        "created_at": f"2026-12-10T00:{minute:02}:00Z",
        "run_started_at": f"2026-12-10T00:{minute:02}:10Z",
        "updated_at": f"2026-12-10T00:{minute:02}:40Z",
        "status": "completed",
        "conclusion": outcome,
        "name": "invented",
        "path": "ci.yml",
    }


def capture(runs):
    return {
        "schema_version": 1,
        "repository": health.REPOSITORY,
        "observed_at": "2026-12-10T01:00:00Z",
        "runs": runs,
        "pagination": {"reported_total": len(runs)},
    }


class MeasurementTests(unittest.TestCase):
    def test_invalid_and_unobserved_states_cannot_claim_recovery(self):
        rows = [
            run(1, "failure", 1),
            {**run(2, "success", 2), "status": "in_progress"},
            run(3, None, 3),
            {**run(4, "success", 4), "updated_at": None},
            run(5, "cancelled", 5),
            {**run(6, None, 6), "status": "success"},
            run(7, "unrecognized", 7),
            {**run(8, "success", 8), "updated_at": "2026-12-10T02:00:00Z"},
            {**run(9, None, 9), "status": "queued"},
        ]
        before = self.measure(rows)["workflows"][0]
        self.assertEqual(
            before["outcomes"],
            {
                "failure": 1,
                "cancelled": 1,
                "queued": 1,
                "unknown_state": 2,
                "inconsistent_state": 2,
                "unknown_completion_time": 1,
                "unknown_after_observation": 1,
            },
        )
        self.assertEqual(before["post_window_outcomes"], {})
        self.assertEqual(before["elapsed_upper_bound_seconds"]["n"], 2)
        self.assertIsNone(before["last_success_updated_at"])
        self.assertEqual(before["unresolved_failure_episode"]["failed_runs"], 1)
        rows.append(run(10, "success", 10))
        after = self.measure(rows)["workflows"][0]
        self.assertEqual(after["recovery_pairs"][0]["recovered_by_run"], 10)
        self.assertIsNone(after["unresolved_failure_episode"])
        self.assertEqual(after["outcomes"]["success"], 1)

    def test_start_after_the_window_without_update_is_not_an_active_observation(self):
        active = run(1, None, 2)
        active.update(status="in_progress", run_started_at="2026-12-10T00:20:00Z")
        del active["updated_at"]
        summary = health.measure(capture([active]), self.start, "2026-12-10T00:10:00Z")
        result = summary["workflows"][0]
        self.assertEqual(result["outcomes"], {"unknown_at_window_end": 1})
        self.assertEqual(result["post_window_outcomes"], {"in_progress": 1})
        self.assertEqual(result["queue_seconds"]["n"], 0)
        active["run_started_at"] = "2026-12-10T02:00:00Z"
        future = self.measure([active])["workflows"][0]
        self.assertEqual(future["outcomes"], {"unknown_after_observation": 1})
        self.assertEqual(future["post_window_outcomes"], {})

    start = "2026-12-10T00:00:00Z"
    end = "2026-12-10T01:00:00Z"

    def measure(self, rows):
        return health.measure(capture(rows), self.start, self.end)

    def test_recovery_keeps_consecutive_failures_cancellation_and_censoring(self):
        rows = [
            run(1, "failure", 1),
            run(2, "timed_out", 2),
            run(3, "cancelled", 3),
            run(4, "success", 4),
            run(5, "failure", 5),
        ]
        w = self.measure(rows)["workflows"][0]
        self.assertEqual(w["queue_seconds"]["mean"], 10)
        self.assertEqual(w["elapsed_upper_bound_seconds"]["mean"], 30)
        self.assertEqual(w["completed_recovery_proxy_seconds"]["mean"], 180)
        self.assertFalse(w["recovery_pairs"][0]["prior_success_in_window"])
        self.assertEqual(w["recovery_pairs"][0]["failed_runs"], 2)
        self.assertTrue(w["unresolved_failure_episode"]["prior_success_in_window"])
        self.assertEqual(w["success_age_seconds"], 3320)

    def test_workflow_families_order_and_window_are_separate(self):
        rows = [run(3, "failure", 4), run(1, "success", 2, 2), run(2, "success", 3)]
        a = self.measure(rows)
        self.assertEqual(a, self.measure(rows[::-1]))
        self.assertEqual(len(a["workflows"]), 2)
        filtered = health.measure(capture(rows), "2026-12-10T00:04:00Z", self.end)
        self.assertEqual(filtered["selected_runs"], 1)

    def test_missing_and_unfinished_timestamps_are_not_success(self):
        a, b, c, d = [run(i, None, i) for i in range(1, 5)]
        a.update(status="queued", run_started_at=None, updated_at=None)
        b.update(status="in_progress")
        c.update(updated_at="2026-12-10T02:00:00Z")
        d.update(run_started_at=None)
        w = self.measure([a, b, c, d])["workflows"][0]
        self.assertEqual(w["elapsed_upper_bound_seconds"]["n"], 0)
        self.assertIsNone(w["last_success_updated_at"])
        self.assertEqual(self.measure([])["workflows"], [])

    def test_reject_incomplete_and_wrong_scope(self):
        good = capture([run(1, "success", 1)])
        for key, value in [
            ("repository", "elsewhere/repo"),
            ("schema_version", 2),
            ("schema_version", True),
            ("pagination", {"reported_total": 2}),
        ]:
            bad = copy.deepcopy(good)
            bad[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                health.measure(bad, self.start, self.end)
        for key, value in [
            ("id", True),
            ("id", 0),
            ("workflow_id", 0),
            ("workflow_id", True),
            ("event", "pull_request"),
            ("head_branch", "other"),
            ("html_url", "https://example.invalid/"),
        ]:
            bad = copy.deepcopy(good)
            bad["runs"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                health.measure(bad, self.start, self.end)
        with self.assertRaises(ValueError):
            self.measure([run(1, "success", 1), run(1, "success", 2)])
        with self.assertRaises(ValueError):
            self.measure([run(i + 1, "success", 1) for i in range(1001)])

    def test_times_distributions_and_overlapping_completion(self):
        with self.assertRaises(ValueError):
            health.stamp("2026-12-10T00:00:00")
        with self.assertRaises(ValueError):
            health.measure(capture([]), self.end, self.start)
        with self.assertRaises(ValueError):
            health.measure(capture([]), self.start, "2026-12-11T01:00:00Z")
        self.assertEqual(health.distribution(list(range(1, 21)))["p95_nearest_rank"], 19)
        failed = run(1, "failure", 1)
        failed["updated_at"] = "2026-12-10T00:20:00Z"
        w = self.measure([failed, run(2, "success", 2)])["workflows"][0]
        self.assertEqual(w["completed_recovery_proxy_seconds"]["n"], 0)
        self.assertEqual(w["unresolved_failure_episode"]["first_failed_run"], 1)

    def test_completion_order_counters_and_invalid_chronology(self):
        early, late = run(1, "success", 1), run(2, "success", 2)
        early["updated_at"] = "2026-12-10T00:30:00Z"
        late["updated_at"] = "2026-12-10T00:05:00Z"
        w = self.measure([early, late])["workflows"][0]
        self.assertEqual(w["last_success_updated_at"], "2026-12-10T00:30:00+00:00")
        early["conclusion"] = late["conclusion"] = "failure"
        success = run(3, "success", 40)
        success["updated_at"] = "2026-12-10T00:40:00Z"
        success["run_started_at"] = "2026-12-10T00:40:00Z"
        w = self.measure([early, late, success])["workflows"][0]
        self.assertEqual(w["completed_recovery_proxy_seconds"]["mean"], 2100)
        early["conclusion"] = "success"
        w = health.measure(capture([early]), self.start, "2026-12-10T00:10:00Z")["workflows"][0]
        self.assertEqual(w["outcomes"], {"unknown_at_window_end": 1})
        self.assertEqual(w["post_window_outcomes"], {"success": 1})
        self.assertIsNone(w["last_success_updated_at"])
        early["updated_at"] = None
        self.assertEqual(
            self.measure([early])["workflows"][0]["outcomes"], {"unknown_completion_time": 1}
        )
        for started, updated in [("00", "07"), ("05", "00"), ("07", "05")]:
            row = run(1, "success", 1)
            row["run_started_at"] = f"2026-12-10T00:{started}:00Z"
            row["updated_at"] = f"2026-12-10T00:{updated}:00Z"
            with self.subTest(started=started, updated=updated), self.assertRaises(ValueError):
                self.measure([row])

    def test_cli_preserves_source_and_prior_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = [Path(directory) / n for n in ["input.json", "result.json"]]
            raw = json.dumps(capture([run(1, "success", 1)]))
            source.write_text(raw)
            args = [str(source), str(output), "--start", self.start, "--end", self.end]
            self.assertEqual(health.main(args), 0)
            self.assertEqual(source.read_text(), raw)
            self.assertEqual(len(json.loads(output.read_text())["input_sha256"]), 64)
            with self.assertRaises(ValueError):
                health.main(args)
            args[1] = str(source)
            with self.assertRaises(ValueError):
                health.main(args)


if __name__ == "__main__":
    unittest.main()
