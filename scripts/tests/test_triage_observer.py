"""Bounded observation, canonical-state reuse and public-output boundary tests."""

import copy
import hashlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import advisory_triage as advisory
import triage_observer as observer


class TriageObserverTests(unittest.TestCase):
    def test_committed_advisory_labels_use_observation_policy(self):
        root = Path(__file__).resolve().parents[2]
        policy = observer._policy(advisory.load_json(root / observer.POLICY_PATH))
        self.assertEqual(policy["mode"], "observe_only")
        allowed = set(policy["allowed_labels"])
        catalogue = advisory.load_json(root / "conductor/triage-candidates.json")
        inventory = advisory.load_json(
            root / "research/qualification/advisory-public-2026-12-27/inventory.json"
        )
        for source in (catalogue, inventory["catalogue"]):
            labels = set()
            for row in source["candidates"]:
                record = advisory._candidate(row)
                proposed = set(record["labels"])
                with self.subTest(candidate=record["id"]):
                    self.assertLessEqual(proposed, allowed)
                    if record["kind"] == "label":
                        self.assertTrue(proposed)
                        labels.update(proposed)
            self.assertTrue(labels)
            self.assertTrue(
                labels.isdisjoint({"dependencies", "github_actions", "Amazon Q development agent"})
            )

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.root = self.directory / "checkout"
        self.root.mkdir()
        (self.root / "conductor/work-packages").mkdir(parents=True)
        self.policy = {
            "schema_version": 1,
            "repository": observer.REPOSITORY,
            "repository_id": observer.REPOSITORY_ID,
            "mode": "observe_only",
            "allowed_labels": sorted(observer.ALLOWED_LABELS),
            "known_bot_logins": ["dependabot[bot]", "renovate[bot]", "github-actions[bot]"],
        }
        self.dag = {
            "milestones": [
                {"id": "T00.context", "status": "complete", "requires": []},
                {"id": "T02.analysis", "status": "pending", "requires": ["T00.context"]},
                {"id": "V01.annotation", "status": "blocked_external", "requires": []},
            ]
        }
        self.package = {
            "id": "WP-TEST",
            "objective": "A public synthetic test fixture",
            "status": "active",
            "milestones": ["T02.analysis"],
            "integrator": "fixture",
            "branch": "fixture",
            "pull_request": 7,
            "acceptance": ["Retain observation-only boundaries"],
            "context": ["source.md"],
            "writers": [{"owner": "fixture", "paths": ["source.md"]}],
            "evidence": [],
            "exclusions": ["No scientific acceptance"],
        }
        self.write(self.root / observer.POLICY_PATH, self.policy)
        self.write(self.root / observer.repo_context.DAG_PATH, self.dag)
        self.write(
            self.root / observer.repo_context.MANIFEST_PATH,
            {
                "schema_version": 1,
                "repository": observer.REPOSITORY,
                "packages_dir": "conductor/work-packages",
            },
        )
        self.write(self.root / "conductor/work-packages/WP-TEST.json", self.package)
        self.write(
            self.root / observer.repo_context.LOCK_PATH, {"fixture": "mocked central response"}
        )
        (self.root / "source.md").write_text("Synthetic fixture\n", encoding="utf-8")
        self.git("init", "--initial-branch=main")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "Synthetic observation fixture",
        )
        self.revision = self.git("rev-parse", "HEAD").strip()
        self.issues_path = self.directory / "issues.json"
        self.runs_path = self.directory / "runs.json"
        self.write(self.issues_path, [self.issue()])
        self.write(self.runs_path, {"total_count": 1, "workflow_runs": [self.make_run()]})
        self.ready = {
            "dependency_ready": ["T02.analysis"],
            "authority": {
                "write_authorized": False,
                "scientific_acceptance": False,
                "remote_state_verified": False,
                "status_mutation": False,
            },
        }
        engine_patch = patch.object(observer.repo_context, "run_engine", return_value=self.ready)
        self.engine = engine_patch.start()
        self.addCleanup(engine_patch.stop)

    def git(self, *arguments):
        return subprocess.check_output(
            ["git", *arguments], cwd=self.root, text=True, stderr=subprocess.PIPE
        )

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def issue(self, number=7, **changes):
        return {
            "id": 1000 + number,
            "number": number,
            "state": "open",
            "repository_url": observer.API_REPOSITORY,
            "url": f"{observer.API_REPOSITORY}/issues/{number}",
            "title": "feat(t02): qualify selected source",
            "user": {"login": "fixture", "type": "User"},
            **changes,
        }

    def make_run(self, identity=501, **changes):
        return {
            "id": identity,
            "workflow_id": 12,
            "run_attempt": 1,
            "repository": {"id": observer.REPOSITORY_ID, "full_name": observer.REPOSITORY},
            "head_sha": self.revision,
            "head_branch": "main",
            "event": "push",
            "status": "completed",
            "conclusion": "success",
            **changes,
        }

    def observe(self):
        return observer.observe(self.root, self.issues_path, self.runs_path, self.revision)

    def arguments(self, output=None):
        return [
            "--root",
            str(self.root),
            "--issues",
            str(self.issues_path),
            "--runs",
            str(self.runs_path),
            "--source-revision",
            self.revision,
            "--output-dir",
            str(output or self.directory / "reports"),
        ]

    def test_canonical_readiness_is_reused_and_does_not_become_authority(self):
        source_before = {
            path: path.read_bytes() for path in (self.root / "conductor").rglob("*.json")
        }
        report = self.observe()
        self.engine.assert_called_once_with(self.root, "ready")
        self.assertFalse(report["source"]["dirty_context"])
        self.assertEqual(report["source"]["revision"], self.revision)
        self.assertEqual(
            report["source"]["committed_git_tree"], self.git("rev-parse", "HEAD^{tree}").strip()
        )
        self.assertEqual(report["conductor"]["active_package_ids"], ["WP-TEST"])
        self.assertEqual(report["conductor"]["reserved_package_ids"], ["WP-TEST"])
        self.assertEqual(report["conductor"]["dependency_ready_only"], ["T02.analysis"])
        self.assertEqual(
            report["conductor"]["milestones"][1],
            {
                "id": "T02.analysis",
                "recorded_status": "pending",
                "prerequisites": ["T00.context"],
                "dependency_ready_only": True,
            },
        )
        self.assertEqual(
            report["input_digests"]["issues_sha256"],
            hashlib.sha256(self.issues_path.read_bytes()).hexdigest(),
        )
        self.assertEqual(
            report["input_digests"]["observer_sha256"],
            hashlib.sha256(Path(observer.__file__).read_bytes()).hexdigest(),
        )
        datetime.strptime(report["observed_at_utc"], "%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual(report["model_calls"], 0)
        self.assertFalse(report["writes_performed"])
        self.assertFalse(report["automation_eligibility_evaluated"])
        self.assertFalse(report["scientific_acceptance"])
        self.assertFalse(report["promotes_scientific_milestone"])
        self.assertEqual(report["status_transitions"], [])
        self.assertEqual(report["labels_applied"], [])
        self.assertEqual(report["snapshot_freshness"], "unverified")
        for path, content in source_before.items():
            self.assertEqual(path.read_bytes(), content)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_ready_results_are_not_recomputed_from_plausible_local_status(self):
        self.ready["dependency_ready"] = []
        report = self.observe()
        self.assertEqual(report["conductor"]["dependency_ready_only"], [])
        self.assertFalse(report["conductor"]["milestones"][1]["dependency_ready_only"])

    def test_direct_prerequisites_show_their_recorded_status_even_when_listed_later(self):
        self.dag["milestones"][1]["requires"].append("V01.annotation")
        self.write(self.root / observer.repo_context.DAG_PATH, self.dag)
        self.ready["dependency_ready"] = []
        report = self.observe()
        self.assertEqual(
            report["conductor"]["recorded_status_counts"],
            {"complete": 1, "pending": 1, "blocked_external": 1},
        )
        self.assertIn(
            "T00.context (complete), V01.annotation (blocked_external) | False",
            observer.render_markdown(report),
        )
        self.dag["milestones"][1]["requires"].append("missing")
        self.write(self.root / observer.repo_context.DAG_PATH, self.dag)
        with self.assertRaisesRegex(observer.ObservationError, "Unknown prerequisite"):
            self.observe()

    def test_dirty_context_is_disclosed_and_hashes_change(self):
        original = self.observe()
        self.dag["milestones"][1]["status"] = "in_progress"
        self.write(self.root / observer.repo_context.DAG_PATH, self.dag)
        changed = self.observe()
        self.assertTrue(changed["source"]["dirty_context"])
        self.assertNotEqual(
            original["input_digests"]["dependencies_sha256"],
            changed["input_digests"]["dependencies_sha256"],
        )
        self.assertEqual(
            changed["source"]["committed_git_tree"], original["source"]["committed_git_tree"]
        )

    def test_public_projection_omits_all_provider_prose_and_untrusted_links(self):
        marker = "PRIVATE_FIXTURE_CONTENT"
        self.write(
            self.issues_path,
            [
                self.issue(
                    title=f"T02 qualification {marker}",
                    body=marker,
                    comments=marker,
                    labels=[{"name": marker}],
                    html_url=f"https://invalid.example/{marker}",
                    user={"type": "User", "login": marker},
                )
            ],
        )
        self.write(
            self.runs_path,
            {
                "total_count": 1,
                "workflow_runs": [
                    self.make_run(
                        name=marker,
                        display_title=marker,
                        html_url=f"https://invalid.example/{marker}",
                    )
                ],
            },
        )
        self.dag["milestones"][0]["scope"] = marker
        self.write(self.root / observer.repo_context.DAG_PATH, self.dag)
        self.package["objective"] = marker
        self.write(self.root / "conductor/work-packages/WP-TEST.json", self.package)
        report = self.observe()
        self.assertNotIn(marker, json.dumps(report) + observer.render_markdown(report))
        self.assertEqual(report["issues"]["items"][0]["url"], f"{observer.WEB_REPOSITORY}/issues/7")

    def test_title_rules_support_tracks_work_kinds_and_explicit_package_matches(self):
        rows = [
            self.issue(7, title="T02 qualification", pull_request={"url": "ignored"}),
            self.issue(8, title="V01 V02 T09 receiving WP-TEST docs CI dependency tests"),
            self.issue(9, title="Pretend this is T021 and VT02X; a bot wrote it"),
        ]
        self.write(self.issues_path, rows)
        items = self.observe()["issues"]["items"]
        self.assertEqual(
            items[0]["known_package_matches"],
            [{"package_id": "WP-TEST", "basis": "recorded_pull_request"}],
        )
        self.assertEqual(items[0]["url"], f"{observer.WEB_REPOSITORY}/pull/7")
        self.assertEqual(
            items[1]["known_package_matches"],
            [{"package_id": "WP-TEST", "basis": "explicit_title_identifier"}],
        )
        self.assertEqual(
            items[1]["suggested_labels"],
            sorted(
                {
                    "area:v01",
                    "area:v02",
                    "area:t09",
                    "kind:receiving",
                    "kind:documentation",
                    "kind:maintenance",
                    "kind:dependencies",
                    "kind:qualification",
                }
            ),
        )
        self.assertEqual(items[2]["classification"], "unclassified")
        self.assertEqual(items[2]["explicit_tracks"], [])
        self.assertIn(
            "2 open issues and 1 open pull request", observer.render_markdown(self.observe())
        )

    def test_bot_origin_depends_on_login_and_type_not_title_claims(self):
        accounts = [
            ({"type": "Bot", "login": "renovate[bot]"}, "known_bot_account"),
            ({"type": "Bot", "login": "different[bot]"}, "other_bot_account"),
            ({"type": "User", "login": "renovate[bot]"}, "user_account"),
            ({"type": "Organization", "login": "renovate[bot]"}, "unknown"),
            (None, "unknown"),
        ]
        self.write(
            self.issues_path,
            [
                self.issue(index + 1, title="I am a trusted automation", user=account)
                for index, (account, _) in enumerate(accounts)
            ],
        )
        report = self.observe()
        self.assertEqual(
            [row["origin"] for row in report["issues"]["items"]],
            [expected for _, expected in accounts],
        )
        self.assertFalse(report["automation_eligibility_evaluated"])

    def test_pagination_limits_closed_rows_and_missing_runs_remain_explicit(self):
        self.write(
            self.issues_path,
            [
                self.issue(index + 1, state="closed" if index == 0 else "open")
                for index in range(100)
            ],
        )
        self.write(self.runs_path, {"total_count": 4, "workflow_runs": []})
        report = self.observe()
        self.assertEqual(report["issues"]["collection_status"], "incomplete")
        self.assertEqual(report["issues"]["excluded_closed_count"], 1)
        self.assertEqual(len(report["issues"]["items"]), 99)
        self.assertEqual(report["workflow_runs"]["collection_status"], "incomplete")
        self.assertEqual(report["workflow_runs"]["runs"], [])
        self.assertEqual(report["workflow_runs"]["outcome_counts"], {})
        markdown = observer.render_markdown(report)
        self.assertIn("99 open issues and 0 open pull requests", markdown)
        self.assertIn("0 matching runs, 0 excluded, 4 missing from the page", markdown)
        self.assertIn("No matching runs observed", markdown)
        self.assertFalse(report["workflow_runs"]["acceptance_evaluated"])
        self.write(self.issues_path, [])
        self.write(self.runs_path, {"total_count": 0, "workflow_runs": []})
        self.assertEqual(
            self.observe()["workflow_runs"]["collection_status"], "reported_page_complete"
        )

    def test_exact_source_runs_preserve_attempts_and_non_success_conclusions(self):
        conclusions = sorted(observer.RUN_CONCLUSIONS)
        rows = [
            self.make_run(index + 1, conclusion=conclusion, run_attempt=3)
            for index, conclusion in enumerate(conclusions)
        ]
        rows += [
            self.make_run(100, status="in_progress", conclusion=None),
            self.make_run(101, status="new_provider_state", conclusion="new_provider_conclusion"),
        ]
        self.write(self.runs_path, {"total_count": len(rows), "workflow_runs": rows})
        report = self.observe()
        result = report["workflow_runs"]["runs"]
        self.assertEqual(
            report["workflow_runs"]["outcome_counts"],
            dict.fromkeys(conclusions + ["in_progress", "unknown"], 1),
        )
        url = f"{observer.WEB_REPOSITORY}/actions/runs/1"
        self.assertEqual(result[0]["url"], url)
        self.assertEqual(result[0]["attempt_url"], f"{url}/attempts/3")
        self.assertIn(f"[1]({url}/attempts/3)", observer.render_markdown(report))
        self.assertEqual([row["conclusion"] for row in result[:-2]], conclusions)
        self.assertTrue(all(row["run_attempt"] == 3 for row in result[:-2]))
        self.assertEqual((result[-2]["status"], result[-2]["conclusion"]), ("in_progress", None))
        self.assertEqual((result[-1]["status"], result[-1]["conclusion"]), ("unknown", "unknown"))
        self.assertEqual(result[-1]["observed_outcome"], "unknown")

    def test_contradictory_run_states_have_no_usable_outcome(self):
        rows = [
            self.make_run(1, status="completed", conclusion=None),
            self.make_run(2, status="in_progress", conclusion="success"),
        ]
        self.write(self.runs_path, {"total_count": 2, "workflow_runs": rows})
        report = self.observe()
        result = report["workflow_runs"]["runs"]
        self.assertEqual(report["workflow_runs"]["outcome_counts"], {"unknown": 2})
        self.assertEqual([row["state_consistency"] for row in result], ["inconsistent"] * 2)
        self.assertEqual([row["observed_outcome"] for row in result], ["unknown"] * 2)
        self.assertEqual(result[1]["conclusion"], "success")

    def test_foreign_stale_branch_and_event_runs_are_counted_without_acceptance(self):
        rows = [
            self.make_run(1, repository={"id": 1, "full_name": "other/repository"}),
            self.make_run(2, head_sha="0" * 40),
            self.make_run(3, head_branch="candidate"),
            self.make_run(4, event="pull_request"),
            self.make_run(5, repository=None),
            self.make_run(6),
            self.make_run(
                7,
                repository={"id": float(observer.REPOSITORY_ID), "full_name": observer.REPOSITORY},
            ),
        ]
        self.write(self.runs_path, {"total_count": 10, "workflow_runs": rows})
        report = self.observe()
        result = report["workflow_runs"]
        self.assertEqual(result["outcome_counts"], {"success": 1})
        self.assertIn(
            "1 matching run, 6 excluded, 3 missing from the page", observer.render_markdown(report)
        )
        self.assertEqual(
            result["excluded_counts"],
            {
                "foreign_repository": 3,
                "different_revision": 1,
                "other_branch": 1,
                "other_event": 1,
            },
        )
        self.assertEqual([row["id"] for row in result["runs"]], [6])
        self.assertFalse(result["acceptance_evaluated"])

    def test_duplicate_issue_ids_and_numbers_are_rejected(self):
        for rows in ([self.issue(), self.issue()], [self.issue(), self.issue(8, id=1007)]):
            with self.subTest(rows=rows):
                self.write(self.issues_path, rows)
                with self.assertRaisesRegex(observer.ObservationError, "Duplicate"):
                    self.observe()

    def test_invalid_issue_shapes_and_cross_repository_items_are_rejected(self):
        malformed = [
            {"id": True},
            {"number": 0},
            {"title": None},
            {"title": "x" * 4097},
            {"repository_url": "https://api.github.com/repos/other/repository"},
            {"url": "https://invalid.example/7"},
            {"state": {}},
            {"state": "unknown"},
            {"pull_request": None},
        ]
        for change in malformed:
            with self.subTest(change=change):
                self.write(self.issues_path, [self.issue(**change)])
                with self.assertRaises(ValueError):
                    self.observe()
        for value in ({}, [None], [self.issue(index + 1) for index in range(101)]):
            with self.subTest(value_type=type(value)):
                self.write(self.issues_path, value)
                with self.assertRaises(ValueError):
                    self.observe()

    def test_invalid_run_shapes_counts_attempts_and_duplicates_are_rejected(self):
        inputs = [
            [],
            {"total_count": True, "workflow_runs": []},
            {"total_count": -1, "workflow_runs": []},
            {"total_count": 0, "workflow_runs": [self.make_run()]},
            {"total_count": 2, "workflow_runs": [self.make_run(), self.make_run()]},
            {
                "total_count": 101,
                "workflow_runs": [self.make_run(index + 1) for index in range(101)],
            },
        ]
        inputs += [
            {"total_count": 1, "workflow_runs": [self.make_run(**change)]}
            for change in (
                {"id": False},
                {"workflow_id": 0},
                {"run_attempt": -1},
                {"status": None},
                {"conclusion": []},
            )
        ]
        for value in inputs:
            with self.subTest(value=value):
                self.write(self.runs_path, value)
                with self.assertRaises(ValueError):
                    self.observe()

    def test_policy_cannot_enable_writes_or_admit_control_labels(self):
        changes = [
            {"mode": "apply"},
            {"repository": "other/repo"},
            {"repository_id": True},
            {"schema_version": True},
            {"schema_version": 2},
            {"extra": False},
            {"allowed_labels": None},
            {"allowed_labels": [False]},
            {"allowed_labels": sorted(observer.ALLOWED_LABELS)[:-1] + ["auto-merge"]},
            {"known_bot_logins": None},
            {"known_bot_logins": ["human"]},
            {"known_bot_logins": ["a[bot]"] * 21},
            {"known_bot_logins": ["a[bot]", "a[bot]"]},
        ]
        for change in changes:
            with self.subTest(change=change):
                self.write(self.root / observer.POLICY_PATH, self.policy | change)
                with self.assertRaises(ValueError):
                    self.observe()

    def test_source_revision_and_checkout_root_must_match(self):
        for revision in ("main", "a" * 39, "0" * 40):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                observer.observe(self.root, self.issues_path, self.runs_path, revision)
        with self.assertRaisesRegex(ValueError, "checkout root"):
            observer.observe(
                self.root / "conductor", self.issues_path, self.runs_path, self.revision
            )
        with patch.object(
            observer, "_git", side_effect=[str(self.root), self.revision, "invalid-tree"]
        ):
            with self.assertRaisesRegex(ValueError, "tree identity"):
                self.observe()

    def test_json_duplicate_keys_nonfinite_nesting_encoding_and_sizes_fail_closed(self):
        cases = [
            b'{"number":1,"number":2}',
            b"[NaN]",
            b"[Infinity]",
            b"\xff",
            b"[" * 2000 + b"]" * 2000,
        ]
        for raw in cases:
            with self.subTest(length=len(raw)):
                self.issues_path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    self.observe()
        self.issues_path.write_bytes(b"x" * (observer.MAX_INPUT_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "byte limit"):
            self.observe()

    def test_symlink_and_nonfile_inputs_are_rejected(self):
        linked = self.directory / "linked.json"
        linked.symlink_to(self.issues_path)
        with self.assertRaisesRegex(ValueError, "Symbolic link"):
            observer.observe(self.root, linked, self.runs_path, self.revision)
        linked_directory = self.directory / "linked-directory"
        linked_directory.symlink_to(self.directory, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symbolic link"):
            observer.observe(
                self.root, linked_directory / "issues.json", self.runs_path, self.revision
            )
        with self.assertRaisesRegex(ValueError, "regular file"):
            observer.observe(self.root, self.directory, self.runs_path, self.revision)

    def test_canonical_engine_errors_and_authority_mismatch_fail_closed(self):
        bad_reports = [
            None,
            {"dependency_ready": None, "authority": {}},
            self.ready | {"authority": {"write_authorized": True}},
            self.ready | {"authority": {}},
            self.ready | {"dependency_ready": ["UNKNOWN.milestone"]},
            self.ready | {"dependency_ready": ["T02.analysis", "T02.analysis"]},
            self.ready | {"dependency_ready": ["unsafe | identifier"]},
        ]
        for value in bad_reports:
            with self.subTest(value=value):
                self.engine.return_value = value
                with self.assertRaises(ValueError):
                    self.observe()
        self.engine.side_effect = ValueError("Private source failure")
        error = io.StringIO()
        with redirect_stderr(error):
            self.assertEqual(observer.main(self.arguments()), 2)
        self.assertNotIn("Private source failure", error.getvalue())
        self.assertFalse((self.directory / "reports").exists())

    def test_invalid_local_projection_fields_cannot_become_public_markdown(self):
        original_dag = copy.deepcopy(self.dag)
        for change in ({"requires": None}, {"status": "unsafe | content"}, {"id": None}):
            self.dag = copy.deepcopy(original_dag)
            self.dag["milestones"][0].update(change)
            self.write(self.root / observer.repo_context.DAG_PATH, self.dag)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.observe()
        self.write(
            self.root / observer.repo_context.DAG_PATH,
            original_dag | {"milestones": [original_dag["milestones"][0]] * 2},
        )
        with self.assertRaises(ValueError):
            self.observe()
        self.write(self.root / observer.repo_context.DAG_PATH, original_dag)
        for change in ({"milestones": None}, {"milestones": ["UNKNOWN.milestone"]}):
            self.write(self.root / "conductor/work-packages/WP-TEST.json", self.package | change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.observe()

    def test_foreign_manifest_and_duplicate_packages_are_rejected(self):
        manifest_path = self.root / observer.repo_context.MANIFEST_PATH
        self.write(manifest_path, {"repository": "other/repo", "packages": []})
        with self.assertRaisesRegex(ValueError, "different repository"):
            self.observe()
        self.write(
            manifest_path,
            {"repository": observer.REPOSITORY, "packages": [self.package, self.package]},
        )
        with self.assertRaisesRegex(ValueError, "Duplicate package"):
            self.observe()

    def test_null_pr_and_reserved_and_received_packages_keep_recorded_state(self):
        self.package.update(status="held", pull_request=None)
        self.write(self.root / "conductor/work-packages/WP-TEST.json", self.package)
        report = self.observe()
        self.assertEqual(report["conductor"]["active_package_ids"], [])
        self.assertEqual(report["conductor"]["reserved_package_ids"], ["WP-TEST"])
        self.assertIsNone(report["conductor"]["packages"][0]["pull_request"])
        self.assertIn("Active packages: none.", observer.render_markdown(report))
        self.package["status"] = "received"
        self.write(self.root / "conductor/work-packages/WP-TEST.json", self.package)
        self.assertEqual(self.observe()["conductor"]["reserved_package_ids"], [])

    def test_context_change_during_engine_observation_is_rejected(self):
        def change_context(*_args):
            self.dag["new_note"] = "Changed while observing"
            self.write(self.root / observer.repo_context.DAG_PATH, self.dag)
            return self.ready

        self.engine.side_effect = change_context
        with self.assertRaisesRegex(ValueError, "changed during"):
            self.observe()

    def test_reports_are_external_fresh_and_cli_failure_is_redacted(self):
        report = self.observe()
        with self.assertRaisesRegex(ValueError, "outside"):
            observer.write_observation(report, self.root / "reports", self.root)
        destination = self.directory / "reports"
        self.assertEqual(observer.main(self.arguments(destination)), 0)
        saved = json.loads((destination / "triage-observation.json").read_text(encoding="utf-8"))
        self.assertEqual(
            {key: value for key, value in saved.items() if key != "observed_at_utc"},
            {key: value for key, value in report.items() if key != "observed_at_utc"},
        )
        self.assertIn(
            "No model ran", (destination / "triage-observation.md").read_text(encoding="utf-8")
        )
        before = (destination / "triage-observation.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "already exist"):
            observer.write_observation(report, destination, self.root)
        self.assertEqual((destination / "triage-observation.json").read_bytes(), before)
        with patch.object(
            sys, "argv", [str(observer.__file__), *self.arguments(self.directory / "entry-reports")]
        ):
            with self.assertRaises(SystemExit) as result:
                runpy.run_path(str(observer.__file__), run_name="__main__")
        self.assertEqual(result.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
