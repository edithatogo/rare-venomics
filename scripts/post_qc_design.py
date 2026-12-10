"""Review post-QC HM450 estimability without reading outcomes or admitting samples."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
SERIES = {"GSE97362": 22, "GSE116300": 18}
MODELS = {"primary": (), "array_row": ("row",), "array_row_column": ("row", "column")}
Record = dict[str, Any]


def rank(matrix: list[list[int]]) -> int:
    """Exact rational rank for the small integer, categorical design matrices."""
    if not matrix:
        return 0
    work = [[Fraction(value) for value in row] for row in matrix]
    pivot = 0
    for column in range(len(work[0])):
        index = next((i for i in range(pivot, len(work)) if work[i][column]), None)
        if index is None:
            continue
        work[pivot], work[index] = work[index], work[pivot]
        divisor = work[pivot][column]
        work[pivot] = [v / divisor for v in work[pivot]]
        for i in range(pivot + 1, len(work)):
            multiplier = work[i][column]
            if multiplier:
                work[i] = [a - multiplier * b for a, b in zip(work[i], work[pivot], strict=True)]
        pivot += 1
        if pivot == len(work):
            break
    return pivot


def design_matrix(
    rows: list[Record], model: str
) -> tuple[list[list[int]], list[str], dict[str, list[str]]]:
    """One categorical coding for the rank audit and named matrix exporter."""
    factors = ("sex", "chip", *MODELS[model])
    levels: dict[str, list[str]] = {name: [] for name in factors}
    normalized: list[Record] = []
    for row in rows:
        position = re.fullmatch(r"R([0-9]{2})C([0-9]{2})", str(row["array_position"]))
        if (
            row["role"] not in ("case", "control")
            or row["sex"] not in ("f", "m")
            or not isinstance(row["chip"], str)
            or not row["chip"].strip()
            or position is None
        ):
            raise ValueError("invalid declared design covariates")
        normalized.append({**row, "row": position[1], "column": position[2]})
    for factor in factors:
        levels[factor] = sorted({str(row[factor]) for row in normalized})
    columns = [(factor, level) for factor in factors for level in levels[factor][1:]]
    matrix = [
        [1, int(row["role"] == "case"), *(int(row[f] == level) for f, level in columns)]
        for row in normalized
    ]
    names = ["intercept", "case", *(f"{f}_{levels[f].index(level)}" for f, level in columns)]
    return matrix, names, levels


def design(rows: list[Record], model: str) -> Record:
    """Rebuild observed factor levels; do not drop aliased design columns."""
    matrix, columns, _ = design_matrix(rows, model)
    full_rank = rank(matrix)
    nuisance_rank = rank([[row[0], *row[2:]] for row in matrix])
    cases = sum(row["role"] == "case" for row in rows)
    controls = len(rows) - cases
    width = len(columns)
    df = len(rows) - full_rank
    estimable = full_rank > nuisance_rank
    return {
        "model": model,
        "cases": cases,
        "controls": controls,
        "columns": width,
        "rank": full_rank,
        "residual_df": df,
        "case_estimable": estimable,
        "ready": bool(cases and controls and estimable and full_rank == width and df >= 5),
    }


def audit(manifest: Record, integrity: Record, qc: Record, decisions: list[Record]) -> Record:
    """Structural review of declared receipts, not independent adjudication."""
    if (
        manifest["analysis_admitted"] is not False
        or integrity["status"] != "raw_integrity_passed"
        or qc["status"] != "qc_execution_completed_pending_adjudication"
    ):
        raise ValueError("required source or QC receipt is not ready")
    selected = [r for r in manifest["samples"] if r["status"] == "held_candidate"]
    samples = {(r["dataset_accession"], r["assay_accession"]): r for r in selected}
    expected = sum(SERIES.values())
    identities = [(r["series"], r["assay"]) for r in integrity["assays"]]
    if len(selected) != expected or len(samples) != expected or len(identities) != expected:
        raise ValueError("selected assay inventory differs")
    if set(identities) != samples.keys():
        raise ValueError("selected source and integrity identities differ")
    attempts = {r["qc_key"]: r for r in qc["assays"]}
    declared = {r["qc_key"]: r for r in decisions}
    keys = [f"qc-{i:04d}" for i in range(1, expected + 1)]
    if (
        len(qc["assays"]) != expected
        or len(decisions) != expected
        or attempts.keys() != set(keys)
        or declared.keys() != set(keys)
    ):
        raise ValueError("QC/adjudication inventory is incomplete or duplicated")
    studies: list[Record] = []
    reviewed: list[Record] = []
    for key, identity in zip(keys, identities, strict=True):
        attempt, decision = attempts[key], declared[key]
        flags = attempt["flagged_metrics"]
        if (
            attempt["status"] != "native_qc_completed"
            or type(flags) is not int
            or not 0 <= flags <= 5
            or decision["decision"] not in ("retain", "exclude", "hold")
            or decision["assay_only"] is not True
            or not isinstance(decision["evidence"], str)
            or not decision["evidence"].strip()
            or (
                flags > 0
                and decision["decision"] != "hold"
                and decision.get("independent_review") is not True
            )
        ):
            raise ValueError("invalid QC outcome or declared assay-only adjudication")
        row = samples[identity]
        # Check covariates even if this assay is excluded or held.
        design([row], "primary")
        reviewed.append({"source": row, "flags": flags, "decision": decision})
    for series, count in SERIES.items():
        source = [r for r in reviewed if r["source"]["dataset_accession"] == series]
        if len(source) != count:
            raise ValueError("unexpected study-specific selection count")
        retained = [r["source"] for r in source if r["decision"]["decision"] == "retain"]
        held = sum(r["decision"]["decision"] == "hold" for r in source)
        designs = [design(retained, model) for model in MODELS]
        for result in designs:
            loo = [
                design(retained[:j] + retained[j + 1 :], str(result["model"]))
                for j in range(len(retained))
            ]
            result["loo_case_estimable"] = sum(r["case_estimable"] for r in loo)
            result["loo_ready"] = sum(r["ready"] for r in loo)
        studies.append(
            {
                "series": series,
                "selected": count,
                "retained": len(retained),
                "held": held,
                "excluded": count - len(retained) - held,
                "flagged": sum(r["flags"] > 0 for r in source),
                "designs": designs,
                "primary_ready": held == 0 and designs[0]["ready"],
            }
        )
    return {
        "scope": "private_post_qc_design_review_no_inference",
        "status": "design_ready_for_review" if all(s["primary_ready"] for s in studies) else "held",
        "studies": studies,
        "scientific_admission": False,
        "sample_admission": False,
        "n1_frozen": False,
        "disease_effects_fitted": False,
    }


def read_json(path: Path) -> tuple[Record, str]:
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("receipt must be an ordinary non-symlink file")
    raw = path.read_bytes()
    return cast(Record, json.loads(raw)), hashlib.sha256(raw).hexdigest()


def read_inputs(
    root: Path, manifest: Path, qc_dir: Path, decisions: Path
) -> tuple[Record, Record, Record, list[Record], dict[str, str]]:
    """Reuse the exact private source/QC/adjudication receipt binding."""
    source, source_hash = read_json(
        root / "research/qualification/t01-cohort-resolution-2026-12-08.json"
    )
    m, manifest_hash = read_json(manifest)
    i, integrity_hash = read_json(qc_dir / "integrity/receipt.local.json")
    q, qc_hash = read_json(qc_dir / "receipt.local.json")
    d, decisions_hash = read_json(decisions)
    if (
        source["candidate-cohort.local.json_sha256"] != manifest_hash
        or q["scope"] != "private_selected_hm450_qc_execution"
        or any(
            q[k] is not False
            for k in (
                "scientific_admission",
                "sample_admission",
                "n1_frozen",
                "disease_effects_fitted",
            )
        )
        or i["scientific_admission"] is not False
        or i["duplicate_channel_groups"] != 0
        or i["duplicate_pair_groups"] != 0
        or i["selected_assays"] != 40
        or i["selected_channels_crc_checked"] != 80
        or q["source_sha256"]["manifest"] != manifest_hash
        or q["source_sha256"]["source_receipt"] != source_hash
        or i["manifest_sha256"] != manifest_hash
        or i["source_receipt_sha256"] != source_hash
        or q["integrity_receipt_sha256"] != integrity_hash
        or d["qc_receipt_sha256"] != qc_hash
        or d["manifest_sha256"] != manifest_hash
    ):
        raise ValueError("private source, QC or adjudication binding differs")
    pins = {
        "manifest": manifest_hash,
        "source": source_hash,
        "integrity": integrity_hash,
        "qc": qc_hash,
        "adjudication": decisions_hash,
    }
    return m, i, q, cast(list[Record], d["decisions"]), pins


def receive(root: Path, manifest: Path, qc_dir: Path, decisions: Path, out: Path) -> Record:
    """Bind actual private receipt bytes; use the established private-route guard."""
    from cohort_native_qc import execution_route, private_json

    execution_route()
    root, out = root.resolve(), out.absolute()
    silver = root / "data" / "silver"
    if out.resolve() != out or out == silver or not out.is_relative_to(silver):
        raise ValueError("private review output must be under ignored data/silver")
    m, i, q, d, pins = read_inputs(root, manifest, qc_dir, decisions)
    result = audit(m, i, q, d)
    result["input_sha256"] = pins
    result["receiver"] = {
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python_version": sys.version.split()[0],
    }
    # Existing exclusive private writer; no stdout, no publication, no overwrite.
    out.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    private_json(out, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "qc-dir", "decisions", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = receive(ROOT, args.manifest, args.qc_dir, args.decisions, args.out)
    raise SystemExit(0 if result["status"] == "design_ready_for_review" else 2)


if __name__ == "__main__":
    main()
