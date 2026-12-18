#!/usr/bin/env python3
"""T02 regional/pathway E2/E3 transfer for Kabuki discovery/replication.

Scope: synthetic_method_calibration_only; does not promote T02.results.
Implements Brown region and CAMERA pathway transfer of frozen discovery
definitions on independently admitted synthetic participants.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypedDict

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t02-regional-pathway-transfer-2026-12-17"
SCOPE_LABEL = "synthetic_method_calibration_only; does not promote T02.results"


class RegionResult(TypedDict):
    region_id: str
    probe_count: int
    effect: float
    ci_lower: float
    ci_upper: float
    p: float
    bh: float
    selected: bool


class PathwayResult(TypedDict):
    pathway_id: str
    gene_count: int
    set_size: int
    effect: float
    ci_lower: float
    ci_upper: float
    p: float
    bh: float
    selected: bool


class TransferFamilyRow(TypedDict):
    id: str
    discovery_effect: float
    discovery_ci_lower: float
    discovery_ci_upper: float
    discovery_bh: float
    replication_status: str
    replication_effect: float
    replication_ci_lower: float
    replication_ci_upper: float
    replication_p: float
    replication_bh: float
    replication_selected_bh: str
    direction: str
    selected_family_bh_le_0_05: str


class TransferSummary(TypedDict):
    status: str
    discovery_tested: int
    replication_tested: int
    discovery_selected: int
    replication_eligible: int
    replication_missing: int
    selected_family_bh_le_0_05: int
    same_direction: int
    opposite_direction: int
    zero_effect_pairs: int
    direction_denominator: int
    direction_agreement: float | None
    correlation: dict[str, Any]


def adjust_bh(probabilities: list[float]) -> list[float]:
    """Adjust the entire supplied family, retaining original order and ties."""
    if any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities):
        raise ValueError("invalid probability")
    result = [0.0] * len(probabilities)
    order = sorted(range(len(result)), key=probabilities.__getitem__)
    bound = 1.0
    for rank, index in reversed(list(enumerate(order, 1))):
        bound = min(bound, probabilities[index] * len(result) / rank)
        result[index] = bound
    return result


def average_ranks(values: list[float]) -> list[float]:
    """Return one-based average ranks, with exact numerical ties preserved."""
    if any(not math.isfinite(x) for x in values):
        raise ValueError("nonfinite correlation input")
    ranks = [0.0] * len(values)
    order = sorted(range(len(values)), key=values.__getitem__)
    first = 0
    while first < len(order):
        last = first + 1
        while last < len(order) and values[order[last]] == values[order[first]]:
            last += 1
        for index in order[first:last]:
            ranks[index] = (first + 1 + last) / 2
        first = last
    return ranks


def correlations(left: list[float], right: list[float]) -> dict[str, Any]:
    if len(left) != len(right) or any(not math.isfinite(x) for x in left + right):
        raise ValueError("invalid paired effects")
    if len(left) < 3:
        return {"status": "undefined_fewer_than_three_pairs", "pairs": len(left)}
    if len(set(left)) < 2 or len(set(right)) < 2:
        return {"status": "undefined_constant_effects", "pairs": len(left)}
    return {
        "status": "descriptive_only",
        "pairs": len(left),
        "pearson": statistics.correlation(left, right),
        "spearman": statistics.correlation(average_ranks(left), average_ranks(right)),
        "p_value_or_independent_cpg_interval": "not_computed",
    }


def transfer_family(
    discovery: Sequence[Mapping[str, Any]],
    replication: Sequence[Mapping[str, Any]],
    selected_ids: list[str],
    id_key: str = "region_id",
) -> tuple[list[TransferFamilyRow], TransferSummary]:
    """Compare only the prospectively selected family, including missing members."""
    disc = {r[id_key]: r for r in discovery}
    repl = {r[id_key]: r for r in replication}
    if len(disc) != len(discovery) or len(repl) != len(replication):
        raise ValueError("duplicate fitted feature")
    disc_selected = [r[id_key] for r in discovery if float(r["bh"]) <= 0.05]
    if selected_ids != disc_selected:
        raise ValueError("selection differs from frozen discovery rule")
    paired = [rid for rid in selected_ids if rid in repl]
    repl_pvals = [float(repl[rid]["p"]) for rid in paired]
    adjusted = dict(zip(paired, adjust_bh(repl_pvals), strict=True))
    rows: list[TransferFamilyRow] = []
    same = opposite = zero = evidence = 0
    left: list[float] = []
    right: list[float] = []
    for rid in selected_ids:
        d = disc[rid]
        if rid not in repl:
            rows.append(
                {
                    "id": rid,
                    "discovery_effect": d["effect"],
                    "discovery_ci_lower": d["ci_lower"],
                    "discovery_ci_upper": d["ci_upper"],
                    "discovery_bh": d["bh"],
                    "replication_status": "not_eligible",
                    "replication_effect": float("nan"),
                    "replication_ci_lower": float("nan"),
                    "replication_ci_upper": float("nan"),
                    "replication_p": float("nan"),
                    "replication_bh": float("nan"),
                    "replication_selected_bh": "NA",
                    "direction": "not_eligible",
                    "selected_family_bh_le_0_05": "FALSE",
                }
            )
            continue
        r = repl[rid]
        a, b = float(d["effect"]), float(r["effect"])
        left.append(a)
        right.append(b)
        direction = "undefined_zero_effect"
        if a == 0 or b == 0:
            zero += 1
        elif (a > 0) == (b > 0):
            same += 1
            direction = "same"
        else:
            opposite += 1
            direction = "opposite"
        if adjusted[rid] <= 0.05:
            evidence += 1
        rows.append(
            {
                "id": rid,
                "discovery_effect": d["effect"],
                "discovery_ci_lower": d["ci_lower"],
                "discovery_ci_upper": d["ci_upper"],
                "discovery_bh": d["bh"],
                "replication_status": "eligible",
                "replication_effect": r["effect"],
                "replication_ci_lower": r["ci_lower"],
                "replication_ci_upper": r["ci_upper"],
                "replication_p": r["p"],
                "replication_bh": r["bh"],
                "replication_selected_bh": f"{adjusted[rid]:.17g}",
                "direction": direction,
                "selected_family_bh_le_0_05": "TRUE" if adjusted[rid] <= 0.05 else "FALSE",
            }
        )
    summary: TransferSummary = {
        "status": "empty_selection_no_selected_family_test" if not selected_ids else "received",
        "discovery_tested": len(discovery),
        "replication_tested": len(replication),
        "discovery_selected": len(selected_ids),
        "replication_eligible": len(paired),
        "replication_missing": len(selected_ids) - len(paired),
        "selected_family_bh_le_0_05": evidence,
        "same_direction": same,
        "opposite_direction": opposite,
        "zero_effect_pairs": zero,
        "direction_denominator": same + opposite,
        "direction_agreement": same / (same + opposite) if same + opposite else None,
        "correlation": correlations(left, right),
    }
    return rows, summary


def run_transfer(
    discovery_region_path: Path,
    replication_region_path: Path,
    discovery_pathway_path: Path,
    replication_pathway_path: Path,
    frozen_region_selection_path: Path,
    frozen_pathway_selection_path: Path,
    out_dir: Path,
) -> dict[str, Any]:
    """Run E2/E3 transfer for regional and pathway families."""
    out_dir.mkdir(parents=True, exist_ok=False)

    REQUIRED_RESULT_COLUMNS = {
        "effect",
        "ci_lower",
        "ci_upper",
        "p",
        "bh",
    }

    def _sha256(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    def load_results(path: Path, id_key: str) -> Sequence[Mapping[str, Any]]:
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f, delimiter="\t")
            if reader.fieldnames is None:
                raise ValueError(f"empty or invalid TSV: {path}")
            missing = REQUIRED_RESULT_COLUMNS - set(reader.fieldnames)
            if missing:
                raise ValueError(f"missing required columns in {path}: {sorted(missing)}")
            if id_key not in reader.fieldnames:
                raise ValueError(f"missing id column '{id_key}' in {path}")
            rows: list[dict[str, Any]] = []
            for i, row in enumerate(reader):
                converted: dict[str, Any] = {}
                for col in reader.fieldnames:
                    if col in ("effect", "ci_lower", "ci_upper", "p", "bh"):
                        try:
                            val = float(row[col])
                        except (ValueError, KeyError) as e:
                            raise ValueError(f"invalid {col} at row {i + 1} in {path}: {e}") from e
                        if not math.isfinite(val):
                            raise ValueError(
                                f"non-finite {col} at row {i + 1} in {path}: {row[col]}"
                            )
                        converted[col] = val
                    else:
                        converted[col] = row[col]
                # Validate probability bounds for p and bh
                for col in ("p", "bh"):
                    val = float(converted[col])
                    if not 0 <= val <= 1:
                        raise ValueError(
                            f"{col} out of bounds [0,1] at row {i + 1} in {path}: {val}"
                        )
                rows.append(converted)
            return rows

    def load_selection(path: Path) -> list[str]:
        with path.open(encoding="utf-8") as f:
            ids = [line.strip() for line in f if line.strip()]
        if len(set(ids)) != len(ids):
            raise ValueError(f"duplicate ids in selection file: {path}")
        return ids

    disc_regions = load_results(discovery_region_path, "region_id")
    repl_regions = load_results(replication_region_path, "region_id")
    disc_pathways = load_results(discovery_pathway_path, "pathway_id")
    repl_pathways = load_results(replication_pathway_path, "pathway_id")
    frozen_regions = load_selection(frozen_region_selection_path)
    frozen_pathways = load_selection(frozen_pathway_selection_path)

    region_rows, region_summary = transfer_family(
        disc_regions, repl_regions, frozen_regions, id_key="region_id"
    )
    pathway_rows, pathway_summary = transfer_family(
        disc_pathways, repl_pathways, frozen_pathways, id_key="pathway_id"
    )

    def write_transfer(path: Path, rows: list[TransferFamilyRow]) -> None:
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "id",
                    "discovery_effect",
                    "discovery_ci_lower",
                    "discovery_ci_upper",
                    "discovery_bh",
                    "replication_status",
                    "replication_effect",
                    "replication_ci_lower",
                    "replication_ci_upper",
                    "replication_p",
                    "replication_bh",
                    "replication_selected_bh",
                    "direction",
                    "selected_family_bh_le_0_05",
                ],
                delimiter="\t",
            )
            writer.writeheader()
            writer.writerows(rows)

    region_transfer_path = out_dir / "region-transfer.tsv"
    pathway_transfer_path = out_dir / "pathway-transfer.tsv"
    write_transfer(region_transfer_path, region_rows)
    write_transfer(pathway_transfer_path, pathway_rows)

    input_sha256 = {
        str(discovery_region_path): _sha256(discovery_region_path),
        str(replication_region_path): _sha256(replication_region_path),
        str(discovery_pathway_path): _sha256(discovery_pathway_path),
        str(replication_pathway_path): _sha256(replication_pathway_path),
        str(frozen_region_selection_path): _sha256(frozen_region_selection_path),
        str(frozen_pathway_selection_path): _sha256(frozen_pathway_selection_path),
    }
    output_sha256 = {
        "region-transfer.tsv": _sha256(region_transfer_path),
        "pathway-transfer.tsv": _sha256(pathway_transfer_path),
    }

    result = {
        "schema_version": 1,
        "scope": SCOPE_LABEL,
        "real_clinical_data": False,
        "promotes_t02_results": False,
        "region_transfer": region_summary,
        "pathway_transfer": pathway_summary,
        "input_sha256": input_sha256,
        "output_sha256": output_sha256,
    }
    (out_dir / "transfer-receipt.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discovery-regions", type=Path, required=True)
    parser.add_argument("--replication-regions", type=Path, required=True)
    parser.add_argument("--discovery-pathways", type=Path, required=True)
    parser.add_argument("--replication-pathways", type=Path, required=True)
    parser.add_argument("--frozen-region-selection", type=Path, required=True)
    parser.add_argument("--frozen-pathway-selection", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    run_transfer(
        args.discovery_regions,
        args.replication_regions,
        args.discovery_pathways,
        args.replication_pathways,
        args.frozen_region_selection,
        args.frozen_pathway_selection,
        args.out_dir,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
