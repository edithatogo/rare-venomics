#!/usr/bin/env python3
"""T03 (E4) cross-disease regional transfer, divergence, dosage, and ablation harness.

Scope: offline synthetic qualification implementing T03.01-T03.04 methodological
guards (shared-control dependence blocking, equivalence-margin classification so
nonsignificance is not equivalence, reciprocal dosage symmetry, and matched-null /
ontology ablations). Does not admit external cohorts or promote T03.results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

from t02_dmr_pathway_harness import BHResultSummary, benjamini_hochberg

CALIBRATION_SEED = 20261214
Z_95 = 1.959963984540054


class DiseaseRegionEffect(TypedDict):
    """Validated region-level disease-minus-control contrast."""

    study_id: str
    disease: str
    region_id: str
    effect: float
    se: float
    control_pool_id: str
    is_pooled_parental: bool
    probe_density_bin: str
    ontology_score: float


class ContrastClassification(TypedDict):
    region_id: str
    reference_disease: str
    comparator_disease: str
    reference_effect: float
    comparator_effect: float
    difference: float
    difference_se: float
    diff_ci_low: float
    diff_ci_high: float
    p_difference: float
    classification: Literal[
        "shared_concordant",
        "disease_divergent",
        "unresolved_insufficient_evidence",
    ]


class CrossDiseaseComparisonResult(TypedDict):
    independent_replication_admitted: bool
    independence_reason: str
    shared_control_pools: list[str]
    pooled_parental_studies: list[str]
    equivalence_margin: float
    n_regions: int
    counts: dict[str, int]
    bh_summary: BHResultSummary
    regions: list[ContrastClassification]


class ReciprocalDosageRegion(TypedDict):
    region_id: str
    deletion_effect: float
    deletion_se: float
    duplication_effect: float
    duplication_se: float
    opposite_sign: bool
    sum_effect: float
    sum_se: float
    p_asymmetry: float
    classification: Literal[
        "reciprocal_mirror",
        "same_direction_concordant",
        "asymmetric_dosage",
        "unresolved",
    ]


class ReciprocalDosageSummary(TypedDict):
    n_regions: int
    opposite_sign_count: int
    opposite_sign_fraction: float
    counts: dict[str, int]
    bh_summary: BHResultSummary
    regions: list[ReciprocalDosageRegion]


class AblationArmSummary(TypedDict):
    arm: str
    rmse: float
    r_squared: float
    mean_abs_error: float


class OntologyAblationResult(TypedDict):
    n_regions: int
    n_folds: int
    arms: dict[str, AblationArmSummary]
    delta_rmse_combined_vs_molecular: float
    delta_rmse_combined_vs_ontology: float
    ontology_adds_predictive_value: bool
    negative_transfer_detected: bool


class ScenarioSummary(TypedDict):
    scenario: str
    comparison: CrossDiseaseComparisonResult
    ablation: OntologyAblationResult | None
    reciprocal_dosage: ReciprocalDosageSummary | None


class QualificationReport(TypedDict):
    schema_version: int
    scope: str
    seed: int
    promotes_t03_results: bool
    admits_real_cohorts: bool
    input_digest_sha256: str
    scenarios: list[ScenarioSummary]


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string; got {value!r}")
    return value.strip()


def _require_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite real number; got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return numeric


def _two_sided_normal_p(z_stat: float) -> float:
    return math.erfc(abs(z_stat) / math.sqrt(2.0))


def validate_disease_rows(
    rows: Sequence[Mapping[str, object]],
) -> list[DiseaseRegionEffect]:
    """Validate region-level contrast rows and reject duplicate (study, disease, region)."""
    if not rows:
        raise ValueError("At least one DiseaseRegionEffect row is required")
    clean: list[DiseaseRegionEffect] = []
    seen: set[tuple[str, str, str]] = set()
    for idx, row in enumerate(rows):
        study_id = _require_nonempty_str(row.get("study_id"), f"rows[{idx}].study_id")
        disease = _require_nonempty_str(row.get("disease"), f"rows[{idx}].disease")
        region_id = _require_nonempty_str(row.get("region_id"), f"rows[{idx}].region_id")
        effect = _require_finite_float(row.get("effect"), f"rows[{idx}].effect")
        se = _require_finite_float(row.get("se"), f"rows[{idx}].se")
        if se <= 0.0:
            raise ValueError(f"rows[{idx}].se must be strictly positive; got {se}")
        control_pool_id = _require_nonempty_str(
            row.get("control_pool_id"), f"rows[{idx}].control_pool_id"
        )
        is_pooled = row.get("is_pooled_parental", False)
        if not isinstance(is_pooled, bool):
            raise ValueError(f"rows[{idx}].is_pooled_parental must be a bool")
        density_bin = _require_nonempty_str(
            row.get("probe_density_bin"), f"rows[{idx}].probe_density_bin"
        )
        ont_score = _require_finite_float(row.get("ontology_score"), f"rows[{idx}].ontology_score")
        key = (study_id, disease, region_id)
        if key in seen:
            raise ValueError(f"Duplicate (study_id, disease, region_id) entry: {key}")
        seen.add(key)
        clean.append(
            {
                "study_id": study_id,
                "disease": disease,
                "region_id": region_id,
                "effect": effect,
                "se": se,
                "control_pool_id": control_pool_id,
                "is_pooled_parental": is_pooled,
                "probe_density_bin": density_bin,
                "ontology_score": ont_score,
            }
        )
    return clean


def compare_cross_disease_regions(
    reference_rows: Sequence[Mapping[str, object]],
    comparator_rows: Sequence[Mapping[str, object]],
    *,
    equivalence_margin: float = 0.25,
    min_shared_effect: float = 0.20,
) -> CrossDiseaseComparisonResult:
    """Compare reference versus comparator disease effects with dependence & equivalence guards."""
    if not math.isfinite(equivalence_margin) or equivalence_margin <= 0.0:
        raise ValueError(f"equivalence_margin must be positive; got {equivalence_margin}")
    if not math.isfinite(min_shared_effect) or min_shared_effect <= 0.0:
        raise ValueError(f"min_shared_effect must be positive; got {min_shared_effect}")

    ref_clean = validate_disease_rows(reference_rows)
    cmp_clean = validate_disease_rows(comparator_rows)

    ref_pools = {r["control_pool_id"] for r in ref_clean}
    cmp_pools = {r["control_pool_id"] for r in cmp_clean}
    shared_pools = sorted(ref_pools & cmp_pools)
    pooled_parental = sorted(
        {r["study_id"] for r in (*ref_clean, *cmp_clean) if r["is_pooled_parental"]}
    )

    if pooled_parental:
        admitted = False
        reason = "blocked_pooled_parental_not_independent_replication"
    elif shared_pools:
        admitted = False
        reason = "blocked_shared_control_pool_requires_joint_design"
    else:
        admitted = True
        reason = "independent_control_pools_verified"

    ref_by_region = {r["region_id"]: r for r in ref_clean}
    cmp_by_region = {r["region_id"]: r for r in cmp_clean}
    common_regions = sorted(set(ref_by_region) & set(cmp_by_region))
    if not common_regions:
        raise ValueError("No overlapping regions between reference and comparator tables")

    regions_out: list[ContrastClassification] = []
    pvals: list[float | None] = []
    counts: dict[str, int] = {
        "shared_concordant": 0,
        "disease_divergent": 0,
        "unresolved_insufficient_evidence": 0,
    }

    for region_id in common_regions:
        ref_r = ref_by_region[region_id]
        cmp_r = cmp_by_region[region_id]
        diff = cmp_r["effect"] - ref_r["effect"]
        diff_se = math.hypot(ref_r["se"], cmp_r["se"])
        half = Z_95 * diff_se
        ci_low = diff - half
        ci_high = diff + half
        p_diff = _two_sided_normal_p(diff / diff_se)

        same_sign = (ref_r["effect"] * cmp_r["effect"]) > 0.0
        ref_nonzero = abs(ref_r["effect"]) - Z_95 * ref_r["se"] >= min_shared_effect
        cmp_nonzero = abs(cmp_r["effect"]) - Z_95 * cmp_r["se"] >= min_shared_effect
        diff_within_eq = ci_low >= -equivalence_margin and ci_high <= equivalence_margin
        diff_outside_zero = ci_low > 0.0 or ci_high < 0.0

        if diff_outside_zero and abs(diff) > equivalence_margin:
            label: Literal[
                "shared_concordant",
                "disease_divergent",
                "unresolved_insufficient_evidence",
            ] = "disease_divergent"
        elif same_sign and ref_nonzero and cmp_nonzero and diff_within_eq:
            label = "shared_concordant"
        else:
            label = "unresolved_insufficient_evidence"

        counts[label] += 1
        pvals.append(p_diff)
        regions_out.append(
            {
                "region_id": region_id,
                "reference_disease": ref_r["disease"],
                "comparator_disease": cmp_r["disease"],
                "reference_effect": ref_r["effect"],
                "comparator_effect": cmp_r["effect"],
                "difference": diff,
                "difference_se": diff_se,
                "diff_ci_low": ci_low,
                "diff_ci_high": ci_high,
                "p_difference": p_diff,
                "classification": label,
            }
        )

    bh = benjamini_hochberg(pvals)
    return {
        "independent_replication_admitted": admitted,
        "independence_reason": reason,
        "shared_control_pools": shared_pools,
        "pooled_parental_studies": pooled_parental,
        "equivalence_margin": equivalence_margin,
        "n_regions": len(regions_out),
        "counts": counts,
        "bh_summary": bh,
        "regions": regions_out,
    }


def evaluate_reciprocal_dosage(
    deletion_rows: Sequence[Mapping[str, object]],
    duplication_rows: Sequence[Mapping[str, object]],
    *,
    symmetry_margin: float = 0.25,
    min_effect: float = 0.20,
) -> ReciprocalDosageSummary:
    """Evaluate T03.03 deletion versus duplication opposite-sign mirroring & symmetry."""
    del_clean = validate_disease_rows(deletion_rows)
    dup_clean = validate_disease_rows(duplication_rows)
    del_map = {r["region_id"]: r for r in del_clean}
    dup_map = {r["region_id"]: r for r in dup_clean}
    common = sorted(set(del_map) & set(dup_map))
    if not common:
        raise ValueError("No overlapping regions for reciprocal dosage evaluation")

    regions_out: list[ReciprocalDosageRegion] = []
    pvals: list[float | None] = []
    counts: dict[str, int] = {
        "reciprocal_mirror": 0,
        "same_direction_concordant": 0,
        "asymmetric_dosage": 0,
        "unresolved": 0,
    }
    opp_count = 0

    for region_id in common:
        d_row = del_map[region_id]
        u_row = dup_map[region_id]
        opposite = (d_row["effect"] * u_row["effect"]) < 0.0
        if opposite:
            opp_count += 1
        sum_eff = d_row["effect"] + u_row["effect"]
        sum_se = math.hypot(d_row["se"], u_row["se"])
        p_asym = _two_sided_normal_p(sum_eff / sum_se)
        d_sig = abs(d_row["effect"]) - Z_95 * d_row["se"] >= min_effect
        u_sig = abs(u_row["effect"]) - Z_95 * u_row["se"] >= min_effect
        sum_low = sum_eff - Z_95 * sum_se
        sum_high = sum_eff + Z_95 * sum_se

        if (
            opposite
            and d_sig
            and u_sig
            and sum_low >= -symmetry_margin
            and sum_high <= symmetry_margin
        ):
            cls: Literal[
                "reciprocal_mirror",
                "same_direction_concordant",
                "asymmetric_dosage",
                "unresolved",
            ] = "reciprocal_mirror"
        elif (not opposite) and d_sig and u_sig:
            cls = "same_direction_concordant"
        elif (sum_low > symmetry_margin or sum_high < -symmetry_margin) and (d_sig or u_sig):
            cls = "asymmetric_dosage"
        else:
            cls = "unresolved"

        counts[cls] += 1
        pvals.append(p_asym)
        regions_out.append(
            {
                "region_id": region_id,
                "deletion_effect": d_row["effect"],
                "deletion_se": d_row["se"],
                "duplication_effect": u_row["effect"],
                "duplication_se": u_row["se"],
                "opposite_sign": opposite,
                "sum_effect": sum_eff,
                "sum_se": sum_se,
                "p_asymmetry": p_asym,
                "classification": cls,
            }
        )

    return {
        "n_regions": len(regions_out),
        "opposite_sign_count": opp_count,
        "opposite_sign_fraction": opp_count / len(regions_out),
        "counts": counts,
        "bh_summary": benjamini_hochberg(pvals),
        "regions": regions_out,
    }


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    n = len(rhs)
    aug = [row[:] + [val] for row, val in zip(matrix, rhs, strict=True)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        diag = aug[col][col]
        if abs(diag) < 1e-12:
            raise ValueError("Singular normal equations matrix")
        for c in range(col, n + 1):
            aug[col][c] /= diag
        for r in range(n):
            if r != col:
                factor = aug[r][col]
                for c in range(col, n + 1):
                    aug[r][c] -= factor * aug[col][c]
    return [aug[i][n] for i in range(n)]


def _fit_predict_ridge(
    x_train: Sequence[Sequence[float]],
    y_train: Sequence[float],
    x_test: Sequence[Sequence[float]],
    *,
    ridge_alpha: float = 1e-2,
) -> list[float]:
    if not x_train[0]:
        mean_y = sum(y_train) / len(y_train)
        return [mean_y for _ in x_test]
    p = len(x_train[0]) + 1
    xtx = [[0.0] * p for _ in range(p)]
    xty = [0.0] * p
    for row, target in zip(x_train, y_train, strict=True):
        vec = [1.0, *row]
        for i in range(p):
            xty[i] += vec[i] * target
            for j in range(p):
                xtx[i][j] += vec[i] * vec[j]
    for i in range(1, p):
        xtx[i][i] += ridge_alpha
    beta = _solve_linear_system(xtx, xty)
    return [beta[0] + sum(b * v for b, v in zip(beta[1:], row, strict=True)) for row in x_test]


def run_ontology_ablation(
    reference_rows: Sequence[Mapping[str, object]],
    comparator_rows: Sequence[Mapping[str, object]],
    *,
    n_folds: int = 5,
    ridge_alpha: float = 1e-2,
) -> OntologyAblationResult:
    """Evaluate molecular-only, ontology-only, and combined transfer on identical region folds."""
    if n_folds < 2:
        raise ValueError(f"n_folds must be >= 2; got {n_folds}")
    ref_clean = validate_disease_rows(reference_rows)
    cmp_clean = validate_disease_rows(comparator_rows)
    ref_map = {r["region_id"]: r for r in ref_clean}
    cmp_map = {r["region_id"]: r for r in cmp_clean}
    common = sorted(set(ref_map) & set(cmp_map))
    if len(common) < n_folds:
        raise ValueError(f"Need at least {n_folds} overlapping regions; got {len(common)}")

    y_all = [cmp_map[rid]["effect"] for rid in common]
    mol_x = [[ref_map[rid]["effect"]] for rid in common]
    ont_x = [[ref_map[rid]["ontology_score"]] for rid in common]
    comb_x = [[ref_map[rid]["effect"], ref_map[rid]["ontology_score"]] for rid in common]
    null_x: list[list[float]] = [[] for _ in common]

    arm_features: dict[str, list[list[float]]] = {
        "null_mean": null_x,
        "molecular_only": mol_x,
        "ontology_only": ont_x,
        "combined": comb_x,
    }
    oof: dict[str, list[float]] = {arm: [0.0] * len(common) for arm in arm_features}

    for fold in range(n_folds):
        test_idx = [i for i in range(len(common)) if i % n_folds == fold]
        train_idx = [i for i in range(len(common)) if i % n_folds != fold]
        y_train = [y_all[i] for i in train_idx]
        for arm, feats in arm_features.items():
            preds = _fit_predict_ridge(
                [feats[i] for i in train_idx],
                y_train,
                [feats[i] for i in test_idx],
                ridge_alpha=ridge_alpha,
            )
            for idx, pred in zip(test_idx, preds, strict=True):
                oof[arm][idx] = pred

    mean_y = sum(y_all) / len(y_all)
    ss_tot = sum((y - mean_y) ** 2 for y in y_all)
    arms_summary: dict[str, AblationArmSummary] = {}
    for arm, preds in oof.items():
        sse = sum((y - p) ** 2 for y, p in zip(y_all, preds, strict=True))
        mse = sse / len(y_all)
        mae = sum(abs(y - p) for y, p in zip(y_all, preds, strict=True)) / len(y_all)
        r2 = 1.0 - (sse / ss_tot) if ss_tot > 0.0 else 0.0
        arms_summary[arm] = {
            "arm": arm,
            "rmse": math.sqrt(mse),
            "r_squared": r2,
            "mean_abs_error": mae,
        }

    d_mol = arms_summary["combined"]["rmse"] - arms_summary["molecular_only"]["rmse"]
    d_ont = arms_summary["combined"]["rmse"] - arms_summary["ontology_only"]["rmse"]
    adds_value = d_mol < -1e-3 and d_ont < -1e-3
    neg_transfer = d_mol > 1e-3
    return {
        "n_regions": len(common),
        "n_folds": n_folds,
        "arms": arms_summary,
        "delta_rmse_combined_vs_molecular": d_mol,
        "delta_rmse_combined_vs_ontology": d_ont,
        "ontology_adds_predictive_value": adds_value,
        "negative_transfer_detected": neg_transfer,
    }


def _build_synthetic_scenarios(
    seed: int,
) -> list[tuple[str, list[DiseaseRegionEffect], list[DiseaseRegionEffect], bool]]:
    rng = random.Random(seed)
    n_reg = 25

    def make_pair(
        ref_study: str,
        ref_dis: str,
        ref_pool: str,
        cmp_study: str,
        cmp_dis: str,
        cmp_pool: str,
        mode: str,
        *,
        pooled_parental: bool = False,
    ) -> tuple[list[DiseaseRegionEffect], list[DiseaseRegionEffect]]:
        ref_rows: list[DiseaseRegionEffect] = []
        cmp_rows: list[DiseaseRegionEffect] = []
        for idx in range(1, n_reg + 1):
            rid = f"chr1_bin_{idx:03d}"
            base = round(rng.uniform(0.45, 1.10) * (1.0 if idx % 2 == 0 else -1.0), 5)
            ont = round(rng.uniform(-1.0, 1.0), 5)
            if mode == "shared":
                cmp_eff = round(base + 0.04 * ont + rng.gauss(0.0, 0.03), 5)
            elif mode == "divergent":
                cmp_eff = round(-0.9 * base + 0.75 * ont + rng.gauss(0.0, 0.05), 5)
            else:
                cmp_eff = round(-base + rng.gauss(0.0, 0.03), 5)
            ref_rows.append(
                {
                    "study_id": ref_study,
                    "disease": ref_dis,
                    "region_id": rid,
                    "effect": base,
                    "se": 0.06,
                    "control_pool_id": ref_pool,
                    "is_pooled_parental": False,
                    "probe_density_bin": "medium" if idx % 2 == 0 else "high",
                    "ontology_score": ont,
                }
            )
            cmp_rows.append(
                {
                    "study_id": cmp_study,
                    "disease": cmp_dis,
                    "region_id": rid,
                    "effect": cmp_eff,
                    "se": 0.06,
                    "control_pool_id": cmp_pool,
                    "is_pooled_parental": pooled_parental,
                    "probe_density_bin": "medium" if idx % 2 == 0 else "high",
                    "ontology_score": ont,
                }
            )
        return ref_rows, cmp_rows

    s1_r, s1_c = make_pair("SYN_KAB", "Kabuki", "pool_k", "SYN_SOT", "Sotos", "pool_s", "shared")
    s2_r, s2_c = make_pair(
        "SYN_SOT", "Sotos", "pool_s", "SYN_WEA", "Weaver", "pool_w", "divergent"
    )
    s3_r, s3_c = make_pair(
        "SYN_DEL", "7q11_del", "pool_d", "SYN_DUP", "7q11_dup", "pool_u", "reciprocal"
    )
    s4_r, s4_c = make_pair(
        "SYN_SOT_SH", "Sotos", "shared_ctrl_1", "SYN_WEA_SH", "Weaver", "shared_ctrl_1", "shared"
    )
    return [
        ("kabuki_sotos_shared", s1_r, s1_c, False),
        ("sotos_weaver_divergent_ontology_gain", s2_r, s2_c, False),
        ("reciprocal_dosage_mirror", s3_r, s3_c, True),
        ("shared_control_dependence_blocked", s4_r, s4_c, False),
    ]


def run_qualification_suite(seed: int = CALIBRATION_SEED) -> QualificationReport:
    """Execute all four T03 synthetic scenarios deterministically."""
    raw = _build_synthetic_scenarios(seed)
    digest = hashlib.sha256(json.dumps(raw, sort_keys=True).encode("utf-8")).hexdigest()
    scenarios: list[ScenarioSummary] = []
    for name, ref_rows, cmp_rows, is_dosage in raw:
        comparison = compare_cross_disease_regions(ref_rows, cmp_rows)
        ablation = (
            run_ontology_ablation(ref_rows, cmp_rows)
            if comparison["independent_replication_admitted"]
            else None
        )
        dosage = evaluate_reciprocal_dosage(ref_rows, cmp_rows) if is_dosage else None
        scenarios.append(
            {
                "scenario": name,
                "comparison": comparison,
                "ablation": ablation,
                "reciprocal_dosage": dosage,
            }
        )
    return {
        "schema_version": 1,
        "scope": "T03 (E4) offline synthetic cross-disease qualification",
        "seed": seed,
        "promotes_t03_results": False,
        "admits_real_cohorts": False,
        "input_digest_sha256": digest,
        "scenarios": scenarios,
    }


def render_readme(report: QualificationReport) -> str:
    """Render an MD013-compliant summary README for T03 qualification outputs."""
    lines = [
        "# T03 Cross-Disease Inference Qualification",
        "",
        "Scope: Offline synthetic qualification only (T03.01-T03.04).",
        "Does not admit external cohorts or promote T03.results.",
        f"Seed: {report['seed']}.",
        f"Input SHA-256: `{report['input_digest_sha256']}`.",
        "",
        "## Synthetic Scenario Summary",
        "",
        "| Scenario | Independent | Shared | Divergent | Unresolved | Ont Gain |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]
    for item in report["scenarios"]:
        cmp = item["comparison"]
        cnt = cmp["counts"]
        ont_gain = (
            str(item["ablation"]["ontology_adds_predictive_value"])
            if item["ablation"] is not None
            else "blocked"
        )
        lines.append(
            f"| {item['scenario']} | {cmp['independent_replication_admitted']} "
            f"| {cnt['shared_concordant']} | {cnt['disease_divergent']} "
            f"| {cnt['unresolved_insufficient_evidence']} | {ont_gain} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True, help="Fresh output directory")
    parser.add_argument("--seed", type=int, default=CALIBRATION_SEED, help="Deterministic RNG seed")
    args = parser.parse_args(argv)

    if args.out_dir.exists() or args.out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {args.out_dir}")

    report = run_qualification_suite(seed=args.seed)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "cross-disease-qualification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    spec = {
        "schema_version": 1,
        "scope": "T03 (E4) cross-disease transfer, equivalence, dosage, and ablation qualification",
        "nonsignificance_is_equivalence": False,
        "shared_control_independent_replication_allowed": False,
        "pooled_parental_independent_replication_allowed": False,
        "promotes_t03_results": False,
    }
    (args.out_dir / "method-spec.json").write_text(
        json.dumps(spec, indent=2) + "\n", encoding="utf-8"
    )
    (args.out_dir / "README.md").write_text(render_readme(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(args.out_dir),
                "status": "qualification_complete",
                "scenarios": len(report["scenarios"]),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
