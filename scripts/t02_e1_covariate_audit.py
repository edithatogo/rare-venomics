#!/usr/bin/env python3
"""Offline T02.06 E1 epigenetic-age and blood-cell covariate residualization harness.

Scope: offline_synthetic_qualification_only; promotes_t02_results=False;
admits_real_cohorts=False. Pure Python 3.11+ standard-library implementation
mirroring the paired HM450/EPIC technical reference schema (GSE86829/GSE86831)
on synthetic data only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t02-e1-covariate-audit-2026-12-15"
SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; promotes_t02_results=False; admits_real_cohorts=False"
)
QUALIFICATION_SEED = 20261215
CELL_SUM_TOLERANCE = 1e-4
AGE_PAIR_TOLERANCE = 1e-9
RANK_TOLERANCE = 1e-10
BLAND_ALTMAN_Z = 1.96

DEFAULT_MIN_CCC = 0.90
DEFAULT_MAX_ABS_BIAS = 0.25
DEFAULT_MIN_AGE_CCC = 0.90
DEFAULT_MAX_AGE_ABS_BIAS = 1.5
DEFAULT_MAX_VIF = 5.0
DEFAULT_MAX_ABS_SMD = 0.50

PlatformName = Literal["HM450", "EPIC"]
CaseStatus = Literal["case", "control"]
Disposition = Literal[
    "pass_covariate_adjusted",
    "held_collinear_overadjustment",
    "held_platform_discordance",
]

PLATFORMS: tuple[PlatformName, PlatformName] = ("HM450", "EPIC")
CASE_STATUSES: tuple[CaseStatus, CaseStatus] = ("case", "control")
ALL_DISPOSITIONS: tuple[Disposition, ...] = (
    "pass_covariate_adjusted",
    "held_collinear_overadjustment",
    "held_platform_discordance",
)

REQUIRED_RECORD_FIELDS: tuple[str, ...] = (
    "sample_id",
    "technical_pair_id",
    "platform",
    "chronological_age",
    "epigenetic_age",
    "cell_proportions",
    "case_status",
    "probe_m_effect",
)

SYNTHETIC_CELL_TYPES: tuple[str, ...] = (
    "Bcell",
    "CD4T",
    "CD8T",
    "Gran",
    "Mono",
    "NK",
)


class ValidatedTechnicalRecord(TypedDict):
    sample_id: str
    technical_pair_id: str
    platform: PlatformName
    chronological_age: float
    epigenetic_age: float
    cell_proportions: dict[str, float]
    case_status: CaseStatus
    probe_m_effect: float


class PairedSpecimenRecord(TypedDict):
    technical_pair_id: str
    hm450_sample_id: str
    epic_sample_id: str
    case_status: CaseStatus
    chronological_age: float
    hm450_epigenetic_age: float
    epic_epigenetic_age: float
    mean_epigenetic_age: float
    hm450_probe_m_effect: float
    epic_probe_m_effect: float
    mean_probe_m_effect: float
    cell_proportions: dict[str, float]


class PlatformConcordanceMetrics(TypedDict):
    n_pairs: int
    mean_hm450: float
    mean_epic: float
    sd_hm450: float
    sd_epic: float
    ccc: float
    pearson_r: float | None
    bias: float
    sd_diff: float
    mad: float
    median_abs_diff: float
    rmse: float
    bland_altman_loa_lower: float
    bland_altman_loa_upper: float


class CovariateBalanceEntry(TypedDict):
    covariate: str
    mean_cases: float
    sd_cases: float
    mean_controls: float
    sd_controls: float
    pooled_sd: float
    smd: float | None
    imbalanced: bool


class CollinearityResidualizationDiagnostics(TypedDict):
    specimen_count: int
    case_count: int
    control_count: int
    mean_raw_age_diff: float
    dropped_reference_cell_type: str
    design_terms: list[str]
    design_full_rank: bool
    covariate_balance: list[CovariateBalanceEntry]
    max_abs_smd_observed: float | None
    imbalanced_covariates: list[str]
    vif_by_term: dict[str, float | None]
    case_vif: float | None
    max_vif_observed: float | None
    collinear_terms: list[str]
    unadjusted_case_effect: float
    unadjusted_se: float
    adjusted_case_effect: float | None
    adjusted_se: float | None
    adjusted_t_stat: float | None
    adjusted_z_p: float | None
    residual_df: int | None
    r_squared_adjusted_model: float | None
    fwl_case_effect: float | None
    fwl_consistency_abs_diff: float | None
    naive_residualized_case_effect: float | None
    se_inflation_ratio: float | None
    effect_attenuation_ratio: float | None


class AuditThresholds(TypedDict):
    min_ccc: float
    max_abs_bias: float
    min_age_ccc: float
    max_age_abs_bias: float
    max_vif: float
    max_abs_smd: float


class E1CovariateAuditReport(TypedDict):
    schema_version: int
    scope: str
    promotes_t02_results: bool
    admits_real_cohorts: bool
    reference_schema_mirror: str
    record_count: int
    specimen_pair_count: int
    dataset_sha256: str
    thresholds: AuditThresholds
    disposition: Disposition
    platform_concordance_passed: bool
    collinearity_passed: bool
    blocking_reasons: list[str]
    probe_concordance: PlatformConcordanceMetrics
    epigenetic_age_concordance: PlatformConcordanceMetrics
    covariate_diagnostics: CollinearityResidualizationDiagnostics


class ScenarioQualificationResult(TypedDict):
    expected_disposition: Disposition
    observed_disposition: Disposition
    check_passed: bool
    invariant_checks: dict[str, bool]
    audit: E1CovariateAuditReport


class QualificationSuiteReport(TypedDict):
    schema_version: int
    scope: str
    seed: int
    promotes_t02_results: bool
    admits_real_cohorts: bool
    all_checks_passed: bool
    scenarios: dict[str, ScenarioQualificationResult]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    seed: int
    promotes_t02_results: bool
    admits_real_cohorts: bool
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


def _require_non_empty_str(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _require_finite_float(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite real number (bool rejected)")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field} must be finite, got {value!r}")
    return numeric


def _validate_positive_threshold(value: object, field: str) -> float:
    numeric = _require_finite_float(value, field)
    if numeric <= 0.0:
        raise ValueError(f"{field} must be > 0, got {numeric}")
    return numeric


def _validate_ccc_threshold(value: object, field: str) -> float:
    numeric = _require_finite_float(value, field)
    if not 0.0 < numeric <= 1.0:
        raise ValueError(f"{field} must be in (0, 1], got {numeric}")
    return numeric


def _validate_cell_proportions(value: object, context: str) -> dict[str, float]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{context}: cell_proportions must be a mapping")
    raw_map = cast(Mapping[object, object], value)
    if not raw_map:
        raise ValueError(f"{context}: cell_proportions must be non-empty")

    cleaned: dict[str, float] = {}
    for raw_key, raw_prop in raw_map.items():
        cell_name = _require_non_empty_str(raw_key, f"{context}: cell_proportions key")
        if cell_name in cleaned:
            raise ValueError(f"{context}: duplicate normalized cell type {cell_name!r}")
        prop = _require_finite_float(raw_prop, f"{context}: cell_proportions[{cell_name}]")
        if prop < 0.0 or prop > 1.0:
            raise ValueError(f"{context}: cell proportion {cell_name}={prop} outside [0, 1]")
        cleaned[cell_name] = prop

    total = sum(cleaned.values())
    if abs(total - 1.0) > CELL_SUM_TOLERANCE:
        raise ValueError(
            f"{context}: cell_proportions sum {total:.8f} deviates from 1.0 by "
            f">{CELL_SUM_TOLERANCE}"
        )
    return {key: cleaned[key] for key in sorted(cleaned)}


def _require_record_sequence(raw_records: object) -> Sequence[object]:
    if isinstance(raw_records, (str, bytes)) or not isinstance(raw_records, Sequence):
        raise ValueError("records must be a non-empty sequence of record mappings")
    record_seq = cast(Sequence[object], raw_records)
    if not record_seq:
        raise ValueError("records must be non-empty")
    return record_seq


def _require_int_seed(raw_seed: object) -> int:
    if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
        raise ValueError("seed must be an integer (bool rejected)")
    return raw_seed


def validate_paired_records(
    records: Sequence[Mapping[str, object]],
) -> list[ValidatedTechnicalRecord]:
    """Validate paired HM450/EPIC technical-array records fail-closed."""
    record_seq = _require_record_sequence(records)

    validated: list[ValidatedTechnicalRecord] = []
    seen_sample_platform: set[tuple[str, PlatformName]] = set()
    pair_members: dict[str, dict[PlatformName, ValidatedTechnicalRecord]] = {}
    expected_cells: tuple[str, ...] | None = None

    for idx, raw_item in enumerate(record_seq):
        if not isinstance(raw_item, Mapping):
            raise ValueError(f"record[{idx}] must be a mapping")
        record = cast(Mapping[str, object], raw_item)
        missing = [field for field in REQUIRED_RECORD_FIELDS if field not in record]
        if missing:
            raise ValueError(f"record[{idx}] missing required fields: {', '.join(missing)}")

        sample_id = _require_non_empty_str(record["sample_id"], f"record[{idx}].sample_id")
        pair_id = _require_non_empty_str(
            record["technical_pair_id"], f"record[{idx}].technical_pair_id"
        )
        raw_platform = _require_non_empty_str(record["platform"], f"record[{idx}].platform")
        if raw_platform not in PLATFORMS:
            raise ValueError(
                f"record[{idx}].platform must be one of {PLATFORMS}, got {raw_platform!r}"
            )
        platform: PlatformName = raw_platform

        raw_status = _require_non_empty_str(record["case_status"], f"record[{idx}].case_status")
        if raw_status not in CASE_STATUSES:
            raise ValueError(
                f"record[{idx}].case_status must be one of {CASE_STATUSES}, got {raw_status!r}"
            )
        case_status: CaseStatus = raw_status

        chron_age = _require_finite_float(
            record["chronological_age"], f"record[{idx}].chronological_age"
        )
        if chron_age < 0.0:
            raise ValueError(f"record[{idx}].chronological_age must be >= 0, got {chron_age}")

        epi_age = _require_finite_float(record["epigenetic_age"], f"record[{idx}].epigenetic_age")
        if epi_age < 0.0:
            raise ValueError(f"record[{idx}].epigenetic_age must be >= 0, got {epi_age}")

        probe_m = _require_finite_float(record["probe_m_effect"], f"record[{idx}].probe_m_effect")
        cells = _validate_cell_proportions(record["cell_proportions"], f"record[{idx}]")
        cell_keys = tuple(cells.keys())
        if expected_cells is None:
            expected_cells = cell_keys
        elif cell_keys != expected_cells:
            raise ValueError(
                f"record[{idx}] cell_proportions keys {cell_keys} differ from "
                f"expected panel {expected_cells}"
            )

        sample_key = (sample_id, platform)
        if sample_key in seen_sample_platform:
            raise ValueError(f"duplicate (sample_id, platform) pair: {sample_key!r}")
        seen_sample_platform.add(sample_key)

        cleaned_row: ValidatedTechnicalRecord = {
            "sample_id": sample_id,
            "technical_pair_id": pair_id,
            "platform": platform,
            "chronological_age": chron_age,
            "epigenetic_age": epi_age,
            "cell_proportions": cells,
            "case_status": case_status,
            "probe_m_effect": probe_m,
        }

        members = pair_members.setdefault(pair_id, {})
        if platform in members:
            raise ValueError(
                f"duplicate platform {platform!r} within technical_pair_id={pair_id!r}"
            )
        members[platform] = cleaned_row
        validated.append(cleaned_row)

    for pair_id in sorted(pair_members):
        members = pair_members[pair_id]
        if set(members.keys()) != set(PLATFORMS):
            missing_platforms = sorted(set(PLATFORMS) - set(members.keys()))
            raise ValueError(
                f"unpaired technical replicate for technical_pair_id={pair_id!r}; "
                f"missing platform(s): {', '.join(missing_platforms)}"
            )
        hm450_row = members["HM450"]
        epic_row = members["EPIC"]
        if hm450_row["case_status"] != epic_row["case_status"]:
            raise ValueError(f"contradictory case_status within technical_pair_id={pair_id!r}")
        if abs(hm450_row["chronological_age"] - epic_row["chronological_age"]) > AGE_PAIR_TOLERANCE:
            raise ValueError(
                f"contradictory chronological_age within technical_pair_id={pair_id!r}"
            )

    return sorted(validated, key=lambda item: (item["technical_pair_id"], item["platform"]))


def build_paired_specimens(
    validated: Sequence[ValidatedTechnicalRecord],
) -> list[PairedSpecimenRecord]:
    """Collapse validated paired HM450/EPIC records to independent biological specimens."""
    by_pair: dict[str, dict[PlatformName, ValidatedTechnicalRecord]] = {}
    for row in validated:
        by_pair.setdefault(row["technical_pair_id"], {})[row["platform"]] = row

    specimens: list[PairedSpecimenRecord] = []
    for pair_id in sorted(by_pair):
        hm450_row = by_pair[pair_id]["HM450"]
        epic_row = by_pair[pair_id]["EPIC"]
        avg_cells = {
            cell: 0.5 * (hm450_row["cell_proportions"][cell] + epic_row["cell_proportions"][cell])
            for cell in hm450_row["cell_proportions"]
        }
        specimens.append(
            {
                "technical_pair_id": pair_id,
                "hm450_sample_id": hm450_row["sample_id"],
                "epic_sample_id": epic_row["sample_id"],
                "case_status": hm450_row["case_status"],
                "chronological_age": 0.5
                * (hm450_row["chronological_age"] + epic_row["chronological_age"]),
                "hm450_epigenetic_age": hm450_row["epigenetic_age"],
                "epic_epigenetic_age": epic_row["epigenetic_age"],
                "mean_epigenetic_age": 0.5
                * (hm450_row["epigenetic_age"] + epic_row["epigenetic_age"]),
                "hm450_probe_m_effect": hm450_row["probe_m_effect"],
                "epic_probe_m_effect": epic_row["probe_m_effect"],
                "mean_probe_m_effect": 0.5
                * (hm450_row["probe_m_effect"] + epic_row["probe_m_effect"]),
                "cell_proportions": avg_cells,
            }
        )
    return specimens


def _mean(values: Sequence[float]) -> float:
    return math.fsum(values) / len(values)


def _sample_variance(values: Sequence[float], mean_value: float) -> float:
    return math.fsum((val - mean_value) ** 2 for val in values) / (len(values) - 1)


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    count = len(ordered)
    mid = count // 2
    if count % 2 == 1:
        return ordered[mid]
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def compute_platform_concordance(
    hm450_values: Sequence[float],
    epic_values: Sequence[float],
) -> PlatformConcordanceMetrics:
    """Compute paired HM450-versus-EPIC concordance and Bland-Altman statistics."""
    if len(hm450_values) != len(epic_values):
        raise ValueError("hm450_values and epic_values must have equal length")
    n_pairs = len(hm450_values)
    if n_pairs < 2:
        raise ValueError(f"at least 2 technical pairs required for concordance, got {n_pairs}")

    xs = [
        _require_finite_float(val, f"hm450_values[{idx}]") for idx, val in enumerate(hm450_values)
    ]
    ys = [_require_finite_float(val, f"epic_values[{idx}]") for idx, val in enumerate(epic_values)]

    mean_x = _mean(xs)
    mean_y = _mean(ys)
    sample_var_x = _sample_variance(xs, mean_x)
    sample_var_y = _sample_variance(ys, mean_y)

    pop_var_x = math.fsum((val - mean_x) ** 2 for val in xs) / n_pairs
    pop_var_y = math.fsum((val - mean_y) ** 2 for val in ys) / n_pairs
    pop_cov_xy = math.fsum(
        (x_val - mean_x) * (y_val - mean_y) for x_val, y_val in zip(xs, ys, strict=True)
    ) / (n_pairs)

    mean_diff_sq = (mean_x - mean_y) ** 2
    ccc_denom = pop_var_x + pop_var_y + mean_diff_sq
    if ccc_denom == 0.0:
        ccc = 1.0
    else:
        ccc = (2.0 * pop_cov_xy) / ccc_denom

    if pop_var_x > 0.0 and pop_var_y > 0.0:
        pearson_r: float | None = pop_cov_xy / math.sqrt(pop_var_x * pop_var_y)
    else:
        pearson_r = None

    diffs = [y_val - x_val for x_val, y_val in zip(xs, ys, strict=True)]
    abs_diffs = [abs(diff) for diff in diffs]
    bias = _mean(diffs)
    sd_diff = math.sqrt(_sample_variance(diffs, bias))
    mad = _mean(abs_diffs)
    median_abs_diff = _median(abs_diffs)
    rmse = math.sqrt(math.fsum(diff * diff for diff in diffs) / n_pairs)

    return {
        "n_pairs": n_pairs,
        "mean_hm450": mean_x,
        "mean_epic": mean_y,
        "sd_hm450": math.sqrt(sample_var_x),
        "sd_epic": math.sqrt(sample_var_y),
        "ccc": ccc,
        "pearson_r": pearson_r,
        "bias": bias,
        "sd_diff": sd_diff,
        "mad": mad,
        "median_abs_diff": median_abs_diff,
        "rmse": rmse,
        "bland_altman_loa_lower": bias - BLAND_ALTMAN_Z * sd_diff,
        "bland_altman_loa_upper": bias + BLAND_ALTMAN_Z * sd_diff,
    }


def _qr_decompose(
    columns: Sequence[Sequence[float]],
    tol: float = RANK_TOLERANCE,
) -> tuple[list[list[float]], list[list[float]], bool]:
    """Modified Gram-Schmidt QR decomposition over column-major matrix."""
    n_cols = len(columns)
    n_rows = len(columns[0])
    q_cols: list[list[float]] = []
    r_mat: list[list[float]] = [[0.0] * n_cols for _ in range(n_cols)]

    for col_idx in range(n_cols):
        vec = list(columns[col_idx])
        for prev_idx in range(col_idx):
            q_prev = q_cols[prev_idx]
            proj = math.fsum(q_prev[row] * vec[row] for row in range(n_rows))
            r_mat[prev_idx][col_idx] = proj
            vec = [vec[row] - proj * q_prev[row] for row in range(n_rows)]
        norm = math.sqrt(math.fsum(val * val for val in vec))
        if norm <= tol:
            return q_cols, r_mat, False
        r_mat[col_idx][col_idx] = norm
        q_cols.append([val / norm for val in vec])

    return q_cols, r_mat, True


def _back_substitute(r_mat: Sequence[Sequence[float]], rhs: Sequence[float]) -> list[float]:
    n_cols = len(rhs)
    sol = [0.0] * n_cols
    for idx in range(n_cols - 1, -1, -1):
        rem = rhs[idx] - math.fsum(
            r_mat[idx][col_idx] * sol[col_idx] for col_idx in range(idx + 1, n_cols)
        )
        sol[idx] = rem / r_mat[idx][idx]
    return sol


def _ols_fit(
    columns: Sequence[Sequence[float]],
    target: Sequence[float],
    tol: float = RANK_TOLERANCE,
) -> tuple[list[float], list[float], list[float], float, bool]:
    """Fit ordinary least squares via QR decomposition; return full-rank flag."""
    n_cols = len(columns)
    n_rows = len(target)
    if n_rows <= n_cols:
        return [], [], [], 0.0, False

    q_cols, r_mat, full_rank = _qr_decompose(columns, tol=tol)
    if not full_rank:
        return [], [], [], 0.0, False

    qt_y = [math.fsum(q_col[row] * target[row] for row in range(n_rows)) for q_col in q_cols]
    beta = _back_substitute(r_mat, qt_y)

    fitted = [
        math.fsum(columns[col_idx][row] * beta[col_idx] for col_idx in range(n_cols))
        for row in range(n_rows)
    ]
    residuals = [target[row] - fitted[row] for row in range(n_rows)]
    sse = math.fsum(res * res for res in residuals)
    mean_y = _mean(target)
    sst = math.fsum((val - mean_y) ** 2 for val in target)
    r_squared = 1.0 if sst == 0.0 else max(0.0, min(1.0, 1.0 - sse / sst))

    sigma2 = sse / (n_rows - n_cols)
    r_inv_cols: list[list[float]] = []
    for col_idx in range(n_cols):
        unit = [1.0 if row == col_idx else 0.0 for row in range(n_cols)]
        r_inv_cols.append(_back_substitute(r_mat, unit))

    se_list: list[float] = []
    for row_idx in range(n_cols):
        diag_val = math.fsum(r_inv_cols[col_idx][row_idx] ** 2 for col_idx in range(n_cols))
        se_list.append(math.sqrt(max(0.0, sigma2 * diag_val)))

    return beta, se_list, residuals, r_squared, True


def _compute_smd_entry(
    covariate: str,
    case_values: Sequence[float],
    control_values: Sequence[float],
    max_abs_smd: float,
) -> CovariateBalanceEntry:
    mean_cases = _mean(case_values)
    mean_controls = _mean(control_values)
    var_cases = _sample_variance(case_values, mean_cases)
    var_controls = _sample_variance(control_values, mean_controls)
    pooled_sd = math.sqrt(0.5 * (var_cases + var_controls))
    diff = mean_cases - mean_controls
    if pooled_sd > 0.0:
        smd: float | None = diff / pooled_sd
        imbalanced = abs(smd) > max_abs_smd
    elif diff == 0.0:
        smd = 0.0
        imbalanced = False
    else:
        smd = None
        imbalanced = True

    return {
        "covariate": covariate,
        "mean_cases": mean_cases,
        "sd_cases": math.sqrt(var_cases),
        "mean_controls": mean_controls,
        "sd_controls": math.sqrt(var_controls),
        "pooled_sd": pooled_sd,
        "smd": smd,
        "imbalanced": imbalanced,
    }


def compute_covariate_diagnostics(
    specimens: Sequence[PairedSpecimenRecord],
    *,
    max_vif: float = DEFAULT_MAX_VIF,
    max_abs_smd: float = DEFAULT_MAX_ABS_SMD,
) -> CollinearityResidualizationDiagnostics:
    """Compute epigenetic age acceleration, SMD balance, VIF, and residualized effects."""
    n_specimens = len(specimens)
    case_indices = [idx for idx, row in enumerate(specimens) if row["case_status"] == "case"]
    control_indices = [idx for idx, row in enumerate(specimens) if row["case_status"] == "control"]
    if len(case_indices) < 2 or len(control_indices) < 2:
        raise ValueError(
            "at least 2 case specimens and 2 control specimens are required for "
            f"covariate diagnostics, got cases={len(case_indices)}, controls={len(control_indices)}"
        )

    chron_ages = [row["chronological_age"] for row in specimens]
    epi_ages = [row["mean_epigenetic_age"] for row in specimens]
    probe_effects = [row["mean_probe_m_effect"] for row in specimens]
    case_indicator = [1.0 if row["case_status"] == "case" else 0.0 for row in specimens]
    intercept = [1.0] * n_specimens

    raw_age_diffs = [epi - chron for epi, chron in zip(epi_ages, chron_ages, strict=True)]
    mean_raw_age_diff = _mean(raw_age_diffs)

    _, _, age_accel_resid, _, age_fit_ok = _ols_fit([intercept, chron_ages], epi_ages)
    if age_fit_ok:
        age_acceleration = age_accel_resid
    else:
        mean_epi = _mean(epi_ages)
        age_acceleration = [val - mean_epi for val in epi_ages]

    cell_types = sorted(specimens[0]["cell_proportions"].keys())
    dropped_reference_cell = max(
        cell_types,
        key=lambda cell: (_mean([row["cell_proportions"][cell] for row in specimens]), cell),
    )
    included_cells = [cell for cell in cell_types if cell != dropped_reference_cell]

    balance_series: list[tuple[str, list[float]]] = [
        ("age_acceleration", age_acceleration),
        ("chronological_age", chron_ages),
        ("epigenetic_age", epi_ages),
    ]
    for cell_name in cell_types:
        balance_series.append(
            (cell_name, [row["cell_proportions"][cell_name] for row in specimens])
        )

    covariate_balance: list[CovariateBalanceEntry] = []
    imbalanced_covariates: list[str] = []
    finite_abs_smds: list[float] = []
    has_undefined_smd = False
    for cov_name, series in balance_series:
        entry = _compute_smd_entry(
            cov_name,
            [series[idx] for idx in case_indices],
            [series[idx] for idx in control_indices],
            max_abs_smd,
        )
        covariate_balance.append(entry)
        if entry["imbalanced"]:
            imbalanced_covariates.append(cov_name)
        if entry["smd"] is None:
            has_undefined_smd = True
        else:
            finite_abs_smds.append(abs(entry["smd"]))

    max_abs_smd_observed: float | None = None if has_undefined_smd else max(finite_abs_smds)

    predictor_names: list[str] = [
        "case_status",
        "chronological_age",
        "age_acceleration",
        *included_cells,
    ]
    predictor_columns: list[list[float]] = [
        case_indicator,
        chron_ages,
        age_acceleration,
        *[
            [row["cell_proportions"][cell_name] for row in specimens]
            for cell_name in included_cells
        ],
    ]

    vif_by_term: dict[str, float | None] = {}
    collinear_terms: list[str] = []
    for idx, term_name in enumerate(predictor_names):
        target_col = predictor_columns[idx]
        mean_col = _mean(target_col)
        sst_col = math.fsum((val - mean_col) ** 2 for val in target_col)
        other_cols = [intercept] + [
            col for other_idx, col in enumerate(predictor_columns) if other_idx != idx
        ]
        _, _, _, r_sq_aux, aux_ok = _ols_fit(other_cols, target_col)
        if sst_col <= 1e-12 or not aux_ok or (1.0 - r_sq_aux) <= 1e-12:
            vif_by_term[term_name] = None
            collinear_terms.append(term_name)
        else:
            vif_val = 1.0 / (1.0 - r_sq_aux)
            vif_by_term[term_name] = vif_val
            if vif_val > max_vif:
                collinear_terms.append(term_name)

    case_vif = vif_by_term["case_status"]
    non_null_vifs = [val for val in vif_by_term.values() if val is not None]
    if len(non_null_vifs) < len(vif_by_term):
        max_vif_observed: float | None = None
    else:
        max_vif_observed = max(non_null_vifs)

    unadj_beta, unadj_se, _, _, _ = _ols_fit([intercept, case_indicator], probe_effects)
    unadjusted_case_effect = unadj_beta[1]
    unadjusted_se = unadj_se[1]

    full_design = [intercept, *predictor_columns]
    adj_beta, adj_se, _, r_sq_adj, design_full_rank = _ols_fit(full_design, probe_effects)

    if design_full_rank:
        adjusted_case_effect: float | None = adj_beta[1]
        adjusted_se: float | None = adj_se[1]
        residual_df: int | None = n_specimens - len(full_design)
        r_squared_adjusted_model: float | None = r_sq_adj
        if adj_se[1] > RANK_TOLERANCE:
            adjusted_t_stat: float | None = adj_beta[1] / adj_se[1]
            adjusted_z_p: float | None = math.erfc(abs(adjusted_t_stat) / math.sqrt(2.0))
        else:
            adjusted_t_stat = None
            adjusted_z_p = None

        cov_only_design = [intercept, *predictor_columns[1:]]
        _, _, y_resid, _, _ = _ols_fit(cov_only_design, probe_effects)
        _, _, x_resid, _, _ = _ols_fit(cov_only_design, case_indicator)
        denom_fwl = math.fsum(val * val for val in x_resid)
        fwl_case_effect: float | None = (
            math.fsum(x_val * y_val for x_val, y_val in zip(x_resid, y_resid, strict=True))
            / denom_fwl
        )
        fwl_consistency_abs_diff: float | None = abs(adj_beta[1] - fwl_case_effect)

        naive_beta, _, _, _, _ = _ols_fit([intercept, case_indicator], y_resid)
        naive_residualized_case_effect: float | None = naive_beta[1]

        se_inflation_ratio: float | None = (
            adj_se[1] / unadjusted_se if unadjusted_se > RANK_TOLERANCE else None
        )
        effect_attenuation_ratio: float | None = (
            adj_beta[1] / unadjusted_case_effect if abs(unadjusted_case_effect) > 1e-12 else None
        )
    else:
        adjusted_case_effect = None
        adjusted_se = None
        adjusted_t_stat = None
        adjusted_z_p = None
        residual_df = None
        r_squared_adjusted_model = None
        fwl_case_effect = None
        fwl_consistency_abs_diff = None
        naive_residualized_case_effect = None
        se_inflation_ratio = None
        effect_attenuation_ratio = None

    return {
        "specimen_count": n_specimens,
        "case_count": len(case_indices),
        "control_count": len(control_indices),
        "mean_raw_age_diff": mean_raw_age_diff,
        "dropped_reference_cell_type": dropped_reference_cell,
        "design_terms": ["intercept", *predictor_names],
        "design_full_rank": design_full_rank,
        "covariate_balance": covariate_balance,
        "max_abs_smd_observed": max_abs_smd_observed,
        "imbalanced_covariates": imbalanced_covariates,
        "vif_by_term": vif_by_term,
        "case_vif": case_vif,
        "max_vif_observed": max_vif_observed,
        "collinear_terms": collinear_terms,
        "unadjusted_case_effect": unadjusted_case_effect,
        "unadjusted_se": unadjusted_se,
        "adjusted_case_effect": adjusted_case_effect,
        "adjusted_se": adjusted_se,
        "adjusted_t_stat": adjusted_t_stat,
        "adjusted_z_p": adjusted_z_p,
        "residual_df": residual_df,
        "r_squared_adjusted_model": r_squared_adjusted_model,
        "fwl_case_effect": fwl_case_effect,
        "fwl_consistency_abs_diff": fwl_consistency_abs_diff,
        "naive_residualized_case_effect": naive_residualized_case_effect,
        "se_inflation_ratio": se_inflation_ratio,
        "effect_attenuation_ratio": effect_attenuation_ratio,
    }


def evaluate_e1_covariate_audit(
    records: Sequence[Mapping[str, object]],
    *,
    min_ccc: float = DEFAULT_MIN_CCC,
    max_abs_bias: float = DEFAULT_MAX_ABS_BIAS,
    min_age_ccc: float = DEFAULT_MIN_AGE_CCC,
    max_age_abs_bias: float = DEFAULT_MAX_AGE_ABS_BIAS,
    max_vif: float = DEFAULT_MAX_VIF,
    max_abs_smd: float = DEFAULT_MAX_ABS_SMD,
) -> E1CovariateAuditReport:
    """Run fail-closed T02.06 E1 paired platform concordance and covariate audit."""
    checked_min_ccc = _validate_ccc_threshold(min_ccc, "min_ccc")
    checked_max_bias = _validate_positive_threshold(max_abs_bias, "max_abs_bias")
    checked_min_age_ccc = _validate_ccc_threshold(min_age_ccc, "min_age_ccc")
    checked_max_age_bias = _validate_positive_threshold(max_age_abs_bias, "max_age_abs_bias")
    checked_max_vif = _require_finite_float(max_vif, "max_vif")
    if checked_max_vif < 1.0:
        raise ValueError(f"max_vif must be >= 1.0, got {checked_max_vif}")
    checked_max_smd = _validate_positive_threshold(max_abs_smd, "max_abs_smd")

    validated = validate_paired_records(records)
    specimens = build_paired_specimens(validated)

    probe_concordance = compute_platform_concordance(
        [row["hm450_probe_m_effect"] for row in specimens],
        [row["epic_probe_m_effect"] for row in specimens],
    )
    age_concordance = compute_platform_concordance(
        [row["hm450_epigenetic_age"] for row in specimens],
        [row["epic_epigenetic_age"] for row in specimens],
    )
    cov_diag = compute_covariate_diagnostics(
        specimens,
        max_vif=checked_max_vif,
        max_abs_smd=checked_max_smd,
    )

    platform_reasons: list[str] = []
    if probe_concordance["ccc"] < checked_min_ccc:
        platform_reasons.append(
            f"probe_m_effect ccc={probe_concordance['ccc']:.4f} < min_ccc={checked_min_ccc:.4f}"
        )
    if abs(probe_concordance["bias"]) > checked_max_bias:
        platform_reasons.append(
            f"probe_m_effect |bias|={abs(probe_concordance['bias']):.4f} > "
            f"max_abs_bias={checked_max_bias:.4f}"
        )
    if age_concordance["ccc"] < checked_min_age_ccc:
        platform_reasons.append(
            f"epigenetic_age ccc={age_concordance['ccc']:.4f} < "
            f"min_age_ccc={checked_min_age_ccc:.4f}"
        )
    if abs(age_concordance["bias"]) > checked_max_age_bias:
        platform_reasons.append(
            f"epigenetic_age |bias|={abs(age_concordance['bias']):.4f} > "
            f"max_age_abs_bias={checked_max_age_bias:.4f}"
        )

    collinearity_reasons: list[str] = []
    if not cov_diag["design_full_rank"]:
        collinearity_reasons.append("covariate adjustment design matrix is rank-deficient")
    if cov_diag["collinear_terms"]:
        collinearity_reasons.append(
            f"VIF threshold exceeded (max_vif={checked_max_vif:.2f}) for terms: "
            f"{', '.join(cov_diag['collinear_terms'])}"
        )

    platform_passed = not platform_reasons
    collinearity_passed = not collinearity_reasons
    blocking_reasons = [*platform_reasons, *collinearity_reasons]

    if not platform_passed:
        disposition: Disposition = "held_platform_discordance"
    elif not collinearity_passed:
        disposition = "held_collinear_overadjustment"
    else:
        disposition = "pass_covariate_adjusted"

    canonical_payload = json.dumps(validated, sort_keys=True, separators=(",", ":")).encode("utf-8")
    dataset_sha256 = hashlib.sha256(canonical_payload).hexdigest()

    return {
        "schema_version": 1,
        "scope": SCOPE_NOTICE,
        "promotes_t02_results": False,
        "admits_real_cohorts": False,
        "reference_schema_mirror": "GSE86829_HM450_vs_GSE86831_EPIC_synthetic_only",
        "record_count": len(validated),
        "specimen_pair_count": len(specimens),
        "dataset_sha256": dataset_sha256,
        "thresholds": {
            "min_ccc": checked_min_ccc,
            "max_abs_bias": checked_max_bias,
            "min_age_ccc": checked_min_age_ccc,
            "max_age_abs_bias": checked_max_age_bias,
            "max_vif": checked_max_vif,
            "max_abs_smd": checked_max_smd,
        },
        "disposition": disposition,
        "platform_concordance_passed": platform_passed,
        "collinearity_passed": collinearity_passed,
        "blocking_reasons": blocking_reasons,
        "probe_concordance": probe_concordance,
        "epigenetic_age_concordance": age_concordance,
        "covariate_diagnostics": cov_diag,
    }


def _normalize_simplex(weights: Sequence[float]) -> dict[str, float]:
    positive = [max(0.01, val) for val in weights]
    total = math.fsum(positive)
    normalized = [val / total for val in positive]
    return {
        cell_name: round(prop, 6)
        for cell_name, prop in zip(SYNTHETIC_CELL_TYPES[:-1], normalized[:-1], strict=True)
    } | {SYNTHETIC_CELL_TYPES[-1]: round(1.0 - sum(round(p, 6) for p in normalized[:-1]), 6)}


def _generate_synthetic_regime(
    rng: random.Random,
    *,
    regime_prefix: str,
    n_pairs: int = 32,
    case_probe_shift: float = 1.0,
    platform_probe_bias: float = 0.0,
    platform_probe_noise: float = 0.04,
    platform_age_bias: float = 0.0,
    platform_age_noise: float = 0.15,
    case_age_accel_shift: float = 0.0,
    case_gran_shift: float = 0.0,
    cell_noise_sd: float = 0.03,
) -> list[dict[str, object]]:
    """Generate deterministic synthetic HM450/EPIC paired technical-array records."""
    records: list[dict[str, object]] = []
    half = n_pairs // 2
    base_weights = (0.08, 0.18, 0.10, 0.50, 0.08, 0.06)

    for idx in range(n_pairs):
        is_case = idx < half
        status: CaseStatus = "case" if is_case else "control"
        pair_id = f"{regime_prefix}_PAIR_{idx + 1:02d}"
        chron_age = round(3.0 + (idx % half) * 1.0 + rng.gauss(0.0, 0.25), 4)
        age_accel = (case_age_accel_shift if is_case else 0.0) + rng.gauss(0.0, 0.45)
        true_epi_age = max(0.5, chron_age + age_accel)

        shift = case_gran_shift if is_case else -case_gran_shift
        raw_weights = [
            base_weights[0] - 0.25 * shift + rng.gauss(0.0, cell_noise_sd * 0.4),
            base_weights[1] - 0.50 * shift + rng.gauss(0.0, cell_noise_sd * 0.6),
            base_weights[2] - 0.25 * shift + rng.gauss(0.0, cell_noise_sd * 0.4),
            base_weights[3] + shift + rng.gauss(0.0, cell_noise_sd),
            base_weights[4] + rng.gauss(0.0, cell_noise_sd * 0.4),
            base_weights[5] + rng.gauss(0.0, cell_noise_sd * 0.3),
        ]
        hm450_cells = _normalize_simplex(raw_weights)
        epic_cells = _normalize_simplex([w + rng.gauss(0.0, 0.004) for w in raw_weights])

        gran_val = hm450_cells["Gran"]
        true_probe_m = (
            -0.4
            + (case_probe_shift if is_case else 0.0)
            + 0.05 * (chron_age - 10.0)
            + 0.12 * age_accel
            + 0.8 * (gran_val - 0.50)
            + rng.gauss(0.0, 0.12)
        )

        hm450_epi = max(0.1, true_epi_age + rng.gauss(0.0, platform_age_noise))
        epic_epi = max(0.1, true_epi_age + platform_age_bias + rng.gauss(0.0, platform_age_noise))
        hm450_m = true_probe_m + rng.gauss(0.0, platform_probe_noise)
        epic_m = true_probe_m + platform_probe_bias + rng.gauss(0.0, platform_probe_noise)

        records.append(
            {
                "sample_id": f"{regime_prefix}_GSM450_{idx + 1:02d}",
                "technical_pair_id": pair_id,
                "platform": "HM450",
                "chronological_age": chron_age,
                "epigenetic_age": round(hm450_epi, 6),
                "cell_proportions": hm450_cells,
                "case_status": status,
                "probe_m_effect": round(hm450_m, 6),
            }
        )
        records.append(
            {
                "sample_id": f"{regime_prefix}_GSMEPIC_{idx + 1:02d}",
                "technical_pair_id": pair_id,
                "platform": "EPIC",
                "chronological_age": chron_age,
                "epigenetic_age": round(epic_epi, 6),
                "cell_proportions": epic_cells,
                "case_status": status,
                "probe_m_effect": round(epic_m, 6),
            }
        )
    return records


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteReport:
    """Run deterministic offline qualification across four synthetic E1 regimes."""
    checked_seed = _require_int_seed(seed)
    rng = random.Random(checked_seed)
    regime_specs: list[tuple[str, Disposition, list[dict[str, object]]]] = [
        (
            "balanced_concordant_pass",
            "pass_covariate_adjusted",
            _generate_synthetic_regime(
                rng,
                regime_prefix="BAL",
                case_probe_shift=1.0,
                platform_probe_bias=0.01,
                platform_probe_noise=0.03,
                platform_age_bias=0.05,
                platform_age_noise=0.12,
                case_age_accel_shift=0.05,
                case_gran_shift=0.005,
                cell_noise_sd=0.03,
            ),
        ),
        (
            "collinear_cell_age_overadjustment",
            "held_collinear_overadjustment",
            _generate_synthetic_regime(
                rng,
                regime_prefix="COL",
                case_probe_shift=0.9,
                platform_probe_bias=0.01,
                platform_probe_noise=0.03,
                platform_age_bias=0.04,
                platform_age_noise=0.12,
                case_age_accel_shift=2.2,
                case_gran_shift=0.08,
                cell_noise_sd=0.025,
            ),
        ),
        (
            "platform_bias_discordance",
            "held_platform_discordance",
            _generate_synthetic_regime(
                rng,
                regime_prefix="BIAS",
                case_probe_shift=0.85,
                platform_probe_bias=0.75,
                platform_probe_noise=0.04,
                platform_age_bias=0.05,
                platform_age_noise=0.12,
                case_age_accel_shift=0.05,
                case_gran_shift=0.005,
                cell_noise_sd=0.03,
            ),
        ),
        (
            "platform_noise_low_ccc_discordance",
            "held_platform_discordance",
            _generate_synthetic_regime(
                rng,
                regime_prefix="NOISE",
                case_probe_shift=0.80,
                platform_probe_bias=0.0,
                platform_probe_noise=0.55,
                platform_age_bias=0.04,
                platform_age_noise=0.12,
                case_age_accel_shift=0.05,
                case_gran_shift=0.005,
                cell_noise_sd=0.03,
            ),
        ),
    ]

    scenarios: dict[str, ScenarioQualificationResult] = {}
    all_passed = True
    for name, expected_disp, rows in regime_specs:
        audit = evaluate_e1_covariate_audit(rows)
        cov = audit["covariate_diagnostics"]
        probe = audit["probe_concordance"]
        fwl_diff = cov["fwl_consistency_abs_diff"]

        invariants: dict[str, bool] = {
            "disposition_matches": audit["disposition"] == expected_disp,
            "non_promoting": (
                not audit["promotes_t02_results"] and not audit["admits_real_cohorts"]
            ),
            "fwl_exact": fwl_diff is not None and fwl_diff < 1e-9,
        }
        if name == "balanced_concordant_pass":
            invariants["high_platform_ccc"] = probe["ccc"] >= DEFAULT_MIN_CCC
            invariants["low_case_vif"] = (
                cov["case_vif"] is not None and cov["case_vif"] <= DEFAULT_MAX_VIF
            )
        elif name == "collinear_cell_age_overadjustment":
            invariants["platform_passed"] = audit["platform_concordance_passed"]
            invariants["high_case_vif"] = (
                cov["case_vif"] is not None and cov["case_vif"] > DEFAULT_MAX_VIF
            )
        elif name == "platform_bias_discordance":
            invariants["bias_exceeds_limit"] = abs(probe["bias"]) > DEFAULT_MAX_ABS_BIAS
        else:
            invariants["bias_within_limit"] = abs(probe["bias"]) <= DEFAULT_MAX_ABS_BIAS
            invariants["ccc_below_limit"] = probe["ccc"] < DEFAULT_MIN_CCC

        check_passed = all(invariants.values())
        all_passed = all_passed and check_passed
        scenarios[name] = {
            "expected_disposition": expected_disp,
            "observed_disposition": audit["disposition"],
            "check_passed": check_passed,
            "invariant_checks": invariants,
            "audit": audit,
        }

    return {
        "schema_version": 1,
        "scope": SCOPE_NOTICE,
        "seed": checked_seed,
        "promotes_t02_results": False,
        "admits_real_cohorts": False,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
    }


def build_method_spec() -> dict[str, object]:
    """Return machine-readable method specification for WP-T02-E1-COVARIATE-01."""
    return {
        "schema_version": 1,
        "work_package": "WP-T02-E1-COVARIATE-01",
        "track": "T02.06",
        "milestones": ["T02.results"],
        "scope": SCOPE_NOTICE,
        "promotes_t02_results": False,
        "admits_real_cohorts": False,
        "reference_schema_mirror": "GSE86829 (HM450) vs GSE86831 (EPIC), synthetic data only",
        "required_record_fields": list(REQUIRED_RECORD_FIELDS),
        "platforms": list(PLATFORMS),
        "case_statuses": list(CASE_STATUSES),
        "dispositions": list(ALL_DISPOSITIONS),
        "validation_rules": {
            "unique_key": "(sample_id, platform)",
            "pairing_rule": "exact one HM450 and one EPIC record per technical_pair_id",
            "pair_metadata_consistency": (
                "matching case_status and chronological_age within 1e-9 per technical_pair_id"
            ),
            "age_bounds": "chronological_age >= 0 and epigenetic_age >= 0 (finite, non-bool)",
            "cell_proportion_bounds": "each cell proportion in [0, 1] and sum within 1e-4 of 1.0",
            "cell_panel_consistency": "identical cell-type keys across all records",
        },
        "statistical_methods": {
            "platform_concordance": (
                "Lin's Concordance Correlation Coefficient (population second moments), "
                "Pearson r, paired bias (EPIC minus HM450), mean and median absolute "
                "difference, RMSE, and 95 percent Bland-Altman limits of agreement "
                "(bias +/- 1.96 * sd_diff)"
            ),
            "epigenetic_age_acceleration": (
                "Specimen-level OLS residual of mean epigenetic_age regressed on "
                "chronological_age across independent technical_pair_id units"
            ),
            "covariate_balance": (
                "Pooled-SD standardized mean difference (sqrt(0.5 * (var_case + var_ctrl))) "
                "for age acceleration, ages, and all blood cell proportions"
            ),
            "collinearity_and_residualization": (
                "Pure-stdlib Modified Gram-Schmidt QR OLS with highest-mean cell type "
                "dropped for simplex identifiability; per-term VIF = 1 / (1 - R^2_j) plus "
                "Frisch-Waugh-Lovell two-stage residualization consistency check"
            ),
        },
        "thresholds": {
            "min_ccc": DEFAULT_MIN_CCC,
            "max_abs_bias": DEFAULT_MAX_ABS_BIAS,
            "min_age_ccc": DEFAULT_MIN_AGE_CCC,
            "max_age_abs_bias": DEFAULT_MAX_AGE_ABS_BIAS,
            "max_vif": DEFAULT_MAX_VIF,
            "max_abs_smd": DEFAULT_MAX_ABS_SMD,
        },
    }


def _fmt_opt(value: float | None, digits: int = 4) -> str:
    if value is None:
        return "singular"
    return f"{value:.{digits}f}"


def render_readme(suite: QualificationSuiteReport) -> str:
    """Render an MD013-compliant (<= 80 chars every line) qualification README."""
    lines: list[str] = [
        "# T02.06 E1 Epigenetic-Age and Blood-Cell Covariate Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "paired HM450-versus-EPIC technical concordance, epigenetic-age",
        "acceleration, blood-cell composition balance, VIF collinearity, and",
        "covariate residualization harness (`WP-T02-E1-COVARIATE-01`) mirroring",
        "the GSE86829/GSE86831 paired-specimen schema on synthetic data only.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes T02.results: {suite['promotes_t02_results']}.",
        f"- Admits real cohorts: {suite['admits_real_cohorts']}.",
    ]

    for name, outcome in suite["scenarios"].items():
        audit = outcome["audit"]
        probe = audit["probe_concordance"]
        age = audit["epigenetic_age_concordance"]
        cov = audit["covariate_diagnostics"]
        lines.extend(
            [
                "",
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected disposition | {outcome['expected_disposition']} |",
                f"| Observed disposition | {outcome['observed_disposition']} |",
                f"| Probe CCC (HM450 vs EPIC) | {probe['ccc']:.4f} |",
                f"| Probe bias (EPIC - HM450) | {probe['bias']:.4f} |",
                f"| Probe MAD | {probe['mad']:.4f} |",
                (
                    f"| Probe 95% LoA | "
                    f"[{probe['bland_altman_loa_lower']:.4f}, "
                    f"{probe['bland_altman_loa_upper']:.4f}] |"
                ),
                f"| Epigenetic age CCC | {age['ccc']:.4f} |",
                f"| Case VIF | {_fmt_opt(cov['case_vif'], 4)} |",
                f"| Max VIF | {_fmt_opt(cov['max_vif_observed'], 4)} |",
                f"| Max abs SMD | {_fmt_opt(cov['max_abs_smd_observed'], 4)} |",
                f"| Adjusted case effect | {_fmt_opt(cov['adjusted_case_effect'], 4)} |",
                f"| Check passed | {outcome['check_passed']} |",
            ]
        )

    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify offline validation, concordance, and",
            "collinearity-gating logic only. This qualification does not ingest",
            "real GSE86829/GSE86831 archives, admit patient cohorts, or promote",
            "`T02.results`.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
    force: bool = False,
) -> ArtifactReceipt:
    """Write deterministic qualification artifacts with strict overwrite refusal."""
    if out_dir.is_symlink():
        raise FileExistsError(f"Refusing to write to symlink output path: {out_dir}")
    if out_dir.exists() and not force:
        raise FileExistsError(f"Output path already exists (pass --force to overwrite): {out_dir}")

    suite = run_qualification_suite(seed=seed)
    spec = build_method_spec()
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "t02-e1-covariate-qualification.json": (
            json.dumps(suite, indent=2, allow_nan=False) + "\n"
        ).encode("utf-8"),
        "method-spec.json": (json.dumps(spec, indent=2, allow_nan=False) + "\n").encode("utf-8"),
        "README.md": readme.encode("utf-8"),
    }

    if force:
        out_dir.mkdir(parents=True, exist_ok=True)
    else:
        out_dir.mkdir(parents=True, exist_ok=False)

    hashes: dict[str, str] = {}
    for filename, content in files.items():
        target = out_dir / filename
        if target.is_symlink():
            raise FileExistsError(f"Refusing to overwrite symlink artifact: {target}")
        mode = "wb" if force else "xb"
        with target.open(mode) as stream:
            stream.write(content)
        hashes[filename] = hashlib.sha256(content).hexdigest()

    return {
        "scope": SCOPE_NOTICE,
        "out_dir": str(out_dir),
        "seed": seed,
        "promotes_t02_results": False,
        "admits_real_cohorts": False,
        "all_checks_passed": suite["all_checks_passed"],
        "scenarios_evaluated": list(suite["scenarios"].keys()),
        "artifact_sha256": hashes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / OUT_DIR_DEFAULT,
        help="Output directory for deterministic E1 covariate qualification artifacts",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic integer seed for synthetic qualification scenarios",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing artifact files in --out-dir (refused by default)",
    )
    args = parser.parse_args(argv)
    receipt = write_qualification_artifacts(args.out_dir, seed=args.seed, force=args.force)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
