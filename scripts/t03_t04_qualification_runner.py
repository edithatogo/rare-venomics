#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic CLI runner and admitted-bundle gate for T03 and T04 qualification suites."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, TypedDict, TypeGuard, cast

from qualification_manifest import (
    CohortControls,
    SharedControlPair,
    cohort_controls,
    declared_guard,
    loads_strict_json,
    read_manifest,
    shared_pairs,
)

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-T03-T04-HOSTED-QUALIFICATION-01"
QUALIFICATION_RECEIPT_NAME: Final[str] = "t03-t04-qualification-receipt.json"
ADMITTED_BUNDLE_RECEIPT_NAME: Final[str] = "t03-t04-admitted-bundle-receipt.json"
DEFAULT_STAGE_TIMEOUT_S: Final[float] = 120.0

HEX_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")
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
RIGHTS_CLASSIFICATION_FIELDS: Final[tuple[str, ...]] = (
    "access_tier",
    "data_classification",
    "classification",
)
FORBIDDEN_BOOL_FIELDS: Final[tuple[str, ...]] = (
    "contains_clinical_data",
    "contains_restricted_data",
    "real_clinical_data",
    "private_data",
    "controlled_access",
    "contains_patient_level_records",
    "contains_private_clinical_narratives",
    "contains_restricted_human_data",
    "contains_phi",
    "contains_pii",
)

ALLOWED_MANIFEST_KEYS: Final = frozenset(
    {
        "schema_version",
        "manifest_id",
        "protocol_hash",
        "data_rights",
        "public_only",
        "shared_control_guard",
        "shared_control_guard_method",
        "cohorts",
        "promotes_t03_results",
        "promotes_t04_results",
        "promotes_scientific_milestone",
        *RIGHTS_CLASSIFICATION_FIELDS,
        *FORBIDDEN_BOOL_FIELDS,
    }
)
ALLOWED_COHORT_KEYS: Final = frozenset(
    {
        "cohort_id",
        "disease",
        "platform",
        "tissue",
        "control_sample_ids",
        "data_rights",
        "study_accession",
        "genome_build",
        "disease_ontology_id",
        *RIGHTS_CLASSIFICATION_FIELDS,
        *FORBIDDEN_BOOL_FIELDS,
    }
)

SuiteChoice = Literal["all", "t03", "t04"]
TrackName = Literal["t03", "t04"]
OutputMode = Literal["out_dir", "output_file", "output_json_check"]
StageStatus = Literal["passed", "failed", "error"]


@dataclass(frozen=True)
class StageSpec:
    """Declarative specification for a single T03 or T04 qualification stage."""

    name: str
    track: TrackName
    script_relpath: str
    output_mode: OutputMode


STAGE_SPECS: Final[tuple[StageSpec, ...]] = (
    StageSpec(
        name="t03_cross_disease_inference",
        track="t03",
        script_relpath="scripts/t03_cross_disease_inference.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t03_provenance_adapter",
        track="t03",
        script_relpath="scripts/t03_provenance_adapter.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t03_shared_control_contrasts",
        track="t03",
        script_relpath="scripts/t03_shared_control_contrasts.py",
        output_mode="output_file",
    ),
    StageSpec(
        name="t04_hierarchical_calibration",
        track="t04",
        script_relpath="scripts/t04_hierarchical_calibration.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t04_incremental_refit_sensitivity",
        track="t04",
        script_relpath="scripts/t04_incremental_refit_sensitivity.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t04_negative_transfer_guard",
        track="t04",
        script_relpath="scripts/t04_negative_transfer_guard.py",
        output_mode="output_file",
    ),
    StageSpec(
        name="t04_sbc_gradient_audit",
        track="t04",
        script_relpath="scripts/t04_sbc_gradient_audit.py",
        output_mode="out_dir",
    ),
    StageSpec(
        name="t04_derivative_hmc_audit",
        track="t04",
        script_relpath="scripts/t04_derivative_hmc_audit.py",
        output_mode="output_json_check",
    ),
)

AGGREGATE_STAGE_PRIMARY_FILES: Final[dict[str, str]] = {
    "t03_provenance_adapter": "t03-provenance-qualification.json",
    "t03_shared_control_contrasts": "receipt.json",
    "t04_incremental_refit_sensitivity": "t04-incremental-refit-sensitivity.json",
    "t04_negative_transfer_guard": "receipt.json",
    "t04_sbc_gradient_audit": "t04-sbc-gradient-qualification.json",
    "t04_derivative_hmc_audit": "receipt.json",
}


# Defaults of the eight registered synthetic workers. A repeated passing row
# must not replace a missing negative control, even when the count is right.
_DESIGNS: Final[dict[str, tuple[str, str, tuple[str, ...]]]] = {
    "t03_cross_disease_inference": (
        "scenarios",
        "scenario",
        (
            "kabuki_sotos_shared",
            "sotos_weaver_divergent_ontology_gain",
            "reciprocal_dosage_mirror",
            "shared_control_dependence_blocked",
        ),
    ),
    "t03_provenance_adapter": (
        "scenarios",
        "scenario_name",
        (
            "clean_independent_concordant",
            "shared_control_overlap",
            "small_arm_and_assay_defects",
            "divergent_distinct_transfer",
        ),
    ),
    "t03_shared_control_contrasts": (
        "checks",
        "name",
        (
            "null_sum_exact_t_calibrated",
            "null_sum_naive_inflated",
            "null_diff_exact_t_calibrated",
            "null_diff_naive_overconservative",
            "null_omnibus_pooled_exact_f_calibrated",
            "null_omnibus_naive_inflated",
            "welch_omnibus_finite_df_held",
            "mirror_null_exact_vs_naive_separation",
            "reciprocal_panel_denominators_and_mirror_recovery",
            "three_arm_panel_denominators_preserved",
        ),
    ),
    "t04_hierarchical_calibration": (
        "regimes",
        "regime",
        (
            "homogeneous_shared",
            "moderate_heterogeneity",
            "discordant_negative_transfer_trap",
            "small_k_sparse",
        ),
    ),
    "t04_incremental_refit_sensitivity": (
        "scenarios",
        "scenario",
        (
            "stable_incremental_refit",
            "prior_conflict_sign_flip",
            "loso_single_outlier_study",
            "borderline_interval_instability",
        ),
    ),
    "t04_negative_transfer_guard": (
        "regimes",
        "regime",
        (
            "well_specified_multi_source",
            "poisoned_regulatory_source",
            "adversarial_misspecified_prior",
        ),
    ),
    "t04_sbc_gradient_audit": (
        "scenarios",
        "scenario",
        (
            "well_calibrated_normal_normal",
            "missing_jacobian_negative_control",
            "under_dispersed_collapsed_tau_negative_control",
            "location_biased_unscaled_se_negative_control",
        ),
    ),
    "t04_derivative_hmc_audit": (
        "funnel_regimes",
        "regime",
        (
            "low_information_neals_funnel",
            "high_information_data_dominated",
        ),
    ),
}

_PRIMARY: Final = {
    **AGGREGATE_STAGE_PRIMARY_FILES,
    "t03_cross_disease_inference": "cross-disease-qualification.json",
    "t04_hierarchical_calibration": "t04-calibration-report.json",
}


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
    promotes_t03_results: Literal[False]
    promotes_t04_results: Literal[False]
    promotes_scientific_milestone: Literal[False]
    stages: list[StageReceipt]


class AdmittedBundleReceipt(TypedDict):
    """Top-level receipt emitted by the admitted-bundle-check subcommand."""

    schema_version: int
    scientific_admission: Literal[False]
    work_package_id: str
    mode: Literal["admitted-bundle-check"]
    expected_sha256: str | None
    actual_sha256: str | None
    sha256_matched: bool
    strict_json_verified: bool
    protocol_hash: str | None
    data_rights: str | None
    cohort_count: int
    admitted_for_execution: bool
    violations: list[str]
    shared_control_pairs: list[SharedControlPair]
    promotes_t03_results: Literal[False]
    promotes_t04_results: Literal[False]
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
            if key_lower in ("admits_real_cohorts", "real_clinical_data") and item is not False:
                violations.append(f"synthetic_scope_violation:{key_path}")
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


def _as_dict(value: object) -> dict[str, object] | None:
    if isinstance(value, dict):
        return cast(dict[str, object], value)
    return None


def _as_list(value: object) -> list[object] | None:
    if isinstance(value, list):
        return cast(list[object], value)
    return None


def _bounded(value: object, upper: float = sys.float_info.max) -> TypeGuard[int | float]:
    # Comparing before any float conversion also handles unusually large JSON integers.
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= upper


def _count(value: object, expected: int) -> bool:
    return type(value) is int and value == expected


def _rows(value: object) -> list[dict[str, object]]:
    return [_as_dict(row) or {} for row in _as_list(value) or []]


def _unique_ids(rows: list[dict[str, object]], key: str, size: int) -> bool:
    ids = [row.get(key) for row in rows]
    return len(ids) == size and all(isinstance(v, str) and v for v in ids) and len(set(ids)) == size


def _family(value: object, size: int, tested: int) -> bool:
    data = _as_dict(value) or {}
    return (
        _count(data.get("family_size"), size)
        and _count(data.get("tested_count"), tested)
        and _count(data.get("missing_count"), size - tested)
    )


def _region_comparison(value: object, label: str) -> bool:
    """The 25 synthetic regions stay in both families, including held rows."""
    data = _as_dict(value) or {}
    rows = _rows(data.get("regions"))
    counts = _as_dict(data.get("counts")) or {}
    held = label == "held_dependence_blocked"
    classes = (
        {"reciprocal_mirror", "same_direction_concordant", "asymmetric_dosage", "unresolved"}
        if label == "reciprocal_mirror"
        else {"shared_concordant", "disease_divergent", "unresolved_insufficient_evidence"}
    )
    if not (
        _count(data.get("n_regions"), 25)
        and _unique_ids(rows, "region_id", 25)
        and {row["region_id"] for row in rows} == {f"chr1_bin_{i:03d}" for i in range(1, 26)}
        and data.get("independent_replication_admitted") is (not held)
        and all(row.get("classification") == label for row in rows)
        and set(counts) == classes | {"held_dependence_blocked", "held_unmatched_region"}
        and _count(counts.get(label), 25)
        and all(_count(n, 0) for key, n in counts.items() if key != label)
    ):
        return False
    groups = (
        ("bh_mirror_summary", "bh_same_direction_summary")
        if label == "reciprocal_mirror"
        else ("bh_summary", "bh_shared_summary")
    )
    for key in groups:
        family = _as_dict(data.get(key)) or {}
        results = _rows(family.get("results"))
        if not (
            _family(family, 25, 0 if held else 25)
            and len(results) == 25
            and all(
                _count(row.get("index"), i)
                and row.get("disposition") == ("missing_none" if held else "tested")
                for i, row in enumerate(results)
            )
        ):
            return False
    return True


def _panel_family(
    value: object, expected: dict[str, bool], probabilities: dict[str, object] | None = None
) -> bool:
    """Check synthetic correction families by locus, including the untested rows."""
    family = _as_dict(value) or {}
    entries = _rows(family.get("entries"))
    if not (
        _family(family, len(expected), sum(expected.values()))
        and _unique_ids(entries, "locus_id", len(expected))
    ):
        return False
    for entry in entries:
        tested = expected.get(str(entry["locus_id"]))
        if tested is None:
            return False
        if (
            probabilities is not None
            and entry.get("p_value") != probabilities[str(entry["locus_id"])]
        ):
            return False
        for key in ("p_value", "q_bh"):
            if key not in entry or not (_bounded(entry[key], 1) if tested else entry[key] is None):
                return False
    return True


def _omnibus(item: dict[str, object], mode: str, arms: int) -> bool:
    """A held Welch F test must not carry any pooled test result."""
    if not _count(item.get("df_num"), arms):
        return False
    if mode == "welch":
        return item.get("omnibus_f_status") == "welch_omnibus_held" and all(
            key in item and item[key] is None
            for key in ("df_denom", "hotelling_f_exact", "p_hotelling_f_exact")
        )
    return (
        item.get("omnibus_f_status") == "pooled_exact_f"
        and item.get("df_denom") == 66.0
        and _bounded(item.get("hotelling_f_exact"))
        and _bounded(item.get("p_hotelling_f_exact"), 1)
    )


def _panels(report: dict[str, object]) -> bool:
    for key, mode in (
        ("three_arm_panel_welch", "welch"),
        ("three_arm_panel_pooled", "pooled"),
        ("reciprocal_panel", "welch"),
    ):
        reciprocal = key == "reciprocal_panel"
        prefix = "chr7" if reciprocal else "chr1_arm3"
        groups = (
            {"mirror": 15, "asym": 10, "same": 10, "null": 20, "missing": 5}
            if reciprocal
            else {"mirror": 2, "shared": 2, "div": 2, "null": 4, "missing": 2}
        )
        expected = {
            f"{prefix}_{group}_{i:02d}": group != "missing"
            for group, size in groups.items()
            for i in range(1, size + 1)
        }
        status = "pooled_exact_f" if mode == "pooled" else "welch_omnibus_held"
        panel = _as_dict(report.get(key)) or {}
        loci = _rows(panel.get("loci"))
        if not (
            _family(panel, len(expected), sum(expected.values()))
            and _unique_ids(loci, "locus_id", len(expected))
            and panel.get("variance_mode") == mode
            and panel.get("omnibus_f_status") == status
        ):
            return False
        probabilities: dict[str, object] = {}
        for row in loci:
            locus = str(row["locus_id"])
            tested = expected.get(locus)
            omnibus = _as_dict(row.get("omnibus")) or {}
            if (
                tested is None
                or row.get("tested") is not tested
                or row.get("variance_mode") != mode
                or "omnibus" not in row
                or (tested and not _omnibus(omnibus, mode, 2 if reciprocal else 3))
                or (not tested and row["omnibus"] is not None)
            ):
                return False
            probabilities[locus] = omnibus.get("p_hotelling_f_exact")
        for name in ("bh_omnibus", "bh_difference", "bh_sum"):
            available = mode == "pooled" if name == "bh_omnibus" else reciprocal
            if name not in panel or not (
                _panel_family(
                    panel[name], expected, probabilities if name == "bh_omnibus" else None
                )
                if available
                else panel[name] is None
            ):
                return False
    return True


# Fixed software fixtures only. A consistent sum within a changed scenario
# cannot establish whether the registered case actually ran.
@dataclass(frozen=True)
class _SyntheticDecision:
    disposition: str
    reason: str
    cohorts: tuple[str, ...]
    counts: tuple[int, int, int]
    coverage: float


_DECISIONS: Final = {
    "clean_independent_concordant": _SyntheticDecision(
        "p1_extension",
        "independent_shared_concordance_supports_p1_extension",
        ("SYN_KABUKI_REF_01", "SYN_SOTOS_IND_01"),
        (10, 2, 8),
        0.85,
    ),
    "shared_control_overlap": _SyntheticDecision(
        "supporting_context_only",
        "shared_control_joint_contrast_lacks_independent_replication",
        ("SYN_GSE74432_SOTOS", "SYN_GSE74432_WEAVER"),
        (8, 4, 8),
        0.86,
    ),
    "small_arm_and_assay_defects": _SyntheticDecision(
        "hold_or_stop",
        "insufficient_region_coverage_or_tested_family",
        ("SYN_FIBRO_LOWCOV_01", "SYN_SOTOS_EPIC_POOL", "SYN_TBRS_SMALL_01"),
        (1, 0, 5),
        0.28,
    ),
    "divergent_distinct_transfer": _SyntheticDecision(
        "p2_combined_e5_e6",
        "distinct_cross_disease_transfer_and_divergence_verified",
        ("SYN_SOTOS_EXT_02", "SYN_WEAVER_EXT_02"),
        (7, 9, 8),
        0.88,
    ),
}


def _decision(case: str, row: dict[str, object], graph: dict[str, object]) -> bool:
    """Do not infer an N2 handoff from the outer success flag."""
    decision = _as_dict(row.get("n2_decision")) or {}
    design = _DECISIONS[case]
    cohorts = list(design.cohorts)
    independent = design.disposition in {"p1_extension", "p2_combined_e5_e6"}
    joint = case == "shared_control_overlap"
    summary = _as_dict(graph.get("summary")) or {}
    assessments = _rows(graph.get("cohort_assessments"))
    if not (
        graph.get("cohort_nodes") == cohorts
        and _count(summary.get("n_cohorts"), len(cohorts))
        and _unique_ids(assessments, "cohort_id", len(cohorts))
        and all(
            item["cohort_id"] in cohorts
            and item.get("admitted_as_independent_replication") is independent
            and item.get("requires_joint_model") is joint
            for item in assessments
        )
    ):
        return False
    for kind, present in (
        ("independent", independent),
        ("blocked", not independent),
        ("joint_model_required", joint),
    ):
        ids = cohorts if present else []
        field = kind.removesuffix("_required")
        if not (
            graph.get(kind + "_cohort_ids") == ids
            and _count(summary.get("n_" + kind + "_cohorts"), len(ids))
            and _count(decision.get("n_" + field + "_cohorts"), len(ids))
        ):
            return False
    shared, divergent, unresolved = design.counts
    total = sum(design.counts)
    return (
        _count(decision.get("schema_version"), 1)
        and decision.get("disposition") == row.get("observed_disposition") == design.disposition
        and decision.get("decision_reason") == design.reason
        and decision.get("admits_real_cohorts") is False
        and decision.get("promotes_t03_results") is False
        and decision.get("e5_e6_handoff_eligible") is (case == "divergent_distinct_transfer")
        and decision.get("coverage_gate_passed") is (design.disposition != "hold_or_stop")
        and decision.get("independent_provenance_gate_passed") is independent
        and decision.get("joint_covariance_gate_passed") is True
        and decision.get("reference_region_coverage") == design.coverage
        and _count(decision.get("n_tested_regions"), total)
        and _count(decision.get("n_shared_concordant"), shared)
        and _count(decision.get("n_disease_divergent"), divergent)
        and _count(decision.get("n_unresolved"), unresolved)
        and decision.get("concordant_fraction") == round(shared / total, 6)
        and type(decision.get("divergent_fraction")) is float
        and decision.get("divergent_fraction") == round(divergent / total, 6)
    )


def _calibration(row: dict[str, object]) -> bool:
    size = 3 if row["regime"] == "small_k_sparse" else 5
    holdout = _as_dict(row.get("holdout")) or {}
    models = _as_dict(holdout.get("models")) or {}
    if not (
        _count(row.get("k"), size)
        and _count(holdout.get("k_studies"), size)
        and _count(holdout.get("n_holdouts"), size)
        and holdout.get("baseline_model") == "zero_null_baseline"
        and set(models)
        == {
            "complete_pooling",
            "hierarchical_dl",
            "hierarchical_pm",
            "selective_pooling",
            "zero_null_baseline",
        }
    ):
        return False
    for name, item in models.items():
        model = _as_dict(item) or {}
        if not (
            model.get("model") == name
            and _count(model.get("n_holdouts"), size)
            and _bounded(model.get("rmse"))
        ):
            return False
        if name in {"hierarchical_pm", "selective_pooling"}:
            prefix = "pm" if name == "hierarchical_pm" else "selective"
            expected = (
                name == "hierarchical_pm" and row["regime"] == "discordant_negative_transfer_trap"
            )
            if not (
                _bounded(row.get(prefix + "_loso_rmse"))
                and row.get(prefix + "_loso_rmse") == model["rmse"]
                and model.get("negative_transfer_detected") is expected
                and row.get(prefix + "_negative_transfer") is expected
            ):
                return False
    return True


def _refit(row: dict[str, object]) -> bool:
    check = _as_dict(row.get("refit_check")) or {}
    regions = _as_dict(check.get("regions")) or {}
    audit = _as_dict(row.get("sensitivity_audit")) or {}
    assessed = _as_dict(audit.get("regions")) or {}
    stable = row["scenario"] == "stable_incremental_refit"
    expected = {
        "stable_incremental_refit": {"reg_stable_1", "reg_stable_2"},
        "prior_conflict_sign_flip": {"reg_prior_conflict"},
        "loso_single_outlier_study": {"reg_outlier"},
        "borderline_interval_instability": {"reg_borderline"},
    }[str(row["scenario"])]
    size = len(expected)
    tol = 1e-12
    if not (
        _count(check.get("n_regions"), size)
        and set(regions) == expected
        and check.get("naive_pooling_drift_detected") is True
        and check.get("tol") == tol
        and _bounded(check.get("max_abs_diff"), tol)
        and _bounded(check.get("max_order_permutation_diff"), tol)
        and _count(audit.get("n_regions"), size)
        and set(regions) == set(assessed)
        and _count(audit.get("n_admitted_stable"), size if stable else 0)
        and _count(audit.get("n_held_unstable"), 0 if stable else size)
    ):
        return False
    for key, item in regions.items():
        region = _as_dict(item) or {}
        detail = _as_dict(assessed[key]) or {}
        status = "admitted_sensitivity_stable" if stable else "held_prior_or_study_unstable"
        if not (
            region.get("region_id") == detail.get("region_id") == key
            and detail.get("status") == status
            and detail.get("interval_exclusion_stable") is stable
            and _count(detail.get("prior_sign_flip_count"), int(key == "reg_prior_conflict"))
            and _count(detail.get("loso_sign_flip_count"), int(key == "reg_outlier"))
            and (key != "reg_outlier" or detail.get("most_influential_study_id") == "S3_OUTLIER")
            and _bounded(region.get("order_permutation_diff"), tol)
        ):
            return False
        for suffix, metric in (("theta_hat", "abs_diff_theta"), ("post_var", "abs_diff_var")):
            joint = region.get("joint_" + suffix)
            prior = region.get("sequential_" + suffix)
            diff = region.get(metric)
            if not (
                type(joint) is float
                and type(prior) is float
                and _bounded(diff, tol)
                and abs(joint - prior) == diff
            ):
                return False
    return True


def _predictive_control(scenario: object, predictive: dict[str, object]) -> bool:
    """Require the triggering ratio for the registered predictive failure."""
    variance = predictive.get("variance_ratio")
    chi2 = predictive.get("chi2_ratio")
    collapsed = scenario == "under_dispersed_collapsed_tau_negative_control"
    biased = scenario == "location_biased_unscaled_se_negative_control"
    calibrated = not (collapsed or biased)
    return (
        predictive.get("calibrated") is calibrated
        and predictive.get("status")
        == ("ppc_calibrated" if calibrated else "ppc_misspecified_flagged")
        and _count(predictive.get("k_studies"), 8)
        and _count(predictive.get("n_draws"), 400)
        and predictive.get("ratio_low") == 0.40
        and predictive.get("ratio_high") == 2.50
        and _bounded(variance)
        and variance >= 0.40
        and (variance > 2.50) is collapsed
        and _bounded(chi2)
        and chi2 >= 0.40
        and (chi2 > 2.50) is not calibrated
    )


def _calibration_audits(row: dict[str, object]) -> bool:
    gradient = _as_dict(row.get("gradient_audit")) or {}
    points = _rows(gradient.get("points"))
    simulation = _as_dict(row.get("sbc_audit")) or {}
    parameters = _as_dict(simulation.get("parameters")) or {}
    predictive = _as_dict(row.get("ppc_audit")) or {}
    calibrated = row["scenario"] == "well_calibrated_normal_normal"
    gradient_ok = row["scenario"] != "missing_jacobian_negative_control"
    status = "admitted_offline_qualified" if calibrated else "held_negative_control_detected"
    if not (
        row.get("observed_status") == row.get("expected_status") == status
        and gradient.get("passed") is gradient_ok
        and _count(gradient.get("n_points"), 6)
        and len(points) == 6
        and all(
            _count(p.get("point_index"), i) and p.get("passed") is gradient_ok
            for i, p in enumerate(points)
        )
        and _predictive_control(row["scenario"], predictive)
        and simulation.get("calibrated") is calibrated
        and set(parameters) == {"mu", "eta", *(f"theta_{i}" for i in range(5))}
    ):
        return False
    passed = 0
    for name, item in parameters.items():
        param = _as_dict(item) or {}
        flag = param.get("uniformity_passed")
        if param.get("parameter") != name or not isinstance(flag, bool):
            return False
        passed += int(flag)
    return (
        _count(simulation.get("n_parameters_passed"), passed)
        and _count(simulation.get("n_parameters_failed"), len(parameters) - passed)
        and calibrated == (passed == len(parameters))
    )


def _provenance(report: dict[str, object], names: tuple[str, ...]) -> bool:
    cases = _as_dict(report.get("scenarios")) or {}
    if set(cases) != set(names):
        return False
    for name, item in cases.items():
        row = _as_dict(item) or {}
        graph = _as_dict(row.get("provenance_graph")) or {}
        if not (
            row.get("scenario_name") == name
            and _decision(name, row, graph)
            and graph.get("admits_real_cohorts") is False
            and graph.get("promotes_t03_results") is False
            and isinstance(row.get("expected_disposition"), str)
            and row.get("expected_disposition") == row.get("observed_disposition")
            and all(
                _as_list(row.get("expected_" + key + "_cohorts")) is not None
                and row.get("expected_" + key + "_cohorts")
                == row.get("observed_" + key + "_cohorts")
                == graph.get(key + "_cohort_ids")
                for key in ("independent", "blocked")
            )
        ):
            return False
    return True


# Each negative control has a distinct reason and provenance path. Counting
# the failures alone would allow substitution of one control for another.
_GUARD_VIOLATIONS: Final[dict[str, tuple[str, str, list[str]] | None]] = {
    "clean_version_bound_graph": None,
    "direct_outcome_leak_control": (
        "direct_outcome_tag",
        "well_go_GO_CHROMATIN_01",
        ["well_go_GO_CHROMATIN_01", "held_out_disease_outcome"],
    ),
    "transitive_aggregator_leak_control": (
        "transitive_outcome_path",
        "well_go_GO_CHROMATIN_02",
        ["well_go_GO_CHROMATIN_02", "prov_leaky_leaf", "aggregator_bridge", "outcome_hpo_heldout"],
    ),
    "provenance_cycle_control": (
        "provenance_cycle",
        "cyc_beta",
        ["cyc_alpha", "cyc_beta", "cyc_alpha"],
    ),
    "unfrozen_source_control": ("unversioned_source", "go", ["go"]),
}


def _guarded_control(name: str, row: dict[str, object]) -> bool:
    expected = _GUARD_VIOLATIONS[name]
    clean = expected is None
    violations = _as_list(row.get("violations"))
    if violations is None or len(violations) != int(not clean):
        return False
    if expected is not None:
        item = _as_dict(violations[0]) or {}
        if (item.get("violation_type"), item.get("subject_id"), item.get("path")) != expected:
            return False
    return (
        row.get("passed") is clean
        and row.get("fail_closed") is (not clean)
        and row.get("cycle_detected") is (name == "provenance_cycle_control")
        and _count(row.get("direct_leak_count"), int(name == "direct_outcome_leak_control"))
        and _count(
            row.get("transitive_leak_count"), int(name == "transitive_aggregator_leak_control")
        )
    )


def _predictions(arms: dict[str, object], expected: bool, regime: object) -> bool:
    studies = {f"SYN_{side}_{i:02d}" for side in ("NEG", "POS") for i in range(1, 5)}
    for name, item in arms.items():
        arm = _as_dict(item) or {}
        predictions = _rows(arm.get("predictions"))
        if not (
            arm.get("arm") == name
            and _count(arm.get("n_holdouts"), len(studies))
            and _unique_ids(predictions, "study_id", len(studies))
            and {p["study_id"] for p in predictions} == studies
        ):
            return False
        if name == "full_prior" and arm.get("negative_transfer_detected") is not expected:
            return False
        if (
            name == "drop_regulatory"
            and regime == "poisoned_regulatory_source"
            and arm.get("negative_transfer_detected") is not False
        ):
            return False
    return True


def _transfer(report: dict[str, object], rows: list[dict[str, object]]) -> bool:
    controls = _as_dict(report.get("outcome_edge_guard_controls")) or {}
    if set(controls) != set(_GUARD_VIOLATIONS):
        return False
    for name, item in controls.items():
        control = _as_dict(item) or {}
        if not _guarded_control(name, control):
            return False
    for row in rows:
        expected = row["regime"] != "well_specified_multi_source"
        arms = _as_dict(row.get("arms")) or {}
        if not (
            all(
                row.get(k) is expected
                for k in (
                    "expected_negative_transfer",
                    "negative_transfer_detected",
                    "full_prior_negative_transfer_detected",
                )
            )
            and _count(row.get("k_studies"), 8)
            and _count(row.get("n_holdouts"), 8)
            and set(arms)
            == {
                "complete_pooling_baseline",
                "data_only_hierarchical_baseline",
                "drop_go",
                "drop_reactome",
                "drop_regulatory",
                "full_prior",
                "no_prior_baseline",
                "unpooled_baseline",
            }
        ):
            return False
        if not _predictions(arms, expected, row.get("regime")):
            return False
    return True


def _complete_design(name: str, report: dict[str, object]) -> bool:
    group, key, expected = _DESIGNS[name]
    if name == "t03_provenance_adapter":
        return _provenance(report, expected)
    rows = _rows(report.get(group))
    if not _unique_ids(rows, key, len(expected)) or {r[key] for r in rows} != set(expected):
        return False
    if name == "t03_shared_control_contrasts":
        return _panels(report)
    if name == "t04_negative_transfer_guard":
        return _transfer(report, rows)
    for row in rows:
        label = row[key]
        if name == "t03_cross_disease_inference":
            classification = {
                "kabuki_sotos_shared": "shared_concordant",
                "shared_control_dependence_blocked": "held_dependence_blocked",
            }.get(str(label), "disease_divergent")
            if not _region_comparison(row.get("comparison"), classification):
                return False
            if label == "reciprocal_dosage_mirror" and not _region_comparison(
                row.get("reciprocal_dosage"), "reciprocal_mirror"
            ):
                return False
        elif name == "t04_hierarchical_calibration":
            if not _calibration(row):
                return False
        elif name == "t04_incremental_refit_sensitivity":
            if not _refit(row):
                return False
        elif name == "t04_sbc_gradient_audit":
            if not _calibration_audits(row):
                return False
        else:  # t04_derivative_hmc_audit
            winner = "non_centered" if label == "low_information_neals_funnel" else "centered"
            for parametrization in ("centered", "non_centered"):
                result = _as_dict(row.get(parametrization)) or {}
                if (
                    result.get("parameterization") != parametrization
                    or result.get("derivative_audit_passed") is not True
                ):
                    return False
            if not row.get("observed_winner") == row.get("expected_winner") == winner:
                return False
    return True


def _design_violations(stage: str, documents: Mapping[str, object]) -> list[str]:
    """Check the complete registered design independently of the worker's pass flags."""
    primary = _PRIMARY[stage]
    expected = {primary}
    if primary not in {"receipt.json", "t04-calibration-report.json"}:
        expected.add("method-spec.json")
    if set(documents) != expected:
        return [f"stage_design_failed:{stage}:artifact_set"]
    for path, raw in documents.items():
        doc = _as_dict(raw) or {}
        guard = (
            "promotes_t03"
            if stage == "t03_shared_control_contrasts"
            else f"promotes_{stage[:3]}_results"
        )
        clinical = stage == "t04_hierarchical_calibration"
        scope = "real_clinical_data" if clinical else "admits_real_cohorts"
        required = path == primary or stage != "t03_cross_disease_inference"
        if (
            not _count(doc.get("schema_version"), 1)
            or doc.get(guard) is not False
            or (required and doc.get(scope) is not False)
            or (stage == "t04_negative_transfer_guard" and doc.get("promotes_t04") is not False)
        ):
            return [f"stage_design_failed:{stage}:{path}:scope"]
    report = cast(dict[str, object], documents[primary])
    seed = 20261215 if stage in AGGREGATE_STAGE_PRIMARY_FILES else 20261214
    if not _count(report.get("seed"), seed) or not _complete_design(stage, report):
        return [f"stage_design_failed:{stage}:incomplete_or_inconsistent"]
    return []


def _validate_t03_cross_disease_outcomes(
    parsed_by_name: Mapping[str, object],
) -> list[str]:
    """Verify numerical and dependence-guard invariants for t03_cross_disease_inference."""
    violations: list[str] = []
    method_spec = _as_dict(parsed_by_name.get("method-spec.json"))
    if method_spec is None:
        violations.append("stage_outcome_missing_artifact:method-spec.json")
    else:
        for flag in (
            "nonsignificance_is_equivalence",
            "shared_control_independent_replication_allowed",
            "pooled_parental_independent_replication_allowed",
        ):
            if method_spec.get(flag) is not False:
                violations.append(f"stage_outcome_failed:method-spec.json:{flag}")

    report = _as_dict(parsed_by_name.get("cross-disease-qualification.json"))
    if report is None:
        violations.append("stage_outcome_missing_artifact:cross-disease-qualification.json")
        return violations

    scenarios = _as_list(report.get("scenarios"))
    if not scenarios:
        violations.append("stage_outcome_failed:cross-disease-qualification.json:empty_scenarios")
        return violations

    by_name: dict[str, dict[str, object]] = {}
    for item in scenarios:
        entry = _as_dict(item)
        if entry is not None and isinstance(entry.get("scenario"), str):
            by_name[cast(str, entry["scenario"])] = entry

    shared = by_name.get("kabuki_sotos_shared")
    shared_cmp = _as_dict(shared.get("comparison")) if shared is not None else None
    shared_counts = _as_dict(shared_cmp.get("counts")) if shared_cmp is not None else None
    if (
        shared_cmp is None
        or shared_counts is None
        or shared_cmp.get("independent_replication_admitted") is not True
        or not isinstance(shared_counts.get("shared_concordant"), int)
        or cast(int, shared_counts["shared_concordant"]) <= 0
    ):
        violations.append("stage_outcome_failed:t03_cross_disease:kabuki_sotos_shared")

    divergent = by_name.get("sotos_weaver_divergent_ontology_gain")
    div_ablation = _as_dict(divergent.get("ablation")) if divergent is not None else None
    if (
        div_ablation is None
        or div_ablation.get("ontology_adds_predictive_value") is not True
        or div_ablation.get("negative_transfer_detected") is not False
    ):
        violations.append(
            "stage_outcome_failed:t03_cross_disease:sotos_weaver_divergent_ontology_gain"
        )

    mirror = by_name.get("reciprocal_dosage_mirror")
    mirror_dosage = _as_dict(mirror.get("reciprocal_dosage")) if mirror is not None else None
    mirror_counts = _as_dict(mirror_dosage.get("counts")) if mirror_dosage is not None else None
    if (
        mirror_counts is None
        or not isinstance(mirror_counts.get("reciprocal_mirror"), int)
        or cast(int, mirror_counts["reciprocal_mirror"]) <= 0
    ):
        violations.append("stage_outcome_failed:t03_cross_disease:reciprocal_dosage_mirror")

    blocked = by_name.get("shared_control_dependence_blocked")
    blocked_cmp = _as_dict(blocked.get("comparison")) if blocked is not None else None
    blocked_counts = _as_dict(blocked_cmp.get("counts")) if blocked_cmp is not None else None
    if (
        blocked is None
        or blocked.get("ablation") is not None
        or blocked_cmp is None
        or blocked_counts is None
        or blocked_cmp.get("independent_replication_admitted") is not False
        or not isinstance(blocked_counts.get("held_dependence_blocked"), int)
        or cast(int, blocked_counts["held_dependence_blocked"]) <= 0
        or blocked_counts.get("shared_concordant") != 0
    ):
        violations.append(
            "stage_outcome_failed:t03_cross_disease:shared_control_dependence_blocked"
        )

    return violations


def _validate_t04_hierarchical_calibration_outcomes(
    parsed_by_name: Mapping[str, object],
) -> list[str]:
    """Verify refit invariance and negative-transfer traps for t04_hierarchical_calibration."""
    violations: list[str] = []
    report = _as_dict(parsed_by_name.get("t04-calibration-report.json"))
    if report is None:
        return ["stage_outcome_missing_artifact:t04-calibration-report.json"]

    regimes = _as_list(report.get("regimes"))
    if not regimes or len(regimes) < 4:
        return ["stage_outcome_failed:t04_hierarchical_calibration:insufficient_regimes"]

    trap_regime: dict[str, object] | None = None
    for idx, item in enumerate(regimes):
        regime = _as_dict(item)
        if regime is None or regime.get("refit_invariance_passed") is not True:
            violations.append(
                f"stage_outcome_failed:t04_hierarchical_calibration:regimes[{idx}].refit_invariance_passed"
            )
            continue
        if regime.get("regime") == "discordant_negative_transfer_trap":
            trap_regime = regime

    if trap_regime is None:
        violations.append(
            "stage_outcome_failed:t04_hierarchical_calibration:missing_discordant_trap"
        )
    else:
        sel_rmse = trap_regime.get("selective_loso_rmse")
        pm_rmse = trap_regime.get("pm_loso_rmse")
        if (
            trap_regime.get("pm_negative_transfer") is not True
            or trap_regime.get("selective_negative_transfer") is not False
            or not _bounded(sel_rmse)
            or not _bounded(pm_rmse)
            or sel_rmse >= pm_rmse
        ):
            violations.append(
                "stage_outcome_failed:t04_hierarchical_calibration:discordant_negative_transfer_trap"
            )

    return violations


def _validate_aggregate_stage_outcomes(
    stage_name: str,
    parsed_by_name: Mapping[str, object],
) -> list[str]:
    """Verify aggregate and nested numerical check booleans for stages with all_checks_passed."""
    primary_file = AGGREGATE_STAGE_PRIMARY_FILES[stage_name]
    report = _as_dict(parsed_by_name.get(primary_file))
    if report is None:
        return [f"stage_outcome_missing_artifact:{primary_file}"]

    violations: list[str] = []
    if report.get("all_checks_passed") is not True:
        violations.append(f"stage_outcome_failed:{stage_name}:all_checks_passed")

    if stage_name == "t03_provenance_adapter":
        scenarios = _as_dict(report.get("scenarios"))
        if not scenarios:
            violations.append("stage_outcome_failed:t03_provenance_adapter:empty_scenarios")
        else:
            for name, raw_sc in scenarios.items():
                sc = _as_dict(raw_sc)
                if (
                    sc is None
                    or sc.get("check_passed") is not True
                    or sc.get("blocked_independent_invariant_ok") is not True
                ):
                    violations.append(f"stage_outcome_failed:t03_provenance_adapter:{name}")
    elif stage_name == "t03_shared_control_contrasts":
        checks = _as_list(report.get("checks"))
        if not checks:
            violations.append("stage_outcome_failed:t03_shared_control_contrasts:empty_checks")
        else:
            for idx, raw_chk in enumerate(checks):
                chk = _as_dict(raw_chk)
                if chk is None or chk.get("passed") is not True:
                    violations.append(
                        f"stage_outcome_failed:t03_shared_control_contrasts:checks[{idx}]"
                    )
    elif stage_name == "t04_incremental_refit_sensitivity":
        scenarios_list = _as_list(report.get("scenarios"))
        if not scenarios_list:
            violations.append(
                "stage_outcome_failed:t04_incremental_refit_sensitivity:empty_scenarios"
            )
        else:
            for idx, raw_sc in enumerate(scenarios_list):
                sc = _as_dict(raw_sc)
                refit_chk = _as_dict(sc.get("refit_check")) if sc is not None else None
                if (
                    sc is None
                    or sc.get("expected_checks_passed") is not True
                    or refit_chk is None
                    or refit_chk.get("joint_refit_invariant") is not True
                ):
                    violations.append(
                        f"stage_outcome_failed:t04_incremental_refit_sensitivity:scenarios[{idx}]"
                    )
    elif stage_name == "t04_negative_transfer_guard":
        regimes = _as_list(report.get("regimes"))
        if not regimes:
            violations.append("stage_outcome_failed:t04_negative_transfer_guard:empty_regimes")
        else:
            for idx, raw_reg in enumerate(regimes):
                reg = _as_dict(raw_reg)
                if reg is None or reg.get("guard_check_passed") is not True:
                    violations.append(
                        f"stage_outcome_failed:t04_negative_transfer_guard:regimes[{idx}]"
                    )
    elif stage_name == "t04_sbc_gradient_audit":
        scenarios_list = _as_list(report.get("scenarios"))
        if not scenarios_list:
            violations.append("stage_outcome_failed:t04_sbc_gradient_audit:empty_scenarios")
        else:
            for idx, raw_sc in enumerate(scenarios_list):
                sc = _as_dict(raw_sc)
                if sc is None or sc.get("expected_checks_passed") is not True:
                    violations.append(
                        f"stage_outcome_failed:t04_sbc_gradient_audit:scenarios[{idx}]"
                    )
    else:  # t04_derivative_hmc_audit
        jac = _as_dict(report.get("jacobian_equivalence"))
        if jac is None or jac.get("passed") is not True:
            violations.append("stage_outcome_failed:t04_derivative_hmc_audit:jacobian_equivalence")
        for group_key in ("derivative_audits", "reversibility_audits", "energy_scaling_audits"):
            group = _as_dict(report.get(group_key))
            for param in ("centered", "non_centered"):
                sub = _as_dict(group.get(param)) if group is not None else None
                if sub is None or sub.get("passed") is not True:
                    violations.append(
                        f"stage_outcome_failed:t04_derivative_hmc_audit:{group_key}.{param}"
                    )
        funnel_regimes = _as_list(report.get("funnel_regimes"))
        if not funnel_regimes:
            violations.append("stage_outcome_failed:t04_derivative_hmc_audit:empty_funnel_regimes")
        else:
            for idx, raw_fr in enumerate(funnel_regimes):
                fr = _as_dict(raw_fr)
                if fr is None or fr.get("passed") is not True:
                    violations.append(
                        f"stage_outcome_failed:t04_derivative_hmc_audit:funnel_regimes[{idx}]"
                    )

    return violations


def validate_stage_outcomes(
    stage_name: str,
    parsed_by_name: Mapping[str, object],
) -> list[str]:
    """Dispatch stage-specific numerical and invariant acceptance checks."""
    if stage_name == "t03_cross_disease_inference":
        violations = _validate_t03_cross_disease_outcomes(parsed_by_name)
    elif stage_name == "t04_hierarchical_calibration":
        violations = _validate_t04_hierarchical_calibration_outcomes(parsed_by_name)
    elif stage_name in AGGREGATE_STAGE_PRIMARY_FILES:
        violations = _validate_aggregate_stage_outcomes(stage_name, parsed_by_name)
    else:
        return []
    return violations or _design_violations(stage_name, parsed_by_name)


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
    python_executable: str = sys.executable,
) -> list[str]:
    """Construct the deterministic CLI command for a T03 or T04 stage."""
    if spec.output_mode == "out_dir":
        return [python_executable, str(script_path), "--out-dir", str(stage_dir)]
    receipt_path = stage_dir / "receipt.json"
    if spec.output_mode == "output_file":
        return [python_executable, str(script_path), "--output", str(receipt_path)]
    return [python_executable, str(script_path), "--output-json", str(receipt_path), "--check"]


def _prepare_output_dir(output_dir: Path) -> Path:
    if output_dir.is_symlink():
        raise ValueError(f"Output directory must not be a symlink: {output_dir}")
    if output_dir.exists() and not output_dir.is_dir():
        raise ValueError(f"Output path exists and is not a directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir.resolve()


def _stage_environment(repo_root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = "error"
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
    """Execute one qualification stage and validate its strict JSON and non-promotion flags."""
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

    if spec.output_mode != "out_dir":
        stage_dir.mkdir(parents=True, exist_ok=False)

    cmd = build_stage_command(
        spec,
        script_path,
        stage_dir,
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
    if stage_dir.is_dir():
        for entry in sorted(stage_dir.rglob("*")):
            rel_path = entry.relative_to(resolved_output_dir).as_posix()
            if entry.is_symlink():
                violations.append(f"symlink_artifact:{rel_path}")
                continue
            if not entry.is_file():
                continue
            raw_bytes = entry.read_bytes()
            artifacts.append(
                ArtifactDigest(
                    path=rel_path,
                    sha256=sha256_bytes(raw_bytes),
                    bytes=len(raw_bytes),
                )
            )
            if entry.suffix.lower() == ".json":
                try:
                    parsed = loads_strict_json(raw_bytes.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    json_errors += 1
                    violations.append(f"strict_json_error:{rel_path}:{exc}")
                    continue
                json_verified += 1
                parsed_by_name[entry.relative_to(stage_dir).as_posix()] = parsed
                checked_count, promo_violations = find_promotion_violations(parsed)
                promotion_checked += checked_count
                for violation in promo_violations:
                    violations.append(f"{rel_path}:{violation}")
                if isinstance(parsed, dict):
                    parsed_dict = cast(dict[str, object], parsed)
                    if "all_checks_passed" in parsed_dict and (
                        parsed_dict["all_checks_passed"] is not True
                    ):
                        violations.append(f"stage_checks_failed:{rel_path}")

    if exit_code == 0 and json_verified == 0 and json_errors == 0:
        violations.append("no_json_artifacts_emitted")

    if exit_code == 0 and json_errors == 0:
        violations.extend(validate_stage_outcomes(spec.name, parsed_by_name))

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
    """Run selected T03/T04 qualification harnesses and emit a strict JSON receipt."""
    resolved_root = (
        repo_root.resolve() if repo_root is not None else Path(__file__).resolve().parents[1]
    )
    resolved_output_dir = _prepare_output_dir(output_dir)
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
        promotes_t03_results=False,
        promotes_t04_results=False,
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


def _check_optional_rights_fields(
    record: Mapping[str, object],
    prefix: str,
    violations: list[str],
) -> None:
    for field_name in RIGHTS_CLASSIFICATION_FIELDS:
        if field_name in record:
            _check_public_rights_value(record[field_name], f"{prefix}{field_name}", violations)
    for bool_field in FORBIDDEN_BOOL_FIELDS:
        if bool_field in record and record[bool_field] is not False:
            violations.append(f"forbidden_data_flag:{prefix}{bool_field}")


def run_admitted_bundle_check(
    manifest_path: Path,
    expected_sha256: str,
    output_dir: Path,
) -> tuple[int, AdmittedBundleReceipt]:
    """Validate an admitted T03/T04 public cohort manifest and emit a strict JSON receipt."""
    resolved_output_dir = _prepare_output_dir(output_dir)
    receipt_path = resolved_output_dir / ADMITTED_BUNDLE_RECEIPT_NAME
    if receipt_path.exists() or receipt_path.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing receipt: {receipt_path}")

    violations: list[str] = []
    shared_control_pairs: list[SharedControlPair] = []
    actual_sha256: str | None = None
    sha256_matched = False
    strict_json_verified = False
    protocol_hash: str | None = None
    data_rights: str | None = None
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
            if not isinstance(parsed_obj, dict):
                violations.append("manifest_root_not_object")
            else:
                parsed_manifest = cast(dict[str, object], parsed_obj)

    if parsed_manifest is not None:
        _, promo_violations = find_promotion_violations(parsed_manifest)
        if promo_violations:
            violations.append("promotion_flag_violation")

        if set(parsed_manifest) - ALLOWED_MANIFEST_KEYS:
            violations.append("unexpected_manifest_keys")
        schema = parsed_manifest.get("schema_version")
        if type(schema) is not int or schema != SCHEMA_VERSION:
            violations.append("invalid_schema_version")
        if parsed_manifest.get("public_only", True) is not True:
            violations.append("public_only_must_be_true")
        if "manifest_id" in parsed_manifest:
            identifier = parsed_manifest["manifest_id"]
            if not isinstance(identifier, str) or not identifier.strip():
                violations.append("invalid_manifest_id")
        raw_protocol_hash = parsed_manifest.get("protocol_hash")
        if not isinstance(raw_protocol_hash, str) or not is_valid_sha256_hex(
            raw_protocol_hash.strip()
        ):
            violations.append("missing_or_invalid_protocol_hash")
        else:
            protocol_hash = raw_protocol_hash.strip()

        data_rights = _check_public_rights_value(
            parsed_manifest.get("data_rights"),
            "data_rights",
            violations,
        )
        _check_optional_rights_fields(parsed_manifest, "", violations)

        shared_controls_guarded = declared_guard(parsed_manifest, violations)

        raw_cohorts = parsed_manifest.get("cohorts")
        if not isinstance(raw_cohorts, list) or len(cast(Sequence[object], raw_cohorts)) == 0:
            violations.append("missing_or_empty_cohorts")
        else:
            cohorts_seq = cast(Sequence[object], raw_cohorts)
            cohort_count = len(cohorts_seq)
            seen_cohort_ids: set[str] = set()
            parsed_cohorts: list[CohortControls] = []

            for idx, item in enumerate(cohorts_seq):
                if not isinstance(item, dict):
                    violations.append(f"cohort_not_object:cohorts[{idx}]")
                    continue
                cohort = cast(dict[str, object], item)
                cohort_id = f"cohorts[{idx}]"
                if set(cohort) - ALLOWED_COHORT_KEYS:
                    violations.append(f"unexpected_cohort_keys:{cohort_id}")
                for field in ("study_accession", "genome_build", "disease_ontology_id"):
                    if field in cohort:
                        text = cohort[field]
                        if not isinstance(text, str) or not text.strip():
                            violations.append(f"invalid_cohort_{field}:{cohort_id}")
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
                    raw_meta = cohort.get(meta_field)
                    if not isinstance(raw_meta, str) or not raw_meta.strip():
                        violations.append(f"missing_cohort_{meta_field}:{cohort_id}")

                if "data_rights" in cohort:
                    _check_public_rights_value(
                        cohort["data_rights"],
                        f"cohorts[{idx}].data_rights",
                        violations,
                    )
                _check_optional_rights_fields(cohort, f"cohorts[{idx}].", violations)

                parsed_cohorts.append(cohort_controls(cohort, idx, disease, violations))

            shared_control_pairs = shared_pairs(parsed_cohorts, shared_controls_guarded, violations)

    admitted = sha256_matched and not violations
    receipt = AdmittedBundleReceipt(
        schema_version=2,
        scientific_admission=False,
        work_package_id="WP-T03-T04-HOSTED-QUAL-01",
        mode="admitted-bundle-check",
        expected_sha256=expected_clean.lower() if expected_valid else None,
        actual_sha256=actual_sha256,
        sha256_matched=sha256_matched,
        strict_json_verified=strict_json_verified,
        protocol_hash=protocol_hash,
        data_rights=data_rights,
        cohort_count=cohort_count,
        admitted_for_execution=admitted,
        violations=violations,
        shared_control_pairs=shared_control_pairs,
        promotes_t03_results=False,
        promotes_t04_results=False,
        promotes_scientific_milestone=False,
    )
    receipt_path.write_text(dumps_strict_json(receipt), encoding="utf-8")
    return (0 if admitted else 1), receipt


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for the T03-T04 qualification runner."""
    parser = argparse.ArgumentParser(
        description=(
            "Hosted qualification runner and admitted-bundle verifier for T03 "
            "(cross-disease inference, provenance adapter, shared-control contrasts) "
            "and T04 (hierarchical calibration, incremental refit sensitivity, "
            "negative-transfer guard, SBC gradient audit, derivative/HMC audit)."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_parser = subparsers.add_parser(
        "qualify",
        help="Run deterministic T03 and/or T04 offline qualification harnesses.",
    )
    qualify_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for per-stage outputs and qualification receipt.",
    )
    qualify_parser.add_argument(
        "--suite",
        choices=("all", "t03", "t04"),
        default="all",
        help="Qualification suite selection (default: all).",
    )

    bundle_parser = subparsers.add_parser(
        "admitted-bundle-check",
        help="Verify SHA-256, public-only data rights, metadata, and shared-control guards.",
    )
    bundle_parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Path to candidate admitted cohort bundle manifest JSON.",
    )
    bundle_parser.add_argument(
        "--expected-sha256",
        type=str,
        required=True,
        help="Expected 64-character hexadecimal SHA-256 digest of the manifest file.",
    )
    bundle_parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory for the admitted-bundle verification receipt.",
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

    exit_code, bundle_receipt = run_admitted_bundle_check(
        manifest_path=cast(Path, args.manifest),
        expected_sha256=cast(str, args.expected_sha256),
        output_dir=cast(Path, args.output_dir),
    )
    print(dumps_strict_json(bundle_receipt), end="")
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
