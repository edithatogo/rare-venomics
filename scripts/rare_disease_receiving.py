"""Bounded synthetic T02/T03 receiving using the existing qualified harnesses.

This adapter never fits a methylation model, discovers a region, estimates a
correlation, establishes biological independence, or admits a scientific result.
The native directory must be a stable snapshot with an independently trusted
summary pin, as required by named_artifact_receiving.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import cast

from named_artifact_receiving import project_common_regions
from t02_dmr_pathway_harness import (
    benjamini_hochberg,
    brown_region_test,
    camera_competitive_test,
)
from t03_cross_disease_meta_harness import leave_one_study_out

Record = dict[str, object]
METHODS = ("fixed_effect", "random_effects_dl", "random_effects_pm")
SCOPE = "synthetic_foundation_receiving_only"
FIELDS = {
    "schema_version",
    "scope",
    "scientific_admission",
    "clinical_inference",
    "n1_frozen",
    "native_summary_sha256",
    "genome_build",
    "scale",
    "contrast",
    "meta_se_field",
    "covariance_assumption",
    "studies",
    "region_family",
    "region_inputs",
    "gene_universe",
    "gene_statistics",
    "pathway_family",
    "pathway_inputs",
}


def _record(value: object, fields: set[str], label: str) -> Record:
    if not isinstance(value, dict) or set(cast(dict[object, object], value)) != fields:
        raise ValueError(f"{label}: expected exactly {sorted(fields)}")
    return cast(Record, value)


def _list(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise ValueError(f"{label}: expected a list")
    return cast(list[object], value)


def _name(value: object, label: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{label}: expected a nonempty trimmed identifier")
    return value


def _names(value: object, label: str) -> list[str]:
    names = [_name(item, label) for item in _list(value, label)]
    if not names or len(set(names)) != len(names):
        raise ValueError(f"{label}: expected a nonempty unique family")
    return names


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label}: expected a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{label}: exceeds floating-point range") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label}: expected a finite number")
    return result


def _family(value: object, id_field: str, members_field: str) -> dict[str, list[str]]:
    family: dict[str, list[str]] = {}
    for item in _list(value, id_field + " family"):
        row = _record(item, {id_field, members_field}, id_field + " definition")
        name = _name(row[id_field], id_field)
        if name in family:
            raise ValueError(f"duplicate {id_field} definition")
        family[name] = _names(row[members_field], members_field)
    if not family:
        raise ValueError(f"empty {id_field} family")
    return family


def _rows(
    value: object, id_field: str, fields: set[str], family: dict[str, list[str]]
) -> dict[str, Record]:
    rows: dict[str, Record] = {}
    for item in _list(value, id_field + " inputs"):
        row = _record(item, fields, id_field + " input")
        name = _name(row[id_field], id_field)
        if name in rows:
            raise ValueError(f"duplicate {id_field} input")
        rows[name] = row
    if rows.keys() != family.keys():
        raise ValueError(f"incomplete or unexpected {id_field} result family")
    return rows


def _tested(row: Record, numeric_fields: tuple[str, ...]) -> bool:
    if row["status"] == "tested":
        if row["reason"] is not None:
            raise ValueError("a tested result cannot carry a hold reason")
        return True
    if row["status"] != "held":
        raise ValueError("status must be tested or held")
    _name(row["reason"], "hold reason")
    if any(row[field] is not None for field in numeric_fields):
        raise ValueError("held numeric inputs must be null, never zero or hidden estimates")
    return False


def _studies(spec: Record, root: Path) -> list[str]:
    """Check explicit synthetic declarations, without inferring person identity."""
    expected = {"discovery", "replication"}
    studies: dict[str, str] = {}
    seen: dict[str, set[str]] = {
        key: set() for key in ("study", "control", "sample", "person", "family")
    }

    def unique(value: object, kind: str) -> str:
        name = _name(value, kind)
        if name in seen[kind]:
            raise ValueError(
                f"shared or duplicated {kind}: requires separately qualified dependence/"
                "covariance handling; disjoint labels do not establish biological independence"
            )
        seen[kind].add(name)
        return name

    fields = {"role", "study_id", "control_group_id", "genome_build", "scale", "contrast", "units"}
    for item in _list(spec["studies"], "studies"):
        study = _record(item, fields, "study")
        role = _name(study["role"], "study role")
        if role not in expected or role in studies:
            raise ValueError("expected one discovery and one replication study")
        studies[role] = unique(study["study_id"], "study")
        unique(study["control_group_id"], "control")
        if any(study[field] != spec[field] for field in ("genome_build", "scale", "contrast")):
            raise ValueError("incompatible build, scale or contrast")
        declared: list[list[str]] = []
        for item in _list(study["units"], "units"):
            unit = _record(item, {"sample", "person", "family", "case"}, "unit declaration")
            sample = unique(unit["sample"], "sample")
            unique(unit["person"], "person")
            unique(unit["family"], "family")
            case = unit["case"]
            if type(case) is not int or case not in (0, 1):
                raise ValueError("case must be the integer 0 or 1")
            declared.append([sample, str(case)])
        native = [
            line.split("\t") for line in (root / role / "samples.tsv").read_text().splitlines()
        ]
        if (
            not native
            or native[0] != ["sample", "case"]
            or native[1:] != declared
            or {row[1] for row in declared} != {"0", "1"}
        ):
            raise ValueError(
                "unit declarations must match the complete ordered native sample table"
            )
    if studies.keys() != expected:
        raise ValueError("expected one discovery and one replication study")
    return [studies[role] for role in ("discovery", "replication")]


def _t02_regions(spec: Record, family: dict[str, list[str]]) -> Record:
    fields = {
        "region",
        "status",
        "reason",
        "probe_ids",
        "p_values",
        "correlation_probe_ids",
        "correlation",
    }
    rows = _rows(spec["region_inputs"], "region", fields, family)
    results: list[Record] = []
    p_values: list[float | None] = []
    for name, members in family.items():
        row = rows[name]
        result: object = None
        p: float | None = None
        if _tested(row, ("probe_ids", "p_values", "correlation_probe_ids", "correlation")):
            if row["probe_ids"] != members or row["correlation_probe_ids"] != members:
                raise ValueError(
                    "probe and correlation axes must equal the ordered frozen membership"
                )
            ps = [_number(p, "probe p value") for p in _list(row["p_values"], "probe p values")]
            if len(ps) != len(members):
                raise ValueError("incomplete probe p value family")
            correlation = [
                [_number(r, "correlation") for r in _list(line, "correlation row")]
                for line in _list(row["correlation"], "correlation")
            ]
            brown = brown_region_test(ps, correlation)
            result = brown
            p = brown["p_brown"]
        results.append(
            {"region": name, "status": row["status"], "reason": row["reason"], "brown": result}
        )
        p_values.append(p)
    return {"results": results, "bh_full_family": benjamini_hochberg(p_values)}


def _t02_pathways(spec: Record) -> Record:
    universe = _names(spec["gene_universe"], "frozen gene universe")
    family = _family(spec["pathway_family"], "pathway", "genes")
    for members in family.values():
        if not set(members) < set(universe):
            raise ValueError("pathway membership must be a proper subset of the frozen universe")
    statistics = _record(spec["gene_statistics"], {"genes", "values"}, "gene statistics")
    values = _list(statistics["values"], "gene statistic values")
    if statistics["genes"] != universe or len(values) != len(universe):
        raise ValueError("gene statistics must match the complete ordered frozen universe")
    stats = [None if value is None else _number(value, "gene statistic") for value in values]
    fields = {"pathway", "status", "reason", "mean_inter_gene_correlation"}
    rows = _rows(spec["pathway_inputs"], "pathway", fields, family)
    results: list[Record] = []
    p_values: list[float | None] = []
    for name, members in family.items():
        row = rows[name]
        result: object = None
        p: float | None = None
        if _tested(row, ("mean_inter_gene_correlation",)):
            if any(value is None for value in stats):
                raise ValueError("missing gene statistic holds the complete competitive universe")
            camera = camera_competitive_test(
                cast(list[float], stats),
                [universe.index(gene) for gene in members],
                _number(row["mean_inter_gene_correlation"], "mean inter-gene correlation"),
            )
            result = camera
            p = camera["p_camera"]
        results.append(
            {"pathway": name, "status": row["status"], "reason": row["reason"], "camera": result}
        )
        p_values.append(p)
    return {"results": results, "bh_full_family": benjamini_hochberg(p_values)}


def _t03(native: Record, family: dict[str, list[str]], study_ids: list[str]) -> Record:
    projected = cast(list[Record], native["regions"])
    by_name = {str(row["region"]): row for row in projected}
    if by_name.keys() != family.keys():
        raise ValueError("native regional family differs from the frozen receiving contract")
    p_values: dict[str, list[float | None]] = {method: [] for method in METHODS}
    results: list[Record] = []
    for name, members in family.items():
        row = by_name[name]
        if row["frozen_probes"] != members:
            raise ValueError(
                "native regional membership differs from the frozen receiving contract"
            )
        meta: Record | None = None
        if row["status"] == "tested":
            fits = [cast(dict[str, float], row[role]) for role in ("discovery", "replication")]
            # Ordinary SE is a deliberate synthetic qualification choice. The
            # untouched source fits retain moderated SE, df, p, BH and CI too.
            meta = leave_one_study_out(
                study_ids, [fit["effect"] for fit in fits], [fit["ordinary_se"] for fit in fits]
            )
        full = cast(dict[str, dict[str, float]], meta["full"]) if meta is not None else None
        for method in METHODS:
            p_values[method].append(full[method]["p_value"] if full is not None else None)
        results.append({"region": name, "source": row, "meta": meta})
    return {
        "results": results,
        "se_field": "ordinary_se",
        "p_value_reference": "existing_harness_normal_approximation",
        "hksj_scope": "variance_and_t_statistic_only; no_HKSJ_p_value_or_interval",
        "bh_full_family": {method: benjamini_hochberg(ps) for method, ps in p_values.items()},
    }


def receive(native_root: Path, summary_sha256: str, contract: object) -> Record:
    """Receive complete frozen synthetic families; reject unsupported dependence.

    The contract declares synthetic person/family/control separation; it cannot
    authenticate those identities or establish real-world independence. A shared
    control, person, family, unsupported covariance model or unassessed input is
    rejected. Actual E4 requires its separately qualified joint contrast.
    """
    spec = _record(contract, FIELDS, "receiving contract")
    if type(spec["schema_version"]) is not int or spec["schema_version"] != 1:
        raise ValueError("unsupported receiving contract schema")
    if spec["scope"] != "synthetic_only" or any(
        spec[key] is not False
        for key in ("scientific_admission", "clinical_inference", "n1_frozen")
    ):
        raise ValueError("only explicit non-admitted synthetic contracts are supported")
    if spec["native_summary_sha256"] != summary_sha256:
        raise ValueError("native summary pin differs from the frozen receiving contract")
    _name(spec["genome_build"], "declared synthetic genome build")
    if spec["scale"] != "M_log2_ratio" or spec["contrast"] != "case_minus_control":
        raise ValueError("only the native M-value case-minus-control estimand is supported")
    if spec["meta_se_field"] != "ordinary_se":
        raise ValueError(
            "synthetic meta receiving requires ordinary_se; moderated_se stays separate"
        )
    if spec["covariance_assumption"] != "declared_zero_for_synthetic_fixture":
        raise ValueError(
            "shared or unknown covariance requires a separately qualified joint contrast"
        )
    family = _family(spec["region_family"], "region", "probes")
    native = project_common_regions(native_root, summary_sha256)
    study_ids = _studies(spec, native_root)
    try:
        result: Record = {
            "schema_version": 1,
            "scope": SCOPE,
            "scientific_admission": False,
            "clinical_inference": False,
            "n1_frozen": False,
            "biological_independence": "not_established",
            "dependence_check": "declared_synthetic_person_family_sample_control_ids_are_disjoint",
            "genome_build_provenance": "declared_synthetic_only",
            "contract": spec,
            "native_receipt": {key: value for key, value in native.items() if key != "regions"},
            "t02_regions": _t02_regions(spec, family),
            "t02_pathways": _t02_pathways(spec),
            "t03_synthetic_meta": _t03(native, family, study_ids),
        }
        # Existing harnesses own the arithmetic. Refuse a receipt if any extreme
        # numerical input yields a nonfinite output, rather than emitting NaN.
        json.dumps(result, allow_nan=False)
    except (OverflowError, ZeroDivisionError) as exc:
        raise ValueError("synthetic receiving exceeds the finite numerical range") from exc
    return result


def _unique_object(pairs: list[tuple[str, object]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    raise ValueError(f"nonfinite JSON constant: {value}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-root", type=Path, required=True)
    parser.add_argument("--summary-sha256", required=True, help="independently retained native pin")
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        raw = args.contract.read_bytes()
        contract: object = json.loads(
            raw, object_pairs_hook=_unique_object, parse_constant=_reject_constant
        )
        receipt = receive(args.native_root, args.summary_sha256, contract)
        receipt["contract_sha256"] = hashlib.sha256(raw).hexdigest()
        encoded = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation preserves earlier observations and prevents a
        # receiving command from replacing its own source or an old receipt.
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(encoded)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"synthetic receiving rejected: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
