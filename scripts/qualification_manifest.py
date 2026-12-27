"""Common parsing and count-only shared-control checks for hosted qualification."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from itertools import combinations
from pathlib import Path
from typing import NamedTuple, NoReturn, TypedDict, cast


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


class NonStandardNumber(ValueError):
    """A fixed diagnostic from the decoder for NaN and either infinity."""


def _reject_constant(token: str) -> NoReturn:
    raise NonStandardNumber(f"Non-standard RFC 8259 JSON numeric token rejected: {token}")


def _finite(text: str) -> float:
    result = float(text)
    if not math.isfinite(result):
        raise ValueError("Non-finite JSON number")
    return result


def loads_strict_json(raw_text: str) -> object:
    """Reject ambiguous nested keys, nonstandard constants and floating overflow."""
    try:
        decoded = cast(
            object,
            json.loads(
                raw_text,
                object_pairs_hook=_unique,
                parse_constant=_reject_constant,
                parse_float=_finite,
            ),
        )
    except RecursionError as exc:
        raise ValueError("JSON nesting limit exceeded") from exc
    # Some decoders accept more nesting than the recursive rights and
    # promotion checks can safely walk. These contracts are shallow.
    pending: list[tuple[object, int]] = [(decoded, 0)]
    while pending:
        item, depth = pending.pop()
        if depth > 128:
            raise ValueError("JSON nesting limit exceeded")
        if isinstance(item, dict):
            pending.extend((v, depth + 1) for v in cast(dict[str, object], item).values())
        elif isinstance(item, list):
            pending.extend((v, depth + 1) for v in cast(list[object], item))
    return decoded


MISSING_DECISION = object()


def read_manifest(path: Path) -> bytes | None:
    """Return the bytes used for both parsing and hashing. Keep paths out of diagnostics."""
    try:
        if not path.is_symlink() and path.is_file():
            return path.read_bytes()
    except (OSError, ValueError):
        return None
    return None


class CohortControls(NamedTuple):
    position: int
    disease: str | None
    controls: set[str]
    ontology: str | None

    def same_disease(self, other: CohortControls) -> bool | None:
        if self.ontology and other.ontology:
            return self.ontology.casefold() == other.ontology.casefold()
        if not self.disease or not other.disease:
            return None
        return " ".join(self.disease.casefold().split()) == " ".join(
            other.disease.casefold().split()
        )


def cohort_controls(
    cohort: Mapping[str, object], index: int, disease: str | None, violations: list[str]
) -> CohortControls:
    value = cohort.get("disease_ontology_id")
    ontology = value.strip() if isinstance(value, str) else None
    return CohortControls(index, disease, control_ids(cohort, index, violations), ontology)


class SharedControlPair(TypedDict):
    """Zero-based positions within the digest-bound input, never the raw identifiers."""

    cohort_a: int
    cohort_b: int
    same_disease: bool | None
    overlap_count: int
    guarded: bool


def control_ids(cohort: Mapping[str, object], index: int, violations: list[str]) -> set[str]:
    label = f"cohorts[{index}]"
    if "control_sample_ids" not in cohort:
        violations.append(f"missing_control_sample_ids:{label}")
        return set()
    raw = cohort["control_sample_ids"]
    if not isinstance(raw, list):
        violations.append(f"invalid_control_sample_ids:{label}:must_be_list")
        return set()
    if not raw:
        violations.append(f"empty_control_sample_ids:{label}")
    controls: set[str] = set()
    for position, identifier in enumerate(cast(list[object], raw)):
        if not isinstance(identifier, str) or not identifier.strip():
            violations.append(
                f"invalid_control_sample_id:{label}[{position}]:must_be_non_empty_string"
            )
            continue
        cleaned = identifier.strip()
        if cleaned in controls:
            violations.append(f"duplicate_control_sample_id:{label}[{position}]")
        controls.add(cleaned)
    return controls


def declared_guard(manifest: Mapping[str, object], violations: list[str]) -> bool:
    """Only recognise the two documented declarations. This cannot prove execution."""
    enabled = manifest.get("shared_control_guard", False)
    method = manifest.get("shared_control_guard_method")
    if enabled is False and "shared_control_guard_method" not in manifest:
        return False
    if enabled is True and method in (
        "t03_shared_control_contrasts",
        "covariance_adjusted_joint_contrast",
    ):
        return True
    violations.append("invalid_shared_control_guard")
    return False


def shared_pairs(
    cohorts: list[CohortControls], guarded: bool, violations: list[str]
) -> list[SharedControlPair]:
    pairs: list[SharedControlPair] = []
    for a, b in combinations(cohorts, 2):
        count = len(a.controls & b.controls)
        if not count:
            continue
        pairs.append(
            SharedControlPair(
                cohort_a=a.position,
                cohort_b=b.position,
                same_disease=a.same_disease(b),
                overlap_count=count,
                guarded=guarded,
            )
        )
        if not guarded:
            violations.append(
                f"unguarded_shared_controls:cohorts[{a.position}]<->cohorts[{b.position}]:{count}"
            )
    return pairs
