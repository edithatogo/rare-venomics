"""Synthetic contract controls; no real annotation, model execution or calibration."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import advisory_reference_evaluation as evaluation  # noqa: E402
import advisory_triage as triage  # noqa: E402

Record = dict[str, Any]


def source(number: int, day: int) -> Record:
    return {
        "url": f"https://github.com/example/project/issues/{number}",
        "updated_at": f"2026-01-{day:02d}T12:00:00Z",
        "observed_at": "2026-01-04T00:00:00Z",
    }


def judgment(status: str, *relevant: str) -> Record:
    return {"status": status, "relevant_ids": list(relevant)}


def method(
    identifier: str,
    request: Record | None,
    ordering: str = "lexical",
    receipt: Record | None = None,
    reason: str | None = None,
) -> Record:
    return {
        "id": identifier,
        "ordering": ordering,
        "request": request,
        "score_receipt": receipt,
        "unavailable_reason": reason,
    }


class AdvisoryReferenceEvaluationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        packages = self.root / "conductor/work-packages"
        packages.mkdir(parents=True)
        (packages / "WP-LOCAL-01.json").write_text(
            json.dumps(
                {
                    "id": "WP-LOCAL-01",
                    "status": "active",
                    "objective": "runner repair",
                    "acceptance": ["Review runner evidence"],
                }
            ),
            encoding="utf-8",
        )
        self.catalogue: Record = {
            "schema_version": 1,
            "candidates": [
                {
                    "id": identifier,
                    "kind": kind,
                    "title": text,
                    "text": text,
                    "labels": [],
                }
                for identifier, kind, text in (
                    ("label:alpha", "label", "runner"),
                    ("label:beta", "label", "documentation"),
                    ("label:gamma", "label", "moon"),
                    ("precedent:repair", "precedent", "runner repair"),
                )
            ],
        }
        self.snapshot: Record = {
            "schema_version": 1,
            "items": [
                {
                    "id": f"case:{number}",
                    "kind": "issue",
                    "title": text,
                    "current_text": text,
                    "source": source(number, number),
                }
                for number, text in enumerate(("runner", "documentation", "quasar"), 1)
            ],
        }
        self.request = triage.prepare(self.snapshot, self.root, self.catalogue, top_k=2)
        self.inventory: Record = {
            "schema_version": 1,
            "catalogue": self.catalogue,
            "package_sources": self.request["package_sources"],
        }
        self.receipt: Record = {
            "schema_version": 1,
            "request_sha256": self.request["request_sha256"],
            "model_id": "synthetic/contract-control",
            "model_revision": "a" * 40,
            "backend": "synthetic-not-executed",
            "metadata": {"model_executed": False},
            "scores": [
                {
                    "item_id": row["id"],
                    "candidate_id": candidate["id"],
                    "score": 10.0 if candidate["id"] == "label:beta" else 0.0,
                }
                for row in self.request["items"]
                for candidate in row["candidates"]
            ],
        }
        self.methods = [
            method("lexical", self.request),
            method("reranked", self.request, "model", self.receipt),
        ]
        self.reference = self.make_reference(self.request)

    def make_reference(self, request: Record) -> Record:
        return {
            "schema_version": 1,
            "scope": "advisory_snapshot_reference",
            "input_sha256": request["input_sha256"],
            "inventory_sha256": triage.json_sha256(self.inventory),
            "protocol_sha256": "b" * 64,
            "frozen_at": "2026-01-04T00:00:00Z",
            "temporal_cutoffs": {
                "development_end": "2026-01-01T23:59:59Z",
                "calibration_end": "2026-01-02T23:59:59Z",
            },
            "provenance": {
                "annotation_method": "synthetic_control",
                **dict.fromkeys(evaluation.PROVENANCE_FLAGS, False),
            },
            "records": [
                {
                    "item_id": item["id"],
                    "case_sha256": evaluation.case_digest(item),
                    "family_id": f"family:{index}",
                    "split": evaluation.SPLITS[min(index, 2)],
                    "judgments": {
                        "label": (
                            judgment("positive", "label:beta", "label:gamma")
                            if index == 0
                            else judgment("none" if index == 1 else "unresolved")
                        ),
                        "package": judgment("unresolved"),
                        "precedent": judgment("none"),
                    },
                }
                for index, item in enumerate(request["items"])
            ],
        }

    def run_evaluation(self, **changes: Any) -> Record:
        values = {
            "reference": self.reference,
            "inventory": self.inventory,
            "methods": self.methods,
            "top_k": 1,
            **changes,
        }
        return evaluation.evaluate(**values)

    def bundle(self) -> Record:
        return {
            "schema_version": 1,
            "reference": self.reference,
            "inventory": self.inventory,
            "methods": self.methods,
            "top_k": 1,
        }

    def test_retrieval_miss_remains_separate_from_ordering_gain(self) -> None:
        result = self.run_evaluation()
        labels = result["overall"]["kinds"]["label"]
        self.assertEqual((labels["positive_cases"], labels["none_cases"]), (1, 1))
        before, after = labels["methods"]["lexical"], labels["methods"]["reranked"]
        self.assertEqual(before["mean_shortlist_recall"], 0.5)
        self.assertEqual(after["mean_shortlist_recall"], 0.5)
        self.assertEqual((before["top1_hits"], after["top1_hits"]), (0, 1))
        self.assertEqual((before["mrr"], after["mrr"]), (0.5, 1.0))
        self.assertEqual((before["mean_recall_at_k"], after["mean_recall_at_k"]), (0.0, 0.5))
        self.assertEqual(labels["paired"]["reranked"]["improved"], 1)
        self.assertEqual(labels["paired"]["reranked"]["unresolved"], 1)
        self.assertEqual(after["none_nonempty_rankings"], 1)
        self.assertEqual(
            result["cases"][0]["methods"]["reranked"]["label"]["relevant_ranks"],
            {"label:beta": 1, "label:gamma": None},
        )
        for split in evaluation.SPLITS:
            self.assertEqual(result["by_split"][split]["case_count"], 1)
        self.assertNotIn("runner", json.dumps(result))
        digest = result.pop("evaluation_sha256")
        self.assertEqual(digest, triage.json_sha256(result))

    def test_macro_means_keep_unequal_relevance_set_sizes(self) -> None:
        reference = copy.deepcopy(self.reference)
        reference["records"][1]["judgments"]["label"] = judgment("positive", "label:alpha")
        labels = self.run_evaluation(reference=reference)["overall"]["kinds"]["label"]
        before, after = labels["methods"]["lexical"], labels["methods"]["reranked"]
        self.assertEqual(labels["positive_cases"], 2)
        self.assertEqual((before["mrr"], after["mrr"]), (0.5, 0.75))
        self.assertEqual(
            (before["mean_shortlist_recall"], after["mean_shortlist_recall"]), (0.75, 0.75)
        )
        self.assertEqual(after["mean_recall_at_k"], 0.25)

    def test_repeated_source_aliases_cannot_cross_declared_families(self) -> None:
        for alias in (
            "https://github.com/example/project/issues/1#later",
            "https://github.com/example/project/pull/1",
            "https://github.com/EXAMPLE/PROJECT/issues/1",
        ):
            snapshot = copy.deepcopy(self.snapshot)
            snapshot["items"][1]["source"]["url"] = alias
            request = triage.prepare(snapshot, self.root, self.catalogue, top_k=2)
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                self.run_evaluation(
                    reference=self.make_reference(request), methods=[method("base", request)]
                )
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["items"][1]["source"] = source(1, 1)
        request = triage.prepare(snapshot, self.root, self.catalogue, top_k=2)
        reference = self.make_reference(request)
        reference["records"][1].update(family_id="family:0", split="development")
        result = self.run_evaluation(reference=reference, methods=[method("base", request)])
        self.assertEqual(result["overall"]["family_count"], 2)
        self.assertEqual(result["by_split"]["development"]["case_count"], 2)
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["items"][1]["kind"] = "workflow_failure"
        snapshot["items"][1]["source"]["url"] = "https://github.com/example/project/actions/runs/1"
        request = triage.prepare(snapshot, self.root, self.catalogue, top_k=2)
        result = self.run_evaluation(
            reference=self.make_reference(request), methods=[method("base", request)]
        )
        self.assertEqual(result["overall"]["family_count"], 3)

    def test_unshortlisted_inventory_payload_is_validated_after_rebinding(self) -> None:
        mutations = [
            lambda c: c.pop("title"),
            lambda c: c.pop("text"),
            lambda c: c.update(title=" " * 501),
            lambda c: c.update(text="x" * 16001),
            lambda c: c.update(labels=["approved"]),
            lambda c: c.update(labels="kind:documentation"),
            lambda c: c.update(labels=["kind:documentation"] * 17),
            lambda c: c.update(paths=["../elsewhere"]),
            lambda c: c.update(paths=["/absolute"]),
            lambda c: c.update(paths=["a\\b"]),
            lambda c: c.update(paths=["a:b"]),
            lambda c: c.update(paths=["a\nb"]),
            lambda c: c.update(references=["same", "same"]),
        ]
        for index, mutate in enumerate(mutations):
            inventory = copy.deepcopy(self.inventory)
            mutate(inventory["catalogue"]["candidates"][2])
            request = copy.deepcopy(self.request)
            request["catalogue_sha256"] = triage.json_sha256(inventory["catalogue"])
            request["request_sha256"] = triage.request_digest(request)
            reference = self.make_reference(request)
            reference["inventory_sha256"] = triage.json_sha256(inventory)
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.run_evaluation(
                    inventory=inventory, reference=reference, methods=[method("base", request)]
                )

        inventory = copy.deepcopy(self.inventory)
        inventory["catalogue"]["candidates"][2].update(
            labels=["dependencies", "kind:documentation"], paths=["docs/"], references=["T00"]
        )
        request = copy.deepcopy(self.request)
        request["catalogue_sha256"] = triage.json_sha256(inventory["catalogue"])
        request["request_sha256"] = triage.request_digest(request)
        reference = self.make_reference(request)
        reference["inventory_sha256"] = triage.json_sha256(inventory)
        result = self.run_evaluation(
            inventory=inventory, reference=reference, methods=[method("base", request)]
        )
        self.assertEqual(result["inventory_sha256"], triage.json_sha256(inventory))

    def test_package_payloads_are_consistent_across_methods_and_cases(self) -> None:
        changes = {
            "title": "different title",
            "text": "different description",
            "labels": ["kind:documentation"],
            "paths": ["scripts/elsewhere.py"],
            "references": ["T00"],
            "package_status": "received",
        }
        for field, value in changes.items():
            request = copy.deepcopy(self.request)
            package = next(
                candidate
                for candidate in request["items"][0]["candidates"]
                if candidate["kind"] == "package"
            )
            package[field] = value
            request["request_sha256"] = triage.request_digest(request)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_evaluation(methods=[self.methods[0], method("changed", request)])

    def test_resealed_method_cannot_change_deterministic_candidate_evidence(self) -> None:
        for field, value in (("lexical_score", 0.25), ("rule_matches", ["path"])):
            request = copy.deepcopy(self.request)
            request["items"][0]["candidates"][0][field] = value
            request["request_sha256"] = triage.request_digest(request)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_evaluation(methods=[self.methods[0], method("changed", request)])

    def test_unavailable_methods_and_scores_are_not_empty_predictions(self) -> None:
        methods = [
            *self.methods,
            method("failed", None, reason="The hosted command did not produce a request"),
            method("missing-scores", self.request, "model", reason="Inference failed"),
        ]
        result = self.run_evaluation(methods=methods)
        labels = result["overall"]["kinds"]["label"]
        failed = labels["methods"]["failed"]
        self.assertEqual((failed["missing_rankings"], failed["missing_shortlists"]), (3, 3))
        self.assertEqual((failed["none_empty_rankings"], failed["none_missing_rankings"]), (0, 1))
        self.assertEqual(labels["paired"]["failed"]["missing"], 2)
        self.assertEqual(failed["mrr"], 0.0)
        missing = result["cases"][0]["methods"]["missing-scores"]["label"]
        self.assertEqual(missing["shortlist_recall"], 0.5)
        self.assertIsNone(missing["ranking"])
        self.assertIsNone(missing["hit_at_1"])
        self.assertIsNone(missing["relevant_ranks"])
        absent_precedent = result["cases"][1]["methods"]["missing-scores"]["precedent"]
        self.assertEqual(absent_precedent["status"], "empty_shortlist")
        self.assertEqual(absent_precedent["ranking"], [])

    def test_regression_and_unresolved_comparisons_are_visible(self) -> None:
        result = self.run_evaluation(methods=list(reversed(self.methods)))
        paired = result["overall"]["kinds"]["label"]["paired"]["lexical"]
        self.assertEqual(
            (paired["regressed"], paired["unchanged"], paired["unresolved"]), (1, 1, 1)
        )
        self.assertEqual(result["baseline_method"], "reranked")
        packages = result["overall"]["kinds"]["package"]
        self.assertEqual(packages["unresolved_cases"], 3)
        self.assertIsNone(packages["methods"]["lexical"]["mrr"])

    def test_empty_cohort_and_no_model_required_preserve_null_support(self) -> None:
        request = triage.prepare(
            {"schema_version": 1, "items": []}, self.root, self.catalogue, top_k=2
        )
        result = self.run_evaluation(
            reference=self.make_reference(request),
            methods=[method("lexical", request), method("model", request, "model")],
        )
        self.assertEqual(result["overall"]["case_count"], 0)
        self.assertEqual(result["overall"]["family_count"], 0)
        for kind in triage.KINDS:
            self.assertIsNone(result["overall"]["kinds"][kind]["methods"]["model"]["mrr"])

    def test_deterministic_only_case_does_not_become_model_execution(self) -> None:
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["items"] = [snapshot["items"][0]]
        snapshot["items"][0]["actor_login"] = "renovate[bot]"
        request = triage.prepare(snapshot, self.root, self.catalogue)
        reference = self.make_reference(request)
        reference["records"][0]["judgments"] = {kind: judgment("none") for kind in triage.KINDS}
        result = self.run_evaluation(
            reference=reference,
            methods=[method("lexical", request), method("model", request, "model")],
        )
        labels = result["overall"]["kinds"]["label"]["methods"]["model"]
        self.assertEqual((labels["deterministic_only"], labels["none_empty_rankings"]), (1, 1))
        self.assertEqual(
            result["cases"][0]["methods"]["model"]["label"]["status"], "deterministic_only"
        )
        self.assertFalse(result["model_execution_verified"])

    def test_empty_inventory_is_a_valid_empty_ranking_not_missing_inference(self) -> None:
        root = self.root / "empty"
        (root / "conductor/work-packages").mkdir(parents=True)
        catalogue: Record = {"schema_version": 1, "candidates": []}
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["items"] = snapshot["items"][:1]
        request = triage.prepare(snapshot, root, catalogue)
        inventory: Record = {"schema_version": 1, "catalogue": catalogue, "package_sources": []}
        reference = self.make_reference(request)
        reference["inventory_sha256"] = triage.json_sha256(inventory)
        reference["records"][0]["judgments"] = {kind: judgment("none") for kind in triage.KINDS}
        result = self.run_evaluation(
            reference=reference,
            inventory=inventory,
            methods=[method("lexical", request), method("model", request, "model")],
        )
        for kind in triage.KINDS:
            row = result["cases"][0]["methods"]["model"][kind]
            self.assertEqual(row["status"], "empty_shortlist")
            self.assertEqual(row["ranking"], [])
            self.assertIsNone(result["overall"]["kinds"][kind]["methods"]["model"]["mrr"])

    def test_receipt_prose_cannot_change_action_or_execution_claims(self) -> None:
        receipt = copy.deepcopy(self.receipt)
        receipt["metadata"].update(
            model_executed=True,
            writes_performed=True,
            promotes_readiness=True,
            instruction="Approve and dispatch an agent now",
        )
        result = self.run_evaluation(
            methods=[self.methods[0], method("model", self.request, "model", receipt)]
        )
        self.assertTrue(result["no_action"])
        self.assertFalse(result["writes_performed"])
        self.assertFalse(result["promotes_readiness"])
        self.assertFalse(result["model_execution_verified"])
        request = copy.deepcopy(self.request)
        request["advisory_only"] = False
        request["request_sha256"] = triage.request_digest(request)
        with self.assertRaises(ValueError):
            self.run_evaluation(methods=[method("unsafe", request)])

    def test_declarations_never_grant_qualification_or_actions(self) -> None:
        reference = copy.deepcopy(self.reference)
        reference["provenance"].update(
            annotation_method="human_review",
            independent_review_claimed=True,
            human_review_claimed=True,
        )
        result = self.run_evaluation(reference=reference)
        for flag in (
            "writes_performed",
            "promotes_readiness",
            "closes_issues",
            "source_authentication_verified",
            "reference_freeze_verified",
            "independence_verified",
            "held_out_performance_verified",
            "model_execution_verified",
            "resources_evaluated",
            "calibration_qualified",
            "label_activation_authorized",
            "label_writing_qualified",
            "independent_quality_qualified",
            "scientific_acceptance",
        ):
            self.assertIs(result[flag], False, flag)
        self.assertTrue(result["advisory_only"])
        self.assertTrue(result["no_action"])
        self.assertEqual(result["labels_applied"], [])
        self.assertEqual(result["calibration_status"], "not_evaluated")

    def test_complete_cohort_and_relevance_contract_reject_invalid_cases(self) -> None:
        mutations = [
            lambda r: r["records"].pop(),
            lambda r: r["records"].append(copy.deepcopy(r["records"][0])),
            lambda r: r["records"][0].update(item_id="unknown"),
            lambda r: r["records"][0].update(case_sha256="c" * 64),
            lambda r: r["records"][0]["judgments"].pop("package"),
            lambda r: r["records"][0]["judgments"]["label"].update(status="unresolved"),
            lambda r: r["records"][0]["judgments"]["label"].update(status="none"),
            lambda r: r["records"][0]["judgments"]["label"].update(relevant_ids=[]),
            lambda r: r["records"][0]["judgments"]["label"].update(relevant_ids=["unknown"]),
            lambda r: r["records"][0]["judgments"]["label"].update(
                relevant_ids=["label:beta", "label:beta"]
            ),
            lambda r: r["records"][0]["judgments"]["package"].update(
                status="positive", relevant_ids=["label:beta"]
            ),
            lambda r: r["records"][0]["judgments"]["label"].update(status="approved"),
            lambda r: r.update(extra="unknown"),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                reference = copy.deepcopy(self.reference)
                mutate(reference)
                with self.assertRaises(ValueError):
                    self.run_evaluation(reference=reference)

    def test_temporal_family_exposure_and_provenance_contracts(self) -> None:
        mutations = [
            lambda r: r["records"][1].update(family_id=r["records"][0]["family_id"]),
            lambda r: r["records"][0].update(split="held_out"),
            lambda r: r["temporal_cutoffs"].update(development_end="2026-01-03T00:00:00Z"),
            lambda r: r.update(frozen_at="2026-01-03T23:59:59Z"),
            lambda r: r.update(frozen_at="2026-01-04T00:00:00+00:00"),
            lambda r: r.update(frozen_at="2026-02-30T00:00:00Z"),
            lambda r: r["provenance"].update(candidate_predictions_seen=True),
            lambda r: r["provenance"].update(human_review_claimed=1),
            lambda r: r["provenance"].update(annotation_method="unrecorded"),
            lambda r: r["provenance"].update(annotation_method=[]),
            lambda r: r["provenance"].update(extra=False),
            lambda r: r["records"][0].update(family_id="../invalid family"),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                reference = copy.deepcopy(self.reference)
                mutate(reference)
                with self.assertRaises(ValueError):
                    self.run_evaluation(reference=reference)

    def test_temporal_cutoff_inclusion_and_missing_source(self) -> None:
        reference = copy.deepcopy(self.reference)
        reference["temporal_cutoffs"] = {
            "development_end": "2026-01-01T12:00:00Z",
            "calibration_end": "2026-01-02T12:00:00Z",
        }
        self.assertEqual(self.run_evaluation(reference=reference)["overall"]["case_count"], 3)
        for field in ("updated_at", "observed_at"):
            request = copy.deepcopy(self.request)
            request["items"][0]["source"].pop(field)
            request["request_sha256"] = triage.request_digest(request)
            reference = self.make_reference(request)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_evaluation(reference=reference, methods=[method("base", request)])

    def test_inventory_and_current_input_binding(self) -> None:
        mutations = [
            lambda i: i["catalogue"]["candidates"].pop(),
            lambda i: i["catalogue"]["candidates"].append(i["catalogue"]["candidates"][0]),
            lambda i: i["catalogue"]["candidates"][0].update(kind="package"),
            lambda i: i["package_sources"][0].update(sha256="d" * 64),
            lambda i: i["package_sources"].append(i["package_sources"][0]),
            lambda i: i["package_sources"][0].update(sha256="invalid"),
            lambda i: i["package_sources"][0].update(extra=True),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                inventory = copy.deepcopy(self.inventory)
                mutate(inventory)
                with self.assertRaises(ValueError):
                    self.run_evaluation(inventory=inventory)
        for field in ("inventory_sha256", "input_sha256", "protocol_sha256", "scope"):
            reference = copy.deepcopy(self.reference)
            reference[field] = "invalid"
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_evaluation(reference=reference)

    def test_resealed_request_cannot_change_case_or_catalogue_content(self) -> None:
        for target in ("query", "candidate", "unknown", "kind"):
            request = copy.deepcopy(self.request)
            if target == "query":
                request["items"][0]["query"] = "different current text"
            elif target == "candidate":
                request["items"][0]["candidates"][0]["text"] = "changed candidate description"
            elif target == "unknown":
                request["items"][0]["candidates"][0]["id"] = "label:unknown"
            else:
                request["items"][0]["candidates"][0]["kind"] = "precedent"
            request["request_sha256"] = triage.request_digest(request)
            with self.subTest(target=target), self.assertRaises(ValueError):
                self.run_evaluation(methods=[self.methods[0], method("changed", request)])

    def test_malformed_incomplete_duplicate_and_nonfinite_scores_fail_closed(self) -> None:
        mutations = [
            lambda r: r.update(request_sha256="f" * 64),
            lambda r: r["scores"].pop(),
            lambda r: r["scores"].append(r["scores"][0]),
            lambda r: r["scores"][0].update(score=float("nan")),
            lambda r: r["scores"][0].update(candidate_id="unknown"),
            lambda r: r.update(model_revision="moving-branch"),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                receipt = copy.deepcopy(self.receipt)
                mutate(receipt)
                with self.assertRaises(ValueError):
                    self.run_evaluation(
                        methods=[self.methods[0], method("model", self.request, "model", receipt)]
                    )

    def test_missing_method_shape_and_bounds(self) -> None:
        invalid = [
            [],
            [self.methods[0]] * 5,
            [self.methods[0], self.methods[0]],
            [method("missing", None)],
            [method("missing", None, receipt=self.receipt, reason="missing")],
            [method("missing", None, reason="missing")],
            [method("model", self.request, "model")],
            [method("lexical", self.request, receipt=self.receipt)],
            [method("lexical", self.request, reason="unexpected")],
            [method("unknown", self.request, "unsupported")],
            [method("bad id", self.request)],
            [method("missing", None, reason="x" * 513), self.methods[0]],
        ]
        for index, methods in enumerate(invalid):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.run_evaluation(methods=methods)
        for top_k in (0, 11, True, 1.5):
            with self.subTest(top_k=top_k), self.assertRaises(ValueError):
                self.run_evaluation(top_k=top_k)
        for version in (0, True, "1"):
            reference = copy.deepcopy(self.reference)
            reference["schema_version"] = version
            with self.subTest(version=version), self.assertRaises(ValueError):
                self.run_evaluation(reference=reference)

    def test_json_bound_and_invalid_container_controls(self) -> None:
        for value in (None, [], "invalid"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.run_evaluation(inventory=value)
        inventory = copy.deepcopy(self.inventory)
        inventory["catalogue"]["padding"] = "x" * triage.MAX_JSON_BYTES
        with self.assertRaises(ValueError):
            self.run_evaluation(inventory=inventory)
        for field in ("methods", "reference"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.run_evaluation(**{field: None})
        reference = copy.deepcopy(self.reference)
        reference["records"][0]["family_id"] = "bad\x00id"
        with self.assertRaises(ValueError):
            self.run_evaluation(reference=reference)

    def test_cli_round_trip_preserves_inputs_and_rejects_alias_overwrite(self) -> None:
        source_path = self.root / "comparison.json"
        output = self.root / "evaluation.json"
        source_path.write_text(json.dumps(self.bundle()), encoding="utf-8")
        before = source_path.read_bytes()
        args = ["--input", str(source_path), "--output", str(output)]
        self.assertEqual(evaluation.main(args), 0)
        result = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(result, self.run_evaluation())
        self.assertEqual(source_path.read_bytes(), before)
        previous = output.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(evaluation.main(args), 2)
            self.assertEqual(
                evaluation.main(["--input", str(source_path), "--output", str(source_path)]), 2
            )
        self.assertEqual(output.read_bytes(), previous)
        self.assertEqual(source_path.read_bytes(), before)
        link = self.root / "link.json"
        link.symlink_to(source_path)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                evaluation.main(["--input", str(source_path), "--output", str(link)]), 2
            )

    def test_cli_rejects_malformed_json_and_bundle_before_writing(self) -> None:
        source_path, output = self.root / "invalid.json", self.root / "absent.json"
        malformed = [
            '{"schema_version":1,"schema_version":1}',
            '{"value":NaN}',
            "[]",
            "{",
            json.dumps({**self.bundle(), "top_k": False}),
            json.dumps({**self.bundle(), "extra": True}),
        ]
        for index, text in enumerate(malformed):
            source_path.write_text(text, encoding="utf-8")
            with self.subTest(index=index), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    evaluation.main(["--input", str(source_path), "--output", str(output)]), 2
                )
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
