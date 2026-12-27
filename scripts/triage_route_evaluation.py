#!/usr/bin/env python3
"""Prepare bounded routing requests and report advisory, source-bound observations."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, NoReturn, cast

import triage_route_model as model
from triage_observer import (
    ALLOWED_LABELS,
    API_REPOSITORY,
    KIND_PATTERNS,
    REPOSITORY,
    REPOSITORY_ID,
    TRACK_PATTERN,
)

POLICY_PATH = "conductor/triage-routes.json"
MAX_BYTES = 4 * 1024 * 1024
MAX_ITEMS = 100
ROUTES = (
    "dependency_maintenance",
    "ci_diagnostics",
    "package_resolution",
    "source_provenance_review",
    "scientific_method_review",
    "documentation",
    "other",
)
RULES = {
    "dependency_maintenance": r"\b(?:dependency dashboard|dependencies|dependency updates?|"
    r"dependabot|renovate)\b|\b(?:fix|chore)\(deps(?:-dev)?\)",
    "ci_diagnostics": r"\b(?:ci|github actions|actionlint|gitleaks|pyright|coverage|"
    r"lint|runner setup|workflow failure|workflow configuration)\b",
    "package_resolution": r"\b(?:conductor|ownership|path reservations?|"
    r"which (?:work )?package|work.package selection|work.package routing)\b",
    "source_provenance_review": r"\b(?:provenance|licen[cs]e|rights|source acquisition|"
    r"source intake|source metadata|source receipt|source reconciliation|dataset accession)\b",
    "scientific_method_review": r"\b(?:covariance|calibration|estimand|multiplicity|"
    r"statistical|replication|scientific|science|numerical parity|cohort admission|"
    r"analysis admission|pathway inference|methylation|pharmacogenomic)\b",
    "documentation": r"\b(?:documentation|readme|docs?|typos?|spelling|changelog|runbook)\b",
}
NEGATION = re.compile(r"\b(?:not|no|never|without|isn't|aren't|don't)\b", re.I)
CASE_KEYS = {
    "case_id",
    "input_sha256",
    "source_input_sha256",
    "updated_at",
    "deterministic_route",
    "deterministic_labels",
    "rule_basis",
    "eligible_model",
    "eligibility_reason",
    "input_truncated",
}
MANIFEST_KEYS = {
    "schema_version",
    "repository",
    "repository_id",
    "source",
    "policy_sha256",
    "issues_sha256",
    "input_count",
    "excluded_closed_count",
    "collection_status",
    "snapshot_freshness",
    "cases",
}
FAILURE_STATUSES = {
    "held_missing_prediction",
    "held_invalid_predictions",
    "held_stale_predictions",
    "held_duplicate_prediction",
    "held_invalid_prediction",
    "held_input_mismatch",
    "held_unavailable",
    "held_invalid",
    "held_timeout",
}


class RoutingError(ValueError):
    """Fixed diagnostic reason; never include input or model text."""


def canonical(value: object) -> bytes:
    return json.dumps(
        value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


def digest(value: object) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RoutingError("invalid_object")
    return cast(dict[str, Any], value)


def _rows(value: object) -> list[Any]:
    if not isinstance(value, list) or len(cast(list[Any], value)) > MAX_ITEMS:
        raise RoutingError("invalid_collection")
    return cast(list[Any], value)


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise RoutingError("duplicate_json_key")
        result[key] = value
    return result


def _nonfinite(_: str) -> NoReturn:
    raise RoutingError("nonfinite_json")


def _plain(path: Path) -> Path:
    absolute = path.absolute()
    if absolute.resolve() != absolute:
        raise RoutingError("indirect_path")
    return absolute


def _load(path: Path) -> tuple[object, str]:
    path = _plain(path)
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise RoutingError("input_size")
    try:
        value: object = json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise RoutingError("invalid_json") from error
    return value, hashlib.sha256(raw).hexdigest()


def _sha(value: object, length: int = 64) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is not None


def _positive(value: object) -> int:
    if type(value) is not int or not 0 < value < 2**63:
        raise RoutingError("invalid_identifier")
    return value


def _time(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value
    ):
        raise RoutingError("invalid_timestamp")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise RoutingError("invalid_timestamp") from error
    return value


def _policy(root: Path) -> tuple[dict[str, Any], str]:
    value, identity = _load(root / POLICY_PATH)
    policy = _object(value)
    bounds = {
        "max_items": MAX_ITEMS,
        "max_text_chars": 4000,
        "max_title_chars": 512,
        "max_body_chars": 32000,
    }
    keys = {"schema_version", "repository", "repository_id", "mode", "routes", *bounds}
    if (
        set(policy) != keys
        or type(policy.get("schema_version")) is not int
        or policy["schema_version"] != 1
        or policy.get("repository") != REPOSITORY
        or type(policy.get("repository_id")) is not int
        or policy["repository_id"] != REPOSITORY_ID
        or policy.get("mode") != "observe_only"
        or any(
            type(policy.get(key)) is not int or policy[key] != limit
            for key, limit in bounds.items()
        )
    ):
        raise RoutingError("invalid_policy")
    rows = [_object(row) for row in _rows(policy.get("routes"))]
    if len(rows) != len(ROUTES) or [row.get("id") for row in rows] != list(ROUTES):
        raise RoutingError("invalid_route_inventory")
    for row in rows:
        examples = row.get("examples")
        if (
            set(row) != {"id", "description", "examples"}
            or not isinstance(row["description"], str)
            or not 0 < len(row["description"]) <= 1000
            or not isinstance(examples, list)
            or not 1 <= len(cast(list[Any], examples)) <= 6
            or any(
                not isinstance(item, str) or not 0 < len(item) <= 500
                for item in cast(list[Any], examples)
            )
        ):
            raise RoutingError("invalid_route_description")
    return policy, identity


def _source(root: Path, revision: str) -> dict[str, Any]:
    if not _sha(revision, 40):
        raise RoutingError("invalid_source_revision")
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            text=True,
            stderr=subprocess.PIPE,
            timeout=15,
        ).strip()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=root,
            text=True,
            stderr=subprocess.PIPE,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RoutingError("source_unavailable") from error
    if head != revision:
        raise RoutingError("source_revision_mismatch")
    return {
        "revision": head,
        "working_tree_dirty": bool(dirty),
        "evaluator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


def _route(title: str, body: str, truncated: bool) -> tuple[str, str]:
    title_matches = {route for route, pattern in RULES.items() if re.search(pattern, title, re.I)}
    if title_matches and NEGATION.search(title):
        return "other", "ambiguous"
    if truncated:
        return (
            (next(iter(title_matches)), "title")
            if len(title_matches) == 1
            else ("other", "truncated")
        )
    body_matches = {route for route, pattern in RULES.items() if re.search(pattern, body, re.I)}
    matches = title_matches | body_matches
    if len(matches) > 1 or (body_matches and NEGATION.search(body)):
        return "other", "ambiguous"
    if matches:
        return next(iter(matches)), "title" if title_matches else "body"
    return "other", "no_match"


def _labels(title: str) -> list[str]:
    labels = {f"area:{track.lower()}" for track in TRACK_PATTERN.findall(title)}
    labels.update(
        f"kind:{kind}" for kind, pattern in KIND_PATTERNS.items() if re.search(pattern, title, re.I)
    )
    return sorted(labels)


def _item(value: object, policy: dict[str, Any]) -> tuple[dict[str, Any], str, int, int, str]:
    row = _object(value)
    identity, number = _positive(row.get("id")), _positive(row.get("number"))
    title, body = row.get("title"), row.get("body")
    body = "" if body is None else body
    if (
        row.get("repository_url") != API_REPOSITORY
        or row.get("url") != f"{API_REPOSITORY}/issues/{number}"
        or not isinstance(row.get("state"), str)
        or row["state"] not in {"open", "closed"}
        or not isinstance(title, str)
        or not title.strip()
        or not isinstance(body, str)
        or (
            "repository_id" in row
            and (type(row["repository_id"]) is not int or row["repository_id"] != REPOSITORY_ID)
        )
        or ("pull_request" in row and not isinstance(row["pull_request"], dict))
    ):
        raise RoutingError("invalid_issue_metadata")
    if "repository" in row:
        repository = _object(row["repository"])
        if repository.get("id") != REPOSITORY_ID or repository.get("full_name") != REPOSITORY:
            raise RoutingError("invalid_repository_identity")
    updated = _time(row.get("updated_at"))
    original = {
        "id": identity,
        "number": number,
        "title": title,
        "body": body,
        "updated_at": updated,
    }
    text = f"{title[: policy['max_title_chars']]}\n\n{body[: policy['max_body_chars']]}"
    truncated = (
        len(title) > policy["max_title_chars"]
        or len(body) > policy["max_body_chars"]
        or len(text) > policy["max_text_chars"]
    )
    text = text[: policy["max_text_chars"]]
    route, basis = _route(title, body, truncated)
    eligible = route == "other" and not truncated
    case = {
        "case_id": f"{'pr' if 'pull_request' in row else 'issue'}-{number}",
        "input_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "source_input_sha256": digest(original),
        "updated_at": updated,
        "deterministic_route": route,
        "deterministic_labels": _labels(title),
        "rule_basis": basis,
        "eligible_model": eligible,
        "eligibility_reason": (
            "unresolved" if eligible else "truncated_input" if route == "other" else "deterministic"
        ),
        "input_truncated": truncated,
    }
    return case, text, identity, number, cast(str, row["state"])


def prepare(
    root: Path, source_revision: str, issues: Path, *, token_cache: Path | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return a controlled manifest and ephemeral unresolved-case text requests."""
    root = _plain(root)
    source = _source(root, source_revision)
    policy, policy_hash = _policy(root)
    value, issues_hash = _load(issues)
    rows = _rows(value)
    cases: list[dict[str, Any]] = []
    requests: list[dict[str, str]] = []
    identities: set[int] = set()
    numbers: set[int] = set()
    closed = 0
    budget = None
    counter = None
    models = root / "conductor/triage-models.json"
    if token_cache is not None:
        try:
            budget, counter = model.token_counter(models, token_cache)
        except Exception:
            raise RoutingError("tokenizer_preflight_unavailable") from None
    for row in rows:
        case, text, identity, number, state = _item(row, policy)
        if identity in identities or number in numbers:
            raise RoutingError("duplicate_issue_identity")
        identities.add(identity)
        numbers.add(number)
        if state == "closed":
            closed += 1
            continue
        if counter is not None:
            try:
                count = counter(text) if case["eligible_model"] else None
            except Exception:
                raise RoutingError("tokenizer_preflight_failed") from None
            case["original_token_count"] = count
            if count is not None and count > model.MAX_TOKENS:
                case.update(eligible_model=False, eligibility_reason="token_budget")
        cases.append(case)
        if case["eligible_model"]:
            requests.append(
                {"case_id": case["case_id"], "input_sha256": case["input_sha256"], "text": text}
            )
    if _policy(root)[1] != policy_hash or _source(root, source_revision) != source:
        raise RoutingError("source_changed")
    cases.sort(key=lambda row: row["case_id"])
    requests.sort(key=lambda row: row["case_id"])
    if budget and _load(models)[1] != budget["model_manifest_sha256"]:
        raise RoutingError("tokenizer_source_changed")
    manifest = {
        "schema_version": 2 if budget else 1,
        **({"token_budget": budget} if budget else {}),
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "source": source,
        "policy_sha256": policy_hash,
        "issues_sha256": issues_hash,
        "input_count": len(rows),
        "excluded_closed_count": closed,
        "collection_status": "incomplete" if len(rows) == MAX_ITEMS else "reported_page_complete",
        "snapshot_freshness": "unverified",
        "cases": cases,
    }
    _manifest(manifest)
    return manifest, {
        "schema_version": manifest["schema_version"],
        **({"models_sha256": budget["model_manifest_sha256"]} if budget else {}),
        "source_revision": source_revision,
        "policy_sha256": policy_hash,
        "cases_sha256": digest(manifest),
        "cases": requests,
    }


def _manifest(value: object) -> dict[str, Any]:
    manifest = _object(value)
    measured = manifest.get("schema_version") == 2
    if (
        set(manifest) != (MANIFEST_KEYS | {"token_budget"} if measured else MANIFEST_KEYS)
        or type(manifest.get("schema_version")) is not int
        or manifest["schema_version"] not in (1, 2)
        or manifest.get("repository") != REPOSITORY
        or type(manifest.get("repository_id")) is not int
        or manifest["repository_id"] != REPOSITORY_ID
        or not _sha(manifest.get("policy_sha256"))
        or not _sha(manifest.get("issues_sha256"))
        or type(manifest.get("input_count")) is not int
        or not 0 <= manifest["input_count"] <= MAX_ITEMS
        or type(manifest.get("excluded_closed_count")) is not int
        or not 0 <= manifest["excluded_closed_count"] <= manifest["input_count"]
        or manifest.get("snapshot_freshness") != "unverified"
        or manifest.get("collection_status")
        != ("incomplete" if manifest["input_count"] == MAX_ITEMS else "reported_page_complete")
    ):
        raise RoutingError("invalid_manifest")
    if measured:
        budget = _object(manifest["token_budget"])
        if (
            set(budget) != {"max_tokens", "model_manifest_sha256", "tokenizer_sha256"}
            or type(budget["max_tokens"]) is not int
            or budget["max_tokens"] != model.MAX_TOKENS
            or not _sha(budget["model_manifest_sha256"])
            or not _sha(budget["tokenizer_sha256"])
        ):
            raise RoutingError("invalid_token_budget")
    source = _object(manifest["source"])
    if (
        set(source) != {"revision", "working_tree_dirty", "evaluator_sha256"}
        or not _sha(source.get("revision"), 40)
        or type(source.get("working_tree_dirty")) is not bool
        or not _sha(source.get("evaluator_sha256"))
    ):
        raise RoutingError("invalid_manifest_source")
    rows = [_object(row) for row in _rows(manifest["cases"])]
    seen: set[int] = set()
    for row in rows:
        case_id, route, labels = (
            row.get("case_id"),
            row.get("deterministic_route"),
            row.get("deterministic_labels"),
        )
        count = row.get("original_token_count")
        needs_count = measured and route == "other" and row.get("input_truncated") is False
        if (needs_count and (type(count) is not int or count < 1)) or (
            not needs_count and count is not None
        ):
            raise RoutingError("invalid_token_count")
        over_limit = count is not None and count > model.MAX_TOKENS
        if (
            set(row) != (CASE_KEYS | {"original_token_count"} if measured else CASE_KEYS)
            or not isinstance(case_id, str)
            or not re.fullmatch(r"(?:issue|pr)-[1-9][0-9]{0,18}", case_id)
            or not isinstance(route, str)
            or route not in ROUTES
            or not _sha(row.get("input_sha256"))
            or not _sha(row.get("source_input_sha256"))
            or type(row.get("input_truncated")) is not bool
            or type(row.get("eligible_model")) is not bool
            or row["eligible_model"]
            != (route == "other" and not row["input_truncated"] and not over_limit)
            or row.get("eligibility_reason")
            != (
                "unresolved"
                if row["eligible_model"]
                else "token_budget"
                if over_limit
                else "truncated_input"
                if route == "other"
                else "deterministic"
            )
            or not isinstance(row.get("rule_basis"), str)
            or row["rule_basis"] not in {"title", "body", "ambiguous", "no_match", "truncated"}
            or not isinstance(labels, list)
            or any(
                not isinstance(label, str) or label not in ALLOWED_LABELS
                for label in cast(list[Any], labels)
            )
            or labels != sorted(set(cast(list[str], labels)))
        ):
            raise RoutingError("invalid_manifest_case")
        _time(row["updated_at"])
        number = _positive(int(case_id.split("-")[1]))
        if number in seen:
            raise RoutingError("duplicate_manifest_case")
        seen.add(number)
    if len(rows) + manifest["excluded_closed_count"] != manifest["input_count"]:
        raise RoutingError("invalid_manifest_counts")
    return manifest


def _prediction(case: dict[str, Any], rows: list[dict[str, Any]]) -> tuple[str, str | None]:
    if not rows:
        return "held_missing_prediction", None
    if len(rows) != 1:
        return "held_duplicate_prediction", None
    row = rows[0]
    status = row.get("status")
    keys = {"case_id", "input_sha256", "status"}
    if (
        not isinstance(status, str)
        or status not in {"ok", "unavailable", "invalid", "timeout"}
        or set(row) != (keys | {"route"} if status == "ok" else keys)
    ):
        return "held_invalid_prediction", None
    if row.get("input_sha256") != case["input_sha256"]:
        return "held_input_mismatch", None
    if status != "ok":
        return f"held_{status}", None
    route = row.get("route")
    if not isinstance(route, str) or route not in ROUTES:
        return "held_invalid_prediction", None
    return ("held_model_abstention", "other") if route == "other" else ("advisory_candidate", route)


def report(cases: Path, predictions: Path) -> dict[str, Any]:
    """Observe predictions against an exact manifest; no ground-truth or freshness claim."""
    value, _ = _load(cases)
    manifest = _manifest(value)
    cases_hash = digest(manifest)
    envelope_status = "valid"
    prediction_hash: str | None = None
    rows: list[Any] = []
    try:
        value, prediction_hash = _load(predictions)
        envelope = _object(value)
        if (
            set(envelope) != {"schema_version", "cases_sha256", "policy_sha256", "predictions"}
            or type(envelope.get("schema_version")) is not int
            or envelope["schema_version"] != 1
        ):
            raise RoutingError("invalid_predictions")
        rows = _rows(envelope["predictions"])
        if (
            envelope["cases_sha256"] != cases_hash
            or envelope["policy_sha256"] != manifest["policy_sha256"]
        ):
            envelope_status = "held_stale_predictions"
    except FileNotFoundError:
        envelope_status = "held_missing_prediction"
    except (OSError, RoutingError):
        envelope_status = "held_invalid_predictions"
    known = {row["case_id"]: row for row in manifest["cases"]}
    grouped: dict[str, list[dict[str, Any]]] = {}
    unknown = malformed = unexpected = 0
    if envelope_status == "valid":
        for raw in rows:
            if not isinstance(raw, dict):
                malformed += 1
                continue
            row = cast(dict[str, Any], raw)
            key = row.get("case_id")
            if not isinstance(key, str) or key not in known:
                unknown += 1
                continue
            if not known[key]["eligible_model"]:
                unexpected += 1
            grouped.setdefault(key, []).append(row)
    observations: list[dict[str, Any]] = []
    for case in manifest["cases"]:
        candidate: str | None = None
        if case["deterministic_route"] != "other":
            status = "deterministic"
        elif not case["eligible_model"]:
            status = f"held_{case['eligibility_reason']}"
        elif envelope_status != "valid":
            status = envelope_status
        else:
            status, candidate = _prediction(case, grouped.get(case["case_id"], []))
        observations.append({**case, "status": status, "candidate_route": candidate})
    counts = {
        "total_cases": len(observations),
        "deterministic": sum(row["status"] == "deterministic" for row in observations),
        "eligible_model": sum(row["eligible_model"] for row in observations),
        "input_holds": sum(
            row["status"] in {"held_truncated_input", "held_token_budget"} for row in observations
        ),
        "valid_candidates": sum(row["status"] == "advisory_candidate" for row in observations),
        "model_abstentions": sum(row["status"] == "held_model_abstention" for row in observations),
        "missing_predictions": sum(
            row["status"] == "held_missing_prediction" for row in observations
        ),
        "failed_predictions": sum(
            row["status"] in {"held_unavailable", "held_invalid", "held_timeout"}
            for row in observations
        ),
        "rejected_predictions": sum(
            row["status"]
            in FAILURE_STATUSES
            - {"held_missing_prediction", "held_unavailable", "held_invalid", "held_timeout"}
            for row in observations
        ),
        "unknown_predictions": unknown,
        "malformed_unbound_predictions": malformed,
        "unexpected_predictions": unexpected,
        "invalid_prediction_envelopes": int(
            envelope_status in {"held_invalid_predictions", "held_stale_predictions"}
        ),
    }
    return {
        "schema_version": 1,
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "mode": "observe_only",
        **({"token_budget": manifest["token_budget"]} if "token_budget" in manifest else {}),
        "source": manifest["source"],
        "policy_sha256": manifest["policy_sha256"],
        "cases_sha256": cases_hash,
        "predictions_sha256": prediction_hash,
        "snapshot_freshness": "not_rechecked",
        "collection_status": manifest["collection_status"],
        "counts": counts,
        "cases": observations,
        "prediction_envelope": envelope_status,
        "model_execution_verified": False,
        "accuracy_evaluated": False,
        "writes_performed": False,
        "labels_applied": [],
        "scientific_acceptance": False,
        "status_transitions": [],
    }


def check_model_receipt(observation: dict[str, Any], path: Path, requests: Path) -> None:
    """Check consistency of hosted preflight and execution, without authenticating a model."""
    raw, receipt_hash = _load(path)
    receipt = _object(raw)
    budget = _object(observation.get("token_budget"))
    request_hash = _load(requests)[1]
    tokenizers = [
        _object(asset).get("sha256")
        for asset in _rows(receipt.get("model_files"))
        if _object(asset).get("path") == "tokenizer.json"
    ]
    expected = [case for case in observation["cases"] if case["eligible_model"]]
    executed = [_object(case) for case in _rows(receipt.get("cases"))]
    if (
        receipt.get("mode") != "observe_only"
        or receipt.get("candidate_only") is not True
        or receipt.get("calibrated") is not False
        or receipt.get("models_sha256") != budget["model_manifest_sha256"]
        or tokenizers != [budget["tokenizer_sha256"]]
        or _object(receipt.get("limits")).get("max_tokens") != budget["max_tokens"]
        or receipt.get("source_revision") != observation["source"]["revision"]
        or receipt.get("requests_sha256") != request_hash
        or any(
            not _sha(receipt.get(key)) or receipt[key] != observation[key]
            for key in ("policy_sha256", "cases_sha256", "predictions_sha256")
        )
        or receipt.get("runtime_status") != ("ready" if expected else "not_requested")
        or len(executed) != len(expected)
    ):
        raise RoutingError("inconsistent_model_receipt")
    for case, metric in zip(expected, executed, strict=True):
        if (
            metric.get("status") != "ok"
            or metric.get("truncated") is not False
            or type(metric.get("token_count")) is not int
            or metric.get("token_count") != case["original_token_count"]
            or metric.get("route") != case["candidate_route"]
            or any(metric.get(k) != case[k] for k in ("case_id", "input_sha256"))
        ):
            raise RoutingError("inconsistent_case_receipt")
    observation["consistent_model_receipt_sha256"] = receipt_hash


REFERENCE_SPLITS = ("development", "calibration", "held_out")
REFERENCE_METHODS = {"agent_review", "human_review", "mixed_review", "synthetic_control"}
REFERENCE_FLAGS = {
    "independent_review_claimed",
    "human_review_claimed",
    "candidate_predictions_seen",
    "baseline_code_seen",
    "implementation_participation",
}


def _reference(
    value: object, observation: dict[str, Any]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Validate declared annotations; their provenance is not authenticated here."""
    reference = _object(value)
    if (
        set(reference)
        != {
            "schema_version",
            "repository",
            "repository_id",
            "scope",
            "cases_sha256",
            "policy_sha256",
            "frozen_at",
            "temporal_cutoffs",
            "provenance",
            "records",
        }
        or type(reference.get("schema_version")) is not int
        or reference["schema_version"] != 1
        or reference.get("repository") != REPOSITORY
        or type(reference.get("repository_id")) is not int
        or reference["repository_id"] != REPOSITORY_ID
        or reference.get("scope") != "current_open_issue_pr_snapshot"
        or reference.get("cases_sha256") != observation["cases_sha256"]
        or reference.get("policy_sha256") != observation["policy_sha256"]
    ):
        raise RoutingError("invalid_reference_identity")
    frozen = _time(reference["frozen_at"])
    cutoffs = _object(reference["temporal_cutoffs"])
    if set(cutoffs) != {"development_end", "calibration_end"}:
        raise RoutingError("invalid_reference_cutoffs")
    development = _time(cutoffs["development_end"])
    calibration = _time(cutoffs["calibration_end"])
    if not development < calibration <= frozen:
        raise RoutingError("invalid_reference_temporal_order")
    provenance = _object(reference["provenance"])
    if (
        set(provenance) != {"annotation_method", *REFERENCE_FLAGS}
        or not isinstance(provenance.get("annotation_method"), str)
        or provenance["annotation_method"] not in REFERENCE_METHODS
        or any(type(provenance.get(key)) is not bool for key in REFERENCE_FLAGS)
    ):
        raise RoutingError("invalid_reference_provenance")
    cases = {row["case_id"]: row for row in observation["cases"]}
    records = [_object(row) for row in _rows(reference["records"])]
    if not records or len(records) != len(cases):
        raise RoutingError("reference_case_count_mismatch")
    seen: set[str] = set()
    families: dict[str, str] = {}
    for row in records:
        if set(row) != {
            "case_id",
            "input_sha256",
            "source_input_sha256",
            "updated_at",
            "family_id",
            "split",
            "annotation_status",
            "expected_route",
        }:
            raise RoutingError("invalid_reference_fields")
        case_id = row["case_id"]
        if not isinstance(case_id, str) or case_id not in cases or case_id in seen:
            raise RoutingError("invalid_reference_case")
        seen.add(case_id)
        case = cases[case_id]
        if any(
            row[key] != case[key] for key in ("input_sha256", "source_input_sha256", "updated_at")
        ):
            raise RoutingError("stale_reference_case")
        updated = _time(row["updated_at"])
        split = (
            "development"
            if updated <= development
            else "calibration"
            if updated <= calibration
            else "held_out"
        )
        if row["split"] != split or updated > frozen:
            raise RoutingError("invalid_reference_split")
        family = row["family_id"]
        if not isinstance(family, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", family
        ):
            raise RoutingError("invalid_reference_family")
        if family in families and families[family] != split:
            raise RoutingError("reference_family_crosses_split")
        families[family] = split
        status, expected = row["annotation_status"], row["expected_route"]
        if (
            status not in ("adjudicated", "unresolved")
            or (
                status == "adjudicated"
                and (not isinstance(expected, str) or expected not in ROUTES)
            )
            or (status == "unresolved" and expected is not None)
        ):
            raise RoutingError("invalid_reference_annotation")
        if split == "held_out" and provenance["candidate_predictions_seen"]:
            raise RoutingError("held_out_reference_exposed")
    return reference, records


def _agreement(numerator: int, denominator: int) -> dict[str, int | float | None]:
    return {
        "numerator": numerator,
        "denominator": denominator,
        "rate": numerator / denominator if denominator else None,
    }


def _route_metrics(
    records: list[dict[str, Any]], predictions: dict[str, str | None]
) -> dict[str, Any]:
    """Keep unresolved references and missing predictions in cohort accounting."""
    confusion: dict[str, dict[str, int]] = {
        route: dict.fromkeys((*ROUTES, "missing"), 0) for route in (*ROUTES, "unresolved")
    }
    for row in records:
        expected = row["expected_route"] or "unresolved"
        actual = predictions[row["case_id"]]
        confusion[expected][actual or "missing"] += 1
    resolved = sum(row["annotation_status"] == "adjudicated" for row in records)
    correct = sum(confusion[route][route] for route in ROUTES)
    per_route: dict[str, Any] = {}
    for route in ROUTES:
        tp = confusion[route][route]
        fp = sum(confusion[expected][route] for expected in ROUTES if expected != route)
        fn = sum(confusion[route].values()) - tp
        per_route[route] = {
            "support": tp + fn,
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "unresolved_reference_predictions": confusion["unresolved"][route],
            "precision": _agreement(tp, tp + fp),
            "recall": _agreement(tp, tp + fn),
        }
    observed = [predictions[row["case_id"]] for row in records]
    return {
        "eligible_count": len(records),
        "adjudicated_count": resolved,
        "unresolved_count": len(records) - resolved,
        "missing_count": observed.count(None),
        "abstained_count": observed.count("other"),
        "suggested_count": sum(value is not None and value != "other" for value in observed),
        "reference_agreement": _agreement(correct, resolved),
        "cohort_agreement": _agreement(correct, len(records)),
        "per_route": per_route,
        "confusion": confusion,
    }


def evaluate(cases: Path, predictions: Path, reference_path: Path) -> dict[str, Any]:
    """Compare exact snapshots with declared references without qualifying label writes."""
    observation = report(cases, predictions)
    raw, reference_hash = _load(reference_path)
    reference, records = _reference(raw, observation)
    observed = {row["case_id"]: row for row in observation["cases"]}
    rules = {case_id: row["deterministic_route"] for case_id, row in observed.items()}
    model = {
        case_id: (
            row["candidate_route"]
            if row["status"] in {"advisory_candidate", "held_model_abstention"}
            else None
        )
        for case_id, row in observed.items()
    }
    combined = {
        case_id: rules[case_id] if row["status"] == "deterministic" else model[case_id]
        for case_id, row in observed.items()
    }

    def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        residual = [row for row in rows if observed[row["case_id"]]["eligible_model"]]
        paired = {"improved": 0, "regressed": 0, "unchanged": 0, "unresolved": 0}
        for row in rows:
            if row["annotation_status"] == "unresolved":
                paired["unresolved"] += 1
                continue
            case_id, expected = row["case_id"], row["expected_route"]
            before, after = rules[case_id] == expected, combined[case_id] == expected
            disposition = (
                "improved" if after > before else "regressed" if after < before else "unchanged"
            )
            paired[disposition] += 1
        return {
            "family_count": len({row["family_id"] for row in rows}),
            "rules_all": _route_metrics(rows, rules),
            "model_residual": _route_metrics(residual, model),
            "combined_all": _route_metrics(rows, combined),
            "paired_reference_agreement": paired,
        }

    return {
        "schema_version": 1,
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "mode": "observe_only",
        "scope": reference["scope"],
        "source": observation["source"],
        "evaluator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases_sha256": observation["cases_sha256"],
        "policy_sha256": observation["policy_sha256"],
        "predictions_sha256": observation["predictions_sha256"],
        "reference_sha256": reference_hash,
        "reference_frozen_at": reference["frozen_at"],
        "reference_freeze_verified": False,
        "snapshot_freshness": observation["snapshot_freshness"],
        "collection_status": observation["collection_status"],
        "declared_provenance": reference["provenance"],
        "temporal_cutoffs": reference["temporal_cutoffs"],
        "temporal_basis": "snapshot_updated_at_not_original_triage_time",
        "closed_items_evaluated": False,
        "overall": summary(records),
        "by_split": {
            split: summary([row for row in records if row["split"] == split])
            for split in REFERENCE_SPLITS
        },
        "observation_counts": observation["counts"],
        "metric_scope": "agreement_with_declared_annotations_not_verified_ground_truth",
        "precision_recall_scope": "adjudicated_references_only_unresolved_counts_retained",
        "reference_comparison_performed": True,
        "independence_verified": False,
        "held_out_performance_verified": False,
        "model_execution_verified": False,
        "resources_evaluated": False,
        "qualification_status": "not_established",
        "label_activation_authorized": False,
        "writes_performed": False,
        "labels_applied": [],
        "scientific_acceptance": False,
        "status_transitions": [],
    }


def _evaluation_output_preflight(
    cases: Path, predictions: Path, reference: Path, output: Path
) -> None:
    """Reject aliased documents before either report can replace an input."""
    output = _plain(output)
    paths = [
        _plain(path)
        for path in (
            cases,
            predictions,
            reference,
            output / "routing-evaluation.json",
            output / "routing-evaluation.md",
        )
    ]
    for index, left in enumerate(paths):
        for right in paths[index + 1 :]:
            if left == right:
                raise RoutingError("aliased_evaluation_paths")
            try:
                left.stat()
                right.stat()
            except FileNotFoundError:
                continue
            if left.samefile(right):
                raise RoutingError("aliased_evaluation_paths")


def render_evaluation_markdown(evaluation: dict[str, Any]) -> str:
    lines = [
        "# Routing reference comparison",
        "",
        "Agreement uses declared annotations; independent validation is not established.",
        "Current snapshot times do not establish original triage-time inputs.",
        "Missing predictions and unresolved references remain in cohort accounting.",
        "No label application or scientific acceptance is authorised.",
        "",
        "| Split | Method | Eligible | Adjudicated | Missing | Abstained | Agreements |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    groups = {"all": evaluation["overall"], **evaluation["by_split"]}
    for split, group in groups.items():
        for method in ("rules_all", "model_residual", "combined_all"):
            row = group[method]
            lines.append(
                f"| {split} | {method} | {row['eligible_count']} | "
                f"{row['adjudicated_count']} | {row['missing_count']} | "
                f"{row['abstained_count']} | {row['reference_agreement']['numerator']} |"
            )
    return "\n".join(lines) + "\n"


def render_markdown(observation: dict[str, Any]) -> str:
    counts = observation["counts"]
    lines = [
        "# Advisory routing observation",
        "",
        "Routes are suggestions. Model accuracy and current snapshot freshness were not evaluated.",
        "No labels, issue states, workflows or scientific milestones were changed.",
        "",
        "| Observation | Count |",
        "| --- | --- |",
    ]
    lines.extend(f"| {name.replace('_', ' ')} | {value} |" for name, value in counts.items())
    lines.extend(
        ["", "| Case | Deterministic route | Candidate | Status |", "| --- | --- | --- | --- |"]
    )
    for row in observation["cases"]:
        lines.append(
            f"| {row['case_id']} | {row['deterministic_route']} | "
            f"{row['candidate_route'] or 'none'} | {row['status']} |"
        )
    return "\n".join(lines) + "\n"


def _write(output: Path, name: str, content: bytes) -> None:
    output = _plain(output)
    output.mkdir(parents=True, exist_ok=True)
    target = _plain(output / name)
    target.write_bytes(content)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--root", type=Path, required=True)
    prepare_parser.add_argument("--source-revision", required=True)
    prepare_parser.add_argument("--issues", type=Path, required=True)
    prepare_parser.add_argument("--token-cache", type=Path)
    prepare_parser.add_argument("--output-dir", type=Path, required=True)
    for name in ("report", "evaluate"):
        report_parser = commands.add_parser(name)
        report_parser.add_argument("--cases", type=Path, required=True)
        report_parser.add_argument("--predictions", type=Path, required=True)
        report_parser.add_argument("--output-dir", type=Path, required=True)
        if name == "evaluate":
            report_parser.add_argument("--reference", type=Path, required=True)
        else:
            report_parser.add_argument("--model-receipt", type=Path)
            report_parser.add_argument("--requests", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            root = _plain(args.root)
            output = _plain(args.output_dir)
            if output.is_relative_to(root):
                raise RoutingError("ephemeral_output_inside_checkout")
            manifest, requests = prepare(
                root, args.source_revision, args.issues, token_cache=args.token_cache
            )
            _write(output, "cases.json", canonical(manifest) + b"\n")
            _write(output, "requests.json", canonical(requests) + b"\n")
            return 0
        if args.command == "evaluate":
            _evaluation_output_preflight(
                args.cases, args.predictions, args.reference, args.output_dir
            )
            evaluation = evaluate(args.cases, args.predictions, args.reference)
            _write(args.output_dir, "routing-evaluation.json", canonical(evaluation) + b"\n")
            _write(
                args.output_dir,
                "routing-evaluation.md",
                render_evaluation_markdown(evaluation).encode(),
            )
            counts = evaluation["observation_counts"]
        else:
            observation = report(args.cases, args.predictions)
            if args.model_receipt or args.requests:
                try:
                    if not (args.model_receipt and args.requests):
                        raise RoutingError("incomplete_receipt_arguments")
                    check_model_receipt(observation, args.model_receipt, args.requests)
                except (OSError, RoutingError):
                    observation["consistent_model_receipt_sha256"] = None
            _write(args.output_dir, "routing-observation.json", canonical(observation) + b"\n")
            _write(args.output_dir, "routing-observation.md", render_markdown(observation).encode())
            counts = observation["counts"]
            if (args.model_receipt or args.requests) and not observation[
                "consistent_model_receipt_sha256"
            ]:
                print("Routing model receipt is missing or inconsistent.", file=sys.stderr)
                return 1
        return int(
            any(
                counts[key]
                for key in (
                    "missing_predictions",
                    "failed_predictions",
                    "rejected_predictions",
                    "unknown_predictions",
                    "malformed_unbound_predictions",
                    "unexpected_predictions",
                    "invalid_prediction_envelopes",
                )
            )
        )
    except (OSError, RoutingError, ValueError, UnicodeError) as error:
        _ = error
        print("Routing observation unavailable: invalid or inaccessible input.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
