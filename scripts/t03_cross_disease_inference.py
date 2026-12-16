#!/usr/bin/env python3
"""T03 (E4) cross-disease transfer, equivalence, reciprocal dosage, and ontology ablation harness.

Scope: offline synthetic qualification implementing T03.01-T03.04 methodological guards
(Wald contrast with margin interval support and full-family BH prior to classification,
shared-control and pooled-parental dependence blocking, locked-family missing-region
retention, reciprocal deletion/duplication mirror testing, and ontology-prior ridge
ablation). Does not admit real external cohorts or promote T03.results.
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
    """Validated disease-level regional summary estimate."""

    study_id: str
    disease: str
    region_id: str
    effect: float
    se: float
    control_pool_id: str
    is_pooled_parental: bool
    probe_density_bin: str
    ontology_score: float


ContrastLabel = Literal[
    "shared_concordant",
    "disease_divergent",
    "unresolved_insufficient_evidence",
    "held_dependence_blocked",
    "held_unmatched_region",
]


class ContrastClassification(TypedDict):
    region_id: str
    reference_disease: str | None
    comparator_disease: str | None
    reference_effect: float | None
    comparator_effect: float | None
    difference: float | None
    difference_se: float | None
    diff_ci_low: float | None
    diff_ci_high: float | None
    p_difference: float | None
    q_bh: float | None
    p_shared: float | None
    q_bh_shared: float | None
    classification: ContrastLabel


class CrossDiseaseComparisonResult(TypedDict):
    independent_replication_admitted: bool
    independence_reason: str
    shared_control_pools: list[str]
    pooled_parental_studies: list[str]
    equivalence_margin: float
    bh_alpha: float
    n_regions: int
    counts: dict[str, int]
    bh_summary: BHResultSummary
    bh_shared_summary: BHResultSummary
    regions: list[ContrastClassification]


DosageLabel = Literal[
    "reciprocal_mirror",
    "same_direction_concordant",
    "asymmetric_dosage",
    "unresolved",
    "held_dependence_blocked",
    "held_unmatched_region",
]


class ReciprocalDosageRegion(TypedDict):
    region_id: str
    deletion_effect: float | None
    deletion_se: float | None
    duplication_effect: float | None
    duplication_se: float | None
    opposite_sign: bool | None
    sum_effect: float | None
    sum_se: float | None
    p_asymmetry: float | None
    q_bh: float | None
    p_mirror: float | None
    q_bh_mirror: float | None
    p_same_direction: float | None
    q_bh_same_direction: float | None
    classification: DosageLabel


class ReciprocalDosageSummary(TypedDict):
    independent_replication_admitted: bool
    independence_reason: str
    shared_control_pools: list[str]
    pooled_parental_studies: list[str]
    n_regions: int
    tested_regions: int
    opposite_sign_count: int
    opposite_sign_fraction: float | None
    bh_alpha: float
    counts: dict[str, int]
    bh_summary: BHResultSummary
    bh_mirror_summary: BHResultSummary
    bh_same_direction_summary: BHResultSummary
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
    delta_rmse_combined_vs_matched_null: float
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
        raise ValueError(f"{label} must be a finite float; got {value!r}")
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f"{label} must be finite; got {value!r}")
    return num


def _upper_tail_normal_p(z_stat: float) -> float:
    """Upper-tail standard normal probability P(Z >= z_stat)."""
    return min(1.0, max(1e-300, 0.5 * math.erfc(z_stat / math.sqrt(2.0))))


def _two_sided_margin_p(estimate: float, se: float, margin: float) -> float:
    """Two-sided p-value for H0: |theta| <= margin matching the 95% CI boundary."""
    excess_z = (abs(estimate) - margin) / se
    return min(1.0, max(1e-300, math.erfc(excess_z / math.sqrt(2.0))))


def validate_disease_rows(
    rows: Sequence[Mapping[str, object]],
) -> list[DiseaseRegionEffect]:
    """Validate regional summary rows for T03 cross-disease comparison."""
    if not rows:
        raise ValueError("Disease regional table must be non-empty")
    clean: list[DiseaseRegionEffect] = []
    seen: set[tuple[str, str, str]] = set()
    for idx, row in enumerate(rows):
        study_id = _require_nonempty_str(row.get("study_id"), f"rows[{idx}].study_id")
        disease = _require_nonempty_str(row.get("disease"), f"rows[{idx}].disease")
        region_id = _require_nonempty_str(row.get("region_id"), f"rows[{idx}].region_id")
        key = (study_id, disease, region_id)
        if key in seen:
            raise ValueError(f"Duplicate (study_id, disease, region_id): {key}")
        seen.add(key)

        effect = _require_finite_float(row.get("effect"), f"rows[{idx}].effect")
        se = _require_finite_float(row.get("se"), f"rows[{idx}].se")
        if se <= 0.0:
            raise ValueError(f"rows[{idx}].se must be > 0; got {se}")
        control_pool = _require_nonempty_str(
            row.get("control_pool_id"), f"rows[{idx}].control_pool_id"
        )
        pooled_parental = row.get("is_pooled_parental")
        if not isinstance(pooled_parental, bool):
            raise ValueError(
                f"rows[{idx}].is_pooled_parental must be bool; got {pooled_parental!r}"
            )
        density_bin = _require_nonempty_str(
            row.get("probe_density_bin"), f"rows[{idx}].probe_density_bin"
        )
        ont_score = _require_finite_float(row.get("ontology_score"), f"rows[{idx}].ontology_score")
        clean.append(
            {
                "study_id": study_id,
                "disease": disease,
                "region_id": region_id,
                "effect": effect,
                "se": se,
                "control_pool_id": control_pool,
                "is_pooled_parental": pooled_parental,
                "probe_density_bin": density_bin,
                "ontology_score": ont_score,
            }
        )
    return clean


def _unique_region_map(
    rows: Sequence[DiseaseRegionEffect],
    label: str,
) -> dict[str, DiseaseRegionEffect]:
    """Require one unambiguous estimate per region_id within a single contrast arm."""
    mapping: dict[str, DiseaseRegionEffect] = {}
    for row in rows:
        rid = row["region_id"]
        if rid in mapping:
            raise ValueError(f"Ambiguous duplicate region_id in {label}: {rid}")
        mapping[rid] = row
    return mapping


def _independence_status(
    reference_rows: Sequence[DiseaseRegionEffect],
    comparator_rows: Sequence[DiseaseRegionEffect],
) -> tuple[bool, str, list[str], list[str]]:
    """Apply the same source-dependence guard to all contrast and transfer consumers."""
    shared_pools = sorted(
        {r["control_pool_id"] for r in reference_rows}
        & {r["control_pool_id"] for r in comparator_rows}
    )
    pooled_parental = sorted(
        {r["study_id"] for r in (*reference_rows, *comparator_rows) if r["is_pooled_parental"]}
    )
    if pooled_parental:
        reason = "blocked_pooled_parental_not_independent_replication"
    elif shared_pools:
        reason = "blocked_shared_control_pool_requires_joint_design"
    else:
        reason = "independent_control_pools_verified"
    return not (pooled_parental or shared_pools), reason, shared_pools, pooled_parental


def compare_cross_disease_regions(
    reference_rows: Sequence[Mapping[str, object]],
    comparator_rows: Sequence[Mapping[str, object]],
    *,
    equivalence_margin: float = 0.25,
    min_shared_effect: float = 0.20,
    bh_alpha: float = 0.05,
) -> CrossDiseaseComparisonResult:
    """Compare reference vs comparator disease effects with dependence, margin, and BH guards."""
    if not math.isfinite(equivalence_margin) or equivalence_margin <= 0.0:
        raise ValueError(f"equivalence_margin must be positive; got {equivalence_margin}")
    if not math.isfinite(min_shared_effect) or min_shared_effect <= 0.0:
        raise ValueError(f"min_shared_effect must be positive; got {min_shared_effect}")
    if not math.isfinite(bh_alpha) or bh_alpha <= 0.0 or bh_alpha > 1.0:
        raise ValueError(f"bh_alpha must be in (0, 1]; got {bh_alpha}")

    ref_clean = validate_disease_rows(reference_rows)
    cmp_clean = validate_disease_rows(comparator_rows)
    ref_by_region = _unique_region_map(ref_clean, "reference_rows")
    cmp_by_region = _unique_region_map(cmp_clean, "comparator_rows")

    all_regions = sorted(set(ref_by_region) | set(cmp_by_region))
    overlap = set(ref_by_region) & set(cmp_by_region)
    if not overlap:
        raise ValueError("No overlapping regions between reference and comparator tables")

    admitted, reason, shared_pools, pooled_parental = _independence_status(ref_clean, cmp_clean)

    counts: dict[str, int] = {
        "shared_concordant": 0,
        "disease_divergent": 0,
        "unresolved_insufficient_evidence": 0,
        "held_dependence_blocked": 0,
        "held_unmatched_region": 0,
    }

    p_div_family: list[float | None] = []
    p_shared_family: list[float | None] = []
    staged: list[dict[str, object]] = []

    for region_id in all_regions:
        ref_r: DiseaseRegionEffect | None = ref_by_region.get(region_id)
        cmp_r: DiseaseRegionEffect | None = cmp_by_region.get(region_id)
        if not admitted:
            p_div_family.append(None)
            p_shared_family.append(None)
            staged.append({"region_id": region_id, "ref": ref_r, "cmp": cmp_r, "held": "dep"})
            continue
        if ref_r is None or cmp_r is None:
            p_div_family.append(None)
            p_shared_family.append(None)
            staged.append({"region_id": region_id, "ref": ref_r, "cmp": cmp_r, "held": "unmatched"})
            continue

        diff = cmp_r["effect"] - ref_r["effect"]
        diff_se = math.hypot(ref_r["se"], cmp_r["se"])
        half = Z_95 * diff_se
        ci_low = diff - half
        ci_high = diff + half
        p_div = _two_sided_margin_p(diff, diff_se, equivalence_margin)

        same_sign = (ref_r["effect"] * cmp_r["effect"]) > 0.0
        p_tost = max(
            _upper_tail_normal_p((equivalence_margin - diff) / diff_se),
            _upper_tail_normal_p((diff + equivalence_margin) / diff_se),
        )
        p_ref_arm = _upper_tail_normal_p((abs(ref_r["effect"]) - min_shared_effect) / ref_r["se"])
        p_cmp_arm = _upper_tail_normal_p((abs(cmp_r["effect"]) - min_shared_effect) / cmp_r["se"])
        p_shared = min(1.0, 2.0 * max(p_tost, p_ref_arm, p_cmp_arm)) if same_sign else 1.0

        p_div_family.append(p_div)
        p_shared_family.append(p_shared)
        staged.append(
            {
                "region_id": region_id,
                "ref": ref_r,
                "cmp": cmp_r,
                "held": None,
                "diff": diff,
                "diff_se": diff_se,
                "ci_low": ci_low,
                "ci_high": ci_high,
                "p_div": p_div,
                "p_shared": p_shared,
                "same_sign": same_sign,
            }
        )

    bh_div = benjamini_hochberg(p_div_family)
    bh_shared = benjamini_hochberg(p_shared_family)

    regions_out: list[ContrastClassification] = []
    for idx, item in enumerate(staged):
        region_id: str = str(item["region_id"])
        ref_r: DiseaseRegionEffect | None = item["ref"]  # type: ignore[assignment]
        cmp_r: DiseaseRegionEffect | None = item["cmp"]  # type: ignore[assignment]
        held: str = str(item["held"])
        ref_dis: str | None = ref_r["disease"] if ref_r is not None else None
        cmp_dis: str | None = cmp_r["disease"] if cmp_r is not None else None
        ref_eff: float | None = float(ref_r["effect"]) if ref_r is not None else None
        cmp_eff: float | None = float(cmp_r["effect"]) if cmp_r is not None else None

        if held == "dep":
            label: ContrastLabel = "held_dependence_blocked"
            counts[label] += 1
            regions_out.append(
                {
                    "region_id": region_id,
                    "reference_disease": ref_dis,
                    "comparator_disease": cmp_dis,
                    "reference_effect": ref_eff,
                    "comparator_effect": cmp_eff,
                    "difference": None,
                    "difference_se": None,
                    "diff_ci_low": None,
                    "diff_ci_high": None,
                    "p_difference": None,
                    "q_bh": None,
                    "p_shared": None,
                    "q_bh_shared": None,
                    "classification": label,
                }
            )
            continue

        if held == "unmatched":
            label = "held_unmatched_region"
            counts[label] += 1
            regions_out.append(
                {
                    "region_id": region_id,
                    "reference_disease": ref_dis,
                    "comparator_disease": cmp_dis,
                    "reference_effect": ref_eff,
                    "comparator_effect": cmp_eff,
                    "difference": None,
                    "difference_se": None,
                    "diff_ci_low": None,
                    "diff_ci_high": None,
                    "p_difference": None,
                    "q_bh": None,
                    "p_shared": None,
                    "q_bh_shared": None,
                    "classification": label,
                }
            )
            continue

        diff = float(item["diff"])  # type: ignore[arg-type]
        diff_se = float(item["diff_se"])  # type: ignore[arg-type]
        ci_low = float(item["ci_low"])  # type: ignore[arg-type]
        ci_high = float(item["ci_high"])  # type: ignore[arg-type]
        p_div = float(item["p_div"])  # type: ignore[arg-type]
        p_sh = float(item["p_shared"])  # type: ignore[arg-type]
        q_div = bh_div["results"][idx]["q_bh"]
        q_sh = bh_shared["results"][idx]["q_bh"]

        ci_beyond_margin = ci_low > equivalence_margin or ci_high < -equivalence_margin
        ci_within_margin = ci_low >= -equivalence_margin and ci_high <= equivalence_margin

        if ci_beyond_margin and q_div is not None and q_div <= bh_alpha:
            label = "disease_divergent"
        elif ci_within_margin and q_sh is not None and q_sh <= bh_alpha:
            label = "shared_concordant"
        else:
            label = "unresolved_insufficient_evidence"

        counts[label] += 1
        regions_out.append(
            {
                "region_id": region_id,
                "reference_disease": ref_dis,
                "comparator_disease": cmp_dis,
                "reference_effect": ref_eff,
                "comparator_effect": cmp_eff,
                "difference": diff,
                "difference_se": diff_se,
                "diff_ci_low": ci_low,
                "diff_ci_high": ci_high,
                "p_difference": p_div,
                "q_bh": q_div,
                "p_shared": p_sh,
                "q_bh_shared": q_sh,
                "classification": label,
            }
        )

    return {
        "independent_replication_admitted": admitted,
        "independence_reason": reason,
        "shared_control_pools": shared_pools,
        "pooled_parental_studies": pooled_parental,
        "equivalence_margin": equivalence_margin,
        "bh_alpha": bh_alpha,
        "n_regions": len(regions_out),
        "counts": counts,
        "bh_summary": bh_div,
        "bh_shared_summary": bh_shared,
        "regions": regions_out,
    }


def evaluate_reciprocal_dosage(
    deletion_rows: Sequence[Mapping[str, object]],
    duplication_rows: Sequence[Mapping[str, object]],
    *,
    symmetry_margin: float = 0.25,
    min_effect: float = 0.20,
    bh_alpha: float = 0.05,
) -> ReciprocalDosageSummary:
    """Evaluate T03.03 deletion vs duplication mirroring with full-family BH control."""
    if not math.isfinite(bh_alpha) or bh_alpha <= 0.0 or bh_alpha > 1.0:
        raise ValueError(f"bh_alpha must be in (0, 1]; got {bh_alpha}")
    del_clean = validate_disease_rows(deletion_rows)
    dup_clean = validate_disease_rows(duplication_rows)
    del_map = _unique_region_map(del_clean, "deletion_rows")
    dup_map = _unique_region_map(dup_clean, "duplication_rows")

    all_regions = sorted(set(del_map) | set(dup_map))
    if not (set(del_map) & set(dup_map)):
        raise ValueError("No overlapping regions for reciprocal dosage evaluation")

    admitted, reason, shared_pools, pooled_parental = _independence_status(del_clean, dup_clean)
    p_asym_family: list[float | None] = []
    p_mirror_family: list[float | None] = []
    p_same_family: list[float | None] = []
    staged: list[dict[str, object]] = []
    opp_count = 0
    tested_count = 0

    for region_id in all_regions:
        d_row = del_map.get(region_id)
        u_row = dup_map.get(region_id)
        if not admitted or d_row is None or u_row is None:
            p_asym_family.append(None)
            p_mirror_family.append(None)
            p_same_family.append(None)
            staged.append({"region_id": region_id, "d_row": d_row, "u_row": u_row, "held": True})
            continue

        tested_count += 1
        opposite = (d_row["effect"] * u_row["effect"]) < 0.0
        if opposite:
            opp_count += 1
        sum_eff = d_row["effect"] + u_row["effect"]
        sum_se = math.hypot(d_row["se"], u_row["se"])
        sum_low = sum_eff - Z_95 * sum_se
        sum_high = sum_eff + Z_95 * sum_se

        p_asym = _two_sided_margin_p(sum_eff, sum_se, symmetry_margin)
        p_d = _upper_tail_normal_p((abs(d_row["effect"]) - min_effect) / d_row["se"])
        p_u = _upper_tail_normal_p((abs(u_row["effect"]) - min_effect) / u_row["se"])
        p_sym = max(
            _upper_tail_normal_p((symmetry_margin - sum_eff) / sum_se),
            _upper_tail_normal_p((sum_eff + symmetry_margin) / sum_se),
        )
        p_mirror = min(1.0, 2.0 * max(p_d, p_u, p_sym)) if opposite else 1.0
        p_same = min(1.0, 2.0 * max(p_d, p_u)) if not opposite else 1.0

        p_asym_family.append(p_asym)
        p_mirror_family.append(p_mirror)
        p_same_family.append(p_same)
        staged.append(
            {
                "region_id": region_id,
                "d_row": d_row,
                "u_row": u_row,
                "held": False,
                "opposite": opposite,
                "sum_eff": sum_eff,
                "sum_se": sum_se,
                "sum_low": sum_low,
                "sum_high": sum_high,
                "p_asym": p_asym,
                "p_mirror": p_mirror,
                "p_same": p_same,
                "d_sig": abs(d_row["effect"]) - Z_95 * d_row["se"] >= min_effect,
                "u_sig": abs(u_row["effect"]) - Z_95 * u_row["se"] >= min_effect,
            }
        )

    bh_asym = benjamini_hochberg(p_asym_family)
    bh_mirror = benjamini_hochberg(p_mirror_family)
    bh_same = benjamini_hochberg(p_same_family)

    counts: dict[str, int] = {
        "reciprocal_mirror": 0,
        "same_direction_concordant": 0,
        "asymmetric_dosage": 0,
        "unresolved": 0,
        "held_dependence_blocked": 0,
        "held_unmatched_region": 0,
    }
    regions_out: list[ReciprocalDosageRegion] = []

    for idx, item in enumerate(staged):
        region_id: str = str(item["region_id"])
        d_row: DiseaseRegionEffect | None = item["d_row"]  # type: ignore[assignment]
        u_row: DiseaseRegionEffect | None = item["u_row"]  # type: ignore[assignment]
        if item["held"]:
            cls: DosageLabel = (
                "held_dependence_blocked" if not admitted else "held_unmatched_region"
            )
            counts[cls] += 1
            regions_out.append(
                {
                    "region_id": region_id,
                    "deletion_effect": float(d_row["effect"]) if d_row is not None else None,
                    "deletion_se": float(d_row["se"]) if d_row is not None else None,
                    "duplication_effect": (float(u_row["effect"]) if u_row is not None else None),
                    "duplication_se": float(u_row["se"]) if u_row is not None else None,
                    "opposite_sign": None,
                    "sum_effect": None,
                    "sum_se": None,
                    "p_asymmetry": None,
                    "q_bh": None,
                    "p_mirror": None,
                    "q_bh_mirror": None,
                    "p_same_direction": None,
                    "q_bh_same_direction": None,
                    "classification": cls,
                }
            )
            continue

        assert d_row is not None and u_row is not None
        opposite = bool(item["opposite"])
        sum_eff = float(item["sum_eff"])  # type: ignore[arg-type]
        sum_se = float(item["sum_se"])  # type: ignore[arg-type]
        sum_low = float(item["sum_low"])  # type: ignore[arg-type]
        sum_high = float(item["sum_high"])  # type: ignore[arg-type]
        p_asym = float(item["p_asym"])  # type: ignore[arg-type]
        p_mir = float(item["p_mirror"])  # type: ignore[arg-type]
        p_sam = float(item["p_same"])  # type: ignore[arg-type]
        d_sig = bool(item["d_sig"])
        u_sig = bool(item["u_sig"])

        q_asym = bh_asym["results"][idx]["q_bh"]
        q_mir = bh_mirror["results"][idx]["q_bh"]
        q_sam = bh_same["results"][idx]["q_bh"]

        if (
            opposite
            and d_sig
            and u_sig
            and sum_low >= -symmetry_margin
            and sum_high <= symmetry_margin
            and q_mir is not None
            and q_mir <= bh_alpha
        ):
            cls = "reciprocal_mirror"
        elif (not opposite) and d_sig and u_sig and q_sam is not None and q_sam <= bh_alpha:
            cls = "same_direction_concordant"
        elif (
            (sum_low > symmetry_margin or sum_high < -symmetry_margin)
            and (d_sig or u_sig)
            and q_asym is not None
            and q_asym <= bh_alpha
        ):
            cls = "asymmetric_dosage"
        else:
            cls = "unresolved"

        counts[cls] += 1
        regions_out.append(
            {
                "region_id": region_id,
                "deletion_effect": float(d_row["effect"]),
                "deletion_se": float(d_row["se"]),
                "duplication_effect": float(u_row["effect"]),
                "duplication_se": float(u_row["se"]),
                "opposite_sign": opposite,
                "sum_effect": sum_eff,
                "sum_se": sum_se,
                "p_asymmetry": p_asym,
                "q_bh": q_asym,
                "p_mirror": p_mir,
                "q_bh_mirror": q_mir,
                "p_same_direction": p_sam,
                "q_bh_same_direction": q_sam,
                "classification": cls,
            }
        )

    return {
        "independent_replication_admitted": admitted,
        "independence_reason": reason,
        "shared_control_pools": shared_pools,
        "pooled_parental_studies": pooled_parental,
        "n_regions": len(regions_out),
        "tested_regions": tested_count,
        "opposite_sign_count": opp_count,
        "opposite_sign_fraction": opp_count / tested_count if tested_count else None,
        "bh_alpha": bh_alpha,
        "counts": counts,
        "bh_summary": bh_asym,
        "bh_mirror_summary": bh_mirror,
        "bh_same_direction_summary": bh_same,
        "regions": regions_out,
    }


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        diag = aug[col][col]
        if abs(diag) < 1e-12:
            raise ValueError("Singular design matrix in ridge regression")
        for j in range(col, n + 1):
            aug[col][j] /= diag
        for r in range(n):
            if r != col:
                factor = aug[r][col]
                for j in range(col, n + 1):
                    aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def _fit_predict_ridge(
    x_train: Sequence[Sequence[float]],
    y_train: Sequence[float],
    x_test: Sequence[Sequence[float]],
    *,
    ridge_alpha: float = 1e-2,
) -> list[float]:
    n_feat = len(x_train[0]) if x_train else 0
    if n_feat == 0:
        mean_y = sum(y_train) / len(y_train)
        return [mean_y for _ in x_test]
    p = n_feat + 1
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
    independent, reason, _, _ = _independence_status(ref_clean, cmp_clean)
    if not independent:
        raise ValueError(f"Ontology ablation requires independent replication: {reason}")
    admitted, reason, shared_pools, pooled_parental = _independence_status(ref_clean, cmp_clean)
    if not admitted:
        detail = (
            f"pooled_parental={pooled_parental}"
            if pooled_parental
            else f"shared_control_pools={shared_pools}"
        )
        raise ValueError(
            f"Ontology transfer ablation blocked by independence guard ({reason}; {detail})"
        )
    ref_map = _unique_region_map(ref_clean, "reference_rows")
    cmp_map = _unique_region_map(cmp_clean, "comparator_rows")
    common = sorted(set(ref_map) & set(cmp_map))
    if len(common) < n_folds:
        raise ValueError(f"Need at least {n_folds} overlapping regions; got {len(common)}")

    y_all = [cmp_map[rid]["effect"] for rid in common]
    mol_x = [[ref_map[rid]["effect"]] for rid in common]
    ont_x = [[ref_map[rid]["ontology_score"]] for rid in common]
    comb_x = [[ref_map[rid]["effect"], ref_map[rid]["ontology_score"]] for rid in common]
    null_x: list[list[float]] = [[] for _ in common]
    match_keys = [
        (ref_map[rid]["probe_density_bin"], 1 if ref_map[rid]["effect"] >= 0.0 else -1)
        for rid in common
    ]

    arm_features: dict[str, list[list[float]]] = {
        "null_mean": null_x,
        "molecular_only": mol_x,
        "ontology_only": ont_x,
        "combined": comb_x,
    }
    oof: dict[str, list[float]] = {arm: [0.0] * len(common) for arm in arm_features}
    oof["matched_null"] = [0.0] * len(common)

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

        train_mean = sum(y_train) / len(y_train)
        stratum_vals: dict[tuple[str, int], list[float]] = {}
        density_vals: dict[str, list[float]] = {}
        for i in train_idx:
            key = match_keys[i]
            stratum_vals.setdefault(key, []).append(y_all[i])
            density_vals.setdefault(key[0], []).append(y_all[i])
        for idx in test_idx:
            key = match_keys[idx]
            if key in stratum_vals:
                vals = stratum_vals[key]
                oof["matched_null"][idx] = sum(vals) / len(vals)
            elif key[0] in density_vals:
                vals = density_vals[key[0]]
                oof["matched_null"][idx] = sum(vals) / len(vals)
            else:
                oof["matched_null"][idx] = train_mean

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
    d_matched = arms_summary["combined"]["rmse"] - arms_summary["matched_null"]["rmse"]
    adds_value = d_mol < -1e-3 and d_ont < -1e-3 and d_matched < -1e-3
    neg_transfer = d_mol > 1e-3
    return {
        "n_regions": len(common),
        "n_folds": n_folds,
        "arms": arms_summary,
        "delta_rmse_combined_vs_molecular": d_mol,
        "delta_rmse_combined_vs_ontology": d_ont,
        "delta_rmse_combined_vs_matched_null": d_matched,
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
    s2_r, s2_c = make_pair("SYN_SOT", "Sotos", "pool_s", "SYN_WEA", "Weaver", "pool_w", "divergent")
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
        "| Scenario | Independent | Shared | Divergent | Held | Ont Gain |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]
    for item in report["scenarios"]:
        cmp = item["comparison"]
        cnt = cmp["counts"]
        held = cnt["held_dependence_blocked"] + cnt["held_unmatched_region"]
        ont_gain = (
            str(item["ablation"]["ontology_adds_predictive_value"])
            if item["ablation"] is not None
            else "blocked"
        )
        lines.append(
            f"| {item['scenario']} | {cmp['independent_replication_admitted']} "
            f"| {cnt['shared_concordant']} | {cnt['disease_divergent']} "
            f"| {held} | {ont_gain} |"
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
