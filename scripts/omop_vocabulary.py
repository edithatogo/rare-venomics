"""Bounded OMOP vocabulary preflight; no clinical rows or vocabulary download."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Concept:
    concept_id: int
    vocabulary_id: str
    concept_code: str
    domain_id: str
    standard_concept: str | None
    valid_start_date: date
    valid_end_date: date
    invalid_reason: str | None


@dataclass(frozen=True)
class Relationship:
    concept_id_1: int
    concept_id_2: int
    relationship_id: str
    valid_start_date: date
    valid_end_date: date
    invalid_reason: str | None


@dataclass(frozen=True)
class MappingDecision:
    status: str
    source_id: int | None = None
    target_ids: tuple[int, ...] = ()
    value_ids: tuple[int, ...] = ()
    target_domain: str | None = None


def _active(row: Concept | Relationship, release_date: date) -> bool:
    return row.invalid_reason is None and row.valid_start_date <= release_date <= row.valid_end_date


def resolve_mapping(
    concepts: Sequence[Concept],
    relationships: Sequence[Relationship],
    *,
    vocabulary_id: str,
    concept_code: str,
    release_date: date,
) -> MappingDecision:
    """Check one exact source code against a complete selected vocabulary slice.

    Caller must verify the lawful, pinned release and include all source
    matches, outgoing mapping rows and their target concepts. This function
    neither authenticates that slice nor establishes mapping equivalence,
    clinical dates, linkage, or CDM validity. Release date is not event date.
    Complex mappings remain held rather than silently dropping components.
    ponytail: bounded selected-code replay, not a full vocabulary query engine.
    """
    if not vocabulary_id or not concept_code:
        raise ValueError("source vocabulary and code required")
    index = {c.concept_id: c for c in concepts}
    if len(index) != len(concepts) or any(type(c) is not int or c <= 0 for c in index):
        raise ValueError("invalid or duplicate concept identity")
    if any(
        type(i) is not int or i <= 0
        for r in relationships
        for i in (r.concept_id_1, r.concept_id_2)
    ):
        raise ValueError("invalid relationship identity")
    matches = [
        c for c in concepts if (c.vocabulary_id, c.concept_code) == (vocabulary_id, concept_code)
    ]
    if not matches:
        return MappingDecision("source_missing")
    if len(matches) != 1:
        return MappingDecision("source_ambiguous")
    source = matches[0]
    if not _active(source, release_date):
        return MappingDecision("source_inactive", source.concept_id)
    if source.standard_concept not in {None, "S"}:
        return MappingDecision("source_unsupported", source.concept_id)
    links = [
        r for r in relationships if r.concept_id_1 == source.concept_id and _active(r, release_date)
    ]
    targets = tuple(sorted(r.concept_id_2 for r in links if r.relationship_id == "Maps to"))
    values = tuple(sorted(r.concept_id_2 for r in links if r.relationship_id == "Maps to value"))
    if len(set(targets)) != len(targets) or len(set(values)) != len(values):
        status = "duplicate_mapping"
    elif values:
        status = "composite_mapping"
    elif not targets:
        status = "unmapped"
    elif len(targets) != 1:
        status = "multiple_targets"
    elif source.standard_concept == "S" and targets != (source.concept_id,):
        status = "standard_conflict"
    else:
        target = index.get(targets[0])
        if (
            target is not None
            and target.standard_concept == "S"
            and _active(target, release_date)
            and target.domain_id.strip()
        ):
            return MappingDecision(
                "candidate", source.concept_id, targets, values, target.domain_id
            )
        status = "target_unresolved"
    return MappingDecision(status, source.concept_id, targets, values)
