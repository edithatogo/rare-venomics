#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthetic T02 regional/pathway qualification; empirical execution remains held."""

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


class FrozenRegionDefinition(TypedDict):
    region_id: str
    chrom: str
    start: int
    end: int
    probe_ids: list[str]
    probe_positions: list[int]
    discovery_probe_count: int
    discovery_observed_count: int


class FrozenDiscoveryConfig(TypedDict):
    schema_version: int
    work_package_id: str
    scope: str
    config_origin: Literal["synthetic_discovery_lock"]
    protocol_sha256: str
    discovery_cohort_id: str
    promotes_t02_results: Literal[False]
    scientific_admission: Literal[False]
    synthetic_roundtrip_fixture: Literal[True]
    ar1_rho_estimation_method: str
    inter_gene_corr_estimation_method: str
    regional: t02_inf.RegionalInferenceConfig
    pathway: t02_inf.PathwayInferenceConfig
    frozen_regions: list[FrozenRegionDefinition]
    frozen_gene_ids: list[str]
    frozen_pathways: list[ValidatedPathway]


class CohortRegionRow(TypedDict):
    region_id: str
    chrom: str
    start_bp: int
    end_bp: int
    discovery_probe_count: int
    replication_probe_count: int | None
    probe_count: int
    observed_count: int
    missing_count: int
    present_probe_ids: list[str]
    missing_probe_ids: list[str]
    status: str
    disposition: str
    fisher_stat: float | None
    expected_stat: float | None
    var_independent: float | None
    var_brown: float | None
    scale_c: float | None
    effective_df: float | None
    scaled_stat: float | None
    p_brown: float | None
    p_value: float | None
    p_fisher_naive: float | None
    q_bh: float | None
    bh_q_value: float | None


class CohortPathwayRow(TypedDict):
    pathway_id: str
    pathway_name: str
    gene_count: int
    set_size: int
    complement_size: int
    missing_set_size: int
    missing_complement_size: int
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
    scientific_admission: Literal[False]
    synthetic_roundtrip_fixture: Literal[True]
    total_regions: int
    tested_regions: int
    held_regions: int
    regions: list[CohortRegionRow]
    regional_bh: BHResultSummary
    missing_frozen_gene_ids: list[str]
    excluded_extra_gene_count: int
    pathways: list[CohortPathwayRow]
    pathway_bh: BHResultSummary


class RegionalTransferEntry(TypedDict):
    region_id: str
    status: str
    discovery_probe_count: int
    replication_probe_count: int
    missing_probe_ids: list[str]
    discovery_p_brown: float | None
    discovery_q_bh: float | None
    replication_p_brown: float | None
    replication_q_bh: float | None
    p_value: float | None
    bh_q_value: float | None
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
    total_regions: int
    tested_regions: int
    held_regions: int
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
    scientific_admission: Literal[False]
    synthetic_roundtrip_fixture: Literal[True]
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
    mode: Literal["qualify-synthetic"]
    result_scope: Literal["synthetic_qualification_only"]
    synthetic_roundtrip_fixture: Literal[True]
    scientific_admission: Literal[False]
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


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def loads_strict_json(raw_text: str) -> object:
    """Reject duplicate keys and non-finite constants before interpreting a bundle."""
    return cast(
        object,
        json.loads(raw_text, parse_constant=_reject_json_constant, object_pairs_hook=_unique_keys),
    )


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


def freeze_discovery_regions(
    discovery_probes: Sequence[ValidatedProbe],
    *,
    bin_max_gap_bp: int = DEFAULT_BIN_MAX_GAP_BP,
) -> list[FrozenRegionDefinition]:
    """Freeze deterministic genomic RegionBin definitions strictly from discovery probes."""
    bins = bin_probes_to_regions(discovery_probes, max_gap_bp=bin_max_gap_bp)
    probe_by_id = {probe["probe_id"]: probe for probe in discovery_probes}
    frozen: list[FrozenRegionDefinition] = []
    for region in bins:
        member_ids = set(region["observed_probe_ids"]) | set(region["missing_probe_ids"])
        ordered_ids = sorted(
            member_ids,
            key=lambda pid: (probe_by_id[pid]["pos"], pid),
        )
        frozen.append(
            {
                "region_id": region["region_id"],
                "chrom": region["chrom"],
                "start": region["start_bp"],
                "end": region["end_bp"],
                "probe_ids": ordered_ids,
                "probe_positions": [probe_by_id[pid]["pos"] for pid in ordered_ids],
                "discovery_probe_count": region["probe_count"],
                "discovery_observed_count": region["observed_count"],
            }
        )
    return frozen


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
    total_genes = len(discovery_genes)
    eligible_groups: list[list[ValidatedGene]] = []
    for pathway in pathways:
        mapped = [gene_by_id[gid] for gid in pathway["gene_ids"] if gid in gene_by_id]
        if len(mapped) >= MIN_PATHWAY_GENES and len(mapped) < total_genes:
            eligible_groups.append(mapped)

    if eligible_groups and all(
        gene["residuals"] is not None for group in eligible_groups for gene in group
    ):
        pair_corrs: list[float] = []
        for group in eligible_groups:
            for i in range(len(group)):
                res_i = group[i]["residuals"]
                assert res_i is not None
                for j in range(i + 1, len(group)):
                    res_j = group[j]["residuals"]
                    assert res_j is not None
                    corr = _pearson_corr(res_i, res_j)
                    if corr is not None:
                        pair_corrs.append(corr)
        mean_corr = sum(pair_corrs) / len(pair_corrs) if pair_corrs else 0.0
        return _clamp_corr(mean_corr), "discovery_pathway_residual_pairwise_pearson"

    stat_groups = [[gene["stat"] for gene in group] for group in eligible_groups]
    if len(stat_groups) < 2:
        return 0.0, "discovery_pathway_stat_icc"

    total_n = sum(len(group) for group in stat_groups)
    grand_mean = sum(sum(group) for group in stat_groups) / total_n
    ssb = sum(len(group) * ((sum(group) / len(group) - grand_mean) ** 2) for group in stat_groups)
    ssw = sum(sum((val - (sum(group) / len(group))) ** 2 for val in group) for group in stat_groups)
    k = len(stat_groups)
    msb = ssb / (k - 1)
    msw = ssw / (total_n - k)
    n0 = (total_n - sum(len(group) ** 2 for group in stat_groups) / total_n) / (k - 1)
    denom = msb + (n0 - 1.0) * msw
    icc = (msb - msw) / denom if denom > 0.0 else 0.0
    return _clamp_corr(icc), "discovery_pathway_stat_icc"


def freeze_discovery_config(
    discovery: ValidatedCohort,
    pathways: Sequence[ValidatedPathway],
) -> FrozenDiscoveryConfig:
    """Lock AR(1) rho, CAMERA correlation, and RegionBins strictly from discovery."""
    frozen_regions = freeze_discovery_regions(
        discovery["probes"], bin_max_gap_bp=DEFAULT_BIN_MAX_GAP_BP
    )
    ar1_rho = estimate_discovery_ar1_rho(discovery["probes"], bin_max_gap_bp=DEFAULT_BIN_MAX_GAP_BP)
    measured = {gene["gene_id"] for gene in discovery["genes"]}
    # Freeze the measured set and the universe defining its competitive complement.
    # An annotation that only appears in replication must never enter either.
    frozen_pathways: list[ValidatedPathway] = [
        {
            "pathway_id": path["pathway_id"],
            "pathway_name": path["pathway_name"],
            "gene_ids": sorted(measured.intersection(path["gene_ids"])),
        }
        for path in pathways
    ]
    mean_corr, corr_method = estimate_discovery_inter_gene_corr(discovery["genes"], frozen_pathways)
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
        "scope": "T02 synthetic discovery-locked parameters",
        "config_origin": "synthetic_discovery_lock",
        "protocol_sha256": EXPECTED_PROTOCOL_SHA256,
        "discovery_cohort_id": discovery["cohort_id"],
        "promotes_t02_results": False,
        "scientific_admission": False,
        "synthetic_roundtrip_fixture": True,
        "ar1_rho_estimation_method": "discovery_within_bin_adjacent_effect_pearson",
        "inter_gene_corr_estimation_method": corr_method,
        "regional": regional_cfg,
        "pathway": pathway_cfg,
        "frozen_regions": frozen_regions,
        "frozen_gene_ids": sorted(measured),
        "frozen_pathways": frozen_pathways,
    }


def _execute_cohort_inference(
    cohort: ValidatedCohort,
    config: FrozenDiscoveryConfig,
    *,
    is_replication: bool,
) -> CohortInferenceOutput:
    """Execute Brown DMR on frozen discovery regions and CAMERA with full-family BH."""
    regional_cfg = config["regional"]
    pathway_cfg = config["pathway"]
    frozen_regions = config["frozen_regions"]
    probe_by_id = {probe["probe_id"]: probe for probe in cohort["probes"]}
    rho = regional_cfg["ar1_rho"]
    min_probes = regional_cfg["min_probes_per_bin"]

    region_rows: list[CohortRegionRow] = []
    region_pvals: list[float | None] = []
    for region in frozen_regions:
        present_ids: list[str] = []
        present_indices: list[int] = []
        obs_pvals: list[float] = []
        missing_ids: list[str] = []
        for orig_idx, pid in enumerate(region["probe_ids"]):
            probe = probe_by_id.get(pid)
            if probe is not None and (
                probe["chrom"] != region["chrom"]
                or probe["pos"] != region["probe_positions"][orig_idx]
            ):
                raise ValueError("Probe coordinate differs from the frozen discovery locus")
            if probe is not None and not probe["masked"] and probe["pval"] is not None:
                present_ids.append(pid)
                present_indices.append(orig_idx)
                obs_pvals.append(probe["pval"])
            else:
                missing_ids.append(pid)

        rep_count: int | None = len(obs_pvals) if is_replication else None
        if len(obs_pvals) >= min_probes:
            corr = [[rho ** abs(i - j) for j in present_indices] for i in present_indices]
            brown = brown_region_test(obs_pvals, corr)
            region_pvals.append(brown["p_brown"])
            region_rows.append(
                {
                    "region_id": region["region_id"],
                    "chrom": region["chrom"],
                    "start_bp": region["start"],
                    "end_bp": region["end"],
                    "discovery_probe_count": region["discovery_probe_count"],
                    "replication_probe_count": rep_count,
                    "probe_count": region["discovery_probe_count"],
                    "observed_count": len(obs_pvals),
                    "missing_count": len(missing_ids),
                    "present_probe_ids": present_ids,
                    "missing_probe_ids": missing_ids,
                    "status": "tested",
                    "disposition": "tested",
                    "fisher_stat": brown["fisher_stat"],
                    "expected_stat": brown["expected_stat"],
                    "var_independent": brown["var_independent"],
                    "var_brown": brown["var_brown"],
                    "scale_c": brown["scale_c"],
                    "effective_df": brown["effective_df"],
                    "scaled_stat": brown["scaled_stat"],
                    "p_brown": brown["p_brown"],
                    "p_value": brown["p_brown"],
                    "p_fisher_naive": brown["p_fisher_naive"],
                    "q_bh": None,
                    "bh_q_value": None,
                }
            )
        else:
            held_label = (
                "held_missing_probes"
                if is_replication and region["discovery_probe_count"] >= min_probes
                else "held_insufficient_probes"
            )
            region_pvals.append(None)
            region_rows.append(
                {
                    "region_id": region["region_id"],
                    "chrom": region["chrom"],
                    "start_bp": region["start"],
                    "end_bp": region["end"],
                    "discovery_probe_count": region["discovery_probe_count"],
                    "replication_probe_count": rep_count,
                    "probe_count": region["discovery_probe_count"],
                    "observed_count": len(obs_pvals),
                    "missing_count": len(missing_ids),
                    "present_probe_ids": present_ids,
                    "missing_probe_ids": missing_ids,
                    "status": held_label,
                    "disposition": held_label,
                    "fisher_stat": None,
                    "expected_stat": None,
                    "var_independent": None,
                    "var_brown": None,
                    "scale_c": None,
                    "effective_df": None,
                    "scaled_stat": None,
                    "p_brown": None,
                    "p_value": None,
                    "p_fisher_naive": None,
                    "q_bh": None,
                    "bh_q_value": None,
                }
            )

    regional_bh = benjamini_hochberg(region_pvals)
    for row, bh_entry in zip(region_rows, regional_bh["results"], strict=True):
        row["q_bh"] = bh_entry["q_bh"]
        row["bh_q_value"] = bh_entry["q_bh"]

    gene_index = {gid: i for i, gid in enumerate(config["frozen_gene_ids"])}
    stats = {gene["gene_id"]: gene["stat"] for gene in cohort["genes"]}
    missing = gene_index.keys() - stats.keys()
    gene_stats = [] if missing else [stats[gid] for gid in gene_index]
    mean_corr = pathway_cfg["mean_inter_gene_corr"]

    pathway_rows: list[CohortPathwayRow] = []
    pathway_pvals: list[float | None] = []
    for pathway in config["frozen_pathways"]:
        set_indices = [gene_index[gid] for gid in pathway["gene_ids"]]
        missing_members = len(missing.intersection(pathway["gene_ids"]))
        eligible = MIN_PATHWAY_GENES <= len(set_indices) < len(gene_index)
        if eligible and not missing:
            cam = camera_competitive_test(gene_stats, set_indices, mean_corr)
            pathway_pvals.append(cam["p_camera"])
            pathway_rows.append(
                {
                    "pathway_id": pathway["pathway_id"],
                    "pathway_name": pathway["pathway_name"],
                    "gene_count": cam["gene_count"],
                    "set_size": cam["set_size"],
                    "complement_size": cam["complement_size"],
                    "missing_set_size": 0,
                    "missing_complement_size": 0,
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
                    "gene_count": len(gene_index),
                    "set_size": len(set_indices),
                    "complement_size": len(gene_index) - len(set_indices),
                    "missing_set_size": missing_members,
                    "missing_complement_size": len(missing) - missing_members,
                    "df": 0,
                    "mean_inter_gene_corr": mean_corr,
                    "vif": None,
                    "t_camera": None,
                    "p_camera": None,
                    "t_naive": None,
                    "p_naive": None,
                    "q_bh": None,
                    "disposition": "held_missing_frozen_genes"
                    if eligible
                    else "held_insufficient_genes",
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
        "scientific_admission": False,
        "synthetic_roundtrip_fixture": True,
        "total_regions": len(region_rows),
        "tested_regions": regional_bh["tested_count"],
        "held_regions": regional_bh["missing_count"],
        "regions": region_rows,
        "regional_bh": regional_bh,
        "missing_frozen_gene_ids": sorted(missing),
        "excluded_extra_gene_count": len(stats.keys() - gene_index.keys()),
        "pathways": pathway_rows,
        "pathway_bh": pathway_bh,
    }


def build_transfer_receipt(
    discovery: CohortInferenceOutput,
    replication: CohortInferenceOutput,
    *,
    bh_alpha: float,
) -> TransferReceipt:
    """Summarize discovery-to-replication concordance on frozen discovery regions and pathways."""
    regional_transfer: list[RegionalTransferEntry] = []
    matched_tested_regions = 0
    nominal_rep_regions = 0
    bh_rep_regions = 0

    for d_reg, r_reg in zip(discovery["regions"], replication["regions"], strict=True):
        if d_reg["region_id"] != r_reg["region_id"]:
            raise ValueError("Regional family mismatch")
        disc_p = d_reg["p_brown"]
        disc_q = d_reg["q_bh"]
        rep_p = r_reg["p_brown"]
        rep_q = r_reg["q_bh"]
        both_tested = (
            d_reg["status"] == "tested"
            and r_reg["status"] == "tested"
            and disc_p is not None
            and rep_p is not None
        )
        if r_reg["status"] == "held_missing_probes":
            transfer_status = "held_missing_probes"
        elif d_reg["status"] != "tested":
            transfer_status = "held_discovery_insufficient_probes"
        else:
            transfer_status = "tested"
        rep_nominal = (
            both_tested
            and disc_p is not None
            and rep_p is not None
            and disc_p < bh_alpha
            and rep_p < bh_alpha
        )
        rep_bh = (
            both_tested
            and disc_q is not None
            and rep_q is not None
            and disc_q < bh_alpha
            and rep_q < bh_alpha
        )
        if both_tested:
            matched_tested_regions += 1
        if rep_nominal:
            nominal_rep_regions += 1
        if rep_bh:
            bh_rep_regions += 1
        regional_transfer.append(
            {
                "region_id": d_reg["region_id"],
                "status": transfer_status,
                "discovery_probe_count": d_reg["discovery_probe_count"],
                "replication_probe_count": r_reg["observed_count"],
                "missing_probe_ids": r_reg["missing_probe_ids"],
                "discovery_p_brown": disc_p,
                "discovery_q_bh": disc_q,
                "replication_p_brown": rep_p,
                "replication_q_bh": rep_q,
                "p_value": rep_p,
                "bh_q_value": rep_q,
                "replicated_nominal": rep_nominal,
                "replicated_bh": rep_bh,
                "same_direction": None,
                "direction_denominator": 0,
            }
        )

    pathway_transfer: list[PathwayTransferEntry] = []
    matched_tested_pathways = 0
    same_dir_count = 0
    dir_denom = 0
    nominal_rep_pathways = 0
    bh_rep_pathways = 0

    for d_path, r_path in zip(discovery["pathways"], replication["pathways"], strict=True):
        if any(d_path[k] != r_path[k] for k in ("pathway_id", "set_size", "complement_size")):
            raise ValueError("Pathway family mismatch")
        disc_t = d_path["t_camera"]
        disc_p = d_path["p_camera"]
        disc_q = d_path["q_bh"]
        rep_t = r_path["t_camera"]
        rep_p = r_path["p_camera"]
        rep_q = r_path["q_bh"]
        both_tested = (
            disc_t is not None and disc_p is not None and rep_t is not None and rep_p is not None
        )
        same_direction: bool | None
        entry_denom: int
        if both_tested:
            matched_tested_pathways += 1
        if both_tested and disc_t is not None and rep_t is not None and disc_t != 0 and rep_t != 0:
            same_direction = (disc_t > 0.0) == (rep_t > 0.0)
            entry_denom = 1
            dir_denom += 1
            if same_direction:
                same_dir_count += 1
        else:
            same_direction = None
            entry_denom = 0
        rep_nominal = (
            both_tested
            and same_direction is True
            and disc_p is not None
            and rep_p is not None
            and disc_p < bh_alpha
            and rep_p < bh_alpha
        )
        rep_bh = (
            both_tested
            and same_direction is True
            and disc_q is not None
            and rep_q is not None
            and disc_q < bh_alpha
            and rep_q < bh_alpha
        )
        if rep_nominal:
            nominal_rep_pathways += 1
        if rep_bh:
            bh_rep_pathways += 1
        pathway_transfer.append(
            {
                "pathway_id": d_path["pathway_id"],
                "pathway_name": d_path["pathway_name"],
                "discovery_t_camera": disc_t,
                "discovery_p_camera": disc_p,
                "discovery_q_bh": disc_q,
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
        "scientific_admission": False,
        "synthetic_roundtrip_fixture": True,
        "requires_independent_receiving": True,
        "summary": {
            "bh_alpha": bh_alpha,
            "total_regions": discovery["total_regions"],
            "tested_regions": replication["tested_regions"],
            "held_regions": replication["held_regions"],
            "discovery_tested_regions": discovery["tested_regions"],
            "replication_tested_regions": replication["tested_regions"],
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
) -> NoReturn:
    """Keep the hosted entry point at the same admission boundary received in PR401."""
    # The received CpG N1 holds regional inference and does not admit pathways.
    # A caller-supplied approval flag or digest cannot extend that frozen scope.
    # Reject before reading input paths, preparing output, or calling numerical helpers.
    raise ValueError(
        "T02 regional/pathway execution is held: separate verified regional/pathway "
        "N1/admission, bound native exports and a qualified execution route are required"
    )


def run_qualify_synthetic(
    cohort_bundle: Path,
    expected_sha256: str,
    out_dir: Path,
    *,
    protocol_sha256: str = EXPECTED_PROTOCOL_SHA256,
) -> ExecutionManifest:
    """Qualify explicitly synthetic cohort-shaped fixtures without scientific admission."""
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
    if bundle.get("synthetic_roundtrip_fixture") is not True:
        raise ValueError("qualify-synthetic requires synthetic_roundtrip_fixture=true")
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
    # Lock empirical correlation parameters and RegionBins strictly from discovery BEFORE replication.
    frozen_config = freeze_discovery_config(discovery, pathways)

    replication = _parse_cohort(
        bundle.get("replication"),
        label="replication",
        expected_cohort_id=REPLICATION_COHORT_ID,
        expected_cases=REPLICATION_CASES,
        expected_controls=REPLICATION_CONTROLS,
    )

    discovery_results = _execute_cohort_inference(
        discovery,
        frozen_config,
        is_replication=False,
    )
    replication_results = _execute_cohort_inference(
        replication,
        frozen_config,
        is_replication=True,
    )
    transfer_receipt = build_transfer_receipt(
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
        "mode": "qualify-synthetic",
        "result_scope": "synthetic_qualification_only",
        "synthetic_roundtrip_fixture": True,
        "scientific_admission": False,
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

    for command, help_text in (
        (
            "execute-admitted",
            "Held until separate verified regional/pathway N1 and execution admission",
        ),
        (
            "qualify-synthetic",
            "Qualify explicitly synthetic cohort-shaped fixtures without scientific admission",
        ),
    ):
        exec_parser = subparsers.add_parser(command, help=help_text)
        exec_parser.add_argument(
            "--cohort-bundle",
            type=Path,
            required=True,
            help="Cohort-shaped JSON; synthetic qualification requires its explicit fixture flag",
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
            help="Fresh output directory for synthetic qualification outputs",
        )
        exec_parser.add_argument(
            "--protocol-sha256",
            type=str,
            default=EXPECTED_PROTOCOL_SHA256,
            help="Frozen CpG reference digest; this does not supply regional/pathway admission",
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

        if args.command == "execute-admitted":
            run_execute_admitted(
                args.cohort_bundle,
                args.expected_sha256,
                args.out_dir,
                protocol_sha256=args.protocol_sha256,
            )
        manifest = run_qualify_synthetic(
            args.cohort_bundle,
            args.expected_sha256,
            args.out_dir,
            protocol_sha256=args.protocol_sha256,
        )
        print(
            dumps_strict_json(
                {
                    "mode": manifest["mode"],
                    "result_scope": manifest["result_scope"],
                    "synthetic_roundtrip_fixture": manifest["synthetic_roundtrip_fixture"],
                    "scientific_admission": manifest["scientific_admission"],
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
