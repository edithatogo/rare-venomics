#!/usr/bin/env python3
"""T03 synthetic cross-disease common-loci meta-analysis harness."""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t03-cross-disease-meta-2026-12-13"
QUALIFICATION_LABEL = "synthetic_method_qualification_only; does not promote T03.results"


def _require_nonempty_str(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    stripped = value.strip()
    if not stripped or value != stripped:
        raise ValueError(f"{label} must be a non-empty string without outer whitespace")
    return stripped


def _require_finite_float(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{label} must be a finite real number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{label} exceeds the finite floating-point range") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite")
    return result


def _require_positive_float(value: object, label: str) -> float:
    result = _require_finite_float(value, label)
    if result <= 0.0:
        raise ValueError(f"{label} must be strictly positive")
    return result


def _require_inv_variance_se(value: object, label: str) -> float:
    se = _require_positive_float(value, label)
    var = se * se
    if not math.isfinite(var) or var <= 0.0:
        raise ValueError(f"{label} produces underflow or overflow variance")
    return se


def _require_sequence(value: object, label: str) -> Sequence[object]:
    if isinstance(value, str | bytes | Mapping) or not isinstance(value, Sequence):
        raise ValueError(f"{label} must be a sequence")
    return cast(Sequence[object], value)


def _validate_effects_and_ses(
    effects: object,
    ses: object,
    *,
    min_studies: int = 1,
) -> tuple[list[float], list[float]]:
    eff_seq = _require_sequence(effects, "effects")
    se_seq = _require_sequence(ses, "ses")
    if len(eff_seq) != len(se_seq):
        raise ValueError(f"effects and ses lengths must match ({len(eff_seq)} != {len(se_seq)})")
    if len(eff_seq) < min_studies:
        raise ValueError(f"At least {min_studies} study estimate(s) required")
    clean_effects = [
        _require_finite_float(val, f"effects[{idx}]") for idx, val in enumerate(eff_seq)
    ]
    clean_ses = [_require_inv_variance_se(val, f"ses[{idx}]") for idx, val in enumerate(se_seq)]
    return clean_effects, clean_ses


def _weighted_summary(
    effects: list[float],
    ses: list[float],
    tau_squared: float,
) -> tuple[float, float, float, float, float, list[float]]:
    weights: list[float] = []
    for idx, se in enumerate(ses):
        denom = se * se + tau_squared
        if not math.isfinite(denom) or denom <= 0.0:
            raise ValueError(f"Non-positive variance denominator at study {idx}")
        weight = 1.0 / denom
        if not math.isfinite(weight) or weight <= 0.0:
            raise ValueError(f"Non-finite weight at study {idx}")
        weights.append(weight)
    try:
        sum_w = _require_positive_float(math.fsum(weights), "Sum of inverse-variance weights")
        estimate = math.fsum(w * y for w, y in zip(weights, effects, strict=True)) / sum_w
        se = 1.0 / math.sqrt(sum_w)
        z = estimate / se
        p_value = math.erfc(abs(z) / math.sqrt(2.0))
        q_stat = math.fsum(w * (y - estimate) ** 2 for w, y in zip(weights, effects, strict=True))
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("Weighted summary exceeds the finite floating-point range") from exc
    if not all(math.isfinite(v) for v in (estimate, se, z, p_value, q_stat)):
        raise ValueError("Weighted summary must contain only finite statistics")
    return estimate, se, z, p_value, q_stat, weights


def intersect_common_loci(study_tables: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Validate declared control IDs and intersect measured loci without imputation."""
    tables_seq = _require_sequence(study_tables, "study_tables")
    if not tables_seq:
        raise ValueError("study_tables must be non-empty")

    study_ids: list[str] = []
    study_to_ctrl: dict[str, str] = {}
    seen_ctrls: set[str] = set()
    per_study_map: dict[str, dict[str, tuple[float, float]]] = {}

    for idx, raw_study in enumerate(tables_seq):
        if not isinstance(raw_study, Mapping):
            raise ValueError(f"study_tables[{idx}] must be a mapping")
        study = cast(Mapping[str, Any], raw_study)
        study_id = _require_nonempty_str(study.get("study_id"), f"study_tables[{idx}].study_id")
        if study_id in per_study_map:
            raise ValueError(f"Duplicate study_id: {study_id}")
        ctrl_id = _require_nonempty_str(
            study.get("control_group_id"), f"study_tables[{idx}].control_group_id"
        )
        if ctrl_id in seen_ctrls:
            raise ValueError(
                f"Shared control_group_id across studies violates independence: {ctrl_id}"
            )
        seen_ctrls.add(ctrl_id)
        study_ids.append(study_id)
        study_to_ctrl[study_id] = ctrl_id

        loci_seq = _require_sequence(study.get("loci"), f"{study_id}.loci")
        probe_map: dict[str, tuple[float, float]] = {}
        for row_idx, raw_row in enumerate(loci_seq):
            if not isinstance(raw_row, Mapping):
                raise ValueError(f"{study_id}.loci[{row_idx}] must be a mapping")
            row = cast(Mapping[str, Any], raw_row)
            probe_id = _require_nonempty_str(
                row.get("probe_id"), f"{study_id}.loci[{row_idx}].probe_id"
            )
            if probe_id in probe_map:
                raise ValueError(f"Duplicate (study_id, probe_id): ({study_id}, {probe_id})")
            effect = _require_finite_float(row.get("effect"), f"{study_id}.{probe_id}.effect")
            se = _require_inv_variance_se(row.get("se"), f"{study_id}.{probe_id}.se")
            probe_map[probe_id] = (effect, se)
        per_study_map[study_id] = probe_map

    probe_sets = [set(per_study_map[sid].keys()) for sid in study_ids]
    union_set: set[str] = set()
    for pset in probe_sets:
        union_set.update(pset)
    common_set: set[str] = set(probe_sets[0])
    for pset in probe_sets[1:]:
        common_set.intersection_update(pset)
    common_loci = sorted(common_set)

    per_study_audit: list[dict[str, Any]] = []
    for sid in study_ids:
        measured = set(per_study_map[sid].keys())
        excluded = sorted(measured - common_set)
        missing = sorted(union_set - measured)
        per_study_audit.append(
            {
                "study_id": sid,
                "control_group_id": study_to_ctrl[sid],
                "measured_count": len(measured),
                "common_count": len(common_loci),
                "excluded_count": len(excluded),
                "missing_count": len(missing),
                "excluded_probe_ids": excluded,
                "missing_probe_ids": missing,
            }
        )

    aligned_loci = {
        probe_id: {
            "study_ids": list(study_ids),
            "effects": [per_study_map[sid][probe_id][0] for sid in study_ids],
            "ses": [per_study_map[sid][probe_id][1] for sid in study_ids],
        }
        for probe_id in common_loci
    }

    return {
        "study_ids": study_ids,
        "control_group_ids": [study_to_ctrl[sid] for sid in study_ids],
        "common_probe_ids": common_loci,
        "common_locus_count": len(common_loci),
        "union_locus_count": len(union_set),
        "imputation_applied": False,
        "per_study": per_study_audit,
        "loci": aligned_loci,
    }


def fixed_effect_meta(effects: Sequence[float], ses: Sequence[float]) -> dict[str, Any]:
    """Inverse-variance weighted fixed-effect meta-analysis with Cochran Q and I^2."""
    clean_effects, clean_ses = _validate_effects_and_ses(effects, ses, min_studies=1)
    estimate, se, z, p_value, q_stat, weights = _weighted_summary(clean_effects, clean_ses, 0.0)
    k = len(clean_effects)
    df = k - 1
    i_squared = max(0.0, (q_stat - df) / q_stat) if (df > 0 and q_stat > 0.0) else 0.0
    return {
        "method": "fixed_effect",
        "k": k,
        "estimate": estimate,
        "se": se,
        "z": z,
        "p_value": p_value,
        "q": q_stat,
        "df": df,
        "i_squared": i_squared,
        "weights": weights,
    }


def random_effects_dl(effects: Sequence[float], ses: Sequence[float]) -> dict[str, Any]:
    """DerSimonian-Laird random-effects meta-analysis."""
    clean_effects, clean_ses = _validate_effects_and_ses(effects, ses, min_studies=1)
    fe = fixed_effect_meta(clean_effects, clean_ses)
    k = int(fe["k"])
    df = int(fe["df"])
    q_fe = float(fe["q"])
    fe_weights = cast(list[float], fe["weights"])

    if df <= 0 or q_fe <= df:
        tau_squared = 0.0
    else:
        sum_w = math.fsum(fe_weights)
        # Normalize before squaring: raw squared weights can silently underflow
        # or overflow even when the inverse-variance problem is representable.
        normalized = [w / sum_w for w in fe_weights]
        scaling_c = sum_w * (1.0 - math.fsum(w * w for w in normalized))
        if not math.isfinite(scaling_c) or scaling_c <= 0.0:
            raise ValueError("DerSimonian-Laird scaling constant C must be positive and finite")
        tau_squared = max(0.0, (q_fe - df) / scaling_c)

    estimate, se, z, p_value, q_at_tau2, weights = _weighted_summary(
        clean_effects, clean_ses, tau_squared
    )
    return {
        "method": "random_effects_dl",
        "k": k,
        "estimate": estimate,
        "se": se,
        "z": z,
        "p_value": p_value,
        "tau_squared": tau_squared,
        "q_fe": q_fe,
        "q_at_tau2": q_at_tau2,
        "df": df,
        "i_squared": float(fe["i_squared"]),
        "weights": weights,
    }


def random_effects_pm(
    effects: Sequence[float],
    ses: Sequence[float],
    *,
    tol: float = 1e-12,
    max_iter: int = 200,
) -> dict[str, Any]:
    """Iterative Paule-Mandel random-effects meta-analysis via bracketed bisection."""
    clean_effects, clean_ses = _validate_effects_and_ses(effects, ses, min_studies=1)
    tol_val = _require_positive_float(tol, "tol")
    if type(max_iter) is not int or max_iter < 1:
        raise ValueError("max_iter must be a positive integer")

    fe = fixed_effect_meta(clean_effects, clean_ses)
    k = int(fe["k"])
    df = int(fe["df"])
    q_fe = float(fe["q"])

    if df <= 0 or q_fe <= df:
        tau_squared = 0.0
        iterations = 0
    else:
        try:
            mean_y = math.fsum(clean_effects) / k
            sample_var = math.fsum((y - mean_y) ** 2 for y in clean_effects) / df
        except OverflowError as exc:
            raise ValueError("Paule-Mandel bracket exceeds the finite numeric range") from exc
        low = 0.0
        high = max(sample_var, max(s * s for s in clean_ses))
        if not math.isfinite(high) or high <= 0.0:
            raise ValueError("Paule-Mandel bracket must be positive and finite")
        for _ in range(200):
            if _weighted_summary(clean_effects, clean_ses, high)[4] <= df:
                break
            high *= 2.0
        else:
            raise ValueError("Failed to bracket Paule-Mandel tau^2 root")

        iterations = 0
        tau_squared = low + 0.5 * (high - low)
        q_tol = _require_positive_float(tol_val * max(1.0, float(df)), "Q tolerance")
        for step in range(1, max_iter + 1):
            iterations = step
            mid = low + 0.5 * (high - low)
            q_mid = _weighted_summary(clean_effects, clean_ses, mid)[4]
            tau_squared = mid
            if abs(q_mid - df) <= q_tol or (mid > 0.0 and (high - low) <= tol_val * mid):
                break
            if q_mid > df:
                low = mid
            else:
                high = mid
        else:
            raise ValueError("Paule-Mandel solver did not converge within max_iter")

    estimate, se, z, p_value, q_at_tau2, weights = _weighted_summary(
        clean_effects, clean_ses, tau_squared
    )
    return {
        "method": "random_effects_pm",
        "k": k,
        "estimate": estimate,
        "se": se,
        "z": z,
        "p_value": p_value,
        "tau_squared": tau_squared,
        "q_fe": q_fe,
        "q_at_tau2": q_at_tau2,
        "df": df,
        "i_squared": float(fe["i_squared"]),
        "iterations": iterations,
        "weights": weights,
    }


def hksj_variance_adjustment(
    effects: Sequence[float],
    weights: Sequence[float],
    pooled: float,
) -> dict[str, Any]:
    """Hartung-Knapp-Sidik-Jonkman scaled variance adjustment with q >= 1.0 floor."""
    eff_seq = _require_sequence(effects, "effects")
    w_seq = _require_sequence(weights, "weights")
    if len(eff_seq) != len(w_seq):
        raise ValueError(f"effects and weights lengths must match ({len(eff_seq)} != {len(w_seq)})")
    k = len(eff_seq)
    if k < 2:
        raise ValueError("HKSJ adjustment requires at least 2 studies")
    clean_effects = [
        _require_finite_float(val, f"effects[{idx}]") for idx, val in enumerate(eff_seq)
    ]
    clean_weights = [
        _require_positive_float(val, f"weights[{idx}]") for idx, val in enumerate(w_seq)
    ]
    pooled_val = _require_finite_float(pooled, "pooled")

    try:
        sum_w = _require_positive_float(math.fsum(clean_weights), "HKSJ sum of weights")
        q_raw = _require_finite_float(
            math.fsum(
                w * (y - pooled_val) ** 2 for w, y in zip(clean_weights, clean_effects, strict=True)
            )
            / (k - 1),
            "HKSJ variance factor",
        )
        q_factor = max(1.0, q_raw)
        se_hksj = _require_positive_float(math.sqrt(q_factor / sum_w), "HKSJ SE")
        t_stat = _require_finite_float(pooled_val / se_hksj, "HKSJ t statistic")
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("HKSJ adjustment exceeds the finite floating-point range") from exc
    return {
        "k": k,
        "df": k - 1,
        "q_raw": q_raw,
        "q": q_factor,
        "truncated_to_one": q_raw < 1.0,
        "sum_weights": sum_w,
        "se_hksj": se_hksj,
        "t_stat": t_stat,
    }


def sign_concordance(effects: Sequence[float]) -> dict[str, Any]:
    """Audit directional concordance across study effect estimates."""
    eff_seq = _require_sequence(effects, "effects")
    if not eff_seq:
        raise ValueError("effects must be non-empty")
    clean_effects = [
        _require_finite_float(val, f"effects[{idx}]") for idx, val in enumerate(eff_seq)
    ]
    k = len(clean_effects)
    n_pos = sum(1 for y in clean_effects if y > 0.0)
    n_neg = sum(1 for y in clean_effects if y < 0.0)
    n_zero = k - n_pos - n_neg
    majority_count = max(n_pos, n_neg)
    if majority_count == 0:
        majority_direction = "zero"
    elif n_pos > n_neg:
        majority_direction = "positive"
    elif n_neg > n_pos:
        majority_direction = "negative"
    else:
        majority_direction = "tied"
    pattern = "".join("+" if y > 0.0 else ("-" if y < 0.0 else "0") for y in clean_effects)
    return {
        "k": k,
        "n_positive": n_pos,
        "n_negative": n_neg,
        "n_zero": n_zero,
        "majority_count": majority_count,
        "majority_direction": majority_direction,
        "concordance_ratio": majority_count / k,
        "all_same_nonzero_sign": n_zero == 0 and (n_pos == k or n_neg == k),
        "direction_pattern": pattern,
    }


def _sign(value: float) -> int:
    if value > 0.0:
        return 1
    if value < 0.0:
        return -1
    return 0


def leave_one_study_out(
    study_ids: Sequence[str],
    effects: Sequence[float],
    ses: Sequence[float],
) -> dict[str, Any]:
    """Run leave-one-study-out sensitivity across FE, DL, and PM meta-analyses."""
    id_seq = _require_sequence(study_ids, "study_ids")
    clean_effects, clean_ses = _validate_effects_and_ses(effects, ses, min_studies=2)
    if len(id_seq) != len(clean_effects):
        raise ValueError(
            f"study_ids length must match effects ({len(id_seq)} != {len(clean_effects)})"
        )
    clean_ids: list[str] = []
    seen_ids: set[str] = set()
    for idx, raw_id in enumerate(id_seq):
        sid = _require_nonempty_str(raw_id, f"study_ids[{idx}]")
        if sid in seen_ids:
            raise ValueError(f"Duplicate study_id in leave_one_study_out: {sid}")
        seen_ids.add(sid)
        clean_ids.append(sid)

    full_fe = fixed_effect_meta(clean_effects, clean_ses)
    full_dl = random_effects_dl(clean_effects, clean_ses)
    full_pm = random_effects_pm(clean_effects, clean_ses)
    full_hksj_dl = hksj_variance_adjustment(
        clean_effects, cast(list[float], full_dl["weights"]), float(full_dl["estimate"])
    )
    full_hksj_pm = hksj_variance_adjustment(
        clean_effects, cast(list[float], full_pm["weights"]), float(full_pm["estimate"])
    )

    folds: list[dict[str, Any]] = []
    for omit_idx, omit_id in enumerate(clean_ids):
        rem_ids = [sid for j, sid in enumerate(clean_ids) if j != omit_idx]
        rem_eff = [y for j, y in enumerate(clean_effects) if j != omit_idx]
        rem_ses = [s for j, s in enumerate(clean_ses) if j != omit_idx]

        fold_fe = fixed_effect_meta(rem_eff, rem_ses)
        fold_dl = random_effects_dl(rem_eff, rem_ses)
        fold_pm = random_effects_pm(rem_eff, rem_ses)
        fold_hksj_dl = (
            hksj_variance_adjustment(
                rem_eff, cast(list[float], fold_dl["weights"]), float(fold_dl["estimate"])
            )
            if len(rem_eff) >= 2
            else None
        )
        fold_hksj_pm = (
            hksj_variance_adjustment(
                rem_eff, cast(list[float], fold_pm["weights"]), float(fold_pm["estimate"])
            )
            if len(rem_eff) >= 2
            else None
        )

        folds.append(
            {
                "omitted_study_id": omit_id,
                "remaining_study_ids": rem_ids,
                "fixed_effect": fold_fe,
                "random_effects_dl": fold_dl,
                "random_effects_pm": fold_pm,
                "hksj_dl": fold_hksj_dl,
                "hksj_pm": fold_hksj_pm,
                "delta_fe": float(fold_fe["estimate"]) - float(full_fe["estimate"]),
                "delta_dl": float(fold_dl["estimate"]) - float(full_dl["estimate"]),
                "delta_pm": float(fold_pm["estimate"]) - float(full_pm["estimate"]),
                "sign_flip_fe": _sign(float(fold_fe["estimate"]))
                != _sign(float(full_fe["estimate"])),
                "sign_flip_dl": _sign(float(fold_dl["estimate"]))
                != _sign(float(full_dl["estimate"])),
                "sign_flip_pm": _sign(float(fold_pm["estimate"]))
                != _sign(float(full_pm["estimate"])),
            }
        )

    def _summary(delta_key: str, flip_key: str) -> tuple[float, str, bool]:
        most_fold = max(folds, key=lambda fold: abs(float(fold[delta_key])))
        return (
            abs(float(most_fold[delta_key])),
            str(most_fold["omitted_study_id"]),
            any(bool(fold[flip_key]) for fold in folds),
        )

    max_fe, inf_fe, flip_fe = _summary("delta_fe", "sign_flip_fe")
    max_dl, inf_dl, flip_dl = _summary("delta_dl", "sign_flip_dl")
    max_pm, inf_pm, flip_pm = _summary("delta_pm", "sign_flip_pm")

    return {
        "k": len(clean_ids),
        "full": {
            "fixed_effect": full_fe,
            "random_effects_dl": full_dl,
            "random_effects_pm": full_pm,
            "hksj_dl": full_hksj_dl,
            "hksj_pm": full_hksj_pm,
        },
        "folds": folds,
        "max_abs_shift_fe": max_fe,
        "max_abs_shift_dl": max_dl,
        "max_abs_shift_pm": max_pm,
        "most_influential_study_fe": inf_fe,
        "most_influential_study_dl": inf_dl,
        "most_influential_study_pm": inf_pm,
        "any_sign_flip_fe": flip_fe,
        "any_sign_flip_dl": flip_dl,
        "any_sign_flip_pm": flip_pm,
    }


def _evaluate_bundle(
    study_ids: Sequence[str],
    effects: Sequence[float],
    ses: Sequence[float],
) -> dict[str, Any]:
    fe = fixed_effect_meta(effects, ses)
    dl = random_effects_dl(effects, ses)
    pm = random_effects_pm(effects, ses)
    hksj_dl = hksj_variance_adjustment(
        effects, cast(list[float], dl["weights"]), float(dl["estimate"])
    )
    hksj_pm = hksj_variance_adjustment(
        effects, cast(list[float], pm["weights"]), float(pm["estimate"])
    )
    loso = leave_one_study_out(study_ids, effects, ses)
    concordance = sign_concordance(effects)
    return {
        "study_ids": list(study_ids),
        "effects": list(effects),
        "ses": list(ses),
        "fixed_effect": fe,
        "random_effects_dl": dl,
        "random_effects_pm": pm,
        "hksj_dl": hksj_dl,
        "hksj_pm": hksj_pm,
        "sign_concordance": concordance,
        "leave_one_study_out": loso,
    }


def _build_synthetic_study_tables() -> list[dict[str, Any]]:
    return [
        {
            "study_id": "SYN_SOTOS",
            "control_group_id": "CTRL_SYN_SOTOS",
            "loci": [
                {"probe_id": "cg_syn_01", "effect": 0.42, "se": 0.08},
                {"probe_id": "cg_syn_02", "effect": 0.55, "se": 0.11},
                {"probe_id": "cg_syn_03", "effect": -0.30, "se": 0.12},
                {"probe_id": "cg_syn_04", "effect": 0.25, "se": 0.09},
            ],
        },
        {
            "study_id": "SYN_WEAVER",
            "control_group_id": "CTRL_SYN_WEAVER",
            "loci": [
                {"probe_id": "cg_syn_01", "effect": 0.38, "se": 0.09},
                {"probe_id": "cg_syn_02", "effect": 0.15, "se": 0.10},
                {"probe_id": "cg_syn_03", "effect": 0.45, "se": 0.13},
                {"probe_id": "cg_syn_05", "effect": -0.18, "se": 0.14},
            ],
        },
        {
            "study_id": "SYN_KABUKI",
            "control_group_id": "CTRL_SYN_KABUKI",
            "loci": [
                {"probe_id": "cg_syn_01", "effect": 0.40, "se": 0.07},
                {"probe_id": "cg_syn_02", "effect": 0.90, "se": 0.12},
                {"probe_id": "cg_syn_03", "effect": -0.25, "se": 0.10},
                {"probe_id": "cg_syn_04", "effect": 0.30, "se": 0.11},
            ],
        },
        {
            "study_id": "SYN_ADNP",
            "control_group_id": "CTRL_SYN_ADNP",
            "loci": [
                {"probe_id": "cg_syn_01", "effect": 0.44, "se": 0.10},
                {"probe_id": "cg_syn_02", "effect": 0.35, "se": 0.09},
                {"probe_id": "cg_syn_03", "effect": 0.40, "se": 0.11},
                {"probe_id": "cg_syn_05", "effect": -0.22, "se": 0.15},
            ],
        },
    ]


def _run_fail_closed_checks() -> dict[str, bool]:
    shared_ctrl_rejected = False
    try:
        intersect_common_loci(
            [
                {
                    "study_id": "S1",
                    "control_group_id": "SHARED_CTRL",
                    "loci": [{"probe_id": "cg1", "effect": 0.1, "se": 0.1}],
                },
                {
                    "study_id": "S2",
                    "control_group_id": "SHARED_CTRL",
                    "loci": [{"probe_id": "cg1", "effect": 0.2, "se": 0.1}],
                },
            ]
        )
    except ValueError:
        shared_ctrl_rejected = True

    dup_probe_rejected = False
    try:
        intersect_common_loci(
            [
                {
                    "study_id": "S1",
                    "control_group_id": "CTRL_1",
                    "loci": [
                        {"probe_id": "cg1", "effect": 0.1, "se": 0.1},
                        {"probe_id": "cg1", "effect": 0.2, "se": 0.1},
                    ],
                }
            ]
        )
    except ValueError:
        dup_probe_rejected = True

    non_pos_se_rejected = False
    try:
        fixed_effect_meta([0.1, 0.2], [0.1, 0.0])
    except ValueError:
        non_pos_se_rejected = True

    if not (shared_ctrl_rejected and dup_probe_rejected and non_pos_se_rejected):
        raise RuntimeError("Fail-closed invariant check failed")

    return {
        "shared_control_group_id_rejected": shared_ctrl_rejected,
        "duplicate_study_probe_rejected": dup_probe_rejected,
        "non_positive_se_rejected": non_pos_se_rejected,
    }


def _render_readme(calibration: Mapping[str, Any]) -> str:
    intersection = cast(Mapping[str, Any], calibration["intersection_audit"])
    scenarios = cast(Mapping[str, Mapping[str, Any]], calibration["scenarios"])
    common_meta = cast(Mapping[str, Mapping[str, Any]], calibration["common_loci_meta"])
    per_study = cast(list[Mapping[str, Any]], intersection["per_study"])

    lines = [
        "# T03 Cross-Disease Common-Loci Meta-Analysis Calibration",
        "",
        f"Status: `{QUALIFICATION_LABEL}`.",
        "",
        "## Scope and fail-closed invariants",
        "",
        "- Pure stdlib Python synthetic method calibration only.",
        "- Does not use real patient cohorts or promote `T03.results`.",
        "- Rejects shared declared `control_group_id` values across studies.",
        "- Distinct IDs do not establish biological independence.",
        "- Enforces unique `(study_id, probe_id)` pairs without imputation.",
        "- Fails closed on empty inputs, length mismatches, or invalid SEs.",
        "- Rejects nonfinite arithmetic and exhausted PM iterations.",
        "- HKSJ is the modified q >= 1 variance adjustment and t statistic only.",
        "- No t-distribution inference or real-cohort admission is provided.",
        "",
        "## Common-loci intersection audit (synthetic)",
        "",
        f"- Union loci across 4 synthetic studies: {intersection['union_locus_count']}",
        f"- Exact common loci (no imputation): {intersection['common_locus_count']}",
        "",
        "| Study ID | Control Group | Measured | Common | Excluded | Missing |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in per_study:
        lines.append(
            f"| {row['study_id']} | {row['control_group_id']} | "
            f"{row['measured_count']} | {row['common_count']} | "
            f"{row['excluded_count']} | {row['missing_count']} |"
        )

    lines.extend(
        [
            "",
            "## Calibration scenarios (FE, DL, PM, HKSJ, LOSO, sign)",
            "",
            "| Scenario | FE est | DL tau2 | PM tau2 | HKSJ q(DL) | Concordance |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for name, bundle in scenarios.items():
        fe = cast(Mapping[str, Any], bundle["fixed_effect"])
        dl = cast(Mapping[str, Any], bundle["random_effects_dl"])
        pm = cast(Mapping[str, Any], bundle["random_effects_pm"])
        hksj_dl = cast(Mapping[str, Any], bundle["hksj_dl"])
        conc = cast(Mapping[str, Any], bundle["sign_concordance"])
        lines.append(
            f"| {name} | {fe['estimate']:.4f} | {dl['tau_squared']:.4f} | "
            f"{pm['tau_squared']:.4f} | {hksj_dl['q']:.4f} | "
            f"{conc['concordance_ratio']:.2f} ({conc['direction_pattern']}) |"
        )

    lines.extend(
        [
            "",
            "## Common-loci meta summary",
            "",
            "| Probe ID | FE est | PM est | PM tau2 | I2 | Pattern |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for probe_id, bundle in common_meta.items():
        fe = cast(Mapping[str, Any], bundle["fixed_effect"])
        pm = cast(Mapping[str, Any], bundle["random_effects_pm"])
        conc = cast(Mapping[str, Any], bundle["sign_concordance"])
        lines.append(
            f"| {probe_id} | {fe['estimate']:.4f} | {pm['estimate']:.4f} | "
            f"{pm['tau_squared']:.6f} | {fe['i_squared']:.4f} | "
            f"{conc['direction_pattern']} |"
        )

    lines.extend(
        [
            "",
            "## Regeneration",
            "",
            "```sh",
            "python3 scripts/t03_cross_disease_meta_harness.py",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def run_synthetic_calibration(out_dir: Path) -> dict[str, Any]:
    """Run deterministic synthetic calibration and write qualification artifacts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    fail_closed_checks = _run_fail_closed_checks()
    intersection = intersect_common_loci(_build_synthetic_study_tables())

    loci_map = cast(dict[str, dict[str, Any]], intersection["loci"])
    common_loci_meta: dict[str, Any] = {}
    for probe_id, payload in loci_map.items():
        common_loci_meta[probe_id] = _evaluate_bundle(
            cast(list[str], payload["study_ids"]),
            cast(list[float], payload["effects"]),
            cast(list[float], payload["ses"]),
        )

    scenario_study_ids = ["SYN_SOTOS", "SYN_WEAVER", "SYN_KABUKI", "SYN_ADNP"]
    scenarios = {
        "homogeneous_zero_tau2": _evaluate_bundle(
            scenario_study_ids,
            [0.42, 0.38, 0.40, 0.44],
            [0.08, 0.09, 0.07, 0.10],
        ),
        "heterogeneous_concordant": _evaluate_bundle(
            scenario_study_ids,
            [0.55, 0.15, 0.90, 0.35],
            [0.11, 0.10, 0.12, 0.09],
        ),
        "divergent_mixed_signs": _evaluate_bundle(
            scenario_study_ids,
            [-0.30, 0.45, -0.25, 0.40],
            [0.12, 0.13, 0.10, 0.11],
        ),
    }

    calibration = {
        "schema_version": 1,
        "status": QUALIFICATION_LABEL,
        "promotes_t03_results": False,
        "real_patient_data_used": False,
        "imputation_applied": False,
        "distinct_control_group_ids_enforced": True,
        "biological_independence_established": False,
        "fail_closed_checks": fail_closed_checks,
        "intersection_audit": intersection,
        "common_loci_meta": common_loci_meta,
        "scenarios": scenarios,
    }

    (out_dir / "meta-calibration.json").write_text(
        json.dumps(calibration, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (out_dir / "README.md").write_text(_render_readme(calibration), encoding="utf-8")

    return {
        "status": QUALIFICATION_LABEL,
        "promotes_t03_results": False,
        "out_dir": str(out_dir),
        "common_locus_count": intersection["common_locus_count"],
        "union_locus_count": intersection["union_locus_count"],
        "scenarios_calibrated": sorted(scenarios.keys()),
        "fail_closed_checks": fail_closed_checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    out_dir = args.out_dir or (root / OUT_DIR_DEFAULT)
    summary = run_synthetic_calibration(out_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
