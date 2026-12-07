"""Bounded synthetic numeric measurement projection; no clinical data loader."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from clinical_cdm_route import route_fact
from clinical_extraction_eval import Facts
from omop_vocabulary import Concept, Relationship, resolve_mapping

# Deliberately narrow UCUM 2.2 ratio-scale allowlist. The receiving reviewer
# selects a compatible measurement concept; no general unit or analyte engine.
SCALE = {("mg/L", "g/L"): 0.001, ("g/L", "g/L"): 1.0}
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


@dataclass(frozen=True)
class Visit:
    person_id: int
    start: date
    end: date


@dataclass(frozen=True)
class Measurement:
    key: tuple[str, str]
    measurement_id: int
    person_id: int
    visit_id: int | None
    observed_on: date | None
    type_concept_id: int
    source_vocabulary: str
    source_code: str
    value_literal: str | None
    unit_ucum: str | None
    confirmed: bool


def _positive_id(value: int) -> bool:
    return type(value) is int and value > 0


def _numeric(literal: str | None) -> float | None:
    if literal is None or len(literal) > 50 or NUMBER.fullmatch(literal) is None:
        return None
    value = float(literal)
    mantissa = re.split("[eE]", literal, maxsplit=1)[0]
    if not math.isfinite(value) or (value == 0 and any(c in "123456789" for c in mantissa)):
        return None
    return value


def project_measurements(
    rows: Sequence[Measurement],
    *,
    facts: Facts,
    person_ids: set[int],
    visits: Mapping[int, Visit],
    concepts: Sequence[Concept],
    relationships: Sequence[Relationship],
    release_date: date,
    canonical_units: Mapping[int, str],
) -> list[dict[str, object]]:
    """Project reviewed invented inputs to candidates and preserve all hold reasons.

    Source code, day precision, occurrence, unit and linkage must already be
    source-validated. The caller owns the complete lawful vocabulary slice,
    person/visit registry and analyte-specific conversion selection. This is
    not an OMOP database, production ETL, source authentication or admission.
    Keep the native mapped unit/value in MEASUREMENT; optional normalization
    is a separate analysis field. Do not silently convert, invent or truncate.
    """
    measurement_ids = {row.measurement_id for row in rows}
    source_keys = {row.key for row in rows}
    if len(measurement_ids) != len(rows) or len(source_keys) != len(rows):
        raise ValueError("duplicate measurement identity or source fact")
    if not all(_positive_id(i) for i in (*person_ids, *visits)):
        raise ValueError("invalid registry identity")
    for row in rows:
        if not all(part.strip() for part in row.key):
            raise ValueError("empty source identity")
        ids = (row.measurement_id, row.person_id, row.type_concept_id)
        if not all(_positive_id(i) for i in ids) or (
            row.visit_id is not None and not _positive_id(row.visit_id)
        ):
            raise ValueError("invalid measurement identity")
    index = {c.concept_id: c for c in concepts}
    results: list[dict[str, object]] = []

    def project(row: Measurement) -> tuple[str, dict[str, object] | None, float | None, str | None]:
        if not row.source_code or len(row.source_code) > 50 or not row.source_vocabulary:
            return "source_code_unresolved", None, None, None
        mapping = resolve_mapping(
            concepts,
            relationships,
            vocabulary_id=row.source_vocabulary,
            concept_code=row.source_code,
            release_date=release_date,
        )
        if mapping.status != "candidate":
            return "measurement_" + mapping.status, None, None, None
        if mapping.target_domain != "Measurement":
            return "measurement_domain", None, None, None
        status, _ = route_fact(
            facts,
            row.key,
            mapping.target_domain,
            person_linked=row.person_id in person_ids,
            event_date_known=type(row.observed_on) is date,
            event_confirmed=row.confirmed,
        )
        if status != "candidate" or row.observed_on is None:
            return status, None, None, None
        if row.visit_id is not None:
            visit = visits.get(row.visit_id)
            if (
                visit is None
                or not _positive_id(visit.person_id)
                or visit.person_id != row.person_id
                or type(visit.start) is not date
                or type(visit.end) is not date
                or visit.start > visit.end
            ):
                return "visit_unresolved", None, None, None
            if not visit.start <= row.observed_on <= visit.end:
                return "date_outside_visit", None, None, None
        type_concept = index.get(row.type_concept_id)
        if not (
            type_concept is not None
            and type_concept.domain_id == "Type Concept"
            and type_concept.standard_concept == "S"
            and type_concept.invalid_reason is None
            and type_concept.valid_start_date <= release_date <= type_concept.valid_end_date
        ):
            return "type_concept_unresolved", None, None, None
        value = _numeric(row.value_literal)
        if value is None:
            return "numeric_value_unresolved", None, None, None
        if row.unit_ucum is None or not row.unit_ucum or len(row.unit_ucum) > 50:
            return "unit_missing", None, None, None
        unit = resolve_mapping(
            concepts,
            relationships,
            vocabulary_id="UCUM",
            concept_code=row.unit_ucum,
            release_date=release_date,
        )
        if unit.status != "candidate":
            return "unit_" + unit.status, None, None, None
        target_unit = index[unit.target_ids[0]]
        if (
            unit.target_domain != "Unit"
            or target_unit.vocabulary_id != "UCUM"
            or target_unit.concept_code != row.unit_ucum
        ):
            return "unit_domain", None, None, None
        measurement_id = mapping.target_ids[0]
        canonical = canonical_units.get(measurement_id)
        normalized = None
        if canonical is not None:
            factor = SCALE.get((row.unit_ucum, canonical))
            if factor is None:
                return "unit_conversion_unsupported", None, None, None
            normalized = value * factor
            if normalized == 0 and value != 0:
                return "unit_conversion_unsupported", None, None, None
        return (
            "candidate",
            {
                "measurement_id": row.measurement_id,
                "person_id": row.person_id,
                "visit_occurrence_id": row.visit_id,
                "measurement_date": row.observed_on.isoformat(),
                "measurement_datetime": None,
                "measurement_concept_id": measurement_id,
                "measurement_type_concept_id": row.type_concept_id,
                "measurement_source_concept_id": mapping.source_id,
                "measurement_source_value": row.source_code,
                "value_as_number": value,
                "value_source_value": row.value_literal,
                "unit_concept_id": unit.target_ids[0],
                "unit_source_concept_id": unit.source_id,
                "unit_source_value": row.unit_ucum,
            },
            normalized,
            canonical,
        )

    for row in rows:
        status, measurement, analytic_value, analytic_unit = project(row)
        results.append(
            {
                "measurement_id": row.measurement_id,
                "source_key": row.key,
                "status": status,
                "measurement": measurement,
                "analytic_value": analytic_value,
                "analytic_unit": analytic_unit,
                "analysis_admitted": False,
            }
        )
    return results
