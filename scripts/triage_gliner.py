#!/usr/bin/env python3
"""Evaluate optional title-only GLiNER suggestions without granting action authority."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import triage_observer as observer

CONTRACT_PATH = "conductor/triage-gliner.json"
RUNTIME_PATH = "scripts/triage_gliner_runtime.py"
RUNTIME_LOCK = "tools/triage-gliner/requirements.txt"
ENTITY_TYPES = {
    "software_dependency",
    "software_tool",
    "workflow_name",
    "error_type",
    "work_package_id",
    "version_identifier",
}
ASSET_PATHS = {
    "config.json",
    "encoder_config/config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
}
RUNTIME_KEYS = {
    "model_load_seconds",
    "inference_seconds",
    "max_rss_kib",
    "python_version",
    "runtime_version",
    "device",
    "case_count",
}
REFERENCE_RECORD_KEYS = {
    "number",
    "id",
    "state",
    "item_type",
    "url",
    "updated_at",
    "title_sha256",
    "group_id",
    "expected_labels",
    "status",
    "rationale_codes",
}
MAX_ENTITIES = 128
Predictor = Callable[[list[str], Path, dict[str, Any]], dict[str, Any]]
AssetVerifier = Callable[[Path, dict[str, Any]], list[dict[str, Any]]]


class TriageError(ValueError):
    """A controlled diagnostic that contains no source prose."""


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise TriageError(code)


def _object(value: object) -> dict[str, Any]:
    _require(isinstance(value, dict), "invalid_object")
    return cast(dict[str, Any], value)


def _rows(value: object, maximum: int) -> list[dict[str, Any]]:
    _require(isinstance(value, list), "invalid_collection")
    values = cast(list[Any], value)
    _require(len(values) <= maximum, "excessive_collection")
    return [_object(item) for item in values]


def _sha(text: str) -> str:
    try:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    except UnicodeError as error:
        raise TriageError("invalid_text_encoding") from error


def _file_digest(path: Path) -> str:
    path = observer.plain_path(path)
    _require(path.is_file(), "missing_bound_source")
    with path.open("rb") as stream:
        raw = stream.read(observer.MAX_INPUT_BYTES + 1)
    _require(len(raw) <= observer.MAX_INPUT_BYTES, "excessive_bound_source")
    return hashlib.sha256(raw).hexdigest()


def _hex(value: object, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is not None


def _integer(value: object, minimum: int, maximum: int) -> int:
    _require(type(value) is int and minimum <= value <= maximum, "invalid_integer")
    return cast(int, value)


def _number(value: object, maximum: float) -> float:
    _require(type(value) in {int, float}, "invalid_number")
    try:
        result = float(cast(float, value))
    except OverflowError as error:
        raise TriageError("invalid_number") from error
    _require(math.isfinite(result) and 0.0 <= result <= maximum, "invalid_number")
    return result


def _score(value: object) -> float:
    return _number(value, 1.0)


def _timestamp(value: object) -> str:
    _require(isinstance(value, str), "invalid_timestamp")
    text = cast(str, value)
    _require(
        re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", text) is not None,
        "invalid_timestamp",
    )
    try:
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise TriageError("invalid_timestamp") from error
    return text


def _read(path: Path) -> tuple[object, str]:
    try:
        return observer.read_json(path)
    except (OSError, ValueError, RecursionError) as error:
        raise TriageError("invalid_json_input") from error


def _labels(value: object) -> list[str]:
    _require(isinstance(value, list), "invalid_labels")
    labels = cast(list[Any], value)
    _require(
        all(isinstance(label, str) and label in observer.ALLOWED_LABELS for label in labels),
        "invalid_labels",
    )
    _require(len(labels) == len(set(cast(list[str], labels))), "duplicate_label")
    return sorted(cast(list[str], labels))


def load_contract(root: Path) -> tuple[dict[str, Any], dict[str, str]]:
    """Check the separate shadow contract while preserving the observer policy."""
    raw, digest = _read(root / CONTRACT_PATH)
    contract = _object(raw)
    _require(
        set(contract)
        == {
            "schema_version",
            "repository",
            "repository_id",
            "mode",
            "model",
            "label_descriptions",
            "entity_types",
            "thresholds",
            "max_title_bytes",
            "max_cases",
            "max_len",
        },
        "invalid_contract_fields",
    )
    _require(
        type(contract["schema_version"]) is int
        and contract["schema_version"] == 1
        and contract["repository"] == observer.REPOSITORY
        and type(contract["repository_id"]) is int
        and contract["repository_id"] == observer.REPOSITORY_ID
        and contract["mode"] == "shadow_only",
        "invalid_contract_identity",
    )
    _integer(contract["max_title_bytes"], 1, 4096)
    _integer(contract["max_cases"], 1, 100)
    _integer(contract["max_len"], 1, 4096)
    for key, expected in (
        ("label_descriptions", observer.ALLOWED_LABELS),
        ("entity_types", ENTITY_TYPES),
    ):
        descriptions = _object(contract[key])
        _require(set(descriptions) == expected, "invalid_schema_vocabulary")
        _require(
            all(
                isinstance(value, str) and 0 < len(value.encode("utf-8")) <= 1024
                for value in descriptions.values()
            ),
            "invalid_schema_description",
        )
    thresholds = _object(contract["thresholds"])
    _require(set(thresholds) == {"label", "entity"}, "invalid_thresholds")
    for value in thresholds.values():
        _score(value)
    model = _object(contract["model"])
    _require(
        set(model) == {"id", "revision", "license", "runtime_version", "assets"},
        "invalid_model_fields",
    )
    _require(
        model["id"] == "fastino/gliner2.5-small-v1"
        and _hex(model["revision"], 40)
        and model["license"] == "Apache-2.0"
        and isinstance(model["runtime_version"], str)
        and re.fullmatch(r"\d+\.\d+\.\d+", model["runtime_version"]) is not None,
        "invalid_model_identity",
    )
    assets = _rows(model["assets"], 5)
    paths: set[str] = set()
    for asset in assets:
        _require(
            set(asset)
            in (
                {"path", "size_bytes", "git_blob_sha1"},
                {"path", "size_bytes", "git_blob_sha1", "sha256"},
            ),
            "invalid_asset_fields",
        )
        path = asset["path"]
        _require(
            isinstance(path, str) and path in ASSET_PATHS and path not in paths,
            "invalid_asset_path",
        )
        paths.add(path)
        _integer(asset["size_bytes"], 1, 512 * 1024 * 1024)
        _require(_hex(asset["git_blob_sha1"], 40), "invalid_asset_digest")
        if "sha256" in asset or path == "model.safetensors":
            _require(_hex(asset.get("sha256"), 64), "invalid_asset_digest")
    _require(paths == ASSET_PATHS, "incomplete_assets")
    policy_raw, policy_digest = _read(root / observer.POLICY_PATH)
    try:
        observer.validate_policy(policy_raw)
    except observer.ObservationError as error:
        raise TriageError("invalid_observer_policy") from error
    return contract, {"contract_sha256": digest, "policy_sha256": policy_digest}


def load_cases(path: Path, contract: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """Validate issue-API identities, preserving historical state and title bytes."""
    raw, digest = _read(path)
    rows = _rows(raw, contract["max_cases"])
    cases: list[dict[str, Any]] = []
    numbers: set[int] = set()
    identities: set[int] = set()
    for row in rows:
        number = _integer(row.get("number"), 1, 2**63 - 1)
        identity = _integer(row.get("id"), 1, 2**63 - 1)
        _require(number not in numbers and identity not in identities, "duplicate_case")
        numbers.add(number)
        identities.add(identity)
        _require(
            row.get("repository_url") == observer.API_REPOSITORY
            and row.get("url") == f"{observer.API_REPOSITORY}/issues/{number}",
            "foreign_case",
        )
        raw_title = row.get("title")
        _require(isinstance(raw_title, str), "invalid_title")
        title = cast(str, raw_title)
        title_hash = _sha(title)
        _require(len(title.encode("utf-8")) <= contract["max_title_bytes"], "excessive_title")
        _require(
            isinstance(row.get("state"), str) and row["state"] in {"open", "closed"},
            "invalid_case_state",
        )
        is_pr = "pull_request" in row
        _require(not is_pr or isinstance(row["pull_request"], dict), "invalid_pull_request")
        item_type = "pull_request" if is_pr else "issue"
        url = f"{observer.WEB_REPOSITORY}/{'pull' if is_pr else 'issues'}/{number}"
        _require(row.get("html_url", url) == url, "foreign_case")
        cases.append(
            {
                "number": number,
                "id": identity,
                "state": row["state"],
                "item_type": item_type,
                "url": url,
                "updated_at": _timestamp(row.get("updated_at")),
                "title": title,
                "title_sha256": title_hash,
            }
        )
    return sorted(cases, key=lambda case: case["number"]), digest


def load_reference(
    path: Path, cases: list[dict[str, Any]]
) -> tuple[dict[int, dict[str, Any]], str, dict[str, Any]]:
    """Bind frozen title annotations while recording later metadata-only updates."""
    raw, digest = _read(path)
    reference = _object(raw)
    _require(
        type(reference.get("schema_version")) is int
        and reference["schema_version"] == 1
        and reference.get("repository") == observer.REPOSITORY
        and type(reference.get("repository_id")) is int
        and reference["repository_id"] == observer.REPOSITORY_ID
        and reference.get("scope") == "public_issue_pr_title_only"
        and reference.get("held_out_validation") is False
        and reference.get("human_review_performed") is False
        and reference.get("model_inference_performed") is False,
        "invalid_reference_identity",
    )
    provenance = _object(reference.get("annotation_provenance"))
    _require(
        provenance.get("candidate_predictions_seen") is False
        and provenance.get("source_bodies_used") is False
        and provenance.get("root_candidate_predictions_seen") is False
        and provenance.get("root_reviewed_titles_and_proposals") is True
        and isinstance(provenance.get("root_adjudication"), str)
        and provenance["root_adjudication"]
        in {"completed", "completed_with_one_unresolved_case", "completed_with_unresolved_cases"}
        and type(provenance.get("baseline_code_seen")) is bool
        and type(provenance.get("root_independent_of_implementation")) is bool,
        "invalid_reference_exposure",
    )
    passes = _integer(provenance.get("agent_passes"), 2, 10)
    _integer(provenance.get("independent_agent_passes"), 1, passes)
    rows = _rows(reference.get("records"), 100)
    _require(bool(rows) and len(rows) == len(cases), "reference_case_count_mismatch")
    source_cases = {case["number"]: case for case in cases}
    result: dict[int, dict[str, Any]] = {}
    for row in rows:
        _require(set(row) == REFERENCE_RECORD_KEYS, "invalid_reference_fields")
        number = _integer(row["number"], 1, 2**63 - 1)
        _require(
            number in source_cases and number not in result, "reference_case_identity_mismatch"
        )
        source = source_cases[number]
        _integer(row["id"], 1, 2**63 - 1)
        reference_updated_at = _timestamp(row["updated_at"])
        reference_updated = datetime.fromisoformat(reference_updated_at.replace("Z", "+00:00"))
        snapshot_updated = datetime.fromisoformat(source["updated_at"].replace("Z", "+00:00"))
        _require(snapshot_updated >= reference_updated, "snapshot_older_than_reference")
        for key in ("id", "state", "item_type", "url", "title_sha256"):
            _require(row[key] == source[key], "stale_or_different_reference")
        expected = _labels(row["expected_labels"])
        _require(
            isinstance(row["status"], str)
            and row["status"] in {"annotated", "abstain", "needs_adjudication"},
            "invalid_annotation_status",
        )
        _require((row["status"] == "annotated") == bool(expected), "invalid_annotation_labels")
        group = row["group_id"]
        _require(
            isinstance(group, str)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", group) is not None,
            "invalid_group",
        )
        reasons = row["rationale_codes"]
        _require(
            isinstance(reasons, list)
            and 0 < len(cast(list[Any], reasons)) <= 20
            and all(
                isinstance(code, str) and re.fullmatch(r"[a-z0-9_]{1,100}", code)
                for code in cast(list[Any], reasons)
            ),
            "invalid_rationale_codes",
        )
        result[number] = {
            "expected_labels": expected,
            "status": row["status"],
            "group_id": group,
            "reference_updated_at": reference_updated_at,
            "snapshot_updated_at": source["updated_at"],
            "metadata_advanced": snapshot_updated > reference_updated,
        }
    return (
        result,
        digest,
        {
            key: provenance[key]
            for key in (
                "agent_passes",
                "independent_agent_passes",
                "root_adjudication",
                "baseline_code_seen",
                "root_independent_of_implementation",
                "candidate_predictions_seen",
                "root_candidate_predictions_seen",
            )
        },
    )


def baseline(title: str) -> list[str]:
    """Reuse the parent's title rules without changing historical issue state."""
    labels = {f"area:{track.lower()}" for track in observer.TRACK_PATTERN.findall(title)}
    labels.update(
        f"kind:{kind}"
        for kind, pattern in observer.KIND_PATTERNS.items()
        if re.search(pattern, title, re.I)
    )
    return sorted(labels)


def validate_assets(value: object, contract: dict[str, Any]) -> list[dict[str, Any]]:
    rows = _rows(value, 5)
    expected = {asset["path"]: asset for asset in contract["model"]["assets"]}
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        _require(
            set(row) == {"path", "size_bytes", "git_blob_sha1", "sha256"}, "invalid_asset_receipt"
        )
        path = row["path"]
        _require(
            isinstance(path, str) and path in expected and path not in result,
            "invalid_asset_receipt",
        )
        _require(
            type(row["size_bytes"]) is int
            and row["size_bytes"] == expected[path]["size_bytes"]
            and _hex(row["sha256"], 64)
            and _hex(row["git_blob_sha1"], 40),
            "invalid_asset_receipt",
        )
        _require(
            row["git_blob_sha1"] == expected[path]["git_blob_sha1"]
            and ("sha256" not in expected[path] or row["sha256"] == expected[path]["sha256"]),
            "asset_receipt_mismatch",
        )
        result[path] = {key: row[key] for key in ("path", "size_bytes", "git_blob_sha1", "sha256")}
    _require(set(result) == set(expected), "incomplete_asset_receipt")
    return [result[path] for path in sorted(result)]


def validate_predictions(
    value: object, cases: list[dict[str, Any]], contract: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    payload = _object(value)
    _require(set(payload) == {"predictions", "runtime"}, "invalid_prediction_fields")
    rows = _rows(payload["predictions"], len(cases))
    _require(len(rows) == len(cases), "incomplete_predictions")
    predictions: dict[int, dict[str, Any]] = {}
    for row in rows:
        _require(set(row) == {"index", "labels", "entities"}, "invalid_prediction_fields")
        index = _integer(row["index"], 0, len(cases) - 1)
        _require(index not in predictions, "duplicate_prediction")
        scores: dict[str, float] = {}
        for label in _rows(row["labels"], len(observer.ALLOWED_LABELS)):
            _require(set(label) == {"label", "score"}, "invalid_label_fields")
            name = label["label"]
            _require(
                isinstance(name, str) and name in observer.ALLOWED_LABELS and name not in scores,
                "invalid_prediction_label",
            )
            scores[name] = _score(label["score"])
        entities: list[dict[str, Any]] = []
        spans: set[tuple[str, int, int]] = set()
        title = cases[index]["title"]
        for entity in _rows(row["entities"], MAX_ENTITIES):
            _require(
                set(entity) == {"type", "start", "end", "score", "text_sha256"},
                "invalid_entity_fields",
            )
            kind = entity["type"]
            _require(isinstance(kind, str) and kind in ENTITY_TYPES, "invalid_entity_type")
            start = _integer(entity["start"], 0, len(title))
            end = _integer(entity["end"], start + 1, len(title))
            span = (kind, start, end)
            _require(span not in spans, "duplicate_entity")
            spans.add(span)
            _require(entity["text_sha256"] == _sha(title[start:end]), "entity_substring_mismatch")
            score = _score(entity["score"])
            if score >= contract["thresholds"]["entity"]:
                entities.append(
                    {
                        "type": kind,
                        "start": start,
                        "end": end,
                        "score": score,
                        "text_sha256": entity["text_sha256"],
                    }
                )
        predictions[index] = {
            "number": cases[index]["number"],
            "title_sha256": cases[index]["title_sha256"],
            "label_scores": [{"label": label, "score": scores[label]} for label in sorted(scores)],
            "suggested_labels": sorted(
                label for label, score in scores.items() if score >= contract["thresholds"]["label"]
            ),
            "baseline_labels": baseline(title),
            "entities": sorted(
                entities, key=lambda entity: (entity["start"], entity["end"], entity["type"])
            ),
        }
    runtime = _object(payload["runtime"])
    _require(
        set(runtime) == RUNTIME_KEYS
        and runtime["device"] == "cpu"
        and runtime["runtime_version"] == contract["model"]["runtime_version"]
        and type(runtime["case_count"]) is int
        and runtime["case_count"] == len(cases)
        and isinstance(runtime["python_version"], str)
        and re.fullmatch(r"3\.12\.\d+", runtime["python_version"]) is not None,
        "invalid_runtime_identity",
    )
    for key in ("model_load_seconds", "inference_seconds"):
        _number(runtime[key], 3600.0)
    _integer(runtime["max_rss_kib"], 1, 32 * 1024 * 1024)
    return (
        [predictions[index] for index in sorted(predictions)],
        {key: runtime[key] for key in sorted(RUNTIME_KEYS)},
    )


def metrics(predicted: list[list[str]], expected: list[list[str]]) -> dict[str, Any]:
    _require(len(predicted) == len(expected), "metric_count_mismatch")
    per_label: dict[str, Any] = {}
    totals = {"tp": 0, "fp": 0, "fn": 0}

    def rates(tp: int, fp: int, fn: int) -> dict[str, float | None]:
        return {
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        }

    for label in sorted(observer.ALLOWED_LABELS):
        tp = sum(
            label in actual and label in gold
            for actual, gold in zip(predicted, expected, strict=True)
        )
        fp = sum(
            label in actual and label not in gold
            for actual, gold in zip(predicted, expected, strict=True)
        )
        fn = sum(
            label not in actual and label in gold
            for actual, gold in zip(predicted, expected, strict=True)
        )
        per_label[label] = {"tp": tp, "fp": fp, "fn": fn, "support": tp + fn, **rates(tp, fp, fn)}
        for key, count in (("tp", tp), ("fp", fp), ("fn", fn)):
            totals[key] += count
    macro: dict[str, float | int | None] = {}
    for metric in ("precision", "recall", "f1"):
        values = [row[metric] for row in per_label.values() if row[metric] is not None]
        macro[metric] = sum(values) / len(values) if values else None
        macro[f"{metric}_defined_labels"] = len(values)
    return {
        "case_count": len(expected),
        "abstained_count": sum(not labels for labels in predicted),
        "exact_match_count": sum(
            set(a) == set(b) for a, b in zip(predicted, expected, strict=True)
        ),
        "per_label": per_label,
        "micro": {**totals, **rates(**totals)},
        "macro": macro,
    }


def run(
    root: Path,
    issues_path: Path,
    model_dir: Path,
    *,
    reference_path: Path | None = None,
    predictor: Predictor | None = None,
    asset_verifier: AssetVerifier | None = None,
) -> dict[str, Any]:
    """Run one optional worker; return only controlled projections and measured receipts."""
    started = time.perf_counter()
    injected = predictor is not None or asset_verifier is not None
    root = observer.plain_path(root)
    bound_sources = {"adapter_sha256": Path(__file__), "observer_sha256": Path(observer.__file__)}
    if not injected:
        _require(
            Path(__file__).resolve() == root / "scripts/triage_gliner.py"
            and Path(observer.__file__).resolve() == root / "scripts/triage_observer.py",
            "source_checkout_mismatch",
        )
        bound_sources.update(
            {
                "runtime_source_sha256": root / RUNTIME_PATH,
                "runtime_lock_sha256": root / RUNTIME_LOCK,
            }
        )
    code_digests = {key: _file_digest(path) for key, path in bound_sources.items()}
    contract, contract_digests = load_contract(root)
    digests = dict(contract_digests)
    cases, input_hash = load_cases(issues_path, contract)
    reference: dict[int, dict[str, Any]] | None = None
    annotation_provenance: dict[str, Any] | None = None
    if reference_path is not None:
        reference, digests["reference_sha256"], annotation_provenance = load_reference(
            reference_path, cases
        )
    revision = observer.git_output(root, "rev-parse", "HEAD")
    source = observer.source_identity(root, revision)
    if predictor is None or asset_verifier is None:
        import triage_gliner_runtime

        if not injected:
            _require(
                Path(triage_gliner_runtime.__file__).resolve() == root / RUNTIME_PATH,
                "runtime_source_mismatch",
            )
        predictor = predictor or triage_gliner_runtime.predict
        asset_verifier = asset_verifier or triage_gliner_runtime.verify_assets
    assets = validate_assets(asset_verifier(model_dir, contract), contract)
    predictions: list[dict[str, Any]] = []
    runtime: dict[str, Any] | None = None
    if cases:
        predictions, runtime = validate_predictions(
            predictor([case["title"] for case in cases], model_dir, contract), cases, contract
        )
    _require(
        load_contract(root)[1] == contract_digests
        and _read(issues_path)[1] == input_hash
        and (reference_path is None or _read(reference_path)[1] == digests["reference_sha256"])
        and observer.source_identity(root, revision) == source
        and {key: _file_digest(path) for key, path in bound_sources.items()} == code_digests,
        "inputs_changed_during_run",
    )
    _require(
        validate_assets(asset_verifier(model_dir, contract), contract) == assets,
        "assets_changed_during_run",
    )
    evaluation: dict[str, Any] | None = None
    if reference is not None:
        scored = [
            row for row in predictions if reference[row["number"]]["status"] != "needs_adjudication"
        ]
        expected = [reference[row["number"]]["expected_labels"] for row in scored]
        evaluation = {
            "reference_kind": "agent_adjudicated_development_smoke",
            "annotation_provenance": annotation_provenance,
            "human_review_performed": False,
            "held_out_validation": False,
            "historical_titles_are_original_triage_time": False,
            "reference_case_count": len(reference),
            "scored_case_count": len(scored),
            "snapshot_metadata_advances": [
                {
                    "number": number,
                    "reference_updated_at": row["reference_updated_at"],
                    "snapshot_updated_at": row["snapshot_updated_at"],
                }
                for number, row in sorted(reference.items())
                if row["metadata_advanced"]
            ],
            "excluded_needs_adjudication_numbers": sorted(
                number for number, row in reference.items() if row["status"] == "needs_adjudication"
            ),
            "reference_abstention_count": sum(
                row["status"] == "abstain" for row in reference.values()
            ),
            "group_count": len({row["group_id"] for row in reference.values()}),
            "entity_accuracy_evaluated": False,
            "baseline": metrics([row["baseline_labels"] for row in scored], expected),
            "model": metrics([row["suggested_labels"] for row in scored], expected),
        }
    return {
        "schema_version": 1,
        "repository": observer.REPOSITORY,
        "repository_id": observer.REPOSITORY_ID,
        "mode": "shadow_evaluate" if reference is not None else "shadow_observe",
        "scope": "public_issue_pr_title_only",
        "source": source,
        "input_digests": {**digests, **code_digests, "issues_sha256": input_hash},
        "snapshot_provenance": "supplied_api_response_unverified",
        "snapshot_freshness": "unverified",
        "snapshot_completeness": "unverified",
        "observed_at_utc": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "input_case_count": len(cases),
        "collection_status": (
            "at_cap_completeness_unknown"
            if len(cases) == contract["max_cases"]
            else "supplied_count_below_cap"
        ),
        "closed_historical_case_count": sum(case["state"] == "closed" for case in cases),
        "model": {
            key: contract["model"][key] for key in ("id", "revision", "license", "runtime_version")
        },
        "model_assets": assets,
        "runtime": runtime,
        "elapsed_seconds": round(time.perf_counter() - started, 6),
        "thresholds": contract["thresholds"],
        "predictions": predictions,
        "evaluation": evaluation,
        "execution_kind": "injected_test_callables" if injected else "pinned_runtime",
        "model_inference_performed": bool(cases) and not injected,
        "predictor_invocations": int(bool(cases)),
        "writes_performed": False,
        "labels_applied": [],
        "automatic_label_admission": False,
        "automation_eligibility_evaluated": False,
        "scientific_acceptance": False,
        "promotes_scientific_milestone": False,
        "status_transitions": [],
    }


def evaluate(
    root: Path,
    issues_path: Path,
    reference_path: Path,
    model_dir: Path,
    *,
    predictor: Predictor | None = None,
    asset_verifier: AssetVerifier | None = None,
) -> dict[str, Any]:
    return run(
        root,
        issues_path,
        model_dir,
        reference_path=reference_path,
        predictor=predictor,
        asset_verifier=asset_verifier,
    )


def render_markdown(report: dict[str, Any]) -> str:
    """Render only a validated receipt; never include model or issue literals."""
    lines = [
        "# GLiNER title shadow observation",
        "",
        f"Cases: {report['input_case_count']}. Model inference: {report['model_inference_performed']}.",
        "",
        "Suggestions are advisory. No labels, issues or milestones were changed.",
        "Snapshot freshness is unverified. Automatic label admission remains false.",
        "",
        "| Item | Model suggestions | Rule baseline | Validated spans |",
        "| --- | --- | --- | --- |",
    ]
    for row in report["predictions"]:
        lines.append(
            f"| #{row['number']} | {', '.join(row['suggested_labels']) or 'abstain'} | "
            f"{', '.join(row['baseline_labels']) or 'abstain'} | {len(row['entities'])} |"
        )
    if report["evaluation"] is not None:
        evaluation = report["evaluation"]
        lines += [
            "",
            "## Development reference comparison",
            "",
            f"Scored {evaluation['scored_case_count']} of {evaluation['reference_case_count']} cases.",
            "The reference is agent-adjudicated development material, with no held-out validation.",
            "Entity accuracy was not evaluated. The comparison does not admit label writing.",
        ]
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], output_dir: Path, root: Path) -> None:
    output = observer.plain_path(output_dir)
    _require(not output.is_relative_to(root.resolve()), "output_inside_source_checkout")
    targets = [output / f"triage-gliner.{suffix}" for suffix in ("json", "md")]
    _require(not any(path.exists() or path.is_symlink() for path in targets), "output_exists")
    output.mkdir(parents=True, exist_ok=True)
    contents = [
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        render_markdown(report),
    ]
    for path, content in zip(targets, contents, strict=True):
        with path.open("x", encoding="utf-8") as stream:
            stream.write(content)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("observe", "evaluate"):
        command = commands.add_parser(name)
        command.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
        command.add_argument("--issues", type=Path, required=True)
        command.add_argument("--model-dir", type=Path, required=True)
        command.add_argument("--output-dir", type=Path, required=True)
        if name == "evaluate":
            command.add_argument("--reference", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = run(
            args.root,
            args.issues,
            args.model_dir,
            reference_path=args.reference if args.command == "evaluate" else None,
        )
        write_report(report, args.output_dir, args.root)
        return 0
    except TriageError:
        sys.stderr.write("GLiNER triage failed: contract_validation_failed.\n")
    except Exception:
        sys.stderr.write("GLiNER triage failed: execution_unavailable_or_invalid.\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
