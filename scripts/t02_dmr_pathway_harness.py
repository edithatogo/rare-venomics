#!/usr/bin/env python3
"""T02 DMR (Brown) and competitive pathway (CAMERA) calibration harness.

Scope: synthetic_method_calibration_only; does not promote T02.results.
Pure standard-library implementation for numerical stability, edge-case
validation, and empirical Type I error / power calibration.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t02-dmr-pathway-harness-2026-12-13"
SCOPE_LABEL = "synthetic_method_calibration_only; does not promote T02.results"
CALIBRATION_SEED = 20261213


class RegionBin(TypedDict):
    region_id: str
    chrom: str
    start_bp: int
    end_bp: int
    probe_count: int
    observed_count: int
    missing_count: int
    observed_probe_ids: list[str]
    observed_positions: list[int]
    observed_pvals: list[float]
    missing_probe_ids: list[str]
    imputed: bool


class BrownRegionResult(TypedDict):
    probe_count: int
    fisher_stat: float
    expected_stat: float
    var_independent: float
    var_brown: float
    scale_c: float
    effective_df: float
    scaled_stat: float
    p_brown: float
    p_fisher_naive: float


class CameraTestResult(TypedDict):
    gene_count: int
    set_size: int
    complement_size: int
    df: int
    mean_inter_gene_corr: float
    vif: float
    t_camera: float
    p_camera: float
    t_naive: float
    p_naive: float


class BHEntry(TypedDict):
    index: int
    disposition: str
    p_raw: float | None
    q_bh: float | None
    rank: int | None


class BHResultSummary(TypedDict):
    family_size: int
    tested_count: int
    missing_count: int
    results: list[BHEntry]


class Chi2BenchmarkRow(TypedDict):
    label: str
    x: float
    df: float
    computed: float
    exact: float
    abs_error: float


class SpatialBinningExample(TypedDict):
    bins: list[RegionBin]
    full_family_bh: BHResultSummary


class BrownCalibrationRow(TypedDict):
    probe_count: int
    ar1_rho: float
    replicates: int
    scale_c: float
    effective_df: float
    brown_empirical_alpha_05: float
    naive_fisher_empirical_alpha_05: float


class CameraCalibrationRow(TypedDict):
    gene_count: int
    set_size: int
    mean_inter_gene_corr: float
    vif: float
    replicates: int
    camera_empirical_alpha_05: float
    naive_empirical_alpha_05: float


class CalibrationSuite(TypedDict):
    schema_version: int
    scope: str
    real_clinical_data: bool
    promotes_t02_results: bool
    seed: int
    chi2_benchmarks: list[Chi2BenchmarkRow]
    spatial_binning_example: SpatialBinningExample
    brown_null_calibration: list[BrownCalibrationRow]
    camera_null_calibration: list[CameraCalibrationRow]


class FalsificationCheck(TypedDict):
    check: str
    passed: bool
    detail: str


class FalsificationReport(TypedDict):
    schema_version: int
    scope: str
    real_clinical_data: bool
    promotes_t02_results: bool
    all_passed: bool
    passed_count: int
    total_count: int
    checks: list[FalsificationCheck]


def _validate_real_number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number, got {type(value).__name__}")
    return float(value)


def chi2_upper_tail(x: float, df: float) -> float:
    """Compute regularized upper incomplete gamma Q(df/2, x/2) via series and Lentz CF."""
    df_f = _validate_real_number(df, "df")
    if not math.isfinite(df_f) or df_f <= 0.0:
        raise ValueError(f"df must be finite and > 0, got {df}")
    x_f = _validate_real_number(x, "x")
    if math.isnan(x_f) or x_f < 0.0:
        raise ValueError(f"x must be non-NaN and >= 0, got {x}")
    if math.isinf(x_f):
        return 0.0
    if x_f == 0.0:
        return 1.0

    a = df_f / 2.0
    z = x_f / 2.0
    log_prefix = -z + a * math.log(z) - math.lgamma(a)
    eps = 1e-15
    tiny = 1e-300
    max_iter = 100_000

    if z < a + 1.0:
        ap = a
        term = 1.0 / a
        total = term
        converged = False
        for _ in range(max_iter):
            ap += 1.0
            term *= z / ap
            total += term
            if abs(term) <= abs(total) * eps:
                converged = True
                break
        if not converged:
            raise RuntimeError(f"Gamma series did not converge for x={x_f}, df={df_f}")
        lower = total * math.exp(log_prefix) if log_prefix > -745.0 else 0.0
        return min(1.0, max(0.0, 1.0 - lower))

    b = z + 1.0 - a
    c = 1.0 / tiny
    d = 1.0 / b if abs(b) >= tiny else 1.0 / tiny
    h = d
    converged = False
    for idx in range(1, max_iter + 1):
        an = -idx * (idx - a)
        b += 2.0
        d = an * d + b
        if abs(d) < tiny:
            d = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) <= eps:
            converged = True
            break
    if not converged:
        raise RuntimeError(f"Gamma continued fraction did not converge for x={x_f}, df={df_f}")
    upper = math.exp(log_prefix) * h if log_prefix > -745.0 else 0.0
    return min(1.0, max(0.0, upper))


def _betacf(a: float, b: float, x: float) -> float:
    max_iter = 10_000
    eps = 1e-15
    tiny = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) <= eps:
            return h
    raise RuntimeError(f"Incomplete beta continued fraction did not converge for x={x}")


def _incomplete_beta(log_x: float, log_y: float, a: float, b: float) -> float:
    """Evaluate I_x(a, b) given log(x) and log(1-x), retaining tiny beta arguments."""
    log_bt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * log_x + b * log_y
    # Only the continued fraction needs the argument itself; its limit at zero is one.
    y = math.exp(log_y)
    if y < (b + 1.0) / (a + b + 2.0):
        log_complement = log_bt + math.log(_betacf(b, a, y)) - math.log(b)
        return max(0.0, -math.expm1(log_complement))
    log_p = log_bt + math.log(_betacf(a, b, math.exp(log_x))) - math.log(a)
    return min(1.0, math.exp(log_p))


def student_t_two_sided_p(t_stat: float, df: float) -> float:
    """Compute a two-sided Student-t p-value for 0 < df <= 1,000,000.

    Require representable positive df/2 for the beta shape parameter.
    Cap df at the synthetic harness's normal-limit benchmark: at extreme df,
    subtracting nearly equal log-gamma values loses the beta normalization.
    """
    t_f = _validate_real_number(t_stat, "t_stat")
    df_f = _validate_real_number(df, "df")
    if not math.isfinite(t_f):
        raise ValueError(f"t_stat must be finite, got {t_stat}")
    if not math.isfinite(df_f) or df_f <= 0.0:
        raise ValueError(f"df must be finite and > 0, got {df}")
    if df_f / 2.0 == 0.0:
        raise ValueError("Student-t df/2 underflows the beta shape parameter")
    if df_f > 1_000_000.0:
        raise ValueError(f"Student-t df exceeds synthetic harness limit of 1000000, got {df}")
    if t_f == 0.0:
        return 1.0
    # For x = df/(df + t²), form both log arguments without squaring t or
    # subtracting a rounded x from one. The exponential argument is never positive.
    log_ratio = 2.0 * math.log(abs(t_f)) - math.log(df_f)
    normalizer = math.log1p(math.exp(-abs(log_ratio)))
    log_x = -max(log_ratio, 0.0) - normalizer
    log_y = min(log_ratio, 0.0) - normalizer
    return _incomplete_beta(log_x, log_y, df_f / 2.0, 0.5)


def _chrom_sort_key(chrom: str) -> tuple[int, int, str]:
    stripped = chrom[3:] if chrom.lower().startswith("chr") else chrom
    if stripped.isdigit():
        return (0, int(stripped), chrom)
    return (1, 0, chrom)


def bin_probes_to_regions(
    probes: Sequence[Mapping[str, object]],
    max_gap_bp: int = 1000,
) -> list[RegionBin]:
    """Deterministically cluster probes by chromosome and pos without imputation."""
    if isinstance(max_gap_bp, bool) or max_gap_bp < 0:
        raise ValueError(f"max_gap_bp must be a non-negative integer, got {max_gap_bp}")
    if not probes:
        return []

    normalized: list[tuple[tuple[int, int, str], int, str, str, float | None]] = []
    for idx, probe in enumerate(probes):
        raw_chrom = probe.get("chrom")
        if not isinstance(raw_chrom, str) or not raw_chrom.strip():
            raise ValueError(f"Probe at index {idx} has invalid chrom: {raw_chrom!r}")
        chrom = raw_chrom.strip()

        raw_pos = probe.get("pos")
        if isinstance(raw_pos, bool) or not isinstance(raw_pos, int) or raw_pos < 0:
            raise ValueError(f"Probe at index {idx} has invalid pos: {raw_pos!r}")

        raw_id = probe.get("probe_id")
        if raw_id is None:
            probe_id = f"{chrom}:{raw_pos}"
        elif isinstance(raw_id, str) and raw_id.strip():
            probe_id = raw_id.strip()
        else:
            raise ValueError(f"Probe at index {idx} has invalid probe_id: {raw_id!r}")

        raw_masked = probe.get("masked", False)
        if not isinstance(raw_masked, bool):
            raise ValueError(f"Probe {probe_id} masked flag must be bool, got {raw_masked!r}")

        raw_pval = probe.get("pval")
        pval: float | None
        if raw_masked or raw_pval is None:
            pval = None
        else:
            p_val_f = _validate_real_number(raw_pval, f"probe {probe_id} pval")
            if math.isnan(p_val_f):
                pval = None
            elif not math.isfinite(p_val_f) or p_val_f <= 0.0 or p_val_f > 1.0:
                raise ValueError(f"Probe {probe_id} pval must be in (0, 1], got {raw_pval!r}")
            else:
                pval = p_val_f

        normalized.append((_chrom_sort_key(chrom), raw_pos, probe_id, chrom, pval))

    normalized.sort(key=lambda item: (item[0], item[1], item[2]))

    bins: list[RegionBin] = []
    current_group: list[tuple[int, str, str, float | None]] = []
    current_chrom = normalized[0][3]
    prev_pos = normalized[0][1]
    bin_index = 0

    def flush_group(group: list[tuple[int, str, str, float | None]], chrom_name: str) -> None:
        nonlocal bin_index
        start_bp = group[0][0]
        end_bp = group[-1][0]
        obs_ids: list[str] = []
        obs_pos: list[int] = []
        obs_pvals: list[float] = []
        miss_ids: list[str] = []
        for g_pos, g_id, _, g_pval in group:
            if g_pval is None:
                miss_ids.append(g_id)
            else:
                obs_ids.append(g_id)
                obs_pos.append(g_pos)
                obs_pvals.append(g_pval)
        bins.append(
            {
                "region_id": f"{chrom_name}_region_{bin_index:03d}",
                "chrom": chrom_name,
                "start_bp": start_bp,
                "end_bp": end_bp,
                "probe_count": len(group),
                "observed_count": len(obs_ids),
                "missing_count": len(miss_ids),
                "observed_probe_ids": obs_ids,
                "observed_positions": obs_pos,
                "observed_pvals": obs_pvals,
                "missing_probe_ids": miss_ids,
                "imputed": False,
            }
        )
        bin_index += 1

    for _, pos, probe_id, chrom, pval in normalized:
        if not current_group:
            current_group.append((pos, probe_id, chrom, pval))
            current_chrom = chrom
            prev_pos = pos
            continue
        if chrom == current_chrom and (pos - prev_pos) <= max_gap_bp:
            current_group.append((pos, probe_id, chrom, pval))
            prev_pos = pos
        else:
            flush_group(current_group, current_chrom)
            current_group = [(pos, probe_id, chrom, pval)]
            current_chrom = chrom
            prev_pos = pos

    if current_group:
        flush_group(current_group, current_chrom)
    return bins


def _validate_psd_correlation_matrix(
    corr_matrix: Sequence[Sequence[float]],
    *,
    tol: float = 1e-10,
) -> None:
    """Validate positive semidefiniteness via pivoted Cholesky / LDL^T decomposition."""
    k = len(corr_matrix)
    work = [list(row) for row in corr_matrix]
    for step in range(k):
        piv = step
        max_diag = work[step][step]
        for idx in range(step, k):
            diag_val = work[idx][idx]
            if diag_val < -tol:
                raise ValueError(
                    f"corr_matrix is not positive semidefinite (pivot diag {diag_val})"
                )
            if diag_val > max_diag:
                max_diag = diag_val
                piv = idx
        if max_diag <= tol:
            for i in range(step, k):
                for j in range(step, k):
                    if abs(work[i][j]) > 1e-8:
                        raise ValueError(
                            "corr_matrix is not positive semidefinite (indefinite block)"
                        )
            break
        if piv != step:
            work[step], work[piv] = work[piv], work[step]
            for row in work:
                row[step], row[piv] = row[piv], row[step]
        diag = work[step][step]
        for i in range(step + 1, k):
            factor = work[i][step] / diag
            for j in range(i, k):
                updated = work[i][j] - factor * work[step][j]
                work[i][j] = updated
                work[j][i] = updated


def kost_mcdermott_covariance(rho: float) -> float:
    """Kost-McDermott polynomial cov(-2 ln P_i, -2 ln P_j) for rho in [-1, 1]."""
    rho_f = _validate_real_number(rho, "rho")
    if not math.isfinite(rho_f) or abs(rho_f) > 1.0:
        raise ValueError(f"Correlation rho must be finite with |rho| <= 1, got {rho}")
    return 3.263 * rho_f + 0.710 * (rho_f**2) + 0.027 * (rho_f**3)


def brown_region_test(
    pvals: Sequence[float],
    corr_matrix: Sequence[Sequence[float]],
) -> BrownRegionResult:
    """Compute Kost-McDermott Brown correlated Fisher combined p-value."""
    k = len(pvals)
    if k == 0:
        raise ValueError("pvals must be non-empty")

    clean_pvals: list[float] = []
    for idx, p in enumerate(pvals):
        p_f = _validate_real_number(p, f"pvals[{idx}]")
        if not math.isfinite(p_f) or p_f <= 0.0 or p_f > 1.0:
            raise ValueError(f"pvals[{idx}] must be finite and in (0, 1], got {p}")
        clean_pvals.append(p_f)

    if len(corr_matrix) != k:
        raise ValueError(f"corr_matrix row count {len(corr_matrix)} != len(pvals) {k}")
    clean_corr: list[list[float]] = []
    for i, row in enumerate(corr_matrix):
        if len(row) != k:
            raise ValueError(f"corr_matrix row {i} length {len(row)} != {k}")
        clean_row: list[float] = []
        for j, entry in enumerate(row):
            rho_f = _validate_real_number(entry, f"corr_matrix[{i}][{j}]")
            if not math.isfinite(rho_f) or abs(rho_f) > 1.0:
                raise ValueError(f"corr_matrix[{i}][{j}]={entry} violates |rho| <= 1")
            clean_row.append(rho_f)
        if abs(clean_row[i] - 1.0) > 1e-9:
            raise ValueError(f"corr_matrix[{i}][{i}] must be 1.0, got {clean_row[i]}")
        clean_corr.append(clean_row)

    for i in range(k):
        for j in range(i + 1, k):
            if abs(clean_corr[i][j] - clean_corr[j][i]) > 1e-9:
                raise ValueError(
                    f"corr_matrix is not symmetric at ({i}, {j}): "
                    f"{clean_corr[i][j]} vs {clean_corr[j][i]}"
                )

    _validate_psd_correlation_matrix(clean_corr)

    fisher_stat = -2.0 * sum(math.log(p) for p in clean_pvals)
    expected = 2.0 * k
    var_indep = 4.0 * k
    cov_sum = 0.0
    for i in range(k):
        for j in range(i + 1, k):
            cov_sum += kost_mcdermott_covariance(clean_corr[i][j])
    var_brown = var_indep + 2.0 * cov_sum
    if var_brown <= 0.0:
        raise ValueError(f"Combined Brown variance must be > 0, got {var_brown}")

    scale_c = var_brown / (2.0 * expected)
    effective_df = (2.0 * (expected**2)) / var_brown
    scaled_stat = fisher_stat / scale_c
    p_brown = chi2_upper_tail(scaled_stat, effective_df)
    p_fisher_naive = chi2_upper_tail(fisher_stat, expected)
    return {
        "probe_count": k,
        "fisher_stat": fisher_stat,
        "expected_stat": expected,
        "var_independent": var_indep,
        "var_brown": var_brown,
        "scale_c": scale_c,
        "effective_df": effective_df,
        "scaled_stat": scaled_stat,
        "p_brown": p_brown,
        "p_fisher_naive": p_fisher_naive,
    }


def _camera_mean_and_ss(
    values: Sequence[float], *, require_constant: bool = False
) -> tuple[float, float]:
    # Rounding sum(values) / n can create residuals amplified by 1 / (1 - rho).
    if all(val == values[0] for val in values):
        return values[0], 0.0
    if require_constant:
        raise ValueError(
            "CAMERA requires constant in-set statistics at mean_inter_gene_corr == 1.0"
        )
    mean = sum(values) / len(values)
    return mean, sum((val - mean) ** 2 for val in values)


def camera_competitive_test(
    gene_stats: Sequence[float],
    set_indices: Sequence[int],
    mean_inter_gene_corr: float,
) -> CameraTestResult:
    """Wu & Smyth CAMERA VIF-adjusted competitive two-sample test vs naive t-test."""
    total_genes = len(gene_stats)
    if total_genes < 3:
        raise ValueError(f"gene_stats must have at least 3 genes, got {total_genes}")
    clean_stats: list[float] = []
    for idx, val in enumerate(gene_stats):
        val_f = _validate_real_number(val, f"gene_stats[{idx}]")
        if not math.isfinite(val_f):
            raise ValueError(f"gene_stats[{idx}] must be finite, got {val}")
        clean_stats.append(val_f)

    if not set_indices:
        raise ValueError("set_indices must be non-empty")
    seen: set[int] = set()
    for idx in set_indices:
        if type(idx) is not int:
            raise ValueError(f"set_indices entries must be int, got {idx!r}")
        if idx < 0 or idx >= total_genes:
            raise ValueError(f"set_indices entry {idx} out of range [0, {total_genes})")
        if idx in seen:
            raise ValueError(f"Duplicate index in set_indices: {idx}")
        seen.add(idx)

    m = len(seen)
    m2 = total_genes - m
    if m2 < 1:
        raise ValueError("set_indices cannot encompass all genes; complement must be non-empty")

    rho_f = _validate_real_number(mean_inter_gene_corr, "mean_inter_gene_corr")
    if not math.isfinite(rho_f) or abs(rho_f) > 1.0:
        raise ValueError(
            f"mean_inter_gene_corr must be finite with |rho| <= 1, got {mean_inter_gene_corr}"
        )
    vif = 1.0 + (m - 1) * rho_f
    if vif <= 0.0:
        raise ValueError(f"CAMERA VIF must be > 0, got {vif}")

    in_set = [clean_stats[i] for i in set_indices]
    mean_in, ss_in = _camera_mean_and_ss(in_set, require_constant=rho_f == 1.0)
    out_set = [clean_stats[i] for i in range(total_genes) if i not in seen]
    mean_out, ss_out = _camera_mean_and_ss(out_set)
    df_naive = total_genes - 2
    pooled_var_naive = (ss_in + ss_out) / df_naive
    if not math.isfinite(pooled_var_naive) or pooled_var_naive <= 0.0:
        raise ValueError("Pooled sample variance must be positive and finite")
    pooled_sd_naive = math.sqrt(pooled_var_naive)

    if rho_f == 1.0:
        if m >= 2 and m2 < 2:
            raise ValueError(
                "Cannot estimate CAMERA variance when mean_inter_gene_corr == 1.0 "
                "and complement_size < 2"
            )
        df_camera = m2 - 1
        pooled_var_camera = ss_out / df_camera
    else:
        ss_in_adj = ss_in / (1.0 - rho_f)
        df_camera = total_genes - 2
        pooled_var_camera = (ss_in_adj + ss_out) / df_camera
    if not math.isfinite(pooled_var_camera) or pooled_var_camera <= 0.0:
        raise ValueError("Correlation-adjusted CAMERA pooled variance must be positive and finite")
    pooled_sd_camera = math.sqrt(pooled_var_camera)

    delta = mean_in - mean_out
    t_naive = delta / (pooled_sd_naive * math.sqrt(1.0 / m + 1.0 / m2))
    t_camera = delta / (pooled_sd_camera * math.sqrt(vif / m + 1.0 / m2))
    p_naive = student_t_two_sided_p(t_naive, float(df_naive))
    p_camera = student_t_two_sided_p(t_camera, float(df_camera))
    return {
        "gene_count": total_genes,
        "set_size": m,
        "complement_size": m2,
        "df": df_camera,
        "mean_inter_gene_corr": rho_f,
        "vif": vif,
        "t_camera": t_camera,
        "p_camera": p_camera,
        "t_naive": t_naive,
        "p_naive": p_naive,
    }


def benjamini_hochberg(pvals: Sequence[float | None]) -> BHResultSummary:
    """Full-family Benjamini-Hochberg FDR preserving None/NaN dispositions explicitly."""
    family_size = len(pvals)
    dispositions: list[tuple[str, float | None]] = []
    valid_pairs: list[tuple[float, int]] = []

    for idx, raw_p in enumerate(pvals):
        if raw_p is None:
            dispositions.append(("missing_none", None))
            continue
        p_f = _validate_real_number(raw_p, f"pvals[{idx}]")
        if math.isnan(p_f):
            dispositions.append(("missing_nan", None))
            continue
        if not math.isfinite(p_f) or p_f < 0.0 or p_f > 1.0:
            raise ValueError(f"pvals[{idx}] must be in [0, 1], None, or NaN; got {raw_p!r}")
        dispositions.append(("tested", p_f))
        valid_pairs.append((p_f, idx))

    valid_pairs.sort(key=lambda pair: (pair[0], pair[1]))
    q_by_idx: dict[int, tuple[float, int]] = {}
    running_min = 1.0
    for rev_pos in range(len(valid_pairs) - 1, -1, -1):
        rank = rev_pos + 1
        p_val, orig_idx = valid_pairs[rev_pos]
        raw_q = min(1.0, (family_size * p_val) / rank)
        running_min = min(running_min, raw_q)
        q_by_idx[orig_idx] = (running_min, rank)

    results: list[BHEntry] = []
    for idx, (disp, p_val) in enumerate(dispositions):
        if idx in q_by_idx:
            q_val, rank = q_by_idx[idx]
            results.append(
                {
                    "index": idx,
                    "disposition": disp,
                    "p_raw": p_val,
                    "q_bh": q_val,
                    "rank": rank,
                }
            )
        else:
            results.append(
                {
                    "index": idx,
                    "disposition": disp,
                    "p_raw": None,
                    "q_bh": None,
                    "rank": None,
                }
            )

    return {
        "family_size": family_size,
        "tested_count": len(valid_pairs),
        "missing_count": family_size - len(valid_pairs),
        "results": results,
    }


def _ar1_corr_matrix(k: int, rho: float) -> list[list[float]]:
    return [[rho ** abs(i - j) for j in range(k)] for i in range(k)]


def _normal_one_sided_p(z: float) -> float:
    return min(1.0, max(1e-300, 0.5 * math.erfc(z / math.sqrt(2.0))))


def _simulate_ar1_normal(rng: random.Random, k: int, rho: float) -> list[float]:
    if k <= 0:
        return []
    innov_sd = math.sqrt(max(0.0, 1.0 - rho * rho))
    xs = [rng.gauss(0.0, 1.0)]
    for _ in range(1, k):
        xs.append(rho * xs[-1] + innov_sd * rng.gauss(0.0, 1.0))
    return xs


def run_calibration_suite(seed: int = CALIBRATION_SEED) -> CalibrationSuite:
    """Run deterministic synthetic calibration for chi2, binning, Brown, CAMERA, and BH."""
    rng = random.Random(seed)

    chi2_benchmarks: list[Chi2BenchmarkRow] = []
    x_df4 = 9.487729036781154
    x_df6 = 12.591587243743977
    chi2_cases: list[tuple[float, float, float, str]] = [
        (0.5, 1.0, math.erfc(math.sqrt(0.25)), "series_df1"),
        (
            3.841458820694124,
            1.0,
            math.erfc(math.sqrt(3.841458820694124 / 2.0)),
            "cf_df1_alpha05",
        ),
        (1.0, 2.0, math.exp(-0.5), "series_df2"),
        (5.991464547107979, 2.0, math.exp(-5.991464547107979 / 2.0), "cf_df2_alpha05"),
        (2.0, 4.0, 2.0 * math.exp(-1.0), "series_df4"),
        (x_df4, 4.0, (1.0 + x_df4 / 2.0) * math.exp(-x_df4 / 2.0), "cf_df4_alpha05"),
        (
            x_df6,
            6.0,
            (1.0 + x_df6 / 2.0 + ((x_df6 / 2.0) ** 2) / 2.0) * math.exp(-x_df6 / 2.0),
            "cf_df6_alpha05",
        ),
    ]
    for x_val, df_val, exact_val, label in chi2_cases:
        obs = chi2_upper_tail(x_val, df_val)
        chi2_benchmarks.append(
            {
                "label": label,
                "x": x_val,
                "df": df_val,
                "computed": round(obs, 14),
                "exact": round(exact_val, 14),
                "abs_error": abs(obs - exact_val),
            }
        )

    synthetic_probes: list[dict[str, object]] = [
        {"probe_id": "cg01", "chrom": "chr1", "pos": 1000, "pval": 0.002},
        {"probe_id": "cg02", "chrom": "chr1", "pos": 1500, "pval": 0.004},
        {"probe_id": "cg03", "chrom": "chr1", "pos": 2500, "pval": None},
        {"probe_id": "cg04", "chrom": "chr1", "pos": 4000, "pval": float("nan")},
        {"probe_id": "cg05", "chrom": "chr1", "pos": 4400, "pval": 0.30, "masked": True},
        {"probe_id": "cg06", "chrom": "chr2", "pos": 100, "pval": 0.40},
        {"probe_id": "cg07", "chrom": "chr2", "pos": 700, "pval": 0.55},
    ]
    bins = bin_probes_to_regions(synthetic_probes, max_gap_bp=1000)
    region_pvals: list[float | None] = []
    for region in bins:
        obs_pvals = region["observed_pvals"]
        if not obs_pvals:
            region_pvals.append(None)
        else:
            corr = _ar1_corr_matrix(len(obs_pvals), 0.5)
            region_pvals.append(brown_region_test(obs_pvals, corr)["p_brown"])
    bh_summary = benjamini_hochberg(region_pvals)

    n_null_reps = 1500
    brown_scenarios: list[BrownCalibrationRow] = []
    for k in (3, 5, 10):
        for rho in (0.0, 0.3, 0.6, 0.85):
            corr = _ar1_corr_matrix(k, rho)
            brown_rejects = 0
            naive_rejects = 0
            last_res: BrownRegionResult | None = None
            for _ in range(n_null_reps):
                zs = _simulate_ar1_normal(rng, k, rho)
                pvals = [_normal_one_sided_p(z) for z in zs]
                res = brown_region_test(pvals, corr)
                last_res = res
                if res["p_brown"] < 0.05:
                    brown_rejects += 1
                if res["p_fisher_naive"] < 0.05:
                    naive_rejects += 1
            assert last_res is not None
            brown_scenarios.append(
                {
                    "probe_count": k,
                    "ar1_rho": rho,
                    "replicates": n_null_reps,
                    "scale_c": round(last_res["scale_c"], 6),
                    "effective_df": round(last_res["effective_df"], 6),
                    "brown_empirical_alpha_05": round(brown_rejects / n_null_reps, 4),
                    "naive_fisher_empirical_alpha_05": round(naive_rejects / n_null_reps, 4),
                }
            )

    n_cam_reps = 1000
    total_genes = 200
    set_size = 20
    set_indices = list(range(set_size))
    camera_scenarios: list[CameraCalibrationRow] = []
    for rho_g in (0.0, 0.05, 0.15, 0.25):
        cam_rejects = 0
        naive_rejects = 0
        vif_val = 1.0 + (set_size - 1) * rho_g
        common_sd = math.sqrt(rho_g)
        uniq_sd = math.sqrt(max(0.0, 1.0 - rho_g))
        for _ in range(n_cam_reps):
            shared = rng.gauss(0.0, 1.0)
            in_stats = [common_sd * shared + uniq_sd * rng.gauss(0.0, 1.0) for _ in range(set_size)]
            out_stats = [rng.gauss(0.0, 1.0) for _ in range(total_genes - set_size)]
            res = camera_competitive_test(in_stats + out_stats, set_indices, rho_g)
            if res["p_camera"] < 0.05:
                cam_rejects += 1
            if res["p_naive"] < 0.05:
                naive_rejects += 1
        camera_scenarios.append(
            {
                "gene_count": total_genes,
                "set_size": set_size,
                "mean_inter_gene_corr": rho_g,
                "vif": round(vif_val, 6),
                "replicates": n_cam_reps,
                "camera_empirical_alpha_05": round(cam_rejects / n_cam_reps, 4),
                "naive_empirical_alpha_05": round(naive_rejects / n_cam_reps, 4),
            }
        )

    return {
        "schema_version": 1,
        "scope": SCOPE_LABEL,
        "real_clinical_data": False,
        "promotes_t02_results": False,
        "seed": seed,
        "chi2_benchmarks": chi2_benchmarks,
        "spatial_binning_example": {
            "bins": bins,
            "full_family_bh": bh_summary,
        },
        "brown_null_calibration": brown_scenarios,
        "camera_null_calibration": camera_scenarios,
    }


def _expect_value_error(fn: Callable[[], object]) -> bool:
    try:
        fn()
    except ValueError:
        return True
    return False


def run_falsification_checks(calibration: CalibrationSuite) -> FalsificationReport:
    """Execute negative-control and fail-closed falsification checks."""
    checks: list[FalsificationCheck] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": passed, "detail": detail})

    record(
        "chi2_rejects_nonpositive_df",
        _expect_value_error(lambda: chi2_upper_tail(1.0, 0.0))
        and _expect_value_error(lambda: chi2_upper_tail(1.0, -2.0)),
        "df <= 0 raises ValueError",
    )
    record(
        "chi2_rejects_negative_or_nan_x",
        _expect_value_error(lambda: chi2_upper_tail(-0.1, 2.0))
        and _expect_value_error(lambda: chi2_upper_tail(float("nan"), 2.0)),
        "x < 0 or NaN raises ValueError",
    )

    record(
        "brown_rejects_invalid_pvals",
        _expect_value_error(lambda: brown_region_test([0.0, 0.5], [[1.0, 0.0], [0.0, 1.0]]))
        and _expect_value_error(lambda: brown_region_test([1.1, 0.5], [[1.0, 0.0], [0.0, 1.0]]))
        and _expect_value_error(
            lambda: brown_region_test([float("nan"), 0.5], [[1.0, 0.0], [0.0, 1.0]])
        ),
        "p <= 0, p > 1, and NaN raise ValueError",
    )
    record(
        "brown_rejects_malformed_corr_matrix",
        _expect_value_error(lambda: brown_region_test([0.1, 0.2], [[1.0, 0.2]]))
        and _expect_value_error(
            lambda: brown_region_test([0.1, 0.2], [[1.0, 0.2, 0.1], [0.2, 1.0, 0.1]])
        )
        and _expect_value_error(lambda: brown_region_test([0.1, 0.2], [[1.0, 1.05], [1.05, 1.0]]))
        and _expect_value_error(
            lambda: brown_region_test([0.1, 0.2], [[1.0, -1.05], [-1.05, 1.0]])
        ),
        "non-square, mismatched, or |rho| > 1 matrices raise ValueError",
    )
    record(
        "brown_rejects_non_psd_negative_variance",
        _expect_value_error(
            lambda: brown_region_test(
                [0.2, 0.3, 0.4],
                [[1.0, -0.9, -0.9], [-0.9, 1.0, -0.9], [-0.9, -0.9, 1.0]],
            )
        ),
        "impossible non-PSD correlation producing var_brown <= 0 raises ValueError",
    )
    record(
        "brown_rejects_non_psd_positive_variance_and_accepts_singular_psd",
        _expect_value_error(
            lambda: brown_region_test(
                [0.2, 0.3, 0.4],
                [[1.0, 0.9, 0.9], [0.9, 1.0, -0.9], [0.9, -0.9, 1.0]],
            )
        )
        and 0.0 < brown_region_test([0.05, 0.05], [[1.0, 1.0], [1.0, 1.0]])["p_brown"] <= 1.0,
        "non-PSD matrix with positive Brown variance fails closed while rank-1 PSD is accepted",
    )

    record(
        "camera_rejects_invalid_inputs",
        _expect_value_error(lambda: camera_competitive_test([1.0, 2.0, 3.0], [], 0.1))
        and _expect_value_error(lambda: camera_competitive_test([1.0, 2.0, 3.0], [0, 1, 2], 0.1))
        and _expect_value_error(lambda: camera_competitive_test([1.0, 2.0, 3.0], [0, 1], -1.0))
        and _expect_value_error(lambda: camera_competitive_test([1.0, 2.0, 3.0], [0, 3], 0.1)),
        "empty set, empty complement, VIF <= 0, and out-of-range index raise ValueError",
    )

    base_probes: list[dict[str, object]] = [
        {"probe_id": "p1", "chrom": "chr3", "pos": 100, "pval": 0.01},
        {"probe_id": "p2", "chrom": "chr3", "pos": 700, "pval": None},
        {"probe_id": "p3", "chrom": "chr1", "pos": 500, "pval": 0.05},
        {"probe_id": "p4", "chrom": "chr1", "pos": 2000, "pval": float("nan")},
    ]
    rev_probes = list(reversed(base_probes))
    bins_a = bin_probes_to_regions(base_probes, max_gap_bp=1000)
    bins_b = bin_probes_to_regions(rev_probes, max_gap_bp=1000)
    record(
        "binning_permutation_invariant_no_imputation",
        bins_a == bins_b
        and all(not b["imputed"] for b in bins_a)
        and bins_a[1]["observed_count"] == 0,
        "shuffling input probes yields identical bins and preserves all-missing bins",
    )

    bh_mixed = benjamini_hochberg([0.01, None, float("nan"), 0.04])
    record(
        "bh_preserves_none_nan_full_family",
        bh_mixed["family_size"] == 4
        and bh_mixed["tested_count"] == 2
        and bh_mixed["missing_count"] == 2
        and len(bh_mixed["results"]) == 4
        and bh_mixed["results"][1]["disposition"] == "missing_none"
        and bh_mixed["results"][2]["disposition"] == "missing_nan"
        and bh_mixed["results"][0]["q_bh"] == 0.04,
        "BH retains failed entries with explicit dispositions and full-family denominator m=4",
    )

    high_corr_brown = next(
        r
        for r in calibration["brown_null_calibration"]
        if r["probe_count"] == 10 and r["ar1_rho"] == 0.85
    )
    record(
        "brown_controls_correlated_null_vs_naive_fisher",
        high_corr_brown["naive_fisher_empirical_alpha_05"] > 0.15
        and high_corr_brown["brown_empirical_alpha_05"] <= 0.08,
        f"k=10,rho=0.85: brown={high_corr_brown['brown_empirical_alpha_05']} vs "
        f"naive={high_corr_brown['naive_fisher_empirical_alpha_05']}",
    )

    high_corr_cam = next(
        r for r in calibration["camera_null_calibration"] if r["mean_inter_gene_corr"] == 0.25
    )
    record(
        "camera_controls_correlated_null_vs_naive_t",
        high_corr_cam["naive_empirical_alpha_05"] > 0.20
        and high_corr_cam["camera_empirical_alpha_05"] <= 0.08,
        f"rho=0.25,m=20: camera={high_corr_cam['camera_empirical_alpha_05']} vs "
        f"naive={high_corr_cam['naive_empirical_alpha_05']}",
    )

    all_passed = all(item["passed"] for item in checks)
    return {
        "schema_version": 1,
        "scope": SCOPE_LABEL,
        "real_clinical_data": False,
        "promotes_t02_results": False,
        "all_passed": all_passed,
        "passed_count": sum(1 for item in checks if item["passed"]),
        "total_count": len(checks),
        "checks": checks,
    }


def render_readme(
    calibration: CalibrationSuite,
    falsification: FalsificationReport,
) -> str:
    """Render concise MD013-compliant (<= 80 chars/line) qualification summary."""
    lines = [
        "# T02 DMR and pathway calibration harness",
        "",
        "Date: 13 December 2026.",
        f"Scope: `{SCOPE_LABEL}`.",
        "No clinical data is read or fitted here.",
        "",
        "## Brown vs naive Fisher (null alpha=0.05)",
        "",
        "| k | AR(1) rho | Scale c | Eff df | Brown type I error | Naive type I error |",
        "| ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in calibration["brown_null_calibration"]:
        if row["probe_count"] in (3, 10) and row["ar1_rho"] in (0.0, 0.85):
            lines.append(
                f"| {row['probe_count']} | {row['ar1_rho']} | {row['scale_c']} | "
                f"{row['effective_df']} | {row['brown_empirical_alpha_05']} | "
                f"{row['naive_fisher_empirical_alpha_05']} |"
            )

    lines.extend(
        [
            "",
            "## CAMERA vs naive two-sample t-test (m=20, G=200)",
            "",
            "| Mean corr | VIF | CAMERA type I error | Naive type I error |",
            "| ---: | ---: | ---: | ---: |",
        ]
    )
    for row in calibration["camera_null_calibration"]:
        lines.append(
            f"| {row['mean_inter_gene_corr']} | {row['vif']} | "
            f"{row['camera_empirical_alpha_05']} | {row['naive_empirical_alpha_05']} |"
        )

    lines.extend(
        [
            "",
            "## Falsification summary",
            "",
            (
                f"- Checks passed: {falsification['passed_count']}/"
                f"{falsification['total_count']} "
                f"(all_passed={falsification['all_passed']})."
            ),
            "- Missing/masked probes stay explicit without imputation.",
            "- Full-family BH retains failed regions with explicit status.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_bundle(out_dir: Path) -> tuple[CalibrationSuite, FalsificationReport]:
    """Run calibration and falsification suites and write deterministic outputs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    calibration = run_calibration_suite()
    falsification = run_falsification_checks(calibration)
    if not falsification["all_passed"]:
        raise RuntimeError("One or more falsification checks failed")
    (out_dir / "calibration-suite.json").write_text(
        json.dumps(calibration, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "falsification-checks.json").write_text(
        json.dumps(falsification, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "README.md").write_text(render_readme(calibration, falsification), encoding="utf-8")
    return calibration, falsification


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / OUT_DIR_DEFAULT)
    args = parser.parse_args(argv)
    _, falsification = write_qualification_bundle(args.output)
    print(
        json.dumps(
            {
                "scope": SCOPE_LABEL,
                "output": str(args.output),
                "all_passed": falsification["all_passed"],
                "passed_count": falsification["passed_count"],
                "total_count": falsification["total_count"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
