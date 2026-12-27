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
        self.reference_path = self.directory / "reference.json"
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

    def test_pinned_token_limit_counts_holds_and_binds_every_case(self):
        models = self.root / "conductor/triage-models.json"
        self.write(models, {})
        self.write(
            self.issues,
            [
                self.item(1, body="First proposal."),
                self.item(2, body="Second proposal."),
                self.item(3, title="README correction"),
                self.item(4, body="x" * 5000),
                self.item(5, state="closed"),
            ],
        )
        budget = {
            "tokenizer_sha256": "a" * 64,
            "model_manifest_sha256": hashlib.sha256(models.read_bytes()).hexdigest(),
            "max_tokens": 512,
        }
        with patch.object(routing.model, "token_counter") as counter:
            # Count only complete unresolved inputs, never closed or already-held inputs.
            calls = []

            def count(text):
                calls.append(text)
                return 512 if "First" in text else 513

            counter.return_value = (budget, count)
            rc = routing.main(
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
                    "--token-cache",
                    str(self.directory / "cache"),
                ]
            )
        self.assertEqual(0, rc)
        self.assertEqual(2, len(calls))
        manifest = json.loads((self.output / "cases.json").read_bytes())
        requests = json.loads((self.output / "requests.json").read_bytes())
        self.assertEqual(
            [512, 513, None, None], [c["original_token_count"] for c in manifest["cases"]]
        )
        self.assertEqual(["issue-1"], [c["case_id"] for c in requests["cases"]])
        self.assertEqual(routing.digest(manifest), requests["cases_sha256"])
        self.assertNotIn("Second", json.dumps([manifest, requests]))
        self.write(self.cases_path, manifest)
        obs = self.observed(manifest, [self.prediction(manifest["cases"][0])])
        self.assertEqual(obs["token_budget"], budget)
        self.assertEqual(2, obs["counts"]["input_holds"])
        self.assertEqual(4, obs["counts"]["total_cases"])
        self.assertEqual(1, obs["counts"]["eligible_model"])
        self.assertEqual("held_token_budget", obs["cases"][1]["status"])
        self.assertFalse(obs["model_execution_verified"])
        self.assertEqual(
            1,
            self.observed(manifest, [self.prediction(manifest["cases"][1])])["counts"][
                "unexpected_predictions"
            ],
        )
        for field, value in (
            ("max_tokens", 513),
            ("tokenizer_sha256", "invalid"),
            ("model_manifest_sha256", None),
        ):
            with self.assertRaisesRegex(routing.RoutingError, "invalid_token_budget"):
                routing._manifest({**manifest, "token_budget": {**budget, field: value}})
        for index, value in [(0, None), (1, False), (2, 10), (3, 0), (1, 512), (0, 513)]:
            bad = copy.deepcopy(manifest)
            bad["cases"][index]["original_token_count"] = value
            with self.assertRaises(routing.RoutingError):
                routing._manifest(bad)

    def test_measurement_binding_rejects_inconsistent_files_or_truncated_predictions(self):
        models = self.root / "conductor/triage-models.json"
        models.write_bytes(
            (
                Path(routing.__file__).resolve().parents[1] / "conductor/triage-models.json"
            ).read_bytes()
        )
        policy = json.loads(models.read_bytes())["models"][0]
        budget = {
            "max_tokens": 512,
            "model_manifest_sha256": hashlib.sha256(models.read_bytes()).hexdigest(),
            "tokenizer_sha256": next(
                row["sha256"] for row in policy["files"] if row["path"] == "tokenizer.json"
            ),
        }
        self.write(self.issues, [self.item(), self.item(2, body="Oversize")])
        with patch.object(
            routing.model,
            "token_counter",
            return_value=(budget, lambda text: 513 if "Oversize" in text else 7),
        ):
            manifest, requests = routing.prepare(
                self.root, self.revision, self.issues, token_cache=self.directory / "cache"
            )
        self.write(self.cases_path, manifest)
        inputs = self.directory / "requests.json"
        self.write(inputs, requests)

        class Fake:
            def embed(self, text):
                descriptions = routing.model._policy(self_policy)
                index = next((i for i, ref in enumerate(descriptions.values()) if text == ref), 0)
                return routing.model.Embedding(
                    tuple(float(i == index) for i in range(routing.model.DIMENSIONS)), 7, False
                )

        self_policy = self.policy
        _, receipt = routing.model.run(
            inputs,
            self.root / routing.POLICY_PATH,
            models,
            self.predictions_path,
            self.directory / "cache",
            factory=lambda *_: Fake(),
        )
        result_path = self.predictions_path.with_suffix(".receipt.json")

        def execute(folder):
            return routing.main(
                [
                    "report",
                    "--cases",
                    str(self.cases_path),
                    "--predictions",
                    str(self.predictions_path),
                    "--model-receipt",
                    str(result_path),
                    "--requests",
                    str(inputs),
                    "--output-dir",
                    str(folder),
                ]
            )

        self.assertEqual(0, execute(self.output))
        obs = json.loads((self.output / "routing-observation.json").read_bytes())
        self.assertFalse(obs["model_execution_verified"])
        self.assertEqual(
            hashlib.sha256(result_path.read_bytes()).hexdigest(),
            obs["consistent_model_receipt_sha256"],
        )
        for change in (
            {"models_sha256": "b" * 64},
            {"model_files": []},
            {"cases_sha256": "b" * 64},
            {"requests_sha256": "c" * 64},
            {"cases": [{**receipt["cases"][0], "token_count": 8}]},
            {"cases": [{**receipt["cases"][0], "truncated": True}]},
        ):
            with self.subTest(changed=list(change)):
                self.write(result_path, {**receipt, **change})
                with self.assertRaises(routing.RoutingError):
                    routing.check_model_receipt(obs, result_path, inputs)
        failed = self.directory / "failed"
        with redirect_stderr(io.StringIO()):
            self.assertEqual(1, execute(failed))
        rejected = json.loads((failed / "routing-observation.json").read_bytes())
        self.assertIsNone(rejected["consistent_model_receipt_sha256"])
        self.assertEqual(2, rejected["counts"]["total_cases"])

    def test_token_budget_failure_never_releases_an_unmeasured_request(self):
        self.write(self.issues, [self.item()])
        self.write(self.root / "conductor/triage-models.json", {})

        def fail(*args):
            raise RuntimeError("private issue text")

        def prepare():
            return routing.prepare(
                self.root, self.revision, self.issues, token_cache=self.directory / "cache"
            )

        with patch.object(routing.model, "token_counter", side_effect=fail):
            with self.assertRaisesRegex(routing.RoutingError, "^tokenizer_preflight_unavailable$"):
                prepare()
        with patch.object(
            routing.model, "token_counter", return_value=({"model_manifest_sha256": "b" * 64}, fail)
        ):
            with self.assertRaisesRegex(routing.RoutingError, "^tokenizer_preflight_failed$"):
                prepare()
        with patch.object(
            routing.model,
            "token_counter",
            return_value=({"model_manifest_sha256": "b" * 64}, lambda _: 512),
        ):
            with self.assertRaisesRegex(routing.RoutingError, "^tokenizer_source_changed$"):
                prepare()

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

    def reference(self, manifest):
        return {
            "schema_version": 1,
            "repository": routing.REPOSITORY,
            "repository_id": routing.REPOSITORY_ID,
            "scope": "current_open_issue_pr_snapshot",
            "cases_sha256": routing.digest(manifest),
            "policy_sha256": manifest["policy_sha256"],
            "frozen_at": "2026-12-18T00:00:00Z",
            "temporal_cutoffs": {
                "development_end": "2026-12-12T23:59:59Z",
                "calibration_end": "2026-12-15T23:59:59Z",
            },
            "provenance": {
                "annotation_method": "synthetic_control",
                "independent_review_claimed": False,
                "human_review_claimed": False,
                "candidate_predictions_seen": False,
                "baseline_code_seen": True,
                "implementation_participation": True,
            },
            "records": [
                {
                    **{
                        key: case[key]
                        for key in (
                            "case_id",
                            "input_sha256",
                            "source_input_sha256",
                            "updated_at",
                        )
                    },
                    "family_id": f"family-{case['case_id']}",
                    "split": (
                        "development"
                        if case["updated_at"] <= "2026-12-12T23:59:59Z"
                        else "calibration"
                        if case["updated_at"] <= "2026-12-15T23:59:59Z"
                        else "held_out"
                    ),
                    "annotation_status": "adjudicated",
                    "expected_route": "documentation",
                }
                for case in manifest["cases"]
            ],
        }

    def evaluated(self, manifest, rows, reference=None):
        self.write(self.predictions_path, self.envelope(manifest, rows))
        self.write(self.reference_path, reference or self.reference(manifest))
        return routing.evaluate(self.cases_path, self.predictions_path, self.reference_path)

    def test_reference_comparison_separates_rules_residuals_and_whole_cohort(self):
        items = [
            self.item(1, "README correction", "", updated_at="2026-12-10T00:00:00Z"),
            self.item(2, updated_at="2026-12-12T00:00:00Z"),
            self.item(3, updated_at="2026-12-14T00:00:00Z"),
            self.item(4, updated_at="2026-12-16T00:00:00Z"),
            self.item(5),
            self.item(6),
        ]
        manifest, _ = self.prepared(items)
        reference = self.reference(manifest)
        expected = (
            "documentation",
            "scientific_method_review",
            "documentation",
            "other",
            "source_provenance_review",
            None,
        )
        for row, route in zip(reference["records"], expected, strict=True):
            row["expected_route"] = route
            row["annotation_status"] = "unresolved" if route is None else "adjudicated"
        reference["records"][1]["family_id"] = reference["records"][0]["family_id"]
        rows = [
            self.prediction(manifest["cases"][1], "scientific_method_review"),
            self.prediction(manifest["cases"][2], status="timeout"),
            self.prediction(manifest["cases"][3], "other"),
            self.prediction(manifest["cases"][4], "documentation"),
            self.prediction(manifest["cases"][5], "scientific_method_review"),
        ]
        result = self.evaluated(manifest, rows, reference)
        overall = result["overall"]
        self.assertEqual(5, overall["family_count"])
        self.assertEqual(6, overall["rules_all"]["eligible_count"])
        self.assertEqual(5, overall["model_residual"]["eligible_count"])
        self.assertEqual(2, overall["rules_all"]["reference_agreement"]["numerator"])
        combined = overall["combined_all"]
        self.assertEqual(5, combined["adjudicated_count"])
        self.assertEqual(1, combined["unresolved_count"])
        self.assertEqual(1, combined["missing_count"])
        self.assertEqual(1, combined["abstained_count"])
        self.assertEqual(4, combined["suggested_count"])
        self.assertEqual(
            {"numerator": 3, "denominator": 6, "rate": 0.5}, combined["cohort_agreement"]
        )
        self.assertEqual(3 / 5, combined["reference_agreement"]["rate"])
        self.assertEqual(0.5, combined["per_route"]["documentation"]["precision"]["rate"])
        self.assertEqual(0.5, combined["per_route"]["documentation"]["recall"]["rate"])
        self.assertEqual(
            1,
            combined["per_route"]["scientific_method_review"]["unresolved_reference_predictions"],
        )
        self.assertEqual(1, combined["confusion"]["documentation"]["missing"])
        self.assertEqual(1, combined["confusion"]["source_provenance_review"]["documentation"])
        self.assertEqual(
            {"improved": 1, "regressed": 0, "unchanged": 4, "unresolved": 1},
            overall["paired_reference_agreement"],
        )
        self.assertEqual(
            [2, 1, 3],
            [
                result["by_split"][split]["rules_all"]["eligible_count"]
                for split in routing.REFERENCE_SPLITS
            ],
        )
        self.assertEqual(
            hashlib.sha256(self.reference_path.read_bytes()).hexdigest(),
            result["reference_sha256"],
        )
        self.assertEqual(routing.digest(manifest), result["cases_sha256"])

    def test_declared_review_and_held_out_membership_do_not_verify_independence(self):
        manifest, _ = self.prepared()
        reference = self.reference(manifest)
        reference["provenance"] = {
            "annotation_method": "mixed_review",
            "independent_review_claimed": True,
            "human_review_claimed": True,
            "candidate_predictions_seen": False,
            "baseline_code_seen": False,
            "implementation_participation": False,
        }
        result = self.evaluated(manifest, [self.prediction(manifest["cases"][0])], reference)
        self.assertTrue(result["declared_provenance"]["human_review_claimed"])
        self.assertTrue(result["reference_comparison_performed"])
        for key in (
            "independence_verified",
            "reference_freeze_verified",
            "held_out_performance_verified",
            "model_execution_verified",
            "resources_evaluated",
            "label_activation_authorized",
            "writes_performed",
            "scientific_acceptance",
            "closed_items_evaluated",
        ):
            self.assertIs(False, result[key], key)
        self.assertEqual("not_established", result["qualification_status"])
        self.assertEqual([], result["labels_applied"])
        self.assertEqual([], result["status_transitions"])
        self.assertEqual("snapshot_updated_at_not_original_triage_time", result["temporal_basis"])

    def test_reference_rejects_stale_identity_unknown_fields_and_wrong_types(self):
        manifest, _ = self.prepared()
        reference = self.reference(manifest)
        observation = self.observed(manifest, [])
        for key, value in (
            ("schema_version", True),
            ("repository", "foreign/repository"),
            ("repository_id", True),
            ("scope", "historical_replay"),
            ("cases_sha256", "0" * 64),
            ("policy_sha256", "0" * 64),
            ("extra", "untrusted-literal-sentinel"),
            ("frozen_at", "yesterday"),
        ):
            with self.subTest(key=key), self.assertRaises(routing.RoutingError):
                routing._reference(reference | {key: value}, observation)
        for key, value in (
            ("input_sha256", "0" * 64),
            ("source_input_sha256", "0" * 64),
            ("updated_at", "2026-12-17T00:00:01Z"),
            ("case_id", "issue-999"),
            ("case_id", []),
            ("annotation_status", "approved"),
            ("annotation_status", []),
            ("expected_route", "execute_workflow"),
            ("expected_route", []),
            ("expected_route", None),
            ("family_id", "prose with spaces"),
            ("family_id", []),
            ("split", "development"),
            ("note", "untrusted-literal-sentinel"),
        ):
            changed = copy.deepcopy(reference)
            changed["records"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(routing.RoutingError):
                routing._reference(changed, observation)
        changed = copy.deepcopy(reference)
        changed["records"][0]["annotation_status"] = "unresolved"
        with self.assertRaisesRegex(routing.RoutingError, "invalid_reference_annotation"):
            routing._reference(changed, observation)

    def test_reference_requires_every_case_once_and_a_nonempty_cohort(self):
        manifest, _ = self.prepared([self.item(1), self.item(2)])
        reference = self.reference(manifest)
        observation = self.observed(manifest, [])
        for rows in (
            [],
            reference["records"][:1],
            reference["records"] + [reference["records"][0]],
            [reference["records"][0], reference["records"][0]],
        ):
            with self.subTest(rows=rows), self.assertRaises(routing.RoutingError):
                routing._reference(reference | {"records": rows}, observation)
        empty, _ = self.prepared([])
        with self.assertRaisesRegex(routing.RoutingError, "reference_case_count_mismatch"):
            self.evaluated(empty, [])

    def test_reference_rejects_family_leakage_and_misordered_temporal_boundaries(self):
        manifest, _ = self.prepared(
            [
                self.item(1, updated_at="2026-12-12T23:59:59Z"),
                self.item(2, updated_at="2026-12-15T23:59:59Z"),
                self.item(3),
            ]
        )
        reference = self.reference(manifest)
        observation = self.observed(manifest, [])
        self.assertEqual(
            ["development", "calibration", "held_out"],
            [row["split"] for row in reference["records"]],
        )
        routing._reference(reference, observation)
        changed = copy.deepcopy(reference)
        changed["records"][1]["family_id"] = changed["records"][0]["family_id"]
        with self.assertRaisesRegex(routing.RoutingError, "reference_family_crosses_split"):
            routing._reference(changed, observation)
        for cutoffs in (
            {},
            {"development_end": "2026-12-16T00:00:00Z", "calibration_end": "2026-12-15T00:00:00Z"},
            {"development_end": "2026-12-15T00:00:00Z", "calibration_end": "2026-12-15T00:00:00Z"},
            {"development_end": "2026-12-12T00:00:00Z", "calibration_end": "2026-12-19T00:00:00Z"},
        ):
            with self.subTest(cutoffs=cutoffs), self.assertRaises(routing.RoutingError):
                routing._reference(reference | {"temporal_cutoffs": cutoffs}, observation)
        with self.assertRaisesRegex(routing.RoutingError, "invalid_reference_split"):
            routing._reference(reference | {"frozen_at": "2026-12-16T00:00:00Z"}, observation)

    def test_reference_provenance_is_typed_and_exposed_predictions_are_not_held_out(self):
        manifest, _ = self.prepared()
        reference = self.reference(manifest)
        observation = self.observed(manifest, [])
        for changes in (
            {"annotation_method": "unknown"},
            {"annotation_method": []},
            {"human_review_claimed": 1},
            {"extra": "untrusted-literal-sentinel"},
            {"candidate_predictions_seen": True},
        ):
            changed = copy.deepcopy(reference)
            changed["provenance"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(routing.RoutingError):
                routing._reference(changed, observation)
        development, _ = self.prepared([self.item(updated_at="2026-12-10T00:00:00Z")])
        exposed = self.reference(development)
        exposed["provenance"]["candidate_predictions_seen"] = True
        result = self.evaluated(development, [], exposed)
        self.assertTrue(result["declared_provenance"]["candidate_predictions_seen"])
        self.assertFalse(result["held_out_performance_verified"])

    def test_reference_metrics_retain_all_abstention_missing_and_unresolved_cases(self):
        manifest, _ = self.prepared([self.item(index) for index in range(1, 4)])
        reference = self.reference(manifest)
        reference["records"][1]["expected_route"] = "other"
        reference["records"][2].update(annotation_status="unresolved", expected_route=None)
        result = self.evaluated(
            manifest,
            [self.prediction(case, "other") for case in manifest["cases"]],
            reference,
        )
        model = result["overall"]["model_residual"]
        self.assertEqual(3, model["abstained_count"])
        self.assertEqual(0, model["suggested_count"])
        self.assertEqual(
            {"numerator": 1, "denominator": 3, "rate": 1 / 3}, model["cohort_agreement"]
        )
        self.assertEqual(2, model["reference_agreement"]["denominator"])
        self.assertIsNone(model["per_route"]["documentation"]["precision"]["rate"])
        self.assertEqual(0.0, model["per_route"]["documentation"]["recall"]["rate"])
        self.assertIsNone(model["per_route"]["ci_diagnostics"]["recall"]["rate"])
        missing = self.evaluated(manifest, [], reference)
        self.assertEqual(3, missing["overall"]["model_residual"]["missing_count"])
        self.assertEqual(3, missing["observation_counts"]["missing_predictions"])
        self.assertEqual(
            {"improved": 0, "regressed": 1, "unchanged": 1, "unresolved": 1},
            missing["overall"]["paired_reference_agreement"],
        )
        self.assertEqual(0.0, missing["overall"]["combined_all"]["cohort_agreement"]["rate"])

    def test_reference_empty_residual_and_splits_do_not_invent_defined_rates(self):
        manifest, _ = self.prepared([self.item(title="README correction", body="")])
        result = self.evaluated(manifest, [])
        self.assertEqual(1, result["overall"]["combined_all"]["reference_agreement"]["numerator"])
        self.assertEqual(0, result["overall"]["model_residual"]["eligible_count"])
        self.assertIsNone(result["overall"]["model_residual"]["reference_agreement"]["rate"])
        self.assertEqual(0, result["by_split"]["development"]["family_count"])
        calibration = result["by_split"]["calibration"]["rules_all"]
        self.assertIsNone(calibration["cohort_agreement"]["rate"])

    def test_evaluate_cli_writes_controlled_reports_and_retains_prediction_failure(self):
        sentinel = "untrusted-literal-sentinel"
        manifest, requests = self.prepared([self.item(title=sentinel, body=sentinel)])
        self.write(self.reference_path, self.reference(manifest))
        arguments = [
            "evaluate",
            "--cases",
            str(self.cases_path),
            "--predictions",
            str(self.predictions_path),
            "--reference",
            str(self.reference_path),
            "--output-dir",
            str(self.output),
        ]
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(1, routing.main(arguments))
        self.assertEqual("", stdout.getvalue() + stderr.getvalue())
        self.assertEqual(1, len(requests["cases"]))
        self.write(
            self.predictions_path,
            self.envelope(manifest, [self.prediction(manifest["cases"][0])]),
        )
        self.assertEqual(0, routing.main(arguments))
        for filename in ("routing-evaluation.json", "routing-evaluation.md"):
            self.assertNotIn(sentinel, (self.output / filename).read_text())
        self.assertNotIn(sentinel, stdout.getvalue() + stderr.getvalue())
        result = json.loads((self.output / "routing-evaluation.json").read_text())
        self.assertFalse(result["independence_verified"])
        self.reference_path.write_text('{"records": [], "records": []}')
        with redirect_stderr(stderr):
            self.assertEqual(1, routing.main(arguments))
        self.assertNotIn(sentinel, stderr.getvalue())

    def evaluation_arguments(self, inputs=None, output=None):
        paths = inputs or {
            "cases": self.cases_path,
            "predictions": self.predictions_path,
            "reference": self.reference_path,
        }
        arguments = ["evaluate", "--output-dir", str(output or self.output)]
        for name in ("cases", "predictions", "reference"):
            arguments.extend([f"--{name}", str(paths[name])])
        return arguments

    def test_evaluation_refuses_each_input_output_alias_without_partial_writes(self):
        manifest, _ = self.prepared()
        self.evaluated(manifest, [self.prediction(manifest["cases"][0])])
        original = {
            "cases": self.cases_path,
            "predictions": self.predictions_path,
            "reference": self.reference_path,
        }
        expected = {name: path.read_bytes() for name, path in original.items()}
        filenames = ("routing-evaluation.json", "routing-evaluation.md")
        for kind in ("same_path", "hardlink", "symlink"):
            for name in original:
                for filename in filenames:
                    with self.subTest(kind=kind, input=name, target=filename):
                        output = self.directory / f"{kind}-{name}-{filename}"
                        output.mkdir()
                        target = output / filename
                        inputs = dict(original)
                        if kind == "same_path":
                            target.write_bytes(expected[name])
                            inputs[name] = target
                        elif kind == "hardlink":
                            target.hardlink_to(original[name])
                        else:
                            target.symlink_to(original[name])
                        stderr = io.StringIO()
                        with redirect_stderr(stderr):
                            self.assertEqual(
                                1, routing.main(self.evaluation_arguments(inputs, output))
                            )
                        self.assertEqual(
                            "Routing observation unavailable: invalid or inaccessible input.\n",
                            stderr.getvalue(),
                        )
                        self.assertEqual(expected[name], target.read_bytes())
                        for key, path in inputs.items():
                            self.assertEqual(expected[key], path.read_bytes())
                        other = filenames[1] if filename == filenames[0] else filenames[0]
                        self.assertFalse((output / other).exists())
        for name, path in original.items():
            self.assertEqual(expected[name], path.read_bytes())

    def test_evaluation_refuses_mutually_aliased_outputs_and_samefile_errors(self):
        manifest, _ = self.prepared()
        self.evaluated(manifest, [self.prediction(manifest["cases"][0])])
        inputs = (self.cases_path, self.predictions_path, self.reference_path)
        expected = [path.read_bytes() for path in inputs]
        self.output.mkdir()
        json_target = self.output / "routing-evaluation.json"
        markdown_target = self.output / "routing-evaluation.md"
        json_target.write_bytes(b"unchanged prior output\n")
        markdown_target.hardlink_to(json_target)
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(1, routing.main(self.evaluation_arguments()))
        self.assertEqual(b"unchanged prior output\n", json_target.read_bytes())
        self.assertEqual(b"unchanged prior output\n", markdown_target.read_bytes())
        fresh = self.directory / "fresh-output"
        with (
            patch.object(Path, "samefile", side_effect=OSError("untrusted-literal-sentinel")),
            redirect_stderr(stderr),
        ):
            self.assertEqual(1, routing.main(self.evaluation_arguments(output=fresh)))
        self.assertFalse(fresh.exists())
        self.assertNotIn("untrusted-literal-sentinel", stderr.getvalue())
        self.assertEqual(expected, [path.read_bytes() for path in inputs])

    def test_evaluation_refuses_input_aliases_before_parsing_or_writing(self):
        manifest, _ = self.prepared()
        self.evaluated(manifest, [self.prediction(manifest["cases"][0])])
        paths = [self.cases_path, self.predictions_path, self.reference_path]
        for index, left in enumerate(paths):
            for right in paths[index + 1 :]:
                alias = self.directory / f"alias-{left.name}-{right.name}"
                alias.hardlink_to(left)
                inputs = [alias if path == right else path for path in paths]
                with self.assertRaisesRegex(routing.RoutingError, "aliased_evaluation_paths"):
                    routing._evaluation_output_preflight(*inputs, self.output)
                self.assertEqual(left.read_bytes(), alias.read_bytes())
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
