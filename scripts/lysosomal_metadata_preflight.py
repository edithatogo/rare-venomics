"""One-off T01 metadata-only preflight; not Searchright's runtime.

No arbitrary source URL dereference, sample metadata, molecular files or credentials.
Only fixed provider hosts and accession-level aggregate receipts. Run from repo root.
"""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "research/registries/lysosomal-discovery-seeds-2026-12-05.json"
QUERY = ROOT / "research/registries/lysosomal-methylation-query-manifest-2026-12-05-r4.json"
NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
GEO = "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi"
PRIDE = "https://www.ebi.ac.uk/pride/ws/archive/v3/projects/"
OMICS = "https://www.omicsdi.org/ws/dataset/search"
ZENODO = "https://zenodo.org/api/records/"
ALLOWED = {
    "eutils.ncbi.nlm.nih.gov",
    "www.ncbi.nlm.nih.gov",
    "www.ebi.ac.uk",
    "www.omicsdi.org",
    "zenodo.org",
}
MAX_BYTES = 16 * 1024 * 1024
# Untrusted external JSON is dynamically shaped; every identity/count used below is checked.
Json = dict[str, Any]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_id(value: object, pattern: str = r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}") -> str:
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError("invalid public project identifier")
    return value


def esearch(payload: Json) -> tuple[int, list[str]]:
    result = payload["esearchresult"]
    if "error" in payload or "errorlist" in result:
        raise ValueError("NCBI reported error")
    raw_count = result["count"]
    raw_ids = result["idlist"]
    if not isinstance(raw_count, str) or not re.fullmatch(r"[0-9]+", raw_count):
        raise ValueError("invalid NCBI count")
    if not isinstance(raw_ids, list):
        raise ValueError("NCBI ID list is not an array")
    count = int(raw_count)
    ids = [safe_id(value, r"[0-9]+") for value in cast(list[object], raw_ids)]
    if count < len(ids) or len(ids) != len(set(ids)):
        raise ValueError("inconsistent search count or duplicate UID")
    return count, ids


def summary_accessions(payload: Json, ids: list[str]) -> list[str]:
    result = payload["result"]
    if set(result["uids"]) != set(ids) or len(result["uids"]) != len(ids):
        raise ValueError("summary UID mismatch")
    return [
        safe_id(result[uid]["accession"], r"GSE[0-9]+")
        for uid in ids
        if result[uid]["entrytype"] == "GSE"
    ]


def omics_page(payload: Json, limit: int) -> tuple[int, list[dict[str, str]]]:
    count = payload["count"]
    rows = payload["datasets"]
    if type(count) is not int or count < 0 or not isinstance(rows, list):
        raise ValueError("OmicsDI count/page mismatch")
    items = cast(list[Json], rows)
    if len(items) != min(limit, count):
        raise ValueError("OmicsDI count/page mismatch")
    ids = [(safe_id(row["source"]), safe_id(row["id"])) for row in items]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate source-qualified identity")
    return count, [{"source": source, "accession": accession} for source, accession in ids]


def geo_file_declarations(text: str, accession: str) -> int:
    if f"^SERIES = {accession}" not in text.splitlines():
        raise ValueError("GEO series mismatch")
    values = [
        line.split(" = ", 1)[1]
        for line in text.splitlines()
        if line.startswith("!Series_supplementary_file = ")
    ]
    return sum(value.strip().upper() != "NONE" for value in values)


def pride_file_declarations(payload: object, accession: str) -> Json:
    if not isinstance(payload, list):
        raise ValueError("PRIDE file list not an array")
    names: set[str] = set()
    sizes = checksums = 0
    categories: dict[str, int] = {}
    for row in cast(list[Json], payload):
        if accession not in row["projectAccessions"]:
            raise ValueError("PRIDE membership mismatch")
        name = row["fileName"]
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("invalid or duplicate PRIDE filename")
        names.add(name)
        sizes += isinstance(row.get("fileSizeBytes"), int) and row["fileSizeBytes"] >= 0
        checksums += bool(row.get("checksum"))
        category_fields = cast(Json, row.get("fileCategory") or {})
        category: object = category_fields.get("value")
        # Fixed output classes only; never echo filenames or untrusted labels.
        key = (
            category
            if isinstance(category, str)
            and category in {"RAW", "SEARCH", "RESULT", "PEAK", "OTHER"}
            else "other_or_unknown"
        )
        categories[key] = categories.get(key, 0) + 1
    return {
        "declared_files": len(names),
        "with_size": sizes,
        "with_source_checksum": checksums,
        "category_counts": categories,
    }


def explicit_license(value: object) -> str | None:
    # Keep only a narrow controlled vocabulary. Unknown is not a prohibition.
    if isinstance(value, dict):
        fields = cast(Json, value)
        value = fields.get("id") or fields.get("name") or fields.get("value")
    if isinstance(value, str):
        key = value.strip().lower().replace(" ", "-")
        mapping = {
            "cc-by-4.0": "CC-BY-4.0",
            "cc0-1.0": "CC0-1.0",
            "cc-by-nc-4.0": "CC-BY-NC-4.0",
            "cc-by-sa-4.0": "CC-BY-SA-4.0",
            "creative-commons-attribution-4.0-international": "CC-BY-4.0",
            "creative-commons-cc0-1.0-universal": "CC0-1.0",
        }
        return mapping.get(key)
    return None


def run(output: Path) -> int:
    seed_raw, query_raw = SEED.read_bytes(), QUERY.read_bytes()
    seed: Json = json.loads(seed_raw)
    manifest: Json = json.loads(query_raw)
    if any(row["scientific_admission"] != "held" for row in seed["datasets"]):
        raise ValueError("seed scientific admission is not held")
    report: Json = {
        "schema_version": 1,
        "source_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "seed_sha256": digest(seed_raw),
        "query_manifest_sha256": digest(query_raw),
        "checked_at": datetime.now(UTC).isoformat(),
        "scientific_admission": False,
        "scope": "public project metadata and aggregate file declarations only",
        "actual_molecular_file_downloads": 0,
        "raw_response_retention": "ephemeral",
        "source_rights_not_automatically_inferred": True,
        "records": [],
        "searches": [],
    }

    def save() -> None:
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "response"

        retries_left = 16

        def get(url: str, row: Json, json_mode: bool = True) -> Any:
            nonlocal retries_left
            parsed = urlsplit(url)
            if (
                parsed.scheme != "https"
                or parsed.hostname not in ALLOWED
                or parsed.username
                or parsed.password
                or parsed.port is not None
            ):
                raise ValueError("unapproved endpoint")
            command = [
                "curl",
                "--silent",
                "--fail",
                "--noproxy",
                "*",
                "--proto",
                "=https",
                "--connect-timeout",
                "8",
                "--max-time",
                "20",
                "--max-filesize",
                str(MAX_BYTES),
                "--output",
                str(path),
                "--write-out",
                "%{http_code}",
                url,
            ]
            # A failed search can recover on the identical URL. Keep every failure.
            attempt = 0
            delay = 0.45
            while True:
                time.sleep(delay)
                path.unlink(missing_ok=True)
                process = subprocess.run(command, capture_output=True, text=True, check=False)
                status = process.stdout.strip()
                receipt: Json = {
                    "url": url,
                    "http_status": status if re.fullmatch(r"[0-9]{3}", status) else None,
                    "curl_exit": process.returncode,
                }
                row["requests"].append(receipt)
                if process.returncode == 0 and status == "200":
                    break
                retry = (row.get("provider"), status) in {("omicsdi", "404"), ("ncbi-gds", "500")}
                if process.returncode != 22 or not retry or attempt >= 3 or not retries_left:
                    raise ValueError("source unavailable")
                save()
                retries_left -= 1
                # Short retries repeated all seven OmicsDI failures across two hosted runs.
                delay = 40 if status == "404" else 2**attempt
                attempt += 1
            data = path.read_bytes()
            path.unlink()
            if len(data) >= MAX_BYTES:
                raise ValueError("response exceeds byte cap")
            receipt.update(bytes=len(data), sha256=digest(data))
            return json.loads(data) if json_mode else data.decode("utf-8")

        for item in seed["datasets"]:
            accession = safe_id(item["accession"], r"(GSE|PXD)[0-9]+")
            row: Json = {
                "accession": accession,
                "status": "held",
                "requests": [],
                "research_use": "requires source-specific review",
                "file_bytes_verified": False,
            }
            report["records"].append(row)
            try:
                if accession.startswith("GSE"):
                    url = (
                        GEO
                        + "?"
                        + urlencode(
                            {"acc": accession, "targ": "self", "form": "text", "view": "quick"}
                        )
                    )
                    row["declared_series_supplementary_files"] = geo_file_declarations(
                        get(url, row, False), accession
                    )
                    row["repository_reuse_basis"] = (
                        "https://www.ncbi.nlm.nih.gov/geo/info/disclaimer.html"
                    )
                    row["dataset_license"] = None
                else:
                    project = get(PRIDE + accession, row)
                    if project["accession"] != accession:
                        raise ValueError("PRIDE project mismatch")
                    row["dataset_license"] = explicit_license(project.get("license"))
                    row.update(
                        pride_file_declarations(
                            get(PRIDE + accession + "/files/all", row), accession
                        )
                    )
                    row["repository_reuse_basis"] = "https://www.ebi.ac.uk/about/terms-of-use/"
                row["status"] = "file_declarations_verified"
            except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
                row["hold_reason"] = type(exc).__name__
            save()

        for identifier in ("14827155", "13905094", "17296003"):
            row = {
                "accession": "Zenodo:" + identifier,
                "status": "held",
                "requests": [],
                "file_bytes_verified": False,
            }
            report["records"].append(row)
            try:
                obj = get(ZENODO + identifier, row)
                if str(obj["id"]) != identifier:
                    raise ValueError("Zenodo record identity mismatch")
                row["dataset_license"] = explicit_license(obj["metadata"].get("license"))
                files = obj["files"]
                if not isinstance(files, list):
                    raise ValueError("Zenodo file list not an array")
                file_rows = cast(list[Json], files)
                row["declared_files"] = len(file_rows)
                row["with_size"] = sum(
                    isinstance(f.get("size"), int) and f["size"] >= 0 for f in file_rows
                )
                row["with_source_checksum"] = sum(bool(f.get("checksum")) for f in file_rows)
                row["status"] = "file_declarations_verified"
            except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
                row["hold_reason"] = type(exc).__name__
            save()

        for query in manifest["queries"]:
            row = {
                "id": query["id"],
                "provider": query["source"],
                "native_query": query["query"],
                "status": "held",
                "requests": [],
            }
            report["searches"].append(row)
            try:
                limit = query["max_records"]
                if type(limit) is not int or not 1 <= limit <= 100:
                    raise ValueError("invalid query cap")
                if query["source"] == "ncbi-gds":
                    url = (
                        NCBI
                        + "esearch.fcgi?"
                        + urlencode(
                            {
                                "db": "gds",
                                "term": query["query"],
                                "retmode": "json",
                                "retmax": limit,
                                "tool": "rare_omics_atlas_catalogue",
                            }
                        )
                    )
                    count, ids = esearch(get(url, row))
                    if len(ids) != min(limit, count):
                        raise ValueError("search returned incomplete first page")
                    accessions: list[str] = []
                    if ids:
                        url = (
                            NCBI
                            + "esummary.fcgi?"
                            + urlencode(
                                {
                                    "db": "gds",
                                    "id": ",".join(ids),
                                    "retmode": "json",
                                    "tool": "rare_omics_atlas_catalogue",
                                }
                            )
                        )
                        accessions = summary_accessions(get(url, row), ids)
                    row.update(
                        total_reported=count,
                        returned=len(ids),
                        candidates=sorted(set(accessions)),
                        non_gse_results=len(ids) - len(accessions),
                        truncated=count > len(ids),
                    )
                elif query["source"] == "omicsdi":
                    url = (
                        OMICS
                        + "?"
                        + urlencode({"query": query["query"], "start": 0, "size": limit})
                    )
                    count, ids = omics_page(get(url, row), limit)
                    row.update(
                        total_reported=count,
                        returned=len(ids),
                        candidates=ids,
                        truncated=count > len(ids),
                    )
                else:
                    raise ValueError("unsupported provider")
                row["status"] = "bounded_page_verified"
            except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
                row["hold_reason"] = type(exc).__name__
            save()

    report["verified_file_declarations"] = sum(
        row["status"] == "file_declarations_verified" for row in report["records"]
    )
    report["verified_search_pages"] = sum(
        row["status"] == "bounded_page_verified" for row in report["searches"]
    )
    report["search_pages_truncated"] = sum(
        row.get("truncated", False) for row in report["searches"]
    )
    report["search_pages_failed"] = len(report["searches"]) - report["verified_search_pages"]
    save()
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "verified_file_declarations",
                    "verified_search_pages",
                    "search_pages_truncated",
                    "search_pages_failed",
                    "scientific_admission",
                )
            }
        )
    )
    return (
        2
        if report["verified_file_declarations"] != len(report["records"])
        or report["search_pages_failed"]
        else 0
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    return run(args.output)


if __name__ == "__main__":
    raise SystemExit(main())
