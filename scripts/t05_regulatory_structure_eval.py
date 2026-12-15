#!/usr/bin/env python3
"""Offline T05 regulatory-model and structural-domain qualification harness.

Scope: offline_synthetic_qualification_only; does not admit real cohorts or
promote T05.results. Pure Python standard library implementation covering
T05.regulatory_model_eval (fail-closed pairing governance, grouped-by-gene
cross-validation, global and context-matched null comparisons) and
T05.structure_context (exact hypergeometric structural-domain enrichment,
full-family Benjamini-Hochberg FDR control, and paralog-cluster independence
guards).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t05-regulatory-structure-2026-12-15"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215
DEFAULT_N_SPLITS = 5
DEFAULT_FDR_ALPHA = 0.05
DEFAULT_MAX_CLUSTER_FRACTION = 0.50
MIN_REL_RMSE_IMPROVEMENT = 0.03
MIN_R2_GAIN = 0.02
VARIANCE_EPSILON = 1e-12

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; does not admit real cohorts or promote T05.results"
)

PairingEvidenceLevel = Literal[
    "verified_participant",
    "disease_level_only",
    "unverified_label_match",
]
StructureSource = Literal["experimental_pdb", "alphafold_reference", "unassigned"]

VALID_PAIRING_EVIDENCE_LEVELS: frozenset[str] = frozenset(
    {"verified_participant", "disease_level_only", "unverified_label_match"}
)
VALID_STRUCTURE_SOURCES: frozenset[str] = frozenset(
    {"experimental_pdb", "alphafold_reference", "unassigned"}
)


class FalsePairingError(ValueError):
    """Raised when unverified label-matched records are submitted as paired evidence."""


class GeneLeakageError(ValueError):
    """Raised when any gene appears in both training and test splits of a CV fold."""


class RegulatoryRecord(TypedDict):
    locus_id: str
    gene_symbol: str
    gc_bin: str
    tss_distance_bin: str
    predicted_regulatory_effect: float
    observed_expression_log2fc: float
    pairing_evidence_level: PairingEvidenceLevel


class RegulatoryValidationResult(TypedDict):
    admitted_records: list[RegulatoryRecord]
    verified_participant_records: list[RegulatoryRecord]
    disease_level_records: list[RegulatoryRecord]
    held_unverified_records: list[RegulatoryRecord]
    participant_level_inference_admitted: bool
    disposition: str


class GeneFoldSplit(TypedDict):
    fold_index: int
    train_indices: list[int]
    test_indices: list[int]
    train_genes: list[str]
    test_genes: list[str]


class MatchedNullFallbackCounts(TypedDict):
    exact_context: int
    gc_bin_fallback: int
    global_mean_fallback: int


class RegulatoryFoldMetrics(TypedDict):
    fold_index: int
    n_train: int
    n_test: int
    rmse: float
    mae: float
    r_squared: float | None
    pearson_r: float | None
    spearman_rho: float | None


class RegulatoryArmEvaluation(TypedDict):
    arm_name: str
    oof_rmse: float
    oof_mae: float
    oof_r_squared: float | None
    oof_pearson_r: float | None
    oof_spearman_rho: float | None
    mean_fold_rmse: float
    sd_fold_rmse: float
    mean_fold_mae: float
    folds: list[RegulatoryFoldMetrics]


class RegulatoryModelEvaluation(TypedDict):
    scenario_name: str
    status: str
    pairing_disposition: str
    participant_level_inference_admitted: bool
    n_loci_admitted: int
    n_genes_admitted: int
    n_held_unverified: int
    n_splits: int
    leakage_verified_zero: bool
    rmse: float | None
    mae: float | None
    r_squared: float | None
    pearson_r: float | None
    spearman_rho: float | None
    delta_rmse_vs_matched_null: float | None
    delta_rmse_vs_global_null: float | None
    relative_rmse_improvement_vs_matched_null: float | None
    folds_beating_matched_null: int
    adds_value_over_matched_null: bool
    matched_null_fallbacks: MatchedNullFallbackCounts
    arms: dict[str, RegulatoryArmEvaluation]


class GeneStructureAnnotation(TypedDict):
    gene_symbol: str
    paralog_cluster_id: str
    domain_ids: list[str]
    structure_source: StructureSource


class ClusterIndependenceGuardResult(TypedDict):
    passed: bool
    status: str
    total_genes: int
    unique_cluster_count: int
    dominant_cluster_id: str | None
    dominant_cluster_count: int
    max_cluster_fraction: float
    max_single_cluster_fraction: float


class DomainEnrichmentRow(TypedDict):
    domain_id: str
    background_count: int
    candidate_count: int
    expected_count: float
    fold_enrichment: float
    odds_ratio: float | None
    p_value: float
    q_bh: float
    significant_bh: bool
    experimental_structure_fraction: float
    hit_cluster_guard: ClusterIndependenceGuardResult
    admitted: bool


class BenjaminiHochbergSummary(TypedDict):
    family_size: int
    fdr_alpha: float
    raw_significant_count: int
    bh_significant_count: int
    admitted_significant_count: int
    min_p_value: float
    min_q_bh: float
    significant_domain_ids: list[str]
    admitted_domain_ids: list[str]


class StructureEnrichmentEvaluation(TypedDict):
    scenario_name: str
    status: str
    enrichment_admitted: bool
    background_gene_count: int
    candidate_gene_count: int
    experimental_pdb_candidate_fraction: float
    cluster_guard: ClusterIndependenceGuardResult
    bh_summary: BenjaminiHochbergSummary
    domain_results: list[DomainEnrichmentRow]


class QualificationSuiteReport(TypedDict):
    schema_version: int
    scope: str
    milestones: list[str]
    seed: int
    admits_real_cohorts: bool
    promotes_t05_results: bool
    all_checks_passed: bool
    checks: dict[str, bool]
    regulatory_scenarios: dict[str, RegulatoryModelEvaluation]
    structure_scenarios: dict[str, StructureEnrichmentEvaluation]


class MethodSpecReport(TypedDict):
    schema_version: int
    scope: str
    milestones: list[str]
    admits_real_cohorts: bool
    promotes_t05_results: bool
    regulatory_governance: dict[str, object]
    structure_governance: dict[str, object]
    decision_thresholds: dict[str, float]


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    admits_real_cohorts: bool
    promotes_t05_results: bool
    all_checks_passed: bool
    regulatory_scenarios_evaluated: list[str]
    structure_scenarios_evaluated: list[str]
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


def _require_pairing_evidence_level(value: object, field_name: str) -> PairingEvidenceLevel:
    if value == "verified_participant":
        return "verified_participant"
    if value == "disease_level_only":
        return "disease_level_only"
    if value == "unverified_label_match":
        return "unverified_label_match"
    raise ValueError(f"{field_name} must be a valid pairing_evidence_level (got {value!r})")


def _require_structure_source(value: object, field_name: str) -> StructureSource:
    if value == "experimental_pdb":
        return "experimental_pdb"
    if value == "alphafold_reference":
        return "alphafold_reference"
    if value == "unassigned":
        return "unassigned"
    raise ValueError(f"{field_name} must be a valid structure_source (got {value!r})")


def validate_regulatory_records(
    records: Sequence[RegulatoryRecord],
    *,
    reject_unverified_label_match: bool = True,
) -> RegulatoryValidationResult:
    """Validate variant/region regulatory records fail-closed under T05 pairing rules."""
    if not records:
        raise ValueError("records must contain at least one regulatory record")

    seen_loci: set[str] = set()
    verified_records: list[RegulatoryRecord] = []
    disease_level_records: list[RegulatoryRecord] = []
    held_unverified_records: list[RegulatoryRecord] = []
    admitted_records: list[RegulatoryRecord] = []

    for index, record in enumerate(records):
        locus_id = _require_nonempty_str(record["locus_id"], f"records[{index}].locus_id")
        if locus_id in seen_loci:
            raise ValueError(f"Duplicate locus_id detected: {locus_id}")
        seen_loci.add(locus_id)

        gene_symbol = _require_nonempty_str(record["gene_symbol"], f"records[{index}].gene_symbol")
        gc_bin = _require_nonempty_str(record["gc_bin"], f"records[{index}].gc_bin")
        tss_distance_bin = _require_nonempty_str(
            record["tss_distance_bin"], f"records[{index}].tss_distance_bin"
        )
        predicted_effect = _require_finite_float(
            record["predicted_regulatory_effect"],
            f"records[{index}].predicted_regulatory_effect",
        )
        observed_log2fc = _require_finite_float(
            record["observed_expression_log2fc"],
            f"records[{index}].observed_expression_log2fc",
        )
        pairing_level = _require_pairing_evidence_level(
            record["pairing_evidence_level"],
            f"records[{index}].pairing_evidence_level",
        )

        cleaned: RegulatoryRecord = {
            "locus_id": locus_id,
            "gene_symbol": gene_symbol,
            "gc_bin": gc_bin,
            "tss_distance_bin": tss_distance_bin,
            "predicted_regulatory_effect": predicted_effect,
            "observed_expression_log2fc": observed_log2fc,
            "pairing_evidence_level": pairing_level,
        }

        if pairing_level == "unverified_label_match":
            if reject_unverified_label_match:
                raise FalsePairingError(
                    f"Record {locus_id} carries unverified_label_match; false pairing rejected"
                )
            held_unverified_records.append(cleaned)
        elif pairing_level == "verified_participant":
            verified_records.append(cleaned)
            admitted_records.append(cleaned)
        else:
            disease_level_records.append(cleaned)
            admitted_records.append(cleaned)

    participant_admitted = (
        bool(verified_records) and not disease_level_records and not held_unverified_records
    )

    if not admitted_records:
        disposition = "blocked_unverified_pairing"
    elif held_unverified_records:
        disposition = "held_unverified_label_match_excluded"
    elif participant_admitted:
        disposition = "verified_participant_admitted"
    elif verified_records and disease_level_records:
        disposition = "mixed_verified_and_disease_level_restricted"
    else:
        disposition = "disease_level_only_admitted"

    return {
        "admitted_records": admitted_records,
        "verified_participant_records": verified_records,
        "disease_level_records": disease_level_records,
        "held_unverified_records": held_unverified_records,
        "participant_level_inference_admitted": participant_admitted,
        "disposition": disposition,
    }


def make_grouped_gene_folds(
    records: Sequence[RegulatoryRecord],
    *,
    n_splits: int = DEFAULT_N_SPLITS,
) -> list[GeneFoldSplit]:
    """Build deterministic balanced grouped-by-gene K-fold splits with zero gene overlap."""
    if n_splits < 2:
        raise ValueError("n_splits must be at least 2")

    gene_to_indices: dict[str, list[int]] = {}
    for index, record in enumerate(records):
        gene = record["gene_symbol"]
        gene_to_indices.setdefault(gene, []).append(index)

    if len(gene_to_indices) < n_splits:
        raise ValueError(
            f"Need at least {n_splits} distinct genes for {n_splits}-fold grouped CV "
            f"(found {len(gene_to_indices)})"
        )

    ordered_genes = sorted(
        gene_to_indices.keys(),
        key=lambda gene: (-len(gene_to_indices[gene]), gene),
    )

    fold_buckets: list[list[int]] = [[] for _ in range(n_splits)]
    fold_gene_buckets: list[list[str]] = [[] for _ in range(n_splits)]

    for gene in ordered_genes:
        target_fold = min(range(n_splits), key=lambda idx: (len(fold_buckets[idx]), idx))
        fold_buckets[target_fold].extend(gene_to_indices[gene])
        fold_gene_buckets[target_fold].append(gene)

    all_indices = set(range(len(records)))
    folds: list[GeneFoldSplit] = []
    for fold_index in range(n_splits):
        test_indices = sorted(fold_buckets[fold_index])
        train_indices = sorted(all_indices.difference(test_indices))
        test_genes = sorted(fold_gene_buckets[fold_index])
        train_genes = sorted({records[idx]["gene_symbol"] for idx in train_indices})
        folds.append(
            {
                "fold_index": fold_index,
                "train_indices": train_indices,
                "test_indices": test_indices,
                "train_genes": train_genes,
                "test_genes": test_genes,
            }
        )

    assert_no_gene_leakage(records, folds)
    return folds


def assert_no_gene_leakage(
    records: Sequence[RegulatoryRecord],
    folds: Sequence[GeneFoldSplit],
) -> None:
    """Assert every fold partitions indices cleanly with zero shared genes across train/test."""
    if not folds:
        raise GeneLeakageError("Grouped CV must contain at least one fold")

    n_records = len(records)
    seen_test_indices: list[int] = []

    for fold in folds:
        train_set = set(fold["train_indices"])
        test_set = set(fold["test_indices"])
        if not train_set or not test_set:
            raise GeneLeakageError(f"Fold {fold['fold_index']} has an empty train or test split")
        if train_set & test_set:
            raise GeneLeakageError(
                f"Fold {fold['fold_index']} shares sample indices across train and test"
            )
        train_genes = {records[idx]["gene_symbol"] for idx in train_set}
        test_genes = {records[idx]["gene_symbol"] for idx in test_set}
        overlap = sorted(train_genes & test_genes)
        if overlap:
            raise GeneLeakageError(
                f"Fold {fold['fold_index']} leaks genes across train and test: {overlap}"
            )
        seen_test_indices.extend(fold["test_indices"])

    if len(seen_test_indices) != n_records or set(seen_test_indices) != set(range(n_records)):
        raise GeneLeakageError("Test folds must cover every admitted record index exactly once")


def _compute_rmse(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    squared_errors = [(obs - pred) ** 2 for obs, pred in zip(y_true, y_pred, strict=True)]
    return math.sqrt(sum(squared_errors) / len(squared_errors))


def _compute_mae(y_true: Sequence[float], y_pred: Sequence[float]) -> float:
    abs_errors = [abs(obs - pred) for obs, pred in zip(y_true, y_pred, strict=True)]
    return sum(abs_errors) / len(abs_errors)


def _compute_r_squared(y_true: Sequence[float], y_pred: Sequence[float]) -> float | None:
    mean_y = sum(y_true) / len(y_true)
    ss_tot = sum((obs - mean_y) ** 2 for obs in y_true)
    if ss_tot <= VARIANCE_EPSILON:
        return None
    ss_res = sum((obs - pred) ** 2 for obs, pred in zip(y_true, y_pred, strict=True))
    return 1.0 - (ss_res / ss_tot)


def _compute_pearson_r(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    dx = [val - mean_x for val in xs]
    dy = [val - mean_y for val in ys]
    ss_x = sum(val * val for val in dx)
    ss_y = sum(val * val for val in dy)
    if ss_x <= VARIANCE_EPSILON or ss_y <= VARIANCE_EPSILON:
        return None
    cov = sum(a * b for a, b in zip(dx, dy, strict=True))
    return max(-1.0, min(1.0, cov / math.sqrt(ss_x * ss_y)))


def _average_ranks(values: Sequence[float]) -> list[float]:
    n = len(values)
    order = sorted(range(n), key=lambda idx: values[idx])
    ranks = [0.0] * n
    cursor = 0
    while cursor < n:
        end = cursor
        while end + 1 < n and values[order[end + 1]] == values[order[cursor]]:
            end += 1
        avg_rank = 0.5 * (cursor + end) + 1.0
        for pos in range(cursor, end + 1):
            ranks[order[pos]] = avg_rank
        cursor = end + 1
    return ranks


def _compute_spearman_rho(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    if len(xs) < 2:
        return None
    return _compute_pearson_r(_average_ranks(xs), _average_ranks(ys))


def _summarize_arm(
    arm_name: str,
    y_true_all: Sequence[float],
    oof_preds: Sequence[float],
    folds: Sequence[GeneFoldSplit],
) -> RegulatoryArmEvaluation:
    fold_metrics: list[RegulatoryFoldMetrics] = []
    for fold in folds:
        test_indices = fold["test_indices"]
        y_fold = [y_true_all[idx] for idx in test_indices]
        p_fold = [oof_preds[idx] for idx in test_indices]
        fold_metrics.append(
            {
                "fold_index": fold["fold_index"],
                "n_train": len(fold["train_indices"]),
                "n_test": len(test_indices),
                "rmse": _compute_rmse(y_fold, p_fold),
                "mae": _compute_mae(y_fold, p_fold),
                "r_squared": _compute_r_squared(y_fold, p_fold),
                "pearson_r": _compute_pearson_r(y_fold, p_fold),
                "spearman_rho": _compute_spearman_rho(y_fold, p_fold),
            }
        )

    fold_rmses = [item["rmse"] for item in fold_metrics]
    fold_maes = [item["mae"] for item in fold_metrics]
    return {
        "arm_name": arm_name,
        "oof_rmse": _compute_rmse(y_true_all, oof_preds),
        "oof_mae": _compute_mae(y_true_all, oof_preds),
        "oof_r_squared": _compute_r_squared(y_true_all, oof_preds),
        "oof_pearson_r": _compute_pearson_r(y_true_all, oof_preds),
        "oof_spearman_rho": _compute_spearman_rho(y_true_all, oof_preds),
        "mean_fold_rmse": statistics.fmean(fold_rmses),
        "sd_fold_rmse": statistics.stdev(fold_rmses) if len(fold_rmses) > 1 else 0.0,
        "mean_fold_mae": statistics.fmean(fold_maes),
        "folds": fold_metrics,
    }


def evaluate_regulatory_model_vs_matched_null(
    records: Sequence[RegulatoryRecord],
    *,
    scenario_name: str = "regulatory_model_eval",
    n_splits: int = DEFAULT_N_SPLITS,
    reject_unverified_label_match: bool = True,
    min_relative_rmse_improvement: float = MIN_REL_RMSE_IMPROVEMENT,
    min_r_squared_gain: float = MIN_R2_GAIN,
) -> RegulatoryModelEvaluation:
    """Compare regulatory predictions to global and (gc_bin, tss_distance_bin) nulls."""
    rel_threshold = _require_finite_float(
        min_relative_rmse_improvement, "min_relative_rmse_improvement"
    )
    r2_threshold = _require_finite_float(min_r_squared_gain, "min_r_squared_gain")
    if rel_threshold < 0.0 or r2_threshold < 0.0:
        raise ValueError("min_relative_rmse_improvement and min_r_squared_gain must be >= 0")

    validation = validate_regulatory_records(
        records, reject_unverified_label_match=reject_unverified_label_match
    )
    admitted = validation["admitted_records"]
    held_count = len(validation["held_unverified_records"])

    if not admitted:
        return {
            "scenario_name": scenario_name,
            "status": "blocked_unverified_pairing",
            "pairing_disposition": validation["disposition"],
            "participant_level_inference_admitted": False,
            "n_loci_admitted": 0,
            "n_genes_admitted": 0,
            "n_held_unverified": held_count,
            "n_splits": n_splits,
            "leakage_verified_zero": True,
            "rmse": None,
            "mae": None,
            "r_squared": None,
            "pearson_r": None,
            "spearman_rho": None,
            "delta_rmse_vs_matched_null": None,
            "delta_rmse_vs_global_null": None,
            "relative_rmse_improvement_vs_matched_null": None,
            "folds_beating_matched_null": 0,
            "adds_value_over_matched_null": False,
            "matched_null_fallbacks": {
                "exact_context": 0,
                "gc_bin_fallback": 0,
                "global_mean_fallback": 0,
            },
            "arms": {},
        }

    folds = make_grouped_gene_folds(admitted, n_splits=n_splits)
    n_admitted = len(admitted)
    y_true = [row["observed_expression_log2fc"] for row in admitted]
    reg_preds = [row["predicted_regulatory_effect"] for row in admitted]
    global_null_preds = [0.0] * n_admitted
    matched_null_preds = [0.0] * n_admitted

    exact_context_hits = 0
    gc_bin_fallback_hits = 0
    global_mean_fallback_hits = 0

    for fold in folds:
        train_indices = fold["train_indices"]
        train_mean = statistics.fmean(y_true[idx] for idx in train_indices)

        pair_sums: dict[tuple[str, str], list[float]] = {}
        gc_sums: dict[str, list[float]] = {}
        for idx in train_indices:
            row = admitted[idx]
            obs = y_true[idx]
            pair_key = (row["gc_bin"], row["tss_distance_bin"])
            pair_sums.setdefault(pair_key, []).append(obs)
            gc_sums.setdefault(row["gc_bin"], []).append(obs)

        pair_means = {key: statistics.fmean(vals) for key, vals in pair_sums.items()}
        gc_means = {key: statistics.fmean(vals) for key, vals in gc_sums.items()}

        for idx in fold["test_indices"]:
            row = admitted[idx]
            global_null_preds[idx] = train_mean
            pair_key = (row["gc_bin"], row["tss_distance_bin"])
            if pair_key in pair_means:
                matched_null_preds[idx] = pair_means[pair_key]
                exact_context_hits += 1
            elif row["gc_bin"] in gc_means:
                matched_null_preds[idx] = gc_means[row["gc_bin"]]
                gc_bin_fallback_hits += 1
            else:
                matched_null_preds[idx] = train_mean
                global_mean_fallback_hits += 1

    global_arm = _summarize_arm("global_mean_null", y_true, global_null_preds, folds)
    matched_arm = _summarize_arm("context_matched_null", y_true, matched_null_preds, folds)
    reg_arm = _summarize_arm("regulatory_model", y_true, reg_preds, folds)

    delta_vs_matched = reg_arm["oof_rmse"] - matched_arm["oof_rmse"]
    delta_vs_global = reg_arm["oof_rmse"] - global_arm["oof_rmse"]
    rel_improvement = (
        (matched_arm["oof_rmse"] - reg_arm["oof_rmse"]) / matched_arm["oof_rmse"]
        if matched_arm["oof_rmse"] > VARIANCE_EPSILON
        else None
    )

    folds_beating_matched = sum(
        1
        for reg_fold, match_fold in zip(reg_arm["folds"], matched_arm["folds"], strict=True)
        if reg_fold["rmse"] < match_fold["rmse"]
    )

    reg_r2 = reg_arm["oof_r_squared"]
    matched_r2 = matched_arm["oof_r_squared"]
    reg_pearson = reg_arm["oof_pearson_r"]
    adds_value = (
        delta_vs_matched < 0.0
        and rel_improvement is not None
        and rel_improvement >= rel_threshold
        and reg_r2 is not None
        and matched_r2 is not None
        and (reg_r2 - matched_r2) >= r2_threshold
        and folds_beating_matched > (n_splits // 2)
        and reg_pearson is not None
        and reg_pearson > 0.0
    )

    distinct_genes = len({row["gene_symbol"] for row in admitted})
    return {
        "scenario_name": scenario_name,
        "status": "evaluated",
        "pairing_disposition": validation["disposition"],
        "participant_level_inference_admitted": validation["participant_level_inference_admitted"],
        "n_loci_admitted": n_admitted,
        "n_genes_admitted": distinct_genes,
        "n_held_unverified": held_count,
        "n_splits": n_splits,
        "leakage_verified_zero": True,
        "rmse": reg_arm["oof_rmse"],
        "mae": reg_arm["oof_mae"],
        "r_squared": reg_r2,
        "pearson_r": reg_pearson,
        "spearman_rho": reg_arm["oof_spearman_rho"],
        "delta_rmse_vs_matched_null": delta_vs_matched,
        "delta_rmse_vs_global_null": delta_vs_global,
        "relative_rmse_improvement_vs_matched_null": rel_improvement,
        "folds_beating_matched_null": folds_beating_matched,
        "adds_value_over_matched_null": adds_value,
        "matched_null_fallbacks": {
            "exact_context": exact_context_hits,
            "gc_bin_fallback": gc_bin_fallback_hits,
            "global_mean_fallback": global_mean_fallback_hits,
        },
        "arms": {
            "global_mean_null": global_arm,
            "context_matched_null": matched_arm,
            "regulatory_model": reg_arm,
        },
    }


def _log_choose(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def hypergeometric_one_sided_p(
    population_size: int,
    population_successes: int,
    sample_size: int,
    observed_successes: int,
) -> float:
    """Compute exact one-sided hypergeometric upper-tail p-value P(X >= observed_successes)."""
    if population_size <= 0:
        raise ValueError("population_size must be positive")
    if not (0 <= population_successes <= population_size):
        raise ValueError("population_successes must lie in [0, population_size]")
    if not (0 <= sample_size <= population_size):
        raise ValueError("sample_size must lie in [0, population_size]")
    min_possible = max(0, sample_size + population_successes - population_size)
    max_possible = min(population_successes, sample_size)
    if not (min_possible <= observed_successes <= max_possible):
        raise ValueError("observed_successes outside valid hypergeometric support")

    if observed_successes == min_possible:
        return 1.0

    log_denom = _log_choose(population_size, sample_size)
    log_terms: list[float] = []
    for x in range(observed_successes, max_possible + 1):
        log_num = _log_choose(population_successes, x) + _log_choose(
            population_size - population_successes, sample_size - x
        )
        log_terms.append(log_num - log_denom)

    max_log = max(log_terms)
    prob = math.exp(max_log) * sum(math.exp(term - max_log) for term in log_terms)
    return min(1.0, max(0.0, prob))


def benjamini_hochberg_adjust(p_values: Sequence[float]) -> list[float]:
    """Compute step-up Benjamini-Hochberg adjusted q-values across the full test family."""
    m = len(p_values)
    if m == 0:
        raise ValueError("p_values must be non-empty")
    validated = [_require_finite_float(val, f"p_values[{idx}]") for idx, val in enumerate(p_values)]
    for idx, val in enumerate(validated):
        if val < 0.0 or val > 1.0:
            raise ValueError(f"p_values[{idx}] must lie in [0, 1] (got {val!r})")

    order = sorted(range(m), key=lambda idx: (validated[idx], idx))
    adjusted = [0.0] * m
    running_min = 1.0
    for rank_desc in range(m, 0, -1):
        orig_idx = order[rank_desc - 1]
        raw_q = validated[orig_idx] * m / rank_desc
        running_min = min(running_min, raw_q, 1.0)
        adjusted[orig_idx] = running_min
    return adjusted


def gene_cluster_independence_guard(
    gene_to_cluster: Mapping[str, str],
    *,
    max_single_cluster_fraction: float = DEFAULT_MAX_CLUSTER_FRACTION,
) -> ClusterIndependenceGuardResult:
    """Block enrichment admission when hits collapse onto a single paralog/locus cluster."""
    threshold = _require_finite_float(max_single_cluster_fraction, "max_single_cluster_fraction")
    if threshold <= 0.0 or threshold > 1.0:
        raise ValueError("max_single_cluster_fraction must lie in (0, 1]")

    total_genes = len(gene_to_cluster)
    if total_genes == 0:
        return {
            "passed": True,
            "status": "no_hits",
            "total_genes": 0,
            "unique_cluster_count": 0,
            "dominant_cluster_id": None,
            "dominant_cluster_count": 0,
            "max_cluster_fraction": 0.0,
            "max_single_cluster_fraction": threshold,
        }

    cluster_counts: dict[str, int] = {}
    for gene, cluster_raw in gene_to_cluster.items():
        _require_nonempty_str(gene, "gene_symbol")
        cluster_id = _require_nonempty_str(cluster_raw, f"cluster[{gene}]")
        cluster_counts[cluster_id] = cluster_counts.get(cluster_id, 0) + 1

    dominant_cluster_id = min(
        cluster_counts.keys(),
        key=lambda cid: (-cluster_counts[cid], cid),
    )
    dominant_count = cluster_counts[dominant_cluster_id]
    max_fraction = dominant_count / total_genes

    collapsed = dominant_count >= 2 and max_fraction > threshold
    return {
        "passed": not collapsed,
        "status": "held_clustered_paralogs" if collapsed else "independent_clusters",
        "total_genes": total_genes,
        "unique_cluster_count": len(cluster_counts),
        "dominant_cluster_id": dominant_cluster_id,
        "dominant_cluster_count": dominant_count,
        "max_cluster_fraction": max_fraction,
        "max_single_cluster_fraction": threshold,
    }


def evaluate_structure_domain_enrichment(
    background_annotations: Sequence[GeneStructureAnnotation],
    candidate_genes: Sequence[str],
    *,
    scenario_name: str = "structure_domain_enrichment",
    fdr_alpha: float = DEFAULT_FDR_ALPHA,
    max_single_cluster_fraction: float = DEFAULT_MAX_CLUSTER_FRACTION,
) -> StructureEnrichmentEvaluation:
    """Run exact hypergeometric domain enrichment with full-family BH and cluster guard."""
    alpha = _require_finite_float(fdr_alpha, "fdr_alpha")
    if alpha <= 0.0 or alpha >= 1.0:
        raise ValueError("fdr_alpha must lie in (0, 1)")
    max_frac = _require_finite_float(max_single_cluster_fraction, "max_single_cluster_fraction")
    if max_frac <= 0.0 or max_frac > 1.0:
        raise ValueError("max_single_cluster_fraction must lie in (0, 1]")

    if not background_annotations:
        raise ValueError("background_annotations must be non-empty")
    if not candidate_genes:
        raise ValueError("candidate_genes must be non-empty")

    gene_clusters: dict[str, str] = {}
    gene_sources: dict[str, StructureSource] = {}
    gene_domains: dict[str, frozenset[str]] = {}
    domain_to_bg_genes: dict[str, set[str]] = {}

    for index, entry in enumerate(background_annotations):
        gene = _require_nonempty_str(
            entry["gene_symbol"], f"background_annotations[{index}].gene_symbol"
        )
        if gene in gene_clusters:
            raise ValueError(f"Duplicate gene_symbol in background_annotations: {gene}")
        cluster = _require_nonempty_str(
            entry["paralog_cluster_id"], f"background_annotations[{index}].paralog_cluster_id"
        )
        source = _require_structure_source(
            entry["structure_source"], f"background_annotations[{index}].structure_source"
        )
        cleaned_domains = frozenset(
            _require_nonempty_str(dom, f"background_annotations[{index}].domain_ids[{dom_idx}]")
            for dom_idx, dom in enumerate(entry["domain_ids"])
        )
        gene_clusters[gene] = cluster
        gene_sources[gene] = source
        gene_domains[gene] = cleaned_domains
        for dom in cleaned_domains:
            domain_to_bg_genes.setdefault(dom, set()).add(gene)

    if not domain_to_bg_genes:
        raise ValueError("background_annotations must contain at least one structural domain")

    candidate_set: set[str] = set()
    ordered_candidates: list[str] = []
    for index, raw_gene in enumerate(candidate_genes):
        gene = _require_nonempty_str(raw_gene, f"candidate_genes[{index}]")
        if gene in candidate_set:
            raise ValueError(f"Duplicate candidate gene detected: {gene}")
        if gene not in gene_clusters:
            raise ValueError(f"Candidate gene not found in background_annotations: {gene}")
        candidate_set.add(gene)
        ordered_candidates.append(gene)

    candidate_cluster_map = {gene: gene_clusters[gene] for gene in ordered_candidates}
    candidate_guard = gene_cluster_independence_guard(
        candidate_cluster_map, max_single_cluster_fraction=max_frac
    )

    exp_pdb_candidates = sum(
        1 for gene in ordered_candidates if gene_sources[gene] == "experimental_pdb"
    )
    exp_pdb_fraction = exp_pdb_candidates / len(ordered_candidates)

    all_domains = sorted(domain_to_bg_genes.keys())
    n_background = len(gene_clusters)
    n_candidates = len(ordered_candidates)

    raw_p_values: list[float] = []
    domain_hit_genes: dict[str, list[str]] = {}
    for dom in all_domains:
        bg_genes = domain_to_bg_genes[dom]
        hits = sorted(bg_genes & candidate_set)
        domain_hit_genes[dom] = hits
        p_val = hypergeometric_one_sided_p(n_background, len(bg_genes), n_candidates, len(hits))
        raw_p_values.append(p_val)

    q_values = benjamini_hochberg_adjust(raw_p_values)

    domain_rows: list[DomainEnrichmentRow] = []
    for dom, p_val, q_val in zip(all_domains, raw_p_values, q_values, strict=True):
        bg_count = len(domain_to_bg_genes[dom])
        hits = domain_hit_genes[dom]
        cand_count = len(hits)
        expected = (n_candidates * bg_count) / n_background
        fold_enrichment = cand_count / expected

        a = cand_count
        b = n_candidates - cand_count
        c = bg_count - cand_count
        d = n_background - bg_count - n_candidates + cand_count
        odds_ratio: float | None = (a * d) / (b * c) if (b * c) > 0 else None

        hit_cluster_map = {gene: gene_clusters[gene] for gene in hits}
        hit_guard = gene_cluster_independence_guard(
            hit_cluster_map, max_single_cluster_fraction=max_frac
        )
        hit_exp_frac = (
            sum(1 for gene in hits if gene_sources[gene] == "experimental_pdb") / cand_count
            if cand_count > 0
            else 0.0
        )
        significant_bh = q_val <= alpha
        admitted = significant_bh and candidate_guard["passed"] and hit_guard["passed"]

        domain_rows.append(
            {
                "domain_id": dom,
                "background_count": bg_count,
                "candidate_count": cand_count,
                "expected_count": expected,
                "fold_enrichment": fold_enrichment,
                "odds_ratio": odds_ratio,
                "p_value": p_val,
                "q_bh": q_val,
                "significant_bh": significant_bh,
                "experimental_structure_fraction": hit_exp_frac,
                "hit_cluster_guard": hit_guard,
                "admitted": admitted,
            }
        )

    domain_rows.sort(key=lambda row: (row["q_bh"], row["p_value"], row["domain_id"]))

    sig_ids = [row["domain_id"] for row in domain_rows if row["significant_bh"]]
    admitted_ids = [row["domain_id"] for row in domain_rows if row["admitted"]]
    raw_sig_count = sum(1 for row in domain_rows if row["p_value"] <= alpha)

    bh_summary: BenjaminiHochbergSummary = {
        "family_size": len(domain_rows),
        "fdr_alpha": alpha,
        "raw_significant_count": raw_sig_count,
        "bh_significant_count": len(sig_ids),
        "admitted_significant_count": len(admitted_ids),
        "min_p_value": min(raw_p_values),
        "min_q_bh": min(q_values),
        "significant_domain_ids": sig_ids,
        "admitted_domain_ids": admitted_ids,
    }

    if not candidate_guard["passed"]:
        status = "held_clustered_paralogs"
        enrichment_admitted = False
    elif admitted_ids:
        status = "admitted_independent_enrichment"
        enrichment_admitted = True
    elif sig_ids:
        status = "held_clustered_paralogs"
        enrichment_admitted = False
    else:
        status = "no_significant_enrichment"
        enrichment_admitted = False

    return {
        "scenario_name": scenario_name,
        "status": status,
        "enrichment_admitted": enrichment_admitted,
        "background_gene_count": n_background,
        "candidate_gene_count": n_candidates,
        "experimental_pdb_candidate_fraction": exp_pdb_fraction,
        "cluster_guard": candidate_guard,
        "bh_summary": bh_summary,
        "domain_results": domain_rows,
    }


def _generate_synthetic_regulatory_cohort(
    rng: random.Random,
    *,
    n_genes: int,
    loci_per_gene: int,
    true_signal_weight: float,
    pairing_evidence_level: PairingEvidenceLevel,
) -> list[RegulatoryRecord]:
    gc_bins = ("low_gc", "mid_gc", "high_gc")
    tss_bins = ("promoter_proximal", "enhancer_mid", "distal")
    context_effects: dict[tuple[str, str], float] = {
        ("low_gc", "promoter_proximal"): -0.90,
        ("low_gc", "enhancer_mid"): -0.45,
        ("low_gc", "distal"): -0.20,
        ("mid_gc", "promoter_proximal"): 0.15,
        ("mid_gc", "enhancer_mid"): 0.05,
        ("mid_gc", "distal"): -0.10,
        ("high_gc", "promoter_proximal"): 1.10,
        ("high_gc", "enhancer_mid"): 0.65,
        ("high_gc", "distal"): 0.30,
    }

    rows: list[RegulatoryRecord] = []
    for gene_idx in range(n_genes):
        gene_symbol = f"SYN_GENE_{gene_idx:03d}"
        gene_offset = rng.gauss(0.0, 0.35)
        for locus_offset in range(loci_per_gene):
            gc_bin = gc_bins[(gene_idx + locus_offset) % len(gc_bins)]
            tss_bin = tss_bins[(gene_idx * 2 + locus_offset) % len(tss_bins)]
            context_val = context_effects[(gc_bin, tss_bin)]
            regulatory_signal = gene_offset + rng.gauss(0.0, 0.70)
            observed = context_val + true_signal_weight * regulatory_signal + rng.gauss(0.0, 0.25)
            predicted = (
                context_val
                + (true_signal_weight * regulatory_signal if true_signal_weight > 0.0 else 0.0)
                + rng.gauss(0.0, 0.18 if true_signal_weight > 0.0 else 0.32)
            )
            rows.append(
                {
                    "locus_id": f"{gene_symbol}_L{locus_offset:02d}",
                    "gene_symbol": gene_symbol,
                    "gc_bin": gc_bin,
                    "tss_distance_bin": tss_bin,
                    "predicted_regulatory_effect": round(predicted, 6),
                    "observed_expression_log2fc": round(observed, 6),
                    "pairing_evidence_level": pairing_evidence_level,
                }
            )
    return rows


def _generate_synthetic_structure_background() -> list[GeneStructureAnnotation]:
    domains = (
        "PF00856_SET",
        "PF00628_PHD",
        "PF00096_ZF_C2H2",
        "PF00439_BROMO",
        "PF00385_CHROMO",
        "PF00271_HELICASE",
        "PF00069_KINASE",
        "PF00071_RAS",
        "PF00400_WD40",
        "PF00023_ANK",
        "PF00076_RRM",
        "PF00105_ZF_C4",
    )
    annotations: list[GeneStructureAnnotation] = []

    # 10 independent SET/PHD chromatin-modifier genes (clusters CL_CHROM_00 .. CL_CHROM_09)
    for idx in range(10):
        doms = ["PF00856_SET", "PF00628_PHD"] if idx < 8 else ["PF00856_SET", "PF00439_BROMO"]
        source: StructureSource = "experimental_pdb" if idx < 8 else "alphafold_reference"
        annotations.append(
            {
                "gene_symbol": f"CHROM_GENE_{idx:02d}",
                "paralog_cluster_id": f"CLUSTER_CHROM_{idx:02d}",
                "domain_ids": doms,
                "structure_source": source,
            }
        )

    # 10 tandem zinc-finger paralogs sharing a single locus cluster
    for idx in range(10):
        annotations.append(
            {
                "gene_symbol": f"TANDEM_ZNF_{idx:02d}",
                "paralog_cluster_id": "CLUSTER_TANDEM_ZNF",
                "domain_ids": ["PF00096_ZF_C2H2"],
                "structure_source": "alphafold_reference",
            }
        )

    # 60 independent background genes spanning remaining domains
    for idx in range(60):
        primary_dom = domains[3 + (idx % (len(domains) - 3))]
        secondary_dom = domains[3 + ((idx + 4) % (len(domains) - 3))]
        dom_list = sorted({primary_dom, secondary_dom})
        source = "experimental_pdb" if (idx % 2 == 0) else "alphafold_reference"
        annotations.append(
            {
                "gene_symbol": f"BG_GENE_{idx:02d}",
                "paralog_cluster_id": f"CLUSTER_BG_{idx:02d}",
                "domain_ids": dom_list,
                "structure_source": source,
            }
        )

    return annotations


def run_qualification_suite(
    seed: int = QUALIFICATION_SEED,
    *,
    n_splits: int = DEFAULT_N_SPLITS,
) -> QualificationSuiteReport:
    """Run all offline synthetic T05 regulatory and structure qualification scenarios."""
    rng = random.Random(seed)

    signal_records = _generate_synthetic_regulatory_cohort(
        rng,
        n_genes=30,
        loci_per_gene=4,
        true_signal_weight=1.0,
        pairing_evidence_level="verified_participant",
    )
    confounded_records = _generate_synthetic_regulatory_cohort(
        rng,
        n_genes=30,
        loci_per_gene=4,
        true_signal_weight=0.0,
        pairing_evidence_level="disease_level_only",
    )
    unverified_records = _generate_synthetic_regulatory_cohort(
        rng,
        n_genes=10,
        loci_per_gene=3,
        true_signal_weight=1.0,
        pairing_evidence_level="unverified_label_match",
    )

    reg_signal = evaluate_regulatory_model_vs_matched_null(
        signal_records,
        scenario_name="regulatory_true_signal_beats_matched_null",
        n_splits=n_splits,
    )
    reg_confounded = evaluate_regulatory_model_vs_matched_null(
        confounded_records,
        scenario_name="regulatory_gc_confounded_null_trap",
        n_splits=n_splits,
    )
    reg_unverified = evaluate_regulatory_model_vs_matched_null(
        unverified_records,
        scenario_name="regulatory_unverified_pairing_held",
        n_splits=n_splits,
        reject_unverified_label_match=False,
    )

    background = _generate_synthetic_structure_background()
    independent_candidates = [f"CHROM_GENE_{idx:02d}" for idx in range(8)] + [
        "BG_GENE_00",
        "BG_GENE_01",
    ]
    clustered_candidates = [f"TANDEM_ZNF_{idx:02d}" for idx in range(8)] + [
        "BG_GENE_02",
        "BG_GENE_03",
    ]

    struct_independent = evaluate_structure_domain_enrichment(
        background,
        independent_candidates,
        scenario_name="structure_independent_domain_enrichment",
    )
    struct_clustered = evaluate_structure_domain_enrichment(
        background,
        clustered_candidates,
        scenario_name="structure_clustered_paralog_hold",
    )

    sig_delta_matched = reg_signal["delta_rmse_vs_matched_null"]
    conf_delta_global = reg_confounded["delta_rmse_vs_global_null"]

    checks: dict[str, bool] = {
        "regulatory_signal_beats_matched_null": (
            reg_signal["status"] == "evaluated"
            and reg_signal["leakage_verified_zero"]
            and reg_signal["participant_level_inference_admitted"]
            and sig_delta_matched is not None
            and sig_delta_matched < 0.0
            and reg_signal["adds_value_over_matched_null"]
        ),
        "gc_confounded_null_trap_rejected": (
            reg_confounded["status"] == "evaluated"
            and reg_confounded["leakage_verified_zero"]
            and not reg_confounded["participant_level_inference_admitted"]
            and conf_delta_global is not None
            and conf_delta_global < 0.0
            and not reg_confounded["adds_value_over_matched_null"]
        ),
        "unverified_label_match_held_without_inference": (
            reg_unverified["status"] == "blocked_unverified_pairing"
            and reg_unverified["n_loci_admitted"] == 0
            and reg_unverified["n_held_unverified"] == 30
            and not reg_unverified["participant_level_inference_admitted"]
            and not reg_unverified["adds_value_over_matched_null"]
        ),
        "independent_structure_domain_enrichment_admitted": (
            struct_independent["status"] == "admitted_independent_enrichment"
            and struct_independent["enrichment_admitted"]
            and struct_independent["cluster_guard"]["passed"]
            and struct_independent["bh_summary"]["family_size"] == 12
            and len(struct_independent["domain_results"]) == 12
            and "PF00856_SET" in struct_independent["bh_summary"]["admitted_domain_ids"]
        ),
        "clustered_paralog_enrichment_held": (
            struct_clustered["status"] == "held_clustered_paralogs"
            and not struct_clustered["enrichment_admitted"]
            and not struct_clustered["cluster_guard"]["passed"]
            and struct_clustered["cluster_guard"]["status"] == "held_clustered_paralogs"
            and struct_clustered["bh_summary"]["bh_significant_count"] >= 1
            and struct_clustered["bh_summary"]["admitted_significant_count"] == 0
        ),
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "milestones": ["T05.regulatory_model_eval", "T05.structure_context"],
        "seed": seed,
        "admits_real_cohorts": False,
        "promotes_t05_results": False,
        "all_checks_passed": all(checks.values()),
        "checks": checks,
        "regulatory_scenarios": {
            "regulatory_true_signal_beats_matched_null": reg_signal,
            "regulatory_gc_confounded_null_trap": reg_confounded,
            "regulatory_unverified_pairing_held": reg_unverified,
        },
        "structure_scenarios": {
            "structure_independent_domain_enrichment": struct_independent,
            "structure_clustered_paralog_hold": struct_clustered,
        },
    }


def build_method_spec(*, n_splits: int = DEFAULT_N_SPLITS) -> MethodSpecReport:
    """Return the deterministic method specification for T05 regulatory and structure eval."""
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "milestones": ["T05.regulatory_model_eval", "T05.structure_context"],
        "admits_real_cohorts": False,
        "promotes_t05_results": False,
        "regulatory_governance": {
            "allowed_pairing_evidence_levels": sorted(VALID_PAIRING_EVIDENCE_LEVELS),
            "unverified_label_match_policy": (
                "Fail-closed rejection (FalsePairingError) by default; when explicitly held, "
                "excluded from model evaluation and participant-level inference"
            ),
            "cv_splitter": "deterministic_balanced_grouped_by_gene_kfold",
            "n_splits": n_splits,
            "leakage_guard": "post_split_zero_gene_overlap_assertion",
            "null_baselines": [
                "global_mean_null",
                "context_matched_null:(gc_bin,tss_distance_bin)->gc_bin->global_mean",
            ],
        },
        "structure_governance": {
            "enrichment_test": "exact_one_sided_hypergeometric_upper_tail",
            "multiple_testing_control": "full_family_benjamini_hochberg_fdr_all_domains_exported",
            "paralog_independence_guard": (
                "Block admission as held_clustered_paralogs when dominant cluster count >= 2 "
                "and max_cluster_fraction > max_single_cluster_fraction"
            ),
            "structure_preference": (
                "Track experimental_pdb fraction separately; no toxin modeling or clinical "
                "validation from structural predictions"
            ),
        },
        "decision_thresholds": {
            "min_relative_rmse_improvement_vs_matched_null": MIN_REL_RMSE_IMPROVEMENT,
            "min_r_squared_gain_vs_matched_null": MIN_R2_GAIN,
            "fdr_alpha": DEFAULT_FDR_ALPHA,
            "max_single_cluster_fraction": DEFAULT_MAX_CLUSTER_FRACTION,
        },
    }


def _fmt_metric(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def render_readme(suite: QualificationSuiteReport) -> str:
    """Render an MD013-compliant (<= 80 chars prose) qualification summary README."""
    lines = [
        "# T05 Regulatory Model and Structural Domain Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle qualifies the",
        "T05.regulatory_model_eval matched-null harness and the",
        "T05.structure_context enrichment guard. It does not admit real cohorts",
        "or promote `T05.results`.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Admits real cohorts: {suite['admits_real_cohorts']}.",
        f"- Promotes T05.results: {suite['promotes_t05_results']}.",
        "",
        "## Regulatory model scenarios",
        "",
        "| Scenario | Status | Loci | Genes | RMSE | Delta vs Matched | Adds Value |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for name, reg in suite["regulatory_scenarios"].items():
        lines.append(
            f"| {name} | {reg['status']} | {reg['n_loci_admitted']} "
            f"| {reg['n_genes_admitted']} | {_fmt_metric(reg['rmse'])} "
            f"| {_fmt_metric(reg['delta_rmse_vs_matched_null'])} "
            f"| {reg['adds_value_over_matched_null']} |"
        )
    lines.extend(
        [
            "",
            "## Structural domain scenarios",
            "",
            "| Scenario | Status | Background | Candidates | BH Sig | Admitted | Max Cluster |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for name, struct in suite["structure_scenarios"].items():
        bh = struct["bh_summary"]
        guard = struct["cluster_guard"]
        lines.append(
            f"| {name} | {struct['status']} | {struct['background_gene_count']} "
            f"| {struct['candidate_gene_count']} | {bh['bh_significant_count']} "
            f"| {bh['admitted_significant_count']} | {guard['max_cluster_fraction']:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic regimes verify code behavior only. Unverified label matches",
            "are rejected or held without participant-level inference, and paralog",
            "cluster collapses block structural-domain admission.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
    n_splits: int = DEFAULT_N_SPLITS,
) -> ArtifactReceipt:
    """Write deterministic qualification JSON, method-spec JSON, and README.md."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed, n_splits=n_splits)
    if not suite["all_checks_passed"]:
        raise RuntimeError("One or more T05 regulatory-structure qualification checks failed")
    spec = build_method_spec(n_splits=n_splits)
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "t05-regulatory-structure-qualification.json": (json.dumps(suite, indent=2) + "\n").encode(
            "utf-8"
        ),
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
        "admits_real_cohorts": False,
        "promotes_t05_results": False,
        "all_checks_passed": suite["all_checks_passed"],
        "regulatory_scenarios_evaluated": list(suite["regulatory_scenarios"].keys()),
        "structure_scenarios_evaluated": list(suite["structure_scenarios"].keys()),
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
