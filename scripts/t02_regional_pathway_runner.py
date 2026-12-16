#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Hosted qualification and admitted-cohort runner for T02 regional DMR and CAMERA inference."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final, Literal, NoReturn, TypedDict, cast

import t02_regional_pathway_inference as t02_inf
from t02_dmr_pathway_harness import (
    BHResultSummary,
    benjamini_hochberg,
    bin_probes_to_regions,
    brown_region_test,
    camera_competitive_test,
)

SCHEMA_VERSION: Final[int] = 1
WORK_PACKAGE_ID: Final[str] = "WP-T02-REGIONAL-PATHWAY-01"
EXPECTED_PROTOCOL_SHA256: Final[str] = t02_inf.PROTOCOL_SHA256
DISCOVERY_COHORT_ID: Final[str] = "GSE97362"
DISCOVERY_CASES: Final[int] = 11
DISCOVERY_CONTROLS: Final[int] = 11
REPLICATION_COHORT_ID: Final[str] = "GSE116300"
REPLICATION_CASES: Final[int] = 9
REPLICATION_CONTROLS: Final[int] = 9
DEFAULT_BIN_MAX_GAP_BP: Final[int] = t02_inf.DEFAULT_REGIONAL_CONFIG["bin_max_gap_bp"]
DEFAULT_MIN_PROBES_PER_BIN: Final[int] = t02_inf.DEFAULT_REGIONAL_CONFIG["min_probes_per_bin"]
DEFAULT_BH_ALPHA: Final[float] = t02_inf.DEFAULT_REGIONAL_CONFIG["bh_alpha"]
MIN_PATHWAY_GENES: Final[int] = 3
HEX_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")


class FileDigestEntry(TypedDict):
    path: str
    bytes: int
    sha256: str


class QualificationReceipt(TypedDict):
    schema_version: int
    work_package_id: str
    mode: Literal["qualify"]
    promotes_t02_results: Literal[False]
    real_clinical_data: Literal[False]
    protocol_sha256: str
    strict_json_verified: Literal[True]
    json_files_verified: int
    freeze_dir: str
    calibration_dir: str
    file_count: int
    files: list[FileDigestEntry]


class ValidatedProbe(TypedDict):
    probe_id: str
    chrom: str
    pos: int
    pval: float | None
    masked: bool
    effect: float


class ValidatedGene(TypedDict):
    gene_id: str
    stat: float
    residuals: list[float] | None


class ValidatedPathway(TypedDict):
    pathway_id: str
    pathway_name: str
    gene_ids: list[str]


class ValidatedCohort(TypedDict):
    cohort_id: str
    cases: int
    controls: int
    probes: list[ValidatedProbe]
    genes: list[ValidatedGene]


class FrozenDiscoveryConfig(TypedDict):
    schema_version: int
    work_package_id: str
    scope: str
    config_origin: Literal["empirical_discovery_lock"]
    protocol_sha256: str
    discovery_cohort_id: str
    promotes_t02_results: Literal[False]
    ar1_rho_estimation_method: str
    inter_gene_corr_estimation_method: str
    regional: t02_inf.RegionalInferenceConfig
    pathway: t02_inf.PathwayInferenceConfig


class CohortRegionRow(TypedDict):
    region_id: str
    chrom: str
    start_bp: int
    end_bp: int
    probe_count: int
    observed_count: int
    missing_count: int
    disposition: str
    fisher_stat: float | None
    expected_stat: float | None
    var_independent: float | None
    var_brown: float | None
    scale_c: float | None
    effective_df: float | None
    scaled_stat: float | None
    p_brown: float | None
    p_fisher_naive: float | None
    q_bh: float | None


class CohortPathwayRow(TypedDict):
    pathway_id: str
    pathway_name: str
    gene_count: int
    set_size: int
    complement_size: int
    df: int
    mean_inter_gene_corr: float
    vif: float | None
    t_camera: float | None
    p_camera: float | None
    t_naive: float | None
    p_naive: float | None
    q_bh: float | None
    disposition: str


class CohortInferenceOutput(TypedDict):
    schema_version: int
    work_package_id: str
    cohort_id: str
    cases: int
    controls: int
    protocol_sha256: str
    promotes_t02_results: Literal[False]
    regions: list[CohortRegionRow]
    regional_bh: BHResultSummary
    pathways: list[CohortPathwayRow]
    pathway_bh: BHResultSummary


class RegionalTransferEntry(TypedDict):
    region_id: str
    discovery_p_brown: float | None
    discovery_q_bh: float | None
    replication_p_brown: float | None
    replication_q_bh: float | None
    replicated_nominal: bool
    replicated_bh: bool
    same_direction: None
    direction_denominator: Literal[0]


class PathwayTransferEntry(TypedDict):
    pathway_id: str
    pathway_name: str
    discovery_t_camera: float | None
    discovery_p_camera: float | None
    discovery_q_bh: float | None
    replication_t_camera: float | None
    replication_p_camera: float | None
    replication_q_bh: float | None
    same_direction: bool | None
    direction_denominator: int
    replicated_nominal: bool
    replicated_bh: bool


class TransferSummary(TypedDict):
    bh_alpha: float
    discovery_tested_regions: int
    replication_tested_regions: int
    matched_tested_regions: int
    nominal_replicated_regions: int
    bh_replicated_regions: int
    discovery_tested_pathways: int
    replication_tested_pathways: int
    matched_tested_pathways: int
    pathway_same_direction_count: int
    pathway_direction_denominator: int
    pathway_direction_concordance: float | None
    nominal_replicated_pathways: int
    bh_replicated_pathways: int


class TransferReceipt(TypedDict):
    schema_version: int
    work_package_id: str
    protocol_sha256: str
    discovery_cohort_id: str
    replication_cohort_id: str
    promotes_t02_results: Literal[False]
    requires_independent_receiving: Literal[True]
    summary: TransferSummary
    regional_transfer: list[RegionalTransferEntry]
    pathway_transfer: list[PathwayTransferEntry]


class CohortDescriptor(TypedDict):
    cohort_id: str
    cases: int
    controls: int


class ExecutionManifest(TypedDict):
    schema_version: int
    work_package_id: str
    mode: Literal["execute-admitted"]
    promotes_t02_results: Literal[False]
    requires_independent_receiving: Literal[True]
    protocol_sha256: str
    cohort_bundle_path: str
    cohort_bundle_sha256: str
    discovery_cohort: CohortDescriptor
    replication_cohort: CohortDescriptor
    frozen_regional_config: t02_inf.RegionalInferenceConfig
    frozen_pathway_config: t02_inf.PathwayInferenceConfig
    strict_json_verified: Literal[True]
    json_files_verified: int
    file_count: int
    files: list[FileDigestEntry]


def _reject_json_constant(token: str) -> NoReturn:
    raise ValueError(f"Non-standard JSON numeric token rejected: {token}")


def sanitize_json_value(value: object) -> object:
    """Recursively convert non-finite floats (NaN/Inf) to None for RFC 8259 JSON."""
    if isinstance(value, float):
        return None if not math.isfinite(value) else value
    if isinstance(value, Mapping):
        mapping_val = cast(Mapping[object, object], value)
        return {str(key): sanitize_json_value(item) for key, item in mapping_val.items()}
    if isinstance(value, (list, tuple)):
        seq_val = cast(Sequence[object], value)
        return [sanitize_json_value(item) for item in seq_val]
    return value


def dumps_strict_json(payload: object, *, indent: int | None = 2) -> str:
    """Serialize payload as strict RFC 8259 JSON with non-finite floats mapped to null."""
    sanitized = sanitize_json_value(payload)
    return json.dumps(sanitized, indent=indent, allow_nan=False)


def loads_strict_json(raw_text: str) -> object:
    """Parse strict RFC 8259 JSON, rejecting NaN, Infinity, and -Infinity."""
    return cast(object, json.loads(raw_text, parse_constant=_reject_json_constant))


def verify_strict_json_file(path: Path) -> object:
    """Verify a JSON file parses strictly without non-finite numeric constants."""
    return loads_strict_json(path.read_text(encoding="utf-8"))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _normalize_sha256_hex(value: object, name: str) -> str:
    if not isinstance(value, str) or HEX_SHA256_RE.fullmatch(value) is None:
        raise ValueError(f"{name} must be a 64-character hexadecimal SHA-256 string")
    return value.lower()


def _require_fresh_out_dir(out_dir: Path) -> None:
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing output directory: {out_dir}")


def _require_non_empty_str(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value.strip()


def _require_strict_int(
    value: object,
    name: str,
    *,
    min_value: int | None = None,
    exact: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer; got {value!r}")
    if min_value is not None and value < min_value:
        raise ValueError(f"{name} must be >= {min_value}; got {value}")
    if exact is not None and value != exact:
        raise ValueError(f"{name} must equal {exact}; got {value}")
    return value


def _require_finite_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite real number; got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be finite; got {value!r}")
    return numeric


def _require_mapping(value: object, name: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be a JSON object")
    raw_dict = cast(dict[object, object], value)
    return {str(key): item for key, item in raw_dict.items()}


def _require_list(value: object, name: str) -> list[object]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{name} must be a non-empty JSON array")
    return cast(list[object], value)


def _collect_verified_files(out_dir: Path) -> tuple[list[FileDigestEntry], int]:
    """Verify all JSON files under out_dir strictly and return sorted SHA-256 inventory."""
    entries: list[FileDigestEntry] = []
    json_count = 0
    for path in sorted(out_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix == ".json":
            verify_strict_json_file(path)
            json_count += 1
        raw = path.read_bytes()
        entries.append(
            {
                "path": path.relative_to(out_dir).as_posix(),
                "bytes": len(raw),
                "sha256": _sha256_bytes(raw),
            }
        )
    return entries, json_count


def _write_strict_json_file(path: Path, payload: object) -> None:
    path.write_text(dumps_strict_json(payload, indent=2) + "\n", encoding="utf-8")


def run_qualify(out_dir: Path, *, root: Path | None = None) -> QualificationReceipt:
    """Run T02 method freeze and synthetic calibration into a fresh output directory."""
    _require_fresh_out_dir(out_dir)
    repo_root = root if root is not None else Path(__file__).resolve().parents[1]
    out_dir.mkdir(parents=True, exist_ok=False)

    freeze_dir = out_dir / "freeze"
    calibration_dir = out_dir / "calibration"
    with contextlib.redirect_stdout(io.StringIO()):
        t02_inf.run_freeze_mode(argparse.Namespace(config=None, out_dir=freeze_dir))
        t02_inf.run_calibration_mode(argparse.Namespace(root=repo_root, output=calibration_dir))

    files, json_count = _collect_verified_files(out_dir)
    receipt: QualificationReceipt = {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "mode": "qualify",
        "promotes_t02_results": False,
        "real_clinical_data": False,
        "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
        "strict_json_verified": True,
        "json_files_verified": json_count,
        "freeze_dir": "freeze",
        "calibration_dir": "calibration",
        "file_count": len(files),
        "files": files,
    }
    receipt_path = out_dir / "qualification-receipt.json"
    _write_strict_json_file(receipt_path, receipt)
    verify_strict_json_file(receipt_path)
    return receipt


def _parse_pathways(raw_pathways: object) -> list[ValidatedPathway]:
    items = _require_list(raw_pathways, "pathways")
    pathways: list[ValidatedPathway] = []
    seen_ids: set[str] = set()
    for idx, raw_item in enumerate(items):
        entry = _require_mapping(raw_item, f"pathways[{idx}]")
        pathway_id = _require_non_empty_str(entry.get("pathway_id"), f"pathways[{idx}].pathway_id")
        if pathway_id in seen_ids:
            raise ValueError(f"Duplicate pathway_id: {pathway_id}")
        seen_ids.add(pathway_id)
        pathway_name = _require_non_empty_str(
            entry.get("pathway_name"), f"pathways[{idx}].pathway_name"
        )
        raw_gene_ids = _require_list(entry.get("gene_ids"), f"pathways[{idx}].gene_ids")
        gene_ids: list[str] = []
        seen_genes: set[str] = set()
        for g_idx, raw_gid in enumerate(raw_gene_ids):
            gid = _require_non_empty_str(raw_gid, f"pathways[{idx}].gene_ids[{g_idx}]")
            if gid not in seen_genes:
                seen_genes.add(gid)
                gene_ids.append(gid)
        pathways.append(
            {
                "pathway_id": pathway_id,
                "pathway_name": pathway_name,
                "gene_ids": gene_ids,
            }
        )
    return pathways


def _parse_probes(raw_probes: object, prefix: str) -> list[ValidatedProbe]:
    items = _require_list(raw_probes, f"{prefix}.probes")
    probes: list[ValidatedProbe] = []
    seen_ids: set[str] = set()
    for idx, raw_item in enumerate(items):
        entry = _require_mapping(raw_item, f"{prefix}.probes[{idx}]")
        probe_id = _require_non_empty_str(entry.get("probe_id"), f"{prefix}.probes[{idx}].probe_id")
        if probe_id in seen_ids:
            raise ValueError(f"Duplicate probe_id in {prefix}: {probe_id}")
        seen_ids.add(probe_id)
        chrom = _require_non_empty_str(entry.get("chrom"), f"{prefix}.probes[{idx}].chrom")
        pos = _require_strict_int(entry.get("pos"), f"{prefix}.probes[{idx}].pos", min_value=0)
        raw_masked = entry.get("masked", False)
        if not isinstance(raw_masked, bool):
            raise ValueError(f"{prefix}.probes[{idx}].masked must be a boolean")
        effect = _require_finite_float(entry.get("effect"), f"{prefix}.probes[{idx}].effect")
        raw_pval = entry.get("pval")
        pval: float | None
        if raw_masked or raw_pval is None:
            pval = None
        else:
            pval_f = _require_finite_float(raw_pval, f"{prefix}.probes[{idx}].pval")
            if pval_f <= 0.0 or pval_f > 1.0:
                raise ValueError(f"{prefix}.probes[{idx}].pval must be in (0, 1]; got {pval_f}")
            pval = pval_f
        probes.append(
            {
                "probe_id": probe_id,
                "chrom": chrom,
                "pos": pos,
                "pval": pval,
                "masked": raw_masked,
                "effect": effect,
            }
        )
    return probes


def _parse_genes(raw_genes: object, prefix: str) -> list[ValidatedGene]:
    items = _require_list(raw_genes, f"{prefix}.genes")
    genes: list[ValidatedGene] = []
    seen_ids: set[str] = set()
    residual_len: int | None = None
    for idx, raw_item in enumerate(items):
        entry = _require_mapping(raw_item, f"{prefix}.genes[{idx}]")
        gene_id = _require_non_empty_str(entry.get("gene_id"), f"{prefix}.genes[{idx}].gene_id")
        if gene_id in seen_ids:
            raise ValueError(f"Duplicate gene_id in {prefix}: {gene_id}")
        seen_ids.add(gene_id)
        stat = _require_finite_float(entry.get("stat"), f"{prefix}.genes[{idx}].stat")
        raw_residuals = entry.get("residuals")
        residuals: list[float] | None
        if raw_residuals is None:
            residuals = None
        else:
            res_list = _require_list(raw_residuals, f"{prefix}.genes[{idx}].residuals")
            if len(res_list) < 2:
                raise ValueError(f"{prefix}.genes[{idx}].residuals must have length >= 2")
            if residual_len is None:
                residual_len = len(res_list)
            elif len(res_list) != residual_len:
                raise ValueError(f"{prefix}.genes[{idx}].residuals length mismatch")
            residuals = [
                _require_finite_float(val, f"{prefix}.genes[{idx}].residuals[{r_idx}]")
                for r_idx, val in enumerate(res_list)
            ]
        genes.append({"gene_id": gene_id, "stat": stat, "residuals": residuals})
    return genes


def _parse_cohort(
    raw_cohort: object,
    *,
    label: str,
    expected_cohort_id: str,
    expected_cases: int,
    expected_controls: int,
) -> ValidatedCohort:
    cohort = _require_mapping(raw_cohort, label)
    cohort_id = _require_non_empty_str(cohort.get("cohort_id"), f"{label}.cohort_id")
    if cohort_id != expected_cohort_id:
        raise ValueError(f"{label}.cohort_id must be {expected_cohort_id!r}; got {cohort_id!r}")
    cases = _require_strict_int(cohort.get("cases"), f"{label}.cases", exact=expected_cases)
    controls = _require_strict_int(
        cohort.get("controls"), f"{label}.controls", exact=expected_controls
    )
    probes = _parse_probes(cohort.get("probes"), label)
    genes = _parse_genes(cohort.get("genes"), label)
    return {
        "cohort_id": cohort_id,
        "cases": cases,
        "controls": controls,
        "probes": probes,
        "genes": genes,
    }


def _pearson_corr(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    if len(xs) < 2:
        return None
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    sxx = sum((x - mean_x) ** 2 for x in xs)
    syy = sum((y - mean_y) ** 2 for y in ys)
    if sxx <= 0.0 or syy <= 0.0:
        return None
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    return max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy)))


def _clamp_corr(value: float) -> float:
    return max(0.0, min(0.99, value))


def estimate_discovery_ar1_rho(
    discovery_probes: Sequence[ValidatedProbe],
    *,
    bin_max_gap_bp: int = DEFAULT_BIN_MAX_GAP_BP,
) -> float:
    """Estimate lag-1 AR(1) spatial correlation strictly from discovery probes."""
    bins = bin_probes_to_regions(discovery_probes, max_gap_bp=bin_max_gap_bp)
    effect_by_id = {probe["probe_id"]: probe["effect"] for probe in discovery_probes}
    xs: list[float] = []
    ys: list[float] = []
    for region in bins:
        obs_ids = region["observed_probe_ids"]
        for idx in range(len(obs_ids) - 1):
            xs.append(effect_by_id[obs_ids[idx]])
            ys.append(effect_by_id[obs_ids[idx + 1]])
    raw_corr = _pearson_corr(xs, ys)
    return _clamp_corr(0.0 if raw_corr is None else raw_corr)


def estimate_discovery_inter_gene_corr(
    discovery_genes: Sequence[ValidatedGene],
    pathways: Sequence[ValidatedPathway],
) -> tuple[float, str]:
    """Estimate CAMERA mean inter-gene correlation strictly from discovery inputs."""
    gene_by_id = {gene["gene_id"]: gene for gene in discovery_genes}
    has_all_residuals = all(gene["residuals"] is not None for gene in discovery_genes)

    if has_all_residuals:
        pair_corrs: list[float] = []
        for pathway in pathways:
            mapped = [gene_by_id[gid] for gid in pathway["gene_ids"] if gid in gene_by_id]
            if len(mapped) < MIN_PATHWAY_GENES:
                continue
            for i in range(len(mapped)):
                res_i = mapped[i]["residuals"]
                assert res_i is not None
                for j in range(i + 1, len(mapped)):
                    res_j = mapped[j]["residuals"]
                    assert res_j is not None
                    corr = _pearson_corr(res_i, res_j)
                    if corr is not None:
                        pair_corrs.append(corr)
        mean_corr = sum(pair_corrs) / len(pair_corrs) if pair_corrs else 0.0
        return _clamp_corr(mean_corr), "discovery_pathway_residual_pairwise_pearson"

    groups: list[list[float]] = []
    for pathway in pathways:
        stats = [gene_by_id[gid]["stat"] for gid in pathway["gene_ids"] if gid in gene_by_id]
        if len(stats) >= MIN_PATHWAY_GENES:
            groups.append(stats)
    if len(groups) < 2:
        return 0.0, "discovery_pathway_stat_icc"

    total_n = sum(len(group) for group in groups)
    grand_mean = sum(sum(group) for group in groups) / total_n
    ssb = sum(len(group) * ((sum(group) / len(group) - grand_mean) ** 2) for group in groups)
    ssw = sum(sum((val - (sum(group) / len(group))) ** 2 for val in group) for group in groups)
    k = len(groups)
    msb = ssb / (k - 1)
    msw = ssw / (total_n - k)
    n0 = (total_n - sum(len(group) ** 2 for group in groups) / total_n) / (k - 1)
    denom = msb + (n0 - 1.0) * msw
    icc = (msb - msw) / denom if denom > 0.0 else 0.0
    return _clamp_corr(icc), "discovery_pathway_stat_icc"


def freeze_discovery_config(
    discovery: ValidatedCohort,
    pathways: Sequence[ValidatedPathway],
) -> FrozenDiscoveryConfig:
    """Lock AR(1) rho and CAMERA correlation strictly from discovery cohort inputs."""
    ar1_rho = estimate_discovery_ar1_rho(discovery["probes"], bin_max_gap_bp=DEFAULT_BIN_MAX_GAP_BP)
    mean_corr, corr_method = estimate_discovery_inter_gene_corr(discovery["genes"], pathways)
    regional_cfg = t02_inf.validate_regional_config(
        {
            "bin_max_gap_bp": DEFAULT_BIN_MAX_GAP_BP,
            "min_probes_per_bin": DEFAULT_MIN_PROBES_PER_BIN,
            "ar1_rho": ar1_rho,
            "bh_alpha": DEFAULT_BH_ALPHA,
        }
    )
    pathway_cfg = t02_inf.validate_pathway_config(
        {
            "mean_inter_gene_corr": mean_corr,
            "bh_alpha": DEFAULT_BH_ALPHA,
        }
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "scope": "T02 discovery-locked empirical inference parameters",
        "config_origin": "empirical_discovery_lock",
        "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
        "discovery_cohort_id": discovery["cohort_id"],
        "promotes_t02_results": False,
        "ar1_rho_estimation_method": "discovery_within_bin_adjacent_effect_pearson",
        "inter_gene_corr_estimation_method": corr_method,
        "regional": regional_cfg,
        "pathway": pathway_cfg,
    }


def _execute_cohort_inference(
    cohort: ValidatedCohort,
    pathways: Sequence[ValidatedPathway],
    regional_cfg: t02_inf.RegionalInferenceConfig,
    pathway_cfg: t02_inf.PathwayInferenceConfig,
) -> CohortInferenceOutput:
    """Execute Brown DMR and CAMERA pathway inference with full-family BH on one cohort."""
    bins = bin_probes_to_regions(cohort["probes"], max_gap_bp=regional_cfg["bin_max_gap_bp"])
    rho = regional_cfg["ar1_rho"]
    min_probes = regional_cfg["min_probes_per_bin"]

    region_rows: list[CohortRegionRow] = []
    region_pvals: list[float | None] = []
    for region in bins:
        if region["observed_count"] >= min_probes:
            obs_pvals = region["observed_pvals"]
            k = len(obs_pvals)
            corr = [[rho ** abs(i - j) for j in range(k)] for i in range(k)]
            brown = brown_region_test(obs_pvals, corr)
            region_pvals.append(brown["p_brown"])
            region_rows.append(
                {
                    "region_id": region["region_id"],
                    "chrom": region["chrom"],
                    "start_bp": region["start_bp"],
                    "end_bp": region["end_bp"],
                    "probe_count": region["probe_count"],
                    "observed_count": region["observed_count"],
                    "missing_count": region["missing_count"],
                    "disposition": "tested",
                    "fisher_stat": brown["fisher_stat"],
                    "expected_stat": brown["expected_stat"],
                    "var_independent": brown["var_independent"],
                    "var_brown": brown["var_brown"],
                    "scale_c": brown["scale_c"],
                    "effective_df": brown["effective_df"],
                    "scaled_stat": brown["scaled_stat"],
                    "p_brown": brown["p_brown"],
                    "p_fisher_naive": brown["p_fisher_naive"],
                    "q_bh": None,
                }
            )
        else:
            region_pvals.append(None)
            region_rows.append(
                {
                    "region_id": region["region_id"],
                    "chrom": region["chrom"],
                    "start_bp": region["start_bp"],
                    "end_bp": region["end_bp"],
                    "probe_count": region["probe_count"],
                    "observed_count": region["observed_count"],
                    "missing_count": region["missing_count"],
                    "disposition": "held_insufficient_probes",
                    "fisher_stat": None,
                    "expected_stat": None,
                    "var_independent": None,
                    "var_brown": None,
                    "scale_c": None,
                    "effective_df": None,
                    "scaled_stat": None,
                    "p_brown": None,
                    "p_fisher_naive": None,
                    "q_bh": None,
                }
            )

    regional_bh = benjamini_hochberg(region_pvals)
    for row, bh_entry in zip(region_rows, regional_bh["results"], strict=True):
        row["q_bh"] = bh_entry["q_bh"]

    gene_index = {gene["gene_id"]: idx for idx, gene in enumerate(cohort["genes"])}
    gene_stats = [gene["stat"] for gene in cohort["genes"]]
    mean_corr = pathway_cfg["mean_inter_gene_corr"]

    pathway_rows: list[CohortPathwayRow] = []
    pathway_pvals: list[float | None] = []
    for pathway in pathways:
        set_indices = [gene_index[gid] for gid in pathway["gene_ids"] if gid in gene_index]
        if (
            len(gene_stats) >= MIN_PATHWAY_GENES
            and len(set_indices) >= MIN_PATHWAY_GENES
            and len(set_indices) < len(gene_stats)
        ):
            cam = camera_competitive_test(gene_stats, set_indices, mean_corr)
            pathway_pvals.append(cam["p_camera"])
            pathway_rows.append(
                {
                    "pathway_id": pathway["pathway_id"],
                    "pathway_name": pathway["pathway_name"],
                    "gene_count": cam["gene_count"],
                    "set_size": cam["set_size"],
                    "complement_size": cam["complement_size"],
                    "df": cam["df"],
                    "mean_inter_gene_corr": cam["mean_inter_gene_corr"],
                    "vif": cam["vif"],
                    "t_camera": cam["t_camera"],
                    "p_camera": cam["p_camera"],
                    "t_naive": cam["t_naive"],
                    "p_naive": cam["p_naive"],
                    "q_bh": None,
                    "disposition": "tested",
                }
            )
        else:
            pathway_pvals.append(None)
            pathway_rows.append(
                {
                    "pathway_id": pathway["pathway_id"],
                    "pathway_name": pathway["pathway_name"],
                    "gene_count": len(gene_stats),
                    "set_size": len(set_indices),
                    "complement_size": len(gene_stats) - len(set_indices),
                    "df": 0,
                    "mean_inter_gene_corr": mean_corr,
                    "vif": None,
                    "t_camera": None,
                    "p_camera": None,
                    "t_naive": None,
                    "p_naive": None,
                    "q_bh": None,
                    "disposition": "held_insufficient_genes",
                }
            )

    pathway_bh = benjamini_hochberg(pathway_pvals)
    for p_row, p_bh_entry in zip(pathway_rows, pathway_bh["results"], strict=True):
        p_row["q_bh"] = p_bh_entry["q_bh"]

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "cohort_id": cohort["cohort_id"],
        "cases": cohort["cases"],
        "controls": cohort["controls"],
        "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
        "promotes_t02_results": False,
        "regions": region_rows,
        "regional_bh": regional_bh,
        "pathways": pathway_rows,
        "pathway_bh": pathway_bh,
    }


def _build_transfer_receipt(
    discovery: CohortInferenceOutput,
    replication: CohortInferenceOutput,
    *,
    bh_alpha: float,
) -> TransferReceipt:
    """Summarize discovery-to-replication concordance for Brown DMR and CAMERA."""
    rep_regions = {row["region_id"]: row for row in replication["regions"]}
    regional_transfer: list[RegionalTransferEntry] = []
    matched_tested_regions = 0
    nominal_rep_regions = 0
    bh_rep_regions = 0

    for d_reg in discovery["regions"]:
        r_reg = rep_regions.get(d_reg["region_id"])
        rep_p = r_reg["p_brown"] if r_reg is not None else None
        rep_q = r_reg["q_bh"] if r_reg is not None else None
        both_tested = d_reg["p_brown"] is not None and rep_p is not None
        rep_nominal = both_tested and rep_p is not None and rep_p <= bh_alpha
        rep_bh = both_tested and rep_q is not None and rep_q <= bh_alpha
        if both_tested:
            matched_tested_regions += 1
        if rep_nominal:
            nominal_rep_regions += 1
        if rep_bh:
            bh_rep_regions += 1
        regional_transfer.append(
            {
                "region_id": d_reg["region_id"],
                "discovery_p_brown": d_reg["p_brown"],
                "discovery_q_bh": d_reg["q_bh"],
                "replication_p_brown": rep_p,
                "replication_q_bh": rep_q,
                "replicated_nominal": rep_nominal,
                "replicated_bh": rep_bh,
                "same_direction": None,
                "direction_denominator": 0,
            }
        )

    rep_pathways = {row["pathway_id"]: row for row in replication["pathways"]}
    pathway_transfer: list[PathwayTransferEntry] = []
    matched_tested_pathways = 0
    same_dir_count = 0
    dir_denom = 0
    nominal_rep_pathways = 0
    bh_rep_pathways = 0

    for d_path in discovery["pathways"]:
        r_path = rep_pathways.get(d_path["pathway_id"])
        rep_t = r_path["t_camera"] if r_path is not None else None
        rep_p = r_path["p_camera"] if r_path is not None else None
        rep_q = r_path["q_bh"] if r_path is not None else None
        both_tested = (
            d_path["t_camera"] is not None
            and d_path["p_camera"] is not None
            and rep_t is not None
            and rep_p is not None
        )
        same_direction: bool | None
        entry_denom: int
        if both_tested and d_path["t_camera"] is not None and rep_t is not None:
            matched_tested_pathways += 1
            same_direction = (d_path["t_camera"] > 0.0) == (rep_t > 0.0)
            entry_denom = 1
            dir_denom += 1
            if same_direction:
                same_dir_count += 1
        else:
            same_direction = None
            entry_denom = 0
        rep_nominal = both_tested and rep_p is not None and rep_p <= bh_alpha
        rep_bh = both_tested and rep_q is not None and rep_q <= bh_alpha
        if rep_nominal:
            nominal_rep_pathways += 1
        if rep_bh:
            bh_rep_pathways += 1
        pathway_transfer.append(
            {
                "pathway_id": d_path["pathway_id"],
                "pathway_name": d_path["pathway_name"],
                "discovery_t_camera": d_path["t_camera"],
                "discovery_p_camera": d_path["p_camera"],
                "discovery_q_bh": d_path["q_bh"],
                "replication_t_camera": rep_t,
                "replication_p_camera": rep_p,
                "replication_q_bh": rep_q,
                "same_direction": same_direction,
                "direction_denominator": entry_denom,
                "replicated_nominal": rep_nominal,
                "replicated_bh": rep_bh,
            }
        )

    concordance = same_dir_count / dir_denom if dir_denom > 0 else None
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
        "discovery_cohort_id": discovery["cohort_id"],
        "replication_cohort_id": replication["cohort_id"],
        "promotes_t02_results": False,
        "requires_independent_receiving": True,
        "summary": {
            "bh_alpha": bh_alpha,
            "discovery_tested_regions": discovery["regional_bh"]["tested_count"],
            "replication_tested_regions": replication["regional_bh"]["tested_count"],
            "matched_tested_regions": matched_tested_regions,
            "nominal_replicated_regions": nominal_rep_regions,
            "bh_replicated_regions": bh_rep_regions,
            "discovery_tested_pathways": discovery["pathway_bh"]["tested_count"],
            "replication_tested_pathways": replication["pathway_bh"]["tested_count"],
            "matched_tested_pathways": matched_tested_pathways,
            "pathway_same_direction_count": same_dir_count,
            "pathway_direction_denominator": dir_denom,
            "pathway_direction_concordance": concordance,
            "nominal_replicated_pathways": nominal_rep_pathways,
            "bh_replicated_pathways": bh_rep_pathways,
        },
        "regional_transfer": regional_transfer,
        "pathway_transfer": pathway_transfer,
    }


def run_execute_admitted(
    cohort_bundle: Path,
    expected_sha256: str,
    out_dir: Path,
    *,
    protocol_sha256: str = EXPECTED_PROTOCOL_SHA256,
) -> ExecutionManifest:
    """Execute admitted GSE97362/GSE116300 T02 inference with discovery-locked parameters."""
    _require_fresh_out_dir(out_dir)
    expected_hex = _normalize_sha256_hex(expected_sha256, "expected_sha256")
    requested_protocol = _normalize_sha256_hex(protocol_sha256, "protocol_sha256")
    if requested_protocol != EXPECTED_PROTOCOL_SHA256:
        raise ValueError(
            f"protocol_sha256 mismatch: expected {EXPECTED_PROTOCOL_SHA256}, "
            f"got {requested_protocol}"
        )
    if not cohort_bundle.is_file():
        raise FileNotFoundError(f"Cohort bundle file not found: {cohort_bundle}")

    raw_bytes = cohort_bundle.read_bytes()
    actual_sha256 = _sha256_bytes(raw_bytes)
    if actual_sha256 != expected_hex:
        raise ValueError(
            f"Cohort bundle SHA-256 mismatch: expected {expected_hex}, got {actual_sha256}"
        )

    bundle = _require_mapping(loads_strict_json(raw_bytes.decode("utf-8")), "cohort_bundle")
    if bundle.get("cohort_admission_approved") is not True:
        raise ValueError("cohort_admission_approved must be explicitly true before execution")
    bundle_protocol = _normalize_sha256_hex(bundle.get("protocol_sha256"), "bundle.protocol_sha256")
    if bundle_protocol != EXPECTED_PROTOCOL_SHA256:
        raise ValueError(
            f"Bundle protocol_sha256 mismatch: expected {EXPECTED_PROTOCOL_SHA256}, "
            f"got {bundle_protocol}"
        )

    pathways = _parse_pathways(bundle.get("pathways"))
    discovery = _parse_cohort(
        bundle.get("discovery"),
        label="discovery",
        expected_cohort_id=DISCOVERY_COHORT_ID,
        expected_cases=DISCOVERY_CASES,
        expected_controls=DISCOVERY_CONTROLS,
    )
    # Lock empirical correlation parameters strictly from discovery BEFORE inspecting replication.
    frozen_config = freeze_discovery_config(discovery, pathways)

    replication = _parse_cohort(
        bundle.get("replication"),
        label="replication",
        expected_cohort_id=REPLICATION_COHORT_ID,
        expected_cases=REPLICATION_CASES,
        expected_controls=REPLICATION_CONTROLS,
    )

    discovery_results = _execute_cohort_inference(
        discovery, pathways, frozen_config["regional"], frozen_config["pathway"]
    )
    replication_results = _execute_cohort_inference(
        replication, pathways, frozen_config["regional"], frozen_config["pathway"]
    )
    transfer_receipt = _build_transfer_receipt(
        discovery_results,
        replication_results,
        bh_alpha=frozen_config["regional"]["bh_alpha"],
    )

    out_dir.mkdir(parents=True, exist_ok=False)
    _write_strict_json_file(out_dir / "frozen-discovery-config.json", frozen_config)
    _write_strict_json_file(out_dir / "discovery-results.json", discovery_results)
    _write_strict_json_file(out_dir / "replication-results.json", replication_results)
    _write_strict_json_file(out_dir / "transfer-receipt.json", transfer_receipt)

    files, json_count = _collect_verified_files(out_dir)
    manifest: ExecutionManifest = {
        "schema_version": SCHEMA_VERSION,
        "work_package_id": WORK_PACKAGE_ID,
        "mode": "execute-admitted",
        "promotes_t02_results": False,
        "requires_independent_receiving": True,
        "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
        "cohort_bundle_path": str(cohort_bundle),
        "cohort_bundle_sha256": actual_sha256,
        "discovery_cohort": {
            "cohort_id": discovery["cohort_id"],
            "cases": discovery["cases"],
            "controls": discovery["controls"],
        },
        "replication_cohort": {
            "cohort_id": replication["cohort_id"],
            "cases": replication["cases"],
            "controls": replication["controls"],
        },
        "frozen_regional_config": frozen_config["regional"],
        "frozen_pathway_config": frozen_config["pathway"],
        "strict_json_verified": True,
        "json_files_verified": json_count,
        "file_count": len(files),
        "files": files,
    }
    manifest_path = out_dir / "execution-manifest.json"
    _write_strict_json_file(manifest_path, manifest)
    verify_strict_json_file(manifest_path)
    return manifest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    qualify_parser = subparsers.add_parser(
        "qualify",
        help="Run T02 freeze and synthetic calibration and emit qualification-receipt.json",
    )
    qualify_parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Fresh output directory for qualification outputs",
    )
    qualify_parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Optional repository root override for calibration reference checks",
    )

    exec_parser = subparsers.add_parser(
        "execute-admitted",
        help="Run discovery-locked Brown DMR and CAMERA inference on an admitted cohort bundle",
    )
    exec_parser.add_argument(
        "--cohort-bundle",
        type=Path,
        required=True,
        help="Path to admitted cohort bundle JSON",
    )
    exec_parser.add_argument(
        "--expected-sha256",
        type=str,
        required=True,
        help="Expected 64-character SHA-256 hex digest of the cohort bundle",
    )
    exec_parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Fresh output directory for admitted execution outputs",
    )
    exec_parser.add_argument(
        "--protocol-sha256",
        type=str,
        default=EXPECTED_PROTOCOL_SHA256,
        help="Expected frozen CpG protocol SHA-256 hex digest",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "qualify":
            receipt = run_qualify(args.out_dir, root=args.root)
            print(
                dumps_strict_json(
                    {
                        "mode": receipt["mode"],
                        "promotes_t02_results": receipt["promotes_t02_results"],
                        "protocol_sha256": receipt["protocol_sha256"],
                        "file_count": receipt["file_count"],
                        "out_dir": str(args.out_dir),
                    },
                    indent=None,
                )
            )
            return 0

        manifest = run_execute_admitted(
            args.cohort_bundle,
            args.expected_sha256,
            args.out_dir,
            protocol_sha256=args.protocol_sha256,
        )
        print(
            dumps_strict_json(
                {
                    "mode": manifest["mode"],
                    "promotes_t02_results": manifest["promotes_t02_results"],
                    "protocol_sha256": manifest["protocol_sha256"],
                    "cohort_bundle_sha256": manifest["cohort_bundle_sha256"],
                    "file_count": manifest["file_count"],
                    "out_dir": str(args.out_dir),
                },
                indent=None,
            )
        )
        return 0
    except (FileExistsError, FileNotFoundError, OSError, RuntimeError, ValueError) as exc:
        print(f"t02_regional_pathway_runner error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
