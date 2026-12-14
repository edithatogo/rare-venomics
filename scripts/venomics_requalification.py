"""Apply one reviewed execution addendum without rewriting either scientific freeze."""

from __future__ import annotations

import gzip
import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

QUALIFICATION = "research/qualification/venomics-rerun-2026-12-14"
ADDENDUM = QUALIFICATION + "/execution-bindings.json"
REVIEW = QUALIFICATION + "/independent-review.json"
COMMON_CHANGES = {
    "tools/hf-release/publisher.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    "scripts/venomics_first_results.py",
}
LANES: dict[str, dict[str, Any]] = {
    "first-results": {
        "analysis": "research/analyses/venomics-first-results-2026-12-11",
        "release": "research/releases/2026-12-11-venomics-first-results",
        "changes": COMMON_CHANGES
        | {
            ".github/workflows/venomics-first-results.yml",
            "scripts/tests/test_venomics_first_results.py",
        },
        "outputs": {
            "v01/results.json",
            "bothrops/results.json",
            "t06/receipt.json",
            "t06/feature-response.csv",
            "t06/excluded-features.csv",
        },
    },
    "vit": {
        "analysis": "research/analyses/venomics-vit-pilot-2026-12-11",
        "release": "research/releases/2026-12-11-venomics-vit-results",
        "changes": COMMON_CHANGES
        | {
            "scripts/venomics_vit_run.py",
            ".github/workflows/venomics-vit-results.yml",
            "scripts/tests/test_venomics_vit_run.py",
        },
        "outputs": {"receipt.json", "feature-response.csv", "excluded-features.csv"},
    },
}
ORIGINAL_FREEZES = {
    "first-results": "0e27a53c9466e114618d4c80fed246c1d04dec0ac771f14a15e20812bcf3f98a",
    "vit": "24b6b45d3a0c50900d7d7f538e2466d37ce5129664a3458d262bdedf61f4c016",
}
ORIGINAL_EXECUTIONS = {
    "first-results": "56e20128bfddb78c4b8424d409af80f65461e7b83028fe3a530072afc52752c8",
    "vit": "61569b4eb88febb5dd79bf879bfdc03665c8ce4e4cf31d29645b1f6bb087b656",
}
SUPPORT = {
    "scripts/venomics_requalification.py",
    "scripts/tests/test_venomics_requalification.py",
    "scripts/tests/test_venomics_first_results.py",
    "scripts/tests/test_venomics_vit_run.py",
    QUALIFICATION + "/README.md",
    QUALIFICATION + "/dependency-review.json",
    REVIEW,
}
REVIEWED_CODE: set[str] = {name for lane in LANES.values() for name in lane["changes"]} | {
    name for name in SUPPORT if name.startswith("scripts/")
}


class QualificationError(ValueError):
    """A repository-owned diagnostic containing no source or provider text."""


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_owned(root: Path, name: str) -> bytes:
    if not re.fullmatch(r"[A-Za-z0-9.][A-Za-z0-9._/-]*", name) or any(
        part in {"", ".", ".."} for part in name.split("/")
    ):
        raise QualificationError("invalid_repository_path")
    path = root.absolute() / name
    if path.is_symlink() or path.resolve() != path:
        raise QualificationError("linked_repository_path")
    return path.read_bytes()


def read_addendum(root: Path) -> dict[str, Any]:
    value: dict[str, Any] = json.loads(read_owned(root, ADDENDUM))
    if (
        set(value) != {"schema_version", "status", "scope", "lanes", "support_bindings"}
        or value["schema_version"] != 1
        or value["status"] != "reviewed_for_bounded_replay"
        or value["scope"] != "execution_only_original_science_unchanged"
        or set(value["lanes"]) != set(LANES)
        or set(value["support_bindings"]) != SUPPORT
    ):
        raise QualificationError("invalid_execution_addendum")
    for name, pin in value["support_bindings"].items():
        if sha256(read_owned(root, name)) != pin:
            raise QualificationError("support_binding_changed")
    review = json.loads(read_owned(root, REVIEW))
    if (
        review.get("decision") != "accepted_for_bounded_replay"
        or review.get("scope") != value["scope"]
        or set(review.get("reviewed_sha256", {})) != REVIEWED_CODE
        or set(review.get("reviewers", {})) != {"method", "dependency", "scope"}
        or any(v.get("decision") != "accepted" for v in review["reviewers"].values())
    ):
        raise QualificationError("independent_execution_review_missing")
    for name, pin in review["reviewed_sha256"].items():
        if sha256(read_owned(root, name)) != pin:
            raise QualificationError("independent_review_binding_changed")
    return value


def historical_outputs(root: Path, lane: str) -> dict[str, Any]:
    """Anchor scientific expectations in the unchanged original execution inventory."""
    raw = read_owned(root, str(LANES[lane]["release"]) + "/execution.json")
    if sha256(raw) != ORIGINAL_EXECUTIONS[lane]:
        raise QualificationError("original_execution_inventory_changed")
    outputs = {entry["path"]: entry for entry in json.loads(raw)["outputs"]}
    if set(outputs) != LANES[lane]["outputs"]:
        raise QualificationError("original_output_family_changed")
    return outputs


def validate_bindings(root: Path, lane: str, freeze: dict[str, Any]) -> None:
    """Accept only original bytes or the finite, exact reviewed execution delta."""
    spec = LANES[lane]
    raw = read_owned(root, str(spec["analysis"]) + "/freeze.json")
    if sha256(raw) != ORIGINAL_FREEZES[lane] or json.loads(raw) != freeze:
        raise QualificationError("original_freeze_changed")
    observed = {name: sha256(read_owned(root, name)) for name in freeze["code_and_evidence"]}
    changed = {name for name, pin in observed.items() if pin != freeze["code_and_evidence"][name]}
    if not changed:
        return
    if changed != spec["changes"]:
        raise QualificationError("unreviewed_code_or_evidence_change")
    record = read_addendum(root)["lanes"][lane]
    if (
        set(record) != {"original_freeze_sha256", "execution_changes", "historical_outputs"}
        or record["original_freeze_sha256"] != ORIGINAL_FREEZES[lane]
        or set(record["execution_changes"]) != changed
        or set(record["historical_outputs"]) != spec["outputs"]
    ):
        raise QualificationError("invalid_lane_binding")
    for name, pins in record["execution_changes"].items():
        if pins != {"before": freeze["code_and_evidence"][name], "after": observed[name]}:
            raise QualificationError("execution_delta_changed")
    historical = historical_outputs(root, lane)
    for name, pin in record["historical_outputs"].items():
        suffix = ".gz" if name.endswith(".csv") else ""
        expected_path = str(spec["release"]) + "/payloads/" + name + suffix
        if set(pin) != {"reference_path", "stored_sha256", "sha256", "size_bytes"} or (
            pin["reference_path"] != expected_path
        ):
            raise QualificationError("invalid_historical_output_binding")
        stored = read_owned(root, expected_path)
        payload = gzip.decompress(stored) if suffix else stored
        if (
            sha256(stored) != pin["stored_sha256"]
            or sha256(payload) != pin["sha256"]
            or len(payload) != pin["size_bytes"]
            or pin["sha256"] != historical[name]["sha256"]
            or pin["size_bytes"] != historical[name]["size_bytes"]
        ):
            raise QualificationError("historical_output_changed")


def identity(root: Path, lane: str) -> dict[str, Any]:
    """Describe the separately validated binding; this function never grants admission."""
    addendum = root / ADDENDUM
    return {
        "lane": lane,
        "original_freeze_sha256": ORIGINAL_FREEZES[lane],
        "execution_addendum_sha256": sha256(read_owned(root, ADDENDUM))
        if addendum.exists()
        else None,
        "new_scientific_freeze": False,
    }


def preflight(
    root: Path,
    lane: str,
    reader: Callable[[Path], dict[str, Any]],
    receipt_path: Path,
) -> dict[str, Any]:
    """Retain a sanitized receipt even when qualification rejects before acquisition."""
    if receipt_path.resolve().is_relative_to(root.resolve()) or receipt_path.exists():
        raise QualificationError("qualification_receipt_requires_new_external_path")
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "lane": lane,
        "status": "failed",
        "input_acquisition_started": False,
        "scientific_execution_started": False,
    }
    try:
        freeze = reader(root)
        receipt.update(identity(root, lane))
        receipt["status"] = "passed"
        return freeze
    except Exception as error:
        receipt["error_type"] = type(error).__name__
        # Never retain exception text, which could include source/provider content.
        receipt["diagnostic"] = (
            str(error)
            if isinstance(error, QualificationError)
            else "frozen_execution_qualification_rejected"
        )
        raise
    finally:
        with receipt_path.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


def compare_outputs(root: Path, lane: str, output: Path) -> dict[str, Any]:
    """Require exact historical scientific bytes; execution metadata stays separate."""
    record = read_addendum(root)["lanes"][lane]
    historical = historical_outputs(root, lane)
    if set(record["historical_outputs"]) != set(historical):
        raise QualificationError("replay_oracle_family_changed")
    names = {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()}
    if names != LANES[lane]["outputs"] or any(p.is_symlink() for p in output.rglob("*")):
        raise QualificationError("replay_output_family_changed")
    compared: list[dict[str, Any]] = []
    for name, pin in sorted(historical.items()):
        raw = read_owned(output, name)
        if (
            len(raw) != pin["size_bytes"]
            or sha256(raw) != pin["sha256"]
            or pin["sha256"] != record["historical_outputs"][name]["sha256"]
            or pin["size_bytes"] != record["historical_outputs"][name]["size_bytes"]
        ):
            raise QualificationError("scientific_output_differs_from_historical_result")
        compared.append({"path": name, "size_bytes": len(raw), "sha256": sha256(raw)})
    return {"status": "identical", "comparison": "exact_bytes", "outputs": compared}
