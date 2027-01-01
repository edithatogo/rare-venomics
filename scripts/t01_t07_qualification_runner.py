#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic CLI runner and intake-manifest gate for T01 and T07 qualification suites."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, TypedDict, cast

from qualification_manifest import (
    MISSING_DECISION,
    CohortControls,
    SharedControlPair,
    cohort_controls,
    declared_guard,
    loads_strict_json,
    read_manifest,
    shared_pairs,
)

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-T01-T07-HOSTED-QUALIFICATION-01"
QUALIFICATION_RECEIPT_NAME: Final[str] = "t01-t07-qualification-receipt.json"
INTAKE_MANIFEST_RECEIPT_NAME: Final[str] = "t01-t07-intake-manifest-receipt.json"
DEFAULT_STAGE_TIMEOUT_S: Final[float] = 120.0

HEX_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")
TOP_LEVEL_PASS_FLAGS: Final[tuple[str, ...]] = (
    "all_checks_passed",
    "passed",
    "audit_passed",
    "qualification_passed",
)
PUBLIC_DATA_RIGHTS: Final[frozenset[str]] = frozenset(
    {"public", "public_only", "public-only", "open_public", "open-public"}
)
FORBIDDEN_RIGHTS_TOKENS: Final[tuple[str, ...]] = (
    "restricted",
    "controlled",
    "clinical",
    "private",
    "dbgap",
    "ega",
    "phi",
    "pii",
    "confidential",
    "internal",
)
ELIGIBLE_OPEN_SPDX_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "CC0-1.0",
        "CC-BY-4.0",
        "CC-BY-3.0",
        "CC-BY-SA-4.0",
        "Apache-2.0",
        "MIT",
        "BSD-3-Clause",
        "BSD-2-Clause",
        "ISC",
        "OGL-UK-3.0",
        "Unlicense",
        "0BSD",
    }
)
HARD_REJECTED_LICENSES: Final[frozenset[str]] = frozenset(
    {
        "proprietary",
        "restricted",
        "confidential",
        "internal",
        "private",
        "unknown",
        "unspecified",
        "none",
        "noassertion",
        "all-rights-reserved",
        "all rights reserved",
    }
)
HARD_REJECTED_LICENSE_SUBSTRINGS: Final[tuple[str, ...]] = (
    "nonredistributable",
    "non-redistributable",
    "non_redistributable",
    "proprietary",
    "restricted",
    "noassertion",
    "controlled",
    "clinical",
    "private",
    "dbgap",
    "ega",
)
PROHIBITED_TEXT_MARKERS: Final[tuple[str, ...]] = (
    "private_clinical_narrative",
    "private clinical narrative",
    "patient_level_record",
    "patient-level record",
    "restricted_human_data",
    "restricted human data",
    "controlled_access",
    "controlled-access",
    "non-redistributable",
    "nonredistributable",
    "dbgap",
)
FORBIDDEN_BOOL_FIELDS: Final[tuple[str, ...]] = (
    "contains_clinical_data",
    "contains_restricted_data",
    "real_clinical_data",
    "private_data",
    "controlled_access",
    "contains_phi",
    "contains_pii",
)
ALLOWED_RIGHTS_DECISION_KEYS: Final[frozenset[str]] = frozenset(
    {"status", "redistributable", "review_ref", "reviewer", "reviewed_at"}
)
ALLOWED_MANIFEST_KEYS: Final[frozenset[str]] = frozenset(
    {
        "schema_version",
        "manifest_id",
        "protocol_sha256",
        "data_rights",
        "access_tier",
        "public_only",
        "license",
        "source_rights_decision",
        "shared_control_guard",
        "shared_control_guard_method",
        "cohorts",
        "promotes_t01_results",
        "promotes_t07_results",
        "promotes_scientific_milestone",
        *FORBIDDEN_BOOL_FIELDS,
    }
)
ALLOWED_COHORT_KEYS: Final[frozenset[str]] = frozenset(
    {
        "cohort_id",
        "disease",
        "disease_ontology_id",
        "study_accession",
        "platform",
        "tissue",
        "genome_build",
        "data_rights",
        "access_tier",
        "license",
        "source_rights_decision",
        "control_sample_ids",
        *FORBIDDEN_BOOL_FIELDS,
    }
)

SuiteChoice = Literal["all", "t01", "t07"]
TrackName = Literal["t01", "t07"]
OutputMode = Literal[
    "t01_output_dir",
    "out_dir",
    "qualify_out_dir",
    "repo_root_output_file",
]
StageStatus = Literal["passed", "failed", "error"]


@dataclass(frozen=True)
class StageSpec:
    """Declarative specification for a single T01 or T07 qualification stage."""

    name: str
    track: TrackName
    script_relpath: str
    output_mode: OutputMode


STAGE_SPECS: Final[tuple[StageSpec, ...]] = (
    StageSpec(
        name="t01_multidisease_intake",
        track="t01",
        script_relpath="scripts/t01_multidisease_intake.py",
        output_mode="t01_output_dir",
    ),
    StageSpec(
        name="t07_backend_parity_audit",
        track="t07",
        script_relpath="scripts/t07_backend_parity_audit.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t07_inference_parity_audit",
        track="t07",
        script_relpath="scripts/t07_inference_parity_audit.py",
        output_mode="qualify_out_dir",
    ),
    StageSpec(
        name="t07_sesame_parity_audit",
        track="t07",
        script_relpath="scripts/t07_sesame_parity_audit.py",
        output_mode="repo_root_output_file",
    ),
)


class ArtifactDigest(TypedDict):
    """SHA-256 digest and size metadata for an emitted stage artifact."""

    path: str
    sha256: str
    bytes: int


class StageReceipt(TypedDict):
    """Execution and verification summary for one qualification stage."""

    stage: str
    track: TrackName
    script: str
    status: StageStatus
    exit_code: int | None
    runtime_s: float
    artifacts: list[ArtifactDigest]
    json_artifacts_verified: int
    promotion_flags_checked: int
    violations: list[str]
    error: str | None


class QualificationReceipt(TypedDict):
    """Top-level receipt emitted by the qualify subcommand."""

    schema_version: int
    work_package_id: str
    mode: Literal["qualify"]
    suite: SuiteChoice
    stage_count: int
    passed_stage_count: int
    failed_stage_count: int
    all_stages_passed: bool
    strict_json_verified: bool
    promotes_t01_results: Literal[False]
    promotes_t07_results: Literal[False]
    promotes_scientific_milestone: Literal[False]
    stages: list[StageReceipt]


class IntakeManifestReceipt(TypedDict):
    """Top-level receipt emitted by the check-intake-manifest subcommand."""

    schema_version: int
    scientific_admission: Literal[False]
    work_package_id: str
    mode: Literal["check-intake-manifest"]
    expected_sha256: str | None
    actual_sha256: str | None
    sha256_matched: bool
    strict_json_verified: bool
    protocol_sha256: str | None
    data_rights: str | None
    license: str | None
    cohort_count: int
    admitted_for_hosted_execution: bool
    violations: list[str]
    shared_control_pairs: list[SharedControlPair]
    promotes_t01_results: Literal[False]
    promotes_t07_results: Literal[False]
    promotes_scientific_milestone: Literal[False]


def dumps_strict_json(payload: object) -> str:
    """Serialize payload as strict RFC 8259 JSON without non-finite floats."""
    return json.dumps(payload, indent=2, allow_nan=False) + "\n"


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hexadecimal SHA-256 digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def is_valid_sha256_hex(value: str) -> bool:
    """Return True iff value is a 64-character hexadecimal SHA-256 digest."""
    return HEX_SHA256_RE.fullmatch(value) is not None


def _is_non_empty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _as_dict(value: object) -> dict[str, object] | None:
    if isinstance(value, dict):
        return cast(dict[str, object], value)
    return None


def _as_list(value: object) -> list[object] | None:
    if isinstance(value, list):
        return cast(list[object], value)
    return None


def find_promotion_violations(
    payload: object,
    *,
    prefix: str = "",
) -> tuple[int, list[str]]:
    """Recursively verify every promotion key in a JSON payload is strictly False."""
    checked = 0
    violations: list[str] = []
    if isinstance(payload, Mapping):
        mapping_val = cast(Mapping[object, object], payload)
        for raw_key, item in mapping_val.items():
            key = str(raw_key)
            key_path = f"{prefix}.{key}" if prefix else key
            key_lower = key.lower()
            if "promote" in key_lower or "promotion" in key_lower:
                checked += 1
                if item is not False:
                    violations.append(f"promotion_flag_violation:{key_path}={item!r}")
            sub_checked, sub_violations = find_promotion_violations(item, prefix=key_path)
            checked += sub_checked
            violations.extend(sub_violations)
    elif isinstance(payload, list):
        seq_val = cast(Sequence[object], payload)
        for index, item in enumerate(seq_val):
            item_path = f"{prefix}[{index}]"
            sub_checked, sub_violations = find_promotion_violations(item, prefix=item_path)
            checked += sub_checked
            violations.extend(sub_violations)
    return checked, violations


def _validate_t01_multidisease_outcomes(
    parsed_by_name: Mapping[str, object],
    sha256_by_name: Mapping[str, str],
) -> list[str]:
    """Verify receipt, review, scenario dispositions, and non-admission invariants for T01."""
    violations: list[str] = []
    receipt = _as_dict(parsed_by_name.get("receipt.json"))
    if receipt is None:
        violations.append("stage_outcome_missing_artifact:receipt.json")
    else:
        if receipt.get("all_checks_passed") is not True:
            violations.append("stage_outcome_failed:t01_multidisease_intake:all_checks_passed")
        if receipt.get("admits_real_cohorts") is not False:
            violations.append("stage_outcome_failed:t01_multidisease_intake:admits_real_cohorts")
        if receipt.get("promotes_t01") is not False:
            violations.append("stage_outcome_failed:t01_multidisease_intake:promotes_t01")
        scenario_count = receipt.get("scenario_count")
        passed_count = receipt.get("passed_scenario_count")
        scenarios = _as_dict(receipt.get("scenarios"))
        if (
            not _is_strict_int(scenario_count)
            or cast(int, scenario_count) <= 0
            or passed_count != scenario_count
            or scenarios is None
            or len(scenarios) != cast(int, scenario_count)
        ):
            violations.append("stage_outcome_failed:t01_multidisease_intake:scenario_counts")
        else:
            for name, raw_sc in scenarios.items():
                sc = _as_dict(raw_sc)
                res = _as_dict(sc.get("result")) if sc is not None else None
                if (
                    sc is None
                    or sc.get("check_passed") is not True
                    or not _is_non_empty_str(sc.get("expected_disposition"))
                    or sc.get("observed_disposition") != sc.get("expected_disposition")
                    or res is None
                    or res.get("admits_real_cohorts") is not False
                    or res.get("promotes_t01") is not False
                ):
                    violations.append(f"stage_outcome_failed:t01_multidisease_intake:{name}")

    review = _as_dict(parsed_by_name.get("review.json"))
    if review is None:
        violations.append("stage_outcome_missing_artifact:review.json")
    else:
        if review.get("review_status") != "no_blocking_findings":
            violations.append("stage_outcome_failed:t01_multidisease_intake:review_status")
        if (
            review.get("admits_real_cohorts") is not False
            or review.get("promotes_t01") is not False
        ):
            violations.append("stage_outcome_failed:t01_multidisease_intake:review_flags")
        expected_receipt_sha = sha256_by_name.get("receipt.json")
        if expected_receipt_sha is None or review.get("receipt_sha256") != expected_receipt_sha:
            violations.append("stage_outcome_failed:t01_multidisease_intake:review_receipt_sha256")
        outcomes = _as_list(review.get("scenario_outcomes"))
        if not outcomes:
            violations.append("stage_outcome_failed:t01_multidisease_intake:review_outcomes")
        else:
            for idx, raw_out in enumerate(outcomes):
                out = _as_dict(raw_out)
                if (
                    out is None
                    or out.get("check_passed") is not True
                    or not _is_non_empty_str(out.get("expected_disposition"))
                    or out.get("observed_disposition") != out.get("expected_disposition")
                ):
                    violations.append(
                        f"stage_outcome_failed:t01_multidisease_intake:review_outcomes[{idx}]"
                    )

    return violations


def _validate_t07_backend_parity_outcomes(
    parsed_by_name: Mapping[str, object],
) -> list[str]:
    """Verify method-spec and scenario parity dispositions for t07_backend_parity_audit."""
    violations: list[str] = []
    method_spec = _as_dict(parsed_by_name.get("method-spec.json"))
    if method_spec is None:
        violations.append("stage_outcome_missing_artifact:method-spec.json")
    elif (
        method_spec.get("promotes_t07_results") is not False
        or method_spec.get("admits_real_cohorts") is not False
    ):
        violations.append("stage_outcome_failed:t07_backend_parity_audit:method_spec_flags")

    report = _as_dict(parsed_by_name.get("t07-backend-parity-qualification.json"))
    if report is None:
        violations.append("stage_outcome_missing_artifact:t07-backend-parity-qualification.json")
        return violations

    if report.get("all_checks_passed") is not True:
        violations.append("stage_outcome_failed:t07_backend_parity_audit:all_checks_passed")
    if (
        report.get("promotes_t07_results") is not False
        or report.get("admits_real_cohorts") is not False
    ):
        violations.append("stage_outcome_failed:t07_backend_parity_audit:report_flags")

    scenarios = _as_dict(report.get("scenarios"))
    if not scenarios:
        violations.append("stage_outcome_failed:t07_backend_parity_audit:empty_scenarios")
    else:
        for name, raw_sc in scenarios.items():
            sc = _as_dict(raw_sc)
            audit = _as_dict(sc.get("audit")) if sc is not None else None
            if (
                sc is None
                or sc.get("check_passed") is not True
                or not _is_non_empty_str(sc.get("expected_disposition"))
                or sc.get("observed_disposition") != sc.get("expected_disposition")
                or audit is None
                or audit.get("promotes_t07_results") is not False
                or audit.get("admits_real_cohorts") is not False
            ):
                violations.append(f"stage_outcome_failed:t07_backend_parity_audit:{name}")

    return violations


def _validate_control_group(
    group_obj: object,
    *,
    stage_name: str,
    group_name: str,
    group_pass_key: str,
    item_pass_keys: tuple[str, ...],
) -> list[str]:
    """Validate a structured control group with aggregate pass flag and per-control predicates."""
    violations: list[str] = []
    group = _as_dict(group_obj)
    if group is None or group.get(group_pass_key) is not True:
        return [f"stage_outcome_failed:{stage_name}:{group_name}.{group_pass_key}"]

    controls = _as_dict(group.get("controls"))
    count = group.get("control_count")
    if not controls or not _is_strict_int(count) or len(controls) != cast(int, count):
        return [f"stage_outcome_failed:{stage_name}:{group_name}.controls"]

    for name, raw_ctrl in controls.items():
        ctrl = _as_dict(raw_ctrl)
        if ctrl is None or any(ctrl.get(key) is not True for key in item_pass_keys):
            violations.append(f"stage_outcome_failed:{stage_name}:{group_name}.{name}")
    return violations


def _validate_t07_inference_parity_outcomes(
    parsed_by_name: Mapping[str, object],
) -> list[str]:
    """Verify positive/negative controls and non-promotion flags for t07_inference_parity_audit."""
    report = _as_dict(parsed_by_name.get("receipt.json"))
    if report is None:
        return ["stage_outcome_missing_artifact:receipt.json"]

    violations: list[str] = []
    if report.get("qualification_passed") is not True:
        violations.append("stage_outcome_failed:t07_inference_parity_audit:qualification_passed")
    if (
        report.get("admits_real_cohorts") is not False
        or report.get("promotes_t07") is not False
        or report.get("promotes_milestones") is not False
    ):
        violations.append("stage_outcome_failed:t07_inference_parity_audit:non_promotion_flags")

    violations.extend(
        _validate_control_group(
            report.get("positive_controls"),
            stage_name="t07_inference_parity_audit",
            group_name="positive_controls",
            group_pass_key="all_positive_controls_passed",
            item_pass_keys=("passed",),
        )
    )
    violations.extend(
        _validate_control_group(
            report.get("negative_controls"),
            stage_name="t07_inference_parity_audit",
            group_name="negative_controls",
            group_pass_key="all_negative_controls_passed",
            item_pass_keys=("rejected_as_expected",),
        )
    )
    return violations


def _validate_t07_sesame_parity_outcomes(
    parsed_by_name: Mapping[str, object],
) -> list[str]:
    """Verify retained array, SRS-09, SRS-10, synthetic, and negative controls for sesame parity."""
    report = _as_dict(parsed_by_name.get("receipt.json"))
    if report is None:
        return ["stage_outcome_missing_artifact:receipt.json"]

    violations: list[str] = []
    if report.get("audit_passed") is not True:
        violations.append("stage_outcome_failed:t07_sesame_parity_audit:audit_passed")
    if report.get("admits_real_cohorts") is not False or report.get("promotes_t07") is not False:
        violations.append("stage_outcome_failed:t07_sesame_parity_audit:non_promotion_flags")

    for section_key in (
        "retained_technical_array_audit",
        "retained_srs09_audit",
        "retained_srs10_audit",
        "synthetic_stage_comparison",
    ):
        section = _as_dict(report.get(section_key))
        if section is None or section.get("audit_passed") is not True:
            violations.append(
                f"stage_outcome_failed:t07_sesame_parity_audit:{section_key}.audit_passed"
            )

    srs10 = _as_dict(report.get("retained_srs10_audit"))
    if srs10 is not None:
        mapping_acct = _as_dict(srs10.get("mapping_fixture_accounting"))
        platform_disp = _as_dict(srs10.get("platform_common_dispositions"))
        if (
            srs10.get("epic_group_conservation_ok") is not True
            or srs10.get("epicv2_group_conservation_ok") is not True
            or mapping_acct is None
            or mapping_acct.get("audit_passed") is not True
            or platform_disp is None
            or platform_disp.get("audit_passed") is not True
        ):
            violations.append(
                "stage_outcome_failed:t07_sesame_parity_audit:retained_srs10_subchecks"
            )

    violations.extend(
        _validate_control_group(
            report.get("negative_controls"),
            stage_name="t07_sesame_parity_audit",
            group_name="negative_controls",
            group_pass_key="all_negative_controls_passed",
            item_pass_keys=("rejected", "expected_codes_present"),
        )
    )
    return violations


# Compare decisions against the six offline reports recorded by the four
# original work packages. Their input pins are independent of today's workers.
_REVIEWED: Final[dict[str, tuple[str, dict[str, str]]]] = {
    "t01_multidisease_intake": (
        "t01-multidisease-intake-2026-12-15",
        {
            "receipt.json": "28f5545e0229f5c19a84712a336a062633dc04db50403605bc9dbd90fd73502e",
            "review.json": "1e70f7637f0975b40f403b18c7a5de4907106a9706c4c70982f503a95f4c8b8c",
        },
    ),
    "t07_backend_parity_audit": (
        "t07-backend-parity-2026-12-15",
        {
            "method-spec.json": "292a299e494059fbb429acfa274a4db5b5639ada3c3e0bff7e131b471dddd164",
            "t07-backend-parity-qualification.json": "edb7e66cd39c2fcad54904ba9423a1933cd0c8110132d9f1647f6c8e530876e5",
        },
    ),
    "t07_inference_parity_audit": (
        "t07-inference-parity-2026-12-15",
        {"receipt.json": "ac92131bcc933b325695919b701302e249fc213e24e918abd8073a6bed39f77b"},
    ),
    "t07_sesame_parity_audit": (
        "t07-sesame-parity-audit-2026-12-15",
        {"receipt.json": "74998f0de537919a996591a581fbc7279ed0caa1d6295dcd6b9e8bf7af5440d8"},
    ),
}


def _worker_limits(
    record: Mapping[str, object], inherited: Mapping[str, float]
) -> Mapping[str, float]:
    """Associate reported errors with the limits in the reviewed fixture."""
    if "default_tolerances" in record:
        limits = cast(dict[str, float], record["default_tolerances"])
        return {
            **limits,
            "spearman_t": limits["min_spearman_t"],
            "rejection_jaccard_at_alpha": limits["min_rejection_jaccard"],
            "top_k_concordance": limits["min_top_k_concordance"],
        }
    if "thresholds" in record:
        thresholds = cast(dict[str, object], record["thresholds"])
        internal = cast(float, thresholds["max_bh_internal_abs_diff"])
        return {
            "spearman_p_value": cast(float, thresholds["min_spearman_p_value"]),
            "spearman_effect": cast(float, thresholds["min_spearman_effect"]),
            "max_ratio_abs_diff": cast(float, thresholds["max_moderation_ratio_abs_diff"]),
            "max_ratio_rel_diff": cast(float, thresholds["max_moderation_ratio_rel_diff"]),
            "df_total_max_abs_diff": cast(dict[str, float], thresholds["abs_tol"])["df_total"],
            "df_total_max_rel_diff": cast(dict[str, float], thresholds["rel_tol"])["df_total"],
            "reference_global_bh_max_abs_diff": internal,
            "candidate_global_bh_max_abs_diff": internal,
        }
    if "abs_within_tol" in record:
        return {
            "max_abs_diff": cast(float, record["abs_tol"]),
            "max_rel_diff": cast(float, record["rel_tol"]),
        }
    if "frozen_tolerances" in record:
        t = cast(dict[str, float], record["frozen_tolerances"])
        return {
            "max_abs_deviation": t["absolute_tolerance"],
            "max_rel_deviation": t["relative_tolerance"],
        }
    if "max_abs_deviation" in record and record.get("exact_stage") is True:
        return {"max_abs_deviation": 0.0, "max_rel_deviation": 0.0}
    return inherited


def _same_decision(actual: float, expected: float, field: str, limits: Mapping[str, float]) -> bool:
    """Retain inclusive upper and lower bounds, not machine-specific rounding."""
    if not math.isfinite(actual):
        return False
    limit = limits.get(field)
    if field.startswith("spearman_") or field in {
        "rejection_jaccard_at_alpha",
        "top_k_concordance",
    }:
        low = -1.0 if field.startswith("spearman_") else 0.0
        return low <= actual <= 1.0 and (limit is None or (actual >= limit) == (expected >= limit))
    if actual < 0:
        return False
    if limit is not None:
        return (actual <= limit) == (expected <= limit)
    if field in {
        "d0",
        "s0_sq",
        "candidate_d0",
        "candidate_s0_sq",
        "reference_d0",
        "reference_s0_sq",
        "ref_mean_shrinkage_ratio",
        "cand_mean_shrinkage_ratio",
        "ref_df_total_min",
        "ref_df_total_max",
        "cand_df_total_min",
        "cand_df_total_max",
    }:
        return actual > 0
    if field in {"rms_abs_deviation", "rms_rel_deviation"}:
        return (actual == 0) == (expected == 0)
    # A fixed ratio from integer counts and a retained technical measurement
    # have no platform-specific recomputation here.
    return actual == expected


def _same_controls(
    actual: object,
    expected: object,
    field: str = "",
    *,
    limits: Mapping[str, float] | None = None,
    policy: bool = False,
) -> bool:
    """Compare the registered design and decisions, without a new numerical oracle."""
    if type(actual) is not type(expected):
        return False
    bounds = limits or {}
    reference = _as_dict(expected)
    if reference is not None:
        record = cast(dict[str, object], actual)
        bounds = _worker_limits(reference, bounds)
        return record.keys() == reference.keys() and all(
            _same_controls(
                record[key],
                value,
                key,
                limits=bounds,
                policy=policy
                or key
                in {
                    "thresholds",
                    "default_thresholds",
                    "tolerances",
                    "default_tolerances",
                    "frozen_tolerances",
                },
            )
            for key, value in reference.items()
        )
    items = _as_list(expected)
    if items is not None:
        seen = cast(list[object], actual)
        if len(seen) != len(items):
            return False
        # Named rows and code lists are sets with multiplicity. Keep order
        # for columns and any other positional lists.
        if field in {
            "cohort_decisions",
            "scenario_outcomes",
            "required_defect_codes",
            "observed_defect_codes",
            "all_defect_codes",
            "defect_codes",
            "violation_codes",
            "failing_metrics",
            "stages_present",
        }:

            def identity(item: object) -> str:
                row = _as_dict(item)
                if row is None:
                    return str(item)
                return str(row.get("scenario" if field == "scenario_outcomes" else "cohort_id"))

            seen = sorted(seen, key=identity)
            items = sorted(items, key=identity)
        return all(
            _same_controls(a, b, field, limits=bounds, policy=policy)
            for a, b in zip(seen, items, strict=True)
        )
    if field in {"receipt_sha256", "candidate_table_sha256", "reference_table_sha256"}:
        # The T01 review is separately bound to the actual receipt bytes.
        # T07 output table digests can reflect platform-dependent rounding.
        return isinstance(actual, str) and is_valid_sha256_hex(actual)
    if field in {
        "blocking_reasons",
        "max_abs_feature",
        "max_rel_feature",
        "max_ratio_abs_feature",
        "max_ratio_rel_feature",
    }:
        return _is_non_empty_str(actual)
    if isinstance(actual, float) and not policy and field not in {"abs_tol", "rel_tol", "alpha"}:
        return _same_decision(actual, cast(float, expected), field, bounds)
    return actual == expected


def _check_reviewed_controls(
    stage: str, parsed: Mapping[str, object], repo_root: Path
) -> list[str]:
    """A successful worker cannot redefine its own qualification suite."""
    directory, names = _REVIEWED[stage]
    if set(parsed) != set(names):
        return [f"stage_outcome_failed:{stage}:json_inventory"]
    for name, pin in names.items():
        evidence = repo_root / "research" / "qualification" / directory / name
        try:
            raw = evidence.read_bytes()
            if sha256_bytes(raw) != pin:
                return [f"stage_outcome_failed:{stage}:changed_reference:{name}"]
            expected = loads_strict_json(raw.decode("utf-8"))
        except (OSError, ValueError):
            return [f"stage_outcome_failed:{stage}:unavailable_reference:{name}"]
        if not _same_controls(parsed[name], expected):
            return [f"stage_outcome_failed:{stage}:reviewed_controls:{name}"]
    return []


def validate_stage_outcomes(
    stage_name: str,
    parsed_by_name: Mapping[str, object],
    sha256_by_name: Mapping[str, str],
    *,
    repo_root: Path | None = None,
) -> list[str]:
    """Dispatch stage-specific authoritative outcome checks."""
    if stage_name == "t01_multidisease_intake":
        violations = _validate_t01_multidisease_outcomes(parsed_by_name, sha256_by_name)
    elif stage_name == "t07_backend_parity_audit":
        violations = _validate_t07_backend_parity_outcomes(parsed_by_name)
    elif stage_name == "t07_inference_parity_audit":
        violations = _validate_t07_inference_parity_outcomes(parsed_by_name)
    elif stage_name == "t07_sesame_parity_audit":
        violations = _validate_t07_sesame_parity_outcomes(parsed_by_name)
    else:
        return []
    if violations:
        return violations
    return _check_reviewed_controls(
        stage_name, parsed_by_name, repo_root or Path(__file__).resolve().parents[1]
    )


def select_stages(
    suite: SuiteChoice,
    specs: Sequence[StageSpec] = STAGE_SPECS,
) -> tuple[StageSpec, ...]:
    """Return ordered stage specifications for the requested suite."""
    if suite == "all":
        return tuple(specs)
    return tuple(spec for spec in specs if spec.track == suite)


def build_stage_command(
    spec: StageSpec,
    script_path: Path,
    stage_dir: Path,
    *,
    repo_root: Path,
    python_executable: str = sys.executable,
) -> list[str]:
    """Construct the deterministic CLI command for a T01 or T07 stage."""
    if spec.output_mode == "t01_output_dir":
        return [python_executable, str(script_path), "--output", str(stage_dir)]
    if spec.output_mode == "out_dir":
        return [python_executable, str(script_path), "--out-dir", str(stage_dir)]
    if spec.output_mode == "qualify_out_dir":
        return [python_executable, str(script_path), "qualify", "--out-dir", str(stage_dir)]
    return [
        python_executable,
        str(script_path),
        "--repo-root",
        str(repo_root),
        "--output",
        str(stage_dir / "receipt.json"),
    ]


def _prepare_output_dir(output_dir: Path) -> Path:
    """Reject symlink output_dir, resolve against caller CWD, and create if needed."""
    if output_dir.is_symlink():
        raise ValueError(f"Output directory must not be a symlink: {output_dir}")
    resolved = output_dir.resolve()
    if resolved.exists() and not resolved.is_dir():
        raise ValueError(f"Output path exists and is not a directory: {resolved}")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def _stage_environment(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = "error"
    env["PYTHONNOUSERSITE"] = "1"
    scripts_dir = str(repo_root / "scripts")
    existing_pythonpath = env.get("PYTHONPATH", "")
    if existing_pythonpath:
        env["PYTHONPATH"] = f"{scripts_dir}{os.pathsep}{existing_pythonpath}"
    else:
        env["PYTHONPATH"] = scripts_dir
    return env


def run_stage(
    spec: StageSpec,
    output_dir: Path,
    *,
    repo_root: Path,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
    python_executable: str = sys.executable,
) -> StageReceipt:
    """Execute one qualification stage and validate strict JSON, non-promotion, and outcomes."""
    resolved_output_dir = output_dir.resolve()
    resolved_repo_root = repo_root.resolve()
    stage_dir = resolved_output_dir / spec.name
    script_path = resolved_repo_root / spec.script_relpath
    violations: list[str] = []
    artifacts: list[ArtifactDigest] = []
    json_verified = 0
    promotion_checked = 0
    exit_code: int | None = None
    error_message: str | None = None

    if stage_dir.exists() or stage_dir.is_symlink():
        return StageReceipt(
            stage=spec.name,
            track=spec.track,
            script=spec.script_relpath,
            status="error",
            exit_code=None,
            runtime_s=0.0,
            artifacts=[],
            json_artifacts_verified=0,
            promotion_flags_checked=0,
            violations=[f"stage_dir_exists:{stage_dir}"],
            error=f"Refusing to overwrite existing stage directory: {stage_dir}",
        )

    if not script_path.is_file():
        return StageReceipt(
            stage=spec.name,
            track=spec.track,
            script=spec.script_relpath,
            status="error",
            exit_code=None,
            runtime_s=0.0,
            artifacts=[],
            json_artifacts_verified=0,
            promotion_flags_checked=0,
            violations=[f"missing_stage_script:{spec.script_relpath}"],
            error=f"Stage script not found: {script_path}",
        )

    if spec.output_mode == "repo_root_output_file":
        stage_dir.mkdir(parents=True, exist_ok=False)

    cmd = build_stage_command(
        spec,
        script_path,
        stage_dir,
        repo_root=resolved_repo_root,
        python_executable=python_executable,
    )
    started = time.monotonic()
    try:
        completed = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            cwd=str(resolved_repo_root),
            env=_stage_environment(resolved_repo_root),
        )
        exit_code = int(completed.returncode)
    except (subprocess.TimeoutExpired, OSError) as exc:
        error_message = f"{type(exc).__name__}: {exc}"
        violations.append(f"stage_execution_error:{type(exc).__name__}")
    runtime_s = round(time.monotonic() - started, 6)

    if exit_code is not None and exit_code != 0:
        violations.append(f"nonzero_exit_code:{exit_code}")

    json_errors = 0
    parsed_by_name: dict[str, object] = {}
    sha256_by_name: dict[str, str] = {}
    if stage_dir.is_dir():
        for entry in sorted(stage_dir.rglob("*")):
            rel_path = entry.relative_to(resolved_output_dir).as_posix()
            if entry.is_symlink():
                violations.append(f"symlink_artifact:{rel_path}")
                continue
            if not entry.is_file():
                continue
            raw_bytes = entry.read_bytes()
            digest = sha256_bytes(raw_bytes)
            artifacts.append(
                ArtifactDigest(
                    path=rel_path,
                    sha256=digest,
                    bytes=len(raw_bytes),
                )
            )
            artifact_name = entry.relative_to(stage_dir).as_posix()
            sha256_by_name[artifact_name] = digest
            if entry.suffix.lower() == ".json":
                try:
                    parsed = loads_strict_json(raw_bytes.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    json_errors += 1
                    violations.append(f"strict_json_error:{rel_path}:{exc}")
                    continue
                json_verified += 1
                parsed_by_name[artifact_name] = parsed
                checked_count, promo_violations = find_promotion_violations(parsed)
                promotion_checked += checked_count
                for violation in promo_violations:
                    violations.append(f"{rel_path}:{violation}")
                parsed_dict = _as_dict(parsed)
                if parsed_dict is not None:
                    for flag in TOP_LEVEL_PASS_FLAGS:
                        if flag in parsed_dict and parsed_dict[flag] is not True:
                            violations.append(f"stage_pass_flag_failed:{rel_path}:{flag}")

    if exit_code == 0 and json_verified == 0 and json_errors == 0:
        violations.append("no_json_artifacts_emitted")

    if exit_code == 0 and json_errors == 0:
        violations.extend(
            validate_stage_outcomes(
                spec.name, parsed_by_name, sha256_by_name, repo_root=resolved_repo_root
            )
        )

    status: StageStatus
    if error_message is not None:
        status = "error"
    elif violations:
        status = "failed"
    else:
        status = "passed"

    return StageReceipt(
        stage=spec.name,
        track=spec.track,
        script=spec.script_relpath,
        status=status,
        exit_code=exit_code,
        runtime_s=runtime_s,
        artifacts=artifacts,
        json_artifacts_verified=json_verified,
        promotion_flags_checked=promotion_checked,
        violations=violations,
        error=error_message,
    )


def run_qualify(
    output_dir: Path,
    suite: SuiteChoice = "all",
    *,
    repo_root: Path | None = None,
    stage_specs: Sequence[StageSpec] = STAGE_SPECS,
    timeout_s: float = DEFAULT_STAGE_TIMEOUT_S,
    python_executable: str = sys.executable,
) -> tuple[int, QualificationReceipt]:
    """Run selected T01/T07 qualification harnesses and emit a strict JSON receipt."""
    resolved_output_dir = _prepare_output_dir(output_dir)
    resolved_root = (
        repo_root.resolve() if repo_root is not None else Path(__file__).resolve().parents[1]
    )
    receipt_path = resolved_output_dir / QUALIFICATION_RECEIPT_NAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    selected = select_stages(suite, stage_specs)
    stage_receipts = [
        run_stage(
            spec,
            resolved_output_dir,
            repo_root=resolved_root,
            timeout_s=timeout_s,
            python_executable=python_executable,
        )
        for spec in selected
    ]

    passed_count = sum(1 for item in stage_receipts if item["status"] == "passed")
    failed_count = len(stage_receipts) - passed_count
    strict_json_ok = all(
        not any(v.startswith("strict_json_error:") for v in item["violations"])
        for item in stage_receipts
    )
    all_passed = len(stage_receipts) > 0 and failed_count == 0

    receipt = QualificationReceipt(
        schema_version=SCHEMA_VERSION,
        work_package_id=WORK_PACKAGE_ID,
        mode="qualify",
        suite=suite,
        stage_count=len(stage_receipts),
        passed_stage_count=passed_count,
        failed_stage_count=failed_count,
        all_stages_passed=all_passed,
        strict_json_verified=strict_json_ok,
        promotes_t01_results=False,
        promotes_t07_results=False,
        promotes_scientific_milestone=False,
        stages=stage_receipts,
    )
    receipt_path.write_text(dumps_strict_json(receipt), encoding="utf-8")
    return (0 if all_passed else 1), receipt


def _check_public_rights_value(value: object, field_name: str, violations: list[str]) -> str | None:
    if not isinstance(value, str) or not value.strip():
        violations.append(f"invalid_data_rights:{field_name}:must_be_non_empty_string")
        return None
    normalized = value.strip().lower()
    if any(token in normalized for token in FORBIDDEN_RIGHTS_TOKENS):
        violations.append(f"restricted_data_rights:{field_name}")
        return None
    if normalized not in PUBLIC_DATA_RIGHTS:
        violations.append(f"non_public_data_rights:{field_name}")
        return None
    return normalized


def _validate_source_rights_decision(
    decision: object,
    field_prefix: str,
    violations: list[str],
) -> bool:
    decision_dict = _as_dict(decision)
    if decision_dict is None:
        violations.append(f"invalid_source_rights_decision:{field_prefix}:must_be_object")
        return False
    extra_keys = sorted(set(decision_dict) - ALLOWED_RIGHTS_DECISION_KEYS)
    if extra_keys:
        violations.append(f"unexpected_source_rights_decision_keys:{field_prefix}")
        return False
    valid = (
        decision_dict.get("status") == "admitted_public"
        and decision_dict.get("redistributable") is True
        and _is_non_empty_str(decision_dict.get("review_ref"))
        and all(
            _is_non_empty_str(decision_dict[key])
            for key in ("reviewer", "reviewed_at")
            if key in decision_dict
        )
    )
    if not valid:
        violations.append(f"unapproved_source_rights_decision:{field_prefix}")
    return valid


def _validate_license_eligibility(
    license_value: object,
    decision_value: object,
    *,
    field_label: str,
    violations: list[str],
) -> str | None:
    """Require an allowlisted open SPDX license or an explicit reviewed source_rights_decision."""
    if not isinstance(license_value, str) or not license_value.strip():
        violations.append(f"invalid_license:{field_label}:must_be_non_empty_string")
        return None
    cleaned = license_value.strip()
    lowered = cleaned.lower()
    if lowered in HARD_REJECTED_LICENSES or any(
        token in lowered for token in HARD_REJECTED_LICENSE_SUBSTRINGS
    ):
        violations.append(f"disallowed_license:{field_label}")
        return cleaned
    if cleaned in ELIGIBLE_OPEN_SPDX_LICENSES:
        if decision_value is not MISSING_DECISION:
            _validate_source_rights_decision(decision_value, field_label, violations)
        return cleaned
    if decision_value is not MISSING_DECISION:
        _validate_source_rights_decision(decision_value, field_label, violations)
        return cleaned
    violations.append(f"unallowlisted_license_without_decision:{field_label}")
    return cleaned


def _check_forbidden_bool_fields(
    record: Mapping[str, object],
    prefix: str,
    violations: list[str],
) -> None:
    for bool_field in FORBIDDEN_BOOL_FIELDS:
        if bool_field in record and record[bool_field] is not False:
            violations.append(f"forbidden_data_flag:{prefix}{bool_field}")


def _scan_prohibited_markers(payload: object, *, prefix: str = "") -> list[str]:
    violations: list[str] = []
    if isinstance(payload, dict):
        raw_dict = cast(dict[object, object], payload)
        for key_obj, value in raw_dict.items():
            key = str(key_obj)
            path = f"{prefix}.{key}" if prefix else key
            violations.extend(_scan_prohibited_markers(value, prefix=path))
    elif isinstance(payload, list):
        raw_list = cast(list[object], payload)
        for idx, item in enumerate(raw_list):
            violations.extend(_scan_prohibited_markers(item, prefix=f"{prefix}[{idx}]"))
    elif isinstance(payload, str):
        lowered = payload.lower()
        for marker in PROHIBITED_TEXT_MARKERS:
            if marker in lowered:
                violations.append(f"prohibited_text_marker:{marker}")
    return violations


def _validate_manifest_cohorts(
    parsed_manifest: Mapping[str, object],
    *,
    shared_controls_guarded: bool,
    violations: list[str],
) -> tuple[int, list[SharedControlPair]]:
    shared_control_pairs: list[SharedControlPair] = []
    raw_cohorts = parsed_manifest.get("cohorts")
    if not isinstance(raw_cohorts, list) or len(cast(Sequence[object], raw_cohorts)) == 0:
        violations.append("missing_or_empty_cohorts")
        return 0, shared_control_pairs

    cohorts_seq = cast(Sequence[object], raw_cohorts)
    seen_cohort_ids: set[str] = set()
    parsed_cohorts: list[CohortControls] = []

    for idx, item in enumerate(cohorts_seq):
        cohort = _as_dict(item)
        if cohort is None:
            violations.append(f"cohort_not_object:cohorts[{idx}]")
            continue
        extra_keys = sorted(set(cohort) - ALLOWED_COHORT_KEYS)
        if extra_keys:
            violations.append(f"unexpected_cohort_keys:cohorts[{idx}]")

        cohort_id = f"cohorts[{idx}]"
        raw_cid = cohort.get("cohort_id")
        if not isinstance(raw_cid, str) or not raw_cid.strip():
            violations.append(f"missing_cohort_id:{cohort_id}")
        elif raw_cid.strip() in seen_cohort_ids:
            violations.append(f"duplicate_cohort_id:{cohort_id}")
        else:
            seen_cohort_ids.add(raw_cid.strip())

        raw_disease = cohort.get("disease")
        disease = raw_disease.strip() if isinstance(raw_disease, str) else None
        if not disease:
            violations.append(f"missing_cohort_disease:{cohort_id}")

        for meta_field in ("platform", "tissue"):
            if not _is_non_empty_str(cohort.get(meta_field)):
                violations.append(f"missing_cohort_{meta_field}:{cohort_id}")

        for opt_field in ("study_accession", "genome_build", "disease_ontology_id"):
            if opt_field in cohort and not _is_non_empty_str(cohort[opt_field]):
                violations.append(f"invalid_cohort_{opt_field}:{cohort_id}")

        if "data_rights" in cohort:
            _check_public_rights_value(
                cohort["data_rights"],
                f"cohorts[{idx}].data_rights",
                violations,
            )
        if "access_tier" in cohort:
            _check_public_rights_value(
                cohort["access_tier"],
                f"cohorts[{idx}].access_tier",
                violations,
            )

        _validate_license_eligibility(
            cohort.get("license"),
            cohort.get("source_rights_decision", MISSING_DECISION),
            field_label=f"cohorts[{idx}].license",
            violations=violations,
        )
        _check_forbidden_bool_fields(cohort, f"cohorts[{idx}].", violations)

        parsed_cohorts.append(cohort_controls(cohort, idx, disease, violations))

    shared_control_pairs = shared_pairs(parsed_cohorts, shared_controls_guarded, violations)

    return len(cohorts_seq), shared_control_pairs


def run_check_intake_manifest(
    manifest_path: Path,
    expected_sha256: str,
    output_dir: Path,
) -> tuple[int, IntakeManifestReceipt]:
    """Validate an admitted T01/T07 cohort intake manifest and emit a strict JSON receipt."""
    resolved_output_dir = _prepare_output_dir(output_dir)
    receipt_path = resolved_output_dir / INTAKE_MANIFEST_RECEIPT_NAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    violations: list[str] = []
    shared_control_pairs: list[SharedControlPair] = []
    actual_sha256: str | None = None
    sha256_matched = False
    strict_json_verified = False
    protocol_sha256: str | None = None
    data_rights: str | None = None
    manifest_license: str | None = None
    cohort_count = 0

    expected_clean = expected_sha256
    expected_valid = is_valid_sha256_hex(expected_clean)
    if not expected_valid:
        violations.append("invalid_expected_sha256:must_be_64_hex_chars")

    raw_bytes = read_manifest(manifest_path)
    if raw_bytes is None:
        violations.append("manifest_missing_or_unreadable:input")
    else:
        actual_sha256 = sha256_bytes(raw_bytes)
        if expected_valid:
            if actual_sha256 == expected_clean.lower():
                sha256_matched = True
            else:
                violations.append(
                    f"sha256_mismatch:expected={expected_clean.lower()}:actual={actual_sha256}"
                )

    parsed_manifest: dict[str, object] | None = None
    if raw_bytes is not None:
        try:
            parsed_obj = loads_strict_json(raw_bytes.decode("utf-8"))
        except ValueError:
            violations.append("strict_json_error:invalid_document")
        else:
            strict_json_verified = True
            parsed_manifest = _as_dict(parsed_obj)
            if parsed_manifest is None:
                violations.append("manifest_root_not_object")

    if parsed_manifest is not None:
        extra_top_keys = sorted(set(parsed_manifest) - ALLOWED_MANIFEST_KEYS)
        if extra_top_keys:
            violations.append("unexpected_manifest_keys")

        raw_schema = parsed_manifest.get("schema_version")
        if not _is_strict_int(raw_schema) or cast(int, raw_schema) != SCHEMA_VERSION:
            violations.append("invalid_schema_version")

        if "manifest_id" in parsed_manifest and not _is_non_empty_str(
            parsed_manifest["manifest_id"]
        ):
            violations.append("invalid_manifest_id")

        raw_protocol_sha = parsed_manifest.get("protocol_sha256")
        if not isinstance(raw_protocol_sha, str) or not is_valid_sha256_hex(
            raw_protocol_sha.strip()
        ):
            violations.append("missing_or_invalid_protocol_sha256")
        else:
            protocol_sha256 = raw_protocol_sha.strip().lower()

        data_rights = _check_public_rights_value(
            parsed_manifest.get("data_rights"),
            "data_rights",
            violations,
        )
        if "access_tier" in parsed_manifest:
            _check_public_rights_value(
                parsed_manifest["access_tier"],
                "access_tier",
                violations,
            )
        if "public_only" in parsed_manifest and parsed_manifest["public_only"] is not True:
            violations.append("public_only_must_be_true")

        manifest_license = _validate_license_eligibility(
            parsed_manifest.get("license"),
            parsed_manifest.get("source_rights_decision", MISSING_DECISION),
            field_label="license",
            violations=violations,
        )
        _check_forbidden_bool_fields(parsed_manifest, "", violations)
        _, promo_violations = find_promotion_violations(parsed_manifest)
        if promo_violations:
            violations.append("promotion_flag_violation")
        violations.extend(_scan_prohibited_markers(parsed_manifest))

        shared_controls_guarded = declared_guard(parsed_manifest, violations)

        cohort_count, shared_control_pairs = _validate_manifest_cohorts(
            parsed_manifest,
            shared_controls_guarded=shared_controls_guarded,
            violations=violations,
        )

    admitted = sha256_matched and not violations
    receipt = IntakeManifestReceipt(
        schema_version=2,
        scientific_admission=False,
        work_package_id="WP-T01-T07-HOSTED-QUAL-01",
        mode="check-intake-manifest",
        expected_sha256=expected_clean.lower() if expected_valid else None,
        actual_sha256=actual_sha256,
        sha256_matched=sha256_matched,
        strict_json_verified=strict_json_verified,
        protocol_sha256=protocol_sha256,
        data_rights=data_rights,
        license=manifest_license if manifest_license in ELIGIBLE_OPEN_SPDX_LICENSES else None,
        cohort_count=cohort_count,
        admitted_for_hosted_execution=admitted,
        violations=violations,
        shared_control_pairs=shared_control_pairs,
        promotes_t01_results=False,
        promotes_t07_results=False,
        promotes_scientific_milestone=False,
    )
    receipt_path.write_text(dumps_strict_json(receipt), encoding="utf-8")
    return (0 if admitted else 1), receipt


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the T01-T07 qualification runner."""
    parser = argparse.ArgumentParser(
        description=(
            "Hosted qualification runner and intake-manifest checker for T01 "
            "(multi-disease intake) and T07 (backend parity, inference parity, "
            "and SeSAMe parity audits)."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_parser = subparsers.add_parser(
        "qualify",
        help="Run deterministic T01 and/or T07 offline qualification harnesses.",
    )
    qualify_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for per-stage outputs and qualification receipt.",
    )
    qualify_parser.add_argument(
        "--suite",
        choices=("all", "t01", "t07"),
        default="all",
        help="Qualification suite selection (default: all).",
    )

    manifest_parser = subparsers.add_parser(
        "check-intake-manifest",
        help="Verify SHA-256, closed schema, affirmative rights, and shared-control guards.",
    )
    manifest_parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Path to candidate cohort intake manifest JSON.",
    )
    manifest_parser.add_argument(
        "--expected-sha256",
        type=str,
        required=True,
        help="Expected 64-character hexadecimal SHA-256 digest of the manifest file.",
    )
    manifest_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for the intake-manifest verification receipt.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning zero on qualification/admission pass, non-zero otherwise."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    command = cast(str, args.command)
    if command == "qualify":
        suite = cast(SuiteChoice, args.suite)
        exit_code, qualify_receipt = run_qualify(
            output_dir=cast(Path, args.output_dir),
            suite=suite,
        )
        print(dumps_strict_json(qualify_receipt), end="")
        return exit_code

    exit_code, manifest_receipt = run_check_intake_manifest(
        manifest_path=cast(Path, args.manifest),
        expected_sha256=cast(str, args.expected_sha256),
        output_dir=cast(Path, args.output_dir),
    )
    print(dumps_strict_json(manifest_receipt), end="")
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
