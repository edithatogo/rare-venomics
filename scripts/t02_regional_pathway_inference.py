#!/usr/bin/env python3
"""T02 regional (DMR) and pathway (CAMERA) inference framework.

Scope: method definition only; execution requires admitted cohorts and
frozen protocol 86911df6. Does not promote T02.results without receiving
cohort admission and actual execution receipts.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypedDict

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


def load_cpg_effects(path: Path) -> list[dict[str, Any]]:
    """Load CpG effect table with probe_id, chrom, pos, pval, effect, se."""
    # Placeholder for actual data loading; real data is private.
    raise NotImplementedError("Private data loading not implemented in public framework")


def build_probe_list(cpg_effects: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Convert CpG effects to probe list for binning."""
    probes: list[dict[str, Any]] = []
    for row in cpg_effects:
        pval = row.get("pval")
        probes.append(
            {
                "probe_id": str(row["probe_id"]),
                "chrom": str(row["chrom"]),
                "pos": int(row["pos"]),
                "pval": None if pval is None else float(pval),
                "masked": row.get("masked", False),
            }
        )
    return probes


def run_regional_inference(
    cpg_effects: Sequence[Mapping[str, Any]],
    config: RegionalInferenceConfig = DEFAULT_REGIONAL_CONFIG,
) -> tuple[list[RegionBin], list[BrownRegionResult], BHResultSummary]:
    """Run Brown DMR inference on binned CpG effects."""
    probes = build_probe_list(cpg_effects)
    bins = bin_probes_to_regions(probes, max_gap_bp=config["bin_max_gap_bp"])
    qualified_bins = [b for b in bins if b["observed_count"] >= config["min_probes_per_bin"]]

    region_results: list[BrownRegionResult] = []
    region_pvals: list[float | None] = []

    for bin_ in qualified_bins:
        obs_pvals = bin_["observed_pvals"]
        if not obs_pvals:
            region_pvals.append(None)
            continue
        k = len(obs_pvals)
        corr = [[config["ar1_rho"] ** abs(i - j) for j in range(k)] for i in range(k)]
        res = brown_region_test(obs_pvals, corr)
        region_results.append(res)
        region_pvals.append(res["p_brown"])

    # Full-family BH across all tested bins
    all_pvals: list[float | None] = []
    qualified_idx = 0
    for bin_ in bins:
        if bin_["observed_count"] >= config["min_probes_per_bin"]:
            all_pvals.append(region_pvals[qualified_idx])
            qualified_idx += 1
        else:
            all_pvals.append(None)

    bh_summary = benjamini_hochberg(all_pvals)
    return qualified_bins, region_results, bh_summary


def run_pathway_inference(
    gene_stats: Sequence[float],
    pathway_indices: Sequence[Sequence[int]],
    config: PathwayInferenceConfig = DEFAULT_PATHWAY_CONFIG,
) -> tuple[list[CameraTestResult], list[BHResultSummary]]:
    """Run CAMERA competitive pathway tests with full-family BH."""
    pathway_results: list[CameraTestResult] = []
    pathway_pvals: list[float | None] = []

    for indices in pathway_indices:
        res = camera_competitive_test(gene_stats, indices, config["mean_inter_gene_corr"])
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

    if args.out_dir.exists() or args.out_dir.is_symlink():
        raise FileExistsError(f"Use a fresh --out-dir; refusing to replace {args.out_dir}")

    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Write frozen config for provenance
    config = {
        "schema_version": 1,
        "scope": "T02 regional/pathway inference configuration freeze",
        "regional": DEFAULT_REGIONAL_CONFIG,
        "pathway": DEFAULT_PATHWAY_CONFIG,
    }
    (args.out_dir / "inference-config.json").write_text(
        json.dumps(config, indent=2) + "\n", encoding="utf-8"
    )

    # Write method specification
    spec = {
        "schema_version": 1,
        "scope": "T02 regional (Brown DMR) and pathway (CAMERA) inference methods",
        "regional_method": {
            "name": "Brown correlated Fisher combined p-value with AR(1) covariance",
            "reference": "Kost & McDermott (2002), Brown (1975)",
            "binning": "1 kb max gap, minimum 3 probes per bin, no imputation",
            "multiplicity": "Full-family Benjamini-Hochberg across all bins",
        },
        "pathway_method": {
            "name": "CAMERA variance inflation factor adjusted competitive test",
            "reference": "Wu & Smyth (2012)",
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
        "- AR(1) covariance with frozen rho",
        "- 1 kb binning, min 3 probes, no imputation",
        "- Full-family BH multiplicity control",
        "",
        "## Pathway Method",
        "- CAMERA VIF-adjusted competitive test",
        "- Frozen mean inter-gene correlation",
        "- Full-family BH multiplicity control",
        "",
        "## Next Steps",
        "1. Obtain cohort admission for regional/pathway scope",
        "2. Estimate real covariance/inter-gene correlation from discovery data",
        "3. Execute on admitted GSE97362 11+11 and GSE116300 9+9",
        "4. Receive independent replication effects",
    ]
    (args.out_dir / "README.md").write_text("\n".join(readme), encoding="utf-8")

    print(json.dumps({"output": str(args.out_dir), "status": "config_frozen"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
