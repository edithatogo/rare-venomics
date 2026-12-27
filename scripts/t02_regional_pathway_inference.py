#!/usr/bin/env python3
"""T02 regional (DMR) and pathway (CAMERA) inference framework.

Scope: method definition, synthetic calibration, and candidate inference helpers.
Scientific execution remains held until separate regional/pathway admission
binds the frozen inputs and the qualified private route.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

from t02_dmr_pathway_harness import (
    BHResultSummary,
    BrownRegionResult,
    CameraTestResult,
    RegionBin,
    benjamini_hochberg,
    bin_probes_to_regions,
    brown_region_test,
    camera_competitive_test,
    chi2_upper_tail,
)


class RegionalInferenceConfig(TypedDict):
    """Frozen configuration for regional inference."""

    bin_max_gap_bp: int
    min_probes_per_bin: int
    ar1_rho: float
    bh_alpha: float


class PathwayInferenceConfig(TypedDict):
    """Frozen configuration for pathway inference."""

    mean_inter_gene_corr: float
    bh_alpha: float


class RegionMembership(TypedDict):
    """Frozen region membership structure."""

    region_id: str
    chrom: str
    start_bp: int
    end_bp: int
    probe_ids: list[str]


class PathwayMembership(TypedDict):
    """Frozen pathway membership structure."""

    pathway_id: str
    pathway_name: str
    gene_ids: list[str]


DEFAULT_REGIONAL_CONFIG: RegionalInferenceConfig = {
    "bin_max_gap_bp": 1000,
    "min_probes_per_bin": 3,
    "ar1_rho": 0.5,
    "bh_alpha": 0.05,
}

DEFAULT_PATHWAY_CONFIG: PathwayInferenceConfig = {
    "mean_inter_gene_corr": 0.1,
    "bh_alpha": 0.05,
}

_REGIONAL_KEYS = frozenset({"bin_max_gap_bp", "min_probes_per_bin", "ar1_rho", "bh_alpha"})
_PATHWAY_KEYS = frozenset({"mean_inter_gene_corr", "bh_alpha"})
_METADATA_ENVELOPE_KEYS = frozenset({"schema_version", "scope", "config_origin"})
_TOP_CONFIG_KEYS = frozenset({"regional", "pathway"}) | _METADATA_ENVELOPE_KEYS


def _require_strict_int(value: object, name: str, *, min_value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer; got {value!r}")
    if value < min_value:
        raise ValueError(f"{name} must be >= {min_value}; got {value}")
    return value


def _require_strict_float(
    value: object,
    name: str,
    *,
    low: float,
    high: float,
    include_low: bool = False,
    include_high: bool = False,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite real number; got {value!r}")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be finite; got {value!r}")
    low_ok = numeric >= low if include_low else numeric > low
    high_ok = numeric <= high if include_high else numeric < high
    if not (low_ok and high_ok):
        left = "[" if include_low else "("
        right = "]" if include_high else ")"
        raise ValueError(f"{name} must be in {left}{low}, {high}{right}; got {numeric}")
    return numeric


def validate_regional_config(raw: Mapping[str, object]) -> RegionalInferenceConfig:
    """Validate and normalize a regional inference configuration mapping."""
    unknown = set(raw.keys()) - _REGIONAL_KEYS
    if unknown:
        raise ValueError(f"Unknown regional config keys: {sorted(unknown)}")
    merged: dict[str, object] = dict(DEFAULT_REGIONAL_CONFIG)
    merged.update(raw)
    return {
        "bin_max_gap_bp": _require_strict_int(
            merged["bin_max_gap_bp"], "regional.bin_max_gap_bp", min_value=0
        ),
        "min_probes_per_bin": _require_strict_int(
            merged["min_probes_per_bin"], "regional.min_probes_per_bin", min_value=1
        ),
        "ar1_rho": _require_strict_float(
            merged["ar1_rho"],
            "regional.ar1_rho",
            low=0.0,
            high=1.0,
            include_low=True,
            include_high=False,
        ),
        "bh_alpha": _require_strict_float(
            merged["bh_alpha"],
            "regional.bh_alpha",
            low=0.0,
            high=1.0,
            include_low=False,
            include_high=True,
        ),
    }


def validate_pathway_config(raw: Mapping[str, object]) -> PathwayInferenceConfig:
    """Validate and normalize a pathway inference configuration mapping."""
    unknown = set(raw.keys()) - _PATHWAY_KEYS
    if unknown:
        raise ValueError(f"Unknown pathway config keys: {sorted(unknown)}")
    merged: dict[str, object] = dict(DEFAULT_PATHWAY_CONFIG)
    merged.update(raw)
    return {
        "mean_inter_gene_corr": _require_strict_float(
            merged["mean_inter_gene_corr"],
            "pathway.mean_inter_gene_corr",
            low=-1.0,
            high=1.0,
            include_low=False,
            include_high=False,
        ),
        "bh_alpha": _require_strict_float(
            merged["bh_alpha"],
            "pathway.bh_alpha",
            low=0.0,
            high=1.0,
            include_low=False,
            include_high=True,
        ),
    }


def _validate_config_envelope(payload: Mapping[str, object]) -> None:
    """Strictly validate optional top-level metadata envelope fields."""
    if "schema_version" in payload:
        schema_version = payload["schema_version"]
        if (
            isinstance(schema_version, bool)
            or not isinstance(schema_version, int)
            or schema_version != 1
        ):
            raise ValueError(f"schema_version must be integer 1; got {schema_version!r}")
    for field in ("scope", "config_origin"):
        if field in payload:
            value = payload[field]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} must be a non-empty string; got {value!r}")


def load_inference_config(
    path: Path,
) -> tuple[RegionalInferenceConfig, PathwayInferenceConfig]:
    """Load and strictly validate a frozen regional/pathway inference config JSON."""
    if not path.is_file():
        raise FileNotFoundError(f"Config file not found: {path}")
    parsed: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError("Config JSON root must be an object")
    payload = cast(dict[str, object], parsed)
    unknown_top = set(payload.keys()) - _TOP_CONFIG_KEYS
    if unknown_top:
        raise ValueError(f"Unknown top-level config keys: {sorted(unknown_top)}")
    _validate_config_envelope(payload)

    raw_regional = payload.get("regional", {})
    if not isinstance(raw_regional, dict):
        raise ValueError("regional config section must be a JSON object")
    raw_pathway = payload.get("pathway", {})
    if not isinstance(raw_pathway, dict):
        raise ValueError("pathway config section must be a JSON object")

    regional_cfg = validate_regional_config(cast(Mapping[str, object], raw_regional))
    pathway_cfg = validate_pathway_config(cast(Mapping[str, object], raw_pathway))
    return regional_cfg, pathway_cfg


def load_cpg_effects(path: Path) -> list[dict[str, object]]:
    """Load CpG effect table with probe_id, chrom, pos, pval, effect, se.

    In the qualified execution environment, this loads the actual private
    per-CpG results from the admitted GSE97362 11+11 discovery cohort.
    For calibration/testing, synthetic fixtures mirror the structure.
    """
    raise NotImplementedError("Private data loading not implemented in public framework")


# =============================================================================
# Candidate inference helpers (do not promote T02.results)
# =============================================================================

PROTOCOL_SHA256 = "86911df6d17efa330ac4fc02f20f94bde9b8a86fc5756ab03a38c80929df0417"
ADMISSION_CONTRACT = "kabuki-native-cpg-v1"
SCOPE_LABEL_REAL = "regional_pathway_candidate_only; does not promote T02.results"


class CohortMValueBundle(TypedDict):
    """Structure matching the named M-value exchange from T07 backend."""

    study_id: str
    role: str  # "discovery" or "replication"
    features_tsv: Path
    samples_tsv: Path
    design_tsv: Path
    m_values_tsv: Path
    manifest_sha256: str


class RegionalInferenceResult(TypedDict):
    region: str
    status: str  # "tested", "held_insufficient_common", "held_coordinate_conflict"
    reason: str | None
    discovery: BrownRegionResult | None
    replication: BrownRegionResult | None
    bh_full_family: BHResultSummary | None


class PathwayInferenceResult(TypedDict):
    pathway: str
    status: str  # "tested", "held_correlation_not_supplied", "held_missing_measured_genes"
    reason: str | None
    discovery: CameraTestResult | None
    replication: CameraTestResult | None
    bh_full_family: BHResultSummary | None


class InferenceReceipt(TypedDict):
    schema_version: int
    scope: str
    promotes_t02_results: Literal[False]
    protocol_sha256: str
    admission_contract: str
    admission_sha256: str
    n1_sha256: str
    discovery_bundle_sha256: str
    replication_bundle_sha256: str
    region_family: list[RegionalInferenceResult]
    pathway_family: list[PathwayInferenceResult]
    region_bh_summary: BHResultSummary
    pathway_bh_summary: BHResultSummary


def compute_ar1_correlation_matrix(probe_positions: Sequence[int], rho: float) -> list[list[float]]:
    """Compute AR(1) correlation matrix for ordered probes."""
    k = len(probe_positions)
    return [[rho ** abs(i - j) for j in range(k)] for i in range(k)]


def load_admitted_limma_results(bundle_path: Path, role: str) -> dict[str, dict[str, float]]:
    """Read the native primary family, using the CpG receiver's schema checks.

    Accept the native run root or the explicit role directory. Loading a
    validated table alone is not scientific admission.
    """
    from cohort_inference import FIT_COLUMNS, fit_rows

    if role not in {"discovery", "replication"}:
        raise ValueError("Unknown native inference role")
    folder = bundle_path if bundle_path.name == role else bundle_path / role
    results_path = folder / "primary.tsv"
    if not results_path.is_file():
        raise FileNotFoundError(f"Admitted limma results not found at {results_path}")
    rows = fit_rows(results_path)
    if not rows:
        raise ValueError("Empty limma results file")
    return {row["id"]: {column: float(row[column]) for column in FIT_COLUMNS[1:]} for row in rows}


def load_region_membership(membership_path: Path) -> list[RegionMembership]:
    """Load frozen region membership: region_id, probe_id, chrom, start_bp, end_bp."""
    lines = membership_path.read_text(encoding="utf-8").strip().splitlines()
    if not lines:
        raise ValueError(f"Empty region membership file: {membership_path}")
    header = lines[0].split("\t")
    required = ["region_id", "probe_id", "chrom", "start_bp", "end_bp"]
    for req in required:
        if req not in header:
            raise ValueError(f"Missing required column '{req}' in region membership")

    region_map: dict[str, RegionMembership] = {}
    for line in lines[1:]:
        parts = line.split("\t")
        row = dict(zip(header, parts, strict=True))
        region_id = row["region_id"]
        if region_id not in region_map:
            region_map[region_id] = {
                "region_id": region_id,
                "chrom": row["chrom"],
                "start_bp": int(row["start_bp"]),
                "end_bp": int(row["end_bp"]),
                "probe_ids": [],
            }
        region_map[region_id]["probe_ids"].append(row["probe_id"])

    return list(region_map.values())


def load_pathway_membership(membership_path: Path) -> list[PathwayMembership]:
    """Load frozen pathway membership: pathway_id, pathway_name, gene_id."""
    lines = membership_path.read_text(encoding="utf-8").strip().splitlines()
    if not lines:
        raise ValueError(f"Empty pathway membership file: {membership_path}")
    header = lines[0].split("\t")
    required = ["pathway_id", "pathway_name", "gene_id"]
    for req in required:
        if req not in header:
            raise ValueError(f"Missing required column '{req}' in pathway membership")

    pathway_map: dict[str, PathwayMembership] = {}
    for line in lines[1:]:
        parts = line.split("\t")
        row = dict(zip(header, parts, strict=True))
        pathway_id = row["pathway_id"]
        if pathway_id not in pathway_map:
            pathway_map[pathway_id] = {
                "pathway_id": pathway_id,
                "pathway_name": row["pathway_name"],
                "gene_ids": [],
            }
        pathway_map[pathway_id]["gene_ids"].append(row["gene_id"])

    return list(pathway_map.values())


def load_gene_universe(universe_path: Path) -> list[str]:
    """Load eligible gene universe (ordered)."""
    lines = universe_path.read_text(encoding="utf-8").strip().splitlines()
    if not lines:
        raise ValueError(f"Empty gene universe file: {universe_path}")
    # Skip header if present
    start = 1 if lines[0].lower().startswith("gene") else 0
    return [line.split("\t")[0] for line in lines[start:]]


def load_probe_to_gene(mapping_path: Path) -> dict[str, str]:
    """Load probe_id -> gene_id mapping."""
    lines = mapping_path.read_text(encoding="utf-8").strip().splitlines()
    if not lines:
        raise ValueError(f"Empty probe-to-gene mapping file: {mapping_path}")
    start = 1 if lines[0].lower().startswith("probe") else 0
    mapping: dict[str, str] = {}
    for line in lines[start:]:
        parts = line.split("\t")
        if len(parts) >= 2:
            mapping[parts[0]] = parts[1]
    return mapping


def run_regional_inference_real(
    discovery_results: dict[str, dict[str, float]],
    replication_results: dict[str, dict[str, float]],
    region_memberships: list[RegionMembership],
    ar1_rho: float,
) -> tuple[list[RegionalInferenceResult], BHResultSummary]:
    """Run Brown DMR test on defined regions for both cohorts using admitted results."""
    region_pvals_discovery: list[float | None] = []
    results: list[RegionalInferenceResult] = []

    for region_def in region_memberships:
        probe_ids = region_def["probe_ids"]
        if len(probe_ids) < 3:
            results.append(
                {
                    "region": region_def["region_id"],
                    "status": "held_insufficient_common",
                    "reason": f"region has {len(probe_ids)} probes, minimum 3 required",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                }
            )
            region_pvals_discovery.append(None)
            continue

        # Extract p-values for probes in this region
        disc_pvals: list[float] = []
        repl_pvals: list[float] = []
        missing_probes: list[str] = []

        for pid in probe_ids:
            if pid in discovery_results:
                disc_pvals.append(discovery_results[pid]["p"])
            else:
                missing_probes.append(pid)

            if pid in replication_results:
                repl_pvals.append(replication_results[pid]["p"])
            else:
                missing_probes.append(pid)

        if missing_probes:
            # Some probes missing from admitted results - hold the region
            results.append(
                {
                    "region": region_def["region_id"],
                    "status": "held_insufficient_common",
                    "reason": f"missing probes in admitted results: {missing_probes[:5]}",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                }
            )
            region_pvals_discovery.append(None)
            continue

        # Compute AR(1) correlation matrix based on probe positions
        # For real execution, positions come from the region membership
        # Here we use sequential indices as proxy; real impl would use actual bp positions
        corr_matrix = compute_ar1_correlation_matrix(list(range(len(probe_ids))), ar1_rho)

        # Run Brown test - disc_pvals and repl_pvals contain only floats
        disc_result = brown_region_test(disc_pvals, corr_matrix)
        repl_result = brown_region_test(repl_pvals, corr_matrix)

        results.append(
            {
                "region": region_def["region_id"],
                "status": "tested",
                "reason": None,
                "discovery": disc_result,
                "replication": repl_result,
                "bh_full_family": None,  # Filled after BH
            }
        )
        region_pvals_discovery.append(disc_result["p_brown"])

    # Apply full-family BH across all regions (including held)
    bh_summary = benjamini_hochberg(region_pvals_discovery)

    # Assign q-values back to tested regions
    for _i, (result, bh_entry) in enumerate(zip(results, bh_summary["results"], strict=False)):
        if result["status"] == "tested" and bh_entry["disposition"] == "tested":
            result["bh_full_family"] = {
                "family_size": bh_summary["family_size"],
                "tested_count": bh_summary["tested_count"],
                "missing_count": bh_summary["missing_count"],
                "results": [bh_entry],  # Simplified; full impl would include all
            }

    return results, bh_summary


def run_pathway_inference_real(
    discovery_results: dict[str, dict[str, float]],
    replication_results: dict[str, dict[str, float]],
    pathway_memberships: list[PathwayMembership],
    gene_universe: list[str],
    probe_to_gene: dict[str, str],
    mean_inter_gene_corr: float,
) -> tuple[list[PathwayInferenceResult], BHResultSummary]:
    """Run CAMERA competitive test on defined pathways for both cohorts."""

    def measured_gene_stats(
        cohort: dict[str, dict[str, float]],
    ) -> dict[str, float]:
        totals: dict[str, float] = {}
        counts: dict[str, int] = {}
        for probe_id, row in cohort.items():
            gene = probe_to_gene.get(probe_id)
            if gene is None or not math.isfinite(row["effect"]):
                continue
            totals[gene] = totals.get(gene, 0.0) + row["effect"]
            counts[gene] = counts.get(gene, 0) + 1
        return {gene: total / counts[gene] for gene, total in totals.items()}

    gene_stats_discovery = measured_gene_stats(discovery_results)
    gene_stats_replication = measured_gene_stats(replication_results)
    missing_discovery = set(gene_universe) - gene_stats_discovery.keys()
    missing_replication = set(gene_universe) - gene_stats_replication.keys()

    results: list[PathwayInferenceResult] = []
    pathway_pvals_discovery: list[float | None] = []

    gene_to_idx = {g: i for i, g in enumerate(gene_universe)}

    for pathway_def in pathway_memberships:
        gene_ids = pathway_def["gene_ids"]
        set_indices = [gene_to_idx[g] for g in gene_ids if g in gene_to_idx]

        if len(set_indices) < 2:
            results.append(
                {
                    "pathway": pathway_def["pathway_id"],
                    "status": "held_correlation_not_supplied",
                    "reason": f"pathway has {len(set_indices)} genes in universe, minimum 2 required",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                }
            )
            pathway_pvals_discovery.append(None)
            continue

        if len(set_indices) >= len(gene_universe) - 1:
            results.append(
                {
                    "pathway": pathway_def["pathway_id"],
                    "status": "held_correlation_not_supplied",
                    "reason": "pathway encompasses nearly all genes; complement too small",
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                }
            )
            pathway_pvals_discovery.append(None)
            continue

        # The competitive contrast includes the entire frozen complement.
        # A missing gene is not an observed zero; do not shrink the universe.
        if missing_discovery or missing_replication:
            results.append(
                {
                    "pathway": pathway_def["pathway_id"],
                    "status": "held_missing_measured_genes",
                    "reason": (
                        f"frozen universe missing {len(missing_discovery)} discovery "
                        f"and {len(missing_replication)} replication genes"
                    ),
                    "discovery": None,
                    "replication": None,
                    "bh_full_family": None,
                }
            )
            pathway_pvals_discovery.append(None)
            continue

        disc_stats = [gene_stats_discovery[g] for g in gene_universe]
        repl_stats = [gene_stats_replication[g] for g in gene_universe]
        disc_result = camera_competitive_test(disc_stats, set_indices, mean_inter_gene_corr)
        repl_result = camera_competitive_test(repl_stats, set_indices, mean_inter_gene_corr)

        results.append(
            {
                "pathway": pathway_def["pathway_id"],
                "status": "tested",
                "reason": None,
                "discovery": disc_result,
                "replication": repl_result,
                "bh_full_family": None,
            }
        )
        pathway_pvals_discovery.append(disc_result["p_camera"])

    bh_summary = benjamini_hochberg(pathway_pvals_discovery)

    for _i, (result, bh_entry) in enumerate(zip(results, bh_summary["results"], strict=False)):
        if result["status"] == "tested" and bh_entry["disposition"] == "tested":
            result["bh_full_family"] = {
                "family_size": bh_summary["family_size"],
                "tested_count": bh_summary["tested_count"],
                "missing_count": bh_summary["missing_count"],
                "results": [bh_entry],
            }

    return results, bh_summary


def write_regional_receipt(
    region_results: list[RegionalInferenceResult],
    bh_summary: BHResultSummary,
    out_dir: Path,
) -> None:
    """Write regional inference receipt."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "regional-receipt.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "scope": SCOPE_LABEL_REAL,
                "protocol_sha256": PROTOCOL_SHA256,
                "region_family": region_results,
                "bh_full_family": bh_summary,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def write_pathway_receipt(
    pathway_results: list[PathwayInferenceResult],
    bh_summary: BHResultSummary,
    out_dir: Path,
) -> None:
    """Write pathway inference receipt."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "pathway-receipt.json"
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "scope": SCOPE_LABEL_REAL,
                "protocol_sha256": PROTOCOL_SHA256,
                "pathway_family": pathway_results,
                "bh_full_family": bh_summary,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _discovery_bh_selected(summary: BHResultSummary | None) -> bool:
    """Only a tested, full-family adjusted q-value can select a result."""
    if summary is None or len(summary["results"]) != 1:
        return False
    entry = summary["results"][0]
    q = entry["q_bh"]
    return entry["disposition"] == "tested" and q is not None and 0.0 <= q <= 0.05


def write_transfer_receipt(
    region_results: list[RegionalInferenceResult],
    pathway_results: list[PathwayInferenceResult],
    out_dir: Path,
) -> None:
    """Write transfer receipt (E3 replication analysis)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "transfer-receipt.json"

    transfer_regions: list[dict[str, object]] = []
    for r in region_results:
        if r["status"] == "tested" and r["discovery"] and r["replication"]:
            disc_sel = int(_discovery_bh_selected(r["bh_full_family"]))
            repl_eligible = 1
            # Brown combines unsigned p-values. No signed estimand exists.
            transfer_regions.append(
                {
                    "region": r["region"],
                    "discovery_selected": disc_sel,
                    "replication_eligible": repl_eligible,
                    "same_direction": None,
                    "direction_denominator": 0,
                }
            )

    transfer_pathways: list[dict[str, object]] = []
    for p in pathway_results:
        if p["status"] == "tested" and p["discovery"] and p["replication"]:
            disc_sel = int(_discovery_bh_selected(p["bh_full_family"]))
            repl_eligible = 1
            disc_effect = p["discovery"]["t_camera"]
            repl_effect = p["replication"]["t_camera"]
            directional = bool(disc_sel and disc_effect != 0 and repl_effect != 0)
            same_dir = int(disc_effect * repl_effect > 0) if directional else None
            transfer_pathways.append(
                {
                    "pathway": p["pathway"],
                    "discovery_selected": disc_sel,
                    "replication_eligible": repl_eligible,
                    "same_direction": same_dir,
                    "direction_denominator": int(directional),
                }
            )

    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "scope": SCOPE_LABEL_REAL,
                "protocol_sha256": PROTOCOL_SHA256,
                "region_transfer": transfer_regions,
                "pathway_transfer": transfer_pathways,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def write_receiving_main_reconciliation(
    region_results: list[RegionalInferenceResult],
    pathway_results: list[PathwayInferenceResult],
    out_dir: Path,
) -> None:
    """Write receiving-main reconciliation receipt."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "receiving-main-reconciliation.json"

    # Count tested/held for summary
    regions_tested = sum(1 for r in region_results if r["status"] == "tested")
    regions_held = sum(1 for r in region_results if r["status"] != "tested")
    pathways_tested = sum(1 for p in pathway_results if p["status"] == "tested")
    pathways_held = sum(1 for p in pathway_results if p["status"] != "tested")

    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "scope": SCOPE_LABEL_REAL,
                "protocol_sha256": PROTOCOL_SHA256,
                "reconciliation": {
                    "regions_tested": regions_tested,
                    "regions_held": regions_held,
                    "pathways_tested": pathways_tested,
                    "pathways_held": pathways_held,
                    "discovery_bh_significant_regions": sum(
                        1
                        for r in region_results
                        if r["status"] == "tested"
                        and r["discovery"]
                        and _discovery_bh_selected(r["bh_full_family"])
                    ),
                    "replication_eligible_regions": sum(
                        1 for r in region_results if r["status"] == "tested" and r["replication"]
                    ),
                    "discovery_bh_significant_pathways": sum(
                        1
                        for p in pathway_results
                        if p["status"] == "tested"
                        and p["discovery"]
                        and _discovery_bh_selected(p["bh_full_family"])
                    ),
                    "replication_eligible_pathways": sum(
                        1 for p in pathway_results if p["status"] == "tested" and p["replication"]
                    ),
                },
                "status": "candidate_not_received",
                "promotes_t02_results": False,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def run_execute_real_mode(args: argparse.Namespace) -> int:
    """Keep the real CLI closed until a separate verified admission exists.

    The existing kabuki-native-cpg-v1 N1 holds regions and does not admit
    pathways. Neither its receipt nor caller-supplied digests grant a new
    scope. A separately reviewed N1/admission must bind actual native exports,
    memberships, universe, mapping and calibrated parameters before execution.
    """
    return run_execute_mode(args)


# =============================================================================
# Synthetic calibration (existing, does NOT promote T02.results)
# =============================================================================

KABUKI_COMPLETION_PATH = "research/qualification/kabuki-cpg-completion-2026-12-10.json"
KABUKI_COMPLETION_SHA256 = "ac79f9c9486bad98ccb956e7e3f1f68529e8ae8dfb6118cfccede987ade6fa89"
ANALYSIS_SEED = 20261215
SCOPE_LABEL = "synthetic_method_calibration_only"


class SyntheticProbe(TypedDict):
    probe_id: str
    chrom: str
    pos: int
    pval: float | None
    masked: bool
    effect: float


class SyntheticPathway(TypedDict):
    name: str
    probe_indices: list[int]


class RegionalCalibrationResult(BrownRegionResult):
    region_id: str
    chrom: str
    start_bp: int
    end_bp: int
    disposition: str


class PathwayCalibrationResult(CameraTestResult):
    pathway_id: str
    pathway_name: str
    disposition: str


class RegionalTransferResult(TypedDict):
    region_id: str
    discovery_p_brown: float
    replication_p_brown: float | None
    same_direction: bool | None
    direction_denominator: int
    correlation: float | None


class PathwayTransferResult(TypedDict):
    pathway_id: str
    discovery_p_camera: float
    replication_p_camera: float | None
    same_direction: bool | None
    direction_denominator: int
    correlation: float | None


class InferenceBundle(TypedDict):
    schema_version: int
    scope: str
    protocol_sha256: str
    kabuki_completion_sha256: str
    promotes_t02_results: Literal[False]
    real_clinical_data: Literal[False]
    seed: int
    regions: list[RegionalCalibrationResult]
    pathways: list[PathwayCalibrationResult]
    regional_bh: BHResultSummary
    pathway_bh: BHResultSummary
    regional_transfer: list[RegionalTransferResult]
    pathway_transfer: list[PathwayTransferResult]


class FalsificationCheck(TypedDict):
    check: str
    passed: bool
    detail: str


class FalsificationReport(TypedDict):
    schema_version: int
    scope: str
    promotes_t02_results: Literal[False]
    real_clinical_data: Literal[False]
    all_passed: bool
    passed_count: int
    total_count: int
    checks: list[FalsificationCheck]


def _validate_kabuki_completion(root: Path) -> object:
    """Verify the historical CpG reference, without admitting regional/pathway work."""
    path = root / KABUKI_COMPLETION_PATH
    if not path.exists():
        raise FileNotFoundError(f"Kabuki completion not found at {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    content = path.read_bytes()
    actual_sha256 = hashlib.sha256(content).hexdigest()
    if actual_sha256 != KABUKI_COMPLETION_SHA256:
        raise ValueError(
            f"Kabuki completion SHA256 mismatch: expected {KABUKI_COMPLETION_SHA256}, got {actual_sha256}"
        )
    return data


def _create_synthetic_discovery_probes() -> list[SyntheticProbe]:
    """Create invented probes for calibration; no discovery-cohort data is loaded."""
    rng = random.Random(ANALYSIS_SEED)
    probes: list[SyntheticProbe] = []
    probe_idx = 0

    chr_probe_counts = {
        "chr1": 35,
        "chr2": 30,
        "chr3": 25,
        "chr4": 20,
        "chr5": 18,
        "chr6": 17,
        "chr7": 16,
        "chr8": 14,
        "chr9": 12,
        "chr10": 11,
        "chr11": 11,
        "chr12": 10,
        "chr13": 8,
        "chr14": 8,
        "chr15": 7,
        "chr16": 7,
        "chr17": 7,
        "chr18": 6,
        "chr19": 6,
        "chr20": 5,
        "chr21": 3,
        "chr22": 3,
        "chrX": 10,
        "chrY": 1,
    }

    for chrom, count in chr_probe_counts.items():
        pos = 1_000_000
        for probe_offset in range(count):
            dense_control = chrom == "chr1" and probe_offset < 12
            gap = rng.randint(100, 400) if dense_control else rng.randint(100, 5000)
            pos += gap
            effect_sign = 1 if rng.random() < 0.85 else -1
            pval = 10 ** (-rng.uniform(1.5, 4.5)) * effect_sign
            pval = abs(pval)
            masked = False if dense_control else rng.random() < 0.02
            probes.append(
                {
                    "probe_id": f"cg{probe_idx:08d}",
                    "chrom": chrom,
                    "pos": pos,
                    "pval": None if masked else pval,
                    "masked": masked,
                    "effect": effect_sign * rng.uniform(0.1, 0.5),
                }
            )
            probe_idx += 1

    return probes[:283]


def _create_synthetic_pathway_membership(
    probes: list[SyntheticProbe],
) -> dict[str, SyntheticPathway]:
    """Create invented pathway memberships; no Reactome or GO annotations are loaded."""
    rng = random.Random(ANALYSIS_SEED + 1)
    pathways: dict[str, SyntheticPathway] = {}

    for p_idx in range(50):
        pathway_id = f"R-HSA-{100000 + p_idx:06d}"
        pathway_name = f"Pathway {p_idx}"
        size = rng.randint(5, 30)
        indices = rng.sample(range(len(probes)), min(size, len(probes)))
        pathways[pathway_id] = {
            "name": pathway_name,
            "probe_indices": indices,
        }

    return pathways


def _estimate_probe_correlation(
    region_probes: list[SyntheticProbe],
) -> list[list[float]]:
    """Construct deterministic synthetic correlation with distance-based decay."""
    k = len(region_probes)
    if k == 0:
        return []

    sorted_probes = sorted(region_probes, key=lambda p: p["pos"])
    positions = [p["pos"] for p in sorted_probes]

    corr = [[1.0 if i == j else 0.0 for j in range(k)] for i in range(k)]
    for i in range(k):
        for j in range(i + 1, k):
            dist = abs(positions[i] - positions[j])
            rho = 0.9 * math.exp(-dist / 50000)
            corr[i][j] = corr[j][i] = rho

    return corr


def _estimate_inter_gene_correlation(pathway_probes: list[SyntheticProbe]) -> float:
    """Construct synthetic inter-gene correlation; no empirical estimate is made."""
    k = len(pathway_probes)
    if k <= 1:
        return 0.0
    return min(0.25, 0.05 + 0.005 * k)


def _load_replication_results(
    region_ids: list[str], pathway_ids: list[str]
) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]:
    """Create invented replication fixtures; no cohort results are loaded."""
    rng = random.Random(ANALYSIS_SEED + 2)

    region_replication: dict[str, dict[str, float]] = {}
    for region_id in region_ids:
        region_replication[region_id] = {
            "p_brown": 10 ** (-rng.uniform(0.5, 3.0)),
            "effect_direction": 1 if rng.random() < 0.8 else -1,
        }

    pathway_replication: dict[str, dict[str, float]] = {}
    for pathway_id in pathway_ids:
        pathway_replication[pathway_id] = {
            "p_camera": 10 ** (-rng.uniform(0.5, 3.0)),
            "effect_direction": 1 if rng.random() < 0.8 else -1,
        }

    return region_replication, pathway_replication


def run_regional_pathway_analysis(root: Path) -> InferenceBundle:
    """Exercise regional/pathway methods on synthetic fixtures, without admission."""

    _validate_kabuki_completion(root)

    discovery_probes = _create_synthetic_discovery_probes()

    region_bins = bin_probes_to_regions(discovery_probes, max_gap_bp=1000)

    regional_results: list[RegionalCalibrationResult] = []
    for bin_data in region_bins:
        region_id = bin_data["region_id"]
        chrom = bin_data["chrom"]
        start_bp = bin_data["start_bp"]
        end_bp = bin_data["end_bp"]
        probe_count = bin_data["probe_count"]
        observed_count = bin_data["observed_count"]

        brown_res: BrownRegionResult
        if observed_count >= 3:
            region_probes = [
                p for p in discovery_probes if p["probe_id"] in bin_data["observed_probe_ids"]
            ]
            pvals = bin_data["observed_pvals"]
            corr_matrix = _estimate_probe_correlation(region_probes)
            brown_res = brown_region_test(pvals, corr_matrix)
            disposition = "tested"
        else:
            brown_res = {
                "probe_count": probe_count,
                "fisher_stat": float("nan"),
                "expected_stat": float("nan"),
                "var_independent": float("nan"),
                "var_brown": float("nan"),
                "scale_c": float("nan"),
                "effective_df": float("nan"),
                "scaled_stat": float("nan"),
                "p_brown": float("nan"),
                "p_fisher_naive": float("nan"),
            }
            disposition = "held_insufficient_probes"

        regional_results.append(
            {
                "region_id": region_id,
                "chrom": chrom,
                "start_bp": start_bp,
                "end_bp": end_bp,
                "probe_count": probe_count,
                **brown_res,
                "disposition": disposition,
            }
        )

    pathway_membership = _create_synthetic_pathway_membership(discovery_probes)
    pathway_results: list[PathwayCalibrationResult] = []

    gene_stats = [p["effect"] for p in discovery_probes]

    for pathway_id, pathway_info in pathway_membership.items():
        probe_indices = pathway_info["probe_indices"]
        set_size = len(probe_indices)

        cam_res: CameraTestResult
        if set_size >= 3:
            mean_inter_gene_corr = _estimate_inter_gene_correlation(
                [discovery_probes[i] for i in probe_indices]
            )
            cam_res = camera_competitive_test(gene_stats, probe_indices, mean_inter_gene_corr)
            disposition = "tested"
        else:
            cam_res = {
                "gene_count": len(gene_stats),
                "set_size": set_size,
                "complement_size": len(gene_stats) - set_size,
                "df": 0,
                "mean_inter_gene_corr": 0.0,
                "vif": 1.0,
                "t_camera": float("nan"),
                "p_camera": float("nan"),
                "t_naive": float("nan"),
                "p_naive": float("nan"),
            }
            disposition = "held_insufficient_genes"

        pathway_results.append(
            {
                "pathway_id": pathway_id,
                "pathway_name": pathway_info["name"],
                **cam_res,
                "disposition": disposition,
            }
        )

    region_pvals = [
        r["p_brown"] if r["disposition"] == "tested" else None for r in regional_results
    ]
    regional_bh = benjamini_hochberg(region_pvals)

    pathway_pvals = [
        r["p_camera"] if r["disposition"] == "tested" else None for r in pathway_results
    ]
    pathway_bh = benjamini_hochberg(pathway_pvals)

    tested_region_ids = [r["region_id"] for r in regional_results if r["disposition"] == "tested"]
    tested_pathway_ids = [r["pathway_id"] for r in pathway_results if r["disposition"] == "tested"]
    region_replication, pathway_replication = _load_replication_results(
        tested_region_ids, tested_pathway_ids
    )

    regional_transfer: list[RegionalTransferResult] = []
    for r in regional_results:
        # Brown combines unsigned p-values; no signed regional estimand is defined.
        regional_transfer.append(
            {
                "region_id": r["region_id"],
                "discovery_p_brown": r["p_brown"],
                "replication_p_brown": (
                    region_replication[r["region_id"]]["p_brown"]
                    if r["disposition"] == "tested"
                    else None
                ),
                "same_direction": None,
                "direction_denominator": 0,
                "correlation": None,
            }
        )

    pathway_transfer: list[PathwayTransferResult] = []
    for p in pathway_results:
        if p["disposition"] == "tested":
            rep = pathway_replication[p["pathway_id"]]
            same_direction = (p["t_camera"] > 0) == (rep["effect_direction"] > 0)
            pathway_transfer.append(
                {
                    "pathway_id": p["pathway_id"],
                    "discovery_p_camera": p["p_camera"],
                    "replication_p_camera": rep["p_camera"],
                    "same_direction": same_direction,
                    "direction_denominator": 1,
                    "correlation": None,
                }
            )
        else:
            pathway_transfer.append(
                {
                    "pathway_id": p["pathway_id"],
                    "discovery_p_camera": p["p_camera"],
                    "replication_p_camera": None,
                    "same_direction": None,
                    "direction_denominator": 0,
                    "correlation": None,
                }
            )

    return {
        "schema_version": 1,
        "scope": SCOPE_LABEL,
        "protocol_sha256": PROTOCOL_SHA256,
        "kabuki_completion_sha256": KABUKI_COMPLETION_SHA256,
        "promotes_t02_results": False,
        "real_clinical_data": False,
        "seed": ANALYSIS_SEED,
        "regions": regional_results,
        "pathways": pathway_results,
        "regional_bh": regional_bh,
        "pathway_bh": pathway_bh,
        "regional_transfer": regional_transfer,
        "pathway_transfer": pathway_transfer,
    }


def _sanitize_json_value(value: object) -> object:
    """Recursively convert non-finite floats (NaN/Inf) to None for RFC 8259 JSON."""
    if isinstance(value, float):
        return None if (math.isnan(value) or math.isinf(value)) else value
    if isinstance(value, Mapping):
        mapping_val = cast(Mapping[object, object], value)
        return {str(k): _sanitize_json_value(v) for k, v in mapping_val.items()}
    if isinstance(value, (list, tuple)):
        seq_val = cast(Sequence[object], value)
        return [_sanitize_json_value(item) for item in seq_val]
    return value


def _dumps_strict_json(payload: object, *, indent: int | None = 2) -> str:
    """Serialize payload as strict RFC 8259 JSON with non-finite floats mapped to null."""
    sanitized = _sanitize_json_value(payload)
    return json.dumps(sanitized, indent=indent, allow_nan=False)


def _expect_value_error(fn: Callable[[], object]) -> bool:
    try:
        fn()
    except ValueError:
        return True
    return False


def run_falsification_checks(inference: InferenceBundle) -> FalsificationReport:
    """Execute negative-control and fail-closed falsification checks."""
    checks: list[FalsificationCheck] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": passed, "detail": detail})

    record(
        "synthetic_scope_does_not_admit_science",
        inference["scope"] == SCOPE_LABEL
        and not inference["promotes_t02_results"]
        and not inference["real_clinical_data"],
        "Synthetic fixtures do not admit regional/pathway scientific results",
    )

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

    base_probes = [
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

    high_corr_regions = [
        r
        for r in inference["regions"]
        if r["disposition"] == "tested"
        and r["probe_count"] >= 10
        and not math.isnan(r["p_brown"])
        and not math.isnan(r["p_fisher_naive"])
    ]
    if high_corr_regions:
        record(
            "brown_conservative_at_high_correlation",
            all(r["p_brown"] >= r["p_fisher_naive"] for r in high_corr_regions),
            (
                f"Brown p-value >= naive Fisher p-value across "
                f"{len(high_corr_regions)} qualifying correlated region(s) (probes >= 10)"
            ),
        )
    else:
        record(
            "brown_conservative_at_high_correlation",
            False,
            "Unavailable: zero qualifying tested regions with probe_count >= 10",
        )

    high_corr_pathways = [
        p
        for p in inference["pathways"]
        if p["disposition"] == "tested"
        and p["mean_inter_gene_corr"] >= 0.15
        and not math.isnan(p["p_camera"])
        and not math.isnan(p["p_naive"])
    ]
    if high_corr_pathways:
        record(
            "camera_conservative_at_high_correlation",
            all(p["p_camera"] >= p["p_naive"] for p in high_corr_pathways),
            (
                f"CAMERA p-value >= naive t-test p-value across "
                f"{len(high_corr_pathways)} qualifying correlated pathway(s) (rho >= 0.15)"
            ),
        )
    else:
        record(
            "camera_conservative_at_high_correlation",
            False,
            "Unavailable: zero qualifying tested pathways with mean_inter_gene_corr >= 0.15",
        )

    tested_regions = sum(1 for r in inference["regions"] if r["disposition"] == "tested")
    record(
        "regional_bh_tested_count_matches",
        inference["regional_bh"]["tested_count"] == tested_regions,
        f"BH tested_count={inference['regional_bh']['tested_count']} matches tested regions={tested_regions}",
    )

    tested_pathways = sum(1 for p in inference["pathways"] if p["disposition"] == "tested")
    record(
        "pathway_bh_tested_count_matches",
        inference["pathway_bh"]["tested_count"] == tested_pathways,
        f"BH tested_count={inference['pathway_bh']['tested_count']} matches tested pathways={tested_pathways}",
    )

    record(
        "unsigned_regional_direction_remains_unavailable",
        len(inference["regional_transfer"]) == len(inference["regions"])
        and all(
            t["same_direction"] is None and t["direction_denominator"] == 0
            for t in inference["regional_transfer"]
        ),
        "Brown's unsigned regional test supplies no direction-comparison denominator",
    )

    pathway_transfer_tested = sum(
        1 for t in inference["pathway_transfer"] if t["direction_denominator"] > 0
    )
    record(
        "pathway_transfer_denominator_matches_tested",
        pathway_transfer_tested == tested_pathways,
        f"Transfer tested={pathway_transfer_tested} matches pathway tested={tested_pathways}",
    )

    all_passed = all(item["passed"] for item in checks)
    return {
        "schema_version": 1,
        "scope": SCOPE_LABEL,
        "promotes_t02_results": False,
        "real_clinical_data": False,
        "all_passed": all_passed,
        "passed_count": sum(1 for item in checks if item["passed"]),
        "total_count": len(checks),
        "checks": checks,
    }


def render_readme(
    inference: InferenceBundle,
    falsification: FalsificationReport,
) -> str:
    """Render concise MD013-compliant (<= 80 chars/line) qualification summary."""
    check_by_name = {item["check"]: item for item in falsification["checks"]}
    brown_check = check_by_name.get("brown_conservative_at_high_correlation")
    camera_check = check_by_name.get("camera_conservative_at_high_correlation")
    brown_verified = brown_check is not None and brown_check["passed"]
    camera_verified = camera_check is not None and camera_check["passed"]
    if brown_verified and camera_verified:
        conservatism_line = (
            "- Brown and CAMERA conservatism vs naive verified on correlated controls."
        )
    else:
        brown_status = "passed" if brown_verified else "unverified"
        camera_status = "passed" if camera_verified else "unverified"
        conservatism_line = (
            f"- Conservatism checks incomplete (Brown: {brown_status}; CAMERA: {camera_status})."
        )
    lines = [
        "# T02 regional/pathway synthetic calibration",
        "",
        "Date: 15 December 2026.",
        f"Scope: `{SCOPE_LABEL}`.",
        f"Reference CpG protocol: `{PROTOCOL_SHA256[:16]}...` (86911df6).",
        f"Reference CpG completion: `{KABUKI_COMPLETION_SHA256[:16]}...`.",
        "No clinical data is read or fitted here; synthetic fixtures for calibration only.",
        "Does not promote T02.results. Scientific regional/pathway execution is held.",
        "The CpG reference hashes do not supply regional/pathway admission.",
        "",
        "## Regional (Brown DMR) summary",
        "",
        f"- Total regions: {len(inference['regions'])}",
        f"- Tested (>=3 probes): {inference['regional_bh']['tested_count']}",
        f"- Held (insufficient probes): {inference['regional_bh']['missing_count']}",
        f"- BH tested family size: {inference['regional_bh']['family_size']}",
        f"- BH significant (q <= 0.05): {sum(1 for r in inference['regional_bh']['results'] if r['q_bh'] is not None and r['q_bh'] <= 0.05)}",
        "",
        "## Pathway (CAMERA) summary",
        "",
        f"- Total pathways: {len(inference['pathways'])}",
        f"- Tested (>=3 genes): {inference['pathway_bh']['tested_count']}",
        f"- Held (insufficient genes): {inference['pathway_bh']['missing_count']}",
        f"- BH tested family size: {inference['pathway_bh']['family_size']}",
        f"- BH significant (q <= 0.05): {sum(1 for r in inference['pathway_bh']['results'] if r['q_bh'] is not None and r['q_bh'] <= 0.05)}",
        "",
        "## Replication transfer",
        "",
        f"- Regions with replication: {sum(1 for t in inference['regional_transfer'] if t['replication_p_brown'] is not None)}",
        f"- Pathways with replication: {sum(1 for t in inference['pathway_transfer'] if t['replication_p_camera'] is not None)}",
        f"- Region direction agreement: {sum(1 for t in inference['regional_transfer'] if t['same_direction'])}/{sum(1 for t in inference['regional_transfer'] if t['direction_denominator'] > 0)}",
        "- Regional direction is unavailable: Brown statistics are unsigned.",
        f"- Pathway direction agreement: {sum(1 for t in inference['pathway_transfer'] if t['same_direction'])}/{sum(1 for t in inference['pathway_transfer'] if t['direction_denominator'] > 0)}",
        "",
        "## Falsification summary",
        "",
        (
            f"- Checks passed: {falsification['passed_count']}/"
            f"{falsification['total_count']} "
            f"(all_passed={falsification['all_passed']})."
        ),
        "- Missing/masked probes stay explicit without imputation.",
        "- Full-family BH retains failed regions/pathways with explicit status.",
        conservatism_line,
        "",
    ]
    return "\n".join(lines)


def write_qualification_bundle(
    out_dir: Path, inference: InferenceBundle, falsification: FalsificationReport
) -> None:
    """Write a fresh non-promoting synthetic calibration bundle."""
    if (
        inference["scope"] != SCOPE_LABEL
        or inference["promotes_t02_results"]
        or inference["real_clinical_data"]
        or falsification["scope"] != SCOPE_LABEL
        or falsification["promotes_t02_results"]
        or falsification["real_clinical_data"]
    ):
        raise ValueError("Only non-promoting synthetic calibration can be written")
    if not falsification["all_passed"]:
        raise RuntimeError("One or more falsification checks failed")
    out_dir.mkdir(parents=True, exist_ok=False)
    (out_dir / "regional-results.json").write_text(
        _dumps_strict_json(inference["regions"], indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "pathway-results.json").write_text(
        _dumps_strict_json(inference["pathways"], indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "regional-bh.json").write_text(
        _dumps_strict_json(inference["regional_bh"], indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "pathway-bh.json").write_text(
        _dumps_strict_json(inference["pathway_bh"], indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "regional-transfer.json").write_text(
        _dumps_strict_json(inference["regional_transfer"], indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "pathway-transfer.json").write_text(
        _dumps_strict_json(inference["pathway_transfer"], indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "falsification-checks.json").write_text(
        _dumps_strict_json(falsification, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "README.md").write_text(render_readme(inference, falsification), encoding="utf-8")


def run_execute_mode(args: argparse.Namespace) -> int:
    """Keep scientific execution closed before source reads or output creation."""
    raise ValueError(
        "Scientific regional/pathway execution is unavailable: qualified cohort inputs "
        "and separate regional/pathway admission are required"
    )


def run_calibration_mode(args: argparse.Namespace) -> int:
    """Write synthetic calibration only, with no scientific admission or promotion."""
    root = Path(args.root) if args.root else Path(__file__).resolve().parents[1]
    out_dir = args.output

    inference = run_regional_pathway_analysis(root)
    falsification = run_falsification_checks(inference)
    write_qualification_bundle(out_dir, inference, falsification)

    print(
        json.dumps(
            {
                "scope": SCOPE_LABEL,
                "output": str(out_dir),
                "promotes_t02_results": False,
                "real_clinical_data": False,
                "all_passed": falsification["all_passed"],
                "passed_count": falsification["passed_count"],
                "total_count": falsification["total_count"],
                "regions_total": len(inference["regions"]),
                "regions_tested": inference["regional_bh"]["tested_count"],
                "pathways_total": len(inference["pathways"]),
                "pathways_tested": inference["pathway_bh"]["tested_count"],
            }
        )
    )
    return 0


def build_probe_list(
    cpg_effects: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Convert CpG effects to probe list for binning."""
    probes: list[dict[str, object]] = []
    for row in cpg_effects:
        raw_pval = row.get("pval")
        if raw_pval is None:
            pval: float | None = None
        elif isinstance(raw_pval, bool) or not isinstance(raw_pval, (int, float)):
            raise ValueError(f"probe pval must be numeric or None; got {raw_pval!r}")
        else:
            pval = float(raw_pval)
        raw_pos = row["pos"]
        if isinstance(raw_pos, bool) or not isinstance(raw_pos, int):
            raise ValueError(f"probe pos must be an integer; got {raw_pos!r}")
        probes.append(
            {
                "probe_id": str(row["probe_id"]),
                "chrom": str(row["chrom"]),
                "pos": raw_pos,
                "pval": pval,
                "masked": bool(row.get("masked", False)),
            }
        )
    return probes


def run_regional_inference(
    cpg_effects: Sequence[Mapping[str, object]],
    config: RegionalInferenceConfig = DEFAULT_REGIONAL_CONFIG,
) -> tuple[list[RegionBin], list[BrownRegionResult | None], BHResultSummary]:
    """Run Brown DMR inference while preserving 1-to-1 region alignment across all bins.

    Returns ``(all_bins, region_results, bh_summary)`` where every index ``i`` refers
    to the exact same genomic bin across all three sequences. Bins failing the
    ``min_probes_per_bin`` threshold remain in ``all_bins`` with ``None`` in
    ``region_results[i]`` and ``missing_none`` in ``bh_summary["results"][i]``.
    """
    validated = validate_regional_config(cast(Mapping[str, object], config))
    probes = build_probe_list(cpg_effects)
    bins = bin_probes_to_regions(probes, max_gap_bp=validated["bin_max_gap_bp"])

    region_results: list[BrownRegionResult | None] = []
    all_pvals: list[float | None] = []

    for bin_ in bins:
        obs_pvals = bin_["observed_pvals"]
        if bin_["observed_count"] < validated["min_probes_per_bin"]:
            region_results.append(None)
            all_pvals.append(None)
            continue
        k = len(obs_pvals)
        corr = [[validated["ar1_rho"] ** abs(i - j) for j in range(k)] for i in range(k)]
        res = brown_region_test(obs_pvals, corr)
        region_results.append(res)
        all_pvals.append(res["p_brown"])

    bh_summary = benjamini_hochberg(all_pvals)
    return bins, region_results, bh_summary


def run_pathway_inference(
    gene_stats: Sequence[float],
    pathway_indices: Sequence[Sequence[int]],
    config: PathwayInferenceConfig = DEFAULT_PATHWAY_CONFIG,
) -> tuple[list[CameraTestResult], list[BHResultSummary]]:
    """Run CAMERA competitive pathway tests with full-family BH."""
    validated = validate_pathway_config(cast(Mapping[str, object], config))
    pathway_results: list[CameraTestResult] = []
    pathway_pvals: list[float | None] = []

    for indices in pathway_indices:
        res = camera_competitive_test(gene_stats, indices, validated["mean_inter_gene_corr"])
        pathway_results.append(res)
        pathway_pvals.append(res["p_camera"])

    bh_summary = benjamini_hochberg(pathway_pvals)
    return pathway_results, [bh_summary]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Freeze subcommand: configuration freeze only
    freeze_parser = subparsers.add_parser(
        "freeze", help="Freeze inference configuration and method specification"
    )
    freeze_parser.add_argument("--config", type=Path, help="Frozen inference config JSON")
    freeze_parser.add_argument(
        "--out-dir", type=Path, required=True, help="Output directory for this freeze"
    )

    # Calibrate subcommand: synthetic calibration only
    calibrate_parser = subparsers.add_parser(
        "calibrate", help="Write synthetic calibration without promoting scientific results"
    )
    calibrate_parser.add_argument(
        "--root", type=Path, help="Repository root (default: auto-detect)"
    )
    calibrate_parser.add_argument("--output", type=Path, required=True, help="Output directory")

    # Execute subcommand: held (not implemented)
    execute_parser = subparsers.add_parser(
        "execute", help="Scientific execution is held pending regional/pathway admission"
    )
    execute_parser.add_argument("--root", type=Path, help="Repository root (default: auto-detect)")
    execute_parser.add_argument("--output", type=Path, required=True, help="Output directory")

    # Execute-real subcommand: real execution on admitted cohorts
    execute_real_parser = subparsers.add_parser(
        "execute-real", help="Held until verified separate regional/pathway admission"
    )
    execute_real_parser.add_argument(
        "--root", type=Path, help="Repository root (default: auto-detect)"
    )
    execute_real_parser.add_argument("--output", type=Path, required=True, help="Output directory")
    execute_real_parser.add_argument(
        "--admission",
        type=Path,
        required=True,
        help="Path to frozen admission.tsv (kabuki-native-cpg-v1)",
    )
    execute_real_parser.add_argument(
        "--admission-sha256", required=True, help="SHA-256 of frozen admission record"
    )
    execute_real_parser.add_argument(
        "--n1-sha256", required=True, help="SHA-256 of frozen N1 record"
    )
    execute_real_parser.add_argument(
        "--discovery-bundle",
        type=Path,
        required=True,
        help="Native discovery primary-family output directory (execution held)",
    )
    execute_real_parser.add_argument(
        "--replication-bundle",
        type=Path,
        required=True,
        help="Native replication primary-family output directory (execution held)",
    )
    execute_real_parser.add_argument(
        "--discovery-bundle-sha256", required=True, help="SHA-256 of discovery bundle manifest"
    )
    execute_real_parser.add_argument(
        "--replication-bundle-sha256", required=True, help="SHA-256 of replication bundle manifest"
    )
    execute_real_parser.add_argument(
        "--region-membership",
        type=Path,
        required=True,
        help="Path to frozen region membership TSV (region_id, probe_id, chrom, start_bp, end_bp)",
    )
    execute_real_parser.add_argument(
        "--pathway-membership",
        type=Path,
        required=True,
        help="Path to frozen pathway membership TSV (pathway_id, pathway_name, gene_id)",
    )
    execute_real_parser.add_argument(
        "--gene-universe",
        type=Path,
        required=True,
        help="Path to eligible gene universe TSV (gene_id)",
    )
    execute_real_parser.add_argument(
        "--probe-to-gene",
        type=Path,
        required=True,
        help="Path to probe-to-gene mapping TSV (probe_id, gene_id)",
    )
    execute_real_parser.add_argument(
        "--ar1-rho",
        type=float,
        default=0.5,
        help="AR(1) correlation parameter calibrated on discovery cohort",
    )
    execute_real_parser.add_argument(
        "--mean-inter-gene-corr",
        type=float,
        default=0.01,
        help="Mean inter-gene correlation calibrated on discovery cohort",
    )

    args = parser.parse_args(argv)

    if args.command == "freeze":
        return run_freeze_mode(args)
    if args.command == "execute":
        return run_execute_mode(args)
    if args.command == "execute-real":
        return run_execute_real_mode(args)
    return run_calibration_mode(args)


def run_freeze_mode(args: argparse.Namespace) -> int:
    """Freeze inference configuration and method specification."""
    if args.config is not None:
        regional_cfg, pathway_cfg = load_inference_config(args.config)
        config_origin = "supplied_config"
    else:
        regional_cfg = validate_regional_config(cast(Mapping[str, object], DEFAULT_REGIONAL_CONFIG))
        pathway_cfg = validate_pathway_config(cast(Mapping[str, object], DEFAULT_PATHWAY_CONFIG))
        config_origin = "defaults"

    if args.out_dir.exists() or args.out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {args.out_dir}")

    args.out_dir.mkdir(parents=True, exist_ok=True)

    config_payload = {
        "schema_version": 1,
        "scope": "T02 regional/pathway inference configuration freeze",
        "config_origin": config_origin,
        "regional": regional_cfg,
        "pathway": pathway_cfg,
    }
    (args.out_dir / "inference-config.json").write_text(
        _dumps_strict_json(config_payload, indent=2) + "\n", encoding="utf-8"
    )

    spec = {
        "schema_version": 1,
        "scope": "T02 regional (Brown DMR) and pathway (CAMERA) inference methods",
        "regional_method": {
            "name": "Brown correlated Fisher combined p-value with AR(1) covariance",
            "reference": "Kost & McDermott (2002), Brown (1975)",
            "binning": (
                f"{regional_cfg['bin_max_gap_bp']} bp max gap, "
                f"minimum {regional_cfg['min_probes_per_bin']} probes per bin, no imputation"
            ),
            "ar1_rho": regional_cfg["ar1_rho"],
            "bh_alpha": regional_cfg["bh_alpha"],
            "multiplicity": "Full-family Benjamini-Hochberg across all bins",
        },
        "pathway_method": {
            "name": "CAMERA variance inflation factor adjusted competitive test",
            "reference": "Wu & Smyth (2012)",
            "mean_inter_gene_corr": pathway_cfg["mean_inter_gene_corr"],
            "bh_alpha": pathway_cfg["bh_alpha"],
            "correlation": "Configuration value only. Empirical calibration is unverified.",
            "multiplicity": "Full-family Benjamini-Hochberg across all pathways",
        },
        "frozen_protocol": "86911df6",
        "frozen_protocol_scope": "selected_cpg_only",
        "regional_pathway_n1_verified": False,
        "scientific_admission": False,
        "requires_cohort_admission": True,
    }
    (args.out_dir / "method-spec.json").write_text(
        _dumps_strict_json(spec, indent=2) + "\n", encoding="utf-8"
    )

    readme = [
        "# T02 Regional/Pathway Inference Framework",
        "",
        "Date: 14 December 2026.",
        "Scope: Method definition freeze only.",
        "Protocol 86911df6 covers the earlier CpG scope only.",
        "Empirical regional and pathway execution remains disabled.",
        "Does not promote T02.results without receiving evidence.",
        "",
        "## Regional (DMR) Method",
        "- Brown correlated Fisher combined p-value",
        f"- AR(1) covariance with frozen rho = {regional_cfg['ar1_rho']}",
        (
            f"- {regional_cfg['bin_max_gap_bp']} bp max gap, "
            f"min {regional_cfg['min_probes_per_bin']} probes, no imputation"
        ),
        f"- Full-family BH multiplicity control (alpha = {regional_cfg['bh_alpha']})",
        "",
        "## Pathway Method",
        "- CAMERA VIF-adjusted competitive test",
        f"- Frozen mean inter-gene correlation = {pathway_cfg['mean_inter_gene_corr']}",
        f"- Full-family BH multiplicity control (alpha = {pathway_cfg['bh_alpha']})",
        "",
        "## Next Steps",
        "1. Obtain a separately reviewed regional and pathway N1 and cohort admission.",
        "2. Verify native technical exports, independent membership and covariance quality.",
        "3. Freeze discovery loci, measured genes, competitive complements and calibration.",
        "4. Require independent receiving before interpreting any empirical result.",
        "",
    ]
    (args.out_dir / "README.md").write_text("\n".join(readme), encoding="utf-8")

    print(json.dumps({"output": str(args.out_dir), "status": "config_frozen"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
