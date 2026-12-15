#!/usr/bin/env python3
"""T02 regional (DMR) and pathway (CAMERA) inference framework.

Scope: method definition only; execution requires admitted cohorts and
frozen protocol 86911df6. Does not promote T02.results without receiving
cohort admission and actual execution receipts.
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TypedDict, cast

from t02_dmr_pathway_harness import (
    BHResultSummary,
    BrownRegionResult,
    CameraTestResult,
    RegionBin,
    benjamini_hochberg,
    bin_probes_to_regions,
    brown_region_test,
    camera_competitive_test,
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
_TOP_CONFIG_KEYS = frozenset({"regional", "pathway"})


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
    """Load CpG effect table with probe_id, chrom, pos, pval, effect, se."""
    raise NotImplementedError("Private data loading not implemented in public framework")


def build_probe_list(cpg_effects: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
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
    parser.add_argument("--config", type=Path, help="Frozen inference config JSON")
    parser.add_argument(
        "--out-dir", type=Path, required=True, help="Output directory for this freeze"
    )
    args = parser.parse_args(argv)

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
        json.dumps(config_payload, indent=2) + "\n", encoding="utf-8"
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
            "correlation": "Fixed mean inter-gene correlation, estimated from data",
            "multiplicity": "Full-family Benjamini-Hochberg across all pathways",
        },
        "frozen_protocol": "86911df6",
        "requires_cohort_admission": True,
    }
    (args.out_dir / "method-spec.json").write_text(
        json.dumps(spec, indent=2) + "\n", encoding="utf-8"
    )

    readme = [
        "# T02 Regional/Pathway Inference Framework",
        "",
        "Date: 14 December 2026.",
        "Scope: Method definition freeze only.",
        "Requires admitted cohorts and protocol 86911df6 before execution.",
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
        "1. Obtain cohort admission for regional/pathway scope",
        "2. Estimate real covariance/inter-gene correlation from discovery data",
        "3. Execute on admitted GSE97362 11+11 and GSE116300 9+9",
        "4. Receive independent replication effects",
        "",
    ]
    (args.out_dir / "README.md").write_text("\n".join(readme), encoding="utf-8")

    print(json.dumps({"output": str(args.out_dir), "status": "config_frozen"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
