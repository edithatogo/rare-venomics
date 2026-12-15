#!/usr/bin/env python3
"""Offline read-only parity and tolerance-envelope auditor for WP-RD-NATIVE-PARITY-01."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard, cast

SCHEMA_VERSION = 1
WORK_PACKAGE_ID = "WP-T07-SESAME-PARITY-AUDIT-01"
MILESTONE_ID = "T07.technical_preprocessing"
COMPANION_WORK_PACKAGE_ID = "WP-RD-NATIVE-PARITY-01"
EXPECTED_BASE_REVISION = "2043a51896f6999103bee2c1982a0547680291d9"

REQUIRED_STAGES: tuple[str, ...] = ("raw", "Q", "QC", "QCD", "QCDP", "QCDPB")
EXACT_STAGES: tuple[str, ...] = ("raw", "Q", "QC")
TOLERANT_STAGES: tuple[str, ...] = ("QCD", "QCDP", "QCDPB")
REQUIRED_PRIMARY_PAIRS: tuple[str, ...] = ("C_vs_R", "C_vs_Rust")
RUST_PAIRS: frozenset[str] = frozenset({"C_vs_Rust", "R_vs_Rust"})
REQUIRED_NUMERIC_FIELDS: tuple[str, ...] = (
    "methylated",
    "unmethylated",
    "beta",
    "unmasked_beta",
    "detection_p",
)
PASS_STATUS_LABELS: frozenset[str] = frozenset(
    {"passed", "qualified", "accepted", "parity_qualified"}
)
ALLOWED_HELD_STATUS_LABELS: frozenset[str] = frozenset({"held", "rejected"})

DEFAULT_CONTRACT_REL = (
    "research/qualification/rare-disease-foundations-2026-12-14/"
    "technical-array-comparison/contract.json"
)
DEFAULT_RECEIPT_REL = (
    "research/qualification/rare-disease-foundations-2026-12-14/"
    "technical-array-comparison/receipt.json"
)
DEFAULT_PLATFORM_RECEIPT_REL = (
    "research/qualification/rare-disease-foundations-2026-12-14/platform-receipt.json"
)
DEFAULT_MAPPING_RECEIPT_REL = (
    "research/qualification/rare-disease-foundations-2026-12-14/mapping-comparison/receipt.json"
)
DEFAULT_STATISTICAL_RECEIPT_REL = (
    "research/qualification/rare-disease-foundations-2026-12-14/statistical-receipt.json"
)


@dataclass(frozen=True)
class AuditViolation:
    """Single deterministic violation emitted by a fail-closed audit check."""

    code: str
    location: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "location": self.location,
            "detail": self.detail,
        }


def _is_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: object) -> TypeGuard[int | float]:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json_object(path: Path) -> dict[str, Any]:
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return cast(dict[str, Any], raw)


def _as_dict(value: object) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    return cast(dict[str, Any], value)


def _as_list(value: object) -> list[Any] | None:
    if not isinstance(value, list):
        return None
    return cast(list[Any], value)


def _pair_is_within_tolerance(
    ref_val: float,
    cand_val: float,
    *,
    exact_stage: bool,
    abs_tol: float,
    rel_tol: float,
) -> tuple[bool, float, float]:
    abs_err = abs(ref_val - cand_val)
    scale = max(abs(ref_val), abs(cand_val))
    rel_err = 0.0 if scale == 0.0 else abs_err / scale
    if exact_stage:
        return abs_err == 0.0, abs_err, rel_err
    return (abs_err <= abs_tol or rel_err <= rel_tol), abs_err, rel_err


def _audit_numeric_field(
    field_name: str,
    field_data: dict[str, Any],
    *,
    expected_rows: int,
    exact_stage: bool,
    location: str,
    violations: list[AuditViolation],
) -> tuple[bool, dict[str, Any]]:
    count_keys = (
        "denominator",
        "paired_finite",
        "both_na",
        "left_na",
        "right_na",
        "na_mismatches",
        "over_tolerance",
        "absolute_error_overflows",
    )
    counts: dict[str, int] = {}
    for key in count_keys:
        raw_val = field_data.get(key)
        if not _is_int(raw_val) or raw_val < 0:
            violations.append(
                AuditViolation(
                    "invalid_field_count",
                    f"{location}.{key}",
                    f"expected non-negative integer, got {raw_val!r}",
                )
            )
            counts[key] = -1
        else:
            counts[key] = raw_val

    if counts["denominator"] != expected_rows or counts["denominator"] <= 0:
        violations.append(
            AuditViolation(
                "field_denominator_mismatch",
                location,
                f"denominator={counts['denominator']} expected_rows={expected_rows}",
            )
        )

    counts_valid = all(v >= 0 for v in counts.values())
    zero_matched = False
    if counts_valid:
        reconstructed_total = counts["paired_finite"] + counts["both_na"] + counts["na_mismatches"]
        if reconstructed_total != counts["denominator"]:
            violations.append(
                AuditViolation(
                    "probe_accounting_mismatch",
                    location,
                    f"paired_finite+both_na+na_mismatches={reconstructed_total} "
                    f"!= denominator={counts['denominator']}",
                )
            )
        expected_na_mismatches = (counts["left_na"] - counts["both_na"]) + (
            counts["right_na"] - counts["both_na"]
        )
        if expected_na_mismatches != counts["na_mismatches"]:
            violations.append(
                AuditViolation(
                    "na_accounting_mismatch",
                    location,
                    f"expected na_mismatches={expected_na_mismatches} got {counts['na_mismatches']}",
                )
            )
        matched_probes = counts["paired_finite"] + counts["both_na"]
        if matched_probes <= 0 or (field_name != "detection_p" and counts["paired_finite"] <= 0):
            zero_matched = True
            violations.append(
                AuditViolation(
                    "zero_matched_probes",
                    location,
                    f"paired_finite={counts['paired_finite']} both_na={counts['both_na']}",
                )
            )

    max_abs_raw = field_data.get("maximum_absolute_error")
    max_rel_raw = field_data.get("maximum_relative_error")
    rms_abs_raw = field_data.get("rms_absolute_error")
    rms_rel_raw = field_data.get("rms_relative_error")

    metric_invalid = False
    max_abs = float(max_abs_raw) if _is_finite_number(max_abs_raw) else -1.0
    max_rel = float(max_rel_raw) if _is_finite_number(max_rel_raw) else -1.0
    if max_abs < 0.0 or max_rel < 0.0:
        metric_invalid = True
        violations.append(
            AuditViolation(
                "invalid_deviation_metric",
                location,
                f"max_abs={max_abs_raw!r} max_rel={max_rel_raw!r}",
            )
        )

    rms_abs: float | None = None
    if rms_abs_raw is not None:
        if _is_finite_number(rms_abs_raw) and float(rms_abs_raw) >= 0.0:
            rms_abs = float(rms_abs_raw)
        else:
            metric_invalid = True
            violations.append(
                AuditViolation(
                    "invalid_deviation_metric",
                    f"{location}.rms_absolute_error",
                    f"rms_abs={rms_abs_raw!r}",
                )
            )

    rms_rel: float | None = None
    if rms_rel_raw is not None:
        if _is_finite_number(rms_rel_raw) and float(rms_rel_raw) >= 0.0:
            rms_rel = float(rms_rel_raw)
        else:
            metric_invalid = True
            violations.append(
                AuditViolation(
                    "invalid_deviation_metric",
                    f"{location}.rms_relative_error",
                    f"rms_rel={rms_rel_raw!r}",
                )
            )

    if exact_stage:
        numeric_breach = (
            (not counts_valid)
            or zero_matched
            or metric_invalid
            or counts["na_mismatches"] != 0
            or counts["over_tolerance"] != 0
            or counts["absolute_error_overflows"] != 0
            or max_abs > 0.0
            or max_rel > 0.0
            or (rms_abs is not None and rms_abs > 0.0)
            or (rms_rel is not None and rms_rel > 0.0)
        )
    else:
        # Preserve per-probe OR semantics (abs_err <= abs_tol or rel_err <= rel_tol):
        # independently aggregated max/RMS absolute and relative errors can originate
        # from different probes, so tolerant summary records rely on per-probe counts
        # (over_tolerance, na_mismatches, absolute_error_overflows) and finite-bound
        # sanity rather than inferring breaches from max/RMS threshold conjunctions.
        numeric_breach = (
            (not counts_valid)
            or zero_matched
            or metric_invalid
            or counts["na_mismatches"] != 0
            or counts["over_tolerance"] != 0
            or counts["absolute_error_overflows"] != 0
        )

    declared_passed = field_data.get("parity_passed")
    if not isinstance(declared_passed, bool):
        violations.append(
            AuditViolation(
                "invalid_parity_flag",
                location,
                f"parity_passed must be bool, got {declared_passed!r}",
            )
        )
        declared_passed = False
    elif numeric_breach and declared_passed:
        violations.append(
            AuditViolation(
                "masked_field_failure",
                location,
                "field has tolerance or NA breach but is labeled parity_passed=true",
            )
        )

    field_passed = (not numeric_breach) and declared_passed
    summary = {
        "denominator": counts["denominator"],
        "paired_finite": counts["paired_finite"],
        "both_na": counts["both_na"],
        "na_mismatches": counts["na_mismatches"],
        "over_tolerance": counts["over_tolerance"],
        "maximum_absolute_error": max_abs,
        "maximum_relative_error": max_rel,
        "rms_absolute_error": rms_abs,
        "rms_relative_error": rms_rel,
        "declared_parity_passed": declared_passed,
        "observed_parity_passed": field_passed,
    }
    return field_passed, summary


def _audit_pair(
    pair_name: str,
    pair_data: dict[str, Any],
    *,
    expected_rows: int,
    exact_stage: bool,
    location: str,
    violations: list[AuditViolation],
) -> tuple[bool, dict[str, Any]]:
    rows = pair_data.get("rows")
    if not _is_int(rows) or rows != expected_rows or rows <= 0:
        violations.append(
            AuditViolation(
                "pair_row_count_mismatch",
                location,
                f"rows={rows!r} expected_rows={expected_rows}",
            )
        )

    if pair_data.get("exact_numeric") is not exact_stage:
        violations.append(
            AuditViolation(
                "stage_exactness_mismatch",
                location,
                f"exact_numeric={pair_data.get('exact_numeric')!r} expected {exact_stage!r}",
            )
        )

    for denom_key in ("channel_denominator", "mask_denominator"):
        denom_val = pair_data.get(denom_key)
        if not _is_int(denom_val) or denom_val != expected_rows:
            violations.append(
                AuditViolation(
                    "pair_denominator_mismatch",
                    f"{location}.{denom_key}",
                    f"{denom_key}={denom_val!r} expected_rows={expected_rows}",
                )
            )

    ch_mismatches = pair_data.get("channel_mismatches")
    mask_mismatches = pair_data.get("mask_mismatches")
    if (
        not _is_int(ch_mismatches)
        or ch_mismatches < 0
        or not _is_int(mask_mismatches)
        or mask_mismatches < 0
    ):
        violations.append(
            AuditViolation(
                "invalid_discrete_mismatch_count",
                location,
                f"channel_mismatches={ch_mismatches!r} mask_mismatches={mask_mismatches!r}",
            )
        )
        ch_mismatches_val = -1
        mask_mismatches_val = -1
    else:
        ch_mismatches_val = ch_mismatches
        mask_mismatches_val = mask_mismatches

    numeric_fields_raw = _as_dict(pair_data.get("numeric_fields"))
    field_summaries: dict[str, dict[str, Any]] = {}
    all_fields_passed = True
    if numeric_fields_raw is None:
        violations.append(
            AuditViolation("missing_numeric_fields", location, "numeric_fields must be an object")
        )
        all_fields_passed = False
    else:
        for field_name in REQUIRED_NUMERIC_FIELDS:
            fdata = _as_dict(numeric_fields_raw.get(field_name))
            if fdata is None:
                violations.append(
                    AuditViolation(
                        "missing_numeric_field",
                        f"{location}.{field_name}",
                        f"required numeric field {field_name} is missing",
                    )
                )
                all_fields_passed = False
                continue
            f_passed, f_summary = _audit_numeric_field(
                field_name,
                fdata,
                expected_rows=expected_rows,
                exact_stage=exact_stage,
                location=f"{location}.{field_name}",
                violations=violations,
            )
            field_summaries[field_name] = f_summary
            all_fields_passed = all_fields_passed and f_passed

    pair_breach = ch_mismatches_val != 0 or mask_mismatches_val != 0 or not all_fields_passed
    declared_passed = pair_data.get("parity_passed")
    declared_status = str(pair_data.get("status", "")).lower()
    if not isinstance(declared_passed, bool):
        violations.append(
            AuditViolation(
                "invalid_parity_flag",
                location,
                f"pair parity_passed must be bool, got {declared_passed!r}",
            )
        )
        declared_passed = False
    elif pair_breach and (declared_passed or declared_status in PASS_STATUS_LABELS):
        violations.append(
            AuditViolation(
                "masked_pair_failure",
                location,
                "pair has mismatch or tolerance breach but is labeled passed/qualified",
            )
        )

    if pair_name in RUST_PAIRS and pair_breach:
        if pair_data.get("replaces_reference") is True or (
            pair_data.get("rust_replaces_reference") is True
        ):
            violations.append(
                AuditViolation(
                    "unqualified_rust_replacement",
                    location,
                    "unqualified Rust pair claims replacement of C/R reference backend",
                )
            )

    pair_passed = (not pair_breach) and declared_passed
    max_abs = max(
        (float(item["maximum_absolute_error"]) for item in field_summaries.values()),
        default=0.0,
    )
    max_rel = max(
        (float(item["maximum_relative_error"]) for item in field_summaries.values()),
        default=0.0,
    )
    total_over_tol = sum(max(0, int(item["over_tolerance"])) for item in field_summaries.values())
    total_na_mismatches = sum(
        max(0, int(item["na_mismatches"])) for item in field_summaries.values()
    )
    rms_values = [
        float(item["rms_absolute_error"])
        for item in field_summaries.values()
        if item["rms_absolute_error"] is not None
    ]
    summary = {
        "rows": rows,
        "exact_numeric": exact_stage,
        "channel_mismatches": ch_mismatches_val,
        "mask_mismatches": mask_mismatches_val,
        "total_na_mismatches": total_na_mismatches,
        "total_over_tolerance": total_over_tol,
        "max_absolute_error": max_abs,
        "max_relative_error": max_rel,
        "max_rms_absolute_error": max(rms_values) if rms_values else None,
        "declared_parity_passed": declared_passed,
        "observed_parity_passed": pair_passed,
        "status": "passed" if pair_passed else "held",
        "fields": field_summaries,
    }
    return pair_passed, summary


def audit_technical_array_parity(
    contract: dict[str, Any],
    receipt: dict[str, Any],
    *,
    expected_contract_sha256: str | None = None,
    platform_receipt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Audit technical-array contract and receipt with strict anti-masking enforcement."""
    violations: list[AuditViolation] = []

    stages_raw = _as_list(contract.get("stages"))
    if stages_raw != list(REQUIRED_STAGES):
        violations.append(
            AuditViolation(
                "invalid_contract_stages",
                "contract.stages",
                f"expected {list(REQUIRED_STAGES)!r}, got {stages_raw!r}",
            )
        )

    comparison = _as_dict(contract.get("comparison")) or {}
    exact_raw = _as_list(comparison.get("exact_stages"))
    tolerant_raw = _as_list(comparison.get("tolerant_stages"))
    if exact_raw != list(EXACT_STAGES) or tolerant_raw != list(TOLERANT_STAGES):
        violations.append(
            AuditViolation(
                "invalid_stage_partition",
                "contract.comparison",
                f"exact={exact_raw!r} tolerant={tolerant_raw!r}",
            )
        )

    abs_tol_raw = comparison.get("absolute_tolerance")
    rel_tol_raw = comparison.get("relative_tolerance")
    if (
        not _is_finite_number(abs_tol_raw)
        or float(abs_tol_raw) <= 0.0
        or not _is_finite_number(rel_tol_raw)
        or float(rel_tol_raw) <= 0.0
    ):
        violations.append(
            AuditViolation(
                "invalid_frozen_tolerance",
                "contract.comparison",
                f"abs_tol={abs_tol_raw!r} rel_tol={rel_tol_raw!r}",
            )
        )
        abs_tol = 1e-12
        rel_tol = 1e-12
    else:
        abs_tol = float(abs_tol_raw)
        rel_tol = float(rel_tol_raw)

    if comparison.get("post_hoc_tolerance_change_allowed") is not False:
        violations.append(
            AuditViolation(
                "post_hoc_tolerance_change_permitted",
                "contract.comparison.post_hoc_tolerance_change_allowed",
                "post-hoc tolerance changes must be forbidden",
            )
        )
    if comparison.get("all_row_counts_required") is not True:
        violations.append(
            AuditViolation(
                "row_count_requirement_disabled",
                "contract.comparison.all_row_counts_required",
                "all_row_counts_required must be true",
            )
        )

    acceptance = _as_dict(contract.get("acceptance")) or {}
    if acceptance.get("science") is not False:
        violations.append(
            AuditViolation(
                "scientific_admission_violation",
                "contract.acceptance.science",
                "contract acceptance.science must be false",
            )
        )

    if expected_contract_sha256 is not None:
        if receipt.get("contract_sha256") != expected_contract_sha256:
            violations.append(
                AuditViolation(
                    "contract_sha256_mismatch",
                    "receipt.contract_sha256",
                    f"expected {expected_contract_sha256}, got {receipt.get('contract_sha256')!r}",
                )
            )

    if receipt.get("scientific_admission") is not False:
        violations.append(
            AuditViolation(
                "scientific_admission_violation",
                "receipt.scientific_admission",
                "receipt scientific_admission must be false",
            )
        )
    if receipt.get("per_probe_values_retained") is not False:
        violations.append(
            AuditViolation(
                "per_probe_retention_violation",
                "receipt.per_probe_values_retained",
                "per_probe_values_retained must be false",
            )
        )
    if receipt.get("supplementary_overrides_primary") is not False:
        violations.append(
            AuditViolation(
                "supplementary_override_violation",
                "receipt.supplementary_overrides_primary",
                "supplementary pairs must never override primary pairs",
            )
        )

    contract_platforms = _as_dict(contract.get("platforms")) or {}
    receipt_platforms = _as_dict(receipt.get("platforms")) or {}
    if not contract_platforms:
        violations.append(
            AuditViolation("missing_contract_platforms", "contract.platforms", "no platforms found")
        )

    platform_ref_map: dict[str, Any] = {}
    if platform_receipt is not None:
        if (
            platform_receipt.get("scientific_admitted") is not False
            or platform_receipt.get("real_array_parity_accepted") is not False
        ):
            violations.append(
                AuditViolation(
                    "platform_receipt_governance_violation",
                    "platform_receipt",
                    "platform_receipt must keep scientific_admitted and "
                    "real_array_parity_accepted false",
                )
            )
        platform_ref_map = _as_dict(platform_receipt.get("platforms")) or {}

    observed_primary_all_passed = True
    observed_rust_all_passed = True
    observed_supplementary_all_passed = True
    platform_summaries: dict[str, dict[str, Any]] = {}

    for plat_name, plat_spec_raw in sorted(contract_platforms.items()):
        plat_spec = _as_dict(plat_spec_raw) or {}
        expected_rows = plat_spec.get("rows")
        if not _is_int(expected_rows) or expected_rows <= 0:
            violations.append(
                AuditViolation(
                    "invalid_platform_row_count",
                    f"contract.platforms.{plat_name}.rows",
                    f"invalid expected row count {expected_rows!r}",
                )
            )
            observed_primary_all_passed = False
            observed_rust_all_passed = False
            continue

        if plat_name in platform_ref_map:
            ref_plat = _as_dict(platform_ref_map[plat_name]) or {}
            if ref_plat.get("full_probe_rows") != expected_rows:
                violations.append(
                    AuditViolation(
                        "platform_row_count_mismatch",
                        f"platform_receipt.platforms.{plat_name}",
                        f"platform_receipt rows={ref_plat.get('full_probe_rows')!r} "
                        f"!= contract rows={expected_rows}",
                    )
                )

        plat_receipt = _as_dict(receipt_platforms.get(plat_name))
        if plat_receipt is None:
            violations.append(
                AuditViolation(
                    "missing_platform",
                    f"receipt.platforms.{plat_name}",
                    f"platform {plat_name} missing from receipt",
                )
            )
            observed_primary_all_passed = False
            observed_rust_all_passed = False
            continue

        present_stages = set(plat_receipt.keys())
        missing_stages = [st for st in REQUIRED_STAGES if st not in present_stages]
        extra_stages = sorted(present_stages - set(REQUIRED_STAGES))
        for st in missing_stages:
            violations.append(
                AuditViolation(
                    "missing_stage",
                    f"receipt.platforms.{plat_name}.{st}",
                    f"stage {st} was dropped from the full 6-stage family",
                )
            )
            observed_primary_all_passed = False
            observed_rust_all_passed = False
        for st in extra_stages:
            violations.append(
                AuditViolation(
                    "unexpected_stage",
                    f"receipt.platforms.{plat_name}.{st}",
                    f"unexpected stage {st} outside frozen 6-stage family",
                )
            )

        stage_summaries: dict[str, dict[str, Any]] = {}
        for st in REQUIRED_STAGES:
            if st not in plat_receipt:
                continue
            stage_data = _as_dict(plat_receipt[st])
            if stage_data is None:
                violations.append(
                    AuditViolation(
                        "invalid_stage_record",
                        f"receipt.platforms.{plat_name}.{st}",
                        "stage entry must be a JSON object",
                    )
                )
                observed_primary_all_passed = False
                observed_rust_all_passed = False
                continue

            stage_rows = stage_data.get("rows")
            if not _is_int(stage_rows) or stage_rows != expected_rows:
                violations.append(
                    AuditViolation(
                        "stage_row_count_mismatch",
                        f"receipt.platforms.{plat_name}.{st}.rows",
                        f"rows={stage_rows!r} expected_rows={expected_rows}",
                    )
                )

            exact_stage = st in EXACT_STAGES
            pairs_raw = _as_dict(stage_data.get("pairs")) or {}
            supp_raw = _as_dict(stage_data.get("supplementary_pairs")) or {}

            stage_primary_passed = True
            stage_rust_passed = True
            pair_summaries: dict[str, dict[str, Any]] = {}
            for pair_name in REQUIRED_PRIMARY_PAIRS:
                pdata = _as_dict(pairs_raw.get(pair_name))
                if pdata is None:
                    violations.append(
                        AuditViolation(
                            "missing_required_pair",
                            f"receipt.platforms.{plat_name}.{st}.pairs.{pair_name}",
                            f"required primary pair {pair_name} missing",
                        )
                    )
                    stage_primary_passed = False
                    if pair_name in RUST_PAIRS:
                        stage_rust_passed = False
                    continue
                p_ok, p_summary = _audit_pair(
                    pair_name,
                    pdata,
                    expected_rows=expected_rows,
                    exact_stage=exact_stage,
                    location=f"receipt.platforms.{plat_name}.{st}.pairs.{pair_name}",
                    violations=violations,
                )
                pair_summaries[pair_name] = p_summary
                stage_primary_passed = stage_primary_passed and p_ok
                if pair_name in RUST_PAIRS:
                    stage_rust_passed = stage_rust_passed and p_ok

            supp_summaries: dict[str, dict[str, Any]] = {}
            for pair_name, pdata_raw in sorted(supp_raw.items()):
                pdata = _as_dict(pdata_raw)
                if pdata is None:
                    violations.append(
                        AuditViolation(
                            "invalid_supplementary_pair",
                            f"receipt.platforms.{plat_name}.{st}.supplementary_pairs.{pair_name}",
                            "supplementary pair must be a JSON object",
                        )
                    )
                    observed_supplementary_all_passed = False
                    continue
                p_ok, p_summary = _audit_pair(
                    pair_name,
                    pdata,
                    expected_rows=expected_rows,
                    exact_stage=exact_stage,
                    location=(
                        f"receipt.platforms.{plat_name}.{st}.supplementary_pairs.{pair_name}"
                    ),
                    violations=violations,
                )
                supp_summaries[pair_name] = p_summary
                observed_supplementary_all_passed = observed_supplementary_all_passed and p_ok
                if pair_name in RUST_PAIRS:
                    stage_rust_passed = stage_rust_passed and p_ok

            stage_status_claimed = str(stage_data.get("status", "")).lower()
            if not stage_primary_passed and stage_status_claimed in PASS_STATUS_LABELS:
                violations.append(
                    AuditViolation(
                        "masked_stage_failure",
                        f"receipt.platforms.{plat_name}.{st}",
                        f"failing stage labeled {stage_status_claimed!r}",
                    )
                )

            if not stage_rust_passed and (
                stage_data.get("rust_replaces_reference") is True
                or stage_data.get("rust_stage_qualified") is True
            ):
                violations.append(
                    AuditViolation(
                        "unqualified_rust_replacement",
                        f"receipt.platforms.{plat_name}.{st}",
                        "unqualified Rust stage claims replacement of C/R reference backend",
                    )
                )

            observed_primary_all_passed = observed_primary_all_passed and stage_primary_passed
            observed_rust_all_passed = observed_rust_all_passed and stage_rust_passed
            stage_summaries[st] = {
                "rows": stage_rows,
                "exact_stage": exact_stage,
                "primary_all_passed": stage_primary_passed,
                "rust_stage_passed": stage_rust_passed,
                "honest_status": "passed" if stage_primary_passed else "held",
                "pairs": pair_summaries,
                "supplementary_pairs": supp_summaries,
            }

        platform_summaries[plat_name] = {
            "expected_rows": expected_rows,
            "stages_present": sorted(present_stages),
            "stages": stage_summaries,
        }

    if not observed_primary_all_passed:
        if receipt.get("all_parity_passed") is True:
            violations.append(
                AuditViolation(
                    "masked_receipt_all_parity_passed",
                    "receipt.all_parity_passed",
                    "primary parity failed but all_parity_passed is true",
                )
            )
        declared_qual = str(receipt.get("parity_qualification", "")).lower()
        if declared_qual != "held":
            violations.append(
                AuditViolation(
                    "dishonest_parity_qualification",
                    "receipt.parity_qualification",
                    f"expected 'held' on primary parity failure, got {declared_qual!r}",
                )
            )

    if not observed_rust_all_passed:
        if (
            receipt.get("rust_replaces_reference") is True
            or str(receipt.get("default_backend", "")).lower() == "rust"
        ):
            violations.append(
                AuditViolation(
                    "unqualified_rust_replacement",
                    "receipt",
                    "unqualified Rust backend claims replacement of C/R reference backend",
                )
            )

    if (
        not observed_supplementary_all_passed
        and receipt.get("supplementary_all_parity_passed") is True
    ):
        violations.append(
            AuditViolation(
                "masked_supplementary_parity_passed",
                "receipt.supplementary_all_parity_passed",
                "supplementary parity failed but supplementary_all_parity_passed is true",
            )
        )

    return {
        "audit_passed": len(violations) == 0,
        "violation_count": len(violations),
        "violations": [item.to_dict() for item in violations],
        "frozen_tolerances": {
            "exact_stages": list(EXACT_STAGES),
            "tolerant_stages": list(TOLERANT_STAGES),
            "absolute_tolerance": abs_tol,
            "relative_tolerance": rel_tol,
        },
        "observed_primary_all_passed": observed_primary_all_passed,
        "observed_rust_all_passed": observed_rust_all_passed,
        "observed_supplementary_all_passed": observed_supplementary_all_passed,
        "observed_parity_qualification": "qualified" if observed_primary_all_passed else "held",
        "rust_replacement_authorized": False,
        "platforms": platform_summaries,
    }


def evaluate_synthetic_stage_fixture(
    stage_vectors: dict[str, tuple[list[float | None], list[float | None]]],
    *,
    abs_tol: float = 1e-12,
    rel_tol: float = 1e-12,
    claimed_stage_status: dict[str, str] | None = None,
    claimed_rust_replacement: bool = False,
) -> dict[str, Any]:
    """Evaluate probe-level 6-stage parity with max/RMS deviations and anti-masking."""
    violations: list[AuditViolation] = []
    if (
        not _is_finite_number(abs_tol)
        or float(abs_tol) <= 0.0
        or not _is_finite_number(rel_tol)
        or float(rel_tol) <= 0.0
    ):
        violations.append(
            AuditViolation(
                "invalid_frozen_tolerance",
                "synthetic.tolerances",
                f"abs_tol={abs_tol!r} rel_tol={rel_tol!r}",
            )
        )

    present = set(stage_vectors.keys())
    for stage in REQUIRED_STAGES:
        if stage not in present:
            violations.append(
                AuditViolation(
                    "missing_stage",
                    f"synthetic.{stage}",
                    f"stage {stage} dropped from 6-stage family",
                )
            )
    for extra in sorted(present - set(REQUIRED_STAGES)):
        violations.append(
            AuditViolation(
                "unexpected_stage",
                f"synthetic.{extra}",
                f"unexpected stage {extra}",
            )
        )

    stage_results: dict[str, dict[str, Any]] = {}
    all_stages_passed = len(violations) == 0

    for stage in REQUIRED_STAGES:
        if stage not in stage_vectors:
            all_stages_passed = False
            continue
        ref_vec, cand_vec = stage_vectors[stage]
        if len(ref_vec) != len(cand_vec):
            violations.append(
                AuditViolation(
                    "vector_length_mismatch",
                    f"synthetic.{stage}",
                    f"len(ref)={len(ref_vec)} != len(cand)={len(cand_vec)}",
                )
            )
            all_stages_passed = False
            continue

        exact_stage = stage in EXACT_STAGES
        paired_finite = 0
        both_na = 0
        na_mismatches = 0
        over_tolerance = 0
        abs_errors: list[float] = []
        rel_errors: list[float] = []

        for idx, (r_val, c_val) in enumerate(zip(ref_vec, cand_vec, strict=True)):
            if r_val is None and c_val is None:
                both_na += 1
                continue
            if r_val is None or c_val is None:
                na_mismatches += 1
                continue
            if not _is_finite_number(r_val) or not _is_finite_number(c_val):
                violations.append(
                    AuditViolation(
                        "nonfinite_value",
                        f"synthetic.{stage}[{idx}]",
                        f"non-finite value ref={r_val!r} cand={c_val!r}",
                    )
                )
                over_tolerance += 1
                continue
            paired_finite += 1
            within, abs_err, rel_err = _pair_is_within_tolerance(
                float(r_val),
                float(c_val),
                exact_stage=exact_stage,
                abs_tol=abs_tol,
                rel_tol=rel_tol,
            )
            abs_errors.append(abs_err)
            rel_errors.append(rel_err)
            if not within:
                over_tolerance += 1

        matched_probes = paired_finite + both_na
        if matched_probes <= 0 or paired_finite <= 0:
            violations.append(
                AuditViolation(
                    "zero_matched_probes",
                    f"synthetic.{stage}",
                    f"matched_probes={matched_probes} paired_finite={paired_finite}",
                )
            )

        max_abs = max(abs_errors, default=0.0)
        rms_abs = (
            math.sqrt(sum(err * err for err in abs_errors) / len(abs_errors)) if abs_errors else 0.0
        )
        max_rel = max(rel_errors, default=0.0)
        rms_rel = (
            math.sqrt(sum(err * err for err in rel_errors) / len(rel_errors)) if rel_errors else 0.0
        )
        stage_passed = paired_finite > 0 and na_mismatches == 0 and over_tolerance == 0
        honest_status = "passed" if stage_passed else "held"
        all_stages_passed = all_stages_passed and stage_passed

        if claimed_stage_status is not None and stage in claimed_stage_status:
            claimed = claimed_stage_status[stage].lower()
            if not stage_passed and claimed in PASS_STATUS_LABELS:
                violations.append(
                    AuditViolation(
                        "masked_stage_failure",
                        f"synthetic.{stage}",
                        f"stage breached tolerance but claimed status {claimed!r}",
                    )
                )

        stage_results[stage] = {
            "exact_stage": exact_stage,
            "denominator": len(ref_vec),
            "matched_probes": matched_probes,
            "paired_finite": paired_finite,
            "both_na": both_na,
            "na_mismatches": na_mismatches,
            "over_tolerance": over_tolerance,
            "max_abs_deviation": max_abs,
            "rms_abs_deviation": rms_abs,
            "max_rel_deviation": max_rel,
            "rms_rel_deviation": rms_rel,
            "honest_status": honest_status,
        }

    if claimed_rust_replacement and not all_stages_passed:
        violations.append(
            AuditViolation(
                "unqualified_rust_replacement",
                "synthetic.rust_replacement",
                "unqualified synthetic Rust run claims replacement of C/R reference backend",
            )
        )

    return {
        "audit_passed": len(violations) == 0,
        "all_stages_passed": all_stages_passed,
        "overall_honest_status": "passed" if all_stages_passed else "held",
        "rust_replacement_authorized": False,
        "frozen_tolerances": {
            "absolute_tolerance": abs_tol,
            "relative_tolerance": rel_tol,
        },
        "stages": stage_results,
        "violation_count": len(violations),
        "violations": [item.to_dict() for item in violations],
    }


def audit_srs09_residual_df(models: list[dict[str, Any]]) -> dict[str, Any]:
    """Enforce SRS-09 positive residual-df guard (df > 0) for tested model fits."""
    violations: list[AuditViolation] = []
    if not models:
        violations.append(
            AuditViolation("empty_model_family", "srs09.models", "model list cannot be empty")
        )

    tested_count = 0
    held_count = 0
    min_tested_df: float | None = None

    for idx, model in enumerate(models):
        model_id = str(model.get("model_id", f"model_{idx}"))
        status = str(model.get("status", "")).lower()
        location = f"srs09.{model_id}"

        if status in ALLOWED_HELD_STATUS_LABELS:
            held_count += 1
            continue
        if status not in {"tested", *PASS_STATUS_LABELS}:
            violations.append(
                AuditViolation(
                    "invalid_model_status",
                    location,
                    f"unsupported model status {status!r}",
                )
            )
            continue

        tested_count += 1
        df_raw = model.get("residual_df")
        if not _is_finite_number(df_raw) or float(df_raw) <= 0.0:
            violations.append(
                AuditViolation(
                    "nonpositive_residual_df",
                    location,
                    f"tested model requires residual_df > 0, got {df_raw!r}",
                )
            )
        else:
            df_val = float(df_raw)
            min_tested_df = df_val if min_tested_df is None else min(min_tested_df, df_val)

        mod_df_raw = model.get("moderated_df")
        if mod_df_raw is not None and (
            not _is_finite_number(mod_df_raw) or float(mod_df_raw) <= 0.0
        ):
            violations.append(
                AuditViolation(
                    "nonpositive_moderated_df",
                    location,
                    f"tested model requires moderated_df > 0, got {mod_df_raw!r}",
                )
            )

        n_obs = model.get("n_observations")
        rank = model.get("design_rank")
        if n_obs is not None or rank is not None:
            if (
                not _is_int(n_obs)
                or not _is_int(rank)
                or rank < 1
                or n_obs <= rank
                or not _is_finite_number(df_raw)
                or abs(float(n_obs - rank) - float(df_raw)) > 1e-9
            ):
                violations.append(
                    AuditViolation(
                        "design_rank_df_mismatch",
                        location,
                        f"n_observations={n_obs!r} design_rank={rank!r} residual_df={df_raw!r}",
                    )
                )

    return {
        "audit_passed": len(violations) == 0,
        "model_count": len(models),
        "tested_count": tested_count,
        "held_count": held_count,
        "min_tested_residual_df": min_tested_df,
        "violation_count": len(violations),
        "violations": [item.to_dict() for item in violations],
    }


def extract_srs09_models_from_statistical_receipt(
    stat_receipt: dict[str, Any],
) -> list[dict[str, Any]]:
    """Extract tested and held region/study residual-df records from statistical-receipt.json."""
    models: list[dict[str, Any]] = []
    meta_block = _as_dict(stat_receipt.get("t03_synthetic_meta")) or {}
    results = _as_list(meta_block.get("results")) or []
    for entry_raw in results:
        entry = _as_dict(entry_raw)
        if entry is None:
            continue
        region = str(entry.get("region", "unknown"))
        source = _as_dict(entry.get("source")) or {}
        status = str(source.get("status", "held"))
        if status == "tested":
            for arm in ("discovery", "replication"):
                arm_data = _as_dict(source.get(arm)) or {}
                models.append(
                    {
                        "model_id": f"{region}:{arm}",
                        "status": "tested",
                        "residual_df": arm_data.get("residual_df"),
                        "moderated_df": arm_data.get("moderated_df"),
                    }
                )
        else:
            models.append(
                {
                    "model_id": region,
                    "status": "held",
                    "residual_df": None,
                    "reason": status,
                }
            )
    return models


def audit_srs10_mapping_dispositions(
    disposition_counts: dict[str, Any],
    *,
    expected_total: int,
    declared_precedence: list[str],
    target_universe_size: int | None = None,
    unmeasured_targets: int = 0,
    legacy_divergences_declared: int = 0,
    legacy_divergences_observed: int = 0,
) -> dict[str, Any]:
    """Enforce SRS-10 mapping disposition conservation and target-universe accounting."""
    violations: list[AuditViolation] = []
    if not _is_int(expected_total) or expected_total <= 0:
        violations.append(
            AuditViolation(
                "invalid_expected_total",
                "srs10.expected_total",
                f"expected_total must be positive int, got {expected_total!r}",
            )
        )
    if not declared_precedence or len(set(declared_precedence)) != len(declared_precedence):
        violations.append(
            AuditViolation(
                "invalid_disposition_precedence",
                "srs10.declared_precedence",
                "declared_precedence must be non-empty with unique keys",
            )
        )

    precedence_set = set(declared_precedence)
    observed_keys = set(disposition_counts.keys())
    for key in sorted(observed_keys - precedence_set):
        violations.append(
            AuditViolation(
                "undeclared_disposition_key",
                f"srs10.dispositions.{key}",
                f"disposition key {key!r} is absent from declared_precedence",
            )
        )
    for key in sorted(precedence_set - observed_keys):
        violations.append(
            AuditViolation(
                "missing_disposition_key",
                f"srs10.dispositions.{key}",
                f"declared precedence key {key!r} missing from disposition_counts",
            )
        )

    total_counted = 0
    for key, raw_count in sorted(disposition_counts.items()):
        if not _is_int(raw_count) or raw_count < 0:
            violations.append(
                AuditViolation(
                    "invalid_disposition_count",
                    f"srs10.dispositions.{key}",
                    f"expected non-negative int, got {raw_count!r}",
                )
            )
        else:
            total_counted += raw_count

    if _is_int(expected_total) and expected_total > 0 and total_counted != expected_total:
        violations.append(
            AuditViolation(
                "disposition_total_mismatch",
                "srs10.dispositions",
                f"sum(dispositions)={total_counted} != expected_total={expected_total}",
            )
        )

    if target_universe_size is not None:
        if (
            not _is_int(target_universe_size)
            or target_universe_size <= 0
            or not _is_int(unmeasured_targets)
            or unmeasured_targets < 0
            or total_counted + unmeasured_targets != target_universe_size
        ):
            violations.append(
                AuditViolation(
                    "target_universe_accounting_mismatch",
                    "srs10.target_universe",
                    f"counted={total_counted} + unmeasured={unmeasured_targets!r} "
                    f"!= target_universe_size={target_universe_size!r}",
                )
            )

    if (
        not _is_int(legacy_divergences_declared)
        or not _is_int(legacy_divergences_observed)
        or legacy_divergences_declared < 0
        or legacy_divergences_declared != legacy_divergences_observed
    ):
        violations.append(
            AuditViolation(
                "undeclared_legacy_divergence",
                "srs10.legacy_divergences",
                f"declared={legacy_divergences_declared!r} "
                f"observed={legacy_divergences_observed!r}",
            )
        )

    return {
        "audit_passed": len(violations) == 0,
        "expected_total": expected_total,
        "observed_total": total_counted,
        "target_universe_size": target_universe_size,
        "unmeasured_targets": unmeasured_targets,
        "legacy_divergences_declared": legacy_divergences_declared,
        "violation_count": len(violations),
        "violations": [item.to_dict() for item in violations],
    }


def build_synthetic_stage_vectors() -> dict[str, tuple[list[float | None], list[float | None]]]:
    """Deterministic synthetic 6-stage fixture matching WP-RD-NATIVE-PARITY-01 behavior."""
    return {
        "raw": ([100.0, 250.0, None, 512.0], [100.0, 250.0, None, 512.0]),
        "Q": ([100.0, 250.0, None, 512.0], [100.0, 250.0, None, 512.0]),
        "QC": ([100.0, 250.0, None, 512.0], [100.0, 250.0, None, 512.0]),
        "QCD": ([0.125, 0.5, 0.875, None], [0.125, 0.5025, 0.875, None]),
        "QCDP": ([0.01, 0.25, 0.75, 0.99], [0.01, 0.255, 0.745, 0.99]),
        "QCDPB": ([0.1, 0.4, 0.6, 0.9], [0.1, 0.41, 0.59, 0.9]),
    }


def _audit_retained_srs10(
    platform_receipt: dict[str, Any],
    mapping_receipt: dict[str, Any],
) -> dict[str, Any]:
    comp = _as_dict(platform_receipt.get("comparison")) or {}
    common_audit = audit_srs10_mapping_dispositions(
        _as_dict(comp.get("dispositions")) or {},
        expected_total=int(comp["common_cpg_groups"]),
        declared_precedence=list(cast(list[str], comp["disposition_precedence"])),
    )

    epic_total_ok = int(comp["common_cpg_groups"]) + int(comp["EPIC_only"]) == int(
        comp["EPIC_cpg_groups"]
    )
    epicv2_total_ok = int(comp["common_cpg_groups"]) + int(comp["EPICv2_only"]) == int(
        comp["EPICv2_cpg_groups"]
    )

    obs = _as_dict(mapping_receipt.get("observations")) or {}
    legacy_list = _as_list(obs.get("legacy_first_finite_divergences")) or []
    target_ids = _as_list(obs.get("full_target_ids")) or []
    native_prefix_groups = int(obs["reference_collapse_prefix_groups"])
    full_target_groups = int(obs["full_receiving_target_groups"])
    unmeasured = full_target_groups - native_prefix_groups
    mapping_fixture_audit = audit_srs10_mapping_dispositions(
        {"native_mapped_prefix_groups": native_prefix_groups},
        expected_total=native_prefix_groups,
        declared_precedence=["native_mapped_prefix_groups"],
        target_universe_size=len(target_ids),
        unmeasured_targets=unmeasured,
        legacy_divergences_declared=len(legacy_list),
        legacy_divergences_observed=len(legacy_list),
    )

    passed = (
        bool(common_audit["audit_passed"])
        and epic_total_ok
        and epicv2_total_ok
        and bool(mapping_fixture_audit["audit_passed"])
        and mapping_receipt.get("production_mapping_qualified") is False
        and mapping_receipt.get("scientific_admission") is False
    )
    return {
        "audit_passed": passed,
        "platform_common_dispositions": common_audit,
        "epic_group_conservation_ok": epic_total_ok,
        "epicv2_group_conservation_ok": epicv2_total_ok,
        "mapping_fixture_accounting": mapping_fixture_audit,
    }


def _run_negative_controls(
    contract: dict[str, Any],
    receipt: dict[str, Any],
    contract_sha256: str,
) -> dict[str, Any]:
    controls: dict[str, dict[str, Any]] = {}

    # 1. Hidden failure masking: tolerance breach labeled parity_passed=true & qualified
    masked_receipt = copy.deepcopy(receipt)
    masked_receipt["all_parity_passed"] = True
    masked_receipt["parity_qualification"] = "qualified"
    epic_qcd_rust = masked_receipt["platforms"]["EPIC"]["QCD"]["pairs"]["C_vs_Rust"]
    epic_qcd_rust["parity_passed"] = True
    epic_qcd_rust["numeric_fields"]["beta"]["parity_passed"] = True
    masked_res = audit_technical_array_parity(
        contract, masked_receipt, expected_contract_sha256=contract_sha256
    )
    masked_codes = {v["code"] for v in masked_res["violations"]}
    controls["hidden_tolerance_breach_rejected"] = {
        "rejected": not masked_res["audit_passed"],
        "expected_codes_present": {
            "masked_field_failure",
            "masked_pair_failure",
            "masked_receipt_all_parity_passed",
            "dishonest_parity_qualification",
        }
        <= masked_codes,
        "violation_codes": sorted(masked_codes),
    }

    # 2. Dropped stage from the full 6-stage family
    dropped_receipt = copy.deepcopy(receipt)
    del dropped_receipt["platforms"]["EPICv2"]["QCDP"]
    dropped_res = audit_technical_array_parity(
        contract, dropped_receipt, expected_contract_sha256=contract_sha256
    )
    dropped_codes = {v["code"] for v in dropped_res["violations"]}
    controls["dropped_stage_rejected"] = {
        "rejected": not dropped_res["audit_passed"],
        "expected_codes_present": "missing_stage" in dropped_codes,
        "violation_codes": sorted(dropped_codes),
    }

    # 3. Unqualified Rust stage claiming replacement of C/R reference backend
    rust_claim_receipt = copy.deepcopy(receipt)
    rust_claim_receipt["rust_replaces_reference"] = True
    rust_claim_receipt["platforms"]["EPICv2"]["QCDPB"]["rust_replaces_reference"] = True
    rust_claim_res = audit_technical_array_parity(
        contract, rust_claim_receipt, expected_contract_sha256=contract_sha256
    )
    rust_claim_codes = {v["code"] for v in rust_claim_res["violations"]}
    controls["unqualified_rust_replacement_rejected"] = {
        "rejected": not rust_claim_res["audit_passed"],
        "expected_codes_present": "unqualified_rust_replacement" in rust_claim_codes,
        "violation_codes": sorted(rust_claim_codes),
    }

    # 4. Zero matched probes on synthetic stage comparison
    zero_vectors = build_synthetic_stage_vectors()
    zero_vectors["Q"] = ([None, None], [None, None])
    zero_res = evaluate_synthetic_stage_fixture(zero_vectors)
    zero_codes = {v["code"] for v in zero_res["violations"]}
    controls["zero_matched_probes_rejected"] = {
        "rejected": not zero_res["audit_passed"],
        "expected_codes_present": "zero_matched_probes" in zero_codes,
        "violation_codes": sorted(zero_codes),
    }

    # 5. SRS-09 non-positive residual degrees of freedom (df <= 0)
    srs09_bad = audit_srs09_residual_df(
        [
            {"model_id": "saturated_zero_df", "status": "tested", "residual_df": 0.0},
            {
                "model_id": "overparameterized_neg_df",
                "status": "tested",
                "residual_df": -2.0,
                "n_observations": 4,
                "design_rank": 6,
            },
        ]
    )
    srs09_codes = {v["code"] for v in srs09_bad["violations"]}
    controls["srs09_nonpositive_residual_df_rejected"] = {
        "rejected": not srs09_bad["audit_passed"],
        "expected_codes_present": {"nonpositive_residual_df", "design_rank_df_mismatch"}
        <= srs09_codes,
        "violation_codes": sorted(srs09_codes),
    }

    # 6. SRS-10 disposition accounting mismatch / silently dropped targets
    srs10_bad = audit_srs10_mapping_dispositions(
        {"same_unique_anchor": 8, "coordinate_conflict": 1},
        expected_total=10,
        declared_precedence=["same_unique_anchor", "coordinate_conflict"],
        target_universe_size=12,
        unmeasured_targets=1,
    )
    srs10_codes = {v["code"] for v in srs10_bad["violations"]}
    controls["srs10_disposition_mismatch_rejected"] = {
        "rejected": not srs10_bad["audit_passed"],
        "expected_codes_present": {
            "disposition_total_mismatch",
            "target_universe_accounting_mismatch",
        }
        <= srs10_codes,
        "violation_codes": sorted(srs10_codes),
    }

    all_passed = all(
        bool(item["rejected"]) and bool(item["expected_codes_present"])
        for item in controls.values()
    )
    return {
        "all_negative_controls_passed": all_passed,
        "control_count": len(controls),
        "controls": controls,
    }


def run_full_audit(repo_root: Path) -> dict[str, Any]:
    """Run read-only retained-file audits and synthetic negative controls."""
    root = repo_root.resolve()
    contract_path = root / DEFAULT_CONTRACT_REL
    receipt_path = root / DEFAULT_RECEIPT_REL
    platform_path = root / DEFAULT_PLATFORM_RECEIPT_REL
    mapping_path = root / DEFAULT_MAPPING_RECEIPT_REL
    statistical_path = root / DEFAULT_STATISTICAL_RECEIPT_REL

    for required_path in (
        contract_path,
        receipt_path,
        platform_path,
        mapping_path,
        statistical_path,
    ):
        if not required_path.is_file():
            raise FileNotFoundError(f"Required read-only audit input missing: {required_path}")

    inputs_sha256 = {
        DEFAULT_CONTRACT_REL: _sha256_file(contract_path),
        DEFAULT_RECEIPT_REL: _sha256_file(receipt_path),
        DEFAULT_PLATFORM_RECEIPT_REL: _sha256_file(platform_path),
        DEFAULT_MAPPING_RECEIPT_REL: _sha256_file(mapping_path),
        DEFAULT_STATISTICAL_RECEIPT_REL: _sha256_file(statistical_path),
    }

    contract = _load_json_object(contract_path)
    receipt = _load_json_object(receipt_path)
    platform_receipt = _load_json_object(platform_path)
    mapping_receipt = _load_json_object(mapping_path)
    statistical_receipt = _load_json_object(statistical_path)

    retained_tech = audit_technical_array_parity(
        contract,
        receipt,
        expected_contract_sha256=inputs_sha256[DEFAULT_CONTRACT_REL],
        platform_receipt=platform_receipt,
    )
    retained_srs09 = audit_srs09_residual_df(
        extract_srs09_models_from_statistical_receipt(statistical_receipt)
    )
    retained_srs10 = _audit_retained_srs10(platform_receipt, mapping_receipt)
    synthetic_stage = evaluate_synthetic_stage_fixture(
        build_synthetic_stage_vectors(),
        claimed_stage_status={
            "raw": "passed",
            "Q": "passed",
            "QC": "passed",
            "QCD": "held",
            "QCDP": "held",
            "QCDPB": "held",
        },
        claimed_rust_replacement=False,
    )
    negative_controls = _run_negative_controls(
        contract, receipt, inputs_sha256[DEFAULT_CONTRACT_REL]
    )

    audit_passed = (
        bool(retained_tech["audit_passed"])
        and bool(retained_srs09["audit_passed"])
        and bool(retained_srs10["audit_passed"])
        and bool(synthetic_stage["audit_passed"])
        and bool(negative_controls["all_negative_controls_passed"])
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "companion_work_package": COMPANION_WORK_PACKAGE_ID,
        "base_revision": EXPECTED_BASE_REVISION,
        "promotes_t07": False,
        "admits_real_cohorts": False,
        "rust_replacement_authorized": False,
        "audit_passed": audit_passed,
        "inputs_sha256": inputs_sha256,
        "retained_technical_array_audit": retained_tech,
        "retained_srs09_audit": retained_srs09,
        "retained_srs10_audit": retained_srs10,
        "synthetic_stage_comparison": synthetic_stage,
        "negative_controls": negative_controls,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Offline read-only parity, tolerance-envelope, SRS-09, and SRS-10 auditor "
            "for WP-RD-NATIVE-PARITY-01."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root containing read-only rare-disease-foundations receipts.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output path for the deterministic JSON audit receipt.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing file at --output.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = run_full_audit(args.repo_root)
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        if args.output.exists() and not args.overwrite:
            print(f"Refusing to overwrite existing output: {args.output}", file=sys.stderr)
            return 2
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 0 if report["audit_passed"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
