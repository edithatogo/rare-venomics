"""Invented snapshots qualify shared descriptive waited-child accounting."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import performance_profile as profile
import replay_technical_array_repair as replay


def usage(**changes):
    return SimpleNamespace(
        **{
            "ru_utime": 3.0,
            "ru_stime": 1.0,
            "ru_inblock": 11,
            "ru_oublock": 17,
            "ru_maxrss": 8192,
            **changes,
        }
    )


class WaitedChildResources(unittest.TestCase):
    def test_snapshot_keeps_historical_fields_and_units(self):
        observed = usage()
        before = vars(observed).copy()
        self.assertEqual(
            profile.child_snapshot(observed),
            {
                "user_cpu_seconds": 3.0,
                "system_cpu_seconds": 1.0,
                "filesystem_input_operations": 11,
                "filesystem_output_operations": 17,
                "lifetime_max_rss_kib_linux": 8192,
            },
        )
        self.assertEqual(vars(observed), before)

    def test_waited_window_has_serial_deltas_and_absolute_lifetime_rss(self):
        before = usage()
        after = usage(
            ru_utime=5.5,
            ru_stime=1.75,
            ru_inblock=15,
            ru_oublock=24,
            ru_maxrss=12288,
        )
        first, last = vars(before).copy(), vars(after).copy()
        result = profile.waited_child_observation(before, after)
        self.assertEqual(
            result,
            {
                "user_cpu_seconds": 2.5,
                "system_cpu_seconds": 0.75,
                "filesystem_input_operations": 4,
                "filesystem_output_operations": 7,
                "children_lifetime_max_rss_kib_linux": 12288,
                "scope": "Serial waited-child counters. RSS is a lifetime high-water mark in KiB.",
                "instrumented": False,
                "performance_acceptance": False,
            },
        )
        json.dumps(result, allow_nan=False)
        self.assertEqual(vars(before), first)
        self.assertEqual(vars(after), last)

    def test_prior_rss_high_water_is_retained_when_no_new_peak_is_seen(self):
        result = profile.waited_child_observation(usage(), usage())
        self.assertEqual(result["children_lifetime_max_rss_kib_linux"], 8192)
        for name in (
            "user_cpu_seconds",
            "system_cpu_seconds",
            "filesystem_input_operations",
            "filesystem_output_operations",
        ):
            self.assertEqual(result[name], 0)
        self.assertIs(result["performance_acceptance"], False)

    def test_missing_endpoint_stays_unavailable_instead_of_becoming_zero(self):
        for before, after in ((None, None), (None, usage()), (usage(), None)):
            for instrumented in (False, True):
                with self.subTest(before=before, after=after, instrumented=instrumented):
                    self.assertIsNone(
                        profile.waited_child_observation(before, after, instrumented=instrumented)
                    )

    def test_invalid_typed_or_nonfinite_counters_fail_closed(self):
        mutations = [
            {name: value}
            for name in ("ru_utime", "ru_stime")
            for value in (True, 1, None, float("nan"), float("inf"), -0.5)
        ]
        mutations += [
            {name: value}
            for name in ("ru_inblock", "ru_oublock", "ru_maxrss")
            for value in (False, 1.5, None, -1, 2**64)
        ]
        for mutation in mutations:
            for before, after in (
                (usage(**mutation), usage()),
                (usage(), usage(**mutation)),
            ):
                with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                    profile.waited_child_observation(before, after)

    def test_decreasing_counters_cannot_form_a_completed_observation(self):
        for mutation in (
            {"ru_utime": 2.5},
            {"ru_stime": 0.5},
            {"ru_inblock": 10},
            {"ru_oublock": 16},
            {"ru_maxrss": 4096},
        ):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                profile.waited_child_observation(usage(), usage(**mutation))

    def test_instrumentation_flag_is_literal_and_never_accepts_performance(self):
        for instrumented in (False, True):
            result = profile.waited_child_observation(usage(), usage(), instrumented=instrumented)
            self.assertIs(result["instrumented"], instrumented)
            self.assertIs(result["performance_acceptance"], False)
        for invalid in (0, 1, None, "false"):
            with self.subTest(instrumented=invalid), self.assertRaises(ValueError):
                profile.waited_child_observation(usage(), usage(), instrumented=invalid)

    def test_transform_does_not_sample_or_own_processes(self):
        with (
            patch.object(
                profile.resource,
                "getrusage",
                side_effect=AssertionError("the process owner supplies both snapshots"),
            ),
            patch("subprocess.Popen", side_effect=AssertionError("no producer invocation")),
            patch.object(os, "killpg", side_effect=AssertionError("no process cleanup")),
        ):
            result = profile.waited_child_observation(usage(), usage(ru_utime=4.0))
        self.assertEqual(result["user_cpu_seconds"], 1.0)

    def test_technical_replay_uses_the_shared_snapshot_api(self):
        self.assertIs(replay.child_snapshot, profile.child_snapshot)


if __name__ == "__main__":
    unittest.main()
