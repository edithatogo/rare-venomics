#!/usr/bin/env python3
"""Offline T05 (E6) cross-modal methylation-expression baseline and ablation harness.

Scope: offline_synthetic_qualification_only; does not admit private cohorts or
promote T05.results. Pure Python standard library implementation covering T05.02
pairing/family holdout leakage guards and T05.03 minimal interpretable Ridge
baselines with matched-holdout molecular versus ontology ablations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, TypedDict

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t05-cross-modal-baselines-2026-12-14"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261214
DEFAULT_RIDGE_ALPHA = 1.0
DEFAULT_N_SPLITS = 5
MIN_PAIRED_PARTICIPANTS = 10
ONTOLOGY_GAIN_MIN_REL_RMSE = 0.03
ONTOLOGY_GAIN_MIN_R2_DELTA = 0.02
NEGATIVE_TRANSFER_MAX_REL_RMSE = 0.01
VARIANCE_EPSILON = 1e-12
PIVOT_EPSILON = 1e-15

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; does not admit private cohorts or promote T05.results"
)

ModalityLabel = Literal["methylation", "expression", "both"]
PairingStatus = Literal["paired", "unpaired", "unresolved"]

VALID_MODALITIES: frozenset[str] = frozenset({"methylation", "expression", "both"})
VALID_PAIRING_STATUSES: frozenset[str] = frozenset({"paired", "unpaired", "unresolved"})

ARM_NAMES: tuple[str, ...] = (
    "null_mean_baseline",
    "molecular_only",
    "ontology_only",
    "combined_molecular_ontology",
)


class HoldoutLeakageError(ValueError):
    """Raised when a participant or family appears in both train and test folds."""


class CrossModalRecord(TypedDict):
    record_id: str
    participant_id: str
    family_id: str | None
    disease_label: str
    modality_present: ModalityLabel
    pairing_status: PairingStatus
    methylation_features: list[float]
    ontology_features: list[float]
    expression_target: float | None


class MappingEntry(TypedDict):
    gene_id: str
    transcript_id: str
    genome_build: str
    tissue_context: str
    ontology_version: str


class FrozenMappingProvenance(TypedDict):
    entry_count: int
    genome_builds: list[str]
    tissue_contexts: list[str]
    ontology_versions: list[str]
    sha256: str


class PairingPartition(TypedDict):
    genuinely_paired: list[CrossModalRecord]
    independent_unpaired: list[CrossModalRecord]
    paired_participant_count: int
    paired_family_count: int
    unpaired_record_count: int
    unresolved_record_count: int
    sample_wise_inference_admitted: bool
    disposition: str


class FoldSplit(TypedDict):
    fold_index: int
    train_indices: list[int]
    test_indices: list[int]
    train_groups: list[str]
    test_groups: list[str]


class RidgeModel(TypedDict):
    intercept: float
    coefficients: list[float]
    feature_means: list[float]
    feature_scales: list[float]
    alpha: float
    constant_feature_indices: list[int]


class FoldMetrics(TypedDict):
    fold_index: int
    n_train: int
    n_test: int
    rmse: float
    r_squared: float | None
    pearson_r: float | None
    spearman_rho: float | None


class ArmEvaluation(TypedDict):
    arm_name: str
    feature_count: int
    oof_rmse: float
    oof_r_squared: float | None
    oof_pearson_r: float | None
    oof_spearman_rho: float | None
    mean_fold_rmse: float
    sd_fold_rmse: float
    folds: list[FoldMetrics]


class ArmDeltaSummary(TypedDict):
    comparison: str
    oof_rmse_delta: float
    relative_rmse_change: float | None
    oof_r_squared_delta: float | None
    fold_rmse_deltas: list[float]
    mean_fold_rmse_delta: float
    sd_fold_rmse_delta: float
    folds_improved_rmse: int
    total_folds: int


class AblationComparisons(TypedDict):
    combined_minus_molecular_only: ArmDeltaSummary
    combined_minus_ontology_only: ArmDeltaSummary
    molecular_only_minus_null: ArmDeltaSummary
    ontology_only_minus_null: ArmDeltaSummary


class AblationEvaluation(TypedDict):
    scenario_name: str
    status: str
    disposition: str
    mapping_provenance: FrozenMappingProvenance
    paired_participant_count: int
    paired_family_count: int
    unpaired_record_count: int
    unresolved_record_count: int
    sample_wise_inference_admitted: bool
    n_splits: int
    ridge_alpha: float
    leakage_verified_zero: bool
    arms: dict[str, ArmEvaluation]
    comparisons: AblationComparisons | None
    ontology_adds_information: bool
    negative_transfer_detected: bool


class QualificationSuiteReport(TypedDict):
    schema_version: int
    scope: str
    seed: int
    admits_private_cohorts: bool
    promotes_t05_results: bool
    all_checks_passed: bool
    checks: dict[str, bool]
    scenarios: dict[str, AblationEvaluation]


class MethodSpecReport(TypedDict):
    schema_version: int
    scope: str
    admits_private_cohorts: bool
    promotes_t05_results: bool
    pairing_guard: dict[str, object]
    holdout_policy: dict[str, object]
    baseline_arms: list[str]
    decision_thresholds: dict[str, float]
    mapping_fields: list[str]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    admits_private_cohorts: bool
    promotes_t05_results: bool
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


def _require_nonempty_str(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value.strip()


def _require_finite_float(value: object, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{field_name} must be a finite real number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{field_name} must be finite (got {value!r})")
    return result


def _validate_float_vector(values: Sequence[float], field_name: str) -> list[float]:
    return [_require_finite_float(item, f"{field_name}[{idx}]") for idx, item in enumerate(values)]


def group_key_for_record(record: CrossModalRecord) -> str:
    """Return the holdout grouping key: family_id when present, else participant_id."""
    family_id = record["family_id"]
    if family_id is not None:
        return _require_nonempty_str(family_id, "family_id")
    return _require_nonempty_str(record["participant_id"], "participant_id")


def compute_frozen_mapping_fingerprint(
    entries: Sequence[MappingEntry],
) -> FrozenMappingProvenance:
    """Compute a deterministic SHA-256 fingerprint of the frozen mapping table."""
    if not entries:
        raise ValueError("Frozen mapping table must contain at least one entry")
    canonical_rows: list[tuple[str, str, str, str, str]] = []
    seen_rows: set[tuple[str, str, str, str, str]] = set()
    genome_builds: set[str] = set()
    tissue_contexts: set[str] = set()
    ontology_versions: set[str] = set()

    for idx, entry in enumerate(entries):
        gene_id = _require_nonempty_str(entry["gene_id"], f"mapping[{idx}].gene_id")
        transcript_id = _require_nonempty_str(
            entry["transcript_id"], f"mapping[{idx}].transcript_id"
        )
        genome_build = _require_nonempty_str(entry["genome_build"], f"mapping[{idx}].genome_build")
        tissue_context = _require_nonempty_str(
            entry["tissue_context"], f"mapping[{idx}].tissue_context"
        )
        ontology_version = _require_nonempty_str(
            entry["ontology_version"], f"mapping[{idx}].ontology_version"
        )
        row = (gene_id, transcript_id, genome_build, tissue_context, ontology_version)
        if row in seen_rows:
            raise ValueError(f"Duplicate frozen mapping entry: {row!r}")
        seen_rows.add(row)
        canonical_rows.append(row)
        genome_builds.add(genome_build)
        tissue_contexts.add(tissue_context)
        ontology_versions.add(ontology_version)

    canonical_rows.sort()
    payload = [
        {
            "gene_id": row[0],
            "transcript_id": row[1],
            "genome_build": row[2],
            "tissue_context": row[3],
            "ontology_version": row[4],
        }
        for row in canonical_rows
    ]
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return {
        "entry_count": len(canonical_rows),
        "genome_builds": sorted(genome_builds),
        "tissue_contexts": sorted(tissue_contexts),
        "ontology_versions": sorted(ontology_versions),
        "sha256": digest,
    }


def partition_pairing_records(
    records: Sequence[CrossModalRecord],
    *,
    min_paired_participants: int = MIN_PAIRED_PARTICIPANTS,
    min_paired_groups: int = DEFAULT_N_SPLITS,
) -> PairingPartition:
    """Validate records fail-closed and partition paired vs independent unpaired cohorts."""
    if min_paired_participants < 2 or min_paired_groups < 2:
        raise ValueError("min_paired_participants and min_paired_groups must be at least 2")

    seen_record_ids: set[str] = set()
    paired_participants: set[str] = set()
    unpaired_participant_modalities: set[tuple[str, str]] = set()
    unpaired_participants: set[str] = set()

    genuinely_paired: list[CrossModalRecord] = []
    independent_unpaired: list[CrossModalRecord] = []
    unpaired_count = 0
    unresolved_count = 0

    expected_meth_dim: int | None = None
    expected_ont_dim: int | None = None

    for idx, record in enumerate(records):
        record_id = _require_nonempty_str(record["record_id"], f"records[{idx}].record_id")
        if record_id in seen_record_ids:
            raise ValueError(f"Duplicate record_id detected: {record_id}")
        seen_record_ids.add(record_id)

        participant_id = _require_nonempty_str(
            record["participant_id"], f"records[{idx}].participant_id"
        )
        family_raw = record["family_id"]
        family_id = (
            None
            if family_raw is None
            else _require_nonempty_str(family_raw, f"records[{idx}].family_id")
        )
        disease_label = _require_nonempty_str(
            record["disease_label"], f"records[{idx}].disease_label"
        )
        modality = record["modality_present"]
        if modality not in VALID_MODALITIES:
            raise ValueError(f"Invalid modality_present at records[{idx}]: {modality!r}")
        pairing_status = record["pairing_status"]
        if pairing_status not in VALID_PAIRING_STATUSES:
            raise ValueError(f"Invalid pairing_status at records[{idx}]: {pairing_status!r}")

        meth_features = _validate_float_vector(
            record["methylation_features"], f"records[{idx}].methylation_features"
        )
        ont_features = _validate_float_vector(
            record["ontology_features"], f"records[{idx}].ontology_features"
        )
        target_raw = record["expression_target"]
        expr_target = (
            None
            if target_raw is None
            else _require_finite_float(target_raw, f"records[{idx}].expression_target")
        )

        if modality in {"methylation", "both"} and not meth_features:
            raise ValueError(
                f"records[{idx}] declares modality {modality!r} without methylation_features"
            )
        if modality == "expression" and meth_features:
            raise ValueError(
                f"records[{idx}] declares expression-only modality with methylation_features"
            )
        if modality in {"expression", "both"} and expr_target is None:
            raise ValueError(
                f"records[{idx}] declares modality {modality!r} without expression_target"
            )
        if modality == "methylation" and expr_target is not None:
            raise ValueError(
                f"records[{idx}] declares methylation-only modality with expression_target"
            )

        cleaned: CrossModalRecord = {
            "record_id": record_id,
            "participant_id": participant_id,
            "family_id": family_id,
            "disease_label": disease_label,
            "modality_present": modality,
            "pairing_status": pairing_status,
            "methylation_features": meth_features,
            "ontology_features": ont_features,
            "expression_target": expr_target,
        }

        if pairing_status == "paired":
            if modality != "both":
                raise ValueError(
                    f"records[{idx}] claims pairing_status='paired' without modality_present='both'"
                )
            if participant_id in paired_participants:
                raise ValueError(
                    f"Duplicate participant_id in genuinely_paired records: {participant_id}"
                )
            if participant_id in unpaired_participants:
                raise ValueError(
                    f"Conflicting paired/unpaired records for participant_id: {participant_id}"
                )
            if expected_meth_dim is None:
                expected_meth_dim = len(meth_features)
                expected_ont_dim = len(ont_features)
            elif len(meth_features) != expected_meth_dim or len(ont_features) != expected_ont_dim:
                raise ValueError(
                    f"Inconsistent feature dimensions at records[{idx}]: "
                    f"expected ({expected_meth_dim}, {expected_ont_dim}), "
                    f"got ({len(meth_features)}, {len(ont_features)})"
                )
            paired_participants.add(participant_id)
            genuinely_paired.append(cleaned)
        else:
            if participant_id in paired_participants:
                raise ValueError(
                    f"Conflicting paired/unpaired records for participant_id: {participant_id}"
                )
            key = (participant_id, modality)
            if key in unpaired_participant_modalities:
                raise ValueError(f"Duplicate unpaired (participant_id, modality) record: {key!r}")
            unpaired_participant_modalities.add(key)
            unpaired_participants.add(participant_id)
            independent_unpaired.append(cleaned)
            if pairing_status == "unpaired":
                unpaired_count += 1
            else:
                unresolved_count += 1

    paired_groups = {group_key_for_record(rec) for rec in genuinely_paired}
    paired_participant_count = len(genuinely_paired)
    paired_family_count = len(paired_groups)

    if paired_participant_count == 0:
        admitted = False
        disposition = "disease_level_only_unpaired_blocked"
    elif (
        paired_participant_count < min_paired_participants
        or paired_family_count < min_paired_groups
    ):
        admitted = False
        disposition = "insufficient_paired_groups"
    else:
        admitted = True
        disposition = "paired_holdout_eligible"

    return {
        "genuinely_paired": genuinely_paired,
        "independent_unpaired": independent_unpaired,
        "paired_participant_count": paired_participant_count,
        "paired_family_count": paired_family_count,
        "unpaired_record_count": unpaired_count,
        "unresolved_record_count": unresolved_count,
        "sample_wise_inference_admitted": admitted,
        "disposition": disposition,
    }


def assert_zero_holdout_leakage(
    records: Sequence[CrossModalRecord],
    splits: Sequence[FoldSplit],
) -> None:
    """Assert zero participant or family overlap between train and test folds."""
    n_records = len(records)
    if n_records == 0:
        raise ValueError("Cannot validate splits on empty record sequence")
    if len(splits) < 2:
        raise ValueError("K-fold validation requires at least 2 splits")

    expected_indices = set(range(n_records))
    all_test_counts: dict[int, int] = dict.fromkeys(range(n_records), 0)

    for fold in splits:
        train_idx = fold["train_indices"]
        test_idx = fold["test_indices"]
        if not train_idx or not test_idx:
            raise ValueError(f"Fold {fold['fold_index']} must have non-empty train and test sets")
        train_set = set(train_idx)
        test_set = set(test_idx)
        if len(train_set) != len(train_idx) or len(test_set) != len(test_idx):
            raise ValueError(f"Fold {fold['fold_index']} contains duplicate record indices")
        if train_set & test_set:
            raise HoldoutLeakageError(
                f"Fold {fold['fold_index']} shares record indices between train and test"
            )
        if (train_set | test_set) != expected_indices:
            raise ValueError(
                f"Fold {fold['fold_index']} does not partition all {n_records} records"
            )

        train_participants = {records[idx]["participant_id"] for idx in train_idx}
        test_participants = {records[idx]["participant_id"] for idx in test_idx}
        leaked_participants = sorted(train_participants & test_participants)
        if leaked_participants:
            raise HoldoutLeakageError(
                f"Participant leakage in fold {fold['fold_index']}: {leaked_participants}"
            )

        train_groups = {group_key_for_record(records[idx]) for idx in train_idx}
        test_groups = {group_key_for_record(records[idx]) for idx in test_idx}
        leaked_groups = sorted(train_groups & test_groups)
        if leaked_groups:
            raise HoldoutLeakageError(
                f"Family/group leakage in fold {fold['fold_index']}: {leaked_groups}"
            )

        for idx in test_idx:
            all_test_counts[idx] += 1

    misassigned = [idx for idx, count in all_test_counts.items() if count != 1]
    if misassigned:
        raise ValueError(
            f"Each record must appear in exactly one test fold; invalid indices: {misassigned}"
        )


def build_grouped_kfold_splits(
    records: Sequence[CrossModalRecord],
    n_splits: int = DEFAULT_N_SPLITS,
) -> list[FoldSplit]:
    """Build deterministic grouped K-fold splits keyed on family_id (fallback participant_id)."""
    if n_splits < 2:
        raise ValueError("n_splits must be at least 2")
    if len(records) < n_splits:
        raise ValueError(f"Need at least {n_splits} records for {n_splits}-fold splitting")

    grouped_indices: dict[str, list[int]] = {}
    for idx, record in enumerate(records):
        key = group_key_for_record(record)
        grouped_indices.setdefault(key, []).append(idx)

    if len(grouped_indices) < n_splits:
        raise ValueError(
            f"Not enough distinct family/participant groups ({len(grouped_indices)}) "
            f"for {n_splits}-fold splitting"
        )

    ordered_groups = sorted(
        grouped_indices.items(),
        key=lambda item: (-len(item[1]), item[0]),
    )
    fold_test_indices: list[list[int]] = [[] for _ in range(n_splits)]
    fold_test_groups: list[list[str]] = [[] for _ in range(n_splits)]

    for group_key, indices in ordered_groups:
        target_fold = min(range(n_splits), key=lambda f: (len(fold_test_indices[f]), f))
        fold_test_indices[target_fold].extend(indices)
        fold_test_groups[target_fold].append(group_key)

    all_indices = list(range(len(records)))
    splits: list[FoldSplit] = []
    for fold_idx in range(n_splits):
        test_indices = sorted(fold_test_indices[fold_idx])
        test_set = set(test_indices)
        train_indices = [idx for idx in all_indices if idx not in test_set]
        test_groups = sorted(fold_test_groups[fold_idx])
        train_groups = sorted({group_key_for_record(records[idx]) for idx in train_indices})
        splits.append(
            {
                "fold_index": fold_idx,
                "train_indices": train_indices,
                "test_indices": test_indices,
                "train_groups": train_groups,
                "test_groups": test_groups,
            }
        )

    assert_zero_holdout_leakage(records, splits)
    return splits


def solve_linear_system(
    matrix: Sequence[Sequence[float]],
    rhs: Sequence[float],
) -> list[float]:
    """Solve Ax = b via Gaussian elimination with partial pivoting (pure stdlib)."""
    n_dim = len(matrix)
    if n_dim == 0:
        raise ValueError("Linear system matrix must be non-empty")
    if len(rhs) != n_dim:
        raise ValueError(f"RHS length ({len(rhs)}) must match matrix dimension ({n_dim})")

    augmented: list[list[float]] = []
    for row_idx, row in enumerate(matrix):
        if len(row) != n_dim:
            raise ValueError(f"Matrix row {row_idx} length ({len(row)}) != {n_dim}")
        validated_row = [
            _require_finite_float(val, f"matrix[{row_idx}][{col_idx}]")
            for col_idx, val in enumerate(row)
        ]
        validated_rhs = _require_finite_float(rhs[row_idx], f"rhs[{row_idx}]")
        augmented.append([*validated_row, validated_rhs])

    for col in range(n_dim):
        pivot_row = max(range(col, n_dim), key=lambda r: abs(augmented[r][col]))
        pivot_val = augmented[pivot_row][col]
        if abs(pivot_val) <= PIVOT_EPSILON:
            raise ValueError(f"Singular linear system at column {col}")
        if pivot_row != col:
            augmented[col], augmented[pivot_row] = augmented[pivot_row], augmented[col]

        pivot = augmented[col][col]
        for row_idx in range(col + 1, n_dim):
            factor = augmented[row_idx][col] / pivot
            if factor == 0.0:
                continue
            augmented[row_idx][col] = 0.0
            for k in range(col + 1, n_dim + 1):
                augmented[row_idx][k] -= factor * augmented[col][k]

    solution = [0.0] * n_dim
    for row_idx in range(n_dim - 1, -1, -1):
        residual = augmented[row_idx][n_dim]
        for col in range(row_idx + 1, n_dim):
            residual -= augmented[row_idx][col] * solution[col]
        solution[row_idx] = residual / augmented[row_idx][row_idx]
    return solution


def fit_ridge_regression(
    features: Sequence[Sequence[float]],
    targets: Sequence[float],
    *,
    alpha: float = DEFAULT_RIDGE_ALPHA,
) -> RidgeModel:
    """Fit closed-form L2-regularized linear regression with training-only scaling."""
    reg_alpha = _require_finite_float(alpha, "alpha")
    if reg_alpha <= 0.0:
        raise ValueError("Ridge regularization alpha must be strictly positive")
    n_samples = len(features)
    if n_samples < 2:
        raise ValueError("Ridge regression requires at least 2 training samples")
    if len(targets) != n_samples:
        raise ValueError("features and targets must have identical length")
    n_features = len(features[0])
    if n_features == 0:
        raise ValueError("features must contain at least 1 column")

    x_rows: list[list[float]] = []
    for row_idx, row in enumerate(features):
        if len(row) != n_features:
            raise ValueError(f"Feature row {row_idx} length ({len(row)}) != {n_features}")
        x_rows.append(_validate_float_vector(row, f"features[{row_idx}]"))
    y_vals = _validate_float_vector(targets, "targets")

    y_mean = statistics.fmean(y_vals)
    y_centered = [val - y_mean for val in y_vals]

    feature_means: list[float] = []
    feature_scales: list[float] = []
    constant_indices: list[int] = []
    standardized: list[list[float]] = [[0.0] * n_features for _ in range(n_samples)]

    for col in range(n_features):
        col_vals = [x_rows[row][col] for row in range(n_samples)]
        mean_val = statistics.fmean(col_vals)
        variance = sum((val - mean_val) ** 2 for val in col_vals) / n_samples
        scale_val = math.sqrt(variance)
        feature_means.append(mean_val)
        if scale_val <= VARIANCE_EPSILON:
            feature_scales.append(1.0)
            constant_indices.append(col)
        else:
            feature_scales.append(scale_val)
            for row in range(n_samples):
                standardized[row][col] = (x_rows[row][col] - mean_val) / scale_val

    gram: list[list[float]] = [[0.0] * n_features for _ in range(n_features)]
    rhs: list[float] = [0.0] * n_features

    for i in range(n_features):
        rhs[i] = sum(standardized[row][i] * y_centered[row] for row in range(n_samples))
        for j in range(i, n_features):
            dot_val = sum(standardized[row][i] * standardized[row][j] for row in range(n_samples))
            if i == j:
                dot_val += reg_alpha
            gram[i][j] = dot_val
            gram[j][i] = dot_val

    coefficients = solve_linear_system(gram, rhs)
    return {
        "intercept": y_mean,
        "coefficients": coefficients,
        "feature_means": feature_means,
        "feature_scales": feature_scales,
        "alpha": reg_alpha,
        "constant_feature_indices": constant_indices,
    }


def predict_ridge_regression(
    model: RidgeModel,
    features: Sequence[Sequence[float]],
) -> list[float]:
    """Predict target values using a fitted RidgeModel without refitting scalers."""
    coefficients = model["coefficients"]
    means = model["feature_means"]
    scales = model["feature_scales"]
    intercept = model["intercept"]
    n_features = len(coefficients)

    predictions: list[float] = []
    for row_idx, row in enumerate(features):
        if len(row) != n_features:
            raise ValueError(f"Feature row {row_idx} length ({len(row)}) != {n_features}")
        validated = _validate_float_vector(row, f"features[{row_idx}]")
        pred = intercept
        for col in range(n_features):
            pred += coefficients[col] * ((validated[col] - means[col]) / scales[col])
        predictions.append(pred)
    return predictions


def compute_rmse(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    """Compute root mean squared error between observed and predicted values."""
    if not y_true or len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must be non-empty sequences of equal length")
    mse = sum((obs - pred) ** 2 for obs, pred in zip(y_true, y_pred, strict=True)) / len(y_true)
    return math.sqrt(mse)


def compute_r_squared(y_true: Sequence[float], y_pred: Sequence[float]) -> float | None:
    """Compute coefficient of determination R^2; returns None for constant targets."""
    if not y_true or len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must be non-empty sequences of equal length")
    y_mean = statistics.fmean(y_true)
    ss_tot = sum((obs - y_mean) ** 2 for obs in y_true)
    if ss_tot <= PIVOT_EPSILON:
        return None
    ss_res = sum((obs - pred) ** 2 for obs, pred in zip(y_true, y_pred, strict=True))
    return 1.0 - (ss_res / ss_tot)


def compute_pearson_r(x_vals: Sequence[float], y_vals: Sequence[float]) -> float | None:
    """Compute Pearson correlation coefficient; returns None when undefined."""
    if len(x_vals) != len(y_vals):
        raise ValueError("x_vals and y_vals must have equal length")
    if len(x_vals) < 2:
        return None
    x_mean = statistics.fmean(x_vals)
    y_mean = statistics.fmean(y_vals)
    sum_xx = sum((val - x_mean) ** 2 for val in x_vals)
    sum_yy = sum((val - y_mean) ** 2 for val in y_vals)
    if sum_xx <= PIVOT_EPSILON or sum_yy <= PIVOT_EPSILON:
        return None
    sum_xy = sum((xv - x_mean) * (yv - y_mean) for xv, yv in zip(x_vals, y_vals, strict=True))
    corr = sum_xy / math.sqrt(sum_xx * sum_yy)
    return max(-1.0, min(1.0, corr))


def average_ranks(values: Sequence[float]) -> list[float]:
    """Compute 1-based tie-aware midranks for a numeric sequence."""
    n_items = len(values)
    indexed = sorted(enumerate(values), key=lambda item: item[1])
    ranks = [0.0] * n_items
    pos = 0
    while pos < n_items:
        end = pos + 1
        while end < n_items and indexed[end][1] == indexed[pos][1]:
            end += 1
        avg_rank = 0.5 * ((pos + 1) + end)
        for idx in range(pos, end):
            ranks[indexed[idx][0]] = avg_rank
        pos = end
    return ranks


def compute_spearman_rho(x_vals: Sequence[float], y_vals: Sequence[float]) -> float | None:
    """Compute tie-aware Spearman rank correlation coefficient."""
    if len(x_vals) != len(y_vals):
        raise ValueError("x_vals and y_vals must have equal length")
    if len(x_vals) < 2:
        return None
    return compute_pearson_r(average_ranks(x_vals), average_ranks(y_vals))


def _sample_sd(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    return statistics.stdev(values)


def _evaluate_arm(
    arm_name: str,
    feature_matrix: Sequence[Sequence[float]] | None,
    targets: Sequence[float],
    splits: Sequence[FoldSplit],
    *,
    alpha: float,
) -> ArmEvaluation:
    n_records = len(targets)
    oof_preds: list[float | None] = [None] * n_records
    fold_metrics: list[FoldMetrics] = []

    for fold in splits:
        train_idx = fold["train_indices"]
        test_idx = fold["test_indices"]
        y_train = [targets[i] for i in train_idx]
        y_test = [targets[i] for i in test_idx]

        if feature_matrix is None:
            train_mean = statistics.fmean(y_train)
            preds = [train_mean] * len(test_idx)
        else:
            x_train = [feature_matrix[i] for i in train_idx]
            x_test = [feature_matrix[i] for i in test_idx]
            model = fit_ridge_regression(x_train, y_train, alpha=alpha)
            preds = predict_ridge_regression(model, x_test)

        for idx, pred in zip(test_idx, preds, strict=True):
            oof_preds[idx] = pred

        fold_metrics.append(
            {
                "fold_index": fold["fold_index"],
                "n_train": len(train_idx),
                "n_test": len(test_idx),
                "rmse": compute_rmse(y_test, preds),
                "r_squared": compute_r_squared(y_test, preds),
                "pearson_r": compute_pearson_r(y_test, preds),
                "spearman_rho": compute_spearman_rho(y_test, preds),
            }
        )

    final_preds = [float(val) for val in oof_preds if val is not None]
    fold_rmses = [fm["rmse"] for fm in fold_metrics]
    return {
        "arm_name": arm_name,
        "feature_count": 0 if feature_matrix is None else len(feature_matrix[0]),
        "oof_rmse": compute_rmse(targets, final_preds),
        "oof_r_squared": compute_r_squared(targets, final_preds),
        "oof_pearson_r": compute_pearson_r(targets, final_preds),
        "oof_spearman_rho": compute_spearman_rho(targets, final_preds),
        "mean_fold_rmse": statistics.fmean(fold_rmses),
        "sd_fold_rmse": _sample_sd(fold_rmses),
        "folds": fold_metrics,
    }


def _compare_arms(
    comparison: str,
    candidate: ArmEvaluation,
    reference: ArmEvaluation,
) -> ArmDeltaSummary:
    fold_deltas = [
        cand_fold["rmse"] - ref_fold["rmse"]
        for cand_fold, ref_fold in zip(candidate["folds"], reference["folds"], strict=True)
    ]
    oof_rmse_delta = candidate["oof_rmse"] - reference["oof_rmse"]
    rel_change = (
        None if reference["oof_rmse"] <= PIVOT_EPSILON else oof_rmse_delta / reference["oof_rmse"]
    )
    cand_r2 = candidate["oof_r_squared"]
    ref_r2 = reference["oof_r_squared"]
    oof_r2_delta = None if cand_r2 is None or ref_r2 is None else cand_r2 - ref_r2
    improved_folds = sum(1 for delta in fold_deltas if delta < 0.0)
    return {
        "comparison": comparison,
        "oof_rmse_delta": oof_rmse_delta,
        "relative_rmse_change": rel_change,
        "oof_r_squared_delta": oof_r2_delta,
        "fold_rmse_deltas": fold_deltas,
        "mean_fold_rmse_delta": statistics.fmean(fold_deltas),
        "sd_fold_rmse_delta": _sample_sd(fold_deltas),
        "folds_improved_rmse": improved_folds,
        "total_folds": len(fold_deltas),
    }


def evaluate_cross_modal_ablation(
    records: Sequence[CrossModalRecord],
    mapping_entries: Sequence[MappingEntry],
    *,
    scenario_name: str,
    n_splits: int = DEFAULT_N_SPLITS,
    alpha: float = DEFAULT_RIDGE_ALPHA,
    min_paired_participants: int = MIN_PAIRED_PARTICIPANTS,
) -> AblationEvaluation:
    """Run frozen-mapping fingerprint, pairing guard, grouped K-fold split, and 4-arm ablation."""
    provenance = compute_frozen_mapping_fingerprint(mapping_entries)
    partition = partition_pairing_records(
        records,
        min_paired_participants=min_paired_participants,
        min_paired_groups=n_splits,
    )

    if not partition["sample_wise_inference_admitted"]:
        return {
            "scenario_name": scenario_name,
            "status": "blocked_unpaired_or_insufficient_groups",
            "disposition": partition["disposition"],
            "mapping_provenance": provenance,
            "paired_participant_count": partition["paired_participant_count"],
            "paired_family_count": partition["paired_family_count"],
            "unpaired_record_count": partition["unpaired_record_count"],
            "unresolved_record_count": partition["unresolved_record_count"],
            "sample_wise_inference_admitted": False,
            "n_splits": n_splits,
            "ridge_alpha": alpha,
            "leakage_verified_zero": True,
            "arms": {},
            "comparisons": None,
            "ontology_adds_information": False,
            "negative_transfer_detected": False,
        }

    paired = partition["genuinely_paired"]
    if not paired[0]["ontology_features"]:
        raise ValueError("Paired ontology ablation requires non-empty ontology_features")

    splits = build_grouped_kfold_splits(paired, n_splits=n_splits)
    targets = [
        float(rec["expression_target"]) for rec in paired if rec["expression_target"] is not None
    ]
    meth_matrix = [rec["methylation_features"] for rec in paired]
    ont_matrix = [rec["ontology_features"] for rec in paired]
    combined_matrix = [[*rec["methylation_features"], *rec["ontology_features"]] for rec in paired]

    arm_null = _evaluate_arm("null_mean_baseline", None, targets, splits, alpha=alpha)
    arm_mol = _evaluate_arm("molecular_only", meth_matrix, targets, splits, alpha=alpha)
    arm_ont = _evaluate_arm("ontology_only", ont_matrix, targets, splits, alpha=alpha)
    arm_comb = _evaluate_arm(
        "combined_molecular_ontology", combined_matrix, targets, splits, alpha=alpha
    )

    delta_comb_mol = _compare_arms("combined_minus_molecular_only", arm_comb, arm_mol)
    delta_comb_ont = _compare_arms("combined_minus_ontology_only", arm_comb, arm_ont)
    delta_mol_null = _compare_arms("molecular_only_minus_null", arm_mol, arm_null)
    delta_ont_null = _compare_arms("ontology_only_minus_null", arm_ont, arm_null)

    rel_change_vs_mol = delta_comb_mol["relative_rmse_change"]
    r2_delta_vs_mol = delta_comb_mol["oof_r_squared_delta"]
    ontology_adds_information = (
        rel_change_vs_mol is not None
        and rel_change_vs_mol <= -ONTOLOGY_GAIN_MIN_REL_RMSE
        and r2_delta_vs_mol is not None
        and r2_delta_vs_mol >= ONTOLOGY_GAIN_MIN_R2_DELTA
        and arm_comb["oof_rmse"] < arm_null["oof_rmse"]
        and delta_comb_mol["folds_improved_rmse"] > (n_splits / 2.0)
    )

    best_single_rmse = min(arm_mol["oof_rmse"], arm_ont["oof_rmse"])
    negative_transfer_detected = (
        best_single_rmse > PIVOT_EPSILON
        and (arm_comb["oof_rmse"] - best_single_rmse) / best_single_rmse
        > NEGATIVE_TRANSFER_MAX_REL_RMSE
    )

    if ontology_adds_information and not negative_transfer_detected:
        disposition = "ontology_adds_independent_information"
    elif negative_transfer_detected:
        disposition = "negative_transfer_prefer_single_modality"
    else:
        disposition = "no_incremental_ontology_gain_over_molecular_baseline"

    return {
        "scenario_name": scenario_name,
        "status": "evaluated",
        "disposition": disposition,
        "mapping_provenance": provenance,
        "paired_participant_count": partition["paired_participant_count"],
        "paired_family_count": partition["paired_family_count"],
        "unpaired_record_count": partition["unpaired_record_count"],
        "unresolved_record_count": partition["unresolved_record_count"],
        "sample_wise_inference_admitted": True,
        "n_splits": n_splits,
        "ridge_alpha": alpha,
        "leakage_verified_zero": True,
        "arms": {
            "null_mean_baseline": arm_null,
            "molecular_only": arm_mol,
            "ontology_only": arm_ont,
            "combined_molecular_ontology": arm_comb,
        },
        "comparisons": {
            "combined_minus_molecular_only": delta_comb_mol,
            "combined_minus_ontology_only": delta_comb_ont,
            "molecular_only_minus_null": delta_mol_null,
            "ontology_only_minus_null": delta_ont_null,
        },
        "ontology_adds_information": ontology_adds_information,
        "negative_transfer_detected": negative_transfer_detected,
    }


def default_synthetic_mapping_table() -> list[MappingEntry]:
    """Return a deterministic frozen synthetic mapping table for offline qualification."""
    return [
        {
            "gene_id": "ENSG00000165671",
            "transcript_id": "ENST00000354179",
            "genome_build": "GRCh38",
            "tissue_context": "UBERON:0000178",
            "ontology_version": "OLS4-2026-12-14-synthetic",
        },
        {
            "gene_id": "ENSG00000101126",
            "transcript_id": "ENST00000396029",
            "genome_build": "GRCh38",
            "tissue_context": "UBERON:0000178",
            "ontology_version": "OLS4-2026-12-14-synthetic",
        },
        {
            "gene_id": "ENSG00000167548",
            "transcript_id": "ENST00000301067",
            "genome_build": "GRCh38",
            "tissue_context": "UBERON:0000178",
            "ontology_version": "OLS4-2026-12-14-synthetic",
        },
        {
            "gene_id": "ENSG00000147050",
            "transcript_id": "ENST00000377967",
            "genome_build": "GRCh38",
            "tissue_context": "UBERON:0000178",
            "ontology_version": "OLS4-2026-12-14-synthetic",
        },
    ]


def _generate_group_assignments() -> list[tuple[str, str | None]]:
    """Generate 60 synthetic participants across 25 two-member families and 10 singletons."""
    assignments: list[tuple[str, str | None]] = []
    participant_num = 1
    for fam_num in range(1, 26):
        fam_id = f"FAM{fam_num:03d}"
        for _ in range(2):
            assignments.append((f"SYN_P{participant_num:03d}", fam_id))
            participant_num += 1
    for _ in range(10):
        assignments.append((f"SYN_P{participant_num:03d}", None))
        participant_num += 1
    return assignments


def _build_paired_scenario(
    scenario_name: str,
    rng: random.Random,
) -> list[CrossModalRecord]:
    assignments = _generate_group_assignments()
    family_latent: dict[str, tuple[float, float]] = {}
    records: list[CrossModalRecord] = []

    for idx, (participant_id, family_id) in enumerate(assignments, start=1):
        group_key = family_id if family_id is not None else participant_id
        if group_key not in family_latent:
            family_latent[group_key] = (rng.gauss(0.0, 0.7), rng.gauss(0.0, 0.7))
        fam_m, fam_o = family_latent[group_key]

        if scenario_name == "paired_concordant_signal":
            latent = fam_m + rng.gauss(0.0, 0.75)
            meth = [
                latent + rng.gauss(0.0, 0.15),
                -0.8 * latent + rng.gauss(0.0, 0.20),
                0.5 * latent + rng.gauss(0.0, 0.25),
            ]
            ont = [
                0.9 * latent + rng.gauss(0.0, 0.55),
                -0.6 * latent + rng.gauss(0.0, 0.55),
            ]
            target = 1.6 * latent + rng.gauss(0.0, 0.35)
        elif scenario_name == "paired_molecular_only_no_ontology_gain":
            m0 = fam_m + rng.gauss(0.0, 0.80)
            m1 = rng.gauss(0.0, 1.0)
            m2 = rng.gauss(0.0, 1.0)
            meth = [m0, m1, m2]
            ont = [rng.gauss(0.0, 1.0) for _ in range(14)]
            target = 1.5 * m0 - 1.1 * m1 + 0.7 * m2 + rng.gauss(0.0, 0.40)
        elif scenario_name == "paired_additive_ontology_gain":
            m0 = fam_m + rng.gauss(0.0, 0.75)
            m1 = rng.gauss(0.0, 0.90)
            m2 = rng.gauss(0.0, 1.0)
            o0 = fam_o + rng.gauss(0.0, 0.75)
            o1 = rng.gauss(0.0, 0.90)
            o2 = rng.gauss(0.0, 1.0)
            meth = [m0, m1, m2]
            ont = [o0, o1, o2]
            target = 1.4 * m0 - 0.9 * m1 + 1.5 * o0 + 1.0 * o1 + rng.gauss(0.0, 0.35)
        else:
            raise ValueError(f"Unknown paired scenario: {scenario_name}")

        records.append(
            {
                "record_id": f"{scenario_name}_R{idx:03d}",
                "participant_id": participant_id,
                "family_id": family_id,
                "disease_label": "synthetic_chromatinopathy",
                "modality_present": "both",
                "pairing_status": "paired",
                "methylation_features": meth,
                "ontology_features": ont,
                "expression_target": target,
            }
        )
    return records


def _build_unpaired_null_scenario(rng: random.Random) -> list[CrossModalRecord]:
    records: list[CrossModalRecord] = []
    for idx in range(1, 31):
        records.append(
            {
                "record_id": f"unpaired_meth_{idx:03d}",
                "participant_id": f"UNP_M{idx:03d}",
                "family_id": f"UFAM_M{(idx - 1) // 2 + 1:03d}",
                "disease_label": "synthetic_chromatinopathy",
                "modality_present": "methylation",
                "pairing_status": "unpaired",
                "methylation_features": [rng.gauss(0.0, 1.0) for _ in range(3)],
                "ontology_features": [rng.gauss(0.0, 1.0) for _ in range(2)],
                "expression_target": None,
            }
        )
    for idx in range(1, 31):
        records.append(
            {
                "record_id": f"unpaired_expr_{idx:03d}",
                "participant_id": f"UNP_E{idx:03d}",
                "family_id": f"UFAM_E{(idx - 1) // 2 + 1:03d}",
                "disease_label": "synthetic_chromatinopathy",
                "modality_present": "expression",
                "pairing_status": "unpaired",
                "methylation_features": [],
                "ontology_features": [rng.gauss(0.0, 1.0) for _ in range(2)],
                "expression_target": rng.gauss(0.0, 1.0),
            }
        )
    for idx in range(1, 5):
        records.append(
            {
                "record_id": f"unresolved_both_{idx:03d}",
                "participant_id": f"UNRES_{idx:03d}",
                "family_id": None,
                "disease_label": "synthetic_chromatinopathy",
                "modality_present": "both",
                "pairing_status": "unresolved",
                "methylation_features": [rng.gauss(0.0, 1.0) for _ in range(3)],
                "ontology_features": [rng.gauss(0.0, 1.0) for _ in range(2)],
                "expression_target": rng.gauss(0.0, 1.0),
            }
        )
    return records


def run_qualification_suite(
    *,
    seed: int = QUALIFICATION_SEED,
    n_splits: int = DEFAULT_N_SPLITS,
    alpha: float = DEFAULT_RIDGE_ALPHA,
) -> QualificationSuiteReport:
    """Execute the four deterministic offline synthetic T05 qualification scenarios."""
    mapping_entries = default_synthetic_mapping_table()
    rng = random.Random(seed)

    concordant = evaluate_cross_modal_ablation(
        _build_paired_scenario("paired_concordant_signal", rng),
        mapping_entries,
        scenario_name="paired_concordant_signal",
        n_splits=n_splits,
        alpha=alpha,
    )
    mol_only = evaluate_cross_modal_ablation(
        _build_paired_scenario("paired_molecular_only_no_ontology_gain", rng),
        mapping_entries,
        scenario_name="paired_molecular_only_no_ontology_gain",
        n_splits=n_splits,
        alpha=alpha,
    )
    additive = evaluate_cross_modal_ablation(
        _build_paired_scenario("paired_additive_ontology_gain", rng),
        mapping_entries,
        scenario_name="paired_additive_ontology_gain",
        n_splits=n_splits,
        alpha=alpha,
    )
    unpaired = evaluate_cross_modal_ablation(
        _build_unpaired_null_scenario(rng),
        mapping_entries,
        scenario_name="unpaired_independent_null",
        n_splits=n_splits,
        alpha=alpha,
    )

    conc_mol_r = concordant["arms"]["molecular_only"]["oof_pearson_r"]
    conc_ont_r = concordant["arms"]["ontology_only"]["oof_pearson_r"]
    mol_only_r2 = mol_only["arms"]["molecular_only"]["oof_r_squared"]
    add_comp = additive["comparisons"]

    checks: dict[str, bool] = {
        "concordant_signal_detected": (
            concordant["status"] == "evaluated"
            and concordant["leakage_verified_zero"]
            and conc_mol_r is not None
            and conc_mol_r > 0.70
            and conc_ont_r is not None
            and conc_ont_r > 0.70
            and not concordant["ontology_adds_information"]
            and not concordant["negative_transfer_detected"]
        ),
        "molecular_only_rejects_noisy_ontology": (
            mol_only["status"] == "evaluated"
            and mol_only["leakage_verified_zero"]
            and mol_only_r2 is not None
            and mol_only_r2 > 0.60
            and not mol_only["ontology_adds_information"]
            and mol_only["negative_transfer_detected"]
        ),
        "additive_ontology_gain_detected": (
            additive["status"] == "evaluated"
            and additive["leakage_verified_zero"]
            and additive["ontology_adds_information"]
            and not additive["negative_transfer_detected"]
            and add_comp is not None
            and add_comp["combined_minus_molecular_only"]["oof_rmse_delta"] < 0.0
            and add_comp["combined_minus_ontology_only"]["oof_rmse_delta"] < 0.0
        ),
        "unpaired_null_blocks_sample_wise_inference": (
            unpaired["status"] == "blocked_unpaired_or_insufficient_groups"
            and not unpaired["sample_wise_inference_admitted"]
            and unpaired["paired_participant_count"] == 0
            and unpaired["unpaired_record_count"] == 60
            and unpaired["unresolved_record_count"] == 4
            and not unpaired["arms"]
            and unpaired["comparisons"] is None
            and not unpaired["ontology_adds_information"]
            and not unpaired["negative_transfer_detected"]
        ),
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "seed": seed,
        "admits_private_cohorts": False,
        "promotes_t05_results": False,
        "all_checks_passed": all(checks.values()),
        "checks": checks,
        "scenarios": {
            "paired_concordant_signal": concordant,
            "paired_molecular_only_no_ontology_gain": mol_only,
            "paired_additive_ontology_gain": additive,
            "unpaired_independent_null": unpaired,
        },
    }


def build_method_spec(
    *,
    n_splits: int = DEFAULT_N_SPLITS,
    alpha: float = DEFAULT_RIDGE_ALPHA,
) -> MethodSpecReport:
    """Return the deterministic method specification for the T05 baseline harness."""
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "admits_private_cohorts": False,
        "promotes_t05_results": False,
        "pairing_guard": {
            "paired_admission_rule": (
                "pairing_status == 'paired' AND modality_present == 'both' with "
                "unique participant_id and finite feature/target vectors"
            ),
            "unpaired_handling": (
                "Partitioned into independent_unpaired; never pooled as paired "
                "participant replicates and blocked from sample-wise correlation"
            ),
            "min_paired_participants": MIN_PAIRED_PARTICIPANTS,
            "min_paired_groups": n_splits,
        },
        "holdout_policy": {
            "splitter": "deterministic_balanced_grouped_kfold",
            "group_key": "family_id (fallback: participant_id)",
            "n_splits": n_splits,
            "scaling_fit_scope": "training_fold_only",
            "leakage_guard": "post_split_zero_participant_and_family_overlap_assertion",
        },
        "baseline_arms": list(ARM_NAMES),
        "decision_thresholds": {
            "ridge_alpha": alpha,
            "ontology_gain_min_relative_rmse_reduction": ONTOLOGY_GAIN_MIN_REL_RMSE,
            "ontology_gain_min_r_squared_delta": ONTOLOGY_GAIN_MIN_R2_DELTA,
            "negative_transfer_max_relative_rmse_degradation": NEGATIVE_TRANSFER_MAX_REL_RMSE,
        },
        "mapping_fields": [
            "gene_id",
            "transcript_id",
            "genome_build",
            "tissue_context",
            "ontology_version",
        ],
    }


def _fmt_metric(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def render_readme(suite: QualificationSuiteReport) -> str:
    """Render an MD013-compliant (<= 80 chars prose) qualification summary README."""
    lines = [
        "# T05 Cross-Modal Baseline and Ontology Ablation Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "T05.02 pairing/family holdout guard and T05.03 pure-stdlib Ridge",
        "ablation harness. It does not admit private cohorts or promote",
        "`T05.results`.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Admits private cohorts: {suite['admits_private_cohorts']}.",
        f"- Promotes T05.results: {suite['promotes_t05_results']}.",
        "",
        "| Scenario | Status | Paired N | Groups | Null RMSE | Mol RMSE | Ont RMSE | Comb RMSE | Ont Gain | Neg Transfer |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for name, result in suite["scenarios"].items():
        arms = result["arms"]
        null_rmse = _fmt_metric(arms["null_mean_baseline"]["oof_rmse"]) if arms else "blocked"
        mol_rmse = _fmt_metric(arms["molecular_only"]["oof_rmse"]) if arms else "blocked"
        ont_rmse = _fmt_metric(arms["ontology_only"]["oof_rmse"]) if arms else "blocked"
        comb_rmse = (
            _fmt_metric(arms["combined_molecular_ontology"]["oof_rmse"]) if arms else "blocked"
        )
        lines.append(
            f"| {name} | {result['status']} | {result['paired_participant_count']} "
            f"| {result['paired_family_count']} | {null_rmse} | {mol_rmse} "
            f"| {ont_rmse} | {comb_rmse} | {result['ontology_adds_information']} "
            f"| {result['negative_transfer_detected']} |"
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic regimes qualify code behavior only. Unpaired records remain",
            "segregated and blocked from sample-wise correlation or individual-level",
            "cross-modal inference.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
    n_splits: int = DEFAULT_N_SPLITS,
    alpha: float = DEFAULT_RIDGE_ALPHA,
) -> ArtifactReceipt:
    """Write deterministic baseline-qualification.json, method-spec.json, and README.md."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed, n_splits=n_splits, alpha=alpha)
    if not suite["all_checks_passed"]:
        raise RuntimeError("One or more T05 synthetic qualification checks failed")
    spec = build_method_spec(n_splits=n_splits, alpha=alpha)
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "baseline-qualification.json": (json.dumps(suite, indent=2) + "\n").encode("utf-8"),
        "method-spec.json": (json.dumps(spec, indent=2) + "\n").encode("utf-8"),
        "README.md": readme.encode("utf-8"),
    }

    out_dir.mkdir(parents=True, exist_ok=False)
    hashes: dict[str, str] = {}
    for filename, content in files.items():
        with (out_dir / filename).open("xb") as stream:
            stream.write(content)
        hashes[filename] = hashlib.sha256(content).hexdigest()

    return {
        "scope": SCOPE_NOTICE,
        "out_dir": str(out_dir),
        "admits_private_cohorts": False,
        "promotes_t05_results": False,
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
        help="Fresh non-existent directory for deterministic qualification artifacts",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic random seed for synthetic qualification scenarios",
    )
    args = parser.parse_args(argv)
    receipt = write_qualification_artifacts(args.out_dir, seed=args.seed)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
