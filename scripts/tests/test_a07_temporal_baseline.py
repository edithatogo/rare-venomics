# SPDX-License-Identifier: Apache-2.0
"""Temporal leakage, accounting, and independent arithmetic checks for A07."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import a07_temporal_baseline as baseline  # noqa: E402

BASE = datetime(2026, 12, 1, tzinfo=UTC)
SOURCE_SHA = "a" * 40
SNAPSHOT = REPO_ROOT / "research/qualification/assurance-2026-12-11/operations-input.json"
SNAPSHOT_SHA = "d2c738b643a0c98df7eaba323b925f8a740c1331f4adb939db2823d6d09ee711"


def _time(minutes: float) -> str:
    return (BASE + timedelta(minutes=minutes)).isoformat()


def _run(run_id: int, **updates: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": run_id,
        "workflow_id": 101,
        "path": ".github/workflows/ci.yml",
        "name": "Strict CI",
        "head_sha": f"{run_id:040x}",
        "run_attempt": 1,
        "event": "push",
        "head_branch": "main",
        "status": "completed",
        "conclusion": "success",
        "created_at": _time(run_id * 10),
        "run_started_at": _time(run_id * 10),
        "updated_at": _time(run_id * 10 + 1),
    }
    row.update(updates)
    return row


def _snapshot(runs: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "repository": "edithatogo/rare-venomics",
        "observed_at": "2026-12-10T00:00:00Z",
        "pagination": {"reported_total": len(runs)},
        "runs": runs,
    }


def _prediction(receipt: dict[str, Any], run_id: int) -> dict[str, Any]:
    return next(row for row in receipt["predictions"] if row["run_id"] == run_id)


class TestTemporalContract(unittest.TestCase):
    def test_real_snapshot_counts_scores_and_honesty(self) -> None:
        result = baseline.run_benchmark(SNAPSHOT, SNAPSHOT_SHA, SOURCE_SHA)
        self.assertEqual(result["evaluation_status"], "evaluated")
        self.assertEqual(result["work_package"], "WP-A07-TEMPORAL-BASELINE-01")
        self.assertEqual(result["protocol"]["assessment"], "exploratory_retrospective")
        self.assertTrue(result["protocol"]["source_inspected_before_rule_selection"])
        self.assertFalse(result["protocol"]["preregistered"])
        self.assertFalse(result["protocol"]["independent_performance_estimate"])
        self.assertEqual(result["input_summary"]["run_count"], 302)
        self.assertEqual(result["input_summary"]["workflow_family_count"], 14)
        self.assertEqual(result["eligible_run_count"], 291)
        self.assertEqual(len(result["excluded_records"]), 11)
        self.assertEqual(
            result["exclusion_counts"],
            {"latest_rerun_attempt": 1, "nondecisive_cancelled": 9, "nondecisive_skipped": 1},
        )
        split = result["split"]
        self.assertEqual(split["cutoff_utc"], "2026-12-07T21:00:50+00:00")
        self.assertEqual(len(split["warmup_heads"]), 128)
        self.assertEqual(len(split["evaluation_heads"]), 55)
        self.assertEqual(split["purged_heads"], [])
        self.assertEqual(split["warmup_eligible_run_count"], 143)
        self.assertEqual(split["warmup_eligible_head_count"], 118)
        self.assertEqual(split["warmup_failure_count"], 5)
        self.assertEqual(split["evaluation_eligible_run_count"], 148)
        self.assertEqual(split["evaluation_eligible_head_count"], 55)
        self.assertEqual(split["evaluation_failure_count"], 16)
        self.assertEqual(result["cold_start_prediction_count"], 4)
        self.assertEqual(result["unseen_workflow_prediction_count"], 73)
        expected = {
            "workflow_rate": (0.05542178027879753, 0.208682076268079),
            "markov": (0.038898573308487984, 0.17238805311591837),
        }
        for model, (brier, log_loss) in expected.items():
            self.assertAlmostEqual(result["scores"]["models"][model]["brier_score"], brier)
            self.assertAlmostEqual(result["scores"]["models"][model]["log_loss"], log_loss)
        failure_families = [row["path"] for row in result["per_workflow"] if row["failure_count"]]
        self.assertEqual(failure_families, [".github/workflows/repository-assurance.yml"])
        for flag in (
            "promotes_a07",
            "promotes_scientific_milestone",
            "admits_real_cohorts",
            "authorizes_actions",
            "estimates_retry_effect",
            "qualifies_neural_world_model",
        ):
            self.assertIs(result[flag], False)
        self.assertIs(result["timestamp_proxy_is_not_mttr"], True)
        self.assertIs(result["timestamp_proxy_is_not_queue_cpu"], True)
        self.assertEqual(result["snapshot_input"]["sha256"], SNAPSHOT_SHA)
        self.assertEqual(result["source_base_revision"], SOURCE_SHA)
        self.assertEqual(len(result["implementation_sha256"]), 3)
        self.assertNotIn("path", result["snapshot_input"])

    def test_hand_calculated_probabilities_and_prequential_scores(self) -> None:
        # Warmup: S F S F F S F. Evaluation: S F S.
        outcomes = [0, 1, 0, 1, 1, 0, 1, 0, 1, 0]
        runs = [
            _run(index, conclusion="failure" if outcome else "success")
            for index, outcome in enumerate(outcomes, start=1)
        ]
        result = baseline.benchmark_snapshot(_snapshot(runs))
        rates = [5 / 9, 1 / 2, 6 / 11]
        markov = [2 / 5, 4 / 5, 1 / 3]
        for offset, (rate, transition) in enumerate(zip(rates, markov, strict=True), start=8):
            prediction = _prediction(result, offset)
            self.assertAlmostEqual(prediction["probabilities"]["workflow_rate"], rate)
            self.assertAlmostEqual(prediction["probabilities"]["markov"], transition)
            self.assertEqual(prediction["history_count"], offset - 1)
            self.assertEqual(prediction["previous_run_id"], offset - 1)
        self.assertEqual(_prediction(result, 8)["transition_count"], 3)
        self.assertAlmostEqual(
            result["scores"]["models"]["workflow_rate"]["brier_score"],
            ((5 / 9) ** 2 + (1 / 2 - 1) ** 2 + (6 / 11) ** 2) / 3,
        )
        self.assertAlmostEqual(
            result["scores"]["models"]["markov"]["brier_score"],
            ((2 / 5) ** 2 + (4 / 5 - 1) ** 2 + (1 / 3) ** 2) / 3,
        )
        self.assertAlmostEqual(
            result["scores"]["models"]["markov"]["log_loss"],
            -(math.log(3 / 5) + math.log(4 / 5) + math.log(2 / 3)) / 3,
        )
        reordered = baseline.benchmark_snapshot(_snapshot(list(reversed(runs))))
        self.assertEqual(result, reordered)

    def test_unfinished_or_equal_timestamp_predecessor_cannot_leak(self) -> None:
        for available in (90, 95):
            with self.subTest(available=available):
                runs = [_run(index) for index in range(1, 11)]
                runs[7].update(conclusion="failure", updated_at=_time(available))
                before = baseline.benchmark_snapshot(_snapshot(runs))
                runs[7]["conclusion"] = "success"
                changed = baseline.benchmark_snapshot(_snapshot(runs))
                prediction = _prediction(before, 9)
                self.assertEqual(prediction, _prediction(changed, 9))
                self.assertEqual(prediction["previous_run_id"], 7)
                self.assertEqual(prediction["history_count"], 7)

    def test_future_labels_and_unchanged_cutoff_preserve_predictions(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        original = baseline.benchmark_snapshot(_snapshot(runs))
        runs[-1]["conclusion"] = "failure"
        runs.append(_run(11, conclusion="failure"))
        changed = baseline.benchmark_snapshot(_snapshot(runs))
        self.assertEqual(original["split"]["cutoff_utc"], changed["split"]["cutoff_utc"])
        self.assertEqual(_prediction(original, 9), _prediction(changed, 9))

    def test_extending_snapshot_can_change_split_and_history(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        runs[6].update(conclusion="failure", updated_at=_time(85))
        original = baseline.benchmark_snapshot(_snapshot(runs))
        extended = baseline.benchmark_snapshot(_snapshot([*runs, _run(11), _run(12)]))
        self.assertEqual(original["split"]["cutoff_utc"], _time(80))
        self.assertEqual(extended["split"]["cutoff_utc"], _time(90))
        before = _prediction(original, 9)["probabilities"]
        after = _prediction(extended, 9)["probabilities"]
        self.assertAlmostEqual(before["workflow_rate"], 1 / 9)
        self.assertAlmostEqual(before["markov"], 1 / 8)
        self.assertEqual(after, {"workflow_rate": 1 / 5, "markov": 1 / 5})
        self.assertEqual(original["split"]["purged_heads"], [runs[6]["head_sha"]])
        self.assertEqual(extended["split"]["purged_heads"], [])

    def test_sibling_workflows_share_first_commit_prediction_time(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        runs[8]["head_sha"] = runs[7]["head_sha"]
        runs[7]["conclusion"] = "failure"
        result = baseline.benchmark_snapshot(_snapshot(runs))
        early, late = _prediction(result, 8), _prediction(result, 9)
        self.assertEqual(early["prediction_at"], _time(80))
        self.assertEqual(late["prediction_at"], early["prediction_at"])
        self.assertEqual(late["previous_run_id"], 7)
        self.assertEqual(late["history_ids_sha256"], early["history_ids_sha256"])
        split = result["split"]
        self.assertTrue(set(split["warmup_heads"]).isdisjoint(split["evaluation_heads"]))

    def test_boundary_group_is_purged_including_its_completed_sibling(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        runs[6]["updated_at"] = _time(81)
        runs.append(
            _run(
                70,
                head_sha=runs[6]["head_sha"],
                workflow_id=202,
                created_at=_time(75),
                run_started_at=_time(75),
                updated_at=_time(76),
            )
        )
        result = baseline.benchmark_snapshot(_snapshot(runs))
        self.assertEqual(result["split"]["purged_heads"], [runs[6]["head_sha"]])
        self.assertEqual(result["exclusion_counts"], {"boundary_commit_group": 2})
        self.assertEqual({row["run_id"] for row in result["excluded_records"]}, {7, 70})
        self.assertEqual(_prediction(result, 8)["previous_run_id"], 6)

    def test_split_ignores_labels_and_reruns_never_enter_history(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        runs[4].update(run_attempt=2, conclusion="failure")
        original = baseline.benchmark_snapshot(_snapshot(runs))
        runs[4]["conclusion"] = "success"
        changed = baseline.benchmark_snapshot(_snapshot(runs))
        self.assertEqual(original["predictions"], changed["predictions"])
        self.assertEqual(original["exclusion_counts"], {"latest_rerun_attempt": 1})
        runs[4]["conclusion"] = "cancelled"
        altered = baseline.benchmark_snapshot(_snapshot(runs))
        self.assertEqual(original["split"], altered["split"])

    def test_unseen_workflow_and_same_path_new_identity_use_no_old_state(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        runs[7]["workflow_id"] = 202
        runs[8]["workflow_id"] = 202
        runs[9]["workflow_id"] = 303
        result = baseline.benchmark_snapshot(_snapshot(runs))
        for run_id in (8, 10):
            row = _prediction(result, run_id)
            self.assertEqual(row["probabilities"], {"workflow_rate": 0.5, "markov": 0.5})
            self.assertIsNone(row["previous_run_id"])
            self.assertTrue(row["markov_fallback"])
        row = _prediction(result, 9)
        self.assertEqual(row["previous_run_id"], 8)
        self.assertEqual(row["probabilities"]["markov"], 1 / 3)
        self.assertTrue(row["markov_fallback"])
        self.assertEqual(result["cold_start_prediction_count"], 2)
        self.assertEqual(result["unseen_workflow_prediction_count"], 3)

    def test_nondecisive_and_active_rows_are_accounted_for(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        runs[0]["conclusion"] = "cancelled"
        runs[1]["conclusion"] = "skipped"
        runs[2].update(status="queued", conclusion=None)
        runs[3]["conclusion"] = "timed_out"
        result = baseline.benchmark_snapshot(_snapshot(runs))
        self.assertEqual(
            result["exclusion_counts"],
            {"nondecisive_cancelled": 1, "nondecisive_skipped": 1, "not_completed": 1},
        )
        self.assertEqual(result["eligible_run_count"] + len(result["excluded_records"]), 10)
        self.assertEqual(result["split"]["warmup_failure_count"], 1)

    def test_insufficient_data_has_null_scores(self) -> None:
        no_warmup = [_run(index) for index in range(1, 11)]
        for row in no_warmup[:7]:
            row["conclusion"] = "skipped"
        no_evaluation = [_run(index) for index in range(1, 11)]
        for row in no_evaluation[7:]:
            row["conclusion"] = "skipped"
        same_time = [_run(1), _run(2, created_at=_time(10))]
        for runs in ([], [_run(1)], no_warmup, no_evaluation, same_time):
            with self.subTest(rows=len(runs)):
                result = baseline.benchmark_snapshot(_snapshot(runs))
                self.assertEqual(result["evaluation_status"], "insufficient_data")
                self.assertEqual(result["scores"]["n"], 0)
                self.assertIsNone(result["scores"]["models"]["markov"]["brier_score"])
                self.assertEqual(result["predictions"], [])

    def test_malformed_metadata_is_rejected(self) -> None:
        for updates in (
            {"head_sha": "bad"},
            {"head_sha": "A" * 40},
            {"head_sha": None},
            {"run_attempt": True},
            {"run_attempt": 0},
            {"run_attempt": None},
            {"run_attempt": baseline.MAX_GITHUB_ID + 1},
            {"id": baseline.MAX_GITHUB_ID + 1},
            {"workflow_id": baseline.MAX_GITHUB_ID + 1},
            {"path": " "},
            {"path": None},
            {"path": ".github/workflows/../../private.yml"},
            {"path": ".github/workflows/" + "x" * 200 + ".yml"},
            {"event": "pull_request"},
            {"head_branch": "other"},
            {"status": "unsupported"},
            {"status": "in_progress", "conclusion": "failure"},
            {"conclusion": None},
            {"conclusion": "unsupported"},
            {"updated_at": None},
            {"updated_at": "2026-12-20T00:00:00Z"},
            {"updated_at": _time(9)},
            {"created_at": "2026-12-01T00:10:00"},
        ):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                baseline.benchmark_snapshot(_snapshot([_run(1, **updates)]))
        valid = _snapshot([_run(1)])
        for payload in (
            [],
            {"runs": None},
            {**valid, "runs": [_run(1)] * (baseline.MAX_RUNS + 1)},
            {**valid, "observed_at": None},
            {**valid, "schema_version": 2},
            {**valid, "schema_version": True},
            {**valid, "schema_version": None},
            {**valid, "repository": "another/private-repository"},
            {**valid, "repository": None},
            _snapshot([_run(1), _run(1)]),
        ):
            with self.subTest(payload_type=type(payload)), self.assertRaises(ValueError):
                baseline.benchmark_snapshot(payload)


class TestFixedWindowContract(unittest.TestCase):
    def test_explicit_window_preserves_legacy_reference_arithmetic(self) -> None:
        legacy = baseline.run_benchmark(SNAPSHOT, SNAPSHOT_SHA, SOURCE_SHA)
        fixed = baseline.run_benchmark(
            SNAPSHOT,
            SNAPSHOT_SHA,
            SOURCE_SHA,
            evaluation_start="2026-12-07T21:00:50Z",
            evaluation_end="2026-12-10T20:38:55Z",
        )
        for key in (
            "predictions",
            "scores",
            "per_workflow",
            "eligible_run_count",
            "exclusion_counts",
            "excluded_records",
            "cold_start_prediction_count",
            "unseen_workflow_prediction_count",
        ):
            self.assertEqual(fixed[key], legacy[key], key)
        self.assertEqual(fixed["work_package"], "WP-A07-FIXED-WINDOW-01")
        self.assertEqual(legacy["work_package"], "WP-A07-TEMPORAL-BASELINE-01")
        self.assertFalse(fixed["protocol"]["cutoff_changes_with_snapshot"])
        self.assertTrue(legacy["protocol"]["cutoff_changes_with_snapshot"])
        self.assertIsNone(fixed["split"]["requested_warmup_fraction"])
        self.assertEqual(legacy["split"]["requested_warmup_fraction"], 0.7)
        self.assertEqual(fixed["protocol"]["assessment"], "exploratory_retrospective")
        self.assertFalse(fixed["protocol"]["preregistered"])
        self.assertFalse(fixed["protocol"]["independent_performance_estimate"])
        self.assertEqual(fixed["split"]["source_commit_group_count"], 183)
        self.assertEqual(fixed["split"]["analysis_commit_group_count"], 183)
        self.assertEqual(fixed["split"]["analysis_run_count"], 302)
        data = _snapshot([_run(index) for index in range(1, 11)])
        self.assertEqual(
            baseline.benchmark_snapshot(data),
            baseline.benchmark_snapshot(data, evaluation_start=None, evaluation_end=None),
        )

    def test_half_open_prediction_window_and_closed_label_endpoint(self) -> None:
        runs = [
            _run(1),
            _run(2),
            _run(3, conclusion="failure"),
            _run(4, workflow_id=202, updated_at=_time(45)),
            _run(
                5,
                created_at=_time(45),
                run_started_at=_time(45),
                updated_at=_time(46),
            ),
            _run(
                6,
                created_at=_time(35),
                run_started_at=_time(35),
                updated_at=_time(46),
                conclusion="failure",
            ),
        ]
        result = baseline.benchmark_snapshot(
            _snapshot(runs),
            evaluation_start="2026-12-01T10:30:00+10:00",
            evaluation_end="2026-12-01T10:45:00+10:00",
        )
        self.assertEqual(result["split"]["evaluation_start_utc"], _time(30))
        self.assertEqual(result["split"]["evaluation_end_utc"], _time(45))
        self.assertEqual(result["protocol"]["label_endpoint"], "updated_at <= evaluation_end")
        self.assertEqual([row["run_id"] for row in result["predictions"]], [3, 4])
        self.assertEqual(_prediction(result, 3)["prediction_at"], _time(30))
        self.assertEqual(_prediction(result, 3)["history_count"], 2)
        self.assertEqual(_prediction(result, 3)["probabilities"]["workflow_rate"], 1 / 4)
        cold = _prediction(result, 4)
        self.assertEqual(cold["label_available_at"], _time(45))
        self.assertEqual(cold["probabilities"], {"workflow_rate": 0.5, "markov": 0.5})
        self.assertIsNone(cold["previous_run_id"])
        self.assertEqual(result["cold_start_prediction_count"], 1)
        self.assertEqual(result["unseen_workflow_prediction_count"], 1)
        self.assertEqual(result["exclusion_counts"], {"label_after_window": 1, "outside_window": 1})
        self.assertEqual(result["eligible_run_count"], 4)
        self.assertEqual(result["input_summary"]["run_count"], 6)
        self.assertEqual(result["split"]["source_commit_group_count"], 6)
        self.assertEqual(result["split"]["analysis_commit_group_count"], 5)
        self.assertEqual(result["split"]["analysis_run_count"], 5)

    def test_future_groups_and_late_conclusions_preserve_analysis(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        runs[6].update(conclusion="failure", updated_at=_time(85))
        runs[8].update(conclusion="failure", updated_at=_time(110))
        original = baseline.benchmark_snapshot(
            _snapshot(runs), evaluation_start=_time(80), evaluation_end=_time(105)
        )
        for conclusion in ("success", "failure", "cancelled", "skipped"):
            with self.subTest(conclusion=conclusion):
                extended = copy.deepcopy(runs)
                extended[8]["conclusion"] = conclusion
                extended.extend([_run(11, conclusion=conclusion), _run(12)])
                data = _snapshot(extended)
                result = baseline.benchmark_snapshot(
                    data, evaluation_start=_time(80), evaluation_end=_time(105)
                )
                for key in (
                    "predictions",
                    "scores",
                    "per_workflow",
                    "eligible_run_count",
                    "cold_start_prediction_count",
                    "unseen_workflow_prediction_count",
                ):
                    self.assertEqual(result[key], original[key], key)
                for key in ("warmup_heads", "evaluation_heads", "purged_heads"):
                    self.assertEqual(result["split"][key], original["split"][key], key)
                self.assertEqual(
                    result["exclusion_counts"],
                    {"boundary_commit_group": 1, "label_after_window": 1, "outside_window": 2},
                )
                self.assertEqual(result["split"]["analysis_commit_group_count"], 10)
                self.assertEqual(result["split"]["source_commit_group_count"], 12)
                self.assertEqual(
                    result,
                    baseline.benchmark_snapshot(
                        _snapshot(list(reversed(extended))),
                        evaluation_start=_time(80),
                        evaluation_end=_time(105),
                    ),
                )

    def test_post_end_siblings_cannot_change_earlier_commit_groups(self) -> None:
        runs = [_run(index) for index in range(1, 11)]
        original = baseline.benchmark_snapshot(
            _snapshot(runs), evaluation_start=_time(80), evaluation_end=_time(105)
        )
        extended = [
            *runs,
            _run(
                99,
                head_sha=runs[6]["head_sha"],
                created_at=_time(110),
                run_started_at=_time(110),
                updated_at=_time(111),
            ),
            _run(
                100,
                head_sha=runs[7]["head_sha"],
                created_at=_time(120),
                run_started_at=_time(120),
                updated_at=_time(121),
                conclusion="failure",
            ),
        ]
        result = baseline.benchmark_snapshot(
            _snapshot(extended), evaluation_start=_time(80), evaluation_end=_time(105)
        )
        self.assertEqual(result["predictions"], original["predictions"])
        self.assertEqual(result["scores"], original["scores"])
        self.assertEqual(result["split"], original["split"])
        self.assertEqual(_prediction(result, 8)["previous_run_id"], 7)
        self.assertEqual(result["exclusion_counts"], {"outside_window": 2})
        self.assertEqual(result["input_summary"]["run_count"], 12)
        self.assertEqual(result["eligible_run_count"] + len(result["excluded_records"]), 12)

    def test_group_times_and_boundary_purge_precede_outcome_filters(self) -> None:
        runs = [
            _run(1),
            _run(2),
            _run(
                20,
                head_sha=f"{2:040x}",
                created_at=_time(29),
                run_started_at=_time(29),
                updated_at=_time(30),
                conclusion="cancelled",
            ),
            _run(3, conclusion="cancelled"),
            _run(
                30,
                head_sha=f"{3:040x}",
                created_at=_time(35),
                run_started_at=_time(35),
                updated_at=_time(36),
            ),
            _run(4),
        ]
        result = baseline.benchmark_snapshot(
            _snapshot(runs), evaluation_start=_time(30), evaluation_end=_time(45)
        )
        self.assertEqual(
            result["exclusion_counts"],
            {"boundary_commit_group": 2, "nondecisive_cancelled": 1},
        )
        self.assertEqual(result["split"]["purged_heads"], [f"{2:040x}"])
        self.assertEqual(_prediction(result, 30)["prediction_at"], _time(30))
        self.assertEqual(_prediction(result, 30)["previous_run_id"], 1)
        self.assertEqual(_prediction(result, 4)["previous_run_id"], 30)
        self.assertEqual(result["eligible_run_count"] + len(result["excluded_records"]), len(runs))

    def test_equal_time_and_future_results_are_unavailable_at_prediction(self) -> None:
        for available in (90, 95, 105):
            with self.subTest(available=available):
                runs = [_run(index) for index in range(1, 11)]
                runs[7].update(conclusion="failure", updated_at=_time(available))
                before = baseline.benchmark_snapshot(
                    _snapshot(runs), evaluation_start=_time(80), evaluation_end=_time(105)
                )
                runs[7]["conclusion"] = "success"
                after = baseline.benchmark_snapshot(
                    _snapshot(runs), evaluation_start=_time(80), evaluation_end=_time(105)
                )
                self.assertEqual(_prediction(before, 9), _prediction(after, 9))
                self.assertEqual(_prediction(before, 9)["previous_run_id"], 7)
                self.assertEqual(before["scores"]["n"], 3)

    def test_empty_windows_and_exclusion_priority(self) -> None:
        for runs in ([], [_run(1)], [_run(8)], [_run(11)]):
            with self.subTest(run_ids=[row["id"] for row in runs]):
                result = baseline.benchmark_snapshot(
                    _snapshot(runs), evaluation_start=_time(80), evaluation_end=_time(105)
                )
                self.assertEqual(result["evaluation_status"], "insufficient_data")
                self.assertEqual(result["predictions"], [])
                self.assertIsNone(result["scores"]["models"]["markov"]["brier_score"])
                self.assertEqual(
                    result["eligible_run_count"] + len(result["excluded_records"]), len(runs)
                )
        runs = [
            _run(1),
            _run(7, run_attempt=2, updated_at=_time(85)),
            _run(8, run_attempt=2, updated_at=_time(110)),
            _run(9, status="in_progress", conclusion=None, updated_at=_time(110)),
            _run(10, conclusion="cancelled", updated_at=_time(110)),
            _run(11, run_attempt=2),
        ]
        result = baseline.benchmark_snapshot(
            _snapshot(runs), evaluation_start=_time(80), evaluation_end=_time(105)
        )
        self.assertEqual(
            result["exclusion_counts"],
            {
                "boundary_commit_group": 1,
                "label_after_window": 1,
                "latest_rerun_attempt": 1,
                "not_completed": 1,
                "outside_window": 1,
            },
        )
        self.assertEqual(result["evaluation_status"], "insufficient_data")
        self.assertEqual(result["eligible_run_count"], 1)
        self.assertEqual(len(result["excluded_records"]), 5)

    def test_invalid_windows_and_outside_records_fail_closed(self) -> None:
        data = _snapshot([_run(1), _run(8)])
        for start, end in (
            (None, _time(105)),
            (_time(80), None),
            ("", _time(105)),
            (_time(80), ""),
            ("invalid", _time(105)),
            (_time(80), "invalid"),
            ("2026-12-01T01:20:00", _time(105)),
            (_time(80), "2026-12-01T01:45:00"),
            (_time(105), _time(80)),
            (_time(80), _time(80)),
            (_time(80), "2026-12-11T00:00:00Z"),
        ):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                baseline.benchmark_snapshot(data, evaluation_start=start, evaluation_end=end)
        invalid = _snapshot([_run(1), _run(8), _run(11, head_sha="invalid")])
        with self.assertRaises(ValueError):
            baseline.benchmark_snapshot(
                invalid, evaluation_start=_time(80), evaluation_end=_time(105)
            )
        exact = _snapshot([_run(1), _run(2, updated_at=_time(25))])
        exact["observed_at"] = _time(25)
        result = baseline.benchmark_snapshot(
            exact, evaluation_start=_time(20), evaluation_end=_time(25)
        )
        self.assertEqual(result["evaluation_status"], "evaluated")
        self.assertEqual(_prediction(result, 2)["label_available_at"], _time(25))


class TestBoundedCli(unittest.TestCase):
    def test_fixed_window_cli_roundtrip_and_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "snapshot.json"
            data = _snapshot([_run(index) for index in range(1, 11)])
            raw = json.dumps(data).encode()
            source.write_bytes(raw)
            args = [
                "--snapshot",
                str(source),
                "--expected-sha256",
                hashlib.sha256(raw).hexdigest(),
                "--source-revision",
                SOURCE_SHA,
            ]
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(
                    baseline.main(
                        [*args, "--evaluation-start", _time(80), "--evaluation-end", _time(105)]
                    ),
                    0,
                )
            result = json.loads(stdout.getvalue())
            expected = baseline.benchmark_snapshot(
                data, evaluation_start=_time(80), evaluation_end=_time(105)
            )
            for key in ("work_package", "protocol", "split", "scores", "predictions"):
                self.assertEqual(result[key], expected[key], key)
            self.assertTrue(result["snapshot_input"]["sha256_verified"])
            self.assertEqual(result["source_base_revision"], SOURCE_SHA)
            self.assertEqual(source.read_bytes(), raw)
            for window_args in (
                ["--evaluation-start", _time(80)],
                ["--evaluation-end", _time(105)],
                [
                    "--evaluation-start",
                    "unrestricted-window-sentinel",
                    "--evaluation-end",
                    _time(105),
                ],
            ):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(baseline.main([*args, *window_args]), 2)
                self.assertNotIn("unrestricted-window-sentinel", stderr.getvalue())
                self.assertNotIn(str(source), stderr.getvalue())

    def test_cli_output_receipt_and_write_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "snapshot.json"
            raw = json.dumps(_snapshot([_run(index) for index in range(1, 11)])).encode()
            source.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            args = [
                "--snapshot",
                str(source),
                "--expected-sha256",
                digest.upper(),
                "--source-revision",
                SOURCE_SHA,
            ]
            captured = io.StringIO()
            with contextlib.redirect_stdout(captured):
                self.assertEqual(baseline.main(args), 0)
            self.assertTrue(json.loads(captured.getvalue())["snapshot_input"]["sha256_verified"])
            output = root / "new" / "receipt.json"
            self.assertEqual(baseline.main([*args, "--output", str(output)]), 0)
            receipt = output.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(baseline.main([*args, "--output", str(output)]), 2)
                self.assertEqual(baseline.main([*args, "--output", str(source), "--overwrite"]), 2)
            self.assertEqual(source.read_bytes(), raw)
            self.assertEqual(output.read_bytes(), receipt)
            self.assertEqual(baseline.main([*args, "--output", str(output), "--overwrite"]), 0)
            linked_output = root / "linked.json"
            linked_output.symlink_to(output)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    baseline.main([*args, "--output", str(linked_output), "--overwrite"]), 2
                )
            hardlink = root / "hardlink.json"
            hardlink.hardlink_to(source)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    baseline.main([*args, "--output", str(hardlink), "--overwrite"]), 2
                )
            self.assertEqual(source.read_bytes(), raw)

    def test_bounded_reader_hash_paths_and_strict_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "snapshot.json"
            raw = json.dumps(_snapshot([])).encode()
            source.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            for path, expected, revision in (
                (source, "bad", SOURCE_SHA),
                (source, digest, "bad"),
                (source, "0" * 64, SOURCE_SHA),
                (root, digest, SOURCE_SHA),
                (root / "missing.json", digest, SOURCE_SHA),
            ):
                with self.subTest(path=path), self.assertRaises((ValueError, OSError)):
                    baseline.run_benchmark(path, expected, revision)
            link = root / "link.json"
            link.symlink_to(source)
            with self.assertRaises(ValueError):
                baseline.run_benchmark(link, digest, SOURCE_SHA)
            for invalid in (
                b"\xff",
                b'{"extra": NaN, "runs": []}',
                b"{",
                b"x" * (baseline.MAX_SNAPSHOT_BYTES + 1),
            ):
                source.write_bytes(invalid)
                with self.subTest(size=len(invalid)), self.assertRaises(ValueError):
                    baseline.run_benchmark(source, hashlib.sha256(invalid).hexdigest(), SOURCE_SHA)

    def test_cli_rejection_does_not_echo_unrestricted_source_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "snapshot.json"
            sentinel = "unrestricted-field-sentinel"
            data = _snapshot([_run(1, updated_at=sentinel)])
            source.write_text(json.dumps(data), encoding="utf-8")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                result = baseline.main(
                    [
                        "--snapshot",
                        str(source),
                        "--expected-sha256",
                        digest,
                        "--source-revision",
                        SOURCE_SHA,
                    ]
                )
            self.assertEqual(result, 2)
            self.assertNotIn(sentinel, stderr.getvalue())
            self.assertNotIn(str(source), stderr.getvalue())

    def test_insufficient_data_cli_exits_one_and_module_entrypoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "empty.json"
            source.write_text(json.dumps(_snapshot([])), encoding="utf-8")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            args = [
                "--snapshot",
                str(source),
                "--expected-sha256",
                digest,
                "--source-revision",
                SOURCE_SHA,
            ]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(baseline.main(args), 1)
            run = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts/a07_temporal_baseline.py"), *args],
                check=False,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(run.returncode, 1, run.stderr)
            self.assertEqual(json.loads(run.stdout)["evaluation_status"], "insufficient_data")

    def test_json_input_is_not_mutated(self) -> None:
        data = _snapshot([_run(index) for index in range(1, 11)])
        original = copy.deepcopy(data)
        baseline.benchmark_snapshot(data)
        self.assertEqual(data, original)


if __name__ == "__main__":
    unittest.main()
