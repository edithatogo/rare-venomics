"""Routing observations preserve source bindings, abstention and disclosure boundaries."""

import copy
import hashlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import triage_route_evaluation as routing


class RoutingEvaluationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.root = self.directory / "checkout"
        self.root.mkdir()
        self.policy = json.loads(
            (Path(routing.__file__).resolve().parents[1] / routing.POLICY_PATH).read_text()
        )
        self.write(self.root / routing.POLICY_PATH, self.policy)
        (self.root / "source.md").write_text("Public synthetic fixture.\n")
        self.git("init", "--initial-branch=main")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-m",
            "fixture",
        )
        self.revision = self.git("rev-parse", "HEAD").strip()
        self.issues = self.directory / "issues.json"
        self.cases_path = self.directory / "cases.json"
        self.predictions_path = self.directory / "predictions.json"
        self.output = self.directory / "output"

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.root, text=True, stderr=subprocess.PIPE
        )

    @staticmethod
    def item(number=1, title="Unspecified proposal", body="Consider an adjustment.", **changes):
        row = {
            "id": number + 1000,
            "number": number,
            "title": title,
            "body": body,
            "state": "open",
            "url": f"{routing.API_REPOSITORY}/issues/{number}",
            "repository_url": routing.API_REPOSITORY,
            "updated_at": "2026-12-17T00:00:00Z",
        }
        return row | changes

    def prepared(self, items=None):
        self.write(self.issues, [self.item()] if items is None else items)
        manifest, requests = routing.prepare(self.root, self.revision, self.issues)
        self.write(self.cases_path, manifest)
        return manifest, requests

    @staticmethod
    def prediction(case, route="documentation", status="ok"):
        row = {
            "case_id": case["case_id"],
            "input_sha256": case["input_sha256"],
            "status": status,
        }
        if status == "ok":
            row["route"] = route
        return row

    def envelope(self, manifest, rows):
        return {
            "schema_version": 1,
            "cases_sha256": routing.digest(manifest),
            "policy_sha256": manifest["policy_sha256"],
            "predictions": rows,
        }

    def observed(self, manifest, rows):
        self.write(self.predictions_path, self.envelope(manifest, rows))
        return routing.report(self.cases_path, self.predictions_path)

    def test_rules_resolve_distinct_routes_without_model_requests(self):
        titles = [
            ("Dependency Dashboard", "dependency_maintenance"),
            ("Fix CI runner setup", "ci_diagnostics"),
            ("Which work package owns this?", "package_resolution"),
            ("Review source provenance", "source_provenance_review"),
            ("T02 covariance calibration", "scientific_method_review"),
            ("Correct README typo", "documentation"),
        ]
        manifest, requests = self.prepared(
            [self.item(index, title, "") for index, (title, _) in enumerate(titles, 1)]
        )
        self.assertEqual([], requests["cases"])
        self.assertEqual(
            [route for _, route in titles],
            [case["deterministic_route"] for case in manifest["cases"]],
        )
        self.assertTrue(all(not case["eligible_model"] for case in manifest["cases"]))
        self.assertEqual(["area:t02"], manifest["cases"][4]["deterministic_labels"])

    def test_unresolved_cases_only_and_exact_text_hash(self):
        items = [
            self.item(1, "Unspecified proposal", "Public fixture text."),
            self.item(2, "README typo", ""),
            self.item(3, "Unclear follow-up", "Public fixture text.", pull_request={}),
        ]
        manifest, requests = self.prepared(items)
        self.assertEqual(["issue-1", "pr-3"], [row["case_id"] for row in requests["cases"]])
        self.assertEqual(routing.digest(manifest), requests["cases_sha256"])
        self.assertEqual(self.revision, requests["source_revision"])
        for row in requests["cases"]:
            self.assertEqual(hashlib.sha256(row["text"].encode()).hexdigest(), row["input_sha256"])
        with_extra_truth = copy.deepcopy(items)
        with_extra_truth[0]["expected_route"] = "documentation"
        _, repeated = self.prepared(with_extra_truth)
        self.assertEqual(requests["cases"], repeated["cases"])

    def test_body_fallback_and_conflicting_or_negated_evidence(self):
        items = [
            self.item(1, "Investigate the problem", "Check the source provenance."),
            self.item(2, "README changes", "The CI checks fail."),
            self.item(3, "No dependency updates", ""),
            self.item(4, "Investigate the problem", "Do not change the provenance."),
        ]
        manifest, requests = self.prepared(items)
        self.assertEqual("source_provenance_review", manifest["cases"][0]["deterministic_route"])
        self.assertEqual("body", manifest["cases"][0]["rule_basis"])
        self.assertEqual(
            ["issue-2", "issue-3", "issue-4"], [row["case_id"] for row in requests["cases"]]
        )
        self.assertTrue(all(row["rule_basis"] == "ambiguous" for row in manifest["cases"][1:]))

    def test_labels_follow_existing_title_only_taxonomy(self):
        manifest, _ = self.prepared(
            [
                self.item(1, "T06 qualification and documentation", "T01 receiving"),
                self.item(2, "Unspecified proposal", "T02 qualification"),
            ]
        )
        self.assertEqual(
            ["area:t06", "kind:documentation", "kind:qualification"],
            manifest["cases"][0]["deterministic_labels"],
        )
        self.assertEqual([], manifest["cases"][1]["deterministic_labels"])

    def test_truncated_residual_is_held_and_source_digest_preserves_original(self):
        body = "Public fixture text. " * 2100
        manifest, requests = self.prepared(
            [
                self.item(1, "Unspecified proposal", body),
                self.item(2, "README correction", body),
                self.item(3, "x" * 513, ""),
            ]
        )
        self.assertEqual([], requests["cases"])
        self.assertTrue(all(row["input_truncated"] for row in manifest["cases"]))
        self.assertEqual("truncated_input", manifest["cases"][0]["eligibility_reason"])
        self.assertEqual("documentation", manifest["cases"][1]["deterministic_route"])
        original = {
            key: self.item(1, "Unspecified proposal", body)[key]
            for key in ("id", "number", "title", "body", "updated_at")
        }
        self.assertEqual(routing.digest(original), manifest["cases"][0]["source_input_sha256"])
        observation = self.observed(manifest, [])
        self.assertEqual(2, observation["counts"]["input_holds"])
        self.assertEqual(0, observation["counts"]["eligible_model"])

    def test_closed_items_excluded_and_complete_page_not_a_census(self):
        manifest, requests = self.prepared([self.item(1, state="closed"), self.item(2, body=None)])
        self.assertEqual(2, manifest["input_count"])
        self.assertEqual(1, manifest["excluded_closed_count"])
        self.assertEqual("reported_page_complete", manifest["collection_status"])
        self.assertEqual("unverified", manifest["snapshot_freshness"])
        self.assertEqual(["issue-2"], [row["case_id"] for row in requests["cases"]])
        manifest, _ = self.prepared([self.item(index) for index in range(1, 101)])
        self.assertEqual("incomplete", manifest["collection_status"])
        manifest, requests = self.prepared([])
        self.assertEqual([], manifest["cases"])
        self.assertEqual([], requests["cases"])

    def test_wrong_repository_metadata_and_duplicate_identities_rejected(self):
        invalid = [
            {"repository_url": "https://api.github.com/repos/foreign/repo"},
            {"url": f"{routing.API_REPOSITORY}/issues/999"},
            {"repository_id": 2},
            {"repository_id": True},
            {"repository": {"id": 2, "full_name": routing.REPOSITORY}},
            {"repository": []},
            {"number": True},
            {"id": 0},
            {"id": 2**63},
            {"state": []},
            {"state": "unknown"},
            {"title": ""},
            {"title": None},
            {"body": {}},
            {"pull_request": []},
        ]
        for changes in invalid:
            with self.subTest(changes=changes), self.assertRaises(routing.RoutingError):
                self.prepared([self.item(**changes)])
        with self.assertRaises(routing.RoutingError):
            self.prepared([self.item(1), self.item(2, id=1001)])
        with self.assertRaises(routing.RoutingError):
            self.prepared([self.item(1), self.item(1, id=2001)])
        with self.assertRaises(routing.RoutingError):
            self.prepared([self.item(index) for index in range(1, 102)])
        self.prepared(
            [
                self.item(
                    repository_id=routing.REPOSITORY_ID,
                    repository={"id": routing.REPOSITORY_ID, "full_name": routing.REPOSITORY},
                )
            ]
        )

    def test_invalid_timestamps_and_surrogate_text_rejected(self):
        for timestamp in ("yesterday", "2026-02-31T00:00:00Z", None):
            with self.subTest(timestamp=timestamp), self.assertRaises(routing.RoutingError):
                self.prepared([self.item(updated_at=timestamp)])
        with self.assertRaises(UnicodeError):
            self.prepared([self.item(body="\ud800")])

    def test_source_revision_and_source_change_guards(self):
        self.write(self.issues, [self.item()])
        for revision in ("main", "a" * 40):
            with self.subTest(revision=revision), self.assertRaises(routing.RoutingError):
                routing.prepare(self.root, revision, self.issues)
        with patch.object(routing.subprocess, "check_output", side_effect=OSError("fixture")):
            with self.assertRaisesRegex(routing.RoutingError, "source_unavailable"):
                routing.prepare(self.root, self.revision, self.issues)
        original = routing._source(self.root, self.revision)
        with patch.object(
            routing, "_source", side_effect=[original, original | {"working_tree_dirty": True}]
        ):
            with self.assertRaisesRegex(routing.RoutingError, "source_changed"):
                routing.prepare(self.root, self.revision, self.issues)

    def test_policy_inventory_bounds_and_descriptions_are_fixed(self):
        variants = [
            self.policy | {"mode": "apply"},
            self.policy | {"max_items": True},
            self.policy | {"extra": "ignored"},
            self.policy | {"routes": self.policy["routes"][:-1]},
            self.policy | {"repository_id": True},
        ]
        for key, value in (
            ("id", "unknown"),
            ("description", ""),
            ("examples", []),
            ("examples", [7]),
            ("extra", "untrusted"),
        ):
            policy = copy.deepcopy(self.policy)
            policy["routes"][0][key] = value
            variants.append(policy)
        for policy in variants:
            self.write(self.root / routing.POLICY_PATH, policy)
            with self.subTest(policy=policy), self.assertRaises(routing.RoutingError):
                self.prepared()
        self.write(self.root / routing.POLICY_PATH, self.policy)
        self.prepared()

    def test_strict_json_and_collection_bounds(self):
        for raw in (
            b"",
            b"{",
            b'{"duplicate": 1, "duplicate": 2}',
            b"NaN",
            b"\xff",
            b"x" * (routing.MAX_BYTES + 1),
        ):
            self.issues.write_bytes(raw)
            with self.subTest(raw=raw[:20]), self.assertRaises(routing.RoutingError):
                routing.prepare(self.root, self.revision, self.issues)
        for value in ({}, [None]):
            self.write(self.issues, value)
            with self.subTest(value=value), self.assertRaises(routing.RoutingError):
                routing.prepare(self.root, self.revision, self.issues)

    def test_indirect_paths_refused_without_disclosing_target(self):
        self.write(self.issues, [self.item()])
        linked = self.directory / "linked.json"
        linked.symlink_to(self.issues)
        with self.assertRaisesRegex(routing.RoutingError, "indirect_path"):
            routing.prepare(self.root, self.revision, linked)
        self.output.mkdir()
        (self.output / "cases.json").symlink_to(self.issues)
        with self.assertRaisesRegex(routing.RoutingError, "indirect_path"):
            routing._write(self.output, "cases.json", b"{}")

    def test_valid_candidate_is_advisory_and_not_a_measured_correct_answer(self):
        manifest, _ = self.prepared()
        observation = self.observed(manifest, [self.prediction(manifest["cases"][0])])
        self.assertEqual("advisory_candidate", observation["cases"][0]["status"])
        self.assertEqual(1, observation["counts"]["valid_candidates"])
        self.assertEqual(1, observation["counts"]["eligible_model"])
        self.assertFalse(observation["accuracy_evaluated"])
        self.assertFalse(observation["model_execution_verified"])
        self.assertFalse(observation["writes_performed"])
        self.assertFalse(observation["scientific_acceptance"])
        self.assertEqual([], observation["labels_applied"])
        self.assertEqual([], observation["status_transitions"])
        self.assertEqual("not_rechecked", observation["snapshot_freshness"])

    def test_missing_file_and_partial_predictions_preserve_denominators(self):
        manifest, _ = self.prepared([self.item(1), self.item(2)])
        observation = routing.report(self.cases_path, self.predictions_path)
        self.assertEqual(2, observation["counts"]["missing_predictions"])
        self.assertIsNone(observation["predictions_sha256"])
        observation = self.observed(manifest, [self.prediction(manifest["cases"][0])])
        self.assertEqual(1, observation["counts"]["missing_predictions"])
        self.assertEqual(1, observation["counts"]["valid_candidates"])
        self.assertEqual(2, observation["counts"]["eligible_model"])

    def test_failure_states_and_model_abstention_remain_separate(self):
        manifest, _ = self.prepared([self.item(index) for index in range(1, 5)])
        rows = [
            self.prediction(case, status=status)
            for case, status in zip(
                manifest["cases"][:3], ("unavailable", "invalid", "timeout"), strict=True
            )
        ]
        rows.append(self.prediction(manifest["cases"][3], route="other"))
        observation = self.observed(manifest, rows)
        self.assertEqual(3, observation["counts"]["failed_predictions"])
        self.assertEqual(1, observation["counts"]["model_abstentions"])
        self.assertEqual(0, observation["counts"]["valid_candidates"])

    def test_stale_manifest_policy_and_changed_text_are_rejected(self):
        manifest, _ = self.prepared()
        row = self.prediction(manifest["cases"][0])
        for key in ("cases_sha256", "policy_sha256"):
            envelope = self.envelope(manifest, [row])
            envelope[key] = "0" * 64
            self.write(self.predictions_path, envelope)
            observation = routing.report(self.cases_path, self.predictions_path)
            self.assertEqual("held_stale_predictions", observation["cases"][0]["status"])
            self.assertEqual(1, observation["counts"]["rejected_predictions"])
        row["input_sha256"] = "0" * 64
        observation = self.observed(manifest, [row])
        self.assertEqual("held_input_mismatch", observation["cases"][0]["status"])
        self.assertEqual(0, observation["counts"]["valid_candidates"])

    def test_duplicate_unknown_unbound_and_unrequested_predictions(self):
        manifest, _ = self.prepared([self.item(1), self.item(2, "README typo", "")])
        row = self.prediction(manifest["cases"][0])
        rows = [
            row,
            copy.deepcopy(row),
            row | {"case_id": "untrusted-literal-sentinel"},
            None,
            self.prediction(manifest["cases"][1]),
        ]
        observation = self.observed(manifest, rows)
        self.assertEqual("held_duplicate_prediction", observation["cases"][0]["status"])
        self.assertEqual("deterministic", observation["cases"][1]["status"])
        self.assertEqual(1, observation["counts"]["unknown_predictions"])
        self.assertEqual(1, observation["counts"]["malformed_unbound_predictions"])
        self.assertEqual(1, observation["counts"]["unexpected_predictions"])
        self.assertNotIn("untrusted-literal-sentinel", json.dumps(observation))

    def test_invalid_prediction_rows_do_not_echo_model_text(self):
        manifest, _ = self.prepared()
        row = self.prediction(manifest["cases"][0])
        variants = [
            row | {"status": []},
            row | {"status": "unsupported"},
            row | {"route": "untrusted-literal-sentinel"},
            row | {"route": []},
            row | {"explanation": "untrusted-literal-sentinel"},
            row | {"input_sha256": None},
        ]
        for candidate in variants:
            with self.subTest(candidate=candidate):
                observation = self.observed(manifest, [candidate])
                self.assertEqual(1, observation["counts"]["rejected_predictions"])
                self.assertEqual(0, observation["counts"]["valid_candidates"])
                self.assertNotIn("untrusted-literal-sentinel", routing.render_markdown(observation))

    def test_invalid_prediction_envelopes_stay_invalid(self):
        manifest, _ = self.prepared()
        envelope = self.envelope(manifest, [])
        variants = [
            None,
            {},
            envelope | {"schema_version": True},
            envelope | {"predictions": [None] * 101},
            envelope | {"unexpected": "untrusted-literal-sentinel"},
        ]
        for value in variants:
            self.write(self.predictions_path, value)
            with self.subTest(value=value):
                observation = routing.report(self.cases_path, self.predictions_path)
                self.assertEqual("held_invalid_predictions", observation["cases"][0]["status"])
                self.assertEqual(1, observation["counts"]["invalid_prediction_envelopes"])
        self.predictions_path.write_bytes(b'{"schema_version":1,"schema_version":1}')
        observation = routing.report(self.cases_path, self.predictions_path)
        self.assertEqual(1, observation["counts"]["rejected_predictions"])

    def test_manifest_rejects_forged_labels_eligibility_sources_and_counts(self):
        manifest, _ = self.prepared()
        variants = [
            manifest | {"schema_version": True},
            manifest | {"repository": "foreign/repo"},
            manifest | {"source": {}},
            manifest | {"input_count": 2},
            manifest | {"collection_status": "complete"},
            manifest | {"cases": []},
        ]
        for key, value in (
            ("case_id", "untrusted-literal-sentinel"),
            ("case_id", "issue-" + str(2**63)),
            ("eligible_model", False),
            ("deterministic_labels", ["Amazon Q development agent"]),
            ("deterministic_labels", [[]]),
            ("deterministic_labels", ["area:t00", "area:t00"]),
            ("rule_basis", []),
            ("updated_at", "invalid"),
        ):
            changed = copy.deepcopy(manifest)
            changed["cases"][0][key] = value
            variants.append(changed)
        doubled = copy.deepcopy(manifest)
        doubled["cases"].append(copy.deepcopy(doubled["cases"][0]))
        doubled["input_count"] = 2
        variants.append(doubled)
        for candidate in variants:
            with self.subTest(candidate=candidate), self.assertRaises(routing.RoutingError):
                routing._manifest(candidate)

    def test_prepare_and_report_cli_never_print_or_publish_prose(self):
        sentinel = "untrusted-literal-sentinel"
        self.write(self.issues, [self.item(title=sentinel, body=sentinel)])
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = routing.main(
                [
                    "prepare",
                    "--root",
                    str(self.root),
                    "--source-revision",
                    self.revision,
                    "--issues",
                    str(self.issues),
                    "--output-dir",
                    str(self.output),
                ]
            )
        self.assertEqual(0, result)
        self.assertEqual("", stdout.getvalue() + stderr.getvalue())
        manifest = json.loads((self.output / "cases.json").read_text())
        requests = json.loads((self.output / "requests.json").read_text())
        self.assertNotIn(sentinel, json.dumps(manifest))
        self.assertIn(sentinel, requests["cases"][0]["text"])
        self.write(
            self.predictions_path, self.envelope(manifest, [self.prediction(manifest["cases"][0])])
        )
        receipt = self.directory / "receipt"
        self.assertEqual(
            0,
            routing.main(
                [
                    "report",
                    "--cases",
                    str(self.output / "cases.json"),
                    "--predictions",
                    str(self.predictions_path),
                    "--output-dir",
                    str(receipt),
                ]
            ),
        )
        self.assertNotIn(sentinel, (receipt / "routing-observation.json").read_text())
        self.assertNotIn(sentinel, (receipt / "routing-observation.md").read_text())

    def test_cli_failure_still_writes_controlled_missing_prediction_receipt(self):
        self.prepared()
        self.assertEqual(
            1,
            routing.main(
                [
                    "report",
                    "--cases",
                    str(self.cases_path),
                    "--predictions",
                    str(self.predictions_path),
                    "--output-dir",
                    str(self.output),
                ]
            ),
        )
        receipt = json.loads((self.output / "routing-observation.json").read_text())
        self.assertEqual(1, receipt["counts"]["missing_predictions"])
        self.assertTrue((self.output / "routing-observation.md").exists())

    def test_cli_errors_are_fixed_and_ephemeral_requests_cannot_enter_checkout(self):
        self.write(self.issues, [self.item()])
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = routing.main(
                [
                    "prepare",
                    "--root",
                    str(self.root),
                    "--source-revision",
                    self.revision,
                    "--issues",
                    str(self.issues),
                    "--output-dir",
                    str(self.root / "untrusted-sentinel"),
                ]
            )
        self.assertEqual(1, result)
        self.assertNotIn("untrusted-sentinel", stderr.getvalue())
        self.assertFalse((self.root / "untrusted-sentinel").exists())
        with patch.object(routing, "_load", side_effect=OSError("untrusted-sentinel")):
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                result = routing.main(
                    [
                        "report",
                        "--cases",
                        str(self.cases_path),
                        "--predictions",
                        str(self.predictions_path),
                        "--output-dir",
                        str(self.output),
                    ]
                )
        self.assertEqual(1, result)
        self.assertNotIn("untrusted-sentinel", stderr.getvalue())

    def test_module_entry_point_with_no_eligible_cases(self):
        manifest, _ = self.prepared([self.item(1, "README typo", "")])
        self.write(self.predictions_path, self.envelope(manifest, []))
        arguments = [
            routing.__file__,
            "report",
            "--cases",
            str(self.cases_path),
            "--predictions",
            str(self.predictions_path),
            "--output-dir",
            str(self.output),
        ]
        with patch.object(sys, "argv", arguments), self.assertRaises(SystemExit) as exited:
            runpy.run_path(routing.__file__, run_name="__main__")
        self.assertEqual(0, exited.exception.code)


if __name__ == "__main__":
    unittest.main()
