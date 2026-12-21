"""Contract, provenance and no-authority checks for the optional title adapter."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import triage_gliner as subject

SENTINEL = "PRIVATE_SENTINEL"
TIMESTAMP = "2026-12-16T21:00:00Z"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=True) + "\n", encoding="utf-8")


def contract_fixture():
    assets = [
        {"path": name, "size_bytes": 1, "git_blob_sha1": "a" * 40}
        for name in sorted(subject.ASSET_PATHS)
    ]
    for asset in assets:
        if asset["path"] == "model.safetensors":
            asset["sha256"] = "b" * 64
    return {
        "schema_version": 1,
        "repository": subject.observer.REPOSITORY,
        "repository_id": subject.observer.REPOSITORY_ID,
        "mode": "shadow_only",
        "model": {
            "id": "fastino/gliner2.5-small-v1",
            "revision": "d" * 40,
            "license": "Apache-2.0",
            "runtime_version": "2.2.0",
            "assets": assets,
        },
        "label_descriptions": dict.fromkeys(subject.observer.ALLOWED_LABELS, "Description"),
        "entity_types": dict.fromkeys(subject.ENTITY_TYPES, "Description"),
        "thresholds": {"label": 0.8, "entity": 0.5},
        "max_title_bytes": 4096,
        "max_cases": 100,
        "max_len": 4096,
    }


def asset_fixture(_model_dir, contract):
    return [
        {**asset, "sha256": asset.get("sha256", "c" * 64)} for asset in contract["model"]["assets"]
    ]


def predictor_fixture(titles, _model_dir, contract):
    predictions = []
    for index, title in enumerate(titles):
        entities = []
        if "Réplay" in title:
            start = title.index("Réplay")
            entities = [
                {
                    "type": "software_tool",
                    "start": start,
                    "end": start + len("Réplay"),
                    "score": 0.9,
                    "text_sha256": sha("Réplay"),
                }
            ]
        predictions.append(
            {
                "index": index,
                "labels": [{"label": label, "score": 0.9} for label in subject.baseline(title)],
                "entities": entities,
            }
        )
    return {
        "predictions": predictions,
        "runtime": {
            "model_load_seconds": 0.1,
            "inference_seconds": 0.2,
            "max_rss_kib": 100,
            "python_version": "3.12.16",
            "runtime_version": contract["model"]["runtime_version"],
            "device": "cpu",
            "case_count": len(titles),
        },
    }


class TriageGlinerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.root = self.directory / "source"
        self.root.mkdir()
        self.contract = contract_fixture()
        write_json(self.root / subject.CONTRACT_PATH, self.contract)
        write_json(
            self.root / subject.observer.POLICY_PATH,
            {
                "schema_version": 1,
                "repository": subject.observer.REPOSITORY,
                "repository_id": subject.observer.REPOSITORY_ID,
                "mode": "observe_only",
                "allowed_labels": sorted(subject.observer.ALLOWED_LABELS),
                "known_bot_logins": ["dependabot[bot]"],
            },
        )
        self.issues = self.directory / "issues.json"
        self.reference = self.directory / "reference.json"
        titles = [
            f"T02 test Réplay 🧪 {SENTINEL}",
            f"Unclassified {SENTINEL}",
            f"T01-T07 unresolved {SENTINEL}",
        ]
        self.rows = [
            {
                "number": number,
                "id": number + 100,
                "state": "closed",
                "title": title,
                "repository_url": subject.observer.API_REPOSITORY,
                "url": f"{subject.observer.API_REPOSITORY}/issues/{number}",
                "html_url": f"{subject.observer.WEB_REPOSITORY}/pull/{number}",
                "pull_request": {},
                "updated_at": TIMESTAMP,
                "body": SENTINEL,
            }
            for number, title in enumerate(titles, start=1)
        ]
        write_json(self.issues, self.rows)
        records = [
            {
                "number": row["number"],
                "id": row["id"],
                "state": row["state"],
                "item_type": "pull_request",
                "url": row["html_url"],
                "updated_at": TIMESTAMP,
                "title_sha256": sha(row["title"]),
                "group_id": "WP-FIXTURE" if index == 0 else "family-fixture",
                "expected_labels": ["area:t02", "kind:qualification"] if index == 0 else [],
                "status": ("annotated", "abstain", "needs_adjudication")[index],
                "rationale_codes": ["explicit_title_evidence"],
            }
            for index, row in enumerate(self.rows)
        ]
        self.reference_value = {
            "schema_version": 1,
            "repository": subject.observer.REPOSITORY,
            "repository_id": subject.observer.REPOSITORY_ID,
            "scope": "public_issue_pr_title_only",
            "held_out_validation": False,
            "human_review_performed": False,
            "model_inference_performed": False,
            "annotation_provenance": {
                "agent_passes": 2,
                "independent_agent_passes": 1,
                "root_adjudication": "completed_with_one_unresolved_case",
                "baseline_code_seen": True,
                "candidate_predictions_seen": False,
                "source_bodies_used": False,
                "root_candidate_predictions_seen": False,
                "root_reviewed_titles_and_proposals": True,
                "root_independent_of_implementation": False,
            },
            "records": records,
        }
        write_json(self.reference, self.reference_value)
        self.git("init", "-q")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        self.model_dir = self.directory / "model"
        self.model_dir.mkdir()

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], cwd=self.root, text=True, stderr=subprocess.PIPE, timeout=30
        ).strip()

    def report(self, **kwargs):
        options = {
            "predictor": predictor_fixture,
            "asset_verifier": asset_fixture,
            "reference_path": self.reference,
        }
        options.update(kwargs)
        return subject.run(self.root, self.issues, self.model_dir, **options)

    def cases(self):
        return subject.load_cases(self.issues, self.contract)[0]

    def payload(self):
        return predictor_fixture(
            [row["title"] for row in self.cases()], self.model_dir, self.contract
        )

    def test_projection_metrics_and_authority_are_explicit(self):
        original = self.issues.read_bytes()
        report = self.report()
        self.assertEqual(report["input_case_count"], 3)
        self.assertEqual(report["closed_historical_case_count"], 3)
        self.assertEqual(report["execution_kind"], "injected_test_callables")
        self.assertFalse(report["model_inference_performed"])
        self.assertEqual(report["predictor_invocations"], 1)
        self.assertEqual(report["snapshot_completeness"], "unverified")
        self.assertEqual(report["collection_status"], "supplied_count_below_cap")
        evaluation = report["evaluation"]
        self.assertEqual(evaluation["scored_case_count"], 2)
        self.assertEqual(evaluation["excluded_needs_adjudication_numbers"], [3])
        self.assertEqual(evaluation["reference_abstention_count"], 1)
        self.assertEqual(evaluation["group_count"], 2)
        self.assertEqual(evaluation["baseline"]["exact_match_count"], 2)
        self.assertEqual(evaluation["model"]["exact_match_count"], 2)
        self.assertFalse(evaluation["held_out_validation"])
        for name in (
            "writes_performed",
            "automatic_label_admission",
            "automation_eligibility_evaluated",
            "scientific_acceptance",
            "promotes_scientific_milestone",
        ):
            self.assertIs(report[name], False)
        self.assertEqual(report["labels_applied"], [])
        self.assertEqual(report["status_transitions"], [])
        self.assertEqual(self.issues.read_bytes(), original)
        self.assertNotIn(SENTINEL, json.dumps(report))
        self.assertNotIn(SENTINEL, subject.render_markdown(report))
        self.assertEqual(report["predictions"][0]["entities"][0]["text_sha256"], sha("Réplay"))
        self.assertEqual(
            set(report["input_digests"]),
            {
                "contract_sha256",
                "policy_sha256",
                "issues_sha256",
                "reference_sha256",
                "adapter_sha256",
                "observer_sha256",
            },
        )

    def test_observe_and_empty_input_never_claim_validation(self):
        report = self.report(reference_path=None)
        self.assertIsNone(report["evaluation"])
        self.assertEqual(report["mode"], "shadow_observe")
        self.assertNotIn("Development reference", subject.render_markdown(report))
        write_json(self.issues, [])
        predictor = mock.Mock(side_effect=AssertionError("must not call"))
        empty = self.report(reference_path=None, predictor=predictor)
        predictor.assert_not_called()
        self.assertIsNone(empty["runtime"])
        self.assertFalse(empty["model_inference_performed"])
        self.assertEqual(empty["predictor_invocations"], 0)
        self.assertEqual(empty["predictions"], [])

    def test_cap_and_unresolved_denominators_are_not_hidden(self):
        self.contract["max_cases"] = 3
        write_json(self.root / subject.CONTRACT_PATH, self.contract)
        self.assertEqual(self.report()["collection_status"], "at_cap_completeness_unknown")
        for row in self.reference_value["records"]:
            row["status"] = "needs_adjudication"
            row["expected_labels"] = []
        write_json(self.reference, self.reference_value)
        evaluation = self.report()["evaluation"]
        self.assertEqual(evaluation["scored_case_count"], 0)
        self.assertEqual(evaluation["excluded_needs_adjudication_numbers"], [1, 2, 3])
        self.assertIsNone(evaluation["model"]["micro"]["f1"])

    def test_contract_rejects_authority_drift_and_unbounded_values(self):
        mutations = [
            lambda c: c.update(mode="write"),
            lambda c: c.update(extra=True),
            lambda c: c.update(schema_version=True),
            lambda c: c.update(repository="foreign/repository"),
            lambda c: c.update(repository_id=True),
            lambda c: c.update(max_cases=101),
            lambda c: c.update(max_len=True),
            lambda c: c.update(max_title_bytes=0),
            lambda c: c["label_descriptions"].update({"automerge": "yes"}),
            lambda c: c["label_descriptions"].pop("area:t00"),
            lambda c: c["entity_types"].update({"control": "yes"}),
            lambda c: c["entity_types"].update({"software_tool": ""}),
            lambda c: c["thresholds"].update(label=True),
            lambda c: c["thresholds"].update(extra=0.2),
            lambda c: c["model"].update(id="other/model"),
            lambda c: c["model"].update(revision="main"),
            lambda c: c["model"].update(license="other"),
            lambda c: c["model"].update(runtime_version="latest"),
            lambda c: c["model"].update(extra=True),
            lambda c: c["model"]["assets"].pop(),
            lambda c: c["model"]["assets"][0].update(path="../config.json"),
            lambda c: c["model"]["assets"][0].update(size_bytes=True),
            lambda c: c["model"]["assets"][0].update(git_blob_sha1="x"),
            lambda c: c["model"]["assets"][0].update(sha256="x"),
            lambda c: c["model"]["assets"][0].update(extra=True),
            lambda c: c["model"]["assets"].append(copy.deepcopy(c["model"]["assets"][0])),
            lambda c: c["model"]["assets"].__setitem__(1, copy.deepcopy(c["model"]["assets"][0])),
        ]
        for index, mutation in enumerate(mutations):
            with self.subTest(index=index):
                contract = copy.deepcopy(self.contract)
                mutation(contract)
                write_json(self.root / subject.CONTRACT_PATH, contract)
                with self.assertRaises(subject.TriageError):
                    subject.load_contract(self.root)
        write_json(self.root / subject.CONTRACT_PATH, self.contract)
        write_json(self.root / subject.observer.POLICY_PATH, {})
        with self.assertRaises(subject.TriageError):
            subject.load_contract(self.root)

    def test_json_input_rejects_duplicates_nonfinite_size_and_symlinks(self):
        invalid = [
            b'{"a": 1, "a": 2}',
            b"NaN",
            b"Infinity",
            b"[",
            b"\xff",
            b" " * (subject.observer.MAX_INPUT_BYTES + 1),
        ]
        for raw in invalid:
            with self.subTest(raw_size=len(raw)):
                self.issues.write_bytes(raw)
                with self.assertRaises(subject.TriageError):
                    subject._read(self.issues)
        link = self.directory / "linked.json"
        link.symlink_to(self.issues)
        with self.assertRaises(subject.TriageError):
            subject._read(link)
        with self.assertRaises(subject.TriageError):
            subject._read(self.directory / "missing.json")

    def test_case_identity_title_limits_and_historical_state(self):
        mutations = [
            {"number": True},
            {"id": 0},
            {"repository_url": "foreign"},
            {"url": "foreign"},
            {"html_url": "foreign"},
            {"title": None},
            {"title": "é" * 2049},
            {"title": "\ud800"},
            {"state": "pending"},
            {"state": {}},
            {"pull_request": True},
            {"updated_at": None},
            {"updated_at": "yesterday"},
            {"updated_at": "2026-13-01T00:00:00Z"},
        ]
        for mutation in mutations:
            with self.subTest(fields=list(mutation)):
                rows = copy.deepcopy(self.rows)
                rows[0].update(mutation)
                write_json(self.issues, rows)
                with self.assertRaises(subject.TriageError):
                    self.cases()
        for rows in (None, [None], self.rows * 34, self.rows + [self.rows[0]]):
            write_json(self.issues, rows)
            with self.assertRaises(subject.TriageError):
                self.cases()
        rows = copy.deepcopy(self.rows)
        rows[1]["id"] = rows[0]["id"]
        write_json(self.issues, rows)
        with self.assertRaises(subject.TriageError):
            self.cases()
        issue = copy.deepcopy(self.rows[0])
        issue.pop("pull_request")
        issue.pop("html_url")
        issue["state"] = "open"
        issue["updated_at"] = "2026-12-16T21:00:00.123Z"
        write_json(self.issues, [issue])
        self.assertEqual(self.cases()[0]["item_type"], "issue")
        self.assertEqual(self.cases()[0]["state"], "open")

    def test_reference_requires_completed_adjudication_and_exact_snapshot_binding(self):
        mutations = [
            lambda r: r.update(held_out_validation=True),
            lambda r: r.update(model_inference_performed=True),
            lambda r: r.update(human_review_performed=True),
            lambda r: r["annotation_provenance"].update(candidate_predictions_seen=True),
            lambda r: r["annotation_provenance"].update(root_candidate_predictions_seen=True),
            lambda r: r["annotation_provenance"].update(root_adjudication="pending"),
            lambda r: r["annotation_provenance"].update(agent_passes=1),
            lambda r: r["records"].pop(),
            lambda r: r["records"][0].update(updated_at="2026-12-16T22:00:00Z"),
            lambda r: r["records"][0].update(title_sha256="f" * 64),
            lambda r: r["records"][0].update(state="open"),
            lambda r: r["records"][0].update(number=99),
            lambda r: r["records"][0].update(extra=SENTINEL),
            lambda r: r["records"][0].update(status="approved"),
            lambda r: r["records"][0].update(status="abstain"),
            lambda r: r["records"][0].update(expected_labels=["automerge"]),
            lambda r: r["records"][0].update(expected_labels=["area:t02", "area:t02"]),
            lambda r: r["records"][0].update(expected_labels="area:t02"),
            lambda r: r["records"][0].update(group_id="../unsafe"),
            lambda r: r["records"][0].update(rationale_codes=["source prose!"]),
            lambda r: r["records"][0].update(rationale_codes=[]),
            lambda r: r["records"].__setitem__(1, copy.deepcopy(r["records"][0])),
        ]
        cases = self.cases()
        for index, mutation in enumerate(mutations):
            with self.subTest(index=index):
                reference = copy.deepcopy(self.reference_value)
                mutation(reference)
                write_json(self.reference, reference)
                with self.assertRaises(subject.TriageError):
                    subject.load_reference(self.reference, cases)

    def test_numbers_reject_booleans_nonfinite_and_overflow(self):
        for value in (True, "0.5", None, -0.1, 1.1, float("nan"), float("inf"), 10**400):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(subject.TriageError):
                    subject._score(value)
        self.assertEqual(subject._score(0), 0)
        self.assertEqual(subject._score(1.0), 1.0)

    def test_later_metadata_preserves_frozen_title_reference_and_records_the_advance(self):
        frozen_reference = self.reference.read_bytes()
        self.rows[0]["updated_at"] = "2026-12-16T22:00:00Z"
        write_json(self.issues, self.rows)
        report = self.report()
        self.assertEqual(
            report["evaluation"]["snapshot_metadata_advances"],
            [
                {
                    "number": 1,
                    "reference_updated_at": TIMESTAMP,
                    "snapshot_updated_at": "2026-12-16T22:00:00Z",
                }
            ],
        )
        self.assertEqual(self.reference.read_bytes(), frozen_reference)
        self.assertEqual(report["evaluation"]["scored_case_count"], 2)
        self.assertEqual(report["snapshot_freshness"], "unverified")
        self.rows[0]["updated_at"] = "2026-12-16T21:00:00.000Z"
        write_json(self.issues, self.rows)
        self.assertEqual(self.report()["evaluation"]["snapshot_metadata_advances"], [])

    def test_metadata_advances_cannot_admit_older_or_changed_title_cases(self):
        mutations = [
            {"updated_at": "2026-12-16T20:59:59Z"},
            {"updated_at": "2026-12-16T22:00:00Z", "title": "Changed title"},
            {"updated_at": "2026-12-16T22:00:00Z", "id": 999},
            {"updated_at": "2026-12-16T22:00:00Z", "state": "open"},
        ]
        for mutation in mutations:
            rows = copy.deepcopy(self.rows)
            rows[0].update(mutation)
            write_json(self.issues, rows)
            with self.subTest(fields=list(mutation)), self.assertRaises(subject.TriageError):
                subject.load_reference(self.reference, self.cases())

    def test_prediction_structure_and_label_vocabulary_fail_closed(self):
        mutations = [
            lambda p: p.update(writes_performed=True),
            lambda p: p["predictions"].pop(),
            lambda p: p["predictions"][0].update(index=True),
            lambda p: p["predictions"][0].update(index=3),
            lambda p: p["predictions"][1].update(index=0),
            lambda p: p["predictions"][0].update(text=SENTINEL),
            lambda p: p["predictions"][0]["labels"][0].update(label="automerge"),
            lambda p: p["predictions"][0]["labels"][0].update(text=SENTINEL),
            lambda p: p["predictions"][0]["labels"][0].update(score=float("inf")),
            lambda p: p["predictions"][0]["labels"].append(
                copy.deepcopy(p["predictions"][0]["labels"][0])
            ),
            lambda p: p["predictions"][0].update(labels=[{"label": "area:t00", "score": 1}] * 18),
        ]
        for index, mutation in enumerate(mutations):
            with self.subTest(index=index):
                payload = self.payload()
                mutation(payload)
                with self.assertRaises(subject.TriageError):
                    subject.validate_predictions(payload, self.cases(), self.contract)
        with self.assertRaises(subject.TriageError):
            subject.validate_predictions(None, self.cases(), self.contract)

    def test_unicode_spans_are_bound_to_original_codepoint_offsets(self):
        payload = self.payload()
        row = payload["predictions"][0]
        self.assertEqual(row["entities"][0]["text_sha256"], sha("Réplay"))
        predictions, _ = subject.validate_predictions(payload, self.cases(), self.contract)
        self.assertEqual(
            predictions[0]["entities"][0]["start"], self.rows[0]["title"].index("Réplay")
        )
        changes = [
            {"type": "control"},
            {"start": -1},
            {"start": True},
            {"end": 0},
            {"end": 10000},
            {"text_sha256": "a" * 64},
            {"text": SENTINEL},
            {"score": False},
        ]
        for change in changes:
            with self.subTest(fields=list(change)):
                payload = self.payload()
                payload["predictions"][0]["entities"][0].update(change)
                with self.assertRaises(subject.TriageError):
                    subject.validate_predictions(payload, self.cases(), self.contract)
        payload = self.payload()
        payload["predictions"][0]["entities"] *= 2
        with self.assertRaises(subject.TriageError):
            subject.validate_predictions(payload, self.cases(), self.contract)
        payload["predictions"][0]["entities"] *= 65
        with self.assertRaises(subject.TriageError):
            subject.validate_predictions(payload, self.cases(), self.contract)
        payload = self.payload()
        payload["predictions"][0]["entities"][0]["score"] = 0.49
        payload["predictions"][0]["labels"][0]["score"] = 0.79
        predictions, _ = subject.validate_predictions(payload, self.cases(), self.contract)
        self.assertEqual(predictions[0]["entities"], [])
        self.assertNotIn(
            payload["predictions"][0]["labels"][0]["label"], predictions[0]["suggested_labels"]
        )

    def test_complete_score_vector_keeps_the_original_suggestion_threshold(self):
        labels = sorted(self.contract["label_descriptions"])
        scores = dict.fromkeys(labels, 0.0)
        scores.update({labels[0]: 0.79, labels[1]: 0.8, labels[2]: 1.0})
        payload = self.payload()
        payload["predictions"][0]["labels"] = [
            {"label": label, "score": scores[label]} for label in reversed(labels)
        ]
        predictions, _ = subject.validate_predictions(payload, self.cases(), self.contract)
        self.assertEqual(
            predictions[0]["label_scores"],
            [{"label": label, "score": scores[label]} for label in labels],
        )
        self.assertEqual(predictions[0]["suggested_labels"], labels[1:3])
        self.assertEqual(self.contract["thresholds"]["label"], 0.8)
        self.assertNotIn(self.rows[0]["title"], json.dumps(predictions))
        self.assertNotIn("Réplay", json.dumps(predictions))

    def test_runtime_metadata_and_asset_receipts_are_bounded(self):
        changes = [
            {"device": "cuda"},
            {"python_version": "3.15.2"},
            {"case_count": True},
            {"case_count": 2},
            {"runtime_version": "3.0.0"},
            {"inference_seconds": float("inf")},
            {"model_load_seconds": -1},
            {"max_rss_kib": 0},
            {"max_rss_kib": 100 * 1024 * 1024},
            {"message": SENTINEL},
        ]
        for change in changes:
            payload = self.payload()
            payload["runtime"].update(change)
            with self.subTest(fields=list(change)), self.assertRaises(subject.TriageError):
                subject.validate_predictions(payload, self.cases(), self.contract)
        receipts = asset_fixture(self.model_dir, self.contract)
        self.assertEqual(len(subject.validate_assets(receipts, self.contract)), 5)
        changes = [
            {"path": "../config.json"},
            {"size_bytes": True},
            {"size_bytes": 2},
            {"sha256": "not-a-hash"},
            {"git_blob_sha1": "b" * 40},
            {"text": SENTINEL},
        ]
        for change in changes:
            rows = copy.deepcopy(receipts)
            rows[0].update(change)
            with self.subTest(fields=list(change)), self.assertRaises(subject.TriageError):
                subject.validate_assets(rows, self.contract)
        for rows in (receipts[:-1], receipts + [receipts[0]], [receipts[0]] * 5):
            with self.assertRaises(subject.TriageError):
                subject.validate_assets(rows, self.contract)
        rows = copy.deepcopy(receipts)
        for row in rows:
            if row["path"] == "model.safetensors":
                row["sha256"] = "f" * 64
        with self.assertRaises(subject.TriageError):
            subject.validate_assets(rows, self.contract)
        rows = copy.deepcopy(receipts)
        for row in rows:
            if row["path"] == "model.safetensors":
                row["git_blob_sha1"] = "f" * 40
        with self.assertRaises(subject.TriageError):
            subject.validate_assets(rows, self.contract)

    def test_metric_denominators_preserve_true_abstentions_and_errors(self):
        result = subject.metrics([[], []], [[], []])
        self.assertEqual(result["abstained_count"], 2)
        self.assertEqual(result["exact_match_count"], 2)
        self.assertIsNone(result["micro"]["precision"])
        self.assertIsNone(result["micro"]["recall"])
        self.assertIsNone(result["micro"]["f1"])
        self.assertIsNone(result["macro"]["f1"])
        result = subject.metrics([["area:t00"], []], [["area:t01"], ["area:t00"]])
        self.assertEqual(result["micro"]["tp"], 0)
        self.assertEqual(result["micro"]["fp"], 1)
        self.assertEqual(result["micro"]["fn"], 2)
        self.assertEqual(result["micro"]["f1"], 0.0)
        self.assertEqual(result["per_label"]["area:t00"]["support"], 1)
        self.assertEqual(result["macro"]["f1_defined_labels"], 2)
        with self.assertRaises(subject.TriageError):
            subject.metrics([[]], [])

    def test_inputs_and_assets_must_remain_bound_during_inference(self):
        for target in (self.issues, self.reference, self.root / subject.CONTRACT_PATH):
            original = target.read_bytes()

            def mutate_input(titles, model_dir, contract, target=target, original=original):
                result = predictor_fixture(titles, model_dir, contract)
                target.write_bytes(original + b" ")
                return result

            with self.subTest(target=target.name), self.assertRaises(subject.TriageError):
                self.report(predictor=mutate_input)
            target.write_bytes(original)
        receipts = asset_fixture(self.model_dir, self.contract)
        changed = copy.deepcopy(receipts)
        changed[0]["sha256"] = "d" * 64
        verifier = mock.Mock(side_effect=[receipts, changed])
        with self.assertRaises(subject.TriageError):
            self.report(asset_verifier=verifier)

    def test_source_digests_refuse_missing_and_oversized_files(self):
        missing = self.directory / "missing.py"
        with self.assertRaises(subject.TriageError):
            subject._file_digest(missing)
        missing.write_bytes(b"x" * (subject.observer.MAX_INPUT_BYTES + 1))
        with self.assertRaises(subject.TriageError):
            subject._file_digest(missing)
        link = self.directory / "source-link"
        link.symlink_to(missing)
        with self.assertRaises(subject.observer.ObservationError):
            subject._file_digest(link)

    def test_default_worker_binds_runtime_source_and_lock(self):
        scripts = self.root / "scripts"
        scripts.mkdir()
        adapter_path = scripts / "triage_gliner.py"
        observer_path = scripts / "triage_observer.py"
        runtime_path = self.root / subject.RUNTIME_PATH
        lock_path = self.root / subject.RUNTIME_LOCK
        for path in (adapter_path, observer_path, runtime_path, lock_path):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n", encoding="utf-8")
        runtime_module = types.ModuleType("triage_gliner_runtime")
        runtime_module.__file__ = str(runtime_path)
        runtime_module.predict = predictor_fixture
        runtime_module.verify_assets = asset_fixture
        with (
            mock.patch.object(subject, "__file__", str(adapter_path)),
            mock.patch.object(subject.observer, "__file__", str(observer_path)),
            mock.patch.dict(sys.modules, {"triage_gliner_runtime": runtime_module}),
        ):
            report = subject.run(self.root, self.issues, self.model_dir)
            self.assertEqual(report["execution_kind"], "pinned_runtime")
            self.assertEqual(report["input_digests"]["runtime_source_sha256"], sha("fixture\n"))
            self.assertEqual(report["input_digests"]["runtime_lock_sha256"], sha("fixture\n"))
            for path in (runtime_path, lock_path):

                def mutate_source(titles, model_dir, contract, path=path):
                    result = predictor_fixture(titles, model_dir, contract)
                    path.write_text("changed\n", encoding="utf-8")
                    return result

                runtime_module.predict = mutate_source
                with self.subTest(path=path.name), self.assertRaises(subject.TriageError):
                    subject.run(self.root, self.issues, self.model_dir)
                path.write_text("fixture\n", encoding="utf-8")
            runtime_module.predict = predictor_fixture
            runtime_module.__file__ = str(self.directory / "elsewhere.py")
            with self.assertRaises(subject.TriageError):
                subject.run(self.root, self.issues, self.model_dir)
            runtime_module.__file__ = str(runtime_path)
            partial = subject.run(
                self.root, self.issues, self.model_dir, predictor=predictor_fixture
            )
            self.assertEqual(partial["execution_kind"], "injected_test_callables")
            self.assertFalse(partial["model_inference_performed"])
        with self.assertRaises(subject.TriageError):
            subject.run(self.root, self.issues, self.model_dir)

    def test_output_refuses_checkout_overwrite_and_symlink(self):
        report = subject.evaluate(
            self.root,
            self.issues,
            self.reference,
            self.model_dir,
            predictor=predictor_fixture,
            asset_verifier=asset_fixture,
        )
        output = self.directory / "reports"
        subject.write_report(report, output, self.root)
        self.assertEqual(json.loads((output / "triage-gliner.json").read_text()), report)
        self.assertNotIn(SENTINEL, (output / "triage-gliner.md").read_text())
        with self.assertRaises(subject.TriageError):
            subject.write_report(report, output, self.root)
        with self.assertRaises(subject.TriageError):
            subject.write_report(report, self.root / "reports", self.root)
        link = self.directory / "report-link"
        link.symlink_to(output, target_is_directory=True)
        with self.assertRaises(subject.observer.ObservationError):
            subject.write_report(report, link, self.root)
        dangling = self.directory / "dangling-output"
        dangling.mkdir()
        (dangling / "triage-gliner.json").symlink_to(self.directory / "absent.json")
        with self.assertRaises(subject.TriageError):
            subject.write_report(report, dangling, self.root)

    def test_cli_sanitizes_failures_and_dispatches_both_modes(self):
        args = [
            "observe",
            "--root",
            str(self.root),
            "--issues",
            str(self.issues),
            "--model-dir",
            str(self.model_dir),
            "--output-dir",
            str(self.directory / "reports"),
        ]
        for failure in (
            subject.TriageError(SENTINEL),
            ValueError(SENTINEL),
            TimeoutError(SENTINEL),
        ):
            stderr = io.StringIO()
            with (
                mock.patch.object(subject, "run", side_effect=failure),
                contextlib.redirect_stderr(stderr),
            ):
                self.assertEqual(subject.main(args), 1)
            self.assertNotIn(SENTINEL, stderr.getvalue())
            self.assertNotIn("Traceback", stderr.getvalue())
        report = self.report()
        for command in ("observe", "evaluate"):
            command_args = [command, *args[1:]]
            if command == "evaluate":
                command_args.extend(["--reference", str(self.reference)])
            with (
                mock.patch.object(subject, "run", return_value=report) as run,
                mock.patch.object(subject, "write_report") as write,
            ):
                self.assertEqual(subject.main(command_args), 0)
                self.assertEqual(
                    run.call_args.kwargs["reference_path"],
                    self.reference if command == "evaluate" else None,
                )
                write.assert_called_once()

    def test_import_does_not_require_optional_machine_learning_runtime(self):
        scripts = str(Path(subject.__file__).resolve().parent)
        code = (
            "import sys; "
            f"sys.path.insert(0, {scripts!r}); "
            "import triage_gliner; "
            "assert 'torch' not in sys.modules; "
            "assert 'gliner2' not in sys.modules; "
            "assert 'triage_gliner_runtime' not in sys.modules"
        )
        subprocess.run(
            [sys.executable, "-I", "-c", code], check=True, capture_output=True, timeout=30
        )


if __name__ == "__main__":
    unittest.main()
