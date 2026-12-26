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
import stat
import subprocess
import tempfile
import urllib.parse
import zipfile
import zlib
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any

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


def document_review(path: Path, kind: str) -> Record:
    """Additional counts after digest and ordinary document checks. Never emit values."""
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
        field_name = r"(?:e-?mail|first\s+name|last\s+name|mid\s+initials|phone|fax|address|affiliation|orcid)"
        isa = re.compile(rf"(?:study|investigation)\s+person\s+{field_name}", re.IGNORECASE)
        role = re.compile(
            r"(?:comment\[\s*)?(?:performer|operator|contact(?:\s+name)?|"
            r"(?:(?:study|investigation)\s+)?coordinator(?:\s+name)?|"
            rf"{isa.pattern}|(?:(?:person|contact)\s+)?{field_name})\s*\]?",
            re.IGNORECASE,
        )
        try:
            with path.open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.reader(
                    handle, delimiter="," if kind == ".csv" else "\t", strict=True
                ):
                    if not any(cell.strip() for cell in row):
                        continue
                    if any("\0" in v for v in row):
                        return {"contact_review_incomplete": 1}
                    fields = {i for i, field in enumerate(row) if role.fullmatch(field.strip())}
                    if isa.fullmatch(row[0].strip()):
                        if len(row) < 2:
                            return {"contact_review_incomplete": 1}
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
                        return {"contact_review_incomplete": 1}
                    else:
                        has_data_row = True
                        populated.update(i for i in columns if row[i].strip())
        except (csv.Error, UnicodeError):
            return {"contact_review_incomplete": 1}
        if columns is None or (columns and not has_data_row):
            return {"contact_review_incomplete": 1}
        # One distinct ISA label could be a repeated header after a preamble.
        if labels and (len(row_labels) < 2 or columns):
            return {"contact_review_incomplete": 1}
        return {
            "contact_fields": labels + len(columns),
            "contact_fields_with_values": filled + len(populated),
        }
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


def measure(source: StudyFile, batch: acq.Batch, path: Path) -> Record:
    if shutil.disk_usage(path.parent).free < (source.expected_bytes or 0) + RESERVE:
        raise ValueError("insufficient temporary space")
    acq.download(source, path, batch)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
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
