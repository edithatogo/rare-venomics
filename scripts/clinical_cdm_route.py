"""Conservative V01 pre-CDM routing of reviewed facts, not a clinical ETL."""

from __future__ import annotations

from clinical_extraction_eval import Facts

TABLES = {
    "Condition": "condition_occurrence",
    "Measurement": "measurement",
    "Observation": "observation",
    "Drug": "drug_exposure",
    "Procedure": "procedure_occurrence",
    "Device": "device_exposure",
}


def route_fact(
    facts: Facts,
    key: tuple[str, str],
    domain: str | None,
    *,
    person_linked: bool,
    event_date_known: bool,
    event_confirmed: bool,
) -> tuple[str, str | None]:
    """Return a candidate OMOP table or a hold reason, never a CDM row.

    The receiving reviewer supplies source-validated facts, an active standard
    concept's domain from a pinned vocabulary, and independently established
    linkage, date and event occurrence. This function authenticates none of
    those declarations and does not replace source, vocabulary or CDM checks.
    Negative, uncertain and other-subject facts remain in the source ledger.
    """
    if key not in facts:
        return "missing", None
    evidence = facts[key]
    if evidence is None:
        return "abstained", None
    if evidence.assertion != "present":
        return "nonpositive_assertion", None
    if evidence.subject != "patient" or not person_linked:
        return "subject_unresolved", None
    if evidence.time not in {"current", "historical"} or not event_date_known:
        return "time_unresolved", None
    if not event_confirmed:
        return "event_unconfirmed", None
    table = TABLES.get(domain) if domain is not None else None
    if table is None:
        return "domain_unresolved", None
    return "candidate", table
