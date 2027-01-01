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


class MainActivityTests(unittest.TestCase):
    revision = "7" * 40

    def snapshot(self, count=1):
        rows = []
        for index in range(count):
            row = run(index + 1, "success", 1)
            del row["name"], row["path"]
            row.update(
                head_sha=self.revision,
                event="workflow_dispatch",
                run_attempt=1,
                repository=1467227964,
                head_repository=1467227964,
            )
            rows.append(row)
        return {
            "before": self.revision,
            "after": self.revision,
            "started_at": "2026-12-10T01:01:00Z",
            "observed_at": "2026-12-10T01:01:03Z",
            "pages": [
                {"total_count": count, "workflow_runs": rows[offset : offset + 100]}
                for offset in range(0, count, 100)
            ],
        }

    def activity(self, snapshot):
        return health.main_activity(snapshot, self.revision)

    def test_dispatch_schedule_and_queued_jobs_cannot_hide_behind_a_completed_run(self):
        snapshot = self.snapshot(103)
        pages = snapshot["pages"]
        pages[0]["workflow_runs"][0].update(event="push", conclusion="failure")
        states = ["waiting", "pending", "requested", "in_progress", "queued"]
        rows = pages[0]["workflow_runs"][-2:] + pages[1]["workflow_runs"]
        for i, (r, state) in enumerate(zip(rows, states, strict=True)):
            r.update(status=state, conclusion=None, run_attempt=2)
            if i == 1:
                r["event"] = "schedule"
        result = self.activity(snapshot)
        self.assertEqual(result["state"], "active")
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["revision"], self.revision)
        self.assertEqual(result["observed_at"], "2026-12-10T01:01:03+00:00")
        self.assertEqual(result["total"], 103)
        self.assertEqual(result["completed"], {"success": 97, "failure": 1})
        self.assertEqual([i["id"] for i in result["active"]], list(range(99, 104)))
        self.assertEqual({i["status"] for i in result["active"]}, set(states))
        self.assertEqual(result["active"][1]["event"], "schedule")
        self.assertEqual(result["active"][1]["run_attempt"], 2)
        self.assertEqual(result["active"][-1]["html_url"], rows[-1]["html_url"])
        self.assertFalse(result["authorizes_merge"])
        self.assertFalse(result["authorizes_publication"])

    def test_terminal_state_without_a_start_time_gives_no_elapsed_measure(self):
        row = run(1, "cancelled", 1)
        del row["run_started_at"]
        window = health.measure(capture([row]), "2026-12-10T00:00:00Z", "2026-12-10T01:00:00Z")
        self.assertEqual(window["workflows"][0]["elapsed_upper_bound_seconds"]["n"], 0)
        self.assertEqual(window["workflows"][0]["outcomes"], {"cancelled": 1})

    def test_finished_failures_are_reported_without_suggesting_approval(self):
        snapshot = self.snapshot(100)
        snapshot["pages"][0]["workflow_runs"][-1]["conclusion"] = "cancelled"
        result = self.activity(snapshot)
        self.assertEqual(result["state"], "no_active_runs_observed")
        self.assertEqual(result["active"], [])
        self.assertEqual(result["completed"], {"success": 99, "cancelled": 1})
        self.assertFalse(result["authorizes_merge"])
        self.assertFalse(result["authorizes_publication"])

    def test_unknown_revision_incomplete_and_unstable_captures(self):
        snapshot = self.snapshot(101)
        for revision in ["0" * 40, "7" * 39, "G" * 40, "1" * 40, None]:
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                health.main_activity(snapshot, revision)
        for changed in (
            None,
            {},
            [],
            self.snapshot(0),
            self.snapshot(1000),
            {**snapshot, "before": "8" * 40},
            {**snapshot, "after": "8" * 40},
            {**snapshot, "started_at": "2026-12-11T01:00:00Z"},
            {**snapshot, "observed_at": "invalid"},
            {**snapshot, "pages": "no"},
            {**snapshot, "pages": [None]},
            {**snapshot, "pages": snapshot["pages"][:1]},
            {**snapshot, "pages": snapshot["pages"][::-1]},
            {**snapshot, "pages": snapshot["pages"] + [{"total_count": 101, "workflow_runs": []}]},
        ):
            with self.assertRaises(ValueError):
                self.activity(changed)
        for field, value in (
            ("total_count", 102),
            ("total_count", True),
            ("total_count", None),
            ("total_count", 1.0),
            ("workflow_runs", {}),
            ("workflow_runs", [None]),
        ):
            bad = copy.deepcopy(snapshot)
            bad["pages"][1][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.activity(bad)
        bad = copy.deepcopy(snapshot)
        bad["pages"][1]["workflow_runs"][0] = bad["pages"][0]["workflow_runs"][0]
        with self.assertRaises(ValueError):
            self.activity(bad)
        self.assertEqual(self.activity(self.snapshot(999))["total"], 999)

    def test_run_identity_state_and_clock(self):
        for field, value in (
            ("id", 0),
            ("id", True),
            ("run_attempt", False),
            ("workflow_id", "1"),
            ("repository", 1467227964.0),
            ("head_repository", 2),
            ("head_sha", "8" * 40),
            ("head_branch", "other"),
            ("html_url", "https://example.org/1"),
            ("event", None),
            ("event", "workflow_dispatch\n"),
            ("status", "unknown"),
            ("status", "waiting"),
            ("conclusion", None),
            ("conclusion", "unrecognized"),
            ("created_at", "2026-12-11T03:24:00Z"),
            ("updated_at", "2026-12-11T03:24:00Z"),
            ("updated_at", None),
            ("updated_at", "2026-12-10T01:00:00"),
            ("updated_at", "bad"),
        ):
            bad = self.snapshot()
            bad["pages"][0]["workflow_runs"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.activity(bad)
        bad = self.snapshot()
        row = bad["pages"][0]["workflow_runs"][0]
        row["status"] = "queued"
        del row["conclusion"]
        with self.assertRaises(ValueError):
            self.activity(bad)

    def test_current_main_cli_keeps_inputs_and_separates_window_measurement(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "runs.json"
            output = Path(d) / "activity.json"
            args = [str(path), str(output), "--main-revision", self.revision]
            snapshot = self.snapshot()
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaises(SystemExit):
                health.main(args + ["--start", snapshot["started_at"]])
            with self.assertRaises(SystemExit):
                health.main(args[:2])
            with self.assertRaises(ValueError):
                path.write_text(
                    json.dumps(snapshot).replace('{"before":', '{"before":"x","before":'),
                    encoding="utf-8",
                )
                health.main(args)
            self.assertFalse(output.exists())
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            self.assertEqual(health.main(args), 0)
            saved = output.read_bytes()
            self.assertEqual(
                json.loads(saved)["input_sha256"],
                health.hashlib.sha256(path.read_bytes()).hexdigest(),
            )
            snapshot["pages"][0]["workflow_runs"][0].update(status="queued", conclusion=None)
            path.write_text(json.dumps(snapshot), encoding="utf-8")
            with self.assertRaises(ValueError):
                health.main(args)
            self.assertEqual(output.read_bytes(), saved)
            active = Path(d) / "active.json"
            self.assertEqual(health.main([str(path), str(active), *args[2:]]), 3)
            self.assertEqual(json.loads(active.read_bytes())["state"], "active")

    def raw_pages(self, count=101):
        pages = self.snapshot(count)["pages"]
        for page in pages:
            for row in page["workflow_runs"]:
                for name in ("repository", "head_repository"):
                    row[name] = {"id": row[name], "full_name": health.REPOSITORY}
                row["display_title"] = "Excluded free text"
        return pages

    def observe(self, pages, *, after=None, first=None):
        def ref(sha):
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": sha}}

        replies = iter(
            [ref(self.revision) if first is None else first, *pages, ref(after or self.revision)]
        )
        calls = []

        def read(endpoint):
            calls.append(endpoint)
            data = next(replies)
            return data if isinstance(data, bytes) else json.dumps(data).encode()

        result = health.capture_main(read)
        tip = f"repos/{health.REPOSITORY}/git/ref/heads/main"
        query = f"repos/{health.REPOSITORY}/actions/runs?branch=main&head_sha={self.revision}&per_page=100"
        self.assertEqual(calls, [tip, *[query + f"&page={n + 1}" for n in range(len(pages))], tip])
        return result

    def test_preserve_run_start_and_validate_raw_metadata_before_reducing(self):
        pages = self.raw_pages()
        pages[-1]["workflow_runs"][0].update(status="queued", conclusion=None, run_started_at=None)
        snapshot = self.observe(pages)
        self.assertNotIn("Excluded free text", json.dumps(snapshot))
        self.assertEqual(self.activity(snapshot)["active"][0]["id"], 101)
        for start in ("2026-12-10T00:00:59Z", "2026-12-11T00:00:00Z", "", "2099-01-01T00:00:00Z"):
            with self.subTest(start=start), self.assertRaises(ValueError):
                snapshot["pages"][0]["workflow_runs"][0]["run_started_at"] = start
                self.activity(snapshot)
        for start in (None, "2026-12-10T00:01:40Z"):
            (page,) = self.raw_pages(1)
            page["workflow_runs"][0]["run_started_at"] = start
            self.assertEqual(self.activity(self.observe([page]))["completed"], {"success": 1})
        with self.assertRaises(ValueError):
            self.activity(self.observe(self.raw_pages(1), after="9" * 40))

    def test_capture_rejects_missing_fields_bad_collections_and_duplicate_keys(self):
        (page,) = self.raw_pages(1)
        row = page["workflow_runs"][0]
        raw = json.dumps(page)
        malformed = [
            None,
            {"total_count": 1, "workflow_runs": {"one": row}},
            {"total_count": 1, "workflow_runs": [{}]},
            {"total_count": True, "workflow_runs": [row]},
            {"total_count": 1000, "workflow_runs": [row]},
            raw.replace('"status":', '"status":"queued","status":').encode(),
            raw.replace('"display_title": "Excluded free text"', '"display_title": NaN').encode(),
        ]
        for key in ("conclusion", "run_started_at", "repository"):
            bad = copy.deepcopy(page)
            del bad["workflow_runs"][0][key]
            malformed.append(bad)
        for wrong in (None, {"id": 1467227964, "full_name": "other/repository"}):
            bad = copy.deepcopy(page)
            bad["workflow_runs"][0]["head_repository"] = wrong
            malformed.append(bad)
        for bad in malformed:
            with self.assertRaises(ValueError):
                self.observe([bad])
        for ref in (
            [],
            {},
            {"ref": "refs/heads/other", "object": {"type": "commit", "sha": self.revision}},
            {"ref": "refs/heads/main", "object": {"type": "blob", "sha": self.revision}},
            {"ref": "refs/heads/main", "object": {"type": "commit", "sha": "0" * 40}},
            {"ref": "refs/heads/main", "object": {"type": "commit", "sha": 1}},
        ):
            with self.assertRaises(ValueError):
                self.observe([page], first=ref)


class CompletedJobTimesTests(unittest.TestCase):
    def setUp(self):
        source = MainActivityTests()
        self.revision = source.revision
        self.capture = source.snapshot()
        self.run = self.capture["pages"][0]["workflow_runs"][0]
        self.endpoint = f"repos/{health.REPOSITORY}/actions/runs/1/attempts/1/jobs?per_page=100"

    def job(self, number, created, started, finished, **extra):
        return {
            "id": number,
            "run_url": f"https://api.github.com/repos/{health.REPOSITORY}/actions/runs/1",
            "run_id": 1,
            "run_attempt": 1,
            "head_sha": self.revision,
            "head_branch": "main",
            "runner_id": 37,
            "created_at": f"2026-12-10T00:01:{created:02}Z",
            "started_at": f"2026-12-10T00:01:{started:02}Z",
            "completed_at": f"2026-12-10T00:01:{finished:02}Z",
            "status": "completed",
            "conclusion": "success",
            "steps": [
                {
                    "number": 1,
                    "status": "completed",
                    "conclusion": "success",
                    "name": "private label",
                }
            ],
            **extra,
        }

    def report(self, *jobs, raw=None):
        def read(path):
            self.assertEqual(path, self.endpoint)
            return (
                raw
                if raw is not None
                else json.dumps({"total_count": len(jobs), "jobs": jobs}).encode()
            )

        return health.completed_job_times(self.capture, self.revision, read)

    def test_overlapping_jobs_queued_intervals_and_late_stage(self):
        a = self.job(1, 10, 14, 22)
        b = self.job(2, 12, 16, 18)
        c = self.job(3, 15, 19, 26)
        d = self.job(4, 29, 34, 38, conclusion="failure")
        self.run["conclusion"] = "failure"
        result = self.report(c, d, b, a)
        self.assertEqual(self.report(a, b, c, d), result)
        self.assertNotIn("private label", json.dumps(result))
        self.assertNotIn("runner_id", json.dumps(result))
        self.assertFalse(result["authorizes_merge"])
        self.assertFalse(result["authorizes_publication"])
        row = result["runs"][0]
        self.assertEqual(row["conclusion"], "failure")
        self.assertEqual(row["assigned_jobs"], 4)
        self.assertEqual(row["job_seconds"], 21)
        self.assertEqual(row["start_delay_seconds"], 17)
        self.assertEqual(row["active_seconds"], 16)
        self.assertEqual(row["waiting_only_seconds"], 9)
        self.assertEqual(row["unattributed_seconds"], 5)
        self.assertEqual(row["elapsed_upper_bound_seconds"], 30)

    def test_unassigned_provider_placeholders_supply_no_job_durations(self):
        skipped = self.job(3, 23, 23, 22, runner_id=None, steps=None, conclusion="skipped")
        pending = self.job(2, 10, 10, 38, runner_id=0, steps=[], conclusion="cancelled")
        self.run["conclusion"] = "cancelled"
        for jobs, seconds in [
            ([pending, skipped], 0),
            ([pending, skipped, self.job(1, 15, 19, 25, conclusion="cancelled")], 6),
        ]:
            row = self.report(*jobs)["runs"][0]
            self.assertEqual(row["job_seconds"], seconds)
            self.assertEqual(row["active_seconds"], seconds)
            self.assertEqual(row["unassigned"], {"cancelled": 1, "skipped": 1})
        for bad in (
            dict(steps=[{}]),
            dict(steps={}),
            dict(runner_id=False),
            dict(conclusion="success"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.report({**pending, **bad})

    def test_bad_identity_clock_status_or_incomplete_response(self):
        job = self.job(1, 11, 12, 19)
        for key, value in (
            ("id", True),
            ("id", -1),
            ("run_id", True),
            ("run_id", 2),
            ("run_attempt", True),
            ("run_attempt", 2),
            ("run_url", "https://example.org"),
            ("head_sha", "a" * 40),
            ("head_branch", "dev"),
            ("runner_id", -1),
            ("runner_id", 0.0),
            ("runner_id", True),
            ("status", "in_progress"),
            ("conclusion", "skipped"),
            ("conclusion", None),
            ("conclusion", "absent"),
            ("steps", []),
            ("steps", "text"),
            ("created_at", "2026-12-10T00:01:09Z"),
            ("started_at", "2026-12-10T00:01:20Z"),
            ("completed_at", "2026-12-10T00:01:41Z"),
            ("started_at", "2026-12-10T00:01:12"),
        ):
            with self.subTest(field=key, bad=value), self.assertRaises(ValueError):
                self.report({**job, key: value})
        for raw in (
            b'{"total_count":1,"total_count":0,"jobs":[]}',
            b"{}",
            b'{"total_count":1,"jobs":[{}]}',
            b'{"total_count":0,"jobs":[]}',
            b'{"total_count":2,"jobs":[{}]}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.report(raw=raw)
        with self.assertRaises(ValueError):
            self.report(job, job)
        with self.assertRaises(ValueError):
            self.report(*[dict(job, id=i + 1) for i in range(101)])

    def test_invalid_steps_and_nonfinite_payloads_cannot_supply_times(self):
        good = {"number": 1, "status": "completed", "conclusion": "success"}
        for bad in (
            None,
            False,
            {},
            37,
            float("nan"),
            good,
            dict(good, number=True),
            dict(good, number=0),
            dict(good, number=2, status="queued"),
            dict(good, number=2, conclusion="invented"),
        ):
            with self.subTest(step=bad), self.assertRaises(ValueError):
                self.report(self.job(1, 11, 12, 21, steps=[good, bad]))
        for extra in (dict(steps=[dict(good, conclusion="skipped")]), dict(ignored=float("inf"))):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.report(self.job(1, 11, 12, 21, **extra))

    def test_invalid_job_fields_never_echo_unscreened_text(self):
        job = self.job(1, 11, 12, 21)
        for raw in (
            b'{"private note":1,"private note":2}',
            json.dumps(
                {"total_count": 1, "jobs": [{**job, "created_at": "private note"}]}
            ).encode(),
        ):
            with self.subTest(source=raw), self.assertRaises(ValueError) as rejected:
                self.report(raw=raw)
            self.assertNotIn("private note", str(rejected.exception))

    def test_active_runs_or_missing_start_stop_before_job_lookup(self):
        for changes in (dict(status="queued", conclusion=None), dict(run_started_at=None)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.run.update(status="completed", conclusion="success")
                self.run.update(changes)
                health.completed_job_times(self.capture, self.revision, self.fail)

    def test_each_attempt_binds_job_ids_across_the_whole_capture(self):
        self.capture = MainActivityTests().snapshot(2)
        self.capture["pages"][0]["workflow_runs"][1]["run_attempt"] = 3
        for again in (False, True):

            def read(path, duplicate=again):
                second = path != self.endpoint
                if second:
                    self.assertEqual(
                        path, self.endpoint.replace("/1/attempts/1/", "/2/attempts/3/")
                    )
                job = self.job(1 if duplicate or not second else 2, 11, 15, 17)
                if second:
                    job.update(run_id=2, run_attempt=3, run_url=job["run_url"][:-1] + "2")
                return json.dumps({"total_count": 1, "jobs": [job]}).encode()

            if again:
                with self.assertRaises(ValueError):
                    health.completed_job_times(self.capture, self.revision, read)
            else:
                self.assertEqual(
                    len(health.completed_job_times(self.capture, self.revision, read)["runs"]), 2
                )


if __name__ == "__main__":
    unittest.main()
