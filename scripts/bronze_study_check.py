"""Receive fixed public study file identities. Only the bounded report leaves the runner."""

from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import zipfile
import zlib
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any, cast
from xml.etree import ElementTree as ET

import acquisition_batch as acq
import pmc_supplement_members as pmc

ROOT = pmc.ROOT
INDEX = pmc.DIRECTORY + "/metabolights-current-2026-12-26.json"
INDEX_DIGEST = "d7670cf1f691d90099cfb10accaa3b2b2c2f00c33f3ff477a12ba0bd6a2f49d6"
ARTICLE = pmc.DIRECTORY + "/mouse-supplement-review-2026-12-26.json"
ARTICLE_DIGEST = "eb3db0ffa1e87673f0f8f918b42ad0b66370d83da52ecd5797889530f4919464"
BASE = "https://ftp.ebi.ac.uk/pub/databases/metabolights/studies/public/"
PMC = "https://pmc-oa-opendata.s3.amazonaws.com/PMC10851270.1/"
STUDIES = {"MTBLS9306": (70, 6_383_401_400), "MTBLS5430": (178, 51_492_653_451)}
BUDGET = 4_000_000_000
RESERVE = 2_000_000_000
LIMITS = {"timeout_seconds": 480, "retries": 2}
RETRY_LIMITS = {"timeout_seconds": 1200, "retries": 12}
PRIOR = pmc.DIRECTORY + "/study-attempt-2026-12-26.json"
PRIOR_DIGEST = "25a13ffd5012495cb265d6ad13dc93b69693ac69bdd94ca0309ec1480e06df3e"
DOCUMENTS = {".txt", ".csv", ".tsv", ".xlsx", ".docx", ".zip"}
PROHIBITED_FLAGS = ("raw_retained", "publication", "disclosure_approved", "scientific_admission")
Record = dict[str, Any]

ZIP_DIRECTORY = "research/qualification/mtbls9306-zip-members-2026-12-27"
ZIP_CONTRACT = ZIP_DIRECTORY + "/contract.json"
ZIP_CONTRACT_SHA256 = "5d6fe4d030282211d5ac2ee586002648afa71d85d2ab11387dbd27b5f2bb042f"
ZIP_MEASUREMENTS = pmc.DIRECTORY + "/source-file-measurements-2026-12-26.json"
ZIP_QUALIFICATION_ID = "mtbls9306-fixed-zip-member-identity-2026-12-27"
ZIP_LIMITS = {
    "max_archive_bytes": 414_341_787,
    "max_directory_entries": 6,
    "max_member_bytes": 109_778_300,
    "max_uncompressed_bytes": 658_669_800,
    "timeout_seconds": 480,
    "retries": 2,
    "total_wall_seconds": 900,
    "reserve_bytes": 2_000_000_000,
    "max_release_bytes": 4_000_000_000,
}
ZIP_RECOVERY_LIMITS = {**ZIP_LIMITS, "timeout_seconds": 1500, "total_wall_seconds": 1800}
ZIP_RECOVERY = ZIP_DIRECTORY + "/recovery-policy-2026-12-29.json"
ZIP_RECOVERY_SHA256 = "2bdc0ddbd1d229ed8c73d7f4513e54c913b2e0bd5121ace0853676ac42462772"
ZIP_EVIDENCE = (
    "research/qualification/t09-source-integration-2026-12-27/study-checks-2026-12-29.json"
)
ZIP_EVIDENCE_SHA256 = "1af5e2f972ddca769e3a9d514c2806200e247542a723570a97ad834e74506250"
ZIP_WINDOW_INDICES = (0,)
ZIP_WINDOW_LIMITS = {**ZIP_RECOVERY_LIMITS, "timeout_seconds": 2400, "total_wall_seconds": 2700}
ZIP_WINDOW = ZIP_DIRECTORY + "/transfer-window-2026-12-30.json"
ZIP_WINDOW_SHA256 = "f342bfecbc8747012167e5f606159ff5a094e71c1c530a6c0e6ccd7b8d667e5c"
ZIP_RECEIPTS = (
    "research/qualification/t09-source-integration-2026-12-27/zip-receipts-2026-12-30.json"
)
ZIP_RECEIPTS_SHA256 = "aac6076ade18a4b183fff664cf031ab7c87ce64e1a69f31d70236fb2aeac1b44"


ARTICLE_DIRECTORY = "research/qualification/pmc-remaining-article-files-2026-12-27"
ARTICLE_CONTRACT = ARTICLE_DIRECTORY + "/contract.json"
ARTICLE_CONTRACT_SHA256 = "a3d79b1a7a5aa9be841a9495db61dfeca3b730e665127295a26efd06fcb3caa6"
ARTICLE_CATALOGUE = "research/releases/2026-12-18-envenomation-omics-intake/sources.json"
ARTICLE_BUCKET = "pmc-oa-opendata"
ARTICLE_ORIGIN = "https://pmc-oa-opendata.s3.amazonaws.com/"
ARTICLE_QUALIFICATION_ID = "fixed-remaining-pmc-article-files-2026-12-27"
ARTICLE_LIMITS = {
    "max_metadata_bytes": 524288,
    "max_listing_bytes": 1048576,
    "metadata_timeout_seconds": 60,
    "max_original_bytes": 10000000,
    "max_expanded_bytes": 134217728,
    "max_members": 1024,
    "max_original_timeout_seconds": 180,
    "original_retries": 1,
    "qualification_timeout_seconds": 900,
    "release_budget_bytes": 4000000000,
    "free_reserve_bytes": 2000000000,
    "maximum_parallel_groups": 2,
    "redirects": 0,
    "range_requests": False,
}


CONTACT_DIRECTORY = "research/qualification/metabolights-investigation-diagnostics-2026-12-27"
CONTACT_CONTRACT = CONTACT_DIRECTORY + "/contract.json"
CONTACT_CONTRACT_SHA256 = "9e343df3ab7a0b5681adeb0d7f185e73c42521cafef4326de994c145791a4aca"
CONTACT_LEDGER = "research/releases/2026-12-26-bronze-inventory/study-files.json"
CONTACT_REVIEW = pmc.DIRECTORY + "/contact-review-2026-12-26.json"
CONTACT_RECEIVING = pmc.DIRECTORY + "/contact-review-receiving-2026-12-26.json"
CONTACT_QUALIFICATION_ID = "fixed-metabolights-investigation-contact-diagnostics-2026-12-27"
CONTACT_LIMITS = {
    "maximum_object_bytes": 18_996,
    "timeout_seconds": 60,
    "retries": 1,
    "total_wall_seconds": 180,
    "reserve_bytes": 2_000_000_000,
    "maximum_parallel_objects": 2,
    "maximum_report_bytes": 524_288,
}


ACS_DIRECTORY = "research/qualification/pxd021561-publisher-supplements-2026-12-27"
ACS_CONTRACT = ACS_DIRECTORY + "/contract.json"
ACS_CONTRACT_SHA256 = "b285bbc6b252d87e23d685cb4e9796fa064de0e360aae68695e0f94f2ab732ca"
ACS_QUALIFICATION_ID = "pxd021561-fixed-publisher-supplements-2026-12-27"
ACS_LIMITS = {
    "max_metadata_bytes": 65536,
    "metadata_timeout_seconds": 60,
    "max_original_bytes": 776051,
    "original_timeout_seconds": 90,
    "original_retries": 1,
    "total_wall_seconds": 300,
    "reserve_bytes": 2000000000,
    "max_report_bytes": 524288,
    "maximum_original_count": 2,
    "redirects": 0,
    "range_requests": False,
}


class StudySizeMismatch(ValueError):
    """The response did not have the expected length."""


class StudyDigestMismatch(ValueError):
    """The provider or previous observation did not match."""


@dataclass(frozen=True)
class StudyFile(acq.Source):
    publisher_md5: str | None = None
    previous_sha256: str | None = None


def plan() -> list[list[StudyFile]]:
    """Use only the pinned revision and exact publisher matching, never a caller-supplied URL."""
    article = acq.record(ROOT / ARTICLE, expected_digest=ARTICLE_DIGEST)
    index = acq.record(ROOT / INDEX, expected_digest=INDEX_DIGEST)
    documents: list[StudyFile] = []
    for item in article["supplements"]:
        name = item["pmc_name"]
        if (
            not re.fullmatch(r"DataSheet1\.docx|Table[123]\.XLSX", name)
            or item["licence"] != "CC-BY-4.0"
            or not re.fullmatch(r"[0-9a-f]{32}", item["md5"])
        ):
            raise ValueError("article scope changed")
        documents.append(
            StudyFile(
                "PMC10851270",
                name,
                PMC + name,
                acq.integer(item["publisher_and_pmc_declared_bytes"], 10_000_000),
                publisher_md5=item["md5"],
            )
        )
    if len(documents) != 4 or len({d.name for d in documents}) != 4:
        raise ValueError("article inventory changed")
    batches = [documents]
    if [study["study"] for study in index["studies"]] != list(STUDIES):
        raise ValueError("study set changed")
    for study in index["studies"]:
        accession = study["study"]
        base = BASE + accession + "/"
        if study["base_url"] != base or study["provider_revision"] != 2:
            raise ValueError("provider edition changed")
        seen: set[str] = set()
        total = used = 0
        batch: list[StudyFile] = []
        for file in study["files"]:
            name = file["file"]
            decoded = urllib.parse.unquote(name, errors="strict")
            if (
                not re.fullmatch(r"[A-Za-z0-9._/%-]+", name)
                or not re.fullmatch(r"[\w./ -]+", decoded)
                or urllib.parse.quote(decoded).lower() != name.lower()
                or decoded in seen
                or any(p in ("", ".", "..") for p in decoded.split("/"))
                or urllib.parse.urljoin(base, name) != base + name
            ):
                raise ValueError("study path differs")
            seen.add(decoded)
            size = acq.integer(file["size_bytes"], 500_000_000)
            if size < 1:
                raise ValueError("missing file size")
            if used + size > BUDGET:
                batches.append(batch)
                batch = []
                used = 0
            batch.append(
                StudyFile(accession, name, base + name, size, acq.sha256(file["provider_sha256"]))
            )
            used += size
            total += size
        batches.append(batch)
        if (len(seen), total) != STUDIES[accession]:
            raise ValueError("study membership changed")
    return batches


def markers(data: bytes) -> dict[str, int]:
    """Count administrative indicators only. Absence is not disclosure clearance."""
    return {
        "email_markers": len(re.findall(rb"@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", data)),
        "local_paths": len(
            re.findall(
                rb"(?i)[a-z]:[\\/](?:users|documents and settings)[\\/]|file:/+|/(?:Users|home)/",
                data,
            )
        ),
        "notice_markers": len(
            re.findall(
                rb"(?i)copyright|licen[cs]e|rights reserved|reproduced|permission|attribution|redistribut|creative ?commons|\xc2\xa9",
                data,
            )
        ),
        "restricted_markers": len(
            re.findall(
                rb"(?i)confidential|do\s+not\s+distribute|not for (?:reuse|distribution)|"
                rb"prohibited|no redistribution|restricted to|research use only|all rights reserved",
                data,
            )
        ),
    }


def inspect_document(path: Path, kind: str) -> Record:
    """Screen the four publisher documents and the two deposited workbooks without extraction."""
    result: Record = {
        "container": kind,
        "embedded_media": 0,
        "external_relationships": 0,
        "comment_parts": 0,
        "hidden_sheets": 0,
        **markers(b""),
    }
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        if (
            not 0 < len(members) <= 1024
            or len({i.filename.casefold() for i in members}) != len(members)
            or sum(i.file_size for i in members) > 128 * acq.CHUNK
        ):
            raise ValueError("document directory outside bounds")
        required = "word/document.xml" if kind == ".docx" else "xl/workbook.xml"
        if not {"[Content_Types].xml", required} <= set(archive.namelist()):
            raise ValueError("unrecognized document")
        for item in members:
            key = item.filename.lower()
            if (
                item.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
                or item.flag_bits & 1
                or item.orig_filename != item.filename
                or item.file_size > 64 * acq.CHUNK
                or stat.S_ISLNK(item.external_attr >> 16)
                or key.startswith("/")
                or ".." in PurePosixPath(key).parts
                or "\\" in key
                or "vbaproject" in key
                or "/embeddings/" in key
                or "/activex/" in key
            ):
                raise ValueError("unsupported embedded material")
            if "/media/" in key:
                result["embedded_media"] += 1
            data = archive.read(item)
            if key.endswith((".xml", ".rels")):
                result["external_relationships"] += len(
                    re.findall(rb"""(?i)TargetMode\s*=\s*["']External["']""", data)
                )
                result["comment_parts"] += int("comments" in PurePosixPath(key).name)
                if key == "xl/workbook.xml":
                    result["hidden_sheets"] += len(
                        re.findall(rb"""(?i)state\s*=\s*["'](?:very)?hidden["']""", data)
                    )
                # Also screen visible runs joined across tags. Keep attribute indicators
                # and never retain the text or treat a zero count as a rights decision.
                joined = markers(re.sub(rb"<[^<>]{1,4096}>", b"", data))
                for label, count in markers(data).items():
                    result[label] += max(count, joined[label])
    result["members"] = len(members)
    return result


def prior_rows(prior: Record, packet: Record, batch: int, group: list[StudyFile]) -> list[Record]:
    """Use individual matches even when other files caused the original job to fail."""
    if packet["batch"] != batch or packet["files"] != len(group):
        raise ValueError("prior batch differs")
    if packet["status"] == "missing_receipt":
        if (
            "receipt" in packet
            or packet["verified_files"]
            or packet["bytes_verified"]
            or batch == 0
        ):
            raise ValueError("invalid missing receipt")
        return []
    report = packet["receipt"]
    payload = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    rows: list[Record] = report["attempts"]
    verified = [r for r in rows if r["status"] == "verified"]
    if (
        packet["member_sha256"] != {"study-receipt.json": acq.digest(payload)}
        or any(
            report[k] != prior[k]
            for k in ("source_revision", "index_sha256", "article_sha256", "run_id", "run_attempt")
        )
        or any(report.get(k) is not False for k in PROHIBITED_FLAGS)
        or report["batch"] != batch
        or report["batch_count"] != len(prior["batches"])
        or report["source_id"] != group[0].accession
        or packet["status"] != report["status"]
        or report["status"] != ("verified" if len(verified) == len(group) else "incomplete")
        or packet["verified_files"] != len(verified)
        or packet["bytes_verified"] != sum(row["size_bytes"] for row in verified)
        or len(rows) != len(group)
    ):
        raise ValueError("prior receipt differs")
    return rows


def recovery(groups: list[list[StudyFile]]) -> list[StudyFile]:
    """One fixed job per gap or flagged document. No arbitrary selector or extra URL."""
    prior = acq.record(ROOT / PRIOR, expected_digest=PRIOR_DIGEST)
    if (
        prior["run_id"] != 51887104092
        or prior["run_attempt"] != 1
        or prior["source_revision"] != "290f54f404053a135d9261a4c94718355e71bb87"
        or prior["index_sha256"] != INDEX_DIGEST
        or prior["article_sha256"] != ARTICLE_DIGEST
        or any(prior[k] is not False for k in PROHIBITED_FLAGS)
        or prior["transfer_credit"] != 0
    ):
        raise ValueError("prior scope differs")
    retry: list[StudyFile] = []
    verified = review = failed = missing = total = 0
    for batch, (group, packet) in enumerate(zip(groups, prior["batches"], strict=True)):
        rows = prior_rows(prior, packet, batch, group)
        if not rows:
            missing += len(group)
            retry.extend(group)
            continue
        for item, r in zip(group, rows, strict=True):
            if r["locator_sha256"] != acq.digest(item.url.encode()):
                raise ValueError("prior file differs")
            if r["status"] == "failed":
                if item.expected_sha256 is None or set(r) != {
                    "locator_sha256",
                    "status",
                    "failure_type",
                }:
                    raise ValueError("invalid failure record")
                failed += 1
                retry.append(item)
                continue
            sha = acq.sha256(r["sha256"])
            if (
                r["status"] != "verified"
                or r["independent_hash_match"] is not True
                or r["size_bytes"] != item.expected_bytes
                or item.expected_sha256 not in (None, sha)
            ):
                raise ValueError("invalid prior measurement")
            total += r["size_bytes"]
            verified += 1
            kind = Path(item.name).suffix.lower()
            # The first pass has no contact-column, external-target or ZIP directory counts.
            if kind in DOCUMENTS:
                review += 1
                retry.append(replace(item, previous_sha256=sha))
    if (verified, total, review, failed, missing) != (
        prior["verified_count"],
        prior["verified_bytes"],
        prior["additional_review_count"],
        prior["failed_count"],
        prior["missing_file_count"],
    ):
        raise ValueError("prior totals differ")
    return retry


def directory_indicators(path: Path) -> Record:
    """Count names in small regular ZIP directories without opening any member."""
    unsupported = {"contents_reviewed": False, "directory_supported": False}
    size = path.stat().st_size
    if size < 22:
        return unsupported
    with path.open("rb") as fh:
        fh.seek(-22, 2)
        footer = fh.read(22)
    # Only a single bounded ZIP32 directory with no file comment.
    count = int.from_bytes(footer[10:12], "little")
    length = int.from_bytes(footer[12:16], "little")
    start = int.from_bytes(footer[16:20], "little")
    if (
        not footer.startswith(b"PK\x05\x06\x00\x00\x00\x00")
        or footer[-2:] != b"\x00\x00"
        or footer[8:10] != footer[10:12]
        or not 0 < count <= 4096
        or not 46 * count <= length <= 4 * acq.CHUNK
        or start + length + 22 != size
    ):
        return unsupported
    try:
        with zipfile.ZipFile(path) as archive:
            items = archive.infolist()
    except (zipfile.BadZipFile, UnicodeError, NotImplementedError):
        return unsupported
    if len(items) != count or len({i.filename for i in items}) != count:
        return unsupported
    names = [i.filename for i in items]
    return {
        "contents_reviewed": False,
        "directory_supported": True,
        "members": len(items),
        "encrypted_members": sum(bool(i.flag_bits & 1) for i in items),
        "unsafe_paths": sum(
            bool(
                stat.S_ISLNK(i.external_attr >> 16)
                or i.orig_filename != i.filename
                or i.filename.startswith("/")
                or "\\" in i.filename
                or re.match(r"[a-zA-Z]:", i.filename)
                or ".." in PurePosixPath(i.filename).parts
            )
            for i in items
        ),
        "notice_names": sum(pmc.notice_candidate(name) for name in names),
        "nested_archives": sum(
            name.lower().endswith((".zip", ".7z", ".rar", ".tar", ".gz")) for name in names
        ),
        "names_with_email_markers": sum(bool(markers(n.encode())["email_markers"]) for n in names),
    }


CONTACT_FIELD = (
    r"(?:e-?mail|first\s+name|last\s+name|mid\s+initials|phone|fax|address|affiliation|orcid)"
)
ISA_PERSON = re.compile(rf"(?:study|investigation)\s+person\s+{CONTACT_FIELD}", re.IGNORECASE)


def isa_value_counts(path: Path) -> Record:
    """Count first-column ISA person rows independently of the strict contact screen."""
    pmc.require(
        0 < path.stat().st_size <= CONTACT_LIMITS["maximum_object_bytes"],
        "investigation size outside diagnostic limits",
    )
    rows = missing = blank = populated = 0
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.reader(handle, delimiter="\t", strict=True):
                rows += 1
                if any("\0" in field for field in row):
                    reason = "nul_character"
                    break
                if not row or not ISA_PERSON.fullmatch(row[0].strip()):
                    continue
                if len(row) == 1:
                    missing += 1
                elif any(field.strip() for field in row[1:]):
                    populated += 1
                else:
                    blank += 1
            else:
                reason = "eof"
    except csv.Error:
        reason = "csv_parse_error"
    except UnicodeDecodeError:
        reason = "unicode_decode_error"
    return {
        "rows_seen": rows,
        "missing_cell_rows": missing,
        "blank_value_rows": blank,
        "populated_rows": populated,
        "scan_reached_eof": reason == "eof",
        "reason": reason,
    }


def document_review(path: Path, kind: str, *, diagnostics: bool = False) -> Record:
    """Additional counts after digest and ordinary document checks. Never emit values."""
    if diagnostics and kind != ".txt":
        raise ValueError("investigation diagnostics require a text record")
    if kind == ".zip":
        return directory_indicators(path)
    if kind in {".csv", ".tsv", ".txt"} and path.stat().st_size <= 32 * acq.CHUNK:
        labels = filled = 0
        # ISA investigation fields are row-oriented. Assays and sample files
        # can carry a contact column, including a performer without an email.
        columns: set[int] | None = None
        populated: set[int] = set()
        has_data_row = False
        header_width = 0
        row_labels: set[str] = set()
        shape: Record = {
            "rows_seen": 0,
            "blank_rows": 0,
            "nonempty_rows": 0,
            "first_nonempty_width": None,
            "last_nonempty_width": None,
            "minimum_nonempty_width": None,
            "maximum_nonempty_width": 0,
            "data_rows_seen": 0,
        }

        def finish(value: Record, reason: str, *, reached_eof: bool = False) -> Record:
            if diagnostics:
                value["contact_diagnostics"] = {
                    **shape,
                    "reason": reason,
                    "scan_reached_eof": reached_eof,
                    "counts_cover_consumed_rows_only": True,
                    "isa_label_rows": labels,
                    "distinct_isa_labels": len(row_labels),
                    "isa_rows_with_values": filled,
                    "contact_header_fields": len(columns or ()),
                    "field_scope": "investigation_metadata_contact_roles",
                    "raw_values_emitted": False,
                    "raw_labels_emitted": False,
                    "participant_information_assessed": False,
                    "notice_terms_reviewed": False,
                    "disclosure_approved": False,
                }
            return value

        role = re.compile(
            r"(?:comment\[\s*)?(?:performer|operator|contact(?:\s+name)?|"
            r"(?:(?:study|investigation)\s+)?coordinator(?:\s+name)?|"
            rf"{ISA_PERSON.pattern}|(?:(?:person|contact)\s+)?{CONTACT_FIELD})\s*\]?",
            re.IGNORECASE,
        )
        try:
            with path.open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.reader(
                    handle, delimiter="," if kind == ".csv" else "\t", strict=True
                ):
                    shape["rows_seen"] += 1
                    if not any(cell.strip() for cell in row):
                        shape["blank_rows"] += 1
                        continue
                    shape["nonempty_rows"] += 1
                    width = len(row)
                    shape["last_nonempty_width"] = width
                    if shape["first_nonempty_width"] is None:
                        shape["first_nonempty_width"] = width
                        shape["minimum_nonempty_width"] = width
                    shape["minimum_nonempty_width"] = min(shape["minimum_nonempty_width"], width)
                    shape["maximum_nonempty_width"] = max(shape["maximum_nonempty_width"], width)
                    if any("\0" in v for v in row):
                        return finish({"contact_review_incomplete": 1}, "nul_character")
                    fields = {i for i, field in enumerate(row) if role.fullmatch(field.strip())}
                    if ISA_PERSON.fullmatch(row[0].strip()):
                        if len(row) < 2:
                            return finish(
                                {"contact_review_incomplete": 1}, "isa_label_without_value_cell"
                            )
                        row_labels.add(
                            " ".join(row[0].casefold().split()).replace("e-mail", "email")
                        )
                        labels += 1
                        filled += int(any(cell.strip() for cell in row[1:]))
                        fields.discard(0)
                    if columns is None:
                        columns = fields
                        header_width = len(row)
                    elif fields or (columns and len(row) != header_width):
                        # A second header or a shifted column makes field positions uncertain.
                        return finish(
                            {"contact_review_incomplete": 1},
                            "later_contact_heading" if fields else "contact_column_width_changed",
                        )
                    else:
                        has_data_row = True
                        shape["data_rows_seen"] += 1
                        populated.update(i for i in columns if row[i].strip())
        except csv.Error:
            return finish({"contact_review_incomplete": 1}, "csv_parse_error")
        except UnicodeError:
            return finish({"contact_review_incomplete": 1}, "unicode_decode_error")
        if columns is None or (columns and not has_data_row):
            return finish(
                {"contact_review_incomplete": 1},
                "no_nonempty_rows" if columns is None else "contact_header_without_data",
                reached_eof=True,
            )
        # One distinct ISA label could be a repeated header after a preamble.
        if labels and (len(row_labels) < 2 or columns):
            return finish(
                {"contact_review_incomplete": 1},
                "insufficient_distinct_isa_labels"
                if len(row_labels) < 2
                else "mixed_isa_and_contact_columns",
                reached_eof=True,
            )
        return finish(
            {
                "contact_fields": labels + len(columns),
                "contact_fields_with_values": filled + len(populated),
            },
            "complete_contact_structure",
            reached_eof=True,
        )
    if kind not in {".xlsx", ".docx"}:
        raise ValueError("unexpected document")
    files = homes = external = web = local = media = 0
    with zipfile.ZipFile(path) as document:
        for item in document.infolist():
            name = item.filename.lower()
            if "/media/" in name:
                media += 1
            if not name.endswith((".xml", ".rels")):
                continue
            data = document.read(item)
            files += int(bool(re.search(rb"(?i)file:/+", data)))
            homes += int(
                bool(
                    re.search(
                        rb"(?i)[a-z]:[\\/](?:users|documents and settings)[\\/]|/(?:home|users)/",
                        data,
                    )
                )
            )
            if name.endswith(".rels"):
                for tag in re.findall(rb"<[^<>]{1,16384}>", data):
                    if re.search(rb"""(?i)\bTargetMode\s*=\s*["']External["']""", tag):
                        external += 1
                        target = re.search(rb"""(?i)\bTarget\s*=\s*["']([^"']*)["']""", tag)
                        if target:
                            link = target[1].strip().lower()
                            local += int(link.startswith(b"file:"))
                            web += int(link.startswith((b"https://", b"http://")))
    return {
        "external_file_links": local,
        "external_web_links": web,
        "other_external_links": external - local - web,
        "parts_with_home_markers": homes,
        "parts_with_file_uri": files,
        "media_not_reviewed": media,
    }


def measure(
    source: StudyFile,
    batch: acq.Batch,
    path: Path,
    *,
    observations: list[Record] | None = None,
    trace_transfer: bool = False,
) -> Record:
    if shutil.disk_usage(path.parent).free < (source.expected_bytes or 0) + RESERVE:
        raise ValueError("insufficient temporary space")
    if trace_transfer:
        acq.download(source, path, batch, observations=observations, trace_transfer=True)
    elif observations is None:
        acq.download(source, path, batch)
    else:
        acq.download(source, path, batch, observations=observations)
    if path.stat().st_size != source.expected_bytes:
        raise StudySizeMismatch("incomplete response")
    with path.open("rb") as fh:
        sha = hashlib.file_digest(fh, "sha256").hexdigest()
    if source.previous_sha256 is not None and sha != source.previous_sha256:
        raise StudyDigestMismatch("prior SHA-256 mismatch")
    if source.expected_sha256 is not None:
        if sha != source.expected_sha256:
            raise StudyDigestMismatch("provider SHA-256 mismatch")
    else:
        with path.open("rb") as fh:
            md5 = hashlib.file_digest(fh, lambda: hashlib.md5(usedforsecurity=False)).hexdigest()
            if md5 != source.publisher_md5:
                raise StudyDigestMismatch("publisher MD5 mismatch")
    kind = Path(source.name).suffix.lower()
    entry: Record = {
        "size_bytes": source.expected_bytes,
        "sha256": sha,
        "independent_hash_match": True,
    }
    if kind in (".xlsx", ".docx"):
        entry["screen"] = inspect_document(path, kind)
    elif kind in (".csv", ".txt", ".tsv") and path.stat().st_size <= 32 * acq.CHUNK:
        entry["screen"] = {"container": "text", **markers(path.read_bytes())}
    else:
        entry["screen"] = {"container": "opaque", "contents_reviewed": False}
    return entry


def check(sources: list[StudyFile], folder: Path, receipt: Record) -> bool:
    batch = acq.Batch(
        "public-study-check",
        "fixed-version",
        INDEX,
        INDEX_DIGEST,
        ARTICLE_DIGEST,
        tuple(sources),
        RETRY_LIMITS if "prior_sha256" in receipt else LIMITS,
    )
    attempts: list[Record] = []
    receipt["attempts"] = attempts
    for source in sources:
        row: Record = {"locator_sha256": acq.digest(source.url.encode()), "status": "failed"}
        path = folder / "temporary-object"
        try:
            result = measure(source, batch, path)
            if receipt.get("document_review") is True:
                result["administrative"] = document_review(path, Path(source.name).suffix.lower())
            row.update(result)
            row["status"] = "verified"
        except (
            ValueError,
            OSError,
            EOFError,
            http.client.HTTPException,
            zipfile.BadZipFile,
            zlib.error,
            RuntimeError,
        ) as exc:
            row["failure_type"] = type(exc).__name__
        finally:
            path.unlink(missing_ok=True)
        attempts.append(row)
    return bool(attempts) and all(item["status"] == "verified" for item in attempts)


def zip_member_contract() -> tuple[Record, list[StudyFile]]:
    contract = acq.record(ROOT / ZIP_CONTRACT, expected_digest=ZIP_CONTRACT_SHA256)
    pmc.require(
        contract["qualification_id"] == ZIP_QUALIFICATION_ID
        and contract["source_id"] == "MTBLS9306"
        and contract["provider_revision"] == 2
        and contract["limits"] == ZIP_LIMITS,
        "fixed ZIP comparison contract differs",
    )
    recovery = acq.record(ROOT / ZIP_RECOVERY, expected_digest=ZIP_RECOVERY_SHA256)
    pmc.require(
        recovery
        == {
            "schema_version": 1,
            "archive_indices": [0, 1],
            "source_contract_sha256": ZIP_CONTRACT_SHA256,
            "study_checks_sha256": ZIP_EVIDENCE_SHA256,
            "limits": ZIP_RECOVERY_LIMITS,
            "default_enabled": False,
        },
        "fixed ZIP recovery policy differs",
    )
    acq.record(ROOT / ZIP_EVIDENCE, expected_digest=ZIP_EVIDENCE_SHA256)
    window = acq.record(ROOT / ZIP_WINDOW, expected_digest=ZIP_WINDOW_SHA256)
    pmc.require(
        window
        == {
            "schema_version": 2,
            "archive_indices": list(ZIP_WINDOW_INDICES),
            "single_selection_only": True,
            "previous_policy_sha256": ZIP_RECOVERY_SHA256,
            "receipt_summary_sha256": ZIP_RECEIPTS_SHA256,
            "limits": ZIP_WINDOW_LIMITS,
            "default_enabled": False,
        },
        "fixed ZIP transfer window differs",
    )
    acq.record(ROOT / ZIP_RECEIPTS, expected_digest=ZIP_RECEIPTS_SHA256)
    documents: dict[str, Record] = {
        binding["path"]: acq.record(ROOT / binding["path"], expected_digest=binding["sha256"])
        for binding in contract["upstream_bindings"]
    }
    files: list[StudyFile] = [
        source for group in plan() for source in group if source.accession == "MTBLS9306"
    ]
    source_by_locator: dict[str, StudyFile] = {
        acq.digest(source.url.encode()): source for source in files
    }
    measured: dict[str, Record] = {
        row["locator_sha256"]: row for row in documents[ZIP_MEASUREMENTS]["files"]
    }
    approved: dict[str, Record] = {}
    for name in contract["raw_review_paths"]:
        review = documents[name]
        pmc.require(
            review["source_id"] == "MTBLS9306"
            and review["provider_revision"] == 2
            and review["status"]["source_review_complete"] is True
            and review["rights"]["declared_terms"] == "EMBL-EBI Terms of Use"
            and review["rights"]["cc0"] is False
            and review["disclosure"]["classification"] == "public_nonhuman_mouse_study_originals",
            "fixed RAW source review differs",
        )
        for row in review["files"]:
            locator = row["locator_sha256"]
            pmc.require(locator not in approved, "RAW source review repeats a locator")
            approved[locator] = row
    raw_files = [source for source in files if Path(source.name).suffix.lower() == ".raw"]
    pairs: dict[tuple[int, str], list[str]] = {}
    for source in raw_files:
        locator = acq.digest(source.url.encode())
        size = acq.integer(source.expected_bytes, ZIP_LIMITS["max_member_bytes"])
        checksum = acq.sha256(source.expected_sha256)
        review, observation = approved[locator], measured[locator]
        pmc.require(
            review["source_url"] == source.url
            and review["decision"] == "approved_for_unchanged_public_preservation"
            and review["size_bytes"] == observation["size_bytes"] == size
            and review["native_algorithm"] == "SHA-256"
            and review["native_checksum"] == review["observed_sha256"] == checksum
            and observation["sha256"] == checksum
            and review["actual_receipt"] == observation["receipt"]
            and review["observed_screen"] == {"container": "opaque", "contents_reviewed": False},
            "RAW identity or actual receipt differs",
        )
        pairs.setdefault((size, checksum), []).append(locator)
    projection: list[Record] = [
        {"size_bytes": size, "sha256": checksum, "locator_sha256s": sorted(locators)}
        for (size, checksum), locators in pairs.items()
    ]
    projection.sort(key=lambda row: (row["sha256"], row["size_bytes"]))
    pmc.require(
        len(approved) == len(raw_files) == contract["raw_locator_count"] == 60
        and len(pairs) == contract["raw_distinct_size_hash_pairs"] == 54
        and projection == contract["raw_pairs"]
        and sum(row["size_bytes"] for row in approved.values()) == contract["raw_total_bytes"],
        "complete RAW comparison identity differs",
    )
    pmc.require(
        [row["index"] for row in contract["archives"]] == [0, 1],
        "fixed ZIP selection differs",
    )
    selected: list[StudyFile] = []
    for pin in contract["archives"]:
        source = source_by_locator[pin["locator_sha256"]]
        observation = measured[pin["locator_sha256"]]
        pmc.require(
            Path(source.name).suffix.lower() == ".zip"
            and 0 < pin["size_bytes"] <= ZIP_LIMITS["max_archive_bytes"]
            and source.expected_bytes == observation["size_bytes"] == pin["size_bytes"]
            and source.expected_sha256 == observation["sha256"] == pin["sha256"]
            and observation["receipt"] == pin["actual_prior_receipt"]
            and observation.get("previous_receipt") == pin["previous_receipt"]
            and observation["screen"] == pin["prior_screen"]
            and observation["administrative"] == pin["prior_directory_review"],
            "fixed ZIP original or prior receipt differs",
        )
        selected.append(replace(source, previous_sha256=pin["sha256"]))
    return contract, selected


def inspect_zip_member_identity(path: Path, contract: Record, pin: Record, result: Record) -> bool:
    result.update(
        status="incomplete",
        member_inventory_complete=False,
        all_regular_members_match=False,
        members=[],
        member_bytes_processed=0,
        contents_reviewed=False,
        disclosure_approved=False,
        publication=False,
        scientific_admission=False,
    )
    directory = directory_indicators(path)
    result["directory"] = directory
    pmc.require(
        directory == pin["prior_directory_review"]
        and directory.get("directory_supported") is True
        and directory["members"] == pin["expected_directory_entries"]
        and directory["members"] <= ZIP_LIMITS["max_directory_entries"]
        and all(
            directory[key] == 0 for key in ("encrypted_members", "unsafe_paths", "nested_archives")
        ),
        "fixed ZIP directory differs",
    )
    identities: dict[tuple[int, str], list[str]] = {
        (row["size_bytes"], row["sha256"]): row["locator_sha256s"] for row in contract["raw_pairs"]
    }
    members: list[Record] = result["members"]
    uncompressed_limit = ZIP_LIMITS["max_uncompressed_bytes"]
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        pmc.require(
            sum(item.file_size for item in entries) <= uncompressed_limit,
            "ZIP member byte budget differs",
        )
        result["archive_comment_bytes"] = len(archive.comment)
        result["member_comment_bytes"] = sum(len(item.comment) for item in entries)
        result["member_extra_field_bytes"] = sum(len(item.extra) for item in entries)
        result["container_comments_reviewed"] = False
        for index, item in enumerate(entries):
            row: Record = {
                "index": index,
                "name_sha256": acq.digest(item.filename.encode("utf-8")),
                "type": "directory" if item.is_dir() else "file",
                "declared_size_bytes": item.file_size,
                "observed_size_bytes": 0,
                "observed_sha256": None,
                "comment_bytes": len(item.comment),
                "extra_field_bytes": len(item.extra),
                "matched_raw_locator_sha256s": [],
                "status": "incomplete",
            }
            members.append(row)
            if item.is_dir():
                pmc.require(item.file_size == 0, "ZIP directory has content")
                row["status"] = "directory"
                continue
            pmc.require(
                item.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
                and 0 < item.file_size <= ZIP_LIMITS["max_member_bytes"],
                "ZIP member size or compression is outside the fixed comparison",
            )
            digest = hashlib.sha256()
            with archive.open(item) as stream:
                while chunk := stream.read(acq.CHUNK):
                    row["observed_size_bytes"] += len(chunk)
                    result["member_bytes_processed"] += len(chunk)
                    pmc.require(
                        row["observed_size_bytes"] <= item.file_size
                        and row["observed_size_bytes"] <= ZIP_LIMITS["max_member_bytes"]
                        and result["member_bytes_processed"] <= uncompressed_limit,
                        "ZIP member stream exceeded its declared bound",
                    )
                    digest.update(chunk)
            pmc.require(row["observed_size_bytes"] == item.file_size, "ZIP member is incomplete")
            row["observed_sha256"] = digest.hexdigest()
            row["matched_raw_locator_sha256s"] = identities.get(
                (row["observed_size_bytes"], row["observed_sha256"]), []
            )
            row["status"] = "matched" if row["matched_raw_locator_sha256s"] else "unmatched"
    result["regular_file_count"] = sum(row["type"] == "file" for row in members)
    result["directory_count"] = sum(row["type"] == "directory" for row in members)
    result["matched_file_count"] = sum(row["status"] == "matched" for row in members)
    result["unmatched_file_count"] = sum(row["status"] == "unmatched" for row in members)
    result["member_inventory_complete"] = len(members) == pin["expected_directory_entries"]
    matched = (
        result["member_inventory_complete"]
        and result["regular_file_count"] > 0
        and result["matched_file_count"] == result["regular_file_count"]
    )
    result["all_regular_members_match"] = matched
    result["status"] = "members_matched" if matched else "unmatched_members"
    return bool(matched)


class ZipMemberDeadline(RuntimeError):
    """The fixed download and member-processing wall budget expired."""


def zip_member_timeout(_signum: int, _frame: object) -> None:
    raise ZipMemberDeadline("fixed ZIP member deadline exceeded")


def zip_member_main(args: argparse.Namespace) -> int:
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    try:
        output = pmc.receipt_path(args.receipt)
    except (OSError, ValueError):
        return 1
    archive_index = int(args.batch[1])
    # The workflow also accepts "all". Keep that parallel route on the earlier budget.
    single = os.environ.get("ZIP_MEMBERS") == str(archive_index)
    extended = single and archive_index in ZIP_WINDOW_INDICES
    limits = ZIP_WINDOW_LIMITS if extended else ZIP_RECOVERY_LIMITS
    report: Record = {
        "schema_version": 1,
        "qualification_id": ZIP_QUALIFICATION_ID,
        "source_revision": args.source_revision,
        "run_id": int(run_id) if re.fullmatch(r"[1-9][0-9]*", run_id) else None,
        "run_attempt": int(run_attempt) if re.fullmatch(r"[1-9][0-9]*", run_attempt) else None,
        "source_id": "MTBLS9306",
        "batch": args.batch,
        "archive_index": archive_index,
        "contract_sha256": ZIP_CONTRACT_SHA256,
        "recovery_policy_sha256": ZIP_RECOVERY_SHA256,
        "transfer_window_sha256": ZIP_WINDOW_SHA256,
        "single_archive_window": extended,
        "effective_limits": limits,
        "source_before_validated": False,
        "source_after_validated": False,
        "source_bindings": {},
        "status": "incomplete",
        "archive_bytes_verified": False,
        "member_observation": None,
        "transfer_attempts": [],
        "file_bytes_at_cleanup": 0,
        "transferred_bytes": 0,
        "payloads_downloaded": False,
        "temporary_originals_cleanup_complete": True,
        "raw_retained": False,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "complete_dataset_backup": False,
    }
    work: Path | None = None
    target: Path | None = None
    previous_handler: Any = None
    matched = False
    started = time.monotonic()
    try:
        pmc.require_source(ROOT, args.source_revision)
        report["source_before_validated"] = True
        contract, sources = zip_member_contract()
        names: list[str] = sorted(
            {
                "scripts/bronze_study_check.py",
                "scripts/tests/test_bronze_study_check.py",
                "scripts/acquisition_batch.py",
                "scripts/pmc_supplement_members.py",
                "tools/hf-release/pyproject.toml",
                "tools/hf-release/uv.lock",
                pmc.WORKFLOW_PATH,
                ZIP_CONTRACT,
                ZIP_RECOVERY,
                ZIP_EVIDENCE,
                ZIP_WINDOW,
                ZIP_RECEIPTS,
                ARTICLE,
                *(row["path"] for row in contract["upstream_bindings"]),
            }
        )
        subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", *names],
            cwd=ROOT,
            check=True,
            capture_output=True,
            timeout=30,
        )
        report["source_bindings"] = {
            name: acq.digest(acq.local_path(ROOT, name).read_bytes()) for name in names
        }
        report["source_tree"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True, timeout=30
        ).strip()
        pin = contract["archives"][archive_index]
        source = sources[archive_index]
        report["archive"] = pin
        report["comparison_raw_locators"] = contract["raw_locator_count"]
        report["comparison_distinct_payloads"] = contract["raw_distinct_size_hash_pairs"]
        pmc.require(
            signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0),
            "existing timer is active",
        )
        work = Path(tempfile.mkdtemp(prefix="mtbls9306-zip-", dir=output.parent))
        target = work / "temporary-object"
        previous_handler = signal.signal(signal.SIGALRM, zip_member_timeout)
        signal.setitimer(signal.ITIMER_REAL, limits["total_wall_seconds"])
        batch = acq.Batch(
            "public-study-check",
            "fixed-version",
            INDEX,
            INDEX_DIGEST,
            ARTICLE_DIGEST,
            (source,),
            {key: limits[key] for key in ("timeout_seconds", "retries")},
        )
        report["archive_observation"] = measure(
            source, batch, target, observations=report["transfer_attempts"], trace_transfer=True
        )
        report["archive_bytes_verified"] = True
        members: Record = {}
        report["member_observation"] = members
        matched = inspect_zip_member_identity(target, contract, pin, members)
    except Exception as error:
        report["failure_type"] = type(error).__name__
        if isinstance(error, acq.ExactTransferError):
            report["budget_reason"] = error.error_code
    finally:
        if previous_handler is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_handler)
        if target is not None:
            try:
                report["file_bytes_at_cleanup"] = target.stat().st_size if target.exists() else 0
                target.unlink(missing_ok=True)
            except OSError:
                report["temporary_originals_cleanup_complete"] = False
                report["cleanup_failed"] = True
        if work is not None:
            try:
                shutil.rmtree(work)
            except OSError:
                report["temporary_originals_cleanup_complete"] = False
                report["cleanup_failed"] = True
            report["raw_retained"] = work.exists() or work.is_symlink()
            if report["raw_retained"]:
                report["temporary_originals_cleanup_complete"] = False
        report["transferred_bytes"] = sum(
            row["received_bytes"] for row in report["transfer_attempts"]
        )
        report["payloads_downloaded"] = report["transferred_bytes"] > 0
        report["elapsed_milliseconds"] = max(0, int((time.monotonic() - started) * 1000))
    if report["source_before_validated"]:
        try:
            pmc.require_source(ROOT, args.source_revision)
            report["source_after_validated"] = True
        except Exception as error:
            report["failure_type"] = type(error).__name__
    complete = (
        matched
        and report["source_before_validated"]
        and report["source_after_validated"]
        and report["temporary_originals_cleanup_complete"]
        and not report["raw_retained"]
        and "failure_type" not in report
    )
    report["status"] = "members_matched" if complete else "incomplete"
    try:
        pmc.write_receipt(output, report)
    except (OSError, ValueError):
        return 1
    return int(not complete)


def article_contract() -> Record:
    """Join the fixed four-article contract to retained listings and nonhuman scope."""
    contract = acq.record(ROOT / ARTICLE_CONTRACT, expected_digest=ARTICLE_CONTRACT_SHA256)
    pmc.require(
        contract["qualification_id"] == ARTICLE_QUALIFICATION_ID
        and contract["limits"] == ARTICLE_LIMITS
        and contract["totals"]
        == {"groups": 4, "originals": 34, "declared_original_bytes": 12037762}
        and [row["index"] for row in contract["groups"]] == list(range(4)),
        "fixed article contract differs",
    )
    binding = contract["source_listing"]
    listing = acq.record(ROOT / binding["path"], expected_digest=binding["sha256"])
    catalogue = acq.record(
        ROOT / ARTICLE_CATALOGUE, expected_digest=listing["source_catalogue_sha256"]
    )
    ids = ["PXD021060", "PXD056368", "PXD066016", "PMC13480627"]
    pmc.require([row["source_id"] for row in contract["groups"]] == ids, "article set differs")
    for group in contract["groups"]:
        previous = [row for row in listing["records"] if row["source_id"] == group["source_id"]]
        registered = [row for row in catalogue["records"] if row["source_id"] == group["source_id"]]
        pmc.require(len(previous) == len(registered) == 1, "article source is ambiguous")
        prior, source = previous[0], registered[0]
        version = group["pmcid"] + ".1"
        pmc.require(
            source["human_clinical_source"] is False
            and source["analysis_admitted"] is False
            and source["pmcid"] == group["pmcid"]
            and source["doi"] == group["doi"]
            and prior["previously_qualified"] == 0
            and prior["article_version"] == group["version"] == version
            and prior["doi"] == group["doi"]
            and prior["article_licence"] == group["license_code"] == "CC BY"
            and prior["article_metadata_url"] == group["metadata_url"]
            and group["metadata_url"] == ARTICLE_ORIGIN + version + "/" + version + ".json"
            and prior["article_metadata_sha256"] == group["metadata_sha256"]
            and prior["public_listing"] == group["historical_listing_url"]
            and prior["listing_response_sha256"] == group["historical_listing_sha256"]
            and group["listing_url"]
            == ARTICLE_ORIGIN + "?list-type=2&prefix=" + version + "/&max-keys=500"
            and prior["media_count"] == group["media_count"]
            and prior["image_files_excluded"] == group["image_count"]
            and prior["non_image_media"] == group["original_count"]
            and prior["unqualified_media_count"] == group["original_count"]
            and prior["md5_declared"] == group["original_count"]
            and prior["declared_bytes"] == group["original_bytes"]
            and prior["extensions"] == group["extensions"]
            and all(group[key] is False for key in PROHIBITED_FLAGS[1:]),
            "retained article selection differs",
        )
    return contract


def article_key(value: str, version: str) -> str:
    pmc.require(
        0 < len(value) <= 2048
        and value.startswith(version + "/")
        and all(part not in ("", ".", "..") for part in value.split("/"))
        and "\\" not in value
        and not any(ord(char) < 32 or ord(char) == 127 for char in value),
        "article object key differs",
    )
    return value


def article_declaration(value: object, version: str) -> tuple[str, str, str]:
    """Only the documented same-key HTTPS mapping and explicit md5 query."""
    pmc.require(isinstance(value, str), "article URL is not text")
    text = cast(str, value)
    pmc.require(
        0 < len(text) <= 4096 and not any(ord(char) < 32 for char in text),
        "article URL is outside bounds",
    )
    parsed = urllib.parse.urlsplit(text)
    pmc.require(
        (parsed.scheme, parsed.netloc)
        in {("s3", ARTICLE_BUCKET), ("https", ARTICLE_BUCKET + ".s3.amazonaws.com")}
        and parsed.path.startswith("/")
        and not parsed.fragment,
        "article bucket or scheme differs",
    )
    key = article_key(urllib.parse.unquote(parsed.path[1:], errors="strict"), version)
    pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
    pmc.require(
        len(pairs) == 1
        and pairs[0][0] == "md5"
        and re.fullmatch(r"[0-9a-fA-F]{32}", pairs[0][1]) is not None,
        "explicit provider MD5 is missing",
    )
    return key, ARTICLE_ORIGIN + urllib.parse.quote(key, safe="/"), pairs[0][1].lower()


def article_listing(raw: bytes, group: Record) -> dict[str, Record]:
    pmc.require(
        0 < len(raw) <= ARTICLE_LIMITS["max_listing_bytes"]
        and b"<!DOCTYPE" not in raw.upper()
        and b"<!ENTITY" not in raw.upper(),
        "article listing is outside bounds",
    )
    root = ET.fromstring(raw)
    ns = "{http://s3.amazonaws.com/doc/2006-03-01/}"
    pmc.require(root.tag == ns + "ListBucketResult", "article listing schema differs")

    def one(parent: ET.Element, name: str) -> str:
        values = parent.findall(ns + name)
        pmc.require(len(values) == 1 and values[0].text is not None, "listing field differs")
        return cast(str, values[0].text)

    pmc.require(
        one(root, "Name") == ARTICLE_BUCKET
        and one(root, "Prefix") == group["version"] + "/"
        and one(root, "MaxKeys") == "500"
        and one(root, "IsTruncated") == "false"
        and root.find(ns + "NextContinuationToken") is None
        and root.find(ns + "CommonPrefixes") is None,
        "article listing is incomplete or differently scoped",
    )
    count = one(root, "KeyCount")
    pmc.require(re.fullmatch(r"[1-9][0-9]{0,2}", count) is not None, "listing count differs")
    items = root.findall(ns + "Contents")
    pmc.require(len(items) == int(count) <= 500, "listing count differs")
    result: dict[str, Record] = {}
    for item in items:
        key = article_key(one(item, "Key"), group["version"])
        size = one(item, "Size")
        etag = one(item, "ETag")
        pmc.require(
            key not in result
            and re.fullmatch(r"[1-9][0-9]{0,18}", size) is not None
            and 0 < len(etag) <= 256,
            "listing object is ambiguous",
        )
        result[key] = {"size_bytes": int(size), "etag_uninterpreted": etag}
    return result


def article_selection(
    metadata_path: Path, listing_path: Path, group: Record, contract: Record
) -> tuple[list[StudyFile], list[Record]]:
    pmc.require(
        0 < metadata_path.stat().st_size <= ARTICLE_LIMITS["max_metadata_bytes"],
        "article metadata is outside bounds",
    )
    metadata = acq.record(metadata_path, expected_digest=group["metadata_sha256"])
    json.dumps(metadata, allow_nan=False)
    pmcid, version = metadata.get("pmcid"), metadata.get("version")
    pmc.require(
        (pmcid == group["pmcid"] or str(pmcid) == group["pmcid"].removeprefix("PMC"))
        and type(pmcid) in (str, int)
        and type(version) in (str, int)
        and str(version) == "1"
        and metadata.get("doi") == group["doi"]
        and metadata.get("license_code") == group["license_code"] == "CC BY"
        and metadata.get("is_pmc_openaccess") is True
        and metadata.get("is_manuscript") is False
        and metadata.get("is_retracted") is False,
        "article identity or current rights status differs",
    )
    raw_media: object = metadata.get("media_urls")
    pmc.require(isinstance(raw_media, list), "article media list differs")
    media = cast(list[object], raw_media)
    pmc.require(len(media) == group["media_count"], "article media count differs")
    listing = article_listing(listing_path.read_bytes(), group)
    declared = {group["version"] + "/" + group["version"] + ".json"}
    for field, suffix in (("xml_url", ".xml"), ("text_url", ".txt"), ("pdf_url", ".pdf")):
        value = metadata.get(field)
        if field == "pdf_url" and value in (None, ""):
            continue
        key, _url, _md5 = article_declaration(value, group["version"])
        pmc.require(
            key == group["version"] + "/" + group["version"] + suffix and key not in declared,
            "article core object differs",
        )
        declared.add(key)
    sources: list[StudyFile] = []
    projection: list[Record] = []
    extensions: dict[str, int] = {}
    images = 0
    for value in media:
        key, url, md5 = article_declaration(value, group["version"])
        pmc.require(key not in declared and key in listing, "article media membership differs")
        declared.add(key)
        kind = PurePosixPath(key).suffix.lower()
        if kind in contract["image_extensions"]:
            images += 1
            continue
        pmc.require(kind in group["extensions"], "article media extension differs")
        size = acq.integer(listing[key]["size_bytes"], ARTICLE_LIMITS["max_original_bytes"])
        pmc.require(size > 0, "article original length is missing")
        name = key.removeprefix(group["version"] + "/")
        sources.append(StudyFile(group["source_id"], name, url, size, publisher_md5=md5))
        extensions[kind] = extensions.get(kind, 0) + 1
        projection.append(
            {
                "index": len(projection),
                "file_id": acq.digest(json.dumps([group["pmcid"], key]).encode()),
                "locator_sha256": acq.digest(url.encode()),
                "name_sha256": acq.digest(name.encode()),
                "extension": kind,
                "provider_size_bytes": size,
                "provider_checksum_algorithm": "MD5",
                "provider_checksum": md5,
                "listing_etag_uninterpreted": listing[key]["etag_uninterpreted"],
            }
        )
    pmc.require(
        set(listing) == declared
        and listing[group["version"] + "/" + group["version"] + ".json"]["size_bytes"]
        == metadata_path.stat().st_size
        and images == group["image_count"]
        and len(sources) == group["original_count"]
        and extensions == group["extensions"]
        and sum(source.expected_bytes or 0 for source in sources) == group["original_bytes"]
        and group["original_bytes"] <= ARTICLE_LIMITS["release_budget_bytes"],
        "complete article selection differs",
    )
    return sources, projection


def article_document_review(path: Path, kind: str) -> Record:
    if kind == ".pdf":
        return {"container": "opaque_pdf", "contents_reviewed": False, "decoded": False}
    result = document_review(path, kind)
    result["contents_reviewed"] = False
    if kind != ".zip":
        return result
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        pmc.require(
            0 < len(members) <= ARTICLE_LIMITS["max_members"]
            and len({item.filename.casefold() for item in members}) == len(members)
            and sum(item.file_size for item in members) <= ARTICLE_LIMITS["max_expanded_bytes"],
            "article ZIP directory exceeds bounds",
        )
        processed = 0
        for item in members:
            pmc.require(
                item.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
                and not item.flag_bits & 1
                and item.orig_filename == item.filename
                and not stat.S_ISLNK(item.external_attr >> 16)
                and not item.filename.startswith("/")
                and re.match(r"^[A-Za-z]:", item.filename) is None
                and "\\" not in item.filename
                and ".." not in PurePosixPath(item.filename).parts,
                "article ZIP member is unsupported",
            )
            if item.is_dir():
                pmc.require(item.file_size == 0, "article ZIP directory has content")
                continue
            received = 0
            with archive.open(item) as stream:
                while data := stream.read(acq.CHUNK):
                    received += len(data)
                    processed += len(data)
                    pmc.require(
                        received <= item.file_size
                        and processed <= ARTICLE_LIMITS["max_expanded_bytes"],
                        "article ZIP stream exceeds bounds",
                    )
            pmc.require(received == item.file_size, "article ZIP member is incomplete")
        result.update(
            crc_complete=True,
            member_bytes_processed=processed,
            archive_comment_bytes=len(archive.comment),
            member_comment_bytes=sum(len(item.comment) for item in members),
            extra_field_bytes=sum(len(item.extra) for item in members),
            container_comments_reviewed=False,
        )
    return result


class ArticleDeadline(RuntimeError):
    """The fixed article metadata or original wall budget expired."""


def article_timeout(_signum: int, _frame: object) -> None:
    raise ArticleDeadline("fixed article qualification deadline exceeded")


def article_main(args: argparse.Namespace) -> int:
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    try:
        output = pmc.receipt_path(args.receipt)
    except (OSError, ValueError):
        return 1
    report: Record = {
        "schema_version": 1,
        "qualification_id": ARTICLE_QUALIFICATION_ID,
        "contract_sha256": ARTICLE_CONTRACT_SHA256,
        "source_revision": args.source_revision,
        "run_id": int(run_id) if re.fullmatch(r"[1-9][0-9]*", run_id) else None,
        "run_attempt": int(run_attempt) if re.fullmatch(r"[1-9][0-9]*", run_attempt) else None,
        "batch": args.batch,
        "group_index": int(args.batch[1]),
        "status": "incomplete",
        "source_before_validated": False,
        "source_after_validated": False,
        "source_bindings_before": {},
        "source_bindings_after": {},
        "metadata": [],
        "files": [],
        "expected_original_count": None,
        "selection_validated": False,
        "metadata_transferred_bytes": 0,
        "original_transferred_bytes": 0,
        "payloads_downloaded": False,
        "temporary_originals_cleanup_complete": True,
        "temporary_metadata_cleanup_complete": True,
        "raw_retained": False,
        "contents_reviewed": False,
        "source_labels_disclosed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "complete_dataset_backup": False,
    }
    work: Path | None = None
    previous_handler: Any = None
    names: list[str] = []
    started = time.monotonic()
    deadline = started + ARTICLE_LIMITS["qualification_timeout_seconds"]

    def budget(maximum: int) -> float:
        remaining = min(float(maximum), deadline - time.monotonic())
        if remaining <= 0:
            raise ArticleDeadline("fixed article total budget exhausted")
        return remaining

    def cleanup(path: Path, entry: Record, kind: str) -> None:
        try:
            entry["file_bytes_at_cleanup"] = path.stat().st_size if path.exists() else 0
            path.unlink(missing_ok=True)
            entry["cleanup_complete"] = True
        except OSError:
            entry["cleanup_complete"] = False
            report["temporary_" + kind + "_cleanup_complete"] = False

    try:
        pmc.require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
        previous_handler = signal.signal(signal.SIGALRM, article_timeout)
        signal.setitimer(
            signal.ITIMER_REAL, budget(ARTICLE_LIMITS["qualification_timeout_seconds"])
        )
        pmc.require_source(ROOT, args.source_revision)
        report["source_before_validated"] = True
        contract = article_contract()
        group = contract["groups"][report["group_index"]]
        report["source_id"] = group["source_id"]
        report["article_version"] = group["version"]
        report["expected_original_count"] = group["original_count"]
        report["declared_original_bytes"] = group["original_bytes"]
        names = sorted(
            {
                "scripts/bronze_study_check.py",
                "scripts/tests/test_bronze_study_check.py",
                "scripts/tests/test_pmc_remaining_article_files.py",
                "scripts/acquisition_batch.py",
                "scripts/pmc_supplement_members.py",
                "tools/hf-release/pyproject.toml",
                "tools/hf-release/uv.lock",
                pmc.WORKFLOW_PATH,
                ARTICLE_CONTRACT,
                ARTICLE_CATALOGUE,
                contract["source_listing"]["path"],
            }
        )
        subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", *names],
            cwd=ROOT,
            check=True,
            capture_output=True,
            timeout=30,
        )
        report["source_bindings_before"] = {
            name: acq.digest(acq.local_path(ROOT, name).read_bytes()) for name in names
        }
        report["source_tree"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True, timeout=30
        ).strip()
        pmc.require(
            shutil.disk_usage(output.parent).free
            >= ARTICLE_LIMITS["free_reserve_bytes"]
            + ARTICLE_LIMITS["max_metadata_bytes"]
            + ARTICLE_LIMITS["max_listing_bytes"],
            "insufficient article metadata space",
        )
        work = Path(tempfile.mkdtemp(prefix="fixed-article-", dir=output.parent))
        metadata_path, listing_path = work / "metadata.json", work / "listing.xml"
        metadata_rows: list[Record] = [
            {"kind": kind, "status": "unattempted", "attempts": [], "cleanup_complete": True}
            for kind in ("article_json", "version_listing")
        ]
        report["metadata"] = metadata_rows
        metadata_started = time.monotonic()
        signal.setitimer(signal.ITIMER_REAL, budget(ARTICLE_LIMITS["metadata_timeout_seconds"]))
        try:
            for path, url, maximum, entry in (
                (
                    metadata_path,
                    group["metadata_url"],
                    ARTICLE_LIMITS["max_metadata_bytes"],
                    metadata_rows[0],
                ),
                (
                    listing_path,
                    group["listing_url"],
                    ARTICLE_LIMITS["max_listing_bytes"],
                    metadata_rows[1],
                ),
            ):
                entry["status"] = "incomplete"
                source = acq.Source(group["source_id"], path.name, url, maximum)
                batch = acq.Batch(
                    "pmc-remaining-article-files",
                    "fixed-version",
                    ARTICLE_CONTRACT,
                    ARTICLE_CONTRACT_SHA256,
                    ARTICLE_CONTRACT_SHA256,
                    (source,),
                    {"timeout_seconds": ARTICLE_LIMITS["metadata_timeout_seconds"], "retries": 0},
                )
                acq.download(source, path, batch, observations=entry["attempts"])
                raw = path.read_bytes()
                entry.update(size_bytes=len(raw), sha256=acq.digest(raw))
                pmc.require(0 < len(raw) <= maximum, "article metadata response exceeds bounds")
                if path == metadata_path:
                    pmc.require(entry["sha256"] == group["metadata_sha256"], "article JSON drift")
                entry["status"] = "received"
            sources, projection = article_selection(metadata_path, listing_path, group, contract)
            report["selection_validated"] = True
        except Exception as error:
            report["metadata_failure_type"] = type(error).__name__
            raise
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            for path, entry in zip((metadata_path, listing_path), metadata_rows, strict=True):
                cleanup(path, entry, "metadata")
            report["metadata_transferred_bytes"] = sum(
                attempt["received_bytes"]
                for entry in metadata_rows
                for attempt in entry["attempts"]
            )
            report["metadata_elapsed_milliseconds"] = max(
                0, int((time.monotonic() - metadata_started) * 1000)
            )
        pmc.require(report["temporary_metadata_cleanup_complete"], "metadata cleanup failed")
        rows: list[Record] = [
            {
                **entry,
                "status": "unattempted",
                "bytes_verified": False,
                "attempts": [],
                "observation": None,
                "cleanup_complete": True,
            }
            for entry in projection
        ]
        report["files"] = rows
        for source, entry in zip(sources, rows, strict=True):
            remaining = budget(ARTICLE_LIMITS["max_original_timeout_seconds"])
            path = work / ("original-" + str(entry["index"]))
            entry["status"] = "incomplete"
            original_started = time.monotonic()
            try:
                signal.setitimer(signal.ITIMER_REAL, remaining)
                batch = acq.Batch(
                    "pmc-remaining-article-files",
                    "fixed-version",
                    ARTICLE_CONTRACT,
                    ARTICLE_CONTRACT_SHA256,
                    ARTICLE_CONTRACT_SHA256,
                    (source,),
                    {
                        "timeout_seconds": ARTICLE_LIMITS["max_original_timeout_seconds"],
                        "retries": ARTICLE_LIMITS["original_retries"],
                    },
                )
                entry["observation"] = measure(source, batch, path, observations=entry["attempts"])
                entry["bytes_verified"] = True
                entry["document_review"] = article_document_review(path, entry["extension"])
                entry["status"] = "verified"
            except Exception as error:
                entry["failure_type"] = type(error).__name__
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
                cleanup(path, entry, "originals")
                entry["elapsed_milliseconds"] = max(
                    0, int((time.monotonic() - original_started) * 1000)
                )
                entry["transferred_bytes"] = sum(
                    attempt["received_bytes"] for attempt in entry["attempts"]
                )
            pmc.require(entry["cleanup_complete"], "original cleanup failed")
    except Exception as error:
        report["failure_type"] = type(error).__name__
    finally:
        if previous_handler is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_handler)
        if work is not None:
            try:
                shutil.rmtree(work)
            except OSError:
                report["temporary_originals_cleanup_complete"] = False
                report["temporary_metadata_cleanup_complete"] = False
                report["cleanup_failed"] = True
            report["raw_retained"] = work.exists() or work.is_symlink()
            if report["raw_retained"]:
                report["temporary_originals_cleanup_complete"] = False
                report["temporary_metadata_cleanup_complete"] = False
        report["original_transferred_bytes"] = sum(
            attempt["received_bytes"] for entry in report["files"] for attempt in entry["attempts"]
        )
        report["payloads_downloaded"] = report["original_transferred_bytes"] > 0
        report["elapsed_milliseconds"] = max(0, int((time.monotonic() - started) * 1000))
    if report["source_before_validated"]:
        try:
            report["source_bindings_after"] = {
                name: acq.digest(acq.local_path(ROOT, name).read_bytes()) for name in names
            }
            pmc.require(
                bool(names) and report["source_bindings_after"] == report["source_bindings_before"],
                "article source hashes changed",
            )
            pmc.require_source(ROOT, args.source_revision)
            report["source_after_validated"] = True
        except Exception as error:
            report["source_after_failure_type"] = type(error).__name__
    files: list[Record] = report["files"]
    report["verified_count"] = sum(row["status"] == "verified" for row in files)
    report["byte_verified_count"] = sum(row["bytes_verified"] for row in files)
    report["failed_count"] = sum(row["status"] == "incomplete" for row in files)
    report["unattempted_count"] = (
        report["expected_original_count"] - sum(row["status"] != "unattempted" for row in files)
        if report["expected_original_count"] is not None
        else None
    )
    complete = (
        report["selection_validated"]
        and report["verified_count"] == report["expected_original_count"]
        and report["source_before_validated"]
        and report["source_after_validated"]
        and report["temporary_originals_cleanup_complete"]
        and report["temporary_metadata_cleanup_complete"]
        and not report["raw_retained"]
        and "failure_type" not in report
    )
    report["status"] = "verified" if complete else "incomplete"
    try:
        pmc.write_receipt(output, report)
    except (OSError, ValueError):
        return 1
    return int(not complete)


def investigation_contact_contract() -> tuple[Record, dict[str, StudyFile]]:
    contract = acq.record(ROOT / CONTACT_CONTRACT, expected_digest=CONTACT_CONTRACT_SHA256)
    pmc.require(
        contract["qualification_id"] == CONTACT_QUALIFICATION_ID
        and contract["transport_batch_id"] == CONTACT_QUALIFICATION_ID
        and contract["transport_resume"] is False
        and contract["limits"] == CONTACT_LIMITS
        and contract["total_selected_count"] == 2
        and contract["total_selected_bytes"] == 33_963
        and [row["slot"] for row in contract["files"]] == ["r36", "r153"]
        and [row["recovery_index"] for row in contract["files"]] == [36, 153],
        "fixed investigation diagnostic contract differs",
    )
    documents: dict[str, Record] = {
        binding["path"]: acq.record(ROOT / binding["path"], expected_digest=binding["sha256"])
        for binding in contract["upstream_bindings"]
    }
    pmc.require(
        set(documents)
        == {
            INDEX,
            ARTICLE,
            PRIOR,
            CONTACT_LEDGER,
            ZIP_MEASUREMENTS,
            CONTACT_REVIEW,
            CONTACT_RECEIVING,
        },
        "investigation evidence set differs",
    )
    receiving = documents[CONTACT_RECEIVING]
    run = receiving["observed_run"]
    pmc.require(
        run["run_id"] == 51_981_918_396
        and run["run_attempt"] == 1
        and run["conclusion"] == "success"
        and run["index_sha256"] == INDEX_DIGEST
        and run["article_sha256"] == ARTICLE_DIGEST
        and run["prior_sha256"] == PRIOR_DIGEST,
        "prior contact receiving differs",
    )
    sources = recovery(plan())
    measured = {row["locator_sha256"]: row for row in documents[ZIP_MEASUREMENTS]["files"]}
    ledger = {acq.digest(row["url"].encode()): row for row in documents[CONTACT_LEDGER]["files"]}
    slots = {row["slot"]: row for row in receiving["slots"]}
    selected: dict[str, StudyFile] = {}
    for pin in contract["files"]:
        source = sources[cast(int, pin["recovery_index"])]
        locator = acq.digest(source.url.encode())
        observation, entry, slot = measured[locator], ledger[locator], slots[pin["slot"]]
        prior_receipt = {
            "run_id": run["run_id"],
            "run_attempt": run["run_attempt"],
            "source_revision": run["head_sha"],
            "job_id": slot["job"]["id"],
            "job_conclusion": slot["job"]["conclusion"],
            "artifact_id": slot["artifact"]["id"],
            "artifact_size_bytes": slot["artifact"]["size_in_bytes"],
            "artifact_sha256": slot["artifact"]["digest"].removeprefix("sha256:"),
            "receipt_sha256": slot["artifact"]["receipt_member_sha256"],
        }
        pmc.require(
            source.accession == pin["source_id"] == slot["source_id"] == entry["source_id"]
            and Path(source.name).suffix.lower() == ".txt"
            and locator == pin["locator_sha256"] == slot["locator_sha256"]
            and 0 < pin["size_bytes"] <= CONTACT_LIMITS["maximum_object_bytes"]
            and source.expected_bytes == observation["size_bytes"] == entry["size_bytes"]
            and source.expected_bytes == slot["size_bytes"] == pin["size_bytes"]
            and source.expected_sha256 == source.previous_sha256 == pin["sha256"]
            and source.expected_sha256 == observation["sha256"] == slot["sha256"]
            and source.expected_sha256 == entry["observed_sha256"] == entry["native_checksum"]
            and entry["native_algorithm"] == pin["provider_checksum_algorithm"] == "SHA-256"
            and entry["provider_revision"] == pin["provider_revision"] == 2
            and entry["source_terms"] == pin["source_terms"] == "EMBL-EBI Terms of Use"
            and entry["archive_disposition"] == "source_linked"
            and entry["public_copy_approved"] is False
            and slot["public_copy_approved"] is False
            and slot["independent_hash_match"] is True
            and slot["status"] == "verified"
            and slot["batch"] == pin["recovery_index"]
            and entry["batch"] == observation["group"] == pin["original_study_batch"]
            and slot["original_study_files_batch"] == pin["original_study_batch"]
            and entry["receipt_run_id"] == observation["receipt"]["run_id"]
            and entry["receipt_run_attempt"] == observation["receipt"]["run_attempt"]
            and entry["receipt_artifact_id"] == observation["receipt"]["artifact_id"]
            and entry["receipt_job_id"] == observation["receipt"]["job_id"]
            and all(slot[flag] is False for flag in PROHIBITED_FLAGS)
            and observation["receipt"] == pin["earlier_byte_receipt"]
            and observation["previous_receipt"] == pin["initial_byte_receipt"]
            and prior_receipt == pin["stricter_contact_receipt"]
            and observation["screen"] == slot["screen"] == pin["prior_screen"]
            and observation["administrative"] == slot["prior_administrative"]
            and observation["administrative"] == pin["earlier_administrative"]
            and slot["administrative"] == pin["stricter_administrative"]
            and slot["administrative"] == {"contact_review_incomplete": 1},
            "fixed investigation original or prior receiving differs",
        )
        selected[pin["slot"]] = source
    pmc.require(
        sum(source.expected_bytes or 0 for source in selected.values()) == 33_963,
        "fixed investigation total differs",
    )
    return contract, selected


class InvestigationDeadline(RuntimeError):
    """The diagnostic wall deadline must bypass retryable transport errors."""


def investigation_contact_timeout(_signum: int, _frame: object) -> None:
    raise InvestigationDeadline("fixed investigation diagnostic deadline exceeded")


def investigation_contact_main(args: argparse.Namespace) -> int:
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    try:
        output = pmc.receipt_path(args.receipt)
    except (OSError, ValueError):
        return 1
    report: Record = {
        "schema_version": 1,
        "qualification_id": CONTACT_QUALIFICATION_ID,
        "contract_sha256": CONTACT_CONTRACT_SHA256,
        "source_revision": args.source_revision,
        "run_id": int(run_id) if re.fullmatch(r"[1-9][0-9]*", run_id) else None,
        "run_attempt": int(run_attempt) if re.fullmatch(r"[1-9][0-9]*", run_attempt) else None,
        "batch": args.batch,
        "status": "incomplete",
        "source_before_validated": False,
        "source_after_validated": False,
        "source_bindings_before": {},
        "source_bindings_after": {},
        "selection_validated": False,
        "bytes_verified": False,
        "diagnostic_received": False,
        "contact_structure_complete": False,
        "observation": None,
        "administrative": None,
        "diagnostics": None,
        "transfer_attempts": [],
        "file_bytes_at_cleanup": 0,
        "transferred_bytes": 0,
        "payloads_downloaded": False,
        "temporary_originals_cleanup_complete": True,
        "raw_retained": False,
        "new_byte_credit": 0,
        "contact_role_identity_reviewed": False,
        "participant_information_assessed": False,
        "notice_terms_reviewed": False,
        "disclosure_approved": False,
        "publication": False,
        "scientific_admission": False,
        "complete_dataset_backup": False,
    }
    work: Path | None = None
    target: Path | None = None
    previous_handler: Any = None
    names: list[str] = []
    started = time.monotonic()
    try:
        pmc.require(args.batch in ("r36", "r153"), "unknown investigation diagnostic slot")
        pmc.require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
        previous_handler = signal.signal(signal.SIGALRM, investigation_contact_timeout)
        signal.setitimer(signal.ITIMER_REAL, CONTACT_LIMITS["total_wall_seconds"])
        pmc.require_source(ROOT, args.source_revision)
        report["source_before_validated"] = True
        contract, sources = investigation_contact_contract()
        source = sources[args.batch]
        (pin,) = [row for row in contract["files"] if row["slot"] == args.batch]
        report["source_id"] = source.accession
        report["prior_observation"] = pin
        report["selection_validated"] = True
        names = sorted(
            {
                "scripts/bronze_study_check.py",
                "scripts/tests/test_bronze_study_check.py",
                "scripts/tests/test_metabolights_investigation_diagnostics.py",
                "scripts/acquisition_batch.py",
                "scripts/pmc_supplement_members.py",
                "tools/hf-release/pyproject.toml",
                "tools/hf-release/uv.lock",
                pmc.WORKFLOW_PATH,
                CONTACT_CONTRACT,
                *(binding["path"] for binding in contract["upstream_bindings"]),
            }
        )
        subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", *names],
            cwd=ROOT,
            check=True,
            capture_output=True,
            timeout=30,
        )
        report["source_bindings_before"] = {
            name: acq.digest(acq.local_path(ROOT, name).read_bytes()) for name in names
        }
        report["source_tree"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True, timeout=30
        ).strip()
        pmc.require(
            shutil.disk_usage(output.parent).free
            >= CONTACT_LIMITS["reserve_bytes"] + pin["size_bytes"],
            "insufficient investigation diagnostic space",
        )
        work = Path(tempfile.mkdtemp(prefix="investigation-diagnostic-", dir=output.parent))
        target = work / "temporary-object"
        batch = acq.Batch(
            CONTACT_QUALIFICATION_ID,
            "fixed-version",
            CONTACT_CONTRACT,
            CONTACT_CONTRACT_SHA256,
            CONTACT_CONTRACT_SHA256,
            (source,),
            {
                "timeout_seconds": CONTACT_LIMITS["timeout_seconds"],
                "retries": CONTACT_LIMITS["retries"],
            },
        )
        observation = measure(source, batch, target, observations=report["transfer_attempts"])
        report["observation"] = observation
        report["bytes_verified"] = True
        report["ordinary_screen_matches_prior"] = observation["screen"] == pin["prior_screen"]
        pmc.require(report["ordinary_screen_matches_prior"], "investigation screen differs")
        review = document_review(target, ".txt", diagnostics=True)
        report["diagnostics"] = review.pop("contact_diagnostics")
        report["administrative"] = review
        report["contact_structure_complete"] = "contact_review_incomplete" not in review
        if report["diagnostics"]["reason"] == "isa_label_without_value_cell":
            counts = isa_value_counts(target)
            report["isa_value_counts"] = counts
            pmc.require(
                counts["scan_reached_eof"]
                and counts["missing_cell_rows"] > 0
                and counts["rows_seen"] >= report["diagnostics"]["rows_seen"],
                "incomplete or inconsistent investigation count",
            )
        report["diagnostic_received"] = True
    except Exception as error:
        report["failure_type"] = type(error).__name__
    finally:
        if previous_handler is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_handler)
        if target is not None:
            try:
                report["file_bytes_at_cleanup"] = target.stat().st_size if target.exists() else 0
                target.unlink(missing_ok=True)
            except OSError:
                report["temporary_originals_cleanup_complete"] = False
                report["cleanup_failed"] = True
        if work is not None:
            try:
                shutil.rmtree(work)
            except OSError:
                report["temporary_originals_cleanup_complete"] = False
                report["cleanup_failed"] = True
            report["raw_retained"] = work.exists() or work.is_symlink()
            if report["raw_retained"]:
                report["temporary_originals_cleanup_complete"] = False
        report["transferred_bytes"] = sum(
            row["received_bytes"] for row in report["transfer_attempts"]
        )
        report["payloads_downloaded"] = report["transferred_bytes"] > 0
        report["elapsed_milliseconds"] = max(0, int((time.monotonic() - started) * 1000))
    if report["source_before_validated"]:
        try:
            report["source_bindings_after"] = {
                name: acq.digest(acq.local_path(ROOT, name).read_bytes()) for name in names
            }
            pmc.require(
                bool(names) and report["source_bindings_after"] == report["source_bindings_before"],
                "investigation source hashes changed",
            )
            pmc.require_source(ROOT, args.source_revision)
            report["source_after_validated"] = True
        except Exception as error:
            report["source_after_failure_type"] = type(error).__name__
    complete = (
        report["diagnostic_received"]
        and report["source_before_validated"]
        and report["source_after_validated"]
        and report["temporary_originals_cleanup_complete"]
        and not report["raw_retained"]
        and "failure_type" not in report
    )
    report["status"] = "diagnostic_received" if complete else "incomplete"
    try:
        pmc.write_receipt(output, report)
    except (OSError, ValueError):
        return 1
    return int(not complete)


def acs_supplement_contract() -> Record:
    """Bind only the two observed publisher originals, with their own licence."""
    contract = acq.record(ROOT / ACS_CONTRACT, expected_digest=ACS_CONTRACT_SHA256)
    pmc.require(
        contract["qualification_id"] == ACS_QUALIFICATION_ID
        and contract["source_id"] == "PXD021561"
        and contract["article_doi"] == "10.1021/acs.jproteome.0c00737"
        and contract["limits"] == ACS_LIMITS
        and contract["selected_count"] == 2
        and contract["selected_bytes"] == 1_424_704
        and [row["provider_file_id"] for row in contract["objects"]] == [25965725, 25965728]
        and all(contract[key] is False for key in ("publication", "scientific_admission")),
        "fixed publisher contract differs",
    )
    documents: list[Record] = []
    for binding in contract["upstream_bindings"]:
        path = acq.local_path(ROOT, binding["path"])
        pmc.require(path.stat().st_size == binding["size_bytes"], "publisher source size differs")
        documents.append(acq.record(path, expected_digest=binding["sha256"]))
    scope, metadata, catalogue = documents
    rows = [row for row in catalogue["records"] if row["source_id"] == "PXD021561"]
    pmc.require(
        len(rows) == 1
        and rows[0]["doi"] == contract["article_doi"]
        and rows[0]["human_clinical_source"] is False
        and rows[0]["analysis_admitted"] is False
        and scope["source_revision"] == metadata["source_revision"]
        and len(metadata["pxd021561_publisher_originals"]) == 2,
        "publisher source or nonhuman identity differs",
    )
    for selected, retained in zip(
        contract["objects"], metadata["pxd021561_publisher_originals"], strict=True
    ):
        original = selected["identity"]["files"][0]
        prior = retained["files"][0]
        pmc.require(
            retained["article_id"] == selected["provider_article_id"]
            and retained["metadata_url"] == selected["metadata_url"]
            and retained["doi"] == selected["identity"]["doi"]
            and retained["resource_doi"] == contract["article_doi"]
            and retained["version"] == selected["identity"]["version"] == 1
            and retained["declared_license"] == selected["identity"]["license"]
            and prior["provider_file_id"] == original["id"] == selected["provider_file_id"]
            and prior["name"] == original["name"]
            and prior["size_bytes"] == original["size"]
            and prior["supplied_md5"] == original["supplied_md5"]
            and prior["provider_computed_md5"] == original["computed_md5"]
            and prior["source_declared_download_url"] == original["download_url"]
            and original["download_url"]
            == "https://ndownloader.figshare.com/files/" + str(selected["provider_file_id"]),
            "retained publisher declaration differs",
        )
    return contract


def acs_supplement_projection(value: Record) -> Record:
    """Select only declared identities; omit author/contact and article text."""
    files = value.get("files")
    related = value.get("related_materials")
    pmc.require(
        isinstance(files, list) and len(cast(list[object], files)) == 1,
        "publisher file count differs",
    )
    pmc.require(isinstance(related, list), "publisher relationship is missing")
    file_rows = cast(list[object], files)
    links = cast(list[object], related)
    pmc.require(all(isinstance(row, dict) for row in [*file_rows, *links]), "publisher row differs")
    fields = (
        "id",
        "name",
        "size",
        "is_link_only",
        "download_url",
        "supplied_md5",
        "computed_md5",
        "mimetype",
    )
    return {
        **{
            key: value.get(key)
            for key in (
                "id",
                "version",
                "doi",
                "resource_doi",
                "is_public",
                "is_confidential",
                "is_embargoed",
                "license",
            )
        },
        "related_materials": [
            {
                key: cast(Record, row).get(key)
                for key in ("identifier", "identifier_type", "relation")
            }
            for row in links
            if cast(Record, row).get("relation") == "IsSupplementTo"
        ],
        "files": [{key: cast(Record, row).get(key) for key in fields} for row in file_rows],
    }


def acs_supplement_selection(paths: list[Path], contract: Record) -> list[StudyFile]:
    pmc.require(len(paths) == 2, "publisher metadata closure differs")
    sources: list[StudyFile] = []
    for path, selected in zip(paths, contract["objects"], strict=True):
        pmc.require(
            0 < path.stat().st_size <= ACS_LIMITS["max_metadata_bytes"],
            "publisher metadata is outside bounds",
        )
        metadata = acq.record(path)
        actual = json.dumps(
            acs_supplement_projection(metadata),
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        expected = json.dumps(
            selected["identity"], sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        pmc.require(actual == expected, "current publisher identity or licence differs")
        original = metadata["files"][0]
        sources.append(
            StudyFile(
                "PXD021561",
                original["name"],
                original["download_url"],
                original["size"],
                publisher_md5=original["computed_md5"],
            )
        )
    return sources


def acs_supplement_main(args: argparse.Namespace) -> int:
    """Receive the fixed pair with unchanged no-redirect transport and owned cleanup."""
    try:
        output = pmc.receipt_path(args.receipt)
    except (OSError, ValueError):
        return 1
    report: Record = {
        "schema_version": 1,
        "qualification_id": ACS_QUALIFICATION_ID,
        "contract_sha256": ACS_CONTRACT_SHA256,
        "source_id": "PXD021561",
        "source_revision": args.source_revision,
        "run_id": None,
        "run_attempt": None,
        "batch": args.batch,
        "status": "incomplete",
        "source_before_validated": False,
        "source_after_validated": False,
        "source_bindings_before": {},
        "source_bindings_after": {},
        "selection_validated": False,
        "metadata": [],
        "files": [],
        "expected_original_count": 2,
        "declared_original_bytes": 1_424_704,
        "metadata_transferred_bytes": 0,
        "original_transferred_bytes": 0,
        "payloads_downloaded": False,
        "temporary_metadata_cleanup_complete": True,
        "temporary_originals_cleanup_complete": True,
        "raw_retained": False,
        "source_labels_disclosed": False,
        "contents_reviewed": False,
        "disclosure_approved": False,
        "public_copy_approved": False,
        "publication": False,
        "scientific_admission": False,
        "complete_dataset_backup": False,
        "redirects_followed": 0,
    }
    for name, variable in (("run_id", "GITHUB_RUN_ID"), ("run_attempt", "GITHUB_RUN_ATTEMPT")):
        value = os.environ.get(variable, "")
        report[name] = int(value) if re.fullmatch(r"[1-9][0-9]*", value) else None
    work: Path | None = None
    previous_handler: Any = None
    names: list[str] = []
    started = time.monotonic()
    deadline = started + ACS_LIMITS["total_wall_seconds"]

    def budget(maximum: int) -> float:
        remaining = min(float(maximum), deadline - time.monotonic())
        if remaining <= 0:
            raise ArticleDeadline("fixed publisher total budget exhausted")
        return remaining

    def cleanup(path: Path, entry: Record, kind: str) -> None:
        try:
            entry["file_bytes_at_cleanup"] = path.stat().st_size if path.exists() else 0
            path.unlink(missing_ok=True)
            entry["cleanup_complete"] = True
        except OSError:
            entry["cleanup_complete"] = False
            report["temporary_" + kind + "_cleanup_complete"] = False

    try:
        pmc.require(args.batch == "acs021561", "unknown publisher selection")
        pmc.require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), "existing timer is active")
        previous_handler = signal.signal(signal.SIGALRM, article_timeout)
        signal.setitimer(signal.ITIMER_REAL, budget(ACS_LIMITS["total_wall_seconds"]))
        pmc.require_source(ROOT, args.source_revision)
        report["source_before_validated"] = True
        contract = acs_supplement_contract()
        names = sorted(
            {
                "scripts/bronze_study_check.py",
                "scripts/tests/test_bronze_study_check.py",
                "scripts/tests/test_pxd021561_publisher_supplements.py",
                "scripts/acquisition_batch.py",
                "scripts/pmc_supplement_members.py",
                "tools/hf-release/pyproject.toml",
                "tools/hf-release/uv.lock",
                pmc.WORKFLOW_PATH,
                ACS_CONTRACT,
                *(binding["path"] for binding in contract["upstream_bindings"]),
            }
        )
        subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", *names],
            cwd=ROOT,
            check=True,
            capture_output=True,
            timeout=30,
        )
        report["source_bindings_before"] = {
            name: acq.digest(acq.local_path(ROOT, name).read_bytes()) for name in names
        }
        report["source_tree"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True, timeout=30
        ).strip()
        pmc.require(
            shutil.disk_usage(output.parent).free
            >= ACS_LIMITS["reserve_bytes"] + 2 * ACS_LIMITS["max_metadata_bytes"],
            "insufficient publisher metadata space",
        )
        work = Path(tempfile.mkdtemp(prefix="fixed-publisher-", dir=output.parent))
        metadata_rows: list[Record] = [
            {
                "index": row["index"],
                "status": "unattempted",
                "attempts": [],
                "cleanup_complete": True,
            }
            for row in contract["objects"]
        ]
        report["metadata"] = metadata_rows
        metadata_paths = [work / ("metadata-" + str(index) + ".json") for index in range(2)]
        signal.setitimer(signal.ITIMER_REAL, budget(ACS_LIMITS["metadata_timeout_seconds"]))
        try:
            for path, selected, entry in zip(
                metadata_paths, contract["objects"], metadata_rows, strict=True
            ):
                entry["status"] = "incomplete"
                source = acq.Source(
                    "PXD021561",
                    path.name,
                    selected["metadata_url"],
                    ACS_LIMITS["max_metadata_bytes"],
                )
                batch = acq.Batch(
                    ACS_QUALIFICATION_ID,
                    "fixed-version",
                    ACS_CONTRACT,
                    ACS_CONTRACT_SHA256,
                    ACS_CONTRACT_SHA256,
                    (source,),
                    {"timeout_seconds": ACS_LIMITS["metadata_timeout_seconds"], "retries": 0},
                )
                acq.download(source, path, batch, observations=entry["attempts"])
                raw = path.read_bytes()
                entry.update(status="received", size_bytes=len(raw), sha256=acq.digest(raw))
            sources = acs_supplement_selection(metadata_paths, contract)
            report["selection_validated"] = True
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            for path, entry in zip(metadata_paths, metadata_rows, strict=True):
                cleanup(path, entry, "metadata")
        pmc.require(
            report["temporary_metadata_cleanup_complete"], "publisher metadata cleanup failed"
        )
        rows: list[Record] = [
            {
                "index": selected["index"],
                "provider_file_id": selected["provider_file_id"],
                "locator_sha256": selected["locator_sha256"],
                "name_sha256": selected["name_sha256"],
                "extension": selected["extension"],
                "provider_size_bytes": source.expected_bytes,
                "provider_checksum_algorithm": "MD5",
                "provider_checksum": source.publisher_md5,
                "declared_license": "CC BY-NC 4.0",
                "status": "unattempted",
                "bytes_verified": False,
                "attempts": [],
                "observation": None,
                "cleanup_complete": True,
            }
            for source, selected in zip(sources, contract["objects"], strict=True)
        ]
        report["files"] = rows
        for source, entry in zip(sources, rows, strict=True):
            remaining = budget(ACS_LIMITS["original_timeout_seconds"])
            path = work / ("original-" + str(entry["index"]))
            entry["status"] = "incomplete"
            try:
                signal.setitimer(signal.ITIMER_REAL, remaining)
                batch = acq.Batch(
                    ACS_QUALIFICATION_ID,
                    "fixed-version",
                    ACS_CONTRACT,
                    ACS_CONTRACT_SHA256,
                    ACS_CONTRACT_SHA256,
                    (source,),
                    {
                        "timeout_seconds": ACS_LIMITS["original_timeout_seconds"],
                        "retries": ACS_LIMITS["original_retries"],
                    },
                )
                entry["observation"] = measure(source, batch, path, observations=entry["attempts"])
                entry["bytes_verified"] = True
                entry["document_review"] = article_document_review(path, entry["extension"])
                entry["status"] = "verified"
            except Exception as error:
                entry["failure_type"] = type(error).__name__
                if isinstance(error, urllib.error.HTTPError):
                    entry["http_status"] = error.code
                    entry["redirect_held"] = error.code in (301, 302, 303, 307, 308)
                    error.close()
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
                cleanup(path, entry, "originals")
                entry["transferred_bytes"] = sum(
                    attempt["received_bytes"] for attempt in entry["attempts"]
                )
            pmc.require(entry["cleanup_complete"], "publisher original cleanup failed")
    except Exception as error:
        report["failure_type"] = type(error).__name__
        if isinstance(error, urllib.error.HTTPError):
            report["http_status"] = error.code
            error.close()
    finally:
        if previous_handler is not None:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous_handler)
        if work is not None:
            try:
                shutil.rmtree(work)
            except OSError:
                report["temporary_originals_cleanup_complete"] = False
                report["temporary_metadata_cleanup_complete"] = False
                report["cleanup_failed"] = True
            report["raw_retained"] = work.exists() or work.is_symlink()
            if report["raw_retained"]:
                report["temporary_originals_cleanup_complete"] = False
                report["temporary_metadata_cleanup_complete"] = False
        for kind in ("metadata", "original"):
            report[kind + "_transferred_bytes"] = sum(
                attempt["received_bytes"]
                for entry in report["metadata" if kind == "metadata" else "files"]
                for attempt in entry["attempts"]
            )
        report["payloads_downloaded"] = report["original_transferred_bytes"] > 0
        report["elapsed_milliseconds"] = max(0, int((time.monotonic() - started) * 1000))
    if report["source_before_validated"]:
        try:
            report["source_bindings_after"] = {
                name: acq.digest(acq.local_path(ROOT, name).read_bytes()) for name in names
            }
            pmc.require(
                bool(names) and report["source_bindings_after"] == report["source_bindings_before"],
                "publisher source hashes changed",
            )
            pmc.require_source(ROOT, args.source_revision)
            report["source_after_validated"] = True
        except Exception as error:
            report["source_after_failure_type"] = type(error).__name__
    files: list[Record] = report["files"]
    report["verified_count"] = sum(row["status"] == "verified" for row in files)
    report["byte_verified_count"] = sum(row["bytes_verified"] for row in files)
    report["failed_count"] = sum(row["status"] == "incomplete" for row in files)
    report["unattempted_count"] = 2 - sum(row["status"] != "unattempted" for row in files)
    complete = (
        report["selection_validated"]
        and report["verified_count"] == 2
        and report["source_before_validated"]
        and report["source_after_validated"]
        and report["temporary_originals_cleanup_complete"]
        and report["temporary_metadata_cleanup_complete"]
        and not report["raw_retained"]
        and "failure_type" not in report
    )
    report["status"] = "verified" if complete else "incomplete"
    try:
        pmc.require(
            len(json.dumps(report, allow_nan=False).encode()) <= ACS_LIMITS["max_report_bytes"],
            "publisher report exceeds bounds",
        )
        pmc.write_receipt(output, report)
    except (OSError, ValueError):
        return 1
    return int(not complete)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--investigation-contact-diagnostics", action="store_true")
    args = parser.parse_args(argv)
    if args.investigation_contact_diagnostics:
        return investigation_contact_main(args)
    if args.batch == "acs021561":
        return acs_supplement_main(args)
    if args.batch in ("a0", "a1", "a2", "a3"):
        return article_main(args)
    if args.batch in ("z0", "z1"):
        return zip_member_main(args)
    pmc.require_source(ROOT, args.source_revision)
    subprocess.run(
        [
            "git",
            "ls-files",
            "--error-unmatch",
            "--",
            INDEX,
            ARTICLE,
            PRIOR,
            "scripts/bronze_study_check.py",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        timeout=30,
    )
    output = pmc.receipt_path(args.receipt)
    groups = plan()
    if not re.fullmatch(r"r?(?:0|[1-9][0-9]{0,2})", args.batch):
        raise ValueError("unknown batch")
    retry = args.batch.startswith("r")
    if retry:
        groups = [[item] for item in recovery(groups)]
    batch_index = int(args.batch.removeprefix("r"))
    if not 0 <= batch_index < len(groups):
        raise ValueError("unknown batch")
    sources = groups[batch_index]
    report: Record = {
        "schema_version": 1,
        "run_id": int(os.environ["GITHUB_RUN_ID"]),
        "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        "source_revision": args.source_revision,
        "index_sha256": INDEX_DIGEST,
        "article_sha256": ARTICLE_DIGEST,
        "batch": batch_index,
        "batch_count": len(groups),
        "source_id": sources[0].accession,
        "publication": False,
        "disclosure_approved": False,
        "scientific_admission": False,
        "raw_retained": False,
    }
    if retry:
        report["prior_sha256"] = PRIOR_DIGEST
        report["document_review"] = Path(sources[0].name).suffix.lower() in DOCUMENTS
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        verified = check(sources, Path(tmp), report)
    pmc.require_source(ROOT, args.source_revision)
    report["status"] = "verified" if verified else "incomplete"
    pmc.write_receipt(output, report)
    return int(not verified)


if __name__ == "__main__":
    raise SystemExit(main())
