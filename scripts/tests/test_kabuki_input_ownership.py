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
    return {
        "id": key,
        "status": status,
        "writers": [{"owner": "root", "paths": list(paths)}],
    }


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
            ownership([package(T07, *paths), package(T08)], paths),
            {T07: paths, T08: []},
        )

    def test_route_accepts_only_the_shared_verification_pair_with_both_records(self):
        # PR 566 combined a public input route edit with one hook and CI pin update.
        route = ROUTE_PATHS[0]
        pins = [".github/workflows/ci.yml", "scripts/hooks.py"]
        paths = sorted([RECORD, SHARED, route, *pins])
        assurance = "WP-ASSURANCE-01"
        t07 = package(T07, RECORD, SHARED, route)
        peer = package(assurance, *pins)
        expected = {T07: sorted([RECORD, SHARED, route]), T08: [], assurance: pins}
        for order in ([t07, peer], [peer, package(T08), t07]):
            self.assertEqual(ownership(iter(order), paths), expected)
        for packages, changed in (
            ([t07, peer], [p for p in paths if p != RECORD]),
            ([t07, peer], [p for p in paths if p != SHARED]),
            ([t07, peer], [p for p in paths if p != pins[0]]),
            ([t07, peer], [p for p in paths if p != pins[1]]),
            ([t07, package(PANEL, *pins)], paths),
            ([t07, package(assurance, *pins, status="received")], paths),
            ([t07, package(assurance, "scripts/", pins[0])], paths),
            ([t07, package(assurance, pins[1], ".github/workflows/")], paths),
            ([t07, package(assurance, *pins, SCRIPT)], sorted([*paths, SCRIPT])),
            ([package(T07, RECORD, route), package(T08, SHARED), peer], paths),
            ([package(T07, "conductor/work-packages/", route), peer], paths),
            ([package(T07, RECORD, SHARED), package(assurance, *pins, route)], paths),
            ([t07, package(T08, pins[0]), peer], paths),
        ):
            with (
                self.subTest(packages=packages, changed=changed),
                self.assertRaises(ValueError),
            ):
                ownership(packages, changed)

    def test_record_maintenance_requires_named_active_writers_and_literal_scopes(self):
        panel_record = f"conductor/work-packages/{PANEL}.json"
        assurance = "WP-ASSURANCE-01"
        config = "renovate.json"
        t07 = package(T07, RECORD, SHARED, panel_record)
        peer = package(assurance, config)
        panel = package(PANEL, SCRIPT)
        paths = sorted([RECORD, SHARED, panel_record, config, SCRIPT])
        expected = {
            T07: sorted([RECORD, SHARED, panel_record]),
            T08: [],
            assurance: [config],
            PANEL: [SCRIPT],
        }
        self.assertEqual(ownership([panel, t07, peer], paths), expected)
        for packages, changed in (
            ([t07, panel, peer], [p for p in paths if p != panel_record]),
            ([t07, panel, peer], [p for p in paths if p != SHARED]),
            ([t07, panel, peer], [p for p in paths if p != RECORD]),
            ([t07, package(PANEL, "scripts/"), peer], paths),
            ([t07, package(PANEL, SCRIPT, status="received"), peer], paths),
            ([t07, package("WP-OTHER-01", SCRIPT), peer], paths),
            ([t07, package(T08, SCRIPT), panel, peer], paths),
            (
                [package(T07, RECORD, SHARED), package(T08, panel_record), panel, peer],
                paths,
            ),
            (
                [
                    package(T07, RECORD, SHARED, panel_record, ROUTE_PATHS[0]),
                    panel,
                    peer,
                ],
                sorted([*paths, ROUTE_PATHS[0]]),
            ),
        ):
            with (
                self.subTest(packages=packages, changed=changed),
                self.assertRaises(ValueError),
            ):
                ownership(packages, changed)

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
                with (
                    self.subTest(path=path, packages=packages),
                    self.assertRaises(ValueError),
                ):
                    ownership(packages, sorted([RECORD, path]))

    def test_unrelated_paths_and_incomplete_diffs_fail(self):
        for paths in (
            [],
            [SCRIPT],
            [RECORD, RECORD],
            [SCRIPT, RECORD],
            [RECORD, SCRIPT + ".bak"],
        ):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                ownership([package(PANEL, RECORD, SCRIPT)], paths)
