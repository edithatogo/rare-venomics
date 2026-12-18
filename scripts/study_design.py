"""Project categorical study designs without outcomes or scientific admission.

Fixed factor levels retain empty and aliased columns. Identity uncertainty is
supplied by the evidence graph; this consumer never infers a person from an
assay label or chooses a representative from repeated observations.
"""

from __future__ import annotations

import itertools
import math
import re
from collections import defaultdict
from fractions import Fraction
from typing import Any, cast

from post_qc_design import rank

Record = dict[str, Any]
LIMIT = 256
TECHNICAL_FACTORS = ("platform", "batch", "tissue")
IDENTITIES = ("independent_unit", "participant_id", "specimen_id", "family_id")


def _mapping(value: object, field: str) -> Record:
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be a mapping")
    if any(not isinstance(key, str) for key in cast(dict[object, object], value)):
        raise ValueError(f"{field} keys must be text")
    return cast(Record, value)


def _array(value: object, field: str) -> list[object]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    return cast(list[object], value)


def _text(value: object, field: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or any(char in value for char in "\t\r\n")
    ):
        raise ValueError(f"{field} must be nonempty, unpadded single-line text")
    return value


def _strings(value: object, field: str) -> list[str]:
    result = [_text(item, field) for item in _array(value, field)]
    if len(set(result)) != len(result):
        raise ValueError(f"{field} must not repeat values")
    return result


def _value(row: Record, factor: str) -> object:
    return row[factor] if factor in row else row.get("covariates", {}).get(factor)


def _specification(spec: Record) -> tuple[dict[str, list[str]], list[list[str]], set[str], int]:
    _text(spec.get("id"), "study id")
    raw_factors = _mapping(spec.get("factors", {}), "factors")
    if len(raw_factors) > LIMIT:
        raise ValueError("factors must be a bounded mapping")
    factors: dict[str, list[str]] = {}
    for name, values in sorted(raw_factors.items()):
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) is None:
            raise ValueError("invalid factor name")
        factors[name] = _strings(values, f"levels for {name}")
        if len(factors[name]) > LIMIT:
            raise ValueError("too many factor levels")
    raw_terms = _array(spec.get("terms", [[name] for name in factors]), "terms")
    if len(raw_terms) > LIMIT:
        raise ValueError("terms must be a bounded list")
    terms: list[list[str]] = []
    seen: set[tuple[str, ...]] = set()
    for raw in raw_terms:
        term = _strings(raw, "term")
        key = tuple(sorted(term))
        if not term or not set(term) <= factors.keys() or key in seen:
            raise ValueError("empty, unknown or duplicated factor term")
        seen.add(key)
        terms.append(term)
    required = set(_strings(spec.get("required_factors", []), "required factors"))
    if not required <= factors.keys():
        raise ValueError("required factor is not declared")
    required.update(itertools.chain.from_iterable(terms))
    minimum = spec.get("minimum_residual_df", 5)
    if type(minimum) is not int or minimum < 1:
        raise ValueError("minimum_residual_df must be a positive integer")
    return factors, terms, required, minimum


def _coding(
    factors: dict[str, list[str]], terms: list[list[str]]
) -> tuple[list[str], list[tuple[tuple[str, str], ...]]]:
    names = ["intercept"]
    coding: list[tuple[tuple[str, str], ...]] = []
    for term in terms:
        count = math.prod(max(0, len(factors[name]) - 1) for name in term)
        if len(names) + count > LIMIT:
            raise ValueError("design exceeds the 256-column bound")
        for levels in itertools.product(*(factors[name][1:] for name in term)):
            cell = tuple(zip(term, levels, strict=True))
            names.append(":".join(f"{name}={level}" for name, level in cell))
            coding.append(cell)
    if len(names) != len(set(names)):
        raise ValueError("factor coding produces ambiguous column names")
    return names, coding


def _encode(row: Record, coding: list[tuple[tuple[str, str], ...]]) -> list[int]:
    return [1, *(int(all(_value(row, f) == level for f, level in term)) for term in coding)]


def _contrast_vectors(spec: Record, columns: list[str]) -> list[Record]:
    raw = _array(spec.get("contrasts", []), "contrasts")
    if len(raw) > LIMIT:
        raise ValueError("contrasts must be a bounded list")
    contrasts: list[Record] = []
    seen: set[str] = set()
    for value in raw:
        item = _mapping(value, "contrast")
        if set(item) != {"id", "weights"}:
            raise ValueError("contrast requires exactly id and weights")
        name = _text(item["id"], "contrast id")
        weights = _mapping(item["weights"], "contrast weights")
        if name in seen or not set(weights) <= set(columns):
            raise ValueError("duplicate contrast id or unknown contrast coefficient")
        seen.add(name)
        if any(
            type(value) not in (int, float) or not abs(value) <= 1e6 for value in weights.values()
        ):
            raise ValueError("contrast weights must be finite bounded numbers")
        vector = [Fraction(str(weights.get(column, 0))) for column in columns]
        if not any(vector):
            raise ValueError("zero contrast is not a requested comparison")
        scale = math.lcm(*(value.denominator for value in vector))
        contrasts.append(
            {
                "id": name,
                "weights": {column: weights.get(column, 0) for column in columns},
                "vector": [weights.get(column, 0) for column in columns],
                "integer_vector": [int(value * scale) for value in vector],
            }
        )
    return contrasts


def _cells(spec: Record, factors: dict[str, list[str]]) -> list[Record]:
    requested = spec.get("requested_cells")
    if requested is None:
        count = math.prod(len(levels) for levels in factors.values())
        if count > LIMIT:
            raise ValueError("requested factor grid exceeds 256 cells; declare requested_cells")
        return [
            dict(zip(factors, values, strict=True))
            for values in itertools.product(*factors.values())
        ]
    raw_cells = _array(requested, "requested_cells")
    if len(raw_cells) > LIMIT:
        raise ValueError("requested_cells must be a bounded list")
    cells: list[Record] = []
    seen: set[tuple[tuple[str, str], ...]] = set()
    for value in raw_cells:
        cell = _mapping(value, "requested cell")
        if not cell or not cell.keys() <= factors.keys():
            raise ValueError("requested cell has missing or unknown factors")
        if any(value not in factors[name] for name, value in cell.items()):
            raise ValueError("requested cell has an undeclared factor level")
        key = tuple(sorted(cell.items()))
        if key in seen:
            raise ValueError("duplicated requested cell")
        seen.add(key)
        cells.append(dict(key))
    return sorted(cells, key=lambda cell: tuple(cell.items()))


def _select(
    rows: list[Record], spec: Record, factors: dict[str, list[str]], required: set[str]
) -> tuple[list[Record], list[Record], list[Record], int]:
    allowed_bases = _strings(spec.get("allowed_unit_bases", []), "allowed unit bases")
    reasons: dict[str, set[str]] = {}
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in rows:
        assay = _text(row.get("assay_id"), "assay id")
        if assay in reasons:
            raise ValueError("duplicate assay id")
        if not isinstance(row.get("covariates", {}), dict):
            raise ValueError("covariates must be a mapping")
        reasons[assay] = set(_strings(row.get("reasons", []), "sample reasons"))
        for field in IDENTITIES:
            value = row.get(field)
            if value is not None:
                groups[(field, _text(value, field))].append(assay)
        if row.get("independent_unit") is None:
            reasons[assay].add("independent_unit_unresolved")
        if row.get("unit_basis") not in allowed_bases:
            reasons[assay].add("unit_basis_not_allowed")
        for factor, levels in factors.items():
            value = _value(row, factor)
            if value is None:
                if factor in required:
                    reasons[assay].add(f"missing_factor:{factor}")
            elif not isinstance(value, str):
                raise ValueError("categorical factor values must be text or null")
            elif value not in levels:
                reasons[assay].add(f"undeclared_factor_level:{factor}")
    repeated: list[Record] = []
    for (field, value), assays in sorted(groups.items()):
        if len(assays) > 1:
            repeated.append(
                {"identity_kind": field, "identity": value, "assay_ids": sorted(assays)}
            )
            for assay in assays:
                reasons[assay].add(f"repeated_{field}_requires_selection_or_model")
    eligible: list[Record] = []
    exclusions: list[Record] = []
    for row in sorted(rows, key=lambda row: row["assay_id"]):
        why = sorted(reasons[row["assay_id"]])
        if why:
            exclusions.append({"assay_id": row["assay_id"], "reasons": why})
        else:
            eligible.append({**row, "reasons": []})
    declared_units = sum(field == "independent_unit" for field, _ in groups)
    return eligible, exclusions, repeated, declared_units


def build_design(rows: object, spec: object) -> Record:
    """Return an auditable categorical design; no fit or admission is performed.

    ``factors`` fixes ordered levels (first is the reference), ``terms`` fixes
    main effects/interactions, and sparse ``weights`` refer to named columns.
    Empty level lists explicitly hold an incomplete specification. A requested
    cell mean is assessed only when every factor used by the model is supplied.
    Varying technical factors require their own main-effect coding; interaction
    terms alone do not support technical adjustment in this bounded consumer.
    Candidate declared-unit counts count labels before identity conflicts are
    resolved; only eligible rows contribute to the independent-unit count.
    """
    rows = [_mapping(row, "sample") for row in _array(rows, "samples")]
    spec = _mapping(spec, "study specification")
    factors, terms, required, minimum = _specification(spec)
    columns, coding = _coding(factors, terms)
    contrasts = _contrast_vectors(spec, columns)
    requested = _cells(spec, factors)
    eligible, exclusions, repeated, declared_units = _select(rows, spec, factors, required)
    matrix = [_encode(row, coding) for row in eligible]
    matrix_rank = rank(matrix)
    residual_df = len(eligible) - matrix_rank
    reasons = set(_strings(spec.get("holds", []), "study holds"))
    for factor, levels in factors.items():
        if not levels:
            reasons.add(f"factor_levels_unresolved:{factor}")
    if not factors:
        reasons.add("factor_specification_missing")
    if not eligible:
        reasons.add("no_eligible_samples")
    if not contrasts:
        reasons.add("no_requested_contrasts")
    if matrix_rank != len(columns):
        reasons.add("rank_deficient")
    if residual_df < minimum:
        reasons.add("insufficient_residual_df")
    model_factors = set(itertools.chain.from_iterable(terms))
    # Treatment-coded interactions leave their reference strata unadjusted.
    main_effect_factors = {cell[0][0] for cell in coding if len(cell) == 1}
    for factor in TECHNICAL_FACTORS:
        values = {_value(row, factor) for row in eligible}
        if len(values - {None}) > 1 and factor not in main_effect_factors:
            reasons.add(f"unmodelled_varying_factor:{factor}")
    for contrast in contrasts:
        contrast["estimable"] = rank([*matrix, contrast.pop("integer_vector")]) == matrix_rank
        contrast["reasons"] = [] if contrast["estimable"] else ["contrast_not_estimable"]
        if not contrast["estimable"]:
            reasons.add(f"non_estimable_contrast:{contrast['id']}")
    cells: list[Record] = []
    for cell in requested:
        count = sum(
            all(_value(row, name) == value for name, value in cell.items()) for row in eligible
        )
        complete = model_factors <= cell.keys()
        estimable = rank([*matrix, _encode(cell, coding)]) == matrix_rank if complete else None
        cells.append(
            {
                "factors": cell,
                "eligible_sample_count": count,
                "independent_unit_count": count,
                "mean_estimable": estimable,
                "reasons": ([] if count else ["no_eligible_samples_in_cell"])
                + (
                    []
                    if estimable
                    else ["cell_mean_not_estimable" if complete else "partial_factor_cell"]
                ),
            }
        )
    return {
        "schema_version": 1,
        "study_id": spec["id"],
        "scope": "metadata_design_only",
        "scientific_admission": False,
        "eligible_rows": eligible,
        "exclusions": exclusions,
        "columns": columns,
        "matrix": matrix,
        "contrasts": contrasts,
        "factor_levels": factors,
        "factor_combinations": cells,
        "missing_combinations": [cell for cell in cells if cell["eligible_sample_count"] == 0],
        "non_estimable_combinations": [cell for cell in cells if cell["mean_estimable"] is False],
        "rank": matrix_rank,
        "residual_df": residual_df,
        "minimum_residual_df": minimum,
        "candidate_declared_unit_count": declared_units,
        "independent_unit_count": len(eligible),
        "repeated_groups": repeated,
        "repeated_row_count": len({assay for group in repeated for assay in group["assay_ids"]}),
        "ready": not reasons,
        "reasons": sorted(reasons),
    }
