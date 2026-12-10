"""Receive frozen discovery-selected CpG transfer in the private Kabuki route."""

from __future__ import annotations

import argparse
import csv
import math
import re
import statistics
from pathlib import Path
from typing import Any

import cohort_inference as inference
import cohort_m_receive as exchange
import cohort_native_qc as qc

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = ("primary", "sensitivity")
Record = dict[str, Any]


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


def correlations(left: list[float], right: list[float]) -> Record:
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


def selected_ids(path: Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(qc.tsv_rows(stream, ["probe", "selected"]))
    result = [row[0] for row in rows]
    if len(set(result)) != len(result) or any(
        re.fullmatch(r"cg[0-9]{8}", row[0]) is None or row[1] != "TRUE" for row in rows
    ):
        raise ValueError("invalid frozen selected list")
    return result


def transfer_family(
    discovery: list[dict[str, str]], replication: list[dict[str, str]], selected: list[str]
) -> tuple[list[list[str]], Record]:
    """Compare only the prospectively selected family, including missing members."""
    disc = {r["id"]: r for r in discovery}
    repl = {r["id"]: r for r in replication}
    if len(disc) != len(discovery) or len(repl) != len(replication):
        raise ValueError("duplicate fitted feature")
    if selected != [r["id"] for r in discovery if float(r["bh"]) <= 0.05]:
        raise ValueError("selection differs from frozen discovery rule")
    paired = [probe for probe in selected if probe in repl]
    adjusted = dict(zip(paired, adjust_bh([float(repl[p]["p"]) for p in paired]), strict=True))
    rows: list[list[str]] = []
    same = opposite = zero = evidence = 0
    left: list[float] = []
    right: list[float] = []
    for probe in selected:
        d = disc[probe]
        prefix = [probe, d["effect"], d["ci_lower"], d["ci_upper"], d["bh"]]
        if probe not in repl:
            rows.append([*prefix, "not_eligible", *(["NA"] * 8)])
            continue
        r = repl[probe]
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
        if adjusted[probe] <= 0.05:
            evidence += 1
        rows.append(
            [
                *prefix,
                "eligible",
                r["effect"],
                r["ci_lower"],
                r["ci_upper"],
                r["p"],
                r["bh"],
                format(adjusted[probe], ".17g"),
                direction,
                "TRUE" if adjusted[probe] <= 0.05 else "FALSE",
            ]
        )
    summary = {
        "status": "empty_selection_no_selected_family_test" if not selected else "received",
        "discovery_tested": len(discovery),
        "replication_tested": len(replication),
        "discovery_selected": len(selected),
        "replication_eligible": len(paired),
        "replication_missing": len(selected) - len(paired),
        "selected_family_bh_le_0_05": evidence,
        "same_direction": same,
        "opposite_direction": opposite,
        "zero_effect_pairs": zero,
        "direction_denominator": same + opposite,
        "direction_agreement": same / (same + opposite) if same + opposite else None,
        "correlation": correlations(left, right),
    }
    return rows, summary


def run(
    root: Path,
    admission: Path,
    selection: Path,
    discovery_review: Path,
    replication: Path,
    replication_review: Path,
    out: Path,
    *,
    admission_sha256: str,
    n1_sha256: str,
) -> Record:
    qc.execution_route()
    root, out = root.resolve(), out.absolute()
    if (
        out.resolve() != out
        or out == root / "data/silver"
        or not out.is_relative_to(root / "data/silver")
    ):
        raise ValueError("transfer output must be below private data/silver")
    admission, selection, discovery_review, replication, replication_review = (
        p.absolute()
        for p in (admission, selection, discovery_review, replication, replication_review)
    )
    n1, candidate, pins = inference.contracts(
        admission, admission_sha256=admission_sha256, n1_sha256=n1_sha256
    )
    if len({row["bundle_sha256"]["features.tsv"] for row in candidate["studies"]}) != 1:
        raise ValueError("cross-study feature identity differs; transfer is held")
    n1_pin = n1_sha256
    admission_pin = pins[admission]
    qualification, _ = inference.design.read_json(Path(n1["qualification_path"]))
    source_pin = qc.digest(Path(__file__))
    if qualification.get("downstream_transfer_source_sha256") != source_pin:
        raise ValueError("transfer consumer was not frozen in method qualification")
    pins[Path(__file__)] = source_pin
    pins.update(
        inference.discovery_receiving(selection, discovery_review, n1, n1_pin, admission_pin)
    )
    received = inference.receive_native(replication, "replication", n1, admission_pin, n1_pin)
    pins.update({replication / name: pin for name, pin in received["output_sha256"].items()})
    review_pin = qc.digest(replication_review)
    review = inference.read_kv(
        replication_review,
        {
            "contract_id",
            "status",
            "n1_sha256",
            "admission_sha256",
            "replication_receipt_sha256",
            "selection_sha256",
            "review_path",
            "review_sha256",
        },
    )
    expected = {
        "contract_id": inference.CONTRACT,
        "status": "independent_replication_export_accepted",
        "n1_sha256": n1_pin,
        "admission_sha256": admission_pin,
        "replication_receipt_sha256": pins[replication / "receipt.tsv"],
        "selection_sha256": pins[selection],
    }
    if any(review[key] != value for key, value in expected.items()):
        raise ValueError("independent replication receiving is held or differs")
    pins.update(inference.bind_evidence(review, ("review",)))
    pins[replication_review] = review_pin
    if any(qc.digest(path) != pin for path, pin in pins.items()):
        raise ValueError("transfer inputs changed during preflight")
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    result: Record = {
        "contract_id": inference.CONTRACT,
        "status": "failed",
        "scope": "discovery_selected_cpg_transfer_only",
        "analysis_id": n1["analysis_id"],
        "model": n1["model"],
        "new_effect_models_fitted": False,
        "region_or_pathway_inference": False,
        "input_and_source_sha256": {str(p): h for p, h in pins.items()},
        "families": {},
        "output_sha256": {},
    }
    try:
        frozen = inference.read_kv(selection)
        for family in FAMILIES:
            rows, summary = transfer_family(
                inference.fit_rows(selection.parent / "discovery" / f"{family}.tsv"),
                inference.fit_rows(replication / f"{family}.tsv"),
                selected_ids(Path(frozen[f"{family}_path"])),
            )
            path = out / f"{family}-transfer.tsv"
            exchange.write_table(
                path,
                [
                    "probe",
                    "discovery_effect",
                    "discovery_ci_lower",
                    "discovery_ci_upper",
                    "discovery_whole_family_bh",
                    "replication_status",
                    "replication_effect",
                    "replication_ci_lower",
                    "replication_ci_upper",
                    "replication_p",
                    "replication_whole_family_bh",
                    "replication_selected_family_bh",
                    "direction",
                    "selected_family_bh_le_0_05",
                ],
                rows,
            )
            result["families"][family] = summary
            result["output_sha256"][path.name] = qc.digest(path)
        if any(qc.digest(path) != pin for path, pin in pins.items()):
            raise ValueError("transfer evidence changed during receiving")
        result["status"] = "completed_pending_independent_summary_review"
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        result["error_type"] = type(error).__name__
    finally:
        qc.private_json(out / "receipt.local.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "admission",
        "selection",
        "discovery-review",
        "replication",
        "replication-review",
        "out",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--admission-sha256", required=True)
    parser.add_argument("--n1-sha256", required=True)
    args = parser.parse_args()
    result = run(
        ROOT,
        args.admission,
        args.selection,
        args.discovery_review,
        args.replication,
        args.replication_review,
        args.out,
        admission_sha256=args.admission_sha256,
        n1_sha256=args.n1_sha256,
    )
    raise SystemExit(0 if result["status"] == "completed_pending_independent_summary_review" else 1)


if __name__ == "__main__":
    main()
