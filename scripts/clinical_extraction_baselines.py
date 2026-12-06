"""Offline comparison methods for the locked single-fact evidence contract."""

from __future__ import annotations

import re
from dataclasses import dataclass

from clinical_extraction_eval import Document, Evidence, Facts


@dataclass(frozen=True)
class LiteralRule:
    literal: str
    assertion: str
    time: str
    subject: str


def structured_only(units: set[tuple[str, str]], observations: Facts) -> Facts:
    """Project documented structured observations; retain missing versus explicit null."""
    return {unit: observations[unit] for unit in sorted(units) if unit in observations}


def literal_baseline(
    documents: dict[str, Document],
    units: set[tuple[str, str]],
    rules: dict[str, tuple[LiteralRule, ...]],
) -> Facts:
    """Match prespecified case-sensitive literal spans; abstain unless exactly one matches."""
    predictions: Facts = {}
    for name, field in sorted(units):
        document = documents[name]
        if document.partition != "evaluation":
            raise ValueError("baseline units must be in the evaluation partition")
        matches: list[Evidence] = []
        for rule in rules.get(field, ()):
            if not rule.literal.strip():
                raise ValueError("empty literal rule")
            pattern = r"(?<!\w)" + re.escape(rule.literal) + r"(?!\w)"
            for match in re.finditer(pattern, document.text):
                matches.append(
                    Evidence(
                        match.start(),
                        match.end(),
                        match.group(),
                        rule.assertion,
                        rule.time,
                        rule.subject,
                    )
                )
        predictions[name, field] = matches[0] if len(matches) == 1 else None
    return predictions


def supplemented_baseline(
    documents: dict[str, Document],
    units: set[tuple[str, str]],
    observations: Facts,
    rules: dict[str, tuple[LiteralRule, ...]],
) -> Facts:
    """Supplement omitted units only; preserve structured facts and explicit nulls."""
    if any(documents[name].partition != "evaluation" for name, _ in units):
        raise ValueError("baseline units must be in the evaluation partition")
    structured = structured_only(units, observations)
    return structured | literal_baseline(documents, units - structured.keys(), rules)
