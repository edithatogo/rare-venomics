#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Read-only QISU source and aggregate workbook inspection. No cell values retained."""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import urllib.error
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from typing import Any, cast

import acquisition_batch as acquisition
from lysosomal_workbook_structure import NS, PKG, cell_text, sheet_targets, xml

CENSUS = "conductor/tracks/t08-graphrag-factorial/public-source-census-2026-12-23.json"
CENSUS_SHA256 = "ae9279a76818c03bddd32c73f8b0fc47d147b016740bdccee0d7d4eb5aeee348"
SOURCE = "QISU-INJURY-1999-2013"
PACKAGE = "cff87ca5-be36-4284-b4ae-bb08176d61e3"
RESOURCE = "0bb0a37b-dd5f-4a00-9c74-c40946b27953"
SLUG = "injury-presentations-from-queensland-injury-surveillance-unit"
FILENAME = "injury-presentations-report-99to13.xlsx"
PORTAL = "https://www.data.qld.gov.au"
URLS = {
    "package": f"{PORTAL}/api/3/action/package_show?id={PACKAGE}",
    "resource": f"{PORTAL}/api/3/action/resource_show?id={RESOURCE}",
    "original": f"https://www.health.qld.gov.au/__data/assets/excel_doc/0027/437832/{FILENAME}",
    "cache": f"{PORTAL}/dataset/{PACKAGE}/resource/{RESOURCE}/archive/{FILENAME}",
}
HISTORICAL_ORIGINAL = f"http://www.health.qld.gov.au/opendata/docs/{FILENAME}"
# Issue 461 describes 13,167 bytes in a historical listing. Its digest
# algorithm was unspecified. Never promote that identifier to a SHA-256.
HISTORICAL_BYTES = 13167
MAX_WORKBOOK = 1024 * 1024
MAX_EXPANDED = 8 * MAX_WORKBOOK
MAX_CELLS = 10000
Record = dict[str, Any]


def checked_census() -> None:
    data = acquisition.record(acquisition.ROOT / CENSUS, expected_digest=CENSUS_SHA256)
    (row,) = [r for r in data["records"] if r.get("id") == SOURCE]
    if (
        row["provider"] != "Queensland Health"
        or row["source_url"] != f"{PORTAL}/dataset/{SLUG}"
        or row["mirror_authorised"] is not False
        or row["scientific_admission"] is not False
    ):
        raise ValueError("unexpected source census")


def ckan_result(path: Path) -> Record:
    item = acquisition.record(path)
    result = item.get("result")
    if item.get("success") is not True or not isinstance(result, dict):
        raise ValueError("unavailable CKAN result")
    return cast(Record, result)


def review_metadata(package: Record, resource: Record) -> Record:
    """An exact public resource declaration can support inspection only."""
    listed = package.get("resources")
    if not isinstance(listed, list) or not all(
        isinstance(r, dict) for r in cast(list[object], listed)
    ):
        raise ValueError("missing resource inventory")
    (match,) = [r for r in cast(list[Record], listed) if r.get("id") == RESOURCE]
    if (
        package.get("id") != PACKAGE
        or package.get("name") != SLUG
        or package.get("private") is not False
        or package.get("state") != "active"
        or package.get("version") != "1.0"
    ):
        raise ValueError("different or unavailable package")
    if resource.get("url") != match.get("url"):
        raise ValueError("inconsistent workbook locators")
    for row in (resource, match):
        if (
            row.get("id") != RESOURCE
            or row.get("package_id") != PACKAGE
            or row.get("state") != "active"
            or row.get("url") not in (URLS["original"], HISTORICAL_ORIGINAL)
            or str(row.get("format")).casefold() != "xlsx"
        ):
            raise ValueError("different or inactive workbook")
        # The historical locator is metadata only; downloads keep the fixed HTTPS URL.
        archiver = row.get("archiver", {})
        if not isinstance(archiver, dict):
            raise ValueError("invalid archive declaration")
        target = cast(Record, archiver).get("url_redirected_to")
        if target not in (None, URLS["original"]) or (
            row["url"] == HISTORICAL_ORIGINAL and target != URLS["original"]
        ):
            raise ValueError("unreviewed archived original")
    title = package.get("license_title")
    url = package.get("license_url")
    license_ids = {"CC-BY-3.0", "cc-by", "cc-by-3.0", "cc-by-3.0-au", "cc-by-au"}
    titles = {
        "Creative Commons Attribution 3.0",
        "Creative Commons Attribution 3.0 Australia",
        "Creative Commons Attribution 3.0 Australian",
        "Creative Commons Attribution 3.0 (Australia)",
    }
    license_urls = {
        f"{scheme}://creativecommons.org/licenses/by/3.0/{region}{end}"
        for scheme in ("http", "https")
        for region in ("", "au/")
        for end in ("", "deed.en")
    }
    rights = package.get("license_id") in license_ids and title in titles and url in license_urls
    for row in (resource, match):
        for key in ("license_id", "license_title", "license_url"):
            if row.get(key) not in (None, "", package.get(key)):
                rights = False
    cache_references: list[str] = []
    for row in (match, resource):
        value = row.get("cache_url")
        state = (
            "absent"
            if value in (None, "")
            else ("matched" if value == URLS["cache"] else "conflict")
        )
        cache_references.append(state)
    return {
        "matching_resource_declarations": 2,
        "version": "1.0",
        "format": "XLSX",
        "catalogue_cc_by_3_0_matched": rights,
        "catalogue_license_title": title if title in titles else None,
        "catalogue_license_url": url if url in license_urls else None,
        "catalogue_license_id": package.get("license_id")
        if package.get("license_id") in license_ids
        else None,
        "workbook_specific_rights_reviewed": False,
        "cache_package_declaration": cache_references[0],
        "cache_resource_declaration": cache_references[1],
        "cache_conflict": "conflict" in cache_references,
        "cache_reference_basis": "issue_461_historical_portal_listing",
    }


def classify(cell: ET.Element, strings: list[str]) -> str:
    """Expose a small vocabulary. Neither raw numbers nor arbitrary text leave the job."""
    if cell.find(NS + "f") is not None:
        return "formula_unevaluated"
    kind = cell.get("t", "n")
    if kind == "n":
        value = cell.findtext(NS + "v", "")
        if not value:
            return "blank"
        if re.fullmatch(r"[0-9]+(?:\.0+)?", value):
            return "nonnegative_integer"
        return "other_numeric"
    if kind == "e":
        return "error"
    if kind not in ("s", "inlineStr", "str"):
        return "other"
    text = " ".join(cell_text(cell, strings).casefold().split())
    if not text:
        return "blank"
    if re.fullmatch(r"(?:<\s*[0-9]+|\*+|n\.?p\.?|suppressed|not published|confidential)", text):
        return "possible_suppression"
    if text in ("-", "–", "..", "...", "n/a", "na", "n.a."):
        return "ambiguous_missing"
    if re.fullmatch(
        r"(?:[0-9]{1,2}\s*(?:-|–|to)\s*[0-9]{1,2}|[0-9]{1,2}\s*(?:\+|and over))(?:\s*years?)?", text
    ):
        return "possible_age_band"
    if text.replace("_", " ") in ("all ages", "total", "grand total"):
        return "total_label"
    for signal, category in (
        (
            r"copyright|©|creative commons|licen[cs]e|permission|reserved|attribution|creativecommons\.org",
            "terms_notice",
        ),
        (r"suppress|confidential|not publish|small cell", "suppression_note"),
        (r"nature of injury", "nature_of_injury_label"),
        (r"age group|age band|age range", "age_label"),
        (r"\b(?:rate|percentage|per cent)\b|%", "rate_label"),
        (r"\b(?:counts?|number|frequency|presentations?)\b", "count_label"),
        (r"\b(?:source|injury surveillance|qisu)\b", "source_label"),
        (r"\b1999\b.*\b2013\b", "period_label"),
    ):
        if re.search(signal, text):
            return category
    return "other_text"


def inventory(path: Path) -> Record:
    """Account for every member and stored cell without loading an Office runtime."""
    if not 0 < path.stat().st_size <= MAX_WORKBOOK:
        raise ValueError("unexpected workbook size")
    with zipfile.ZipFile(path) as book:
        entries = book.infolist()
        names = book.namelist()
        if (
            len(names) > 96
            or len(set(names)) != len(names)
            or sum(e.file_size for e in entries) > MAX_EXPANDED
        ):
            raise ValueError("workbook inventory outside budget")
        members: list[Record] = []
        for entry in entries:
            name = entry.filename
            if (
                not re.fullmatch(r"[a-zA-Z0-9_./\[\]-]{1,140}\.(?:rels|xml)", name)
                or name.startswith("/")
                or ".." in name
                or entry.flag_bits & 1
            ):
                raise ValueError("unsupported workbook component")
            content = book.read(entry)
            if len(content) != entry.file_size or b"\x00" in content:
                raise ValueError("inconsistent or unsupported XML encoding")
            node = xml(book, name)
            if name.endswith(".rels") and any(
                rel.get("TargetMode", "Internal") != "Internal"
                for rel in node.findall(PKG + "Relationship")
            ):
                raise ValueError("external workbook relationship")
            if name == "[Content_Types].xml" and re.search(
                rb"macroEnabled|vbaProject", content, re.I
            ):
                raise ValueError("macro content type")
            members.append(
                {
                    "ordinal": len(members),
                    "bytes": len(content),
                    "sha256": acquisition.digest(content),
                    "type": "relationship" if name.endswith(".rels") else "xml",
                }
            )
        if "[Content_Types].xml" not in names:
            raise ValueError("missing workbook content types")
        sheets = sheet_targets(book)
        if {t for _, _, t in sheets} != {
            p for p in names if re.fullmatch(r"xl/worksheets/[^/]+\.xml", p)
        }:
            raise ValueError("incomplete worksheet coverage")
        strings = (
            [
                "".join(n.text or "" for n in s.iter(NS + "t"))
                for s in xml(book, "xl/sharedStrings.xml").findall(NS + "si")
            ]
            if "xl/sharedStrings.xml" in names
            else []
        )
        summaries: list[Record] = []
        used = 0
        for _, state, target in sheets:
            if state not in ("hidden", "visible", "veryHidden"):
                raise ValueError("invalid worksheet visibility")
            sheet = xml(book, target)
            cells: dict[str, str] = {}
            for cell in sheet.iter(NS + "c"):
                used += 1
                key = cell.get("r", "")
                if (
                    used > MAX_CELLS
                    or not re.fullmatch("[A-Z]{1,3}[1-9][0-9]{0,6}", key)
                    or key in cells
                ):
                    raise ValueError("invalid or repeated cell address")
                cells[key] = classify(cell, strings)
            summaries.append(
                {
                    "sheet_ordinal": len(summaries),
                    "member_ordinal": names.index(target),
                    "state": state,
                    "stored_cells": len(cells),
                    "kinds": dict(Counter(cells.values())),
                    "coordinates": cells,
                }
            )
        if not used:
            raise ValueError("no stored cells")
        return {
            "members": members,
            "sheets": summaries,
            "stored_cells": used,
            "sheet_count": len(sheets),
            "units_verified": False,
            "suppression_rule_verified": False,
            "formula_evaluation": False,
        }


def observe(work: Path) -> Record:
    checked_census()
    sources = tuple(acquisition.Source(SOURCE, key, url) for key, url in URLS.items())
    batch = acquisition.Batch(
        "qisu-public-review",
        "fixed-version",
        CENSUS,
        acquisition.digest(Path(__file__).read_bytes()),
        CENSUS_SHA256,
        sources,
        {"max_object_bytes": MAX_WORKBOOK, "timeout_seconds": 60, "retries": 0},
    )
    requests: dict[str, Record] = {
        s.name: {"url": s.url, "state": "not_requested"} for s in sources
    }
    evidence: Record = {
        "schema_version": 1,
        "source": SOURCE,
        "package_id": PACKAGE,
        "resource_id": RESOURCE,
        "census_sha256": CENSUS_SHA256,
        "adapter_sha256": batch.batch_sha256,
        "requests": requests,
        "status": "held",
        "reason": "metadata_unavailable",
        "original_cache_byte_equality": None,
        "source_inventory_complete": False,
        "workbook_specific_rights_reviewed": False,
        "rights_cleared_for_publication": False,
        "archive_complete": False,
        "fixed_18_denominator_changed": False,
        "raw_payload_retained": False,
        "scientific_admission": False,
        "clinical_inference": False,
        "publication": False,
    }
    metadata: dict[str, Record] = {}
    for source in sources:
        key = source.name
        if key == "original":
            if len(metadata) != 2:
                break
            try:
                assessment = review_metadata(metadata["package"], metadata["resource"])
            except (KeyError, ValueError, TypeError):
                evidence["reason"] = "different_or_unresolved_edition"
                break
            evidence["metadata"] = assessment
            if not assessment["catalogue_cc_by_3_0_matched"]:
                evidence["reason"] = "catalogue_rights_unconfirmed"
                break
            evidence["reason"] = "source_or_cache_unavailable"
        if key == "cache" and evidence["metadata"]["cache_conflict"]:
            evidence["reason"] = "cache_declaration_conflict"
            break
        receipt = requests[key]
        receipt["observed_at"] = datetime.now(UTC).isoformat()
        path = work / key
        try:
            effective = acquisition.download(source, path, batch)
            if (
                effective != source.url
                or path.is_symlink()
                or not 0 < path.stat().st_size <= MAX_WORKBOOK
            ):
                raise ValueError("unexpected endpoint or size")
            receipt.update(
                http_status=200,
                bytes=path.stat().st_size,
                sha256=acquisition.digest(path.read_bytes()),
            )
            if key in {"package", "resource"}:
                metadata[key] = ckan_result(path)
            else:
                receipt["historical_size_agrees"] = path.stat().st_size == HISTORICAL_BYTES
                receipt["inventory"] = inventory(path)
            receipt["state"] = "observed"
        except urllib.error.HTTPError as exc:
            receipt.update(state="http_failure", http_status=exc.code)
            exc.close()
        except (OSError, HTTPException):
            receipt["state"] = "unavailable"
        except (
            ValueError,
            LookupError,
            TypeError,
            zlib.error,
            EOFError,
            ET.ParseError,
            zipfile.BadZipFile,
            NotImplementedError,
        ):
            receipt["state"] = "unexpected_source"
    orig, cached = requests["original"], requests["cache"]
    if "sha256" in orig and "sha256" in cached:
        equal = orig["sha256"] == cached["sha256"] and orig["bytes"] == cached["bytes"]
        evidence["original_cache_byte_equality"] = equal
        if orig["state"] != "observed" or cached["state"] != "observed":
            evidence["reason"] = "workbook_structure_unresolved"
        elif equal and cached["historical_size_agrees"]:
            evidence.update(status="inventory_only", reason="pending_exact_rights_and_grain_review")
        else:
            evidence["reason"] = "different_source_or_cache_edition"
    return evidence


def identity() -> Record:
    env = os.environ
    if (
        env.get("GITHUB_ACTIONS") != "true"
        or env.get("GITHUB_REPOSITORY") != "edithatogo/rare-venomics"
        or env.get("GITHUB_REPOSITORY_ID") != "1467227964"
        or env.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or env.get("GITHUB_REF") != "refs/heads/main"
        or env.get("GITHUB_REF_PROTECTED") != "true"
        or env.get("GITHUB_WORKFLOW_REF")
        != "edithatogo/rare-venomics/.github/workflows/v01-public-source.yml@refs/heads/main"
        or not re.fullmatch("[a-f0-9]{40}", env.get("GITHUB_SHA", ""))
        or not all(
            re.fullmatch("[1-9][0-9]*", env.get(k, ""))
            for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
        )
    ):
        raise ValueError("protected manual source review required")
    return {
        "source_revision": env["GITHUB_SHA"],
        "run_id": env["GITHUB_RUN_ID"],
        "attempt": env["GITHUB_RUN_ATTEMPT"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    provider = identity()
    if args.output.resolve() != args.output.absolute() or args.output.exists():
        raise ValueError("fresh receipt path required")
    with tempfile.TemporaryDirectory() as temp:
        result = observe(Path(temp))
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump({**provider, **result}, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(result["status"], result["reason"])
    # The job reports a complete observation even if a provider refuses access.
    # Eligibility always requires the independent gates outside this observation.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
