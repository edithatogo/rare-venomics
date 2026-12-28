"""Exercise the public qualification and unrelated work-package handoffs."""

import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kabuki_input_ownership import RECORD, ROUTE_PATHS, T07, T08, ownership

ROOT = Path(__file__).resolve().parents[2]
PANEL = "WP-BIOMED-EMBEDDINGS-01"
SHARED = "conductor/work-packages/WP-ASSURANCE-01.json"
SCRIPT = "scripts/biomed_relevance.py"


def package(key, *paths, status="active"):
    return {"id": key, "status": status, "writers": [{"owner": "root", "paths": list(paths)}]}


class InputOwnershipTests(unittest.TestCase):
    def test_route_scopes_cover_both_workflow_events(self):
        workflow = yaml.safe_load((ROOT / ROUTE_PATHS[0]).read_bytes())
        events = workflow[True]
        expected = [p + "**" if p.endswith("/") else p for p in ROUTE_PATHS] + [RECORD]
        for event in ("pull_request", "push"):
            self.assertCountEqual(events[event]["paths"], expected)

    def test_shared_record_can_move_without_dropping_either_context(self):
        paths = sorted([RECORD, SHARED, ROUTE_PATHS[0]])
        t07 = package(T07, RECORD, ROUTE_PATHS[0])
        self.assertEqual(
            ownership([t07, package(T08, SHARED)], paths),
            {T07: sorted([RECORD, ROUTE_PATHS[0]]), T08: [SHARED]},
        )
        self.assertEqual(
            ownership([package(T07, *paths), package(T08)], paths), {T07: paths, T08: []}
        )

    def test_receiver_requires_explicit_active_record_and_exact_coverage(self):
        paths = sorted([RECORD, SHARED, SCRIPT])
        ours = package(PANEL, *paths)
        historic = package(T07, RECORD, status="received")
        self.assertEqual(
            ownership([historic, package(T08), ours], paths),
            {T07: [], T08: [], PANEL: paths},
        )
        for bad in (
            [package(PANEL, "conductor/work-packages/", SCRIPT)],
            [package(PANEL, *paths, status="received")],
            [ours, package(T07, RECORD)],
            [ours, package(T08, "scripts/")],
            [package(PANEL, *paths, "scripts/")],
            [package(PANEL, RECORD, SHARED), package("WP-OTHER-01", SCRIPT)],
        ):
            with self.subTest(packages=bad), self.assertRaises(ValueError):
                ownership(bad, paths)

    def test_record_transfer_cannot_authorize_any_route_edit(self):
        for scope in ROUTE_PATHS:
            path = scope + "file.json" if scope.endswith("/") else scope
            for packages in (
                [package(PANEL, RECORD, scope)],
                [package(PANEL, RECORD), package(T07, scope)],
            ):
                with self.subTest(path=path, packages=packages), self.assertRaises(ValueError):
                    ownership(packages, sorted([RECORD, path]))

    def test_unrelated_paths_and_incomplete_diffs_fail(self):
        for paths in ([], [SCRIPT], [RECORD, RECORD], [SCRIPT, RECORD], [RECORD, SCRIPT + ".bak"]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                ownership([package(PANEL, RECORD, SCRIPT)], paths)
