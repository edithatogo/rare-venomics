"""Receive fixed public study file identities. Only the bounded report leaves the runner."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import os
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.parse
import zipfile
import zlib
from dataclasses import dataclass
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
Record = dict[str, Any]


@dataclass(frozen=True)
class StudyFile(acq.Source):
    publisher_md5: str | None = None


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


def measure(source: StudyFile, batch: acq.Batch, path: Path) -> Record:
    if shutil.disk_usage(path.parent).free < (source.expected_bytes or 0) + RESERVE:
        raise ValueError("insufficient temporary space")
    acq.download(source, path, batch)
    if path.stat().st_size != source.expected_bytes:
        raise ValueError("incomplete response")
    with path.open("rb") as fh:
        sha = hashlib.file_digest(fh, "sha256").hexdigest()
    if source.expected_sha256 is not None:
        if sha != source.expected_sha256:
            raise ValueError("provider SHA-256 mismatch")
    else:
        with path.open("rb") as fh:
            md5 = hashlib.file_digest(fh, lambda: hashlib.md5(usedforsecurity=False)).hexdigest()
            if md5 != source.publisher_md5:
                raise ValueError("publisher MD5 mismatch")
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
        LIMITS,
    )
    attempts: list[Record] = []
    receipt["attempts"] = attempts
    for source in sources:
        row: Record = {"locator_sha256": acq.digest(source.url.encode()), "status": "failed"}
        path = folder / "temporary-object"
        try:
            row.update(measure(source, batch, path))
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
    parser.add_argument("--batch", type=int, required=True)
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
            "scripts/bronze_study_check.py",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        timeout=30,
    )
    output = pmc.receipt_path(args.receipt)
    groups = plan()
    batch_index = int(args.batch)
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
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        verified = check(sources, Path(tmp), report)
    pmc.require_source(ROOT, args.source_revision)
    report["status"] = "verified" if verified else "incomplete"
    pmc.write_receipt(output, report)
    return int(not verified)


if __name__ == "__main__":
    raise SystemExit(main())
