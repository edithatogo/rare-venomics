#!/usr/bin/env python3
"""Measure one public CPIC distribution as bytes and aggregate COPY counts. Never execute SQL."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import zlib

# v1.61.0 at the exact URL recorded in the existing change-history manifest.
COMPRESSED_BYTES = 3_862_754
MAX_EXPANDED = 128 * 1024 * 1024


# Compare to the first, independently retained hosted observation, never the ETag.
COMPRESSED_SHA256 = "372f547b003fdff9c3357e606efb6adfa184843b6b63fab948eeea479b21e510"
EXPANDED_SHA256 = "413fd534cc725dccfce23fefc5c9c2feb07eab6628b6f5171842d4f606ef9737"
CONTACT = re.compile(rb"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
COPY = re.compile(rb'COPY ([A-Za-z0-9_."]+) \(([^()]+)\) FROM stdin;')
ADMIN = re.compile(
    rb"author|user|owner|contact|email|phone|address|password|token|createdby|updatedby|installed_by",
    re.I,
)


def section_profile(
    data: bytes, *, review: dict[str, int] | None = None
) -> list[dict[str, int | str]]:
    """Inventory COPY sections as bytes. No data values, queries or executable output."""
    result: list[dict[str, int | str]] = []
    active: dict[str, int | str] | None = None
    seen: set[bytes] = set()
    fields: list[bytes] = []
    monitored: list[int] = []
    rows = signs = contacts = administrative = 0
    if review is not None:
        review.update(
            operator_pairs_outside_copy=0,
            email_like_lines_outside_copy=0,
            migration_actor_cells=0,
            standard_service_labels=0,
            publication_attribution_cells=0,
        )
    for line in data.split(b"\n"):
        if active is None:
            if review is not None and b"@" in line:
                review["operator_pairs_outside_copy"] += len(re.findall(rb"<@|@>", line))
                review["email_like_lines_outside_copy"] += int(bool(CONTACT.search(line)))
            if line == b"\\.":
                raise ValueError("unexpected COPY terminator")
            if not line.startswith(b"COPY "):
                continue
            match = COPY.fullmatch(line)
            if not match or match[1] in seen or len(match[1]) > 128 or len(seen) >= 64:
                raise ValueError("unrecognized or repeated COPY section")
            seen.add(match[1])
            fields = match[2].split(b", ")
            if len(fields) > 256 or any(not re.fullmatch(rb'[A-Za-z0-9_"]+', f) for f in fields):
                raise ValueError("unrecognized COPY columns")
            monitored = [i for i, key in enumerate(fields) if ADMIN.search(key)]
            rows = signs = contacts = administrative = 0
            active = {
                "table": match[1].decode("ascii"),
                "columns": len(fields),
                "administrative_columns": len(monitored),
            }
        elif line == b"\\.":
            active.update(
                rows=rows,
                at_signs=signs,
                email_like_cells=contacts,
                populated_administrative_cells=administrative,
            )
            result.append(active)
            active = None
        else:
            cells = line.split(b"\t")
            if len(cells) != len(fields):
                raise ValueError("COPY row width differs")
            rows += 1
            for i in monitored:
                if cells[i] in (b"", b"\\N"):
                    continue
                administrative += 1
                if review is None:
                    continue
                column = fields[i].strip(b'"')
                if active["table"] == "cpic.flyway_schema_history" and column == b"installed_by":
                    review["migration_actor_cells"] += 1
                    review["standard_service_labels"] += int(
                        cells[i] in {b"postgres", b"flyway", b"cpic"}
                    )
                if active["table"] == "cpic.publication" and column in {b"author", b"authors"}:
                    review["publication_attribution_cells"] += 1
            if b"@" in line:
                signs += line.count(b"@")
                contacts += sum(1 for cell in cells if b"@" in cell and CONTACT.search(cell))
    if active is not None or not result:
        raise ValueError("incomplete COPY profile")
    return result


def inspect_export(raw: bytes, *, profile: bool = False) -> dict[str, object]:
    if len(raw) != COMPRESSED_BYTES:
        raise ValueError("unexpected database export size")
    stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
    decoded = stream.decompress(raw, MAX_EXPANDED + 1)
    if len(decoded) > MAX_EXPANDED or not stream.eof or stream.unused_data:
        raise ValueError("expected one bounded, complete gzip stream")
    if (
        b"-- PostgreSQL database dump\n" not in decoded[:4096]
        or b"-- PostgreSQL database dump complete\n" not in decoded[-4096:]
    ):
        raise ValueError("missing export envelope")
    copies = len(re.findall(rb"(?m)^COPY [^\r\n]+ FROM stdin;$", decoded))
    inserts = decoded.count(b"\nINSERT INTO ")
    if not (copies or inserts) or copies != decoded.count(b"\n\\.\n"):
        raise ValueError("missing or inconsistent data section markers")
    # Aggregate indicators only. These are neither parsed records nor clearance.
    report: dict[str, object] = {
        "schema_version": 1,
        "status": "observed_pending_review",
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "expanded_bytes": len(decoded),
        "expanded_sha256": hashlib.sha256(decoded).hexdigest(),
        "copy_sections": copies,
        "insert_markers": inserts,
        "definition_markers": decoded.count(b"\nCREATE "),
        "at_signs": decoded.count(b"@"),
        "publication": False,
        "scientific_admission": False,
        "sql_executed": False,
    }

    if profile:
        if (
            report["sha256"] != COMPRESSED_SHA256
            or report["expanded_sha256"] != EXPANDED_SHA256
            or inserts
        ):
            raise ValueError("CPIC distribution differs from the hosted baseline")
        review: dict[str, int] = {}
        sections = section_profile(decoded, review=review)
        if len(sections) != copies:
            raise ValueError("COPY count differs")
        report.update(
            schema_version=2,
            sections=sections,
            administrative_indicators=review,
            at_signs_outside_copy=decoded.count(b"@") - sum(int(s["at_signs"]) for s in sections),
        )
    return report


if __name__ == "__main__":
    print(
        json.dumps(
            inspect_export(sys.stdin.buffer.read(COMPRESSED_BYTES + 1), profile=True),
            sort_keys=True,
        )
    )
